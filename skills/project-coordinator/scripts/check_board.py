"""Validate a private A/B board and plan one dispatch batch. No I/O except the CLI."""

import argparse
import hashlib
import json
import posixpath
import re
import stat
import sys
from collections import defaultdict
from graphlib import CycleError, TopologicalSorter
from pathlib import Path, PureWindowsPath


IN_FLIGHT = {"dispatching", "running", "stopping"}
CLOSED = {"accepted", "cancelled"}
STARTED = IN_FLIGHT | {"review", "accepted"}
STATES = STARTED | {"planned", "blocked", "cancelled"}


def has_text(value):
    return isinstance(value, str) and bool(value.strip())


def positive_int(value):
    return type(value) is int and value > 0


def identifier(value):
    return has_text(value) and value == value.strip() and value.isprintable()


def resource_key(value):
    # Logical resources only. Never dereference paths from a board.
    return posixpath.normpath(value.replace("\\", "/")).casefold()


def artifact_problem(artifacts, root):
    """Verify explicitly declared local files, without following directory links."""
    if not artifacts:
        return None
    if root is None:
        return "artifact verification requires --verify-root"
    for name, expected in artifacts.items():
        path = Path(root)
        try:
            for part in PureWindowsPath(name).parts:
                path = path / part
                info = path.lstat()
                if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    return f"linked artifact path: {name}"
            if not stat.S_ISREG(info.st_mode):
                return f"not a regular file: {name}"
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
        except (OSError, ValueError):
            return f"missing or unreadable artifact: {name}"
        if digest.hexdigest() != expected.lower():
            return f"SHA-256 mismatch: {name}"
    return None


def validate_task(task):
    if not isinstance(task, dict):
        raise ValueError("Each task must be an object.")
    job = task.get("id")
    if not has_text(job) or not re.fullmatch(r"[AB][1-9][0-9]*", job):
        raise ValueError(f"Invalid task ID: {job!r}")
    if not has_text(task.get("title")) or "parent" not in task:
        raise ValueError(f"{job} needs a title and a parent field.")
    for key in ("needs", "reads", "writes"):
        items = task.get(key, [])
        if not isinstance(items, list) or not all(map(identifier, items)):
            raise ValueError(f"{job}.{key} must be a list of identifiers.")
        if len(items) != len(set(items)):
            raise ValueError(f"{job} has duplicate entries in {key}.")
    if not positive_int(task.get("revision", 1)):
        raise ValueError(f"{job}.revision must be a positive integer.")
    artifacts = task.get("artifacts", {})
    if not isinstance(artifacts, dict):
        raise ValueError(f"{job}.artifacts must map relative paths to SHA-256 digests.")
    for name, digest in artifacts.items():
        if not identifier(name) or ":" in name:
            raise ValueError(f"{job} needs a relative artifact path.")
        path = PureWindowsPath(name)
        if path.anchor or not path.parts or any(part.endswith((" ", ".")) for part in path.parts):
            raise ValueError(f"{job} needs a relative artifact path without traversal.")
        if not has_text(digest) or not re.fullmatch(r"[a-fA-F0-9]{64}", digest):
            raise ValueError(f"{job} needs a SHA-256 digest for {name}.")
    pins = task.get("inputs", {})
    if not isinstance(pins, dict) or not all(map(positive_int, pins.values())):
        raise ValueError(f"{job}.inputs must map task IDs to positive revisions.")
    status = task.get("status")
    if not has_text(status) or status not in STATES:
        raise ValueError(f"{job} has an unknown status.")
    if job == "A1" and status == "dispatching":
        raise ValueError("A1 is the current chat and cannot be dispatched.")
    if "client_thread_id" in task:
        if not job.startswith("A") or job == "A1" or status == "planned" or not identifier(task["client_thread_id"]):
            raise ValueError(f"{job} has an invalid client_thread_id.")
    binding = task.get("binding")
    if binding is not None or status in {"running", "review", "accepted"}:
        kind = "current" if job == "A1" else ("codex-chat" if job.startswith("A") else "chatgpt-chat")
        if not isinstance(binding, dict) or binding.get("kind") != kind or not identifier(binding.get("ref")):
            raise ValueError(f"{job} needs a {kind} binding with a real reference.")
        for key in ("host", "turn"):
            if key in binding and not identifier(binding[key]):
                raise ValueError(f"{job}.binding.{key} must be a nonempty ID.")
    for field in ("scope", "acceptance", "handoff"):
        if field in task and not has_text(task[field]):
            raise ValueError(f"{job}.{field} must be nonempty text.")
    if status == "accepted" and not has_text(task.get("evidence")):
        raise ValueError(f"{job} needs acceptance evidence.")
    if status == "review" and not has_text(task.get("result")):
        raise ValueError(f"{job} needs a result to review.")
    if status in {"blocked", "cancelled", "stopping"} and not has_text(task.get("reason")):
        raise ValueError(f"{job} needs a reason for {status}.")


