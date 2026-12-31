"""Translate a comparison into scoped actions shared by CLI, HTML and handover."""
SCOPE = [
    "运行条件由操作者填写。请核实输入清单外的配置和外部状态。",
    "Conditions are operator-supplied. Verify configuration outside inputs and any external state.",
]
CAPTURE = [
    "运行前请检查 inputs 是否包含测试实际读取的配置。若漏列，请更新计划并重新 begin。未核实的条件写进 unknown。",
    "Before testing, include configuration the tests read in inputs. If anything is missing, update the plan and begin again. List unverified conditions in unknown.",
]


def pending(row, folder, run):
    """Name missing evidence instead of treating a different value as missing."""
    request = folder.get("plan")
    fields = [d["name"] for d in row["contextDiff"] if d["was"] is None or d["now"] is None]
    if not request:
        fields.append("plan")
    else:
        fields.extend(request["unknown"])
    if run:
        fields.extend(run["plan"]["unknown"])
    if folder.get("problem"):
        fields.append(folder["problem"])
    if folder.get("snapshot"):
        fields.extend(folder["snapshot"]["missing"])
    return list(dict.fromkeys(fields))


def advise(basis, assessment, *, scoped=True):
    """A rerun suggestion never changes a match or chooses a folder for the user."""
    rows, folders = assessment["rows"], basis["folders"]
    run = basis["record"]["data"] if basis["record"] else None
    report = run["report"] if run else None
    action = assessment["action"]
    issues = assessment["runIssues"]
    matches = assessment["matching"]
    unresolved = {r["label"]: pending(r, f, run) for r, f in zip(rows, folders)}
    unresolved = {k: v for k, v in unresolved.items() if v}
    verified = None
    if scoped:
        checked = basis["checkedReport"]
        if report and checked and not {"wrong_report", "report_metadata"}.intersection(issues):
            verified = {"name": checked["name"], "sha256": checked["sha256"]}
        for row, folder in zip(rows, folders):
            req = folder.get("plan")
            row["requestedTests"] = req["tests"] if req else []
            row["caseHistory"] = history(checked["cases"], req["tests"]) if verified and req else None
    failed = []
    target = None
    options = []
    if report and ("wrong_report" in issues or "report_metadata" in issues or action == "recover_report"):
        action = "recover_report"
    elif report:
        failed = [k for k, v in sorted(report["cases"].items()) if v == "failed"]
        if scoped:
            wanted = {case for row in rows for case in row["requestedTests"]}
            failed = [case for case in failed if case in wanted]
        if failed:
            action = "inspect_failures"
        elif not matches and not assessment["runGaps"]:
            # A report failure can block reuse without changing where a fresh run is feasible.
            suite = {"nonzero_exit", "suite_warning", "not_all_passed"} if scoped else set()
            options = [r["label"] for r in rows if r["fileMatch"] and not r["gaps"]
                       and set(r["errors"]) <= {"context", "scope", "command"} | suite]
            if len(options) == 1 and (not scoped or sum(bool(r["fileMatch"]) for r in rows) == 1):
                target = options[0]
            if options:
                action = "rerun_requested_tests"
        if not failed and not matches and unresolved and not options:
            action = "complete_evidence"

    if matches:
        names = "、".join(matches)
        overview = [f"仅 {names} 可参考原报告。先核对报告中的用例和条件。",
                    f"Only {', '.join(matches)} can reference the report. Check its cases and conditions."]
    elif action == "recover_receipt":
        overview = ["先找回测试时的文件记录。找不到时，从下次测试开始留证。",
                    "Recover the original receipt or capture the next trusted run."]
    elif action == "recover_report":
        key = report["name"] + " · SHA-256 " + report["sha256"][:12] + "…"
        overview = [f"先找回 {key}，核对完整指纹后再查。原件不可得或不可信时再重测。",
                    f"Find {key} first. Verify the full hash and check again. Rerun if missing or untrusted."]
    elif action == "inspect_failures":
        more = len(failed) - 1
        zh = failed[0] + (f" 等 {len(failed)} 项" if more else "")
        en = failed[0] + (f" and {more} more" if more else "")
        overview = [f"先在 {report['name']} 查看失败用例 {zh} 的原始错误，再决定如何复测。",
                    f"Inspect the original error for {en} in {report['name']} before deciding what to rerun."]
    elif unresolved and not options:
        items = " · ".join(k + " → " + ", ".join(v) for k, v in unresolved.items())
        overview = [f"先核实 {items}，再确定重测目录。",
                    f"Resolve {items} before choosing a rerun folder."]
    elif target:
        r = next(r for r in rows if r["label"] == target)
        values = ", ".join(d["name"] + "=" + d["now"] for d in r["contextDiff"])
        zh = f"若今天要测 {values}，" if values else "按今天的测试范围，"
        en = f"For {values}, " if values else "For today's scope, "
        overview = [f"{zh}优先在 {target} 重跑。它的文件与测试时一致。请先核实当前条件。",
                    f"{en}rerun in {target} first. Its files match the receipt. Verify current conditions first."]
    elif options:
        contexts = {r["label"]: f["plan"]["context"] for r, f in zip(rows, folders) if r["label"] in options}
        keys = [k for k in sorted(set().union(*contexts.values()))
                if len({c.get(k) for c in contexts.values()}) > 1]
        if keys:
            details = " / ".join(name + " → " + ", ".join(k + "=" + ctx[k] for k in keys)
                                 for name, ctx in contexts.items())
            overview = [f"多份文件相符。请按目标条件选择重测目录（{details}）。",
                        f"Several copies match. Choose a rerun folder by target conditions ({details})."]
        else:
            overview = [f"{'、'.join(options)} 的文件都与旧记录相符，今天的声明条件一致。请确认在哪份重跑。",
                        f"Files match the receipt in {', '.join(options)}. Today's declared conditions agree. Choose a folder for the rerun."]
    elif action == "complete_evidence":
        overview = ["先补齐下列证据，再确定测试目录。", "Resolve the evidence gaps below before choosing a folder."]
    else:
        overview = ["请先确认要测的代码版本和目录，核对差异后按今天的要求重跑。",
                    "Confirm the intended code and folder. Review differences and rerun today's scope."]

    steps = []
    for row in rows:
        name = row["label"]
        kind = action
        if action in ("recover_report", "recover_receipt") or (action == "inspect_failures" and not scoped):
            step = overview
        elif name in matches:
            step = ["仅在所列用例和条件内参考原报告。", "Use the report only for the listed cases and conditions."]
            kind = "inspect_report"
        elif name in unresolved:
            fields = ", ".join(unresolved[name])
            step = [f"先核实 {fields}，再决定是否重测。", f"Verify {fields} before deciding on a rerun."]
            kind = "complete_evidence"
        elif row["gaps"]:
            step = ["先补齐这份目录的证据。", "Resolve the evidence gaps for this folder first."]
            kind = "complete_evidence"
        else:
            kind = "rerun_requested_tests"
            step = ["不能沿用原结果。请核对差异和运行条件，再按今天的要求重跑。",
                    "Do not carry over the result. Verify changes and conditions before rerunning today's scope."]
        steps.append({"label": name, "action": kind, "next": step})
    expected = {k: report[k] for k in ("name", "sha256")} if report else None
    advice = {"action": action, "expectedReport": expected, "failedTests": failed,
              "rerunTarget": target, "rerunOptions": options, "toConfirm": unresolved,
              "overview": overview, "byFolder": steps, "scopeNotice": SCOPE}
    if scoped:
        advice["verifiedReport"] = verified
        if verified:
            scope_steps(advice, rows, folders, verified)
    return advice


