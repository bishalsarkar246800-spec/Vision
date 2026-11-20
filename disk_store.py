"""
===============================================================================
Vision Disk Store — Atomic Persistent Local Workspace Storage
===============================================================================
Saves and restores complete Vision engine state (CAS blobs, commit DAG,
branches, WAL staging queue, undo/redo stacks, and active working buffer)
to durable local disk snapshots using crash-safe atomic writes (`os.fsync` +
`os.replace`) and strict path-traversal sanitization.
===============================================================================
"""

import json
import os
import re
import time
from typing import Any, Dict, List, Optional, Tuple

from version_engine import VersionControlEngine


DEFAULT_WORKSPACE_DIR = os.path.join(os.path.expanduser("~"), ".vision_workspaces")
WORKSPACE_EXT = ".vision.json"
SCHEMA_VERSION = 1
_VALID_WS_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,47}$")


class DiskStoreError(Exception):
    """Raised when reading, validating, or writing local workspace storage fails."""


def sanitize_workspace_name(name: str) -> str:
    """Validates workspace name strictly to prevent directory traversal."""
    clean = (name or "").strip()
    if not clean:
        clean = "default"
    if ".." in clean or "/" in clean or "\\" in clean or "\x00" in clean:
        raise DiskStoreError("Invalid workspace name: path separators and '..' are not allowed.")
    if not _VALID_WS_NAME_RE.match(clean):
        raise DiskStoreError(
            "Workspace name must be 1-48 alphanumeric characters (letters, digits, '.', '_', '-')."
        )
    return clean


