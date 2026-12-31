"""Bind a caller-provided JUnit report to two independently observed file sets."""
from __future__ import annotations

import os
import re
import secrets
import time
from pathlib import Path
from xml.etree import ElementTree as ET

from .files import (Invalid, canonical, clean_rel, digest, hx, label, load, local, locator,
                    outside, plan, read_bytes, require, save, snapshot, stamp, validate_plan)

BEGIN = "runtrail/begin-1"
RUN = "runtrail/receipt-1"
REVIEW = "runtrail/review-1"


def envelope(schema, value):
    return {"format": schema, "data": value, "sha256": digest(value)}


def unwrap(obj, schema):
    require(isinstance(obj, dict) and obj.get("format") == schema and isinstance(obj.get("data"), dict),
            f"Expected {schema}. Chat text and summaries cannot stand in for a run record.")
    require(digest(obj["data"]) == obj.get("sha256"), "Fingerprint mismatch. Reopen the original file.")
    return obj["data"]


def junit(path):
    data = read_bytes(path, 8 * 1024 * 1024)
    try:
        text = data.decode("utf-8-sig")
        require("<!DOCTYPE" not in text.upper() and "<!ENTITY" not in text.upper() and "\0" not in text,
                "JUnit must be plain UTF-8 XML without DTDs or entities")
        tree = ET.fromstring(text)
    except (ET.ParseError, UnicodeError) as exc:
        raise Invalid("Cannot read JUnit XML. Supply the original UTF-8 report.") from exc
    for el in tree.iter():
        if isinstance(el.tag, str) and "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    require(tree.tag in ("testsuites", "testsuite"), "Expected a JUnit testsuite or testsuites root")
    cases, warnings = {}, set()
    for case in tree.iter("testcase"):
        require(len(cases) < 2000, "More than 2000 test cases. Use a smaller report.")
        name = label(case.get("name"), "JUnit case name")
        cls = case.get("classname", "")
        ident = label((cls + "::" if cls else "") + name, "JUnit case ID")
        require(ident not in cases, f"Duplicate JUnit ID {ident!r}. Export unique test names.")
        tags = {child.tag for child in case}
        status = case.get("status", "").lower()
        if tags.intersection({"error", "failure"}) or status in ("failed", "failure", "error"):
            outcome = "failed"
        elif "skipped" in tags or status in ("notrun", "disabled", "skipped", "ignored"):
            outcome = "skipped"
        elif (status not in ("", "run", "passed", "pass", "success", "completed")
              or not tags.issubset({"system-out", "system-err", "properties"})
              or case.get("result", "").lower() not in ("", "completed", "success", "pass", "passed")):
            outcome = "unknown"
        else:
            outcome = "passed"
        cases[ident] = outcome
    for suite in tree.iter():
        if suite.tag in ("testsuite", "testsuites"):
            for k in ("failures", "errors", "skipped", "disabled"):
                if suite.get(k, "0") != "0":
                    warnings.add(k)
            if suite.get("tests") is not None:
                require(suite.get("tests").isdigit() and len(suite.get("tests")) <= 8, "Bad JUnit test count")
                if int(suite.get("tests")) != sum(1 for _ in suite.iter("testcase")):
                    warnings.add("count")
        if suite.tag in ("failure", "error", "skipped", "rerunFailure", "flakyFailure", "rerunError", "flakyError"):
            warnings.add(suite.tag)
    return {"name": label(Path(path).name, "report name"), "sha256": hx(data), "bytes": len(data),
            "cases": dict(sorted(cases.items())), "warnings": sorted(warnings)}


def start(folder, plan_path, report_path, output):
    recipe = plan(plan_path)
    report = outside(report_path, [folder])
    dest = outside(output, [folder])
    require(report != dest, "The start record and the future XML report must have different names.")
    first = snapshot(folder, recipe["inputs"])
    require(not first["missing"], "Missing or empty declared inputs: " + ", ".join(first["missing"]))
    require(not report.exists(), "The report already exists. Use a fresh report path.")
    begin = envelope(BEGIN, {"id": secrets.token_hex(8), "plan": recipe, "started": stamp(),
                             "rootKey": locator(folder), "reportKey": locator(report),
                             "before": first["files"], "startNs": time.time_ns()})
    save(dest, canonical(begin) + b"\n", [folder])
    return {"format": BEGIN, "id": begin["data"]["id"], "files": len(first["files"]), "inputs": recipe["inputs"],
            "output": dest.name, "next": "Run the intended tests separately. Retain the exit code and the new JUnit report."}


