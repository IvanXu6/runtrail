"""Presentation only. Every verdict comes from the comparison engine."""
from pathlib import Path
import html
import re
from .files import canonical, loads, read_bytes, require
from .compare import reopen
from . import VERSION
from .actions import SCOPE, CAPTURE

BASE = Path(__file__).resolve().parent.parent
MESSAGES = {
    "missing_receipt": ("没有测试时记录，聊天不能证明跑过", "No receipt. A chat message is not evidence of a run."),
    "missing_report": ("缺原始 JUnit 报告，需核对原件", "Supply the original JUnit XML."),
    "wrong_report": ("报告内容与当时记录不同", "Report bytes differ from the recorded file."),
    "report_metadata": ("报告与用例记录矛盾", "Report and recorded cases disagree."),
    "nonzero_exit": ("测试进程返回非零状态", "Nonzero exit status."),
    "changed_during_run": ("测试前后文件有变，无法锁定测试版本", "Files changed between the two captures."),
    "clock": ("记录时间先后异常", "Invalid capture order."),
    "empty_report": ("报告里没有用例", "No cases in report."),
    "case_list": ("报告用例与当时计划不符", "Cases differ from the original test plan."),
    "suite_warning": ("测试套件有异常计数或未通过项", "Suite warnings or inconsistent totals."),
    "not_all_passed": ("有失败、跳过或无法确认的用例", "A case failed, was skipped or is unverified."),
    "unresolved_conditions": ("当时有未核实的运行条件", "Unresolved original conditions."),
    "current_unknown": ("今天有未核实的运行条件", "Unresolved current conditions."),
    "missing_plan": ("缺少今天的测试范围与条件", "Provide today's plan."),
    "folder_missing": ("目录不存在或不可用", "Folder unavailable."),
    "same_folder": ("同一目录被选了两次", "Two labels point to the same directory."),
    "unsafe_or_unreadable": ("不能完整读取，检查链接、权限与范围", "Incomplete scan. Check links, permissions and limits."),
    "not_scanned": ("未读取当前文件", "Current files not scanned."),
    "missing_inputs": ("指定文件缺失或目录为空", "Declared input missing or empty."),
    "command": ("测试命令不同", "Test command changed."),
    "scope": ("请求的测试用例不同", "Requested test cases changed."),
    "input_scope": ("要检查的文件范围已变", "Input scope changed."),
    "context": ("运行条件不同", "Runtime conditions differ."),
    "context_gap": ("运行条件有缺项", "A condition is missing on one side."),
    "files": ("文件内容或名单不同", "File contents or names changed."),
}
ACTIONS = {
    "review_requests": ("逐份核实今天要求的用例。", "Review each folder's requested cases."),
    "inspect_failures": ("查看原报告里的失败用例和错误。", "Inspect the failed cases in the original report."),
    "choose_after_review": ("多处相符。先核对原报告，再由接手人决定打开哪份。", "Several matches. Review the original report and choose a folder."),
    "inspect_report": ("先看原报告，只沿用记录列出的用例和条件。", "Inspect the original report. Only the named cases and conditions match."),
    "recover_receipt": ("找回测试时的记录。找不到就重新留证并运行目标用例。", "Recover the receipt or capture a new run."),
    "recover_report": ("补回原报告后重新核对。找不到就重新测。", "Recover the original XML and check again, or rerun."),
    "rerun_requested_tests": ("核对差异。在要继续的目录按今天的范围重新测试。", "Inspect the differences. Rerun today's scope in the intended folder."),
    "complete_evidence": ("补齐缺失的条件和文件，再做判断。", "Resolve missing conditions or files first."),
}
STATUS = {"match": ("记录内相符", "Recorded inputs match"), "different": ("不适用", "Different"),
          "unknown": ("证据不足", "Unresolved")}


CASE_LABELS = {
    "passed": ("当时通过", "Passed in XML"),
    "failed": ("当时失败", "Failed in XML"),
    "skipped": ("当时跳过", "Skipped in XML"),
    "absent": ("原报告未收录", "Absent from XML"),
    "unknown": ("原报告结果不明", "Unclear outcome in XML"),
    "otherFailures": ("本次范围外的失败", "Failures outside this request"),
}


