"""
===============================================================================
 Vision GUI Application — PyWebView Desktop Wrapper
===============================================================================
 Bridges the Neo-Brutalist HTML/CSS/JS frontend (index.html) with the custom
 DSA version control engine (version_engine.py & dsa_core.py).
 Compilable into a standalone macOS .app bundle via PyInstaller.
===============================================================================
"""

import sys
import os
import json
import re
import shutil
import ssl
import subprocess
import tempfile
import threading
import urllib.parse
import urllib.request
import webbrowser
import zipfile
import webview

try:
    import certifi  # Ensures PyInstaller bundles CA certs for HTTPS inside frozen apps
except ImportError:
    certifi = None

APP_VERSION = "1.5.0"
GITHUB_REPO = "bishalsarkar246800-spec/Vision"


def _is_trusted_update_url(url: str) -> bool:
    """Allows HTTPS downloads strictly from official GitHub release domains (or local test server when configured)."""
    if not url or any(ch in url for ch in ("\r", "\n", "\x00")):
        return False
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme == "https" and (
        host == "github.com"
        or host.endswith(".github.com")
        or host.endswith(".githubusercontent.com")
    ):
        return True
    if os.environ.get("VISION_UPDATE_API_URL") and parsed.scheme == "http" and host in ("127.0.0.1", "localhost"):
        return True
    return False


def _validate_zip_safe(archive_path: str) -> None:
    """Prevents Zip-Slip path traversal inside update archives before extraction."""
    with zipfile.ZipFile(archive_path, "r") as zf:
        for info in zf.infolist():
            name = info.filename
            if not name or name.startswith("/") or name.startswith("\\"):
                raise RuntimeError(f"Unsafe absolute path in update archive: {name}")
            if len(name) >= 2 and name[1] == ":" and name[0].isalpha():
                raise RuntimeError(f"Unsafe drive path in update archive: {name}")
            norm_parts = name.replace("\\", "/").split("/")
            if ".." in norm_parts:
                raise RuntimeError(f"Path traversal ('..') blocked in update archive: {name}")


def _get_ssl_context() -> ssl.SSLContext:
    """Returns an SSL context backed by bundled certifi or macOS system certs."""
    if certifi is not None:
        ca_path = certifi.where()
        if ca_path and os.path.exists(ca_path):
            return ssl.create_default_context(cafile=ca_path)
    if os.path.exists("/etc/ssl/cert.pem"):
        return ssl.create_default_context(cafile="/etc/ssl/cert.pem")
    return ssl.create_default_context()


def _parse_version_tuple(version_str: str):
    """Parses 'v1.2.0-beta' -> (1, 2, 0) for accurate version comparison."""
    cleaned = (version_str or "").strip().lstrip("vV")
    parts = []
    for seg in cleaned.split("."):
        m = re.match(r"(\d+)", seg)
        if m:
            parts.append(int(m.group(1)))
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)

# Add current folder to path
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from version_engine import VersionControlEngine, OperationType
from github_sync import GitHubSyncClient, GitHubSyncError
from disk_store import VisionDiskStore, DiskStoreError, DEFAULT_WORKSPACE_DIR


