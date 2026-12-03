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


if __name__ == "__main__":
    unittest.main()

