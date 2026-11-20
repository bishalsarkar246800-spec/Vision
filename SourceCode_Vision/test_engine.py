"""
===============================================================================
Comprehensive Test Suite for Vision: In-Memory Versioning Engine
===============================================================================
Exhaustively tests:
  1. Low-level Data Structures (Stack, Queue, HashTable, HashNode)
  2. Syntax & Delimiter Validation Parser
  3. Transaction Rollback Engine (Dual-Stack undo/redo)
  4. Write-Ahead Log (WAL) Staging Queue
  5. Content-Addressable Storage (CAS) & Data Deduplication
  6. Commit Graph and Checkout Workflows
===============================================================================
"""

import unittest
from dsa_core import (
    Stack,
    Queue,
    HashTable,
    SyntaxValidator,
    compute_content_fingerprint,
    djb2_hash,
    polynomial_rolling_hash,
    EmptyStackError,
    EmptyQueueError,
    KeyNotFoundError,
)
from version_engine import (
    VersionControlEngine,
    OperationType,
    TransactionRecord,
    StagedChange,
    ContentBlob,
    CommitRecord,
)


class TestStackDataStructure(unittest.TestCase):
    """Rigorous verification of the custom Stack class."""

    def test_push_pop_lifo_order(self):
        s = Stack()
        self.assertTrue(s.is_empty())
        self.assertEqual(len(s), 0)

        s.push(10)
        s.push(20)
        s.push(30)

        self.assertFalse(s.is_empty())
        self.assertEqual(len(s), 3)
        self.assertEqual(s.peek(), 30)

        self.assertEqual(s.pop(), 30)
        self.assertEqual(s.pop(), 20)
        self.assertEqual(s.pop(), 10)
        self.assertTrue(s.is_empty())

    def test_empty_stack_exceptions(self):
        s = Stack()
        with self.assertRaises(EmptyStackError):
            s.pop()
        with self.assertRaises(EmptyStackError):
            s.peek()

    def test_clear_and_iteration(self):
        s = Stack()
        for i in range(5):
            s.push(i)
        self.assertEqual(len(s), 5)
        self.assertEqual(list(s), [4, 3, 2, 1, 0])

        s.clear()
        self.assertTrue(s.is_empty())
        self.assertEqual(len(s), 0)


class TestQueueDataStructure(unittest.TestCase):
    """Rigorous verification of the custom Queue class."""

    def test_enqueue_dequeue_fifo_order(self):
        q = Queue()
        self.assertTrue(q.is_empty())
        self.assertEqual(len(q), 0)

        q.enqueue("A")
        q.enqueue("B")
        q.enqueue("C")

        self.assertFalse(q.is_empty())
        self.assertEqual(len(q), 3)
        self.assertEqual(q.peek(), "A")

        self.assertEqual(q.dequeue(), "A")
        self.assertEqual(q.dequeue(), "B")
        self.assertEqual(q.dequeue(), "C")
        self.assertTrue(q.is_empty())

    def test_empty_queue_exceptions(self):
        q = Queue()
        with self.assertRaises(EmptyQueueError):
            q.dequeue()
        with self.assertRaises(EmptyQueueError):
            q.peek()

    def test_clear_and_iteration(self):
        q = Queue()
        for char in ["x", "y", "z"]:
            q.enqueue(char)
        self.assertEqual(list(q), ["x", "y", "z"])
        q.clear()
        self.assertTrue(q.is_empty())
        self.assertEqual(len(q), 0)


class TestHashTableDataStructure(unittest.TestCase):
    """Rigorous verification of custom HashTable, Separate Chaining & Rehashing."""

    def test_insert_lookup_update(self):
        ht = HashTable(initial_capacity=4)
        ht.put("key1", "val1")
        ht.put("key2", "val2")

        self.assertEqual(ht.get("key1"), "val1")
        self.assertEqual(ht.get("key2"), "val2")
        self.assertIsNone(ht.get("key3"))
        self.assertEqual(ht.get("key3", "default"), "default")

        # Update in-place
        ht.put("key1", "val1_updated")
        self.assertEqual(ht.get("key1"), "val1_updated")
        self.assertEqual(len(ht), 2)

    def test_dynamic_rehashing_expansion(self):
        # Initial capacity 4, threshold 0.75 -> resizing triggers at > 3 items
        ht = HashTable(initial_capacity=4, load_factor_threshold=0.75)
        for i in range(100):
            ht.put(f"item_{i}", i * 10)

        self.assertEqual(len(ht), 100)
        diag = ht.get_diagnostics()
        self.assertGreaterEqual(diag.capacity, 128)
        self.assertLessEqual(diag.load_factor, 0.75)

        # Verify all items remain accessible after dynamic resize
        for i in range(100):
            self.assertEqual(ht.get(f"item_{i}"), i * 10)

    def test_deletion_and_exceptions(self):
        ht = HashTable(initial_capacity=8)
        ht.put("alpha", 1)
        ht.put("beta", 2)

        self.assertTrue(ht.contains("alpha"))
        self.assertTrue(ht.delete("alpha"))
        self.assertFalse(ht.contains("alpha"))
        self.assertFalse(ht.delete("alpha"))

        with self.assertRaises(KeyNotFoundError):
            _ = ht["alpha"]


