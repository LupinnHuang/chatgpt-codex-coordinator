import copy
import csv
import hashlib
import io
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "project-coordinator"
CHECKER = SKILL / "scripts" / "check_board.py"
EXAMPLE = SKILL / "references" / "board-example.json"
checker = runpy.run_path(str(CHECKER))
check_board = checker["check_board"]
draft_order = checker["draft_order"]


class PlanningTest(unittest.TestCase):
    def setUp(self):
        self.board = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        self.root, self.research, self.delivery, self.source, self.worker = self.board["tasks"]

    def plan(self):
        return check_board(self.board)

    def extra_job(self, **fields):
        job = dict(self.worker, id="A5", order_id="order-5")
        job.update(fields)
        self.board["tasks"].append(job)
        return job

    def finish(self):
        self.worker.update(binding={"kind": "codex-chat", "ref": "csv-chat"})
        for task in self.board["tasks"]:
            task.update(status="accepted", evidence=f"verified {task['id']}")

    def test_one_writer_per_batch_even_with_path_aliases(self):
        self.worker["writes"] = [r"result\EXAMPLE.csv"]
        self.extra_job(writes=["./result/tmp/../example.csv"])
        plan = self.plan()
        self.assertEqual(plan["ready"], ["A4"])
        self.assertIn("resource busy: A4", plan["waiting"]["A5"])

    def test_multiple_readers_can_share_a_resource(self):
        self.worker.update(writes=[], reads=["raw"])
        self.extra_job(reads=["raw"], writes=["other"])
        self.assertEqual(self.plan()["ready"], ["A4", "A5"])

    def test_running_reader_blocks_new_writer_independent_of_array_order(self):
        self.extra_job(writes=[], reads=["example.csv"], status="running",
                       binding={"kind": "codex-chat", "ref": "reader"})
        self.assertFalse(self.plan()["ready"])
        self.assertIn("resource busy: A5", self.plan()["waiting"]["A4"])

    def test_live_collisions_reported_without_erasing_work(self):
        self.worker.update(status="dispatching")
        self.extra_job(status="running", binding={"kind": "codex-chat", "ref": "writer"})
        self.assertEqual(self.plan()["conflicts"], {"A5": ["A4"]})
        self.assertIn("A4", self.plan()["in_flight"])

    def test_limit_counts_leaves_and_reserves_in_flight_work(self):
        self.board["max_parallel"] = 1
        self.extra_job(writes=["other"])
        self.assertEqual(self.plan()["ready"], ["A4"])
        self.worker["status"] = "dispatching"
        self.assertFalse(self.plan()["ready"])
        self.worker.update(status="cancelled", reason="stop verified")
        self.assertEqual(self.plan()["ready"], ["A5"])

    def test_waiting_task_cannot_reserve_an_output(self):
        self.source["status"] = "running"
        self.extra_job(needs=[])
        self.assertEqual(self.plan()["ready"], ["A5"])

    def test_explicit_return_is_not_acceptance(self):
        self.source.update(status="review", result="response 2")
        plan = self.plan()
        self.assertEqual(plan["review"], ["B1"])
        self.assertFalse(plan["ready"])
        self.assertFalse(plan["complete"])
        del self.source["result"]
        with self.assertRaisesRegex(ValueError, "result"):
            self.plan()

    def test_revised_material_invalidates_only_consumers_and_rollups(self):
        self.worker.update(status="accepted", evidence="v1", inputs={"B1": 1},
                           binding={"kind": "codex-chat", "ref": "csv"})
        self.source["revision"] = 2
        self.delivery.update(status="accepted", evidence="v1")
        self.extra_job(parent="A1", status="planned", needs=["A3"], writes=["other"],
                       binding=None, inputs={})
        self.assertEqual(set(self.plan()["stale"]), {"A4", "A3"})
        self.assertFalse(self.plan()["ready"])
        self.worker.update(inputs={"B1": 2}, revision=2, evidence="v2")
        self.assertEqual(set(self.plan()["stale"]), {"A3"})
        self.delivery.update(inputs={"A4": 2}, revision=2, evidence="v2")
        self.assertEqual(self.plan()["ready"], ["A5"])

    def test_open_revision_blocks_old_accepted_project(self):
        self.finish()
        self.assertTrue(self.plan()["complete"])
        self.source.update(revision=2)
        self.assertFalse(self.plan()["complete"])
        self.assertEqual(set(self.plan()["stale"]), {"A1", "A2", "A3", "A4"})

    def test_withdrawn_return_invalidates_only_rollups_that_used_it(self):
        self.finish()
        self.delivery.update(inputs={"A4": 1})
        self.worker.update(status="cancelled", reason="return withdrawn", revision=2)
        plan = self.plan()
        self.assertFalse(plan["complete"])
        self.assertEqual(set(plan["stale"]), {"A3", "A1"})
        self.delivery.update(inputs={}, revision=2, evidence="scope verified without A4")
        self.assertEqual(set(self.plan()["stale"]), {"A1"})
        self.root.update(inputs={"A3": 2}, evidence="rechecked scope and revised delivery")
        self.assertTrue(self.plan()["complete"])

    def test_unconsumed_cancelled_job_can_close(self):
        self.finish()
        self.worker.update(status="cancelled", reason="optional deliverable declined")
        self.assertTrue(self.plan()["complete"])

    def test_rework_does_not_hide_running_consumer(self):
        self.source.update(status="running", revision=2)
        self.worker.update(status="running", inputs={"B1": 1},
                           binding={"kind": "codex-chat", "ref": "csv"})
        plan = self.plan()
        self.assertIn("A4", plan["in_flight"])
        self.assertIn("A4", plan["stale"])

    def test_old_pins_and_future_pins(self):
        self.source.update(revision=2)
        self.worker.update(inputs={"B1": 1})
        self.assertFalse(self.plan()["ready"])
        self.worker["inputs"]["B1"] = 3
        with self.assertRaisesRegex(ValueError, "future revision"):
            self.plan()

    def test_cancelled_supervisor_reconciles_running_children(self):
        self.delivery.update(status="cancelled", reason="scope changed")
        self.worker.update(status="running", binding={"kind": "codex-chat", "ref": "csv"})
        self.assertIn("A4", self.plan()["recover"])
        self.assertIn("A4", self.plan()["in_flight"])
        self.assertFalse(self.plan()["complete"])

    def test_stop_requires_confirmation_before_releasing_output(self):
        self.extra_job(status="stopping", reason="sent stop to host")
        self.assertIn("A5", self.plan()["recover"])
        self.assertFalse(self.plan()["ready"])

    def test_uncertain_creation_has_only_one_owner(self):
        self.worker.update(status="dispatching", client_thread_id="queue-1")
        self.assertIn("A4", self.plan()["recover"])
        self.extra_job()
        with self.assertRaisesRegex(ValueError, "client_thread_id"):
            self.plan()

    def test_missing_host_does_not_bypass_identity_check(self):
        self.delivery["binding"] = dict(self.research["binding"], host="local")
        with self.assertRaisesRegex(ValueError, "same chat"):
            self.plan()
        self.research["binding"]["host"] = "different-host"
        self.assertTrue(self.plan()["ready"])

    def test_current_chat_cannot_be_reassigned_to_a_subordinate(self):
        self.root["binding"]["ref"] = self.research["binding"]["ref"]
        with self.assertRaisesRegex(ValueError, "same chat"):
            self.plan()
        self.board["tasks"].reverse()
        with self.assertRaisesRegex(ValueError, "same chat"):
            self.plan()

    def test_withdrawn_dependency_keeps_in_flight_and_independent_jobs_visible(self):
        self.source.update(status="cancelled", reason="input withdrawn")
        self.extra_job(parent="A1", needs=[], writes=["independent"])
        self.worker.update(status="running", inputs={"B1": 1},
                           binding={"kind": "codex-chat", "ref": "csv"})
        plan = self.plan()
        self.assertIn("A4", plan["in_flight"])
        self.assertIn("A4", plan["stale"])
        self.assertEqual(plan["ready"], ["A5"])
        self.worker.update(status="accepted", evidence="obsolete")
        self.delivery.update(status="accepted", evidence="old rollup")
        self.assertIn("A3", self.plan()["stale"])

    def test_do_not_review_while_another_job_is_editing_the_result(self):
        self.extra_job(status="running", binding={"kind": "codex-chat", "ref": "writer"})
        self.worker.update(status="review", result="out.csv",
                           binding={"kind": "codex-chat", "ref": "csv"})
        for _ in range(2):
            plan = self.plan()
            self.assertNotIn("A4", plan["review"])
            self.assertIn("A4", plan["waiting"])
            self.board["tasks"].reverse()

    def test_unavailable_input_only_holds_affected_jobs(self):
        self.extra_job(id="B2", parent="A2", writes=[], needs=[])
        self.worker.update(status="running", inputs={"B1": 1},
                           binding={"kind": "codex-chat", "ref": "csv"})
        for state in ("blocked", "stopping"):
            with self.subTest(state=state):
                self.source.update(status=state, reason="check the old material")
                plan = self.plan()
                self.assertIn("A4", plan["in_flight"])
                self.assertIn("A4", plan["stale"])
                self.assertFalse(plan["complete"])
                if state == "blocked":
                    self.assertEqual(plan["ready"], ["B2"])
                    self.assertEqual(draft_order(self.board, "B2")["materials"], {})
                else:
                    self.assertIn("B1", plan["recover"])
                    self.assertIn("max_parallel reached", plan["waiting"]["B2"])
        self.source.update(status="accepted")
        self.assertFalse(self.plan()["stale"])

    def test_cancel_request_holds_return_until_reconciled(self):
        self.worker.update(status="review", result="out.csv",
                           binding={"kind": "codex-chat", "ref": "csv"})
        self.delivery.update(status="stopping", reason="requested stop")
        self.assertIn("A4", self.plan()["recover"])
        self.assertNotIn("A4", self.plan()["review"])
        self.delivery.update(status="running")
        self.assertEqual(self.plan()["review"], ["A4"])

    def test_orphan_work_in_cancelled_branch_does_not_release_a_rollup(self):
        self.delivery.update(status="accepted", evidence="prior report")
        self.worker.update(status="cancelled", reason="cancelled team")
        child = self.extra_job(parent="A4", needs=[], status="running",
                               binding={"kind": "codex-chat", "ref": "orphan"})
        self.board["tasks"].append(dict(id="A6", order_id="order-6", parent="A1",
                                        title="consumer", status="planned", needs=["A3"]))
        plan = self.plan()
        self.assertIn("A5", plan["recover"])
        self.assertNotIn("A6", plan["ready"])
        with self.assertRaisesRegex(ValueError, "not ready"):
            draft_order(self.board, "A6")
        child.update(status="cancelled", reason="stop confirmed")
        self.assertEqual(self.plan()["ready"], ["A6"])

    def test_reject_broken_fields_before_planning(self):
        for key, value in (("revision", True), ("reads", "abc"), ("writes", [None]),
                           ("order_id", " padded"), ("inputs", {"B1": False}),
                           ("inputs", {"B2": 1}), ("client_thread_id", "stale")):
            with self.subTest(key=key):
                bad = copy.deepcopy(self.board)
                bad["tasks"][-1][key] = value
                with self.assertRaises(ValueError):
                    check_board(bad)
        self.board["max_parallel"] = 0
        with self.assertRaises(ValueError):
            self.plan()

    def test_draft_has_minimal_approved_material_and_current_pins(self):
        self.source.update(revision=2, evidence="secret-note", handoff='样品已到,标注为"待复核"\r\n第二行')
        original = copy.deepcopy(self.board)
        draft = draft_order(self.board, "A4")
        self.assertEqual(self.board, original)
        self.assertEqual(draft["inputs"], {"B1": 2})
        self.assertEqual(draft["materials"], {"B1": self.source["handoff"]})
        self.assertNotIn("secret-note", json.dumps(draft))
        self.assertNotIn("example-research-chat", json.dumps(draft))
        self.assertNotIn("writes", draft)
        stream = io.StringIO(newline="")
        csv.writer(stream).writerow(["batch-1", draft["materials"]["B1"]])
        stream.seek(0)
        self.assertEqual(list(csv.reader(stream)), [["batch-1", self.source["handoff"]]])

    def test_draft_never_falls_back_to_private_evidence(self):
        del self.source["handoff"]
        with self.assertRaisesRegex(ValueError, "handoff"):
            draft_order(self.board, "A4")
        self.source["status"] = "running"
        with self.assertRaisesRegex(ValueError, "not ready"):
            draft_order(self.board, "A4")

    def test_artifact_hash_protects_handoff_and_final_acceptance(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "上游资料.txt"
            data = self.source["handoff"].encode("utf-8")
            path.write_bytes(data)
            self.source["artifacts"] = {path.name: hashlib.sha256(data).hexdigest()}
            self.assertFalse(self.plan()["ready"])
            self.assertEqual(check_board(self.board, directory)["ready"], ["A4"])
            self.assertNotIn("artifacts", draft_order(self.board, "A4", directory))
            path.write_bytes(data + b"!")
            changed = check_board(self.board, directory)
            self.assertFalse(changed["ready"])
            self.assertIn("SHA-256 mismatch", changed["stale"]["B1"][0])
            with self.assertRaisesRegex(ValueError, "not ready"):
                draft_order(self.board, "A4", directory)
            self.finish()
            self.assertFalse(check_board(self.board, directory)["complete"])
            path.write_bytes(data)
            self.assertTrue(check_board(self.board, directory)["complete"])
            path.unlink()
            self.assertIn("missing", check_board(self.board, directory)["stale"]["B1"][0])

    def test_untrusted_or_malformed_artifact_paths_are_rejected(self):
        for name in ("../outside", "/etc/file", r"C:\outside", r"..\escape", r"\\server\share",
                     "file.txt:alternate", ".", "sub/../file"):
            with self.subTest(name=name):
                self.source["artifacts"] = {name: "a" * 64}
                with self.assertRaisesRegex(ValueError, "artifact path"):
                    self.plan()
        self.source["artifacts"] = {"test.csv": "no-hash"}
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.plan()

    def test_cli_gate_duplicate_fields_and_nonmutating_draft(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "中文.json"
            command = [sys.executable, "-X", "utf8", str(CHECKER), str(path)]
            def run(*args):
                return subprocess.run(command + list(args), capture_output=True)
            data = json.dumps(self.board, ensure_ascii=False).encode("utf-8-sig")
            path.write_bytes(data)
            self.assertEqual(run("--require-complete").returncode, 2)
            self.assertEqual(json.loads(run("--order", "A4").stdout), draft_order(self.board, "A4"))
            self.assertEqual(path.read_bytes(), data)
            self.finish()
            path.write_text(json.dumps(self.board), encoding="utf-8")
            self.assertEqual(run("--require-complete").returncode, 0)
            path.write_text('{"tasks": [], "tasks": []}', encoding="utf-8")
            invalid = run()
            self.assertEqual(invalid.returncode, 1)
            self.assertIn(b"Duplicate JSON field", invalid.stderr)