def history(cases, requested):
    """Partition today's exact IDs against the verified XML, never against a plan."""
    result = {s: [] for s in ("passed", "failed", "skipped", "absent", "unknown")}
    for name in requested:
        result[cases.get(name, "absent")].append(name)
    selected = set(requested)
    result["otherFailures"] = sorted(n for n, v in cases.items() if v == "failed" and n not in selected)
    return result


def case_note(h, source):
    """Keep headlines short. All IDs and original results remain in the folder detail."""
    zh, en = [], []
    if h["failed"]:
        case = h["failed"][0]
        zh.append(f"先查 {source} 里本次所问的失败用例 {case} 的原始错误。")
        en.append(f"Check the original error for requested case {case} in {source} first.")
    for key, first, second in (
        ("absent", "未收录", "does not list"),
        ("skipped", "跳过了", "skipped"),
        ("unknown", "未给出可确认的结果", "has an unresolved outcome for"),
    ):
        if h[key]:
            case = h[key][0]
            zh.append(f"{source} {first} {case}。")
            en.append(f"{source} {second} {case}.")
    if h["absent"] or h["skipped"] or h["unknown"]:
        zh.append("核对用例名和筛选条件，补测后查新 XML 是否实际执行。")
        en.append("Check case IDs and filters. Verify that the new report includes actual runs of these cases.")
    if h["otherFailures"] and not zh:
        case = h["passed"][0]
        more = len(h["passed"]) - 1
        zh.append(f"{source} 中的 {case}" + (f" 等 {more + 1} 项" if more else "") +
                  " 当时通过。原套件的失败在本次范围外。")
        en.append(f"{case}" + (f" and {more} more" if more else "") +
                  f" passed in {source}. The suite's failures are outside this request.")
    return ["".join(zh), " ".join(en)]