class TestSyntaxValidator(unittest.TestCase):
    """Verification of the Stack-based delimiter validation engine."""

    def test_valid_bracket_structures(self):
        cases = [
            "()",
            "[]",
            "{}",
            "({[]})",
            "def foo(x): return [y for y in {1, 2, (3, 4)}]",
            "a = [(1 + 2) * {3 - 4}]",
            ""
        ]
        for c in cases:
            res = SyntaxValidator.validate(c)
            self.assertTrue(res.is_valid, f"Failed for valid case: {c}")

    def test_unmatched_closing_delimiter(self):
        res = SyntaxValidator.validate("def foo(): return 1)")
        self.assertFalse(res.is_valid)
        self.assertIn("Extraneous closing delimiter ')'", res.error_message)

    def test_mismatched_pair_delimiter(self):
        res = SyntaxValidator.validate("def foo(): return (1 + 2]")
        self.assertFalse(res.is_valid)
        self.assertIn("Mismatched closing delimiter ']'", res.error_message)

    def test_unclosed_delimiter(self):
        res = SyntaxValidator.validate("def foo(): return {1, 2, 3")
        self.assertFalse(res.is_valid)
        self.assertIn("Unclosed delimiter '{'", res.error_message)


class TestTransactionRollbackEngine(unittest.TestCase):
    """Verification of dual-stack rollback and redo mechanics."""

    def test_undo_and_redo_cycle(self):
        engine = VersionControlEngine()

        # Step 1: Write initial
        engine.write_replace("Initial Line", "Initial")
        self.assertEqual(engine.working_buffer, "Initial Line")

        # Step 2: Append line
        engine.write_append("\nSecond Line", "Append")
        self.assertEqual(engine.working_buffer, "Initial Line\nSecond Line")

        # Step 3: Undo append
        ok, rec, msg = engine.undo()
        self.assertTrue(ok)
        self.assertEqual(engine.working_buffer, "Initial Line")

        # Step 4: Redo append
        ok, rec, msg = engine.redo()
        self.assertTrue(ok)
        self.assertEqual(engine.working_buffer, "Initial Line\nSecond Line")

    def test_redo_invalidation_on_new_write(self):
        engine = VersionControlEngine()
        engine.write_replace("Version A")
        engine.write_replace("Version B")
        engine.undo()
        self.assertEqual(engine.working_buffer, "Version A")
        self.assertEqual(engine.rollback_engine.redo_depth, 1)

        # New write must clear redo stack
        engine.write_replace("Version C")
        self.assertEqual(engine.rollback_engine.redo_depth, 0)
        ok, rec, msg = engine.redo()
        self.assertFalse(ok)


class TestCASAndDeduplication(unittest.TestCase):
    """Verification of content-addressable storage, hashing, and deduplication."""

    def test_deduplication_exact_match(self):
        engine = VersionControlEngine()

        code_snippet = "function calculateTotal(items) {\n    return items.reduce((a, b) => a + b, 0);\n}"

        # Commit 1
        engine.write_replace(code_snippet)
        engine.stage()
        ok, c1, _ = engine.commit("Commit 1")
        self.assertTrue(ok)
        self.assertFalse(c1.is_deduplicated)

        # Commit 2 (modified)
        engine.write_append("\n// added comment")
        engine.stage()
        ok, c2, _ = engine.commit("Commit 2")
        self.assertTrue(ok)
        self.assertFalse(c2.is_deduplicated)

        # Commit 3 (revert to exact Commit 1 code)
        engine.write_replace(code_snippet)
        engine.stage()
        ok, c3, _ = engine.commit("Commit 3 Revert")
        self.assertTrue(ok)
        self.assertTrue(c3.is_deduplicated, "Commit 3 must be deduplicated against Commit 1")
        self.assertEqual(c1.blob_hash, c3.blob_hash)

        # Telemetry verification
        tele = engine.cas_storage.get_telemetry()
        self.assertEqual(tele.total_commit_payloads, 3)
        self.assertEqual(tele.unique_blobs, 2)
        self.assertEqual(tele.dedup_hits, 1)
        self.assertGreater(tele.bytes_saved, 0)


class TestCheckoutAndHistory(unittest.TestCase):
    """Verification of commit checkout and history restoration."""

    def test_checkout_restores_buffer(self):
        engine = VersionControlEngine()

        engine.write_replace("State 1: Root Alpha")
        engine.stage()
        _, c1, _ = engine.commit("Init Alpha")

        engine.write_replace("State 2: Beta Features")
        engine.stage()
        _, c2, _ = engine.commit("Feature Beta")

        # Verify current buffer
        self.assertEqual(engine.working_buffer, "State 2: Beta Features")

        # Checkout c1
        ok, checked_c, msg = engine.checkout(c1.commit_id)
        self.assertTrue(ok)
        self.assertEqual(engine.working_buffer, "State 1: Root Alpha")
        self.assertEqual(engine.head_commit_id, c1.commit_id)

        # Undo the checkout itself (since checkout is recorded as a transaction!)
        ok, undo_rec, _ = engine.undo()
        self.assertTrue(ok)
        self.assertEqual(engine.working_buffer, "State 2: Beta Features")