def seal(folder, plan_path, start_path, report_path, exit_code, output):
    begin = unwrap(load(start_path), BEGIN)
    recipe = plan(plan_path)
    require(recipe == begin["plan"], "The plan changed after begin. Start a new capture.")
    require(locator(folder) == begin["rootKey"], "Wrong starting folder. Seal in the original workspace.")
    require(locator(report_path) == begin["reportKey"], "Wrong report path. Use the exact destination named at begin.")
    outside(report_path, [folder], new=False)
    report = junit(report_path)
    require(Path(report_path).stat().st_mtime_ns >= begin["startNs"], "Report timestamp predates begin")
    end = snapshot(folder, recipe["inputs"])
    require(hx(read_bytes(report_path, 8 * 1024 * 1024)) == report["sha256"], "Report changed while sealing.")
    run = envelope(RUN, {"id": begin["id"], "started": begin["started"], "finished": stamp(),
                         "plan": recipe, "before": begin["before"], "after": end["files"],
                         "missing": end["missing"], "exit": exit_code, "report": report})
    validate_run(run)
    save(output, canonical(run) + b"\n", [folder])
    reasons = run_reasons(run["data"])
    return {"format": RUN, "id": begin["id"], "sha256": run["sha256"], "output": Path(output).name,
            "cases": len(report["cases"]), "issues": reasons, "recorded": True}


def valid_hash(h):
    return isinstance(h, str) and re.fullmatch(r"[a-f0-9]{64}", h) is not None


def check_files(files):
    require(isinstance(files, dict) and len(files) <= 4096, "Invalid file list")
    for name, h in files.items():
        clean_rel(name)
        require(valid_hash(h), "Invalid file fingerprint")


def validate_run(enclosed):
    r = unwrap(enclosed, RUN)
    p = validate_plan(r["plan"])
    require(r["plan"] == p and isinstance(r["id"], str) and re.fullmatch("[0-9a-f]{16}", r["id"]),
            "Incomplete run identity or inconsistent plan")
    for n in ("started", "finished"):
        require(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}Z", r[n]), "Unrecognized UTC timestamp")
    require(type(r["exit"]) is int, "No exit status")
    for group in ("before", "after"):
        check_files(r[group])
        require(all(any(f == name or f.startswith(name + "/") for name in p["inputs"])
                    for f in r[group]), "File outside recorded inputs")
    require(all(any(f == name or f.startswith(name + "/") for f in r["before"])
                for name in p["inputs"]), "Recorded input missing from before snapshot")
    require(isinstance(r["missing"], list) and all(name in p["inputs"] for name in r["missing"]),
            "Invalid input list")
    q = r["report"]
    require(valid_hash(q["sha256"]) and type(q["bytes"]) is int and q["bytes"] > 0, "Invalid report fingerprint")
    label(q["name"], "report name")
    require(isinstance(q["cases"], dict) and len(q["cases"]) <= 2000 and isinstance(q["warnings"], list),
            "Bad JUnit metadata")
    for name, outcome in q["cases"].items():
        label(name, "case")
        require(outcome in ("passed", "failed", "skipped", "unknown"), "Invalid JUnit outcome")
    return r


def run_reasons(run):
    """Reasons the historical receipt itself is insufficient, independent of today's files."""
    q = run["report"]
    issues = []
    if run["exit"] != 0:
        issues.append("nonzero_exit")
    if run["after"] != run["before"] or run["missing"]:
        issues.append("changed_during_run")
    if run["finished"] < run["started"]:
        issues.append("clock")
    if not q["cases"]:
        issues.append("empty_report")
    if set(q["cases"]) != set(run["plan"]["tests"]):
        issues.append("case_list")
    if q["warnings"]:
        issues.append("suite_warning")
    if any(value != "passed" for value in q["cases"].values()):
        issues.append("not_all_passed")
    if run["plan"]["unknown"]:
        issues.append("unresolved_conditions")
    return issues