def scope_steps(advice, rows, folders, source):
    """Scope the operator's next action independently of whole-suite eligibility."""
    notes = []
    for row, step in zip(rows, advice["byFolder"]):
        h = row["caseHistory"]
        if h is None:
            step.update(action="complete_evidence", next=["先确认今天要查的用例。", "Provide today's test list first."])
            continue
        note = case_note(h, source["name"])
        notes.append(note)
        if h["failed"]:
            step.update(action="inspect_failures", next=note)
            continue
        if note[0] and step["action"] == "rerun_requested_tests":
            if h["absent"] or h["skipped"] or h["unknown"]:
                step["next"] = note
            else:
                case = h["passed"][0]
                suffix = " 等所问用例" if len(h["passed"]) > 1 else ""
                step["next"] = [f"这次所问用例当时通过。要确认这份目录，请核实条件后重测 {case}{suffix}。",
                                f"To confirm this folder, verify conditions and rerun the requested cases including {case}."]

    preserved = [(r["label"], f["plan"]["context"]) for r, f in zip(rows, folders) if r["fileMatch"]]
    split = len({tuple(r["requestedTests"]) for r in rows}) > 1
    if split:
        advice["action"] = "review_requests"
        advice["rerunTarget"] = None
        matched = [row["label"] for row in rows if row["status"] == "match"]
        prefix = [f"仅 {'、'.join(matched)} 可参考原报告。", f"Only {', '.join(matched)} can reference the report. "] if matched else ["", ""]
        advice["overview"] = [prefix[0] + "各目录要查的用例不同。请逐份看原报告结果和下一步。",
                              prefix[1] + "Requests differ. Check the original outcomes and next step for each folder."]
    elif notes and notes[0][0]:
        note = notes[0]
        if advice["action"] == "inspect_failures":
            advice["overview"] = note
        elif advice["rerunTarget"]:
            label = advice["rerunTarget"]
            advice["overview"] = [note[0] + f"{label} 保留了当时的文件。核实条件后优先在 {label} 重跑。",
                                  note[1] + f" Files match in {label}. Confirm conditions, then rerun there."]
        else:
            advice["overview"] = [note[0] + advice["overview"][0], note[1] + " " + advice["overview"][1]]

    # No target environment is implied by two different operator declarations.
    if len(preserved) > 1:
        keys = [k for k in sorted(set().union(*(ctx for _, ctx in preserved)))
                if len({ctx.get(k) for _, ctx in preserved}) > 1]
        advice["rerunTarget"] = None
        if not keys and len(advice["rerunOptions"]) == 1 and not split:
            missing = " / ".join(k + " → " + ", ".join(v) for k, v in advice["toConfirm"].items())
            advice["overview"] = [notes[0][0] + f"多份文件符合原记录。请先核实 {missing}，再选目录。",
                                  (notes[0][1] + f" Multiple copies match. Verify {missing} before choosing.").strip()]
        if keys and len(advice["rerunOptions"]) < 2:
            values = " / ".join(label + " → " + ", ".join(k + "=" + ctx.get(k, "?") for k in keys)
                                for label, ctx in preserved)
            caution = [f"请确认目标条件后再选目录（{values}）。",
                       f"Confirm the intended conditions before choosing a folder ({values})."]
            if advice["rerunOptions"] and not split:
                advice["overview"] = [notes[0][0] + caution[0], (notes[0][1] + " " + caution[1]).strip()]
            else:
                advice["overview"] = [advice["overview"][0] + caution[0], advice["overview"][1] + " " + caution[1]]