def index_tasks(board):
    if not isinstance(board, dict) or not isinstance(board.get("tasks"), list):
        raise ValueError("Expected an object with a tasks array.")
    if "max_parallel" in board and not positive_int(board["max_parallel"]):
        raise ValueError("max_parallel must be a positive integer.")
    tasks, owners = {}, {}
    hosts = defaultdict(set)
    for task in board["tasks"]:
        validate_task(task)
        job = task["id"]
        if job in tasks:
            raise ValueError(f"Duplicate task ID: {job}")
        for key in ("order_id", "client_thread_id"):
            if key not in task and (key != "order_id" or job == "A1"):
                continue
            value = task.get(key)
            if not identifier(value) or (key, value) in owners:
                raise ValueError(f"{job} needs a unique {key}.")
            owners[key, value] = job
        binding = task.get("binding")
        if binding:
            # The project lead also occupies a Codex thread, even though its kind is "current".
            kind = "codex-chat" if job == "A1" else binding["kind"]
            known = hosts[kind, binding["ref"]]
            host = binding.get("host") if kind == "codex-chat" else None
            if known and (host is None or None in known or host in known):
                raise ValueError(f"{job} may refer to the same chat as another task.")
            known.add(host)
        tasks[job] = task
    if "A1" not in tasks or tasks["A1"]["parent"] is not None:
        raise ValueError("A1 must be the root, with parent set to null.")
    return tasks


def task_graph(tasks):
    # Two events per task catch cycles involving both reporting and input edges.
    graph = TopologicalSorter()
    children = defaultdict(list)
    for job, task in tasks.items():
        start, finish = (job, "start"), (job, "finish")
        graph.add(finish, start)
        parent = task["parent"]
        if job != "A1":
            if not has_text(parent) or parent not in tasks or not parent.startswith("A"):
                raise ValueError(f"{job} needs a known A supervisor.")
            children[parent].append(job)
            graph.add(start, (parent, "start"))
            graph.add((parent, "finish"), finish)
            supervisor = tasks[parent]["status"]
            if supervisor in {"review", "accepted"} and task["status"] not in CLOSED:
                raise ValueError(f"{parent} closed before {job}.")
            if supervisor in {"planned", "dispatching"} and task["status"] in STARTED:
                raise ValueError(f"{job} started before supervisor {parent}.")
        for dep in task.get("needs", []):
            if dep not in tasks:
                raise ValueError(f"{job} refers to missing dependency {dep}.")
            graph.add(start, (dep, "finish"))
    try:
        events = list(graph.static_order())
    except CycleError as error:
        cycle = " -> ".join(f"{job}.{phase}" for job, phase in error.args[1])
        raise ValueError(f"Dependency cycle: {cycle}") from error
    return children, events


def stale_results(tasks, children, events, verify_root):
    """Propagate revised inputs forward and revised returns up, never to peers."""
    stale = defaultdict(list)
    for job, phase in events:
        task = tasks[job]
        status, parent = task["status"], task["parent"]
        needs, pins = task.get("needs", []), task.get("inputs", {})
        if phase == "start":
            unknown = set(pins).difference(needs, children[job])
            if unknown:
                raise ValueError(f"{job}.inputs has unrelated IDs: {sorted(unknown)}.")
            if status in STARTED and parent in stale:
                stale[job].append(f"supervisor {parent} has stale inputs")
            deps = needs
        elif status == "cancelled":
            # A withdrawn team can still have work in progress further down its tree.
            for child in children[job]:
                if tasks[child]["status"] not in CLOSED or child in stale:
                    stale[job].append(f"reconcile cancelled branch {child}")
            continue
        elif status in {"review", "accepted"}:
            problem = artifact_problem(task.get("artifacts"), verify_root)
            if problem:
                stale[job].append(problem)
            deps = []
            for child in children[job]:
                if tasks[child]["status"] == "accepted":
                    deps.append(child)
                elif child in stale:
                    stale[job].append(f"unresolved branch {child}")
                elif child in pins:
                    stale[job].append(f"withdrawn return {child}")
        else:
            continue
        if status == "cancelled":
            continue
        for dep in deps:
            source = tasks[dep]
            current = source.get("revision", 1)
            if status not in STARTED and dep not in pins:
                continue
            # Old boards implicitly consumed revision 1. Never infer a newer pin.
            used = pins.get(dep, 1)
            if used > current:
                raise ValueError(f"{job}.inputs refers to a future revision of {dep}.")
            if used != current:
                stale[job].append(f"{dep} r{used} -> r{current}")
            elif source["status"] == "cancelled":
                stale[job].append(f"withdrawn input {dep}")
            elif source["status"] in {"blocked", "stopping"}:
                # A previously accepted input may be put on hold without a new revision.
                stale[job].append(f"input {dep} is {source['status']}")
            elif dep in stale:
                stale[job].append(f"stale input {dep}")
            elif status in STARTED and source["status"] != "accepted":
                raise ValueError(f"{job} started before acceptance of {dep}.")
    return dict(stale)


