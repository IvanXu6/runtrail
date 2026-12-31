"""Inspect today's observations. Only paths supplied on the command line are opened."""
from __future__ import annotations

from pathlib import Path
from . import VERSION
from .actions import advise
from .files import (Invalid, canonical, digest, hx, label, load, local, locator, plan,
                    require, snapshot, stamp, validate_plan)
from .evidence import REVIEW, check_files, junit, run_reasons, validate_run, valid_hash


def delta(was, now):
    return [{"file": f, "kind": "added" if f not in was else "missing" if f not in now else "changed",
             "old": was.get(f), "new": now.get(f)}
            for f in sorted(was.keys() | now.keys()) if was.get(f) != now.get(f)]


def grade(basis, *, legacy=False, version=VERSION):
    """Pure, replayable judgement. The previous human selection is never an input."""
    run = validate_run(basis["record"]) if basis["record"] is not None else None
    common, unknown = [], []
    checked = basis["checkedReport"]
    if run is None:
        unknown.append("missing_receipt")
    else:
        for issue in run_reasons(run):
            (unknown if issue in ("clock", "unresolved_conditions", "empty_report") else common).append(issue)
        if not checked:
            unknown.append("missing_report")
        else:
            if checked.get("sha256") != run["report"]["sha256"]:
                common.append("wrong_report")
            elif any(checked.get(k) != run["report"][k] for k in ("cases", "warnings", "bytes")):
                common.append("report_metadata")
    results = []
    for folder in basis["folders"]:
        errors, gaps = list(common), list(unknown)
        changes, context_diff, tests_added, tests_dropped = [], [], [], []
        info = folder.get("snapshot")
        new = folder.get("plan")
        if new is None:
            gaps.append("missing_plan")
        if folder.get("problem"):
            gaps.append(folder["problem"])
        if info is None:
            gaps.append("not_scanned")
        else:
            check_files(info["files"])
            require(isinstance(info["missing"], list), "Invalid current inventory")
            if info["missing"]:
                errors.append("missing_inputs")
        if new is not None:
            require(validate_plan(new) == new, "Incomplete current plan")
            if new["unknown"]:
                gaps.append("current_unknown")
        if run and new:
            old = run["plan"]
            if old["command"] != new["command"]:
                errors.append("command")
            if old["tests"] != new["tests"]:
                errors.append("scope")
                tests_added = sorted(set(new["tests"]) - set(old["tests"]))
                tests_dropped = sorted(set(old["tests"]) - set(new["tests"]))
            if old["inputs"] != new["inputs"]:
                errors.append("input_scope")
            for key in sorted(old["context"].keys() | new["context"].keys()):
                a, b = old["context"].get(key), new["context"].get(key)
                if a != b:
                    context_diff.append({"name": key, "was": a, "now": b})
            if any(v["was"] is not None and v["now"] is not None for v in context_diff):
                errors.append("context")
            if any(v["was"] is None or v["now"] is None for v in context_diff):
                gaps.append("context_gap")
            if info is not None and old["inputs"] == new["inputs"]:
                changes = delta(run["before"], info["files"])
                if changes:
                    errors.append("files")
        file_match = None
        if run and new and info is not None and new["inputs"] == run["plan"]["inputs"]:
            file_match = not changes and not info["missing"]
        status = "different" if errors else "unknown" if gaps else "match"
        results.append({"label": folder["label"], "folder": folder["name"], "fileMatch": file_match,
                        "status": status, "errors": errors, "gaps": gaps, "changes": changes,
                        "contextDiff": context_diff, "addedTests": tests_added, "droppedTests": tests_dropped})
    matches = [x["label"] for x in results if x["status"] == "match"]
    if len(matches) > 1:
        action = "choose_after_review"
    elif matches:
        action = "inspect_report"
    elif "missing_receipt" in unknown:
        action = "recover_receipt"
    elif "missing_report" in unknown:
        action = "recover_report"
    elif common or all(x["errors"] for x in results):
        action = "rerun_requested_tests"
    else:
        action = "complete_evidence"
    assessment = {"matching": matches, "action": action, "rows": results,
                  "runIssues": common, "runGaps": unknown,
                  "during": delta(run["before"], run["after"]) if run else []}
    # Reviews predating 1.0.1 retain the exact action they recorded.
    if not legacy:
        assessment.update(advise(basis, assessment, scoped=version != "1.0.1"))
    return assessment