class TestBranchingSystem(unittest.TestCase):
    """Rigorous verification of the Git Branching System."""

    def test_branch_creation_and_listing(self):
        engine = VersionControlEngine()
        self.assertEqual(engine.branch, "main")

        # Initial branches list
        branches = engine.list_branches()
        self.assertEqual(len(branches), 1)
        self.assertEqual(branches[0][0], "main")
        self.assertTrue(branches[0][2])  # is_active

        # Create new branch
        ok, msg = engine.create_branch("feature-calc")
        self.assertTrue(ok)
        self.assertEqual(engine.branch, "main")  # Still on main

        branches = engine.list_branches()
        self.assertEqual(len(branches), 2)
        names = [b[0] for b in branches]
        self.assertIn("feature-calc", names)

        # Duplicate branch rejection
        ok_dup, err_msg = engine.create_branch("feature-calc")
        self.assertFalse(ok_dup)

        # Invalid characters rejection
        ok_inv, _ = engine.create_branch("invalid branch name!")
        self.assertFalse(ok_inv)

    def test_branch_switch_and_isolated_commits(self):
        engine = VersionControlEngine()

        # Commit 1 on main
        engine.write_replace("Main line codebase v1")
        engine.stage()
        ok, c1, _ = engine.commit("Initial commit on main")
        self.assertTrue(ok)
        self.assertEqual(c1.branch_name, "main")

        # Create and checkout 'feature-matrix'
        ok, _ = engine.create_branch("feature-matrix")
        self.assertTrue(ok)
        ok, _ = engine.checkout_branch("feature-matrix")
        self.assertTrue(ok)
        self.assertEqual(engine.branch, "feature-matrix")

        # Commit 2 on feature-matrix
        engine.write_append("\ndef matrix_multiply(a, b):\n    return a * b")
        engine.stage()
        ok, c2, _ = engine.commit("Add matrix multiply on feature branch")
        self.assertTrue(ok)
        self.assertEqual(c2.branch_name, "feature-matrix")
        self.assertEqual(c2.parent_id, c1.commit_id)
        self.assertIn("matrix_multiply", engine.working_buffer)

        # Switch back to main via checkout("main")
        ok, _, _ = engine.checkout("main")
        self.assertTrue(ok)
        self.assertEqual(engine.branch, "main")
        # Buffer must have restored to Commit 1 snapshot!
        self.assertEqual(engine.working_buffer, "Main line codebase v1")
        self.assertEqual(engine.head_commit_id, c1.commit_id)

        # Commit 3 on main (divergent DAG path)
        engine.write_append("\ndef scalar_add(x, y):\n    return x + y")
        engine.stage()
        ok, c3, _ = engine.commit("Add scalar add on main branch")
        self.assertTrue(ok)
        self.assertEqual(c3.branch_name, "main")
        self.assertEqual(c3.parent_id, c1.commit_id)

        # Switch back to feature-matrix
        ok, _, _ = engine.checkout("feature-matrix")
        self.assertTrue(ok)
        self.assertEqual(engine.branch, "feature-matrix")
        self.assertIn("matrix_multiply", engine.working_buffer)
        self.assertEqual(engine.head_commit_id, c2.commit_id)

    def test_branch_deletion_rules(self):
        engine = VersionControlEngine()
        engine.create_branch("temp-experiment")

        # Cannot delete active branch
        ok, err = engine.delete_branch("main")
        self.assertFalse(ok)
        self.assertIn("Cannot delete the currently checked out branch", err)

        # Can delete inactive branch
        ok, msg = engine.delete_branch("temp-experiment")
        self.assertTrue(ok)
        names = [b[0] for b in engine.list_branches()]
        self.assertNotIn("temp-experiment", names)


class TestGitHubSyncClient(unittest.TestCase):
    """Mocked verification of GitHubSyncClient repo, branch, and commit sync."""

    def test_github_sync_workflow_mocked(self):
        import base64
        import os
        import tempfile
        from unittest.mock import patch
        from github_sync import GitHubSyncClient

        with tempfile.TemporaryDirectory() as tmpdir:
            cfg_file = os.path.join(tmpdir, "gh_cfg.json")
            client = GitHubSyncClient(config_path=cfg_file)

            calls = []

            def fake_request(method, endpoint, body=None, token_override=None):
                calls.append((method, endpoint, body))
                if endpoint == "/user":
                    return {"login": "bishal", "name": "Bishal", "avatar_url": "https://a", "html_url": "https://github.com/bishal"}
                if method == "POST" and endpoint == "/user/repos":
                    return {
                        "id": 99,
                        "name": body["name"],
                        "full_name": f"bishal/{body['name']}",
                        "owner": {"login": "bishal"},
                        "private": body["private"],
                        "default_branch": "main",
                        "description": body["description"],
                        "html_url": f"https://github.com/bishal/{body['name']}",
                    }
                if endpoint.endswith("/branches?per_page=100"):
                    return [{"name": "main", "commit": {"sha": "abc1234"}}]
                if endpoint.endswith("/git/ref/heads/main"):
                    return {"object": {"sha": "abc1234"}}
                if method == "POST" and endpoint.endswith("/git/refs"):
                    return {"object": {"sha": body["sha"]}}
                if "/contents/README.md" in endpoint and method == "GET":
                    raw = base64.b64encode(b"# Hello Vision\n").decode("ascii")
                    return {"path": "README.md", "sha": "blob111", "size": 15, "content": raw, "html_url": "https://x"}
                if "/contents/README.md" in endpoint and method == "PUT":
                    return {
                        "commit": {"sha": "commit999", "html_url": "https://github.com/commit999"},
                        "content": {"sha": "blob222"},
                    }
                return {}

            with patch.object(client, "_request", side_effect=fake_request):
                user = client.login_with_token("ghp_test_token")
                self.assertEqual(user["login"], "bishal")
                self.assertTrue(os.path.exists(cfg_file))

                repo = client.create_repo("demo-vision", "Live test repo", private=True)
                self.assertEqual(repo["full_name"], "bishal/demo-vision")
                self.assertTrue(repo["private"])

                branch = client.create_branch("bishal", "demo-vision", "feature-ui", from_branch="main")
                self.assertEqual(branch["name"], "feature-ui")
                self.assertEqual(branch["sha"], "abc1234")

                file_data = client.get_file_content("bishal", "demo-vision", "README.md", "feature-ui")
                self.assertEqual(file_data["content"], "# Hello Vision\n")

                pushed = client.push_file_commit(
                    "bishal", "demo-vision", "README.md", "feature-ui",
                    "# Updated\n", "docs: update README", sha=file_data["sha"]
                )
                self.assertEqual(pushed["sha"], "commit999")
                self.assertEqual(pushed["file_sha"], "blob222")

            client.clear_config()
            self.assertFalse(client.is_connected)
            self.assertFalse(os.path.exists(cfg_file))


