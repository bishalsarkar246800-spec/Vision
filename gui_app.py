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
import urllib.request
import webbrowser
import zipfile
import webview

try:
    import certifi  # Ensures PyInstaller bundles CA certs for HTTPS inside frozen apps
except ImportError:
    certifi = None

APP_VERSION = "1.2.0"
GITHUB_REPO = "bishalsarkar246800-spec/Vision"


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


class VisionBridge:
    """
    Exposed JS-Python API.
    All methods are directly callable from JavaScript via `window.pywebview.api.<method>()`.
    """

    def __init__(self):
        self.engine = VersionControlEngine(author="Vision User")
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
        self.engine.write_replace(self.initial_code, "Initial buffer load")

    def get_diff_text(self) -> str:
        head_id = self.engine.head_commit_id
        current = self.engine.working_buffer
        if head_id is None:
            return "Working buffer matches HEAD commit snapshot"
        head_commit = self.engine.get_commit_by_id(head_id)
        if not head_commit:
            return "Working buffer matches HEAD commit snapshot"
        head_content = self.engine.cas_storage.retrieve_payload(head_commit.blob_hash) or ""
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
            commits_list.append({
                "id": c.commit_id,
                "parent": c.parent_id or "ROOT",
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

        return {
            "appVersion": APP_VERSION,
            "isFrozen": bool(getattr(sys, 'frozen', False)),
            "buffer": self.engine.working_buffer,
            "diff": self.get_diff_text(),
            "head": self.engine.head_commit_id,
            "branch": self.engine.branch,
            "branches": branches_list,
            "undoStack": undo_list,
            "redoStack": redo_list,
            "stagingQueue": staging_list,
            "commits": commits_list,
            "telemetry": {
                "totalSnapshots": tele.total_commit_payloads,
                "uniqueBlobs": tele.unique_blobs,
                "dedupHits": tele.dedup_hits,
                "bytesSaved": tele.bytes_saved,
                "capacity": diag.capacity,
                "collisions": diag.collisions,
                "loadFactor": round(diag.load_factor, 3)
            },
            "buckets": buckets
        }

    def write(self, text: str, desc: str = "Editor update"):
        self.engine.write_replace(text, desc)
        return self.get_state()

    def update_buffer(self, text: str):
        self.engine.write_replace(text, "Live keystroke")
        return self.get_state()

    def stage(self):
        ok, staged, val, msg = self.engine.stage()
        return {
            "ok": ok,
            "message": msg if ok else f"Stage Rejected: {val.error_message}",
            "state": self.get_state()
        }

    def commit(self, message: str):
        ok, rec, msg = self.engine.commit(message)
        return {
            "ok": ok,
            "message": msg,
            "state": self.get_state()
        }

    def undo(self):
        ok, rec, msg = self.engine.undo()
        return {
            "ok": ok,
            "message": f"Undid: {rec.description}" if ok else msg,
            "state": self.get_state()
        }

    def redo(self):
        ok, rec, msg = self.engine.redo()
        return {
            "ok": ok,
            "message": f"Redid: {rec.description}" if ok else msg,
            "state": self.get_state()
        }

    def clear(self):
        self.engine.clear_buffer()
        return self.get_state()

    def reset(self):
        self.engine = VersionControlEngine(author="Vision User")
        self.engine.write_replace(self.initial_code, "Initial buffer load")
        return self.get_state()

    def checkout(self, commit_id: str):
        ok, rec, msg = self.engine.checkout(commit_id)
        return {
            "ok": ok,
            "message": msg,
            "state": self.get_state()
        }

    def create_branch(self, name: str):
        ok, msg = self.engine.create_branch(name)
        return {
            "ok": ok,
            "message": msg,
            "state": self.get_state()
        }

    def checkout_branch(self, name: str):
        ok, msg = self.engine.checkout_branch(name)
        return {
            "ok": ok,
            "message": msg,
            "state": self.get_state()
        }

    def delete_branch(self, name: str):
        ok, msg = self.engine.delete_branch(name)
        return {
            "ok": ok,
            "message": msg,
            "state": self.get_state()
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
            out = "Available: write <text>, append <text>, undo, redo, stage, commit <msg>, branch [name], checkout <hash|branch>, log, diff, clear, reset, status"
            return {"ok": True, "output": out, "state": self.get_state()}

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
                ok, msg = self.engine.delete_branch(target)
                return {"ok": ok, "output": msg, "state": self.get_state()}
            elif args.startswith("-b "):
                target = args[3:].strip()
                ok, msg = self.engine.create_branch(target)
                if ok:
                    self.engine.checkout_branch(target)
                    msg = f"Created and switched to branch '{target}'."
                return {"ok": ok, "output": msg, "state": self.get_state()}
            else:
                ok, msg = self.engine.create_branch(args)
                return {"ok": ok, "output": msg, "state": self.get_state()}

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
            ok, rec, msg = self.engine.commit(args)
            return {"ok": ok, "output": msg, "state": self.get_state()}

        elif cmd == "checkout":
            if not args:
                return {"ok": False, "output": "Usage: checkout <commit_hash>", "state": self.get_state()}
            ok, rec, msg = self.engine.checkout(args)
            return {"ok": ok, "output": msg, "state": self.get_state()}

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
            with urllib.request.urlopen(req, timeout=3.5, context=_get_ssl_context()) as resp:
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
        with urllib.request.urlopen(req, timeout=5.0, context=_get_ssl_context()) as resp:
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

        mac_zip_url = mac_zip_candidate if self._probe_url_exists(mac_zip_candidate) else None
        dmg_url = dmg_candidate if self._probe_url_exists(dmg_candidate) else None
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
            req = urllib.request.Request(url, headers={
                "User-Agent": "Vision-Desktop-App",
                "Accept": "application/vnd.github.v3+json"
            })
            with urllib.request.urlopen(req, timeout=4.5, context=_get_ssl_context()) as resp:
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
        local_test_allowed = bool(os.environ.get("VISION_UPDATE_API_URL")) and (
            download_url.startswith("http://127.0.0.1:") or download_url.startswith("http://localhost:")
        )
        if not download_url or not (download_url.startswith("https://") or local_test_allowed):
            return {"ok": False, "message": "Invalid update download URL."}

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
                    message=f"Extracting Vision v{version}..."
                )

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
        """Opens URL in user's default browser."""
        if url and (url.startswith("http://") or url.startswith("https://")):
            webbrowser.open(url)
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