class VisionBridge:
    """
    Exposed JS-Python API.
    All methods are directly callable from JavaScript via `window.pywebview.api.<method>()`.
    """

    def __init__(self, workspace_dir: str = DEFAULT_WORKSPACE_DIR, auto_restore_disk: bool = True):
        self.engine = VersionControlEngine(author="Vision User")
        self.gh = GitHubSyncClient()
        self.disk = VisionDiskStore(base_dir=workspace_dir)
        self.auto_save_disk = True
        self._active_workspace_name = "default"
        self._last_disk_saved_at = None
        self.auto_push_github = True
        self._gh_repos = []
        self._gh_files = []
        self._gh_remote_commits = []
        self._remote_baseline_content = None
        self._gh_cli_available = bool(GitHubSyncClient.detect_gh_cli_token())
        self.window = None
        self._update_lock = threading.Lock()
        self._update_state = {
            "status": "idle",       # idle | downloading | extracting | ready | error
            "percent": 0,
            "message": "",
            "version": "",
            "staged_target": None,
            "temp_dir": None,
        }
        # Load initial sample code
        self.initial_code = (
            "def calculate_metrics():\n"
            "    dataset = [10, 20, 30]\n"
            "    return sum(dataset)"
        )
        restored = False
        if auto_restore_disk and self.disk.exists(self._active_workspace_name):
            try:
                meta = self.disk.load_workspace(self.engine, self._active_workspace_name)
                self._last_disk_saved_at = meta.get("savedAt")
                restored = True
            except DiskStoreError:
                restored = False
        if not restored:
            self.engine.write_replace(self.initial_code, "Initial buffer load")

    def _auto_save_disk_if_enabled(self) -> None:
        if not self.auto_save_disk:
            return
        try:
            meta = self.disk.save_workspace(self.engine, self._active_workspace_name)
            self._last_disk_saved_at = meta.get("savedAt")
        except DiskStoreError:
            pass

    def get_diff_text(self) -> str:
        head_id = self.engine.head_commit_id
        current = self.engine.working_buffer
        head_content = None

        if head_id is not None:
            head_commit = self.engine.get_commit_by_id(head_id)
            if head_commit:
                head_content = self.engine.cas_storage.retrieve_payload(head_commit.blob_hash)

        if head_content is None and self._remote_baseline_content is not None:
            head_content = self._remote_baseline_content

        if head_content is None:
            return "Working buffer matches HEAD commit snapshot"
        if head_content == current:
            return "Working buffer matches HEAD commit snapshot"

        lines_head = head_content.split('\n')
        lines_curr = current.split('\n')
        max_lines = max(len(lines_head), len(lines_curr))
        diff_lines = []
        for i in range(max_lines):
            lh = lines_head[i] if i < len(lines_head) else None
            lc = lines_curr[i] if i < len(lines_curr) else None
            if lh == lc:
                diff_lines.append(f"  {lh}")
            else:
                if lh is not None:
                    diff_lines.append(f"- {lh}")
                if lc is not None:
                    diff_lines.append(f"+ {lc}")
        return "\n".join(diff_lines)

    def get_state(self):
        """Returns the full serialization of the VCS state for UI rendering."""
        # Undo / Redo Stacks
        undo_list = []
        for rec in self.engine.rollback_engine.get_undo_history():
            undo_list.append({
                "id": rec.tx_id,
                "type": rec.op_type,
                "desc": rec.description,
                "delta": rec.delta_bytes
            })

        redo_list = []
        for rec in self.engine.rollback_engine.get_redo_history():
            redo_list.append({
                "id": rec.tx_id,
                "type": rec.op_type,
                "desc": rec.description,
                "delta": rec.delta_bytes
            })

        # Staging Queue (FIFO)
        staging_list = []
        for item in self.engine.staging_buffer.get_staged_entries():
            staging_list.append({
                "lsn": item.lsn,
                "hash": item.fingerprint,
                "size": item.byte_size,
                "lines": item.line_count,
                "time": item.timestamp
            })

        # Commit Log
        commits_list = []
        for c in self.engine.get_commit_log():
            mp = getattr(c, 'merge_parent_id', None)
            commits_list.append({
                "id": c.commit_id,
                "parent": c.parent_id or "ROOT",
                "mergeParent": mp[:8] if mp else None,
                "message": c.message,
                "author": c.author,
                "date": c.timestamp,
                "size": c.byte_size,
                "is_dedup": c.is_deduplicated,
                "seq": c.seq_num,
                "branch": getattr(c, 'branch_name', 'main')
            })

        # CAS Telemetry & Hash Table Buckets
        tele = self.engine.cas_storage.get_telemetry()
        diag = tele.ht_diagnostics

        buckets = []
        table = self.engine.cas_storage._blob_table
        for idx in range(min(table._capacity, 12)):  # display up to 12 buckets
            curr = table._buckets[idx]
            nodes = []
            while curr is not None:
                nodes.append({
                    "hash": curr.key,
                    "refs": curr.value.reference_count,
                    "bytes": curr.value.byte_size
                })
                curr = curr.next
            buckets.append({
                "index": idx,
                "nodes": nodes
            })

        # Active Branches List
        branches_list = []
        for b in self.engine.list_branches():
            branches_list.append({
                "name": b[0],
                "head": b[1],
                "active": b[2]
            })

        # Pending 3-Way Merge / Conflict Resolver State
        pending = getattr(self.engine, '_pending_merge', None)
        pending_merge_data = None
        if pending is not None:
            parsed_conflicts = self.engine.parse_buffer_conflicts()
            pending_merge_data = {
                "sourceBranch": pending.source_branch,
                "targetBranch": pending.target_branch,
                "baseCommit": pending.base_commit_id[:8] if pending.base_commit_id else "ROOT",
                "conflicts": [
                    {
                        "index": idx,
                        "id": c.conflict_id,
                        "oursLabel": c.ours_label,
                        "theirsLabel": c.theirs_label,
                        "baseText": "\n".join(c.base_lines),
                        "oursText": "\n".join(c.ours_lines),
                        "theirsText": "\n".join(c.theirs_lines),
                        "startLine": c.start_line,
                        "endLine": c.end_line,
                    }
                    for idx, c in enumerate(parsed_conflicts)
                ],
            }

        return {
            "appVersion": APP_VERSION,
            "isFrozen": bool(getattr(sys, 'frozen', False)),
            "buffer": self.engine.working_buffer,
            "diff": self.get_diff_text(),
            "head": self.engine.head_commit_id,
            "branch": self.engine.branch,
            "branches": branches_list,
            "pendingMerge": pending_merge_data,
            "undoStack": undo_list,
            "redoStack": redo_list,
            "stagingQueue": staging_list,
            "commits": commits_list,
            "github": {
                "connected": self.gh.is_connected,
                "user": self.gh.user,
                "activeRepo": self.gh.active_repo_meta,
                "activeFile": self.gh.active_file_path,
                "repos": self._gh_repos,
                "files": self._gh_files,
                "remoteCommits": self._gh_remote_commits,
                "autoPush": self.auto_push_github,
                "ghCliAvailable": self._gh_cli_available,
                "diagnostics": self.gh.get_auth_diagnostics(),
            },
            "disk": {
                "autoSave": self.auto_save_disk,
                "activeWorkspace": self._active_workspace_name,
                "lastSavedAt": self._last_disk_saved_at,
                "storageDir": self.disk.base_dir,
                "workspaces": self.disk.list_workspaces(),
            },
            "telemetry": {
                "totalSnapshots": tele.total_commit_payloads,
                "uniqueBlobs": tele.unique_blobs,
                "dedupHits": tele.dedup_hits,
                "bytesSaved": tele.bytes_saved,
                "capacity": diag.capacity,
                "collisions": diag.collisions,
                "loadFactor": round(diag.load_factor, 3),
                "hashMode": self.engine.hash_algorithm
            },
            "buckets": buckets
        }

    def write(self, text: str, desc: str = "Editor update"):
        self.engine.write_replace(text, desc)
        self._auto_save_disk_if_enabled()
        return self.get_state()

    def update_buffer(self, text: str):
        self.engine.write_replace(text, "Live keystroke")
        return self.get_state()

    def stage(self):
        ok, staged, val, msg = self.engine.stage()
        if ok:
            self._auto_save_disk_if_enabled()
        return {
            "ok": ok,
            "message": msg if ok else f"Stage Rejected: {val.error_message}",
            "state": self.get_state()
        }

    def commit(self, message: str):
        ok, rec, msg = self.engine.commit(message)
        if ok:
            self._auto_save_disk_if_enabled()
        if ok and self.gh.is_connected and self.gh.active_owner and self.auto_push_github:
            target_file = self.gh.active_file_path or "vision_snapshot.txt"
            try:
                push_res = self.gh.push_file_commit(
                    owner=self.gh.active_owner,
                    repo=self.gh.active_repo,
                    path=target_file,
                    branch=self.engine.branch,
                    content=self.engine.working_buffer,
                    message=message,
                    sha=self.gh.active_file_sha,
                )
                self._remote_baseline_content = self.engine.working_buffer
                self._refresh_remote_branch_view(load_active_file=False)
                sha_short = (push_res.get("sha") or "")[:7]
                msg = (
                    f"{msg} | Pushed to GitHub: {self.gh.active_full_name}@{self.engine.branch} "
                    f"({target_file}, {sha_short})"
                )
            except GitHubSyncError as exc:
                msg = f"{msg} | GitHub Push failed: {exc}"
        return {
            "ok": ok,
            "message": msg,
            "state": self.get_state()
        }

    def undo(self):
        ok, rec, msg = self.engine.undo()
        if ok:
            self._auto_save_disk_if_enabled()
        return {
            "ok": ok,
            "message": f"Undid: {rec.description}" if ok else msg,
            "state": self.get_state()
        }

    def redo(self):
        ok, rec, msg = self.engine.redo()
        if ok:
            self._auto_save_disk_if_enabled()
        return {
            "ok": ok,
            "message": f"Redid: {rec.description}" if ok else msg,
            "state": self.get_state()
        }

    def clear(self):
        self.engine.clear_buffer()
        self._auto_save_disk_if_enabled()
        return self.get_state()

    def reset(self):
        author = self.gh.user["login"] if self.gh.is_connected and self.gh.user else "Vision User"
        curr_algo = getattr(self.engine, "hash_algorithm", "djb2")
        self.engine = VersionControlEngine(author=author, hash_algorithm=curr_algo)
        self._remote_baseline_content = None
        self.engine.write_replace(self.initial_code, "Initial buffer load")
        self._auto_save_disk_if_enabled()
        return self.get_state()

    def checkout(self, commit_id: str):
        # If query is a known branch name, use branch switcher so GitHub sync runs
        if self.engine._branch_table.contains((commit_id or "").strip()):
            return self.checkout_branch(commit_id.strip())
        ok, rec, msg = self.engine.checkout(commit_id)
        if ok:
            self._auto_save_disk_if_enabled()
        return {
            "ok": ok,
            "message": msg,
            "state": self.get_state()
        }

    def create_branch(self, name: str):
        clean_name = (name or "").strip()
        if self.gh.is_connected and self.gh.active_owner:
            try:
                self.gh.create_branch(
                    owner=self.gh.active_owner,
                    repo=self.gh.active_repo,
                    new_branch=clean_name,
                    from_branch=self.engine.branch,
                )
            except GitHubSyncError as exc:
                return {
                    "ok": False,
                    "message": f"GitHub branch create failed: {exc}",
                    "state": self.get_state(),
                }

        ok, msg = self.engine.create_branch(clean_name)
        if ok:
            self._auto_save_disk_if_enabled()
        if ok and self.gh.is_connected and self.gh.active_owner:
            msg = f"Created branch '{clean_name}' locally & on GitHub ({self.gh.active_full_name})!"
        return {
            "ok": ok,
            "message": msg,
            "state": self.get_state()
        }

    def checkout_branch(self, name: str):
        clean_name = (name or "").strip()
        ok, msg = self.engine.checkout_branch(clean_name)
        if ok:
            self._auto_save_disk_if_enabled()
        if ok and self.gh.is_connected and self.gh.active_owner:
            self._refresh_remote_branch_view(load_active_file=True)
            msg = f"Switched to GitHub branch '{clean_name}' ({self.gh.active_full_name})."
        return {
            "ok": ok,
            "message": msg,
            "state": self.get_state()
        }

    def delete_branch(self, name: str):
        clean_name = (name or "").strip()
        if self.gh.is_connected and self.gh.active_owner and clean_name != self.engine.branch:
            try:
                self.gh.delete_branch(self.gh.active_owner, self.gh.active_repo, clean_name)
            except GitHubSyncError as exc:
                return {
                    "ok": False,
                    "message": f"GitHub branch delete failed: {exc}",
                    "state": self.get_state(),
                }
        ok, msg = self.engine.delete_branch(clean_name)
        if ok:
            self._auto_save_disk_if_enabled()
        if ok and self.gh.is_connected and self.gh.active_owner:
            msg = f"Deleted branch '{clean_name}' locally & on GitHub."
        return {
            "ok": ok,
            "message": msg,
            "state": self.get_state()
        }

    def merge_branch(self, source_branch: str):
        """
        Runs 3-way branch merge (`source_branch` -> active branch) using DAG LCA.
        Automatically syncs with GitHub when connected to a remote repo.
        """
        clean_src = (source_branch or "").strip()
        # Handle pure-remote GitHub branch merges when no local DSA commit exists on source_branch
        if (
            self.gh.is_connected
            and self.gh.active_owner
            and self.engine._branch_table.contains(clean_src)
            and self.engine._branch_table.get(clean_src) is None
            and self.engine._pending_merge is None
        ):
            owner = self.gh.active_owner
            repo = self.gh.active_repo
            target_branch = self.engine.branch
            try:
                gh_res = self.gh.merge_branches(owner, repo, base_branch=target_branch, head_branch=clean_src)
                if gh_res["status"] == "up_to_date":
                    return {"ok": True, "status": "up_to_date", "message": f"Already up to date with '{clean_src}' on GitHub.", "state": self.get_state()}
                if gh_res["status"] == "merged":
                    self._refresh_remote_branch_view(load_active_file=True)
                    sha_s = (gh_res.get("sha") or "")[:7]
                    return {"ok": True, "status": "clean", "message": f"Merged '{clean_src}' into '{target_branch}' on GitHub ({sha_s})!", "state": self.get_state()}

                # GitHub reported 409 conflict: perform 3-way merge locally on active file so user can resolve visually!
                if self.gh.active_file_path:
                    fpath = self.gh.active_file_path
                    ours_text = self.engine.working_buffer
                    theirs_obj = self.gh.get_file_content(owner, repo, fpath, clean_src)
                    theirs_text = theirs_obj["content"]
                    base_sha = self.gh.get_compare_merge_base(owner, repo, target_branch, clean_src)
                    base_text = ""
                    if base_sha:
                        try:
                            base_text = self.gh.get_file_content(owner, repo, fpath, base_sha)["content"]
                        except GitHubSyncError:
                            base_text = ""
                    # Re-restore active_file_sha for target_branch
                    try:
                        self.gh.get_file_content(owner, repo, fpath, target_branch)
                    except GitHubSyncError:
                        pass

                    merged_text, conflicts = self.engine.three_way_merge(
                        base_text=base_text,
                        ours_text=ours_text,
                        theirs_text=theirs_text,
                        ours_label=target_branch,
                        theirs_label=clean_src,
                    )
                    if conflicts:
                        from version_engine import PendingMerge
                        self.engine._pending_merge = PendingMerge(
                            source_branch=clean_src,
                            target_branch=target_branch,
                            base_commit_id=base_sha,
                            ours_commit_id=self.engine._head_commit_id,
                            theirs_commit_id=base_sha or "REMOTE",
                            pre_merge_buffer=ours_text,
                            conflicts=conflicts,
                        )
                        self.engine.rollback_engine.set_buffer_direct(
                            content=merged_text,
                            op_type=OperationType.MERGE,
                            description=f"GitHub merge conflict: '{clean_src}' -> '{target_branch}'",
                        )
                        return {
                            "ok": False,
                            "status": "conflict",
                            "message": f"CONFLICT: {len(conflicts)} conflict(s) merging '{clean_src}' into '{target_branch}'. Resolve & Complete Merge to push to GitHub.",
                            "state": self.get_state(),
                        }
                return {"ok": False, "status": "conflict", "message": gh_res.get("message", "Merge conflict on GitHub."), "state": self.get_state()}
            except GitHubSyncError as exc:
                return {"ok": False, "status": "error", "message": str(exc), "state": self.get_state()}

        ok, res, msg = self.engine.merge(clean_src)
        if ok and res.status in ("clean", "fast_forward") and self.gh.is_connected and self.gh.active_owner and self.auto_push_github:
            target_file = self.gh.active_file_path or "vision_snapshot.txt"
            try:
                push_res = self.gh.push_file_commit(
                    owner=self.gh.active_owner,
                    repo=self.gh.active_repo,
                    path=target_file,
                    branch=self.engine.branch,
                    content=self.engine.working_buffer,
                    message=f"Merge branch '{clean_src}' into '{self.engine.branch}'",
                    sha=self.gh.active_file_sha,
                )
                self._remote_baseline_content = self.engine.working_buffer
                self._refresh_remote_branch_view(load_active_file=False)
                msg = f"{msg} | Synced to GitHub ({(push_res.get('sha') or '')[:7]})"
            except GitHubSyncError as exc:
                msg = f"{msg} | GitHub sync warning: {exc}"
        return {
            "ok": ok,
            "status": res.status,
            "message": msg,
            "state": self.get_state(),
        }

    def resolve_conflict(self, conflict_index: int, choice: str):
        ok, msg = self.engine.resolve_conflict(int(conflict_index), choice)
        return {
            "ok": ok,
            "message": msg,
            "state": self.get_state(),
        }

    def complete_merge(self, message: str = ""):
        clean_msg = (message or "").strip() or None
        ok, rec, msg = self.engine.complete_merge(clean_msg)
        if ok:
            self._auto_save_disk_if_enabled()
        if ok and self.gh.is_connected and self.gh.active_owner and self.auto_push_github:
            target_file = self.gh.active_file_path or "vision_snapshot.txt"
            try:
                push_res = self.gh.push_file_commit(
                    owner=self.gh.active_owner,
                    repo=self.gh.active_repo,
                    path=target_file,
                    branch=self.engine.branch,
                    content=self.engine.working_buffer,
                    message=rec.message if rec else (clean_msg or "Complete 3-way merge"),
                    sha=self.gh.active_file_sha,
                )
                self._remote_baseline_content = self.engine.working_buffer
                self._refresh_remote_branch_view(load_active_file=False)
                msg = f"{msg} | Pushed resolved merge to GitHub ({(push_res.get('sha') or '')[:7]})"
            except GitHubSyncError as exc:
                msg = f"{msg} | GitHub push warning: {exc}"
        return {
            "ok": ok,
            "message": msg,
            "state": self.get_state(),
        }

    def abort_merge(self):
        ok, msg = self.engine.abort_merge()
        if ok:
            self._auto_save_disk_if_enabled()
        return {
            "ok": ok,
            "message": msg,
            "state": self.get_state(),
        }

    # -------------------------------------------------------------------------
    # Local Disk Persistence API Methods (Save / Load / Manage Workspaces)
    # -------------------------------------------------------------------------

    def disk_save(self, workspace_name: str = ""):
        """Saves the full Vision DSA engine snapshot atomically to disk."""
        target = (workspace_name or "").strip() or self._active_workspace_name or "default"
        try:
            meta = self.disk.save_workspace(self.engine, target)
            self._active_workspace_name = meta["workspace"]
            self._last_disk_saved_at = meta["savedAt"]
            return {
                "ok": True,
                "meta": meta,
                "message": (
                    f"Saved workspace '{meta['workspace']}' to disk "
                    f"({meta['commitsCount']} commits, {meta['uniqueBlobs']} CAS blobs, {meta['sizeBytes']}B)."
                ),
                "state": self.get_state(),
            }
        except DiskStoreError as exc:
            return {"ok": False, "message": str(exc), "state": self.get_state()}

    def disk_load(self, workspace_name: str = "default"):
        """Restores a saved workspace snapshot from disk into the active DSA engine."""
        target = (workspace_name or "").strip() or "default"
        try:
            meta = self.disk.load_workspace(self.engine, target)
            self._active_workspace_name = meta["workspace"]
            self._last_disk_saved_at = meta["savedAt"]
            self._remote_baseline_content = None
            return {
                "ok": True,
                "meta": meta,
                "message": (
                    f"Loaded workspace '{meta['workspace']}' from disk "
                    f"({meta['commitsCount']} commits, branch '{self.engine.branch}')."
                ),
                "state": self.get_state(),
            }
        except DiskStoreError as exc:
            return {"ok": False, "message": str(exc), "state": self.get_state()}

    def disk_list(self):
        """Returns all saved workspace snapshots currently stored on disk."""
        items = self.disk.list_workspaces()
        return {
            "ok": True,
            "workspaces": items,
            "message": f"Found {len(items)} saved local workspace(s).",
            "state": self.get_state(),
        }

    def disk_delete(self, workspace_name: str):
        """Deletes a saved workspace snapshot file from disk."""
        target = (workspace_name or "").strip()
        try:
            self.disk.delete_workspace(target)
            if self._active_workspace_name == target:
                self._last_disk_saved_at = None
            return {
                "ok": True,
                "message": f"Deleted saved workspace '{target}' from disk.",
                "state": self.get_state(),
            }
        except DiskStoreError as exc:
            return {"ok": False, "message": str(exc), "state": self.get_state()}

    def disk_set_auto_save(self, enabled: bool):
        """Enables or disables automatic persistence after commits/branches/stages."""
        self.auto_save_disk = bool(enabled)
        if self.auto_save_disk:
            self._auto_save_disk_if_enabled()
        return {
            "ok": True,
            "message": f"Local Disk Auto-Save {'ENABLED' if self.auto_save_disk else 'DISABLED'}.",
            "state": self.get_state(),
        }

    # -------------------------------------------------------------------------
    # Cryptographic Hashing & Integrity Verification (DJB2 / Optional SHA-256)
    # -------------------------------------------------------------------------

    def set_hash_mode(self, mode: str):
        """Switches CAS & WAL content fingerprinting between 'djb2' (40-hex) and 'sha256' (64-hex)."""
        ok, msg = self.engine.set_hash_algorithm(mode)
        if ok:
            self._auto_save_disk_if_enabled()
        return {
            "ok": ok,
            "message": msg,
            "state": self.get_state(),
        }

    def verify_integrity(self):
        """Cryptographically verifies every stored CAS blob & commit digest against its payload."""
        valid, checked, failed, msg = self.engine.verify_integrity()
        return {
            "ok": valid,
            "valid": valid,
            "checked": checked,
            "failed": failed,
            "message": msg,
            "state": self.get_state(),
        }

    # -------------------------------------------------------------------------
    # GitHub Live Sync API Methods
    # -------------------------------------------------------------------------

    def _sync_engine_to_github_branches(self, branch_names: list, default_branch: str) -> None:
        """Rebuilds local VersionControlEngine branch pointers to mirror GitHub branches."""
        author = self.gh.user["login"] if self.gh.is_connected and self.gh.user else "Vision User"
        self.engine = VersionControlEngine(author=author)
        active = default_branch if default_branch in branch_names else (branch_names[0] if branch_names else "main")

        # Ensure active branch exists and is checked out cleanly
        if active != "main" and not self.engine._branch_table.contains(active):
            self.engine.create_branch(active)
            self.engine.checkout_branch(active)
        for bname in branch_names:
            if not self.engine._branch_table.contains(bname):
                self.engine.create_branch(bname)
        if "main" not in branch_names and active != "main" and self.engine._branch_table.contains("main"):
            self.engine.delete_branch("main")

    def _refresh_remote_branch_view(self, load_active_file: bool = False) -> None:
        """Refreshes files & remote commits for the currently active GitHub repo & branch."""
        if not (self.gh.is_connected and self.gh.active_owner):
            return
        owner = self.gh.active_owner
        repo = self.gh.active_repo
        branch = self.engine.branch

        try:
            self._gh_files = self.gh.list_files(owner, repo, branch)
        except GitHubSyncError:
            self._gh_files = []

        try:
            self._gh_remote_commits = self.gh.list_commits(owner, repo, branch)
        except GitHubSyncError:
            self._gh_remote_commits = []

        if load_active_file:
            candidate = self.gh.active_file_path
            file_paths = [f["path"] for f in self._gh_files]
            if candidate and candidate in file_paths:
                self._load_remote_file_into_buffer(candidate)
            elif file_paths:
                # Prefer README.md or small code/text file if present
                preferred = next(
                    (p for p in file_paths if p.lower() == "readme.md"),
                    next((p for p in file_paths if p.endswith((".py", ".md", ".txt", ".js", ".html", ".json"))), file_paths[0]),
                )
                self._load_remote_file_into_buffer(preferred)
            else:
                self.gh.active_file_path = None
                self.gh.active_file_sha = None
                self._remote_baseline_content = ""
                self.engine.write_replace("", "Empty GitHub branch")

    def _load_remote_file_into_buffer(self, path: str) -> None:
        file_obj = self.gh.get_file_content(
            self.gh.active_owner, self.gh.active_repo, path, self.engine.branch
        )
        self._remote_baseline_content = file_obj["content"]
        self.engine.rollback_engine.set_buffer_direct(
            content=file_obj["content"],
            op_type=OperationType.CHECKOUT,
            description=f"Loaded {path} ({self.engine.branch})",
        )

    def gh_init(self):
        """Restores saved GitHub session (Keychain or 0600 config) without slowing startup."""
        cfg = self.gh.load_saved_config()
        saved_tok = cfg.get("token")
        if saved_tok:
            source = "keychain" if cfg.get("token_in_keychain") else (cfg.get("auth_source") or "config_file")
            try:
                self.gh.login_with_token(saved_tok, persist=False, auth_source=source)
                self._gh_repos = self.gh.list_repos()
                owner = cfg.get("active_owner")
                repo = cfg.get("active_repo")
                if owner and repo:
                    self.gh_select_repo(owner, repo)
                return {"ok": True, "message": f"Restored GitHub session (@{self.gh.user['login']}).", "state": self.get_state()}
            except GitHubSyncError:
                self.gh.clear_config()
        return {"ok": True, "message": "Sandbox mode active.", "state": self.get_state()}

    def gh_recheck_cli(self):
        """Re-scans local PATH/Homebrew for an authenticated GitHub CLI (`gh`) binary."""
        tok = GitHubSyncClient.detect_gh_cli_token()
        self._gh_cli_available = bool(tok)
        if tok:
            return {
                "ok": True,
                "message": "GitHub CLI (`gh`) detected! Click '1-Click Connect via GitHub CLI' to sign in.",
                "state": self.get_state(),
            }
        return {
            "ok": False,
            "message": "GitHub CLI (`gh`) not detected on this machine. Use Quick Token or Browser OAuth below.",
            "state": self.get_state(),
        }

    def gh_login_cli(self):
        """Logs in automatically using existing `gh auth token` credentials."""
        tok = GitHubSyncClient.detect_gh_cli_token()
        self._gh_cli_available = bool(tok)
        if not tok:
            return {
                "ok": False,
                "message": "No GitHub CLI login found. Paste a Personal Access Token or use Browser OAuth instead.",
                "state": self.get_state(),
            }
        return self.gh_login_token(tok, auth_source="gh_cli")

    def gh_login_token(self, token: str, auth_source: str = "pat"):
        """Authenticates with a GitHub Personal Access Token, verifies permissions, and loads repos."""
        try:
            user = self.gh.login_with_token(token, persist=True, auth_source=auth_source)
            self._gh_repos = self.gh.list_repos()
            storage_label = "macOS Keychain" if self.gh.storage_backend == "macos_keychain" else "local 0600 vault"
            return {
                "ok": True,
                "message": f"Connected to GitHub as @{user['login']} ({len(self._gh_repos)} repos loaded; saved in {storage_label})!",
                "state": self.get_state(),
            }
        except GitHubSyncError as exc:
            return {"ok": False, "message": str(exc), "state": self.get_state()}

    def gh_set_oauth_client_id(self, client_id: str):
        """Saves a custom GitHub OAuth App Client ID for RFC 8628 Browser Device Flow."""
        saved = self.gh.set_oauth_client_id(client_id)
        return {
            "ok": True,
            "message": f"Saved GitHub OAuth Client ID ({saved})." if saved else "Cleared custom OAuth Client ID.",
            "state": self.get_state(),
        }

    def gh_start_device_flow(self, client_id: str = ""):
        """Starts RFC 8628 GitHub Device Flow and returns the 8-char user code & verification URI."""
        try:
            clean_cid = (client_id or "").strip()
            if clean_cid and clean_cid != self.gh.get_oauth_client_id():
                self.gh.set_oauth_client_id(clean_cid)
            flow = self.gh.start_device_flow(client_id=clean_cid or None)
            return {
                "ok": True,
                "flow": flow,
                "message": f"Enter code {flow['user_code']} at {flow['verification_uri']} to authorize Vision.",
                "state": self.get_state(),
            }
        except GitHubSyncError as exc:
            return {"ok": False, "message": str(exc), "state": self.get_state()}

    def gh_poll_device_flow(self, device_code: str, client_id: str = ""):
        """Performs a single non-blocking poll tick for GitHub OAuth Device Flow completion."""
        try:
            res = self.gh.poll_device_flow(device_code=device_code, client_id=(client_id or "").strip() or None)
            if res.get("status") == "authorized":
                self._gh_repos = self.gh.list_repos()
                login = (res.get("user") or {}).get("login") or "GitHub User"
                storage_label = "macOS Keychain" if self.gh.storage_backend == "macos_keychain" else "local 0600 vault"
                return {
                    "ok": True,
                    "status": "authorized",
                    "message": f"Authorized via browser as @{login} ({len(self._gh_repos)} repos loaded; saved in {storage_label})!",
                    "state": self.get_state(),
                }
            return {
                "ok": True,
                "status": "pending",
                "slowDown": bool(res.get("slow_down")),
                "message": "Waiting for GitHub browser approval...",
            }
        except GitHubSyncError as exc:
            return {"ok": False, "status": "error", "message": str(exc), "state": self.get_state()}

    def gh_verify_connection(self):
        """Re-verifies active GitHub credentials, scopes, and API rate-limit quota."""
        if not self.gh.token:
            return {"ok": False, "message": "Not connected to GitHub.", "state": self.get_state()}
        try:
            user = self.gh.login_with_token(self.gh.token, persist=False, auth_source=self.gh.auth_source or "pat")
            self._gh_repos = self.gh.list_repos()
            diag = self.gh.get_auth_diagnostics()
            scopes_txt = ", ".join(diag["scopes"]) if diag["scopes"] else diag["tokenType"]
            rem = diag.get("rateLimitRemaining")
            lim = diag.get("rateLimitLimit")
            quota_txt = f"{rem}/{lim} API calls left" if rem is not None and lim is not None else "API healthy"
            return {
                "ok": True,
                "message": f"Verified @{user['login']} ({scopes_txt}) • {quota_txt}",
                "state": self.get_state(),
            }
        except GitHubSyncError as exc:
            return {"ok": False, "message": str(exc), "state": self.get_state()}

    def gh_logout(self):
        """Disconnects GitHub account and returns to Local DSA Sandbox."""
        self.gh.clear_config()
        self._gh_repos = []
        self._gh_files = []
        self._gh_remote_commits = []
        self._remote_baseline_content = None
        self.reset()
        return {"ok": True, "message": "Disconnected GitHub account. Switched to Local Sandbox.", "state": self.get_state()}

    def gh_list_repos(self):
        """Refreshes repositories from GitHub."""
        try:
            self._gh_repos = self.gh.list_repos()
            return {"ok": True, "message": f"Loaded {len(self._gh_repos)} repositories.", "state": self.get_state()}
        except GitHubSyncError as exc:
            return {"ok": False, "message": str(exc), "state": self.get_state()}

    def gh_select_repo(self, owner: str, repo: str):
        """Links Vision to a specific GitHub repository and loads its branches & files."""
        try:
            meta = self.gh.select_repo(owner, repo)
            branches = self.gh.list_branches(owner, repo)
            branch_names = [b["name"] for b in branches] or [meta.get("default_branch") or "main"]
            self._sync_engine_to_github_branches(branch_names, meta.get("default_branch") or "main")
            self._refresh_remote_branch_view(load_active_file=True)
            return {
                "ok": True,
                "message": f"Linked repo {meta['full_name']} ({len(branch_names)} branches synced).",
                "state": self.get_state(),
            }
        except GitHubSyncError as exc:
            return {"ok": False, "message": str(exc), "state": self.get_state()}

    def gh_create_repo(self, name: str, description: str = "", private: bool = False):
        """Creates a new repository directly on GitHub and switches Vision to it."""
        try:
            meta = self.gh.create_repo(name=name, description=description, private=private, auto_init=True)
            self._gh_repos = self.gh.list_repos()
            branches = self.gh.list_branches(meta["owner"], meta["name"])
            branch_names = [b["name"] for b in branches] or [meta.get("default_branch") or "main"]
            self._sync_engine_to_github_branches(branch_names, meta.get("default_branch") or "main")
            self._refresh_remote_branch_view(load_active_file=True)
            return {
                "ok": True,
                "message": f"Created & linked GitHub repo {meta['full_name']}!",
                "state": self.get_state(),
            }
        except GitHubSyncError as exc:
            return {"ok": False, "message": str(exc), "state": self.get_state()}

    def gh_open_file(self, path: str):
        """Loads a file from the active GitHub repo branch into the working buffer."""
        if not (self.gh.is_connected and self.gh.active_owner):
            return {"ok": False, "message": "Connect and select a GitHub repo first.", "state": self.get_state()}
        try:
            self._load_remote_file_into_buffer(path)
            return {
                "ok": True,
                "message": f"Opened {path} from {self.gh.active_full_name}@{self.engine.branch}.",
                "state": self.get_state(),
            }
        except GitHubSyncError as exc:
            return {"ok": False, "message": str(exc), "state": self.get_state()}

    def gh_create_file(self, path: str, initial_content: str = ""):
        """Targets a new file path in the active repo branch for the next commit/push."""
        clean_path = (path or "").strip().lstrip("/")
        if not clean_path:
            return {"ok": False, "message": "File path cannot be empty.", "state": self.get_state()}
        self.gh.active_file_path = clean_path
        self.gh.active_file_sha = None
        self._remote_baseline_content = ""
        content = initial_content if initial_content else f"# {clean_path}\n"
        self.engine.write_replace(content, f"Create {clean_path}")
        return {
            "ok": True,
            "message": f"Ready to edit & commit '{clean_path}' to {self.engine.branch}.",
            "state": self.get_state(),
        }

    def gh_set_auto_push(self, enabled: bool):
        self.auto_push_github = bool(enabled)
        return {
            "ok": True,
            "message": f"GitHub Auto-Push {'enabled' if self.auto_push_github else 'disabled (local DSA only)'}.",
            "state": self.get_state(),
        }

    def run_demo(self):
        from version_engine import run_demo_simulation
        # Create fresh demo run
        self.engine = VersionControlEngine(author="Demo Engineer")
        run_demo_simulation(self.engine)
        return {
            "ok": True,
            "message": "Automated walkthrough completed successfully.",
            "state": self.get_state()
        }

    def run_cli_command(self, cmd_line: str):
        cmd_line = cmd_line.strip()
        if not cmd_line:
            return {"ok": True, "output": "", "state": self.get_state()}

        parts = cmd_line.split(maxsplit=1)
        cmd = parts[0].lower()
        args = parts[1].strip() if len(parts) > 1 else ""

        if cmd == "help":
            out = "Available: write <text>, append <text>, undo, redo, stage, commit <msg>, branch [name], checkout <hash|branch>, merge <branch|--continue|--abort>, hash [djb2|sha256], verify, save [name], load [name], workspaces, log, diff, clear, reset, status"
            return {"ok": True, "output": out, "state": self.get_state()}

        elif cmd == "hash":
            if not args:
                mode_label = "SHA-256 (64-hex)" if self.engine.hash_algorithm == "sha256" else "DJB2 + Polynomial (40-hex)"
                return {"ok": True, "output": f"Active Hash Mode: {self.engine.hash_algorithm} ({mode_label})", "state": self.get_state()}
            res = self.set_hash_mode(args)
            return {"ok": res["ok"], "output": res["message"], "state": res["state"]}

        elif cmd == "verify":
            res = self.verify_integrity()
            return {"ok": res["ok"], "output": res["message"], "state": res["state"]}

        elif cmd == "save":
            res = self.disk_save(args)
            return {"ok": res["ok"], "output": res["message"], "state": res["state"]}

        elif cmd == "load":
            res = self.disk_load(args or self._active_workspace_name)
            return {"ok": res["ok"], "output": res["message"], "state": res["state"]}

        elif cmd == "workspaces":
            ws_list = self.disk.list_workspaces()
            if not ws_list:
                return {"ok": True, "output": f"No saved workspaces yet in {self.disk.base_dir}. Run 'save [name]'.", "state": self.get_state()}
            lines = [
                f"{'* ' if w['name'] == self._active_workspace_name else '  '}{w['name']:<18} [{w['branch']}] {w['commitsCount']} commits ({w['sizeBytes']}B) • {w['savedAt']}"
                for w in ws_list
            ]
            return {"ok": True, "output": "\n".join(lines), "state": self.get_state()}

        elif cmd == "merge":
            if not args:
                return {"ok": False, "output": "Usage: merge <branch> | merge --continue | merge --abort", "state": self.get_state()}
            if args == "--abort":
                res = self.abort_merge()
                return {"ok": res["ok"], "output": res["message"], "state": res["state"]}
            if args == "--continue":
                res = self.complete_merge()
                return {"ok": res["ok"], "output": res["message"], "state": res["state"]}
            res = self.merge_branch(args)
            return {"ok": res["ok"], "output": res["message"], "state": res["state"]}

        elif cmd == "branch" or cmd == "branches":
            if not args:
                # List branches
                lines = []
                for b in self.engine.list_branches():
                    prefix = "* " if b[2] else "  "
                    head_str = f"({b[1][:8]})" if b[1] else "(ROOT)"
                    lines.append(f"{prefix}{b[0]:<16} {head_str}")
                return {"ok": True, "output": "\n".join(lines), "state": self.get_state()}
            elif args.startswith("-d "):
                target = args[3:].strip()
                res = self.delete_branch(target)
                return {"ok": res["ok"], "output": res["message"], "state": res["state"]}
            elif args.startswith("-b "):
                target = args[3:].strip()
                res = self.create_branch(target)
                if res["ok"]:
                    sw = self.checkout_branch(target)
                    return {"ok": sw["ok"], "output": f"Created and switched to '{target}'.", "state": sw["state"]}
                return {"ok": res["ok"], "output": res["message"], "state": res["state"]}
            else:
                res = self.create_branch(args)
                return {"ok": res["ok"], "output": res["message"], "state": res["state"]}

        elif cmd == "write":
            if not args:
                return {"ok": False, "output": "Usage: write <text>", "state": self.get_state()}
            self.engine.write_replace(args, "CLI write")
            return {"ok": True, "output": f"Updated buffer ({len(args)} bytes).", "state": self.get_state()}

        elif cmd == "append":
            if not args:
                return {"ok": False, "output": "Usage: append <text>", "state": self.get_state()}
            prefix = "\n" if self.engine.working_buffer else ""
            self.engine.write_append(prefix + args, "CLI append")
            return {"ok": True, "output": f"Appended to buffer.", "state": self.get_state()}

        elif cmd == "undo":
            ok, rec, msg = self.engine.undo()
            return {"ok": ok, "output": msg, "state": self.get_state()}

        elif cmd == "redo":
            ok, rec, msg = self.engine.redo()
            return {"ok": ok, "output": msg, "state": self.get_state()}

        elif cmd == "stage":
            ok, staged, val, msg = self.engine.stage()
            return {"ok": ok, "output": msg if ok else f"Syntax Error: {val.error_message}", "state": self.get_state()}

        elif cmd == "commit":
            if not args:
                return {"ok": False, "output": "Usage: commit <message>", "state": self.get_state()}
            res = self.commit(args)
            return {"ok": res["ok"], "output": res["message"], "state": res["state"]}

        elif cmd == "checkout":
            if not args:
                return {"ok": False, "output": "Usage: checkout <commit_hash|branch>", "state": self.get_state()}
            res = self.checkout(args)
            return {"ok": res["ok"], "output": res["message"], "state": res["state"]}

        elif cmd == "diff":
            return {"ok": True, "output": self.get_diff_text(), "state": self.get_state()}

        elif cmd == "clear":
            self.engine.clear_buffer()
            return {"ok": True, "output": "Buffer cleared.", "state": self.get_state()}

        elif cmd == "reset":
            self.reset()
            return {"ok": True, "output": "Engine reset to root state.", "state": self.get_state()}

        elif cmd == "status":
            staged = self.engine.staging_buffer.queue_size
            head = self.engine.head_commit_id[:8] if self.engine.head_commit_id else "ROOT"
            out = f"Branch: {self.engine.branch} | HEAD: {head} | Staged: {staged} | Buffer: {len(self.engine.working_buffer)} B"
            return {"ok": True, "output": out, "state": self.get_state()}

        elif cmd == "update" or cmd == "check-update":
            upd = self.check_update()
            if upd.get("has_update"):
                return {
                    "ok": True,
                    "output": f"Update available: v{upd['latest_version']}! Visit: {upd['release_url']}",
                    "state": self.get_state()
                }
            return {"ok": True, "output": f"Vision is up to date (v{APP_VERSION}).", "state": self.get_state()}

        else:
            return {"ok": False, "output": f"Unknown command: '{cmd}'. Type 'help' for commands.", "state": self.get_state()}

    def _get_current_bundle_path(self):
        """Returns the current .app path on macOS or install dir on Windows when frozen."""
        if not getattr(sys, 'frozen', False):
            return None
        exe_path = os.path.abspath(sys.executable)
        if sys.platform == 'darwin' and ".app/Contents/" in exe_path:
            # e.g. /Applications/Vision.app/Contents/MacOS/Vision -> /Applications/Vision.app
            parts = exe_path.split(".app/Contents/")[0] + ".app"
            return parts
        if sys.platform.startswith('win'):
            return os.path.dirname(exe_path)
        return None

    @staticmethod
    def _probe_url_exists(url: str) -> bool:
        """Checks via HEAD whether a GitHub release asset URL exists."""
        try:
            req = urllib.request.Request(
                url, method="HEAD", headers={"User-Agent": "Vision-Desktop-App"}
            )
            with urllib.request.urlopen(req, timeout=8.0, context=_get_ssl_context()) as resp:
                return 200 <= resp.status < 400
        except Exception:
            return False

    def _build_update_payload(self, tag: str, release_title: str, release_url: str,
                              release_notes: str, mac_zip_url, dmg_url, win_url, source: str):
        has_newer = _parse_version_tuple(tag) > _parse_version_tuple(APP_VERSION)
        bundle_path = self._get_current_bundle_path()
        direct_zip_url = mac_zip_url if sys.platform == 'darwin' else (win_url if sys.platform.startswith('win') else None)
        return {
            "ok": True,
            "source": source,
            "has_update": has_newer,
            "current_version": APP_VERSION,
            "latest_version": tag,
            "release_title": release_title,
            "release_url": release_url,
            "release_notes": release_notes,
            "mac_zip_url": mac_zip_url,
            "mac_download_url": dmg_url,
            "win_download_url": win_url,
            "direct_zip_url": direct_zip_url,
            "can_self_update": bool(bundle_path and direct_zip_url),
            "platform": sys.platform,
        }

    def _check_update_via_web_redirect(self):
        """
        Rate-limit-free fallback: resolves github.com/<repo>/releases/latest redirect
        to /releases/tag/vX.Y.Z without consuming the 60/hr unauthenticated API quota.
        """
        web_latest_url = f"https://github.com/{GITHUB_REPO}/releases/latest"
        req = urllib.request.Request(
            web_latest_url, method="HEAD", headers={"User-Agent": "Vision-Desktop-App"}
        )
        with urllib.request.urlopen(req, timeout=10.0, context=_get_ssl_context()) as resp:
            final_url = resp.geturl()
        m = re.search(r"/releases/tag/v?([^/?#]+)", final_url)
        if not m:
            raise RuntimeError(f"Could not parse release tag from redirect: {final_url}")

        raw_tag = m.group(1)
        tag = raw_tag.lstrip("vV")
        base_dl = f"https://github.com/{GITHUB_REPO}/releases/download/v{tag}"

        mac_zip_candidate = f"{base_dl}/Vision-macOS-v{tag}.zip"
        dmg_candidate = f"{base_dl}/Vision-macOS-Installer.dmg"
        win_candidate = f"{base_dl}/Vision-Windows-x64.zip"

        # Probe only platform-relevant asset to avoid extra slow SSL handshakes
        if sys.platform == 'darwin':
            mac_zip_url = mac_zip_candidate if self._probe_url_exists(mac_zip_candidate) else None
            dmg_url = dmg_candidate if (not mac_zip_url and self._probe_url_exists(dmg_candidate)) else None
            win_url = None
        else:
            mac_zip_url = None
            dmg_url = None
            win_url = win_candidate if self._probe_url_exists(win_candidate) else None

        return self._build_update_payload(
            tag=tag,
            release_title=f"Vision v{tag}",
            release_url=final_url,
            release_notes="",
            mac_zip_url=mac_zip_url,
            dmg_url=dmg_url,
            win_url=win_url,
            source="web-redirect",
        )

    def check_update(self):
        """
        Queries GitHub Releases API (with automatic rate-limit-free web redirect fallback)
        to detect if a newer version is available.
        """
        override_url = os.environ.get("VISION_UPDATE_API_URL", "").strip()
        api_error = None
        try:
            url = override_url or f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
            headers = {
                "User-Agent": "Vision-Desktop-App",
                "Accept": "application/vnd.github.v3+json"
            }
            if self.gh.token and not override_url:
                headers["Authorization"] = f"Bearer {self.gh.token}"
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=10.0, context=_get_ssl_context()) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode('utf-8'))
                    tag = data.get("tag_name", "").lstrip("vV")
                    mac_zip_url = None
                    dmg_url = None
                    win_url = None
                    for asset in data.get("assets", []):
                        name = asset.get("name", "").lower()
                        dl_url = asset.get("browser_download_url")
                        if name.endswith(".zip") and ("mac" in name or "darwin" in name):
                            mac_zip_url = dl_url
                        elif name.endswith(".dmg"):
                            dmg_url = dl_url
                        elif name.endswith(".zip") and "win" in name:
                            win_url = dl_url

                    return self._build_update_payload(
                        tag=tag,
                        release_title=data.get("name", f"Vision v{tag}"),
                        release_url=data.get("html_url"),
                        release_notes=data.get("body", "")[:300],
                        mac_zip_url=mac_zip_url,
                        dmg_url=dmg_url,
                        win_url=win_url,
                        source="github-api",
                    )
        except Exception as exc:
            api_error = str(exc)

        if not override_url:
            try:
                return self._check_update_via_web_redirect()
            except Exception as web_exc:
                api_error = f"{api_error}; web fallback: {web_exc}"

        return {
            "ok": False,
            "has_update": False,
            "current_version": APP_VERSION,
            "latest_version": APP_VERSION,
            "error": api_error or "Unknown update check failure"
        }

    def _set_update_state(self, **kwargs):
        with self._update_lock:
            self._update_state.update(kwargs)

    def get_update_status(self):
        """Returns current background update download/extraction progress."""
        with self._update_lock:
            return {
                "status": self._update_state["status"],
                "percent": self._update_state["percent"],
                "message": self._update_state["message"],
                "version": self._update_state["version"],
                "ready": self._update_state["status"] == "ready",
            }

    def start_self_update(self, download_url: str, version: str):
        """
        Downloads and stages the update archive in the background (VS Code / Antigravity style).
        """
        if not _is_trusted_update_url(download_url):
            return {"ok": False, "message": "Untrusted or invalid update download URL blocked."}

        bundle_path = self._get_current_bundle_path()
        if not bundle_path:
            return {
                "ok": False,
                "message": "Running from source — open Vision.app to use binary self-update."
            }

        with self._update_lock:
            if self._update_state["status"] in ("downloading", "extracting"):
                return {"ok": True, "message": "Update already in progress."}
            self._update_state = {
                "status": "downloading",
                "percent": 0,
                "message": f"Connecting to GitHub for v{version}...",
                "version": version,
                "staged_target": None,
                "temp_dir": None,
            }

        def _worker():
            temp_dir = None
            try:
                temp_dir = tempfile.mkdtemp(prefix="vision_update_")
                archive_path = os.path.join(temp_dir, "update.zip")
                extract_dir = os.path.join(temp_dir, "extracted")
                os.makedirs(extract_dir, exist_ok=True)

                req = urllib.request.Request(download_url, headers={"User-Agent": "Vision-Desktop-App"})
                with urllib.request.urlopen(req, timeout=30, context=_get_ssl_context()) as resp:
                    if not _is_trusted_update_url(resp.geturl()):
                        raise RuntimeError("Update redirect pointed to untrusted host.")
                    total_size = int(resp.headers.get("Content-Length") or 0)
                    downloaded = 0
                    with open(archive_path, "wb") as out_f:
                        while True:
                            chunk = resp.read(65536)
                            if not chunk:
                                break
                            out_f.write(chunk)
                            downloaded += len(chunk)
                            pct = int((downloaded * 100) / total_size) if total_size > 0 else 50
                            self._set_update_state(
                                status="downloading",
                                percent=min(pct, 99),
                                message=f"Downloading Vision v{version}... ({min(pct, 99)}%)"
                            )

                self._set_update_state(
                    status="extracting",
                    percent=100,
                    message=f"Verifying & extracting Vision v{version}..."
                )
                _validate_zip_safe(archive_path)

                if sys.platform == 'darwin':
                    # ditto preserves macOS symlinks, permissions & bundle layout cleanly
                    subprocess.run(["ditto", "-x", "-k", archive_path, extract_dir], check=True)
                    staged_app = None
                    for root, dirs, _ in os.walk(extract_dir):
                        for d in dirs:
                            if d.endswith(".app"):
                                staged_app = os.path.join(root, d)
                                break
                        if staged_app:
                            break
                    if not staged_app:
                        raise RuntimeError("No .app bundle found inside update archive.")
                    staged_target = staged_app
                else:
                    with zipfile.ZipFile(archive_path, "r") as zf:
                        zf.extractall(extract_dir)
                    staged_exe_dir = None
                    for root, _, files in os.walk(extract_dir):
                        if any(f.lower() == "vision.exe" for f in files):
                            staged_exe_dir = root
                            break
                    if not staged_exe_dir:
                        raise RuntimeError("Vision.exe not found inside update archive.")
                    staged_target = staged_exe_dir

                self._set_update_state(
                    status="ready",
                    percent=100,
                    message=f"Vision v{version} ready! Click Restart to finish updating.",
                    staged_target=staged_target,
                    temp_dir=temp_dir,
                )
            except Exception as exc:
                if temp_dir and os.path.exists(temp_dir):
                    shutil.rmtree(temp_dir, ignore_errors=True)
                self._set_update_state(
                    status="error",
                    percent=0,
                    message=f"Update failed: {exc}",
                    staged_target=None,
                    temp_dir=None,
                )

        threading.Thread(target=_worker, daemon=True).start()
        return {"ok": True, "message": "Started background update download."}

    def apply_update_and_restart(self):
        """
        Spawns a detached helper process to swap the running bundle with the staged
        update once Vision exits, then relaunches the updated app automatically.
        """
        with self._update_lock:
            staged_target = self._update_state.get("staged_target")
            temp_dir = self._update_state.get("temp_dir")
            ready = self._update_state.get("status") == "ready"

        current_bundle = self._get_current_bundle_path()
        if not ready or not staged_target or not current_bundle or not os.path.exists(staged_target):
            return {"ok": False, "message": "No staged update ready to apply."}

        pid = os.getpid()

        if sys.platform == 'darwin':
            helper_script = os.path.join(temp_dir, "apply_update.sh")
            with open(helper_script, "w", encoding="utf-8") as f:
                f.write(
                    "#!/bin/bash\n"
                    f"PID={pid}\n"
                    f"OLD_APP={json.dumps(current_bundle)}\n"
                    f"NEW_APP={json.dumps(staged_target)}\n"
                    f"TEMP_DIR={json.dumps(temp_dir)}\n"
                    "for i in $(seq 1 60); do\n"
                    "  kill -0 \"$PID\" 2>/dev/null || break\n"
                    "  sleep 0.2\n"
                    "done\n"
                    "rm -rf \"$OLD_APP\"\n"
                    "ditto \"$NEW_APP\" \"$OLD_APP\"\n"
                    "xattr -cr \"$OLD_APP\" 2>/dev/null || true\n"
                    "open -n \"$OLD_APP\"\n"
                    "rm -rf \"$TEMP_DIR\"\n"
                )
            os.chmod(helper_script, 0o755)
            subprocess.Popen(
                ["/bin/bash", helper_script],
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        elif sys.platform.startswith('win'):
            helper_script = os.path.join(temp_dir, "apply_update.bat")
            exe_target = os.path.join(current_bundle, "Vision.exe")
            with open(helper_script, "w", encoding="utf-8") as f:
                f.write(
                    "@echo off\n"
                    "ping 127.0.0.1 -n 3 > nul\n"
                    f'robocopy "{staged_target}" "{current_bundle}" /E /IS /IT > nul\n'
                    f'start "" "{exe_target}"\n'
                    f'rmdir /S /Q "{temp_dir}"\n'
                )
            subprocess.Popen(
                ["cmd", "/c", helper_script],
                creationflags=getattr(subprocess, "DETACHED_PROCESS", 0),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            return {"ok": False, "message": "Self-restart updater only supported on macOS and Windows."}

        def _delayed_exit():
            try:
                if self.window is not None:
                    self.window.destroy()
            except Exception:
                pass
            os._exit(0)

        threading.Timer(0.35, _delayed_exit).start()
        return {"ok": True, "message": "Applying update and restarting Vision..."}

    def open_external_url(self, url: str):
        """Opens HTTP/HTTPS URLs safely in user's default browser."""
        clean = (url or "").strip()
        if not clean or any(ch in clean for ch in ("\r", "\n", "\x00", " ")):
            return {"ok": False}
        parsed = urllib.parse.urlparse(clean)
        if parsed.scheme in ("http", "https") and parsed.netloc:
            webbrowser.open(clean)
            return {"ok": True}
        return {"ok": False}


def get_html_path():
    """Resolves index.html whether running in dev mode or inside PyInstaller bundle."""
    if getattr(sys, 'frozen', False):
        base_dir = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))

    candidate = os.path.join(base_dir, 'index.html')
    if os.path.exists(candidate):
        return candidate

    # Fallback to current working directory
    cwd_candidate = os.path.join(os.getcwd(), 'index.html')
    if os.path.exists(cwd_candidate):
        return cwd_candidate

    return candidate