def plan_batch(tasks, children, stale, limit):
    """Reserve active resources first, then admit eligible jobs in board order."""
    ready, in_flight, review = [], [], []
    waiting, blocked, recover, conflicts = {}, {}, {}, {}
    readers, writers = defaultdict(list), defaultdict(list)
    remaining = limit

    def reserve(job, active):
        task = tasks[job]
        writes = set(map(resource_key, task.get("writes", [])))
        reads = set(map(resource_key, task.get("reads", []))) - writes
        clashes = {other for key in writes | reads for other in writers[key]}
        clashes.update(other for key in writes for other in readers[key])
        if not clashes or active:
            for key in writes:
                writers[key].append(job)
            for key in reads:
                readers[key].append(job)
        return sorted(clashes)

    # A supervisor waiting for its team must not consume the team's last slot.
    for job, task in tasks.items():
        status = task["status"]
        if status in IN_FLIGHT or status == "review":
            overlaps = reserve(job, active=True)
            if overlaps:
                conflicts[job] = overlaps
        if status == "blocked":
            blocked[job] = task["reason"]
        if status in IN_FLIGHT and job != "A1":
            in_flight.append(job)
            if not children[job]:
                remaining -= 1
        if status in {"dispatching", "stopping"}:
            recover[job] = "verify delivery" if status == "dispatching" else "verify stop"

    # A collision affects both participants regardless of which was indexed first.
    disputed = set(conflicts)
    for others in conflicts.values():
        disputed.update(others)
    for job, task in tasks.items():
        status = task["status"]
        if status in CLOSED or (job == "A1" and status != "review"):
            continue
        pending = []
        leader = task["parent"]
        while leader:
            state = tasks[leader]["status"]
            if state != "running":
                pending.append(f"supervisor {leader} is {state}")
            if state in {"cancelled", "stopping"}:
                recover[job] = f"reconcile with {leader} ({state})"
            if leader in stale:
                pending.append(f"stale supervisor {leader}")
            leader = tasks[leader]["parent"]
        if status == "review":
            if job in disputed:
                pending.append("resolve resource conflict before review")
            if pending:
                waiting[job] = pending
            elif job not in stale:
                review.append(job)
            continue
        if status != "planned":
            continue
        pending.extend(f"needs {dep}" for dep in task.get("needs", [])
                       if tasks[dep]["status"] != "accepted" or dep in stale)
        pending.extend(stale.get(job, []))
        if not pending and not children[job] and remaining <= 0:
            pending.append("max_parallel reached")
        if not pending:
            clashes = reserve(job, active=False)
            if clashes:
                pending.append("resource busy: " + ", ".join(clashes))
        if pending:
            waiting[job] = pending
        else:
            ready.append(job)
            if not children[job]:
                remaining -= 1
    complete = (tasks["A1"]["status"] == "accepted" and not stale
                and all(task["status"] in CLOSED for task in tasks.values()))
    return {"ready": ready, "in_flight": in_flight, "waiting": waiting, "blocked": blocked,
            "review": review, "recover": recover, "conflicts": conflicts, "stale": stale,
            "complete": complete}


def check_board(board, verify_root=None):
    tasks = index_tasks(board)
    children, events = task_graph(tasks)
    stale = stale_results(tasks, children, events, verify_root)
    return plan_batch(tasks, children, stale, board.get("max_parallel", len(tasks)))


def draft_order(board, job, verify_root=None):
    """Whitelist only the fields intended for the recipient. Never send anything."""
    result = check_board(board, verify_root)
    if job not in result["ready"]:
        raise ValueError(f"{job} is not ready for dispatch.")
    tasks = {task["id"]: task for task in board["tasks"]}
    task = tasks[job]
    for field in ("scope", "acceptance"):
        if field not in task:
            raise ValueError(f"{job} needs {field} for an order draft.")
    draft = {key: task[key] for key in ("id", "parent", "order_id", "title", "scope", "acceptance")}
    draft.update(revision=task.get("revision", 1), inputs={}, materials={})
    for dep in task.get("needs", []):
        if "handoff" not in tasks[dep]:
            raise ValueError(f"{dep} needs an approved handoff for {job}.")
        draft["inputs"][dep] = tasks[dep].get("revision", 1)
        draft["materials"][dep] = tasks[dep]["handoff"]
    return draft


def unique_fields(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON field: {key!r}")
        obj[key] = value
    return obj


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path, help="Path to a UTF-8 JSON board")
    parser.add_argument("--verify-root", type=Path, help="Trusted base directory for local artifact hashes")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--order", metavar="ID", help="Print a draft for a ready job without sending")
    mode.add_argument("--require-complete", action="store_true", help="Exit 2 if not fully accepted")
    args = parser.parse_args()
    try:
        board = json.loads(args.board.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_fields)
        if args.order is not None:
            result = draft_order(board, args.order, args.verify_root)
        else:
            result = check_board(board, args.verify_root)
    except (OSError, ValueError, RecursionError) as error:
        print(f"Invalid board: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 2 if args.require_complete and not result["complete"] else 0


if __name__ == "__main__":
    sys.exit(main())