class TestMergeAndConflictResolution(unittest.TestCase):
    """Rigorous verification of DAG LCA merge-base and 3-way conflict resolution."""

    def test_fast_forward_and_up_to_date_merge(self):
        engine = VersionControlEngine()
        engine.write_replace("v1 = 1")
        engine.stage()
        _, c1, _ = engine.commit("Root commit")

        engine.create_branch("feat")
        engine.checkout_branch("feat")
        engine.write_replace("v1 = 1\nv2 = 2")
        engine.stage()
        _, c2, _ = engine.commit("Feat commit")

        # Switch back to main -> fast-forward merge feat
        engine.checkout_branch("main")
        ok, res, msg = engine.merge("feat")
        self.assertTrue(ok)
        self.assertEqual(res.status, "fast_forward")
        self.assertEqual(engine.head_commit_id, c2.commit_id)
        self.assertEqual(engine.working_buffer, "v1 = 1\nv2 = 2")

        # Merging again should report up_to_date
        ok2, res2, _ = engine.merge("feat")
        self.assertTrue(ok2)
        self.assertEqual(res2.status, "up_to_date")

    def test_clean_three_way_auto_merge_creates_two_parent_commit(self):
        engine = VersionControlEngine()
        base_code = "header = 'app'\nmid = 'core'\nfooter = 'end'"
        engine.write_replace(base_code)
        engine.stage()
        _, c_base, _ = engine.commit("Common base")

        # Diverge onto feat -> edit bottom line
        engine.create_branch("feat")
        engine.checkout_branch("feat")
        engine.write_replace("header = 'app'\nmid = 'core'\nfooter = 'v2_end'")
        engine.stage()
        _, c_feat, _ = engine.commit("Update footer on feat")

        # Switch back to main -> edit top line
        engine.checkout_branch("main")
        engine.write_replace("header = 'vision'\nmid = 'core'\nfooter = 'end'")
        engine.stage()
        _, c_main, _ = engine.commit("Update header on main")

        # 3-way merge feat -> main should auto-merge cleanly!
        ok, res, msg = engine.merge("feat")
        self.assertTrue(ok)
        self.assertEqual(res.status, "clean")
        self.assertEqual(res.base_commit_id, c_base.commit_id)
        self.assertEqual(engine.working_buffer, "header = 'vision'\nmid = 'core'\nfooter = 'v2_end'")
        self.assertIsNotNone(res.commit_record)
        self.assertEqual(res.commit_record.parent_id, c_main.commit_id)
        self.assertEqual(res.commit_record.merge_parent_id, c_feat.commit_id)

    def test_conflict_detection_resolution_and_abort(self):
        engine = VersionControlEngine()
        engine.write_replace("def calc():\n    x = 10\n    return x")
        engine.stage()
        engine.commit("Base calc")

        engine.create_branch("feature-alpha")
        engine.checkout_branch("feature-alpha")
        engine.write_replace("def calc():\n    x = 999\n    return x")
        engine.stage()
        _, c_alpha, _ = engine.commit("Alpha sets 999")

        engine.checkout_branch("main")
        engine.write_replace("def calc():\n    x = 42\n    return x")
        engine.stage()
        _, c_main, _ = engine.commit("Main sets 42")

        # Merging feature-alpha must trigger a 3-way conflict
        ok, res, msg = engine.merge("feature-alpha")
        self.assertFalse(ok)
        self.assertEqual(res.status, "conflict")
        self.assertEqual(len(res.conflicts), 1)
        self.assertIn("<<<<<<< HEAD (main)", engine.working_buffer)
        self.assertIn(">>>>>>> feature-alpha", engine.working_buffer)

        # Completing while unresolved must fail
        ok_early, _, _ = engine.complete_merge()
        self.assertFalse(ok_early)

        # Test abort restores main snapshot
        ok_abort, _ = engine.abort_merge()
        self.assertTrue(ok_abort)
        self.assertEqual(engine.working_buffer, "def calc():\n    x = 42\n    return x")
        self.assertIsNone(engine._pending_merge)

        # Re-run merge and resolve using 'theirs'
        ok, res, _ = engine.merge("feature-alpha")
        self.assertEqual(res.status, "conflict")
        ok_res, _ = engine.resolve_conflict(0, "theirs")
        self.assertTrue(ok_res)
        self.assertEqual(engine.working_buffer, "def calc():\n    x = 999\n    return x")

        ok_fin, merge_rec, _ = engine.complete_merge("Merge alpha taking incoming")
        self.assertTrue(ok_fin)
        self.assertEqual(merge_rec.parent_id, c_main.commit_id)
        self.assertEqual(merge_rec.merge_parent_id, c_alpha.commit_id)
        self.assertIsNone(engine._pending_merge)