def observe(record_path, report_path, plan_path, at, overrides):
    require(1 <= len(at) <= 8, "Specify 1–8 --at LABEL FOLDER pairs")
    labels = [label(t[0], "folder label", 60) for t in at]
    require(len(set(s.casefold() for s in labels)) == len(labels), "Use different folder labels")
    require(len({k for k, _ in overrides}) == len(overrides)
            and all(k in labels for k, _ in overrides), "Unknown or duplicate --for-plan label")
    plans = {k: plan(p) for k, p in overrides}
    shared = plan(plan_path) if plan_path else None
    try:
        record = load(record_path) if record_path else None
    except FileNotFoundError:
        record = None
    if record is not None:
        validate_run(record)
    checked = None
    if record and report_path:
        try:
            checked = junit(report_path)
        except FileNotFoundError:
            pass
    folders, seen = [], set()
    for name, root in at:
        request = plans.get(name, shared)
        entry = {"label": name, "name": Path(root).name or "workspace", "plan": request,
                 "snapshot": None, "problem": None}
        if record and request:
            try:
                path = local(root)
                if not path.is_dir():
                    entry["problem"] = "folder_missing"
                else:
                    st = path.stat()
                    ident = (st.st_dev, st.st_ino)
                    if ident in seen:
                        entry["problem"] = "same_folder"
                        for prev in folders:
                            if prev.get("_ident") == ident:
                                prev["problem"] = "same_folder"
                        entry["_ident"] = ident
                    else:
                        seen.add(ident)
                        entry["_ident"] = ident
                        entry["snapshot"] = snapshot(path, request["inputs"])
            except (OSError, Invalid) as exc:
                entry["problem"] = "unsafe_or_unreadable"
                entry["detail"] = str(exc) if isinstance(exc, Invalid) else type(exc).__name__
        folders.append(entry)
    for f in folders:
        f.pop("_ident", None)
    return {"checkedAt": stamp(), "record": record, "checkedReport": checked, "folders": folders}


def package(basis, review=None, demo=False):
    assessment = grade(basis)
    content = {"version": VERSION, "basis": basis, "assessment": assessment, "demo": bool(demo or (basis["record"] and basis["record"]["data"].get("synthetic")))}
    body = canonical(content).decode("utf8")
    choice = review or {"selected": None, "note": ""}
    check_choice(choice, assessment)
    return {"format": REVIEW, "payload": body, "sha256": hx(body.encode("utf8")), "review": choice}


def check_choice(choice, assessment):
    require(isinstance(choice, dict) and set(choice) == {"selected", "note"}
            and choice["selected"] in [None] + [r["label"] for r in assessment["rows"]], "Unknown review label")
    note = choice["note"]
    require(isinstance(note, str) and len(note) <= 1000 and "\x00" not in note, "Note must be ≤1000 characters")


def reopen(doc):
    from .files import loads
    require(isinstance(doc, dict) and doc.get("format") == REVIEW and isinstance(doc.get("payload"), str),
            "Open the review JSON, not a test receipt or a chat transcript.")
    require(hx(doc["payload"].encode("utf8")) == doc.get("sha256"), "Review fingerprint mismatch. Use the original export.")
    data = loads(doc["payload"])
    b = data["basis"]
    require(isinstance(b["folders"], list) and 1 <= len(b["folders"]) <= 8, "Bad folder list")
    require(len(set(label(k["label"], "folder", 60) for k in b["folders"])) == len(b["folders"]), "Duplicate label")
    require("version" not in data or data["version"] in ("1.0.1", VERSION), "Unsupported snapshot version.")
    require(data["assessment"] == grade(b, legacy="version" not in data, version=data.get("version")),
            "Saved verdict disagrees with the retained evidence. Check again.")
    check_choice(doc["review"], data["assessment"])
    return data
