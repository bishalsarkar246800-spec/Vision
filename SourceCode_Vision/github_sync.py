"""
===============================================================================
Vision GitHub Sync Client — Live Repository, Branch & Commit Integration
===============================================================================
Connects Vision directly to the user's real GitHub account over HTTPS using
GitHub REST API v3 (zero third-party HTTP dependencies; uses bundled certifi).
Supports:
  - Token login (Classic PAT & Fine-Grained PAT) + scope/rate-limit inspection
  - RFC 8628 GitHub OAuth Device Flow (browser 8-char code sign-in)
  - Automatic GitHub CLI (`gh auth token`) detection
  - Encrypted macOS Keychain storage (with 0600 JSON fallback)
  - Listing & switching between user repositories
  - Creating brand-new GitHub repositories directly from Vision
  - Creating/switching/deleting real branches on GitHub
  - Reading repo files into Vision's editor and pushing real commits
===============================================================================
"""

import base64
import json
import os
import re
import shlex
import shutil
import ssl
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

try:
    import certifi
except ImportError:
    certifi = None


GITHUB_API_BASE = "https://api.github.com"
GITHUB_DEVICE_CODE_URL = "https://github.com/login/device/code"
GITHUB_OAUTH_TOKEN_URL = "https://github.com/login/oauth/access_token"
DEFAULT_OAUTH_CLIENT_ID = os.environ.get("VISION_GITHUB_CLIENT_ID", "").strip()
KEYCHAIN_SERVICE = "VisionGitHubSync"
KEYCHAIN_ACCOUNT = "vision-default-user"
CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".vision_github_config.json")
_TOKEN_REDACT_RE = re.compile(r"(gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+|Bearer\s+\S+)")


def redact_secrets(text: str) -> str:
    """Masks GitHub token prefixes or Bearer headers before surfacing logs or errors."""
    if not text:
        return ""
    return _TOKEN_REDACT_RE.sub(lambda m: m.group(0)[:6] + "***REDACTED***", str(text))


def sanitize_repo_path(path: str) -> str:
    """Normalizes and validates a repository-relative path against traversal attacks."""
    raw = (path or "").strip()
    if not raw or "\x00" in raw or "\r" in raw or "\n" in raw:
        raise GitHubSyncError("Invalid repository file path.")
    clean = raw.lstrip("/").replace("\\", "/")
    parts = [p for p in clean.split("/") if p]
    if not parts or any(p in (".", "..") for p in parts):
        raise GitHubSyncError("Invalid repository file path: directory traversal ('..') is not allowed.")
    return "/".join(parts)


def _get_ssl_context() -> ssl.SSLContext:
    """Returns SSL context using bundled certifi or macOS system certs."""
    if certifi is not None:
        ca_path = certifi.where()
        if ca_path and os.path.exists(ca_path):
            return ssl.create_default_context(cafile=ca_path)
    if os.path.exists("/etc/ssl/cert.pem"):
        return ssl.create_default_context(cafile="/etc/ssl/cert.pem")
    return ssl.create_default_context()


class GitHubSyncError(Exception):
    """Raised when a GitHub API request fails."""


