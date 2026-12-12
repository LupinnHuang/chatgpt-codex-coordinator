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
check_board = runpy.run_path(str(CHECKER))["check_board"]


class BoardTest(unittest.TestCase):
    def setUp(self):
        self.board = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        self.by_id = {task["id"]: task for task in self.board["tasks"]}

    def test_verified_handoff_across_departments(self):
        result = check_board(self.board)
        self.assertEqual(result["ready"], ["A4"])
        self.assertEqual(result["in_flight"], ["A2", "A3"])

    def test_no_dispatch_while_upstream_is_still_generating(self):
        self.by_id["B1"]["status"] = "running"
        result = check_board(self.board)
        self.assertFalse(result["ready"])
        self.assertIn("needs B1", result["waiting"]["A4"])

    def test_uncertain_send_is_not_ready_for_a_second_dispatch(self):
        self.by_id["A4"]["status"] = "dispatching"
        result = check_board(self.board)
        self.assertIn("A4", result["in_flight"])
        self.assertNotIn("A4", result["ready"])

    def test_work_orders_are_unambiguous_after_restart(self):
        self.by_id["A4"]["order_id"] = self.by_id["B1"]["order_id"]
        with self.assertRaisesRegex(ValueError, "order_id"):
            check_board(self.board)

    def test_distinct_roles_must_have_distinct_chat_bindings(self):
        self.by_id["A3"]["binding"] = self.by_id["A2"]["binding"]
        with self.assertRaisesRegex(ValueError, "same chat"):
            check_board(self.board)

    def test_chatgpt_leaf_requires_chatgpt_binding_and_acceptance_evidence(self):
        self.by_id["B1"]["binding"]["kind"] = "codex-chat"
        with self.assertRaises(ValueError):
            check_board(self.board)
        self.by_id["B1"]["binding"]["kind"] = "chatgpt-chat"
        del self.by_id["B1"]["evidence"]
        with self.assertRaises(ValueError):
            check_board(self.board)

    def test_leaf_cannot_supervise_and_parent_cannot_close_early(self):
        self.by_id["A4"]["parent"] = "B1"
        with self.assertRaises(ValueError):
            check_board(self.board)
        self.by_id["A4"]["parent"] = "A3"
        self.by_id["A3"].update(status="accepted", evidence="example result")
        with self.assertRaises(ValueError):
            check_board(self.board)

    def test_cross_department_start_finish_deadlock(self):
        for task_id in ("A2", "B1"):
            self.by_id[task_id]["status"] = "planned"
            self.by_id[task_id].pop("binding")
        self.by_id["A2"]["needs"] = ["A4"]
        with self.assertRaisesRegex(ValueError, "cycle"):
            check_board(self.board)

    def test_ancestor_hold_stops_dispatch_without_losing_running_chats(self):
        self.by_id["A1"].update(status="blocked", reason="User paused the project.")
        result = check_board(self.board)
        self.assertIn("supervisor A1 is blocked", result["waiting"]["A4"])
        self.assertIn("A3", result["in_flight"])

    def test_cancelled_dependency_does_not_release_consumer(self):
        self.by_id["B1"].update(status="cancelled", reason="Research scope changed.")
        result = check_board(self.board)
        self.assertFalse(result["ready"])
        self.assertIn("needs B1", result["waiting"]["A4"])

    def test_cli_accepts_bom_and_reports_invalid_json_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "中文 board.json"
            data = json.dumps(self.board, ensure_ascii=False).encode("utf-8-sig")
            path.write_bytes(data)
            command = [sys.executable, "-X", "utf8", str(CHECKER), str(path)]
            run = subprocess.run(command, capture_output=True, check=True)
            self.assertEqual(json.loads(run.stdout)["ready"], ["A4"])
            self.assertEqual(path.read_bytes(), data)
            path.write_bytes(b"{")
            run = subprocess.run(command, capture_output=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn(b"Invalid board", run.stderr)


if __name__ == "__main__":
    unittest.main()