class TestCommercialGitHubAuth(unittest.TestCase):
    """Commercial GitHub auth, Keychain vault, OAuth Device Flow, and Bridge diagnostics tests."""

    def test_token_classification_and_missing_repo_scope_rejection(self):
        import os
        import tempfile
        from unittest.mock import patch
        from github_sync import GitHubSyncClient, GitHubSyncError

        self.assertEqual(GitHubSyncClient.classify_token("ghp_abc"), "classic")
        self.assertEqual(GitHubSyncClient.classify_token("github_pat_xyz"), "fine-grained")
        self.assertEqual(GitHubSyncClient.classify_token("gho_123"), "oauth")
        self.assertEqual(GitHubSyncClient.classify_token("ghu_999"), "github-app")
        self.assertEqual(GitHubSyncClient.classify_token("custom_tok"), "custom")

        with tempfile.TemporaryDirectory() as tmpdir:
            client = GitHubSyncClient(config_path=os.path.join(tmpdir, "cfg.json"), use_keychain=False)

            def fake_request_no_repo(method, endpoint, body=None, token_override=None):
                client._last_response_headers = {
                    "x-oauth-scopes": "read:user, gist",
                    "x-ratelimit-remaining": "4990",
                    "x-ratelimit-limit": "5000",
                }
                return {"login": "alice", "name": "Alice"}

            with patch.object(client, "_request", side_effect=fake_request_no_repo):
                with self.assertRaises(GitHubSyncError) as ctx:
                    client.login_with_token("ghp_noscope123")
                self.assertIn("missing required 'repo'", str(ctx.exception))
                self.assertFalse(client.is_connected)

            def fake_request_with_repo(method, endpoint, body=None, token_override=None):
                client._last_response_headers = {
                    "x-oauth-scopes": "repo, read:user",
                    "x-ratelimit-remaining": "4987",
                    "x-ratelimit-limit": "5000",
                }
                client.rate_limit_remaining = 4987
                client.rate_limit_limit = 5000
                return {"login": "alice", "name": "Alice", "avatar_url": "https://a", "html_url": "https://u"}

            with patch.object(client, "_request", side_effect=fake_request_with_repo):
                user = client.login_with_token("ghp_valid123", auth_source="pat")
                self.assertEqual(user["login"], "alice")
                diag = client.get_auth_diagnostics()
                self.assertEqual(diag["authSource"], "pat")
                self.assertEqual(diag["tokenType"], "classic")
                self.assertEqual(diag["scopes"], ["repo", "read:user"])
                self.assertEqual(diag["rateLimitRemaining"], 4987)
                self.assertEqual(diag["storageBackend"], "config_file")

    def test_keychain_storage_and_clear_preserves_oauth_client_id(self):
        import json
        import os
        import tempfile
        from unittest.mock import patch
        from github_sync import GitHubSyncClient

        with tempfile.TemporaryDirectory() as tmpdir:
            cfg_path = os.path.join(tmpdir, "cfg.json")
            client = GitHubSyncClient(config_path=cfg_path, use_keychain=True)
            keychain_store = {}

            def fake_kc_save(tok):
                keychain_store["tok"] = tok
                return True

            def fake_kc_load():
                return keychain_store.get("tok")

            def fake_kc_delete():
                keychain_store.pop("tok", None)

            with patch.object(client, "_keychain_save", side_effect=fake_kc_save), \
                 patch.object(client, "_keychain_load", side_effect=fake_kc_load), \
                 patch.object(client, "_keychain_delete", side_effect=fake_kc_delete), \
                 patch.object(client, "_request", return_value={"login": "bob", "name": "Bob"}):
                client.set_oauth_client_id("Ov23liTestClientId")
                client.login_with_token("github_pat_secret999", persist=True, auth_source="pat")

                # Config file on disk must NOT contain plaintext token when Keychain succeeded
                with open(cfg_path, "r", encoding="utf-8") as f:
                    on_disk = json.load(f)
                self.assertIsNone(on_disk["token"])
                self.assertTrue(on_disk["token_in_keychain"])
                self.assertEqual(on_disk["oauth_client_id"], "Ov23liTestClientId")

                # Reload from Keychain via load_saved_config
                reloaded = client.load_saved_config()
                self.assertEqual(reloaded["token"], "github_pat_secret999")

                # Logout deletes keychain token while preserving OAuth Client ID
                client.clear_config()
                self.assertNotIn("tok", keychain_store)
                reloaded_after = client.load_saved_config()
                self.assertIsNone(reloaded_after.get("token"))
                self.assertEqual(reloaded_after.get("oauth_client_id"), "Ov23liTestClientId")

    def test_oauth_device_flow_lifecycle(self):
        import os
        import tempfile
        from unittest.mock import patch
        from github_sync import GitHubSyncClient, GitHubSyncError

        with tempfile.TemporaryDirectory() as tmpdir:
            client = GitHubSyncClient(config_path=os.path.join(tmpdir, "cfg.json"), use_keychain=False)

            # Without client ID must fail clearly
            with self.assertRaises(GitHubSyncError):
                client.start_device_flow(client_id="")

            def fake_post_form(url, params):
                if "device/code" in url:
                    return {
                        "device_code": "dc_abc",
                        "user_code": "WDJB-MJHT",
                        "verification_uri": "https://github.com/login/device",
                        "expires_in": 900,
                        "interval": 5,
                    }
                call_idx = fake_post_form.calls
                fake_post_form.calls += 1
                if call_idx == 0:
                    return {"error": "authorization_pending"}
                if call_idx == 1:
                    return {"error": "slow_down"}
                if call_idx == 2:
                    return {"access_token": "gho_oauth_token_123"}
                return {"error": "expired_token"}

            fake_post_form.calls = 0

            with patch.object(client, "_post_oauth_form", side_effect=fake_post_form), \
                 patch.object(client, "_request", return_value={"login": "carol", "name": "Carol"}):
                flow = client.start_device_flow(client_id="Ov23liDemoApp")
                self.assertEqual(flow["user_code"], "WDJB-MJHT")
                self.assertEqual(flow["device_code"], "dc_abc")

                p1 = client.poll_device_flow("dc_abc", client_id="Ov23liDemoApp")
                self.assertEqual(p1["status"], "pending")
                self.assertFalse(p1["slow_down"])

                p2 = client.poll_device_flow("dc_abc", client_id="Ov23liDemoApp")
                self.assertEqual(p2["status"], "pending")
                self.assertTrue(p2["slow_down"])

                p3 = client.poll_device_flow("dc_abc", client_id="Ov23liDemoApp")
                self.assertEqual(p3["status"], "authorized")
                self.assertEqual(p3["user"]["login"], "carol")
                self.assertEqual(client.auth_source, "oauth_device")

                with self.assertRaises(GitHubSyncError):
                    client.poll_device_flow("dc_abc", client_id="Ov23liDemoApp")

    def test_bridge_onboarding_methods(self):
        import os
        import tempfile
        from unittest.mock import patch
        from github_sync import GitHubSyncClient
        from gui_app import VisionBridge

        with tempfile.TemporaryDirectory() as tmpdir:
            bridge = VisionBridge(workspace_dir=tmpdir, auto_restore_disk=False)
            bridge.gh = GitHubSyncClient(config_path=os.path.join(tmpdir, "bridge.json"), use_keychain=False)

            with patch.object(GitHubSyncClient, "detect_gh_cli_token", return_value=None):
                res = bridge.gh_recheck_cli()
                self.assertFalse(res["ok"])
                self.assertFalse(res["state"]["github"]["ghCliAvailable"])
                res_login = bridge.gh_login_cli()
                self.assertFalse(res_login["ok"])
                self.assertIn("Browser OAuth", res_login["message"])

            with patch.object(GitHubSyncClient, "detect_gh_cli_token", return_value="gho_cli_tok"), \
                 patch.object(bridge.gh, "_request", side_effect=[
                     {"login": "cliuser", "name": "CLI User"},
                     [{"id": 1, "name": "demo", "full_name": "cliuser/demo", "owner": {"login": "cliuser"}, "private": False, "default_branch": "main"}],
                 ]):
                rec = bridge.gh_recheck_cli()
                self.assertTrue(rec["ok"])
                res_cli = bridge.gh_login_cli()
                self.assertTrue(res_cli["ok"])
                self.assertEqual(res_cli["state"]["github"]["diagnostics"]["authSource"], "gh_cli")

                ver = None
                with patch.object(bridge.gh, "_request", side_effect=[
                    {"login": "cliuser", "name": "CLI User"},
                    [{"id": 1, "name": "demo", "full_name": "cliuser/demo", "owner": {"login": "cliuser"}, "private": False, "default_branch": "main"}],
                ]):
                    ver = bridge.gh_verify_connection()
                self.assertTrue(ver["ok"])
                self.assertIn("cliuser", ver["message"])

    def test_security_hardening_and_updater_guards(self):
        import os
        import tempfile
        import zipfile
        from github_sync import GitHubSyncClient, GitHubSyncError, redact_secrets, sanitize_repo_path
        from gui_app import APP_VERSION, _is_trusted_update_url, _parse_version_tuple, _validate_zip_safe, VisionBridge

        # 1. Secret redaction & control-character rejection
        masked = redact_secrets("Error using Bearer ghp_SecretToken123456 on github_pat_98765abc")
        self.assertNotIn("SecretToken123456", masked)
        self.assertNotIn("98765abc", masked)
        self.assertIn("REDACTED", masked)

        with tempfile.TemporaryDirectory() as tmpdir:
            client = GitHubSyncClient(config_path=os.path.join(tmpdir, "cfg.json"), use_keychain=False)
            with self.assertRaises(GitHubSyncError):
                client.login_with_token("ghp_bad\r\ninjection")
            client.token = "ghp_valid123"
            with self.assertRaises(GitHubSyncError):
                client._request("GET", "https://evil.example.com/steal")

            # 2. Repo path traversal protection
            self.assertEqual(sanitize_repo_path("/src/app.py"), "src/app.py")
            with self.assertRaises(GitHubSyncError):
                sanitize_repo_path("../../etc/passwd")
            with self.assertRaises(GitHubSyncError):
                client.get_file_content("alice", "repo", "../secrets.txt", "main")

            # 3. Ensure get_state never exposes raw token
            bridge = VisionBridge(workspace_dir=tmpdir, auto_restore_disk=False)
            bridge.gh = client
            bridge.gh.user = {"login": "alice"}
            state_json = repr(bridge.get_state())
            self.assertNotIn("ghp_valid123", state_json)

            # 4. Updater domain allowlist + Zip-Slip protection + v1.5.0 > v1.4.2 upgrade check
            self.assertEqual(APP_VERSION, "1.5.0")
            self.assertGreater(_parse_version_tuple("1.5.0"), _parse_version_tuple("1.4.2"))
            self.assertGreater(_parse_version_tuple("1.4.2"), _parse_version_tuple("1.4.1"))
            self.assertTrue(_is_trusted_update_url("https://github.com/bishalsarkar246800-spec/Vision/releases/download/v1.4.1/Vision-macOS-v1.4.1.zip"))
            self.assertTrue(_is_trusted_update_url("https://objects.githubusercontent.com/github-production-release-asset/123.zip"))
            self.assertFalse(_is_trusted_update_url("https://evil.example.com/payload.zip"))
            self.assertFalse(_is_trusted_update_url("http://github.com/insecure.zip"))

            bad_zip = os.path.join(tmpdir, "evil.zip")
            with zipfile.ZipFile(bad_zip, "w") as zf:
                zf.writestr("../../pwned.sh", "echo hacked")
            with self.assertRaises(RuntimeError):
                _validate_zip_safe(bad_zip)

            good_zip = os.path.join(tmpdir, "good.zip")
            with zipfile.ZipFile(good_zip, "w") as zf:
                zf.writestr("Vision.app/Contents/Info.plist", "<plist/>")
            _validate_zip_safe(good_zip)