def text_report(doc, lang=0):
    d = reopen(doc)
    b, a = d["basis"], d["assessment"]
    run = b["record"]["data"] if b["record"] else None
    version = d.get("version", "1.0.0")
    lines = [("核对快照" if not lang else "Snapshot") + " · " + b["checkedAt"] + " · RunTrail " + version]
    if version != VERSION:
        lines.append(("保留旧版建议。", "Retaining the original recommendation.")[lang])
    if d["demo"]:
        lines.insert(0, "合成示例 / Synthetic example")
    if run:
        lines += [run["plan"]["title"] + "  #" + run["id"], "JUnit " + run["report"]["name"] +
                  "  sha256 " + run["report"]["sha256"]]
        if "verifiedReport" not in a:
            lines.append(" | ".join(run["plan"]["tests"]))
        elif a["verifiedReport"]:
            lines.append(("用例出处 · ", "Case evidence · ")[lang] + a["verifiedReport"]["name"] +
                         (" · 本次未运行测试", " · No tests run by RunTrail")[lang])
            if run["exit"] or run["report"]["warnings"]:
                lines.append(("原套件退出码 · ", "Original suite exit · ")[lang] + str(run["exit"]) +
                             "  " + ", ".join(run["report"]["warnings"]))
    if b["checkedReport"] and run and b["checkedReport"]["sha256"] != run["report"]["sha256"]:
        q = b["checkedReport"]
        lines.append(("收到的报告 ", "Supplied XML ")[lang] + q["name"] + "  sha256 " + q["sha256"])
    lines.append(("整体建议 · ", "Overall · ")[lang] + a.get("overview", ACTIONS[a["action"]])[lang])
    if "verifiedReport" not in a:
        lines.extend(("失败用例 · ", "Failed case · ")[lang] + name for name in a.get("failedTests", []))
    for i, row in enumerate(a["rows"]):
        lines.append(f"\n[{row['label']}] {row['folder']} — {STATUS[row['status']][lang]}")
        if "caseHistory" in row:
            if row["caseHistory"] is not None:
                for k, title in CASE_LABELS.items():
                    lines.extend(f"  {title[lang]} · {name}" for name in row["caseHistory"][k])
            else:
                lines.append(("  无法核实历史用例结果。", "  Historical results unverified.")[lang])
            if a["action"] == "review_requests":
                lines.append(("  下一步 · ", "  Next · ")[lang] + a["byFolder"][i]["next"][lang])
        for issue in row["errors"] + row["gaps"]:
            if "caseHistory" in row and issue in ("nonzero_exit", "suite_warning", "not_all_passed"):
                continue
            lines.append("  " + MESSAGES[issue][lang])
        for v in row["changes"]:
            lines.append(f"  {v['kind']}  {v['file']}  {(v['old'] or '—')[:12]} → {(v['new'] or '—')[:12]}")
        for v in row["contextDiff"]:
            lines.append(f"  {v['name']}  {v['was'] or '—'} → {v['now'] or '—'}")
        if "caseHistory" not in row:
            lines.extend(f"  + {t}" for t in row["addedTests"])
            lines.extend(f"  - {t}" for t in row["droppedTests"])
    lines += ["", SCOPE[lang], ("未运行命令。", "No command executed.")[lang]]
    selected = doc["review"]["selected"]
    if selected:
        choice = next((k for k in a.get("byFolder", []) if k["label"] == selected), None)
        lines.append(("人工选择 ", "Operator selected ")[lang] + selected)
        if choice:
            lines.append(choice["next"][lang])
        elif selected not in a["matching"]:
            lines.append("这份需要重新核实，不能沿用通过结论。" if not lang else "Do not carry the pass to this folder.")
    if doc["review"]["note"]:
        lines.append(("人工备注 " if not lang else "Operator note ") + doc["review"]["note"])
    return "\n".join(lines)


def render(docs):
    """Produce a single offline HTML file. Treat every embedded field as untrusted data."""
    ui = BASE / "ui"
    source = (ui / "template.html").read_text(encoding="utf8")
    body = canonical({"records": docs, "messages": MESSAGES, "actions": ACTIONS, "status": STATUS,
                      "version": VERSION, "scopeNotice": SCOPE, "capture": CAPTURE, "caseLabels": CASE_LABELS}).decode()
    body = body.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    return (source.replace("@@CSS@@", (ui / "style.css").read_text(encoding="utf8"))
            .replace("@@JS@@", (ui / "desk.js").read_text(encoding="utf8")).replace("@@DATA@@", body))


def read_review(path):
    raw = read_bytes(path)
    if raw.lstrip().startswith(b"<!doctype html>"):
        found = re.search(rb'<script type="application/json" id="data">(.*?)</script>', raw, re.S)
        require(found is not None, "No embedded RunTrail evidence")
        records = loads(found[1])["records"]
        require(len(records) == 1, "Open a saved review, not the example gallery.")
        doc = records[0]
    else:
        doc = loads(raw)
    reopen(doc)
    return doc