class VisionDiskStore:
    """Crash-safe persistent local snapshot manager for VersionControlEngine."""

    def __init__(self, base_dir: str = DEFAULT_WORKSPACE_DIR) -> None:
        self.base_dir: str = os.path.abspath(base_dir)

    def _ensure_dir(self) -> None:
        os.makedirs(self.base_dir, mode=0o700, exist_ok=True)

    def workspace_path(self, workspace_name: str = "default") -> str:
        safe_name = sanitize_workspace_name(workspace_name)
        return os.path.join(self.base_dir, f"{safe_name}{WORKSPACE_EXT}")

    def exists(self, workspace_name: str = "default") -> bool:
        try:
            return os.path.exists(self.workspace_path(workspace_name))
        except DiskStoreError:
            return False

    def save_workspace(
        self,
        engine: VersionControlEngine,
        workspace_name: str = "default",
    ) -> Dict[str, Any]:
        """Atomically serializes the entire VersionControlEngine state to disk."""
        safe_name = sanitize_workspace_name(workspace_name)
        self._ensure_dir()
        target_path = self.workspace_path(safe_name)
        saved_at = time.strftime("%Y-%m-%d %H:%M:%S")

        cas = engine.cas_storage
        blobs_data = [
            {
                "fingerprint": blob.fingerprint,
                "payload": blob.payload,
                "first_commit_id": blob.first_commit_id,
                "created_at": blob.created_at,
                "reference_count": blob.reference_count,
            }
            for blob in cas.get_all_blobs()
        ]

        commits_data = [
            {
                "commit_id": rec.commit_id,
                "parent_id": rec.parent_id,
                "merge_parent_id": rec.merge_parent_id,
                "blob_hash": rec.blob_hash,
                "message": rec.message,
                "author": rec.author,
                "timestamp": rec.timestamp,
                "staged_lsn": rec.staged_lsn,
                "is_deduplicated": rec.is_deduplicated,
                "byte_size": rec.byte_size,
                "seq_num": rec.seq_num,
                "branch_name": rec.branch_name,
            }
            for rec in engine.get_commit_log()
        ]

        branches_data = [
            {"name": b_name, "head": b_head}
            for b_name, b_head, _active in engine.list_branches()
        ]

        staged_data = [
            {
                "lsn": entry.lsn,
                "payload": entry.payload,
                "fingerprint": entry.fingerprint,
                "author": entry.author,
                "timestamp": entry.timestamp,
            }
            for entry in engine.staging_buffer.get_staged_entries()
        ]

        undo_data = [
            {
                "tx_id": tx.tx_id,
                "op_type": tx.op_type,
                "prev_content": tx.prev_content,
                "new_content": tx.new_content,
                "description": tx.description,
                "timestamp": tx.timestamp,
            }
            for tx in engine.rollback_engine.get_undo_history()
        ]

        redo_data = [
            {
                "tx_id": tx.tx_id,
                "op_type": tx.op_type,
                "prev_content": tx.prev_content,
                "new_content": tx.new_content,
                "description": tx.description,
                "timestamp": tx.timestamp,
            }
            for tx in engine.rollback_engine.get_redo_history()
        ]

        payload_doc = {
            "schemaVersion": SCHEMA_VERSION,
            "workspace": safe_name,
            "savedAt": saved_at,
            "author": engine.author,
            "hashAlgorithm": engine.hash_algorithm,
            "currentBranch": engine.current_branch,
            "headCommitId": engine.head_commit_id,
            "commitSeq": engine._commit_seq,
            "workingBuffer": engine.working_buffer,
            "lsnCounter": engine.staging_buffer._lsn_counter,
            "txCounter": engine.rollback_engine._tx_counter,
            "casCounters": {
                "totalCommitsProcessed": cas._total_commits_processed,
                "dedupHits": cas._dedup_hits,
                "totalRawBytes": cas._total_raw_bytes,
                "uniqueStoredBytes": cas._unique_stored_bytes,
            },
            "blobs": blobs_data,
            "commits": commits_data,
            "branches": branches_data,
            "staged": staged_data,
            "undoStack": undo_data,
            "redoStack": redo_data,
        }

        tmp_path = f"{target_path}.tmp.{os.getpid()}"
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(payload_doc, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.chmod(tmp_path, 0o600)
            os.replace(tmp_path, target_path)
        except Exception as exc:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            raise DiskStoreError(f"Failed to save workspace '{safe_name}': {exc}") from exc

        return {
            "workspace": safe_name,
            "path": target_path,
            "savedAt": saved_at,
            "commitsCount": len(commits_data),
            "branchesCount": len(branches_data),
            "uniqueBlobs": len(blobs_data),
            "sizeBytes": os.path.getsize(target_path),
        }

    def load_workspace(
        self,
        engine: VersionControlEngine,
        workspace_name: str = "default",
    ) -> Dict[str, Any]:
        """Reads and restores a persisted workspace snapshot into `engine`."""
        safe_name = sanitize_workspace_name(workspace_name)
        target_path = self.workspace_path(safe_name)
        if not os.path.exists(target_path):
            raise DiskStoreError(f"Saved workspace '{safe_name}' does not exist on disk.")

        try:
            with open(target_path, "r", encoding="utf-8") as f:
                doc = json.load(f)
        except Exception as exc:
            raise DiskStoreError(f"Could not read workspace '{safe_name}': {exc}") from exc

        if not isinstance(doc, dict) or doc.get("schemaVersion") != SCHEMA_VERSION:
            raise DiskStoreError(f"Unsupported or corrupted snapshot format in '{safe_name}'.")

        cc = doc.get("casCounters") or {}
        cas_counters: Tuple[int, int, int, int] = (
            int(cc.get("totalCommitsProcessed", 0)),
            int(cc.get("dedupHits", 0)),
            int(cc.get("totalRawBytes", 0)),
            int(cc.get("uniqueStoredBytes", 0)),
        )

        blobs: List[Tuple[str, str, str, str, int]] = [
            (
                str(b["fingerprint"]),
                str(b.get("payload", "")),
                str(b.get("first_commit_id", "")),
                str(b.get("created_at", "")),
                int(b.get("reference_count", 1)),
            )
            for b in doc.get("blobs", [])
            if isinstance(b, dict) and b.get("fingerprint")
        ]

        commits = [
            (
                str(c["commit_id"]),
                c.get("parent_id"),
                c.get("merge_parent_id"),
                str(c["blob_hash"]),
                str(c.get("message", "")),
                str(c.get("author", "Vision User")),
                str(c.get("timestamp", "")),
                int(c.get("staged_lsn", 0)),
                bool(c.get("is_deduplicated", False)),
                int(c.get("byte_size", 0)),
                int(c.get("seq_num", 0)),
                str(c.get("branch_name", "main")),
            )
            for c in doc.get("commits", [])
            if isinstance(c, dict) and c.get("commit_id") and c.get("blob_hash")
        ]

        branches = [
            (str(b["name"]), b.get("head"))
            for b in doc.get("branches", [])
            if isinstance(b, dict) and b.get("name")
        ]

        staged_entries = [
            (
                int(s.get("lsn", 0)),
                str(s.get("payload", "")),
                str(s.get("fingerprint", "")),
                str(s.get("author", "Vision User")),
                str(s.get("timestamp", "")),
            )
            for s in doc.get("staged", [])
            if isinstance(s, dict)
        ]

        undo_entries = [
            (
                int(t.get("tx_id", 1001)),
                str(t.get("op_type", "WRITE")),
                str(t.get("prev_content", "")),
                str(t.get("new_content", "")),
                str(t.get("description", "")),
                str(t.get("timestamp", "")),
            )
            for t in doc.get("undoStack", [])
            if isinstance(t, dict)
        ]

        redo_entries = [
            (
                int(t.get("tx_id", 1001)),
                str(t.get("op_type", "WRITE")),
                str(t.get("prev_content", "")),
                str(t.get("new_content", "")),
                str(t.get("description", "")),
                str(t.get("timestamp", "")),
            )
            for t in doc.get("redoStack", [])
            if isinstance(t, dict)
        ]

        engine.restore_from_components(
            author=str(doc.get("author", "Vision User")),
            current_branch=str(doc.get("currentBranch", "main")),
            head_commit_id=doc.get("headCommitId"),
            commit_seq=int(doc.get("commitSeq", len(commits))),
            working_buffer=str(doc.get("workingBuffer", "")),
            lsn_counter=int(doc.get("lsnCounter", 0)),
            tx_counter=int(doc.get("txCounter", 1000)),
            cas_counters=cas_counters,
            blobs=blobs,
            commits=commits,
            branches=branches,
            staged_entries=staged_entries,
            undo_entries=undo_entries,
            redo_entries=redo_entries,
            hash_algorithm=str(doc.get("hashAlgorithm", "djb2")),
        )

        return {
            "workspace": safe_name,
            "path": target_path,
            "savedAt": str(doc.get("savedAt", "")),
            "commitsCount": len(commits),
            "branchesCount": len(branches),
            "uniqueBlobs": len(blobs),
            "sizeBytes": os.path.getsize(target_path),
        }

    def list_workspaces(self) -> List[Dict[str, Any]]:
        """Lists all saved valid workspace snapshots on disk ordered newest first."""
        if not os.path.exists(self.base_dir):
            return []
        items: List[Dict[str, Any]] = []
        try:
            names = os.listdir(self.base_dir)
        except OSError:
            return []

        for fn in names:
            if not fn.endswith(WORKSPACE_EXT):
                continue
            full_path = os.path.join(self.base_dir, fn)
            ws_name = fn[: -len(WORKSPACE_EXT)]
            try:
                with open(full_path, "r", encoding="utf-8") as f:
                    doc = json.load(f)
                if not isinstance(doc, dict) or doc.get("schemaVersion") != SCHEMA_VERSION:
                    continue
                items.append({
                    "name": ws_name,
                    "savedAt": str(doc.get("savedAt", "")),
                    "branch": str(doc.get("currentBranch", "main")),
                    "commitsCount": len(doc.get("commits", [])),
                    "branchesCount": len(doc.get("branches", [])),
                    "sizeBytes": os.path.getsize(full_path),
                    "mtime": os.path.getmtime(full_path),
                })
            except Exception:
                continue

        items.sort(key=lambda x: x.get("mtime", 0.0), reverse=True)
        for it in items:
            it.pop("mtime", None)
        return items

    def delete_workspace(self, workspace_name: str) -> None:
        """Deletes a persisted workspace snapshot from disk."""
        safe_name = sanitize_workspace_name(workspace_name)
        target_path = self.workspace_path(safe_name)
        if not os.path.exists(target_path):
            raise DiskStoreError(f"Workspace '{safe_name}' does not exist.")
        os.remove(target_path)