def set_macos_dock_icon():
    """Sets the macOS Dock icon dynamically at runtime using Cocoa/AppKit."""
    if sys.platform != 'darwin':
        return
    try:
        from AppKit import NSApplication, NSImage
        base_dir = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
        candidates = [
            os.path.join(base_dir, 'Vision.icns'),
            os.path.join(base_dir, 'assets', 'app_icon.png'),
            os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Vision.icns'),
            os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', 'app_icon.png'),
            os.path.join(os.getcwd(), 'Vision.icns'),
            os.path.join(os.getcwd(), 'assets', 'app_icon.png'),
        ]
        for p in candidates:
            if os.path.exists(p):
                ns_img = NSImage.alloc().initWithContentsOfFile_(p)
                if ns_img:
                    NSApplication.sharedApplication().setApplicationIconImage_(ns_img)
                    break
    except Exception:
        pass


def main():
    if "--version" in sys.argv:
        print(APP_VERSION)
        return
    if "--check-update" in sys.argv:
        bridge = VisionBridge()
        res = bridge.check_update()
        res["bundlePath"] = bridge._get_current_bundle_path()
        print(json.dumps(res, indent=2))
        return

    set_macos_dock_icon()
    bridge = VisionBridge()
    html_file = get_html_path()

    window = webview.create_window(
        title='Vision',
        url=html_file,
        js_api=bridge,
        width=1440,
        height=900,
        min_size=(1100, 700),
        resizable=True,
        text_select=True,
        background_color='#FDFBF7'
    )
    bridge.window = window
    # Re-apply dock icon once webview initializes
    set_macos_dock_icon()
    webview.start(debug=False)


if __name__ == '__main__':
    main()