class TestDiskPersistence(unittest.TestCase):
    """Tests atomic save/load local disk storage, security bounds, and VisionBridge auto-restore."""

    def test_workspace_name_sanitization_and_corrupt_handling(self):
        import os
        import tempfile
        from disk_store import VisionDiskStore, DiskStoreError, sanitize_workspace_name
        from version_engine import VersionControlEngine

        self.assertEqual(sanitize_workspace_name(""), "default")
        self.assertEqual(sanitize_workspace_name("milestone-1.2_a"), "milestone-1.2_a")
        for bad in ("../secret", "/etc/passwd", "dir\\ws", ".hidden", "has space!", "x" * 60):
            with self.assertRaises(DiskStoreError):
                sanitize_workspace_name(bad)

        with tempfile.TemporaryDirectory() as tmpdir:
            store = VisionDiskStore(base_dir=tmpdir)
            engine = VersionControlEngine()
            with self.assertRaises(DiskStoreError):
                store.load_workspace(engine, "nonexistent")

            bad_file = os.path.join(tmpdir, "broken.vision.json")
            with open(bad_file, "w", encoding="utf-8") as f:
                f.write("{not valid json")
            with self.assertRaises(DiskStoreError):
                store.load_workspace(engine, "broken")

    def test_full_engine_roundtrip_cas_branches_merge_and_stacks(self):
        import os
        import stat
        import tempfile
        from disk_store import VisionDiskStore
        from version_engine import VersionControlEngine

        with tempfile.TemporaryDirectory() as tmpdir:
            store = VisionDiskStore(base_dir=tmpdir)
            eng1 = VersionControlEngine(author="Bishal")
            eng1.write_replace("v1 = 10", "Load v1")
            eng1.stage()
            _, c1, _ = eng1.commit("Commit 1")

            eng1.create_branch("feature-disk")
            eng1.checkout_branch("feature-disk")
            eng1.write_replace("v2 = 20", "Edit v2")
            eng1.stage()
            _, c2, _ = eng1.commit("Commit 2")

            # Revert back to v1 content to record a CAS deduplication hit
            eng1.write_replace("v1 = 10", "Revert duplicate")
            eng1.stage()
            _, c3, _ = eng1.commit("Commit 3 dedup")
            self.assertTrue(c3.is_deduplicated)

            # Add an extra staged WAL entry + an undone tx in redo stack
            eng1.write_replace("temp_live = (1 + 2)", "Temporary live")
            eng1.write_replace("temp_undone = 99", "Undone edit")
            eng1.undo()
            eng1.stage()

            meta = store.save_workspace(eng1, "proj-alpha")
            self.assertEqual(meta["commitsCount"], 3)
            self.assertEqual(meta["branchesCount"], 2)
            self.assertEqual(meta["uniqueBlobs"], 2)
            mode = os.stat(meta["path"]).st_mode & 0o777
            self.assertEqual(mode, 0o600)

            # Restore into a fresh engine instance
            eng2 = VersionControlEngine()
            store.load_workspace(eng2, "proj-alpha")
            self.assertEqual(eng2.branch, "feature-disk")
            self.assertEqual(eng2.working_buffer, "temp_live = (1 + 2)")
            self.assertEqual(eng2.head_commit_id, c3.commit_id)
            self.assertEqual(len(eng2.get_commit_log()), 3)
            self.assertEqual(eng2.cas_storage.get_telemetry().dedup_hits, 1)
            self.assertEqual(eng2.staging_buffer.queue_size, 1)
            self.assertEqual(eng2.rollback_engine.redo_depth, 1)

            # Verify redo & checkout still work after restore
            r_ok, _, _ = eng2.redo()
            self.assertTrue(r_ok)
            self.assertEqual(eng2.working_buffer, "temp_undone = 99")

            c_ok, _, _ = eng2.checkout(c1.commit_id)
            self.assertTrue(c_ok)
            self.assertEqual(eng2.working_buffer, "v1 = 10")

    def test_bridge_auto_save_restore_and_cli_commands(self):
        import tempfile
        from gui_app import VisionBridge

        with tempfile.TemporaryDirectory() as tmpdir:
            b1 = VisionBridge(workspace_dir=tmpdir, auto_restore_disk=True)
            b1.write("alpha = [1, 2, 3]", "Write alpha")
            b1.stage()
            res_c = b1.commit("Persist alpha")
            self.assertTrue(res_c["ok"])
            self.assertIsNotNone(res_c["state"]["disk"]["lastSavedAt"])

            # Named snapshot + CLI commands
            cmd_save = b1.run_cli_command("save milestone-1")
            self.assertTrue(cmd_save["ok"])
            cmd_ws = b1.run_cli_command("workspaces")
            self.assertIn("milestone-1", cmd_ws["output"])

            # Fresh bridge instance in same dir must automatically restore 'default' workspace!
            b2 = VisionBridge(workspace_dir=tmpdir, auto_restore_disk=True)
            self.assertEqual(b2.engine.working_buffer, "alpha = [1, 2, 3]")
            self.assertEqual(len(b2.engine.get_commit_log()), 1)

            # Delete named snapshot cleanly
            del_res = b2.disk_delete("milestone-1")
            self.assertTrue(del_res["ok"])
            names = [w["name"] for w in b2.disk_list()["workspaces"]]
            self.assertNotIn("milestone-1", names)