class GitHubSyncClient:
    """Stateful GitHub REST API v3 client for Vision Desktop."""

    def __init__(self, config_path: str = CONFIG_PATH, use_keychain: Optional[bool] = None) -> None:
        self.config_path: str = config_path
        self.use_keychain: bool = (
            (sys.platform == "darwin" and config_path == CONFIG_PATH)
            if use_keychain is None
            else bool(use_keychain)
        )
        self.token: Optional[str] = None
        self.user: Optional[Dict[str, Any]] = None
        self.active_owner: Optional[str] = None
        self.active_repo: Optional[str] = None
        self.active_repo_meta: Optional[Dict[str, Any]] = None
        self.active_file_path: Optional[str] = None
        self.active_file_sha: Optional[str] = None
        self.auth_source: str = "none"
        self.token_type: str = "unknown"
        self.token_scopes: List[str] = []
        self.rate_limit_remaining: Optional[int] = None
        self.rate_limit_limit: Optional[int] = None
        self.oauth_client_id: str = DEFAULT_OAUTH_CLIENT_ID
        self.storage_backend: str = "config_file"
        self._last_response_headers: Dict[str, str] = {}

    @property
    def is_connected(self) -> bool:
        return bool(self.token and self.user)

    @property
    def active_full_name(self) -> Optional[str]:
        if self.active_owner and self.active_repo:
            return f"{self.active_owner}/{self.active_repo}"
        return None

    @staticmethod
    def classify_token(token: str) -> str:
        """Identifies GitHub token format from standard prefixes without rejecting custom test strings."""
        tok = (token or "").strip()
        if tok.startswith("ghp_"):
            return "classic"
        if tok.startswith("github_pat_"):
            return "fine-grained"
        if tok.startswith("gho_"):
            return "oauth"
        if tok.startswith("ghu_") or tok.startswith("ghs_"):
            return "github-app"
        return "custom"

    # -------------------------------------------------------------------------
    # OS Keychain Helpers (macOS) + Config & Token Persistence
    # -------------------------------------------------------------------------

    def _keychain_available(self) -> bool:
        return bool(self.use_keychain and sys.platform == "darwin" and os.path.exists("/usr/bin/security"))

    def _keychain_save(self, token: str) -> bool:
        if not self._keychain_available() or not token:
            return False
        if any(ch in token for ch in ("\r", "\n", "\x00")):
            return False
        try:
            # Pass credential over stdin (`security -i`) so the secret never appears in `ps` process argv
            script_line = (
                f"add-generic-password -U "
                f"-a {shlex.quote(KEYCHAIN_ACCOUNT)} "
                f"-s {shlex.quote(KEYCHAIN_SERVICE)} "
                f"-w {shlex.quote(token)}\n"
            )
            proc = subprocess.run(
                ["/usr/bin/security", "-i"],
                input=script_line,
                capture_output=True,
                text=True,
                timeout=5,
            )
            return proc.returncode == 0
        except Exception:
            return False

    def _keychain_load(self) -> Optional[str]:
        if not self._keychain_available():
            return None
        try:
            proc = subprocess.run(
                [
                    "/usr/bin/security",
                    "find-generic-password",
                    "-a",
                    KEYCHAIN_ACCOUNT,
                    "-s",
                    KEYCHAIN_SERVICE,
                    "-w",
                ],
                capture_output=True,
                text=True,
                timeout=5,
            )
            tok = (proc.stdout or "").strip()
            return tok if proc.returncode == 0 and tok else None
        except Exception:
            return None

    def _keychain_delete(self) -> None:
        if not self._keychain_available():
            return
        try:
            subprocess.run(
                [
                    "/usr/bin/security",
                    "delete-generic-password",
                    "-a",
                    KEYCHAIN_ACCOUNT,
                    "-s",
                    KEYCHAIN_SERVICE,
                ],
                capture_output=True,
                text=True,
                timeout=5,
            )
        except Exception:
            pass

    def get_oauth_client_id(self) -> str:
        return (self.oauth_client_id or DEFAULT_OAUTH_CLIENT_ID).strip()

    def set_oauth_client_id(self, client_id: str) -> str:
        clean = (client_id or "").strip()
        self.oauth_client_id = clean
        self.save_config()
        return clean

    def save_config(self) -> None:
        """Persists token in OS Keychain when available (0600 file fallback) and saves non-secret repo settings."""
        stored_in_keychain = False
        if self.token and self._keychain_save(self.token):
            stored_in_keychain = True
            self.storage_backend = "macos_keychain"
        else:
            self.storage_backend = "config_file"

        data: Dict[str, Any] = {
            "token": None if stored_in_keychain else self.token,
            "token_in_keychain": stored_in_keychain,
            "active_owner": self.active_owner,
            "active_repo": self.active_repo,
            "auth_source": self.auth_source,
            "oauth_client_id": self.oauth_client_id or "",
        }
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            os.chmod(self.config_path, 0o600)
        except Exception:
            pass

    def load_saved_config(self) -> Dict[str, Any]:
        """Reads saved GitHub config and resolves token from OS Keychain if stored securely."""
        cfg: Dict[str, Any] = {}
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f) or {}
            except Exception:
                cfg = {}

        if cfg.get("oauth_client_id"):
            self.oauth_client_id = str(cfg["oauth_client_id"]).strip()

        if cfg.get("token_in_keychain") and not cfg.get("token"):
            kc_tok = self._keychain_load()
            if kc_tok:
                cfg["token"] = kc_tok
                self.storage_backend = "macos_keychain"
        elif cfg.get("token"):
            self.storage_backend = "config_file"
        return cfg

    def clear_config(self) -> None:
        """Clears persisted credentials and resets connection state (preserves saved OAuth client ID if set)."""
        preserved_client_id = (self.oauth_client_id or "").strip()
        self.token = None
        self.user = None
        self.active_owner = None
        self.active_repo = None
        self.active_repo_meta = None
        self.active_file_path = None
        self.active_file_sha = None
        self.auth_source = "none"
        self.token_type = "unknown"
        self.token_scopes = []
        self.rate_limit_remaining = None
        self.rate_limit_limit = None
        self._keychain_delete()

        if preserved_client_id and preserved_client_id != DEFAULT_OAUTH_CLIENT_ID:
            try:
                with open(self.config_path, "w", encoding="utf-8") as f:
                    json.dump({"oauth_client_id": preserved_client_id}, f, indent=2)
                os.chmod(self.config_path, 0o600)
            except Exception:
                pass
        elif os.path.exists(self.config_path):
            try:
                os.remove(self.config_path)
            except Exception:
                pass

    @staticmethod
    def detect_gh_cli_token() -> Optional[str]:
        """Attempts to read an existing authenticated token from GitHub CLI (`gh`)."""
        candidates = []
        which_gh = shutil.which("gh")
        if which_gh:
            candidates.append(which_gh)
        for p in ("/opt/homebrew/bin/gh", "/usr/local/bin/gh", "/usr/bin/gh"):
            if p not in candidates and os.path.exists(p):
                candidates.append(p)

        for gh_bin in candidates:
            try:
                proc = subprocess.run(
                    [gh_bin, "auth", "token"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                tok = (proc.stdout or "").strip()
                if proc.returncode == 0 and tok:
                    return tok
            except Exception:
                continue
        return None

    # -------------------------------------------------------------------------
    # Core HTTP Helper
    # -------------------------------------------------------------------------

    def _request(
        self,
        method: str,
        endpoint: str,
        body: Optional[Dict[str, Any]] = None,
        token_override: Optional[str] = None,
    ) -> Any:
        tok = token_override or self.token
        if not tok:
            raise GitHubSyncError("Not authenticated with GitHub.")
        if any(ch in tok for ch in ("\r", "\n", "\x00")):
            raise GitHubSyncError("Invalid token: control characters are not allowed.")

        if endpoint.startswith("https://"):
            if not endpoint.startswith(GITHUB_API_BASE + "/"):
                raise GitHubSyncError("Blocked request to untrusted API origin.")
            url = endpoint
        else:
            rel = endpoint if endpoint.startswith("/") else f"/{endpoint}"
            url = f"{GITHUB_API_BASE}{rel}"
        headers = {
            "Authorization": f"Bearer {tok}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "Vision-Desktop-App",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        data_bytes = None
        if body is not None:
            data_bytes = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"

        req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method.upper())
        try:
            with urllib.request.urlopen(req, timeout=12, context=_get_ssl_context()) as resp:
                hdrs = {k.lower(): v for k, v in resp.headers.items()}
                self._last_response_headers = hdrs
                if "x-ratelimit-remaining" in hdrs:
                    try:
                        self.rate_limit_remaining = int(hdrs["x-ratelimit-remaining"])
                    except ValueError:
                        pass
                if "x-ratelimit-limit" in hdrs:
                    try:
                        self.rate_limit_limit = int(hdrs["x-ratelimit-limit"])
                    except ValueError:
                        pass
                raw = resp.read().decode("utf-8")
                if not raw:
                    return {}
                return json.loads(raw)
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8")
                parsed = json.loads(err_body)
                msg = parsed.get("message") or err_body
                if isinstance(parsed.get("errors"), list) and parsed["errors"]:
                    first = parsed["errors"][0]
                    if isinstance(first, dict) and first.get("message"):
                        msg = f"{msg}: {first['message']}"
            except Exception:
                msg = err_body or exc.reason
            if exc.code == 401:
                msg = f"{msg} — Token may be invalid or expired. Generate a fresh token with 'repo' scope."
            raise GitHubSyncError(f"GitHub API ({exc.code}): {redact_secrets(msg)}") from exc
        except Exception as exc:
            raise GitHubSyncError(f"Network error: {redact_secrets(str(exc))}") from exc

    def _post_oauth_form(self, url: str, params: Dict[str, str]) -> Dict[str, Any]:
        """Executes form-encoded POST against GitHub OAuth endpoints (RFC 8628 Device Flow)."""
        encoded = urllib.parse.urlencode(params).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=encoded,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/x-www-form-urlencoded",
                "User-Agent": "Vision-Desktop-App",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=12, context=_get_ssl_context()) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8")
                parsed = json.loads(err_body)
                msg = parsed.get("error_description") or parsed.get("error") or err_body
            except Exception:
                msg = err_body or str(exc.reason)
            raise GitHubSyncError(f"GitHub OAuth ({exc.code}): {redact_secrets(msg)}") from exc
        except Exception as exc:
            raise GitHubSyncError(f"Network error during OAuth: {redact_secrets(str(exc))}") from exc

    # -------------------------------------------------------------------------
    # Authentication & Diagnostics
    # -------------------------------------------------------------------------

    def login_with_token(
        self,
        token: str,
        persist: bool = True,
        auth_source: str = "pat",
    ) -> Dict[str, Any]:
        """Validates a GitHub token via GET /user, checks scopes/quota, and caches profile."""
        clean_tok = (token or "").strip()
        if not clean_tok:
            raise GitHubSyncError("Token cannot be empty.")
        if any(ch in clean_tok for ch in ("\r", "\n", "\x00")):
            raise GitHubSyncError("Invalid token format: control characters are not allowed.")

        self._last_response_headers = {}
        user_data = self._request("GET", "/user", token_override=clean_tok)
        hdrs = dict(self._last_response_headers)

        scopes: List[str] = []
        if "x-oauth-scopes" in hdrs:
            raw_scopes = hdrs.get("x-oauth-scopes") or ""
            scopes = [s.strip() for s in raw_scopes.split(",") if s.strip()]
            if "repo" not in scopes and "public_repo" not in scopes:
                raise GitHubSyncError(
                    f"Token is missing required 'repo' permission (granted scopes: {', '.join(scopes) or 'none'}). "
                    "Please create a token with 'repo' checked so Vision can manage repos and push commits."
                )

        self.token = clean_tok
        self.auth_source = auth_source or "pat"
        self.token_type = self.classify_token(clean_tok)
        self.token_scopes = scopes
        self.user = {
            "login": user_data.get("login"),
            "name": user_data.get("name") or user_data.get("login"),
            "avatar_url": user_data.get("avatar_url"),
            "html_url": user_data.get("html_url"),
        }
        if persist:
            self.save_config()
        return self.user

    def start_device_flow(
        self,
        client_id: Optional[str] = None,
        scope: str = "repo read:user",
    ) -> Dict[str, Any]:
        """Initiates GitHub OAuth 2.0 Device Authorization Grant (RFC 8628)."""
        cid = (client_id or self.get_oauth_client_id()).strip()
        if not cid:
            raise GitHubSyncError(
                "No OAuth App Client ID is configured. Enter a GitHub OAuth Client ID or use Quick Token Setup."
            )
        resp = self._post_oauth_form(
            GITHUB_DEVICE_CODE_URL,
            {"client_id": cid, "scope": scope},
        )
        if resp.get("error"):
            raise GitHubSyncError(resp.get("error_description") or resp["error"])
        if not resp.get("device_code") or not resp.get("user_code"):
            raise GitHubSyncError("Unexpected OAuth device-code response from GitHub.")
        raw_uri = (resp.get("verification_uri") or "https://github.com/login/device").strip()
        parsed_uri = urllib.parse.urlparse(raw_uri)
        if parsed_uri.scheme != "https" or parsed_uri.netloc.lower() not in ("github.com", "www.github.com"):
            raw_uri = "https://github.com/login/device"
        return {
            "device_code": resp["device_code"],
            "user_code": resp["user_code"],
            "verification_uri": raw_uri,
            "expires_in": int(resp.get("expires_in") or 900),
            "interval": int(resp.get("interval") or 5),
        }

    def poll_device_flow(self, device_code: str, client_id: Optional[str] = None) -> Dict[str, Any]:
        """Polls GitHub OAuth access_token endpoint once for device-code completion."""
        cid = (client_id or self.get_oauth_client_id()).strip()
        if not cid:
            raise GitHubSyncError("No OAuth App Client ID configured.")
        if not (device_code or "").strip():
            raise GitHubSyncError("Missing device_code for OAuth polling.")

        resp = self._post_oauth_form(
            GITHUB_OAUTH_TOKEN_URL,
            {
                "client_id": cid,
                "device_code": device_code.strip(),
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            },
        )
        access_token = (resp.get("access_token") or "").strip()
        if access_token:
            user = self.login_with_token(access_token, persist=True, auth_source="oauth_device")
            return {"status": "authorized", "user": user}

        err = resp.get("error") or ""
        if err == "authorization_pending":
            return {"status": "pending", "slow_down": False}
        if err == "slow_down":
            return {"status": "pending", "slow_down": True}
        if err == "expired_token":
            raise GitHubSyncError("Device verification code expired. Start Browser Sign-In again.")
        if err == "access_denied":
            raise GitHubSyncError("Authorization was cancelled in the browser.")
        raise GitHubSyncError(resp.get("error_description") or err or "OAuth polling failed.")

    def get_auth_diagnostics(self) -> Dict[str, Any]:
        """Returns non-secret authentication, scope, storage, and quota diagnostics for the UI."""
        cid = self.get_oauth_client_id()
        return {
            "authSource": self.auth_source,
            "tokenType": self.token_type,
            "scopes": list(self.token_scopes),
            "rateLimitRemaining": self.rate_limit_remaining,
            "rateLimitLimit": self.rate_limit_limit,
            "storageBackend": self.storage_backend,
            "oauthClientId": cid,
            "oauthConfigured": bool(cid),
        }

    # -------------------------------------------------------------------------
    # Repositories
    # -------------------------------------------------------------------------

    def list_repos(self, per_page: int = 100) -> List[Dict[str, Any]]:
        """Lists repositories accessible to the authenticated GitHub user."""
        raw = self._request(
            "GET",
            f"/user/repos?sort=updated&per_page={per_page}&affiliation=owner,collaborator,organization_member",
        )
        repos: List[Dict[str, Any]] = []
        for r in raw:
            owner_obj = r.get("owner") or {}
            repos.append({
                "id": r.get("id"),
                "name": r.get("name"),
                "full_name": r.get("full_name"),
                "owner": owner_obj.get("login"),
                "private": bool(r.get("private")),
                "default_branch": r.get("default_branch") or "main",
                "description": r.get("description") or "",
                "html_url": r.get("html_url"),
                "updated_at": r.get("updated_at"),
            })
        return repos

    def create_repo(
        self,
        name: str,
        description: str = "",
        private: bool = False,
        auto_init: bool = True,
    ) -> Dict[str, Any]:
        """Creates a new repository under the authenticated GitHub account."""
        clean_name = (name or "").strip()
        if not clean_name:
            raise GitHubSyncError("Repository name cannot be empty.")

        payload = {
            "name": clean_name,
            "description": (description or "").strip(),
            "private": bool(private),
            "auto_init": bool(auto_init),
        }
        r = self._request("POST", "/user/repos", body=payload)
        owner_obj = r.get("owner") or {}
        repo_info = {
            "id": r.get("id"),
            "name": r.get("name"),
            "full_name": r.get("full_name"),
            "owner": owner_obj.get("login"),
            "private": bool(r.get("private")),
            "default_branch": r.get("default_branch") or "main",
            "description": r.get("description") or "",
            "html_url": r.get("html_url"),
        }
        self.select_repo(repo_info["owner"], repo_info["name"], repo_info)
        return repo_info

    def select_repo(
        self, owner: str, repo: str, meta: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Switches active linked repository and resets active file pointer."""
        if meta is None:
            r = self._request("GET", f"/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(repo)}")
            owner_obj = r.get("owner") or {}
            meta = {
                "id": r.get("id"),
                "name": r.get("name"),
                "full_name": r.get("full_name"),
                "owner": owner_obj.get("login"),
                "private": bool(r.get("private")),
                "default_branch": r.get("default_branch") or "main",
                "description": r.get("description") or "",
                "html_url": r.get("html_url"),
            }
        self.active_owner = meta["owner"]
        self.active_repo = meta["name"]
        self.active_repo_meta = meta
        self.active_file_path = None
        self.active_file_sha = None
        self.save_config()
        return meta

    # -------------------------------------------------------------------------
    # Branches
    # -------------------------------------------------------------------------

    def list_branches(self, owner: str, repo: str) -> List[Dict[str, str]]:
        """Lists all branches and their head commit SHAs for a repository."""
        raw = self._request(
            "GET",
            f"/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(repo)}/branches?per_page=100",
        )
        return [
            {
                "name": b.get("name"),
                "sha": (b.get("commit") or {}).get("sha"),
            }
            for b in raw
            if b.get("name")
        ]

    def create_branch(
        self,
        owner: str,
        repo: str,
        new_branch: str,
        from_branch: Optional[str] = None,
        base_sha: Optional[str] = None,
    ) -> Dict[str, str]:
        """Creates a real branch ref on GitHub pointing to base_sha or from_branch HEAD."""
        clean_new = (new_branch or "").strip()
        if not clean_new:
            raise GitHubSyncError("Branch name cannot be empty.")

        o = urllib.parse.quote(owner)
        r = urllib.parse.quote(repo)

        if not base_sha:
            ref_branch = from_branch or (self.active_repo_meta or {}).get("default_branch") or "main"
            try:
                ref_data = self._request(
                    "GET", f"/repos/{o}/{r}/git/ref/heads/{urllib.parse.quote(ref_branch, safe='')}"
                )
                base_sha = (ref_data.get("object") or {}).get("sha")
            except GitHubSyncError:
                branches = self.list_branches(owner, repo)
                if not branches:
                    raise GitHubSyncError("Repository has no commits yet — initialize README first.")
                base_sha = branches[0]["sha"]

        created = self._request(
            "POST",
            f"/repos/{o}/{r}/git/refs",
            body={"ref": f"refs/heads/{clean_new}", "sha": base_sha},
        )
        return {
            "name": clean_new,
            "sha": (created.get("object") or {}).get("sha") or base_sha,
        }

    def delete_branch(self, owner: str, repo: str, branch_name: str) -> None:
        """Deletes a branch ref on GitHub."""
        o = urllib.parse.quote(owner)
        r = urllib.parse.quote(repo)
        b = urllib.parse.quote(branch_name, safe="")
        self._request("DELETE", f"/repos/{o}/{r}/git/refs/heads/{b}")

    # -------------------------------------------------------------------------
    # Files & Commits
    # -------------------------------------------------------------------------

    def list_files(self, owner: str, repo: str, branch: str, limit: int = 120) -> List[Dict[str, Any]]:
        """Lists blob files in the given branch via Git Trees API."""
        o = urllib.parse.quote(owner)
        r = urllib.parse.quote(repo)
        b = urllib.parse.quote(branch, safe="")
        try:
            tree_data = self._request("GET", f"/repos/{o}/{r}/git/trees/{b}?recursive=1")
            files: List[Dict[str, Any]] = []
            for item in tree_data.get("tree", []):
                if item.get("type") == "blob":
                    files.append({
                        "path": item.get("path"),
                        "size": item.get("size", 0),
                        "sha": item.get("sha"),
                    })
                    if len(files) >= limit:
                        break
            return files
        except GitHubSyncError as exc:
            if "409" in str(exc) or "empty" in str(exc).lower():
                return []
            raise

    def get_file_content(self, owner: str, repo: str, path: str, branch: str) -> Dict[str, Any]:
        """Reads UTF-8 file contents and blob SHA from a GitHub branch."""
        safe_path = sanitize_repo_path(path)
        o = urllib.parse.quote(owner)
        r = urllib.parse.quote(repo)
        p = urllib.parse.quote(safe_path, safe="/")
        b = urllib.parse.quote(branch)
        data = self._request("GET", f"/repos/{o}/{r}/contents/{p}?ref={b}")
        raw_b64 = data.get("content", "")
        try:
            text = base64.b64decode(raw_b64).decode("utf-8")
        except UnicodeDecodeError as exc:
            raise GitHubSyncError(f"Binary file '{safe_path}' cannot be loaded into text editor.") from exc

        self.active_file_path = safe_path
        self.active_file_sha = data.get("sha")
        return {
            "path": data.get("path", safe_path),
            "sha": data.get("sha"),
            "size": data.get("size", len(text)),
            "content": text,
            "html_url": data.get("html_url"),
        }

    def push_file_commit(
        self,
        owner: str,
        repo: str,
        path: str,
        branch: str,
        content: str,
        message: str,
        sha: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Creates or updates a file on GitHub, creating a real commit on `branch`."""
        try:
            clean_path = sanitize_repo_path(path)
        except GitHubSyncError:
            raise GitHubSyncError("Select or enter a valid file path before pushing to GitHub.")

        o = urllib.parse.quote(owner)
        r = urllib.parse.quote(repo)
        p = urllib.parse.quote(clean_path, safe="/")

        # Auto-lookup latest SHA if not supplied so updates don't hit 422 missing-sha
        target_sha = sha
        if target_sha is None:
            try:
                existing = self._request(
                    "GET", f"/repos/{o}/{r}/contents/{p}?ref={urllib.parse.quote(branch)}"
                )
                if isinstance(existing, dict):
                    target_sha = existing.get("sha")
            except GitHubSyncError:
                target_sha = None

        encoded = base64.b64encode((content or "").encode("utf-8")).decode("ascii")
        payload: Dict[str, Any] = {
            "message": message or f"Update {clean_path} via Vision",
            "content": encoded,
            "branch": branch,
        }
        if target_sha:
            payload["sha"] = target_sha

        resp = self._request("PUT", f"/repos/{o}/{r}/contents/{p}", body=payload)
        new_content = resp.get("content") or {}
        commit_obj = resp.get("commit") or {}
        self.active_file_path = clean_path
        self.active_file_sha = new_content.get("sha")
        return {
            "sha": commit_obj.get("sha"),
            "html_url": commit_obj.get("html_url"),
            "file_sha": new_content.get("sha"),
            "path": clean_path,
            "branch": branch,
        }

    def list_commits(self, owner: str, repo: str, branch: str, per_page: int = 20) -> List[Dict[str, Any]]:
        """Fetches recent commits for a GitHub repository branch."""
        o = urllib.parse.quote(owner)
        r = urllib.parse.quote(repo)
        b = urllib.parse.quote(branch)
        try:
            raw = self._request("GET", f"/repos/{o}/{r}/commits?sha={b}&per_page={per_page}")
        except GitHubSyncError as exc:
            if "409" in str(exc) or "empty" in str(exc).lower():
                return []
            raise

        commits: List[Dict[str, Any]] = []
        for item in raw:
            c = item.get("commit") or {}
            author = c.get("author") or {}
            parents = item.get("parents") or []
            commits.append({
                "id": item.get("sha") or "",
                "parent": parents[0].get("sha") if parents else "ROOT",
                "message": (c.get("message") or "").splitlines()[0],
                "author": author.get("name") or ((item.get("author") or {}).get("login") or "GitHub"),
                "date": author.get("date") or "",
                "branch": branch,
                "html_url": item.get("html_url"),
                "remote": True,
            })
        return commits

    def merge_branches(
        self,
        owner: str,
        repo: str,
        base_branch: str,
        head_branch: str,
        commit_message: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Merges `head_branch` into `base_branch` directly on GitHub via POST /merges."""
        o = urllib.parse.quote(owner)
        r = urllib.parse.quote(repo)
        payload = {
            "base": base_branch,
            "head": head_branch,
            "commit_message": commit_message or f"Merge branch '{head_branch}' into '{base_branch}' via Vision",
        }
        try:
            resp = self._request("POST", f"/repos/{o}/{r}/merges", body=payload)
            if not resp:
                return {"status": "up_to_date", "sha": None}
            return {
                "status": "merged",
                "sha": resp.get("sha"),
                "html_url": resp.get("html_url"),
            }
        except GitHubSyncError as exc:
            if "409" in str(exc) or "conflict" in str(exc).lower():
                return {"status": "conflict", "message": str(exc)}
            raise

    def get_compare_merge_base(
        self, owner: str, repo: str, base_branch: str, head_branch: str
    ) -> Optional[str]:
        """Returns the common merge-base commit SHA between two branches on GitHub."""
        o = urllib.parse.quote(owner)
        r = urllib.parse.quote(repo)
        spec = f"{urllib.parse.quote(base_branch, safe='')}...{urllib.parse.quote(head_branch, safe='')}"
        data = self._request("GET", f"/repos/{o}/{r}/compare/{spec}")
        mb = data.get("merge_base_commit") or {}
        return mb.get("sha")
