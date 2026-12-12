"""Check a private coordination board and print which jobs can be dispatched."""

import argparse
import json
import re
import sys
from graphlib import CycleError, TopologicalSorter
from pathlib import Path


STATES = {"planned", "dispatching", "running", "accepted", "blocked", "cancelled"}


def has_text(value):
    return isinstance(value, str) and bool(value.strip())


def validate_task(task):
    if not isinstance(task, dict):
        raise ValueError("Each task must be an object.")
    task_id = task.get("id")
    if not has_text(task_id) or not re.fullmatch(r"[AB][1-9][0-9]*", task_id):
        raise ValueError(f"Invalid task ID: {task_id!r}")
    if not has_text(task.get("title")) or "parent" not in task:
        raise ValueError(f"{task_id} needs a title and a parent field.")
    needs = task.get("needs", [])
    if not isinstance(needs, list) or not all(has_text(item) for item in needs):
        raise ValueError(f"{task_id}.needs must be a list of task IDs.")
    if len(needs) != len(set(needs)):
        raise ValueError(f"{task_id} has a duplicate dependency.")
    status = task.get("status")
    if not has_text(status) or status not in STATES:
        raise ValueError(f"{task_id} has an unknown status.")
    binding = task.get("binding")
    if binding is not None or status in {"running", "accepted"}:
        kind = "chatgpt-chat" if task_id.startswith("B") else "codex-chat"
        if task_id == "A1":
            kind = "current"
        if not isinstance(binding, dict) or binding.get("kind") != kind or not has_text(binding.get("ref")):
            raise ValueError(f"{task_id} needs a {kind} binding with a real reference.")
        if "host" in binding and not has_text(binding["host"]):
            raise ValueError(f"{task_id}.binding.host must be a nonempty host ID.")
    if status == "accepted" and not has_text(task.get("evidence")):
        raise ValueError(f"{task_id} needs acceptance evidence.")
    if status in {"blocked", "cancelled"} and not has_text(task.get("reason")):
        raise ValueError(f"{task_id} needs a reason for {status}.")


def check_board(board):
    if not isinstance(board, dict) or not isinstance(board.get("tasks"), list):
        raise ValueError("Expected an object with a tasks array.")
    tasks = {}
    orders = set()
    bindings = {}
    for task in board["tasks"]:
        validate_task(task)
        task_id = task["id"]
        if task_id in tasks:
            raise ValueError(f"Duplicate task ID: {task_id}")
        if task_id != "A1":
            order_id = task.get("order_id")
            if not has_text(order_id) or order_id in orders:
                raise ValueError(f"{task_id} needs a unique order_id to match the sent message.")
            orders.add(order_id)
        if task.get("binding"):
            binding = task["binding"]
            handle = (binding["kind"], binding.get("host"), binding["ref"])
            if handle in bindings:
                raise ValueError(f"{task_id} and {bindings[handle]} refer to the same chat.")
            bindings[handle] = task_id
        tasks[task_id] = task
    if "A1" not in tasks or tasks["A1"]["parent"] is not None:
        raise ValueError("A1 must be the root, with parent set to null.")

    # A supervisor starts before its staff, then closes after their returns.
    # Separate start/finish events also reveal deadlocks across departments.
    order = TopologicalSorter()
    for task_id, task in tasks.items():
        start, finish = (task_id, "start"), (task_id, "finish")
        order.add(finish, start)
        parent = task["parent"]
        if task_id != "A1":
            if not has_text(parent) or parent not in tasks or not parent.startswith("A"):
                raise ValueError(f"{task_id} needs a known A supervisor.")
            order.add(start, (parent, "start"))
            order.add((parent, "finish"), finish)
            supervisor_status = tasks[parent]["status"]
            if supervisor_status == "accepted" and task["status"] not in {"accepted", "cancelled"}:
                raise ValueError(f"{parent} closed before {task_id}.")
            already_started = task["status"] in {"dispatching", "running", "accepted"}
            if supervisor_status in {"planned", "dispatching"} and already_started:
                raise ValueError(f"{task_id} started before supervisor {parent}.")

        unmet = []
        for dep in task.get("needs", []):
            if dep not in tasks:
                raise ValueError(f"{task_id} refers to missing dependency {dep}.")
            order.add(start, (dep, "finish"))
            if tasks[dep]["status"] != "accepted":
                unmet.append(dep)
        status = task["status"]
        if unmet and status in {"dispatching", "running", "accepted"}:
            raise ValueError(f"{task_id} started before acceptance of {', '.join(unmet)}.")

    try:
        order.prepare()
    except CycleError as error:
        cycle = " -> ".join(f"{job}.{phase}" for job, phase in error.args[1])
        raise ValueError(f"Dependency cycle: {cycle}") from error

    ready, in_flight, waiting, blocked = [], [], {}, {}
    for task_id, task in tasks.items():
        status = task["status"]
        if task_id != "A1" and status == "planned":
            pending = [f"needs {dep}" for dep in task.get("needs", []) if tasks[dep]["status"] != "accepted"]
            supervisor = task["parent"]
            while supervisor is not None:
                leader = tasks[supervisor]
                if leader["status"] != "running":
                    pending.append(f"supervisor {supervisor} is {leader['status']}")
                supervisor = leader["parent"]
            if pending:
                waiting[task_id] = pending
            else:
                ready.append(task_id)
        elif task_id != "A1" and status in {"dispatching", "running"}:
            in_flight.append(task_id)
        elif status == "blocked":
            blocked[task_id] = task["reason"]
    return {"ready": ready, "in_flight": in_flight, "waiting": waiting, "blocked": blocked}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path, help="Path to a UTF-8 JSON board")
    args = parser.parse_args()
    try:
        result = check_board(json.loads(args.board.read_text(encoding="utf-8-sig")))
    except (OSError, ValueError) as error:
        print(f"Invalid board: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