class TestOptionalSHA256Hashing(unittest.TestCase):
    """Tests pure from-scratch FIPS 180-4 SHA-256 digests, CAS mode switching, and tamper verification."""

    def test_pure_sha256_matches_nist_and_stdlib(self):
        import hashlib
        from dsa_core import sha256_hex, compute_content_fingerprint, DSAError

        samples = [
            "",
            "abc",
            "abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq",
            "Vision DSA Engine 🚀 Unicode Test " * 8,
            "A" * 64,
            "B" * 55,
            "C" * 56,
        ]
        for s in samples:
            expected = hashlib.sha256(s.encode("utf-8")).hexdigest()
            self.assertEqual(sha256_hex(s), expected)
            self.assertEqual(compute_content_fingerprint(s, algorithm="sha256"), expected)
            self.assertEqual(len(compute_content_fingerprint(s, algorithm="sha256")), 64)
            self.assertEqual(len(compute_content_fingerprint(s, algorithm="djb2")), 40)

        with self.assertRaises(DSAError):
            compute_content_fingerprint("hello", algorithm="md5")

    def test_engine_mode_switching_integrity_audit_and_tamper_detection(self):
        import tempfile
        from version_engine import VersionControlEngine
        from gui_app import VisionBridge

        engine = VersionControlEngine(author="Crypto Eng")
        # Commit 1 in default DJB2 (40-hex)
        engine.write_replace("mode = 'djb2'", "DJB2 baseline")
        engine.stage()
        ok1, c_djb2, _ = engine.commit("Commit DJB2")
        self.assertTrue(ok1)
        self.assertEqual(len(c_djb2.blob_hash), 40)

        # Switch engine to SHA-256 (64-hex) and commit
        ok_sw, msg_sw = engine.set_hash_algorithm("sha256")
        self.assertTrue(ok_sw)
        self.assertIn("SHA-256", msg_sw)

        engine.write_replace("mode = 'sha256'", "SHA-256 commit")
        engine.stage()
        ok2, c_sha, _ = engine.commit("Commit SHA-256")
        self.assertTrue(ok2)
        self.assertEqual(len(c_sha.blob_hash), 64)
        self.assertEqual(len(c_sha.commit_id), 64)

        # Both legacy 40-hex DJB2 and 64-hex SHA-256 commits verify cleanly
        valid, checked, failed, report = engine.verify_integrity()
        self.assertTrue(valid)
        self.assertEqual(failed, 0)
        self.assertEqual(checked, 4)

        # Simulate silent blob tampering in memory -> verify_integrity MUST catch it!
        blob = engine.cas_storage.get_blob(c_sha.blob_hash)
        blob.payload = "mode = 'TAMPERED'"
        valid2, _, failed2, alert = engine.verify_integrity()
        self.assertFalse(valid2)
        self.assertGreaterEqual(failed2, 1)
        self.assertIn("INTEGRITY ALERT", alert)

        # Test Bridge CLI commands (`hash sha256`, `verify`) & disk persistence of hashMode
        with tempfile.TemporaryDirectory() as tmpdir:
            b1 = VisionBridge(workspace_dir=tmpdir, auto_restore_disk=True)
            res_hash = b1.run_cli_command("hash sha256")
            self.assertTrue(res_hash["ok"])
            self.assertEqual(res_hash["state"]["telemetry"]["hashMode"], "sha256")
            b1.write("secure = True", "Write secure")
            b1.stage()
            b1.commit("Secure commit")
            res_ver = b1.run_cli_command("verify")
            self.assertTrue(res_ver["ok"])
            self.assertIn("Integrity Verified", res_ver["output"])

            b2 = VisionBridge(workspace_dir=tmpdir, auto_restore_disk=True)
            self.assertEqual(b2.engine.hash_algorithm, "sha256")


if __name__ == "__main__":
    unittest.main()

