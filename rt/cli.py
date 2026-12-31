"""Local CLI. No shell, network, repository or test-runner dependency."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from . import VERSION
from .actions import CAPTURE, SCOPE
from .compare import check_choice, observe, package, reopen
from .evidence import seal, start
from .files import Invalid, canonical, load, require, save
from .search import find
from .view import read_review, render, text_report


def parser():
    base = argparse.ArgumentParser(add_help=False)
    base.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="machine output")
    base.add_argument("--en", action="store_true", default=argparse.SUPPRESS, help="English summary")
    p = argparse.ArgumentParser(prog="runtrail", parents=[base],
        description="Match a historical test receipt to local workspaces. Never runs tests or switches directories.")
    p.add_argument("--version", action="version", version=VERSION)
    actions = p.add_subparsers(dest="cmd", required=True)
    def action(name, msg):
        return actions.add_parser(name, description=msg, help=msg, parents=[base])
    action("doctor", "Show runtime and limits")
    for name in ("begin", "seal"):
        q = action(name, "Record inputs before a test" if name == "begin" else "Read a new JUnit report and capture inputs again")
        if name == "begin":
            q.epilog = CAPTURE[1] + " " + SCOPE[1]
        q.add_argument("root", help="workspace to read")
        q.add_argument("--plan", required=True, help="approved JSON describing inputs and exact case IDs")
        q.add_argument("--report", required=True, help="new XML path outside workspace, absent at begin")
        if name == "seal":
            q.add_argument("--start", required=True, help="record from begin")
            q.add_argument("--exit", type=int, required=True, help="test runner exit code, supplied by the caller")
        q.add_argument("--out", required=True, help="new JSON file outside the workspace")
    q = action("find", "Rank explicit receipts without choosing or excluding failures")
    q.add_argument("query")
    q.add_argument("receipts", nargs="+", help="one or more receipt files")
    q.add_argument("--aliases", help="optional operator-supplied JSON maps terms to replacements")
    q.add_argument("--mode", choices=("rank", "keyword", "latest"), default="rank")
    q = action("check", "Read a receipt, original XML and today's declared folders. Omit missing evidence.")
    q.add_argument("--record", help="receipt from seal")
    q.add_argument("--report", help="original JUnit XML, compared by SHA-256")
    q.add_argument("--plan", help="current request shared by folders")
    q.add_argument("--for-plan", nargs=2, action="append", default=[], metavar=("LABEL", "PLAN"),
                   help="replace the full request for one label")
    q.add_argument("--at", nargs=2, action="append", required=True, metavar=("LABEL", "DIR"),
                   help="repeat for each distinct local workspace")
    q.add_argument("--out", help="new .html or .json review outside all workspaces")
    q = action("open", "Replay the retained snapshot, without rereading workspaces")
    q.add_argument("review", help="review JSON or single exported HTML file")
    q.add_argument("--choose", help="operator's explicit label, never a test verdict")
    q.add_argument("--note", help="operator note, never a command")
    q.add_argument("--out", help="new .html or .json review")
    return p


def output(doc, destination, roots):
    if not destination:
        return
    suffix = Path(destination).suffix.lower()
    require(suffix in (".json", ".html"), "Choose a new .html or .json review file")
    content = render([doc]) if suffix == ".html" else canonical(doc) + b"\n"
    save(destination, content, roots)


def execute(a):
    if a.cmd == "doctor":
        return {"tool": "runtrail", "version": VERSION, "python": sys.version.split()[0],
                "network": False, "executesCommands": False, "report": "JUnit XML", "maxFiles": 4096,
                "dependencies": "Python 3.11+ standard library"}
    lang = int(getattr(a, "en", False))
    if a.cmd == "begin":
        result = start(a.root, a.plan, a.report, a.out)
        return {**result, "version": VERSION, "scopeNotice": SCOPE[lang], "beforeTesting": CAPTURE[lang]}
    if a.cmd == "seal":
        result = seal(a.root, a.plan, a.start, a.report, a.exit, a.out)
        return {**result, "version": VERSION, "scopeNotice": SCOPE[lang]}
    if a.cmd == "find":
        return {"version": VERSION, **find(a.query, a.receipts, load(a.aliases) if a.aliases else None, a.mode)}
    if a.cmd == "check":
        basis = observe(a.record, a.report, a.plan, a.at, a.for_plan)
        doc = package(basis)
        roots = [r for _, r in a.at]
    else:
        doc = read_review(a.review)
        roots = []
        if a.choose is not None or a.note is not None:
            require(a.out, "Use --out to retain a new copy of your review")
            if a.choose is not None:
                doc["review"]["selected"] = a.choose
            if a.note is not None:
                doc["review"]["note"] = a.note
    data = reopen(doc)
    output(doc, a.out, roots)
    if not getattr(a, "json", False):
        return text_report(doc, int(getattr(a, "en", False)))
    b = data["basis"]
    return {"format": "runtrail/check-1", "replay": a.cmd == "open", "demo": data["demo"],
            "version": VERSION, "snapshotVersion": data.get("version", "1.0.0"),
            "scopeNotice": SCOPE[lang],
            "snapshot": b["checkedAt"], "fingerprint": doc["sha256"],
            "receipt": b["record"]["sha256"] if b["record"] else None,
            "report": b["checkedReport"]["sha256"] if b["checkedReport"] else None,
            "assessment": data["assessment"], "review": doc["review"],
            "output": Path(a.out).name if a.out else None}


def main(argv=None):
    args = parser().parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf8", errors="backslashreplace")
    try:
        result = execute(args)
        print(result if isinstance(result, str) else canonical(result).decode())
        return 0
    except (Invalid, OSError, UnicodeError, KeyError, TypeError, ValueError, IndexError, AttributeError, RecursionError) as exc:
        if isinstance(exc, (Invalid, OSError)):
            message = str(exc)
        else:
            message = "Incomplete or invalid data. Check the input file type and schema."
        print(canonical({"error": message, "exit": 2}).decode() if getattr(args, "json", False)
              else "runtrail: " + message, file=sys.stderr)
        return 2
