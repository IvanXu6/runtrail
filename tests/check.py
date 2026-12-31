"""Independent local acceptance. No test receipt controls a subprocess."""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from hashlib import sha256

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rt.files import canonical, digest, Invalid, plan, load, snapshot
from rt.evidence import start, seal, envelope, RUN, junit
from rt.compare import observe, grade, package, reopen
from rt.search import find
from rt.view import render

EX = ROOT / "examples"
P = EX / "refund.plan.json"
R = EX / "refund.run.json"
X = EX / "refund.xml"


def contents(p):
    return {s.relative_to(p).as_posix(): sha256(s.read_bytes()).hexdigest()
            for s in p.rglob("*") if s.is_file()}


class TrailTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="runtrail-")
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name) / "自测 space"
        self.base.mkdir()
        self.a = shutil.copytree(EX / "left/payments", self.base / "one/payments")
        self.b = shutil.copytree(EX / "right/payments", self.base / "two/payments")
        self.at = [("A", self.a), ("B", self.b)]

    def basis(self, record=R, xml=X, req=P, overrides=()):
        return observe(record, xml, req, self.at, overrides)

    def assess(self, *args, **kwargs):
        return grade(self.basis(*args, **kwargs))

    def runner(self, *args, code=0):
        p = subprocess.run([sys.executable, "-B", str(ROOT / "runtrail.py"), "--json", *map(str, args)],
                           cwd=self.base, encoding="utf8", capture_output=True, timeout=15)
        self.assertEqual(p.returncode, code, (p.stderr, p.stdout[:240]))
        return json.loads(p.stdout if not code else p.stderr)

    def test_identical_names_content_over_path_or_order(self):
        old = [contents(x) for x in (self.a, self.b)]
        self.assertEqual(old[0].keys(), old[1].keys())
        result = self.assess()
        self.assertEqual(result["matching"], ["B"])
        self.assertEqual(result["rows"][0]["changes"][0]["file"], "src/refund.py")
        self.at.reverse()
        self.assertEqual(self.assess()["matching"], ["B"])
        self.assertEqual(old, [contents(x) for x in (self.a, self.b)])

    def test_two_matches_none_and_unrelated_file(self):
        (self.b / "out-of-scope.txt").write_text("external")
        self.assertEqual(self.assess()["matching"], ["B"])
        shutil.copy2(self.b / "src/refund.py", self.a / "src/refund.py")
        self.assertEqual(self.assess()["matching"], ["A", "B"])
        for root in (self.a, self.b):
            (root / "tests/untracked.py").write_text("extra")
        self.assertFalse(self.assess()["matching"])

    def test_same_size_same_mtime_edit(self):
        p = self.b / "src/refund.py"
        t = p.stat()
        p.write_bytes(p.read_bytes().replace(b"<=", b">="))
        os.utime(p, ns=(t.st_atime_ns, t.st_mtime_ns))
        self.assertFalse(self.assess()["matching"])

    def test_deleted_test(self):
        (self.b / "tests/test_refund.py").unlink()
        row = self.assess()["rows"][1]
        self.assertEqual(row["changes"][0]["kind"], "missing")
        self.assertEqual(row["status"], "different")

    def test_missing_record_report_and_folder(self):
        self.assertEqual(self.assess(None, None)["action"], "recover_receipt")
        self.assertEqual(self.assess(self.base / "lost.json", None)["action"], "recover_receipt")
        r = self.assess(xml=None)
        self.assertEqual([v["status"] for v in r["rows"]], ["different", "unknown"])
        self.assertIn("missing_report", r["rows"][0]["gaps"])
        self.assertEqual(r["rows"][0]["changes"][0]["file"], "src/refund.py")
        self.at[1] = ("B", self.base / "absent")
        self.assertIn("folder_missing", self.assess()["rows"][1]["gaps"])

    def test_scope_expansion_and_variant(self):
        r = self.assess(req=EX / "release.plan.json")
        b = r["rows"][1]
        self.assertTrue(b["fileMatch"])
        self.assertIn("test_small_charge", r["overview"][0])
        self.assertIn("筛选", r["byFolder"][1]["next"][0])
        self.assertEqual(b["caseHistory"]["absent"], ["tests.test_capture::test_small_charge"])
        self.assertIn("scope", b["errors"])
        self.assertEqual(b["addedTests"], ["tests.test_capture::test_small_charge"])
        self.assertIn("context", b["errors"])
        self.assertFalse(r["matching"])

    def test_missing_variable_or_external_state(self):
        q = self.base / "unknown.json"
        data = plan(P)
        del data["context"]["variant"]
        data["unknown"] = ["shared service state"]
        q.write_bytes(canonical(data))
        r = self.assess(overrides=[("B", q)])
        self.assertIn("context_gap", r["rows"][1]["gaps"])
        self.assertEqual(r["rows"][1]["status"], "unknown")

    def test_scope_not_silently_inherited(self):
        self.assertFalse(self.assess(req=None)["matching"])
        self.assertFalse(self.assess(overrides=[("B", EX / "release.plan.json")])["matching"])

    def test_wrong_xml_and_failed_attempt(self):
        wrong = self.assess(xml=EX / "failure.xml")
        self.assertIn("wrong_report", wrong["runIssues"])
        self.assertEqual(wrong["action"], "recover_report")
        self.assertEqual(wrong["expectedReport"], {"name": X.name, "sha256": sha256(X.read_bytes()).hexdigest()})
        self.assertEqual(wrong["failedTests"], [])
        self.assertEqual(wrong["action"], self.assess(xml=None)["action"])
        self.assertEqual(self.assess()["action"], "inspect_report")
        failed = EX / "failed.run.json"
        q = self.base / "failed-plan.json"
        q.write_bytes(canonical(load(failed)["data"]["plan"]))
        r = self.assess(failed, EX / "failure.xml", q)
        self.assertEqual(r["action"], "inspect_failures")
        self.assertEqual(r["failedTests"], ["tests.test_refund::test_full_refund"])
        self.assertIn(r["failedTests"][0], r["overview"][0])
        self.assertEqual(self.assess(failed, X, q)["action"], "recover_report")
        self.assertIn("nonzero_exit", r["runIssues"])
        self.assertIn("not_all_passed", r["runIssues"])
        self.assertFalse(r["matching"])

    def test_context_rerun_direction_and_tie(self):
        q = self.base / "today.json"
        data = plan(P)
        data["context"]["runtime"] = "test-runtime 2"
        q.write_bytes(canonical(data))
        self.at = [("east", self.b), ("west", self.a)]
        for _ in range(2):
            a = self.assess(req=q)
            self.assertEqual(a["action"], "rerun_requested_tests")
            self.assertEqual(a["matching"], [])
            self.assertEqual(a["rerunTarget"], "east")
            self.assertIn("runtime=test-runtime 2", a["overview"][0])
            self.at.reverse()
        shutil.copy2(self.b / "src/refund.py", self.a / "src/refund.py")
        tie = self.assess(req=q)
        self.assertIsNone(tie["rerunTarget"])
        self.assertCountEqual(tie["rerunOptions"], ["east", "west"])
        other = self.base / "alternate.json"
        data["context"]["runtime"] = "test-runtime 3"
        other.write_bytes(canonical(data))
        split = self.assess(req=q, overrides=[("east", other)])
        self.assertIsNone(split["rerunTarget"])
        self.assertIn("east → runtime=test-runtime 3", split["overview"][0])
        self.assertIn("west → runtime=test-runtime 2", split["overview"][0])
        del data["context"]["runtime"]
        data["unknown"] = ["data revision"]
        q.write_bytes(canonical(data))
        missing = self.assess(req=q)
        self.assertIsNone(missing["rerunTarget"])
        self.assertIn("runtime", missing["toConfirm"]["east"])
        self.assertIn("data revision", missing["overview"][0])
        ambiguous = self.assess(req=other, overrides=[("east", q)])
        self.assertIsNone(ambiguous["rerunTarget"])
        self.assertIn("runtime", ambiguous["overview"][0])
        self.assertNotIn("优先在", ambiguous["overview"][0])
        data["context"]["runtime"] = "test-runtime 3"
        q.write_bytes(canonical(data))
        same = self.assess(req=other, overrides=[("east", q)])
        self.assertIsNone(same["rerunTarget"])
        self.assertIn("data revision", same["overview"][0])

    def test_config_omitted_or_recorded(self):
        q, r = self.base / "plan.json", self.base / "test.run.json"
        old = load(R)["data"]
        old["plan"]["inputs"].remove("settings.json")
        for where in ("before", "after"):
            old[where].pop("settings.json")
        q.write_bytes(canonical(old["plan"]))
        r.write_bytes(canonical(envelope(RUN, old)))
        (self.b / "settings.json").write_text('{"mode":"changed"}')
        omitted = self.assess(r, X, q)
        self.assertEqual(omitted["matching"], ["B"])
        self.assertIn("配置", omitted["scopeNotice"][0])
        current = plan(q)
        current["context"]["variant"] = "changed"
        q.write_bytes(canonical(current))
        self.assertFalse(self.assess(r, X, q)["matching"])
        covered = self.assess()
        self.assertFalse(covered["matching"])
        self.assertEqual(covered["rows"][1]["changes"][0]["file"], "settings.json")

    def test_original_action_is_replayed_without_upgrade(self):
        b = self.basis(xml=EX / "failure.xml")
        doc = package(b, {"selected": "A", "note": "Keep this decision"})
        data = json.loads(doc["payload"])
        data.pop("version")
        data["assessment"] = grade(b, legacy=True)
        doc.update(payload=canonical(data).decode(), sha256=digest(data))
        self.assertEqual(reopen(doc)["assessment"]["action"], "rerun_requested_tests")
        self.assertEqual(grade(b)["action"], "recover_report")
        data["assessment"]["action"] = "recover_report"
        doc.update(payload=canonical(data).decode(), sha256=digest(data))
        with self.assertRaises(Invalid):
            reopen(doc)

    def test_only_the_requested_case_drives_the_action(self):
        a = self.assess(EX / "failed.run.json", EX / "failure.xml", EX / "zero.plan.json")
        self.assertEqual(a["action"], "rerun_requested_tests")
        self.assertEqual(a["verifiedReport"]["name"], "failure.xml")
        self.assertFalse(a["failedTests"])
        self.assertFalse(a["matching"])
        self.assertEqual(a["rerunTarget"], "B")
        for row, step in zip(a["rows"], a["byFolder"]):
            h = row["caseHistory"]
            self.assertEqual(h["passed"], ["tests.test_refund::test_zero_is_rejected"])
            self.assertEqual(h["otherFailures"], ["tests.test_refund::test_full_refund"])
            self.assertFalse(h["failed"])
            self.assertNotIn("test_full_refund", step["next"][0])
            self.assertIn("test_zero_is_rejected", step["next"][0])
        requested = self.assess(EX / "failed.run.json", EX / "failure.xml", EX / "zero.plan.json",
                                [("B", P)])
        self.assertEqual(requested["action"], "review_requests")
        self.assertEqual([r["action"] for r in requested["byFolder"]], ["rerun_requested_tests", "inspect_failures"])
        self.assertEqual(requested["rows"][1]["caseHistory"]["failed"], ["tests.test_refund::test_full_refund"])

    def test_original_xml_required_before_any_case_claim(self):
        for xml in (None, X):
            a = self.assess(EX / "failed.run.json", xml, EX / "zero.plan.json")
            self.assertEqual(a["action"], "recover_report")
            self.assertIsNone(a["verifiedReport"])
            self.assertFalse(a["failedTests"])
            self.assertTrue(all(row["caseHistory"] is None for row in a["rows"]))
        b = self.basis()
        b["checkedReport"]["cases"]["invented"] = "passed"
        self.assertIsNone(grade(b)["verifiedReport"])
        self.assertIsNone(self.assess(record=None)["rows"][0]["caseHistory"])
        self.assertIsNone(self.assess(req=None)["rows"][0]["caseHistory"])

    def test_case_partition_follows_xml_not_old_plan(self):
        xml = self.base / "partial.xml"
        xml.write_text('<testsuite tests="4"><testcase name="old"/><testcase name="left"><skipped/>'
                       '</testcase><testcase name="odd" status="unconfirmed"/>'
                       '<testcase name="other"><failure/></testcase></testsuite>')
        b = self.basis()
        run = b["record"]["data"]
        run["plan"]["tests"] = ["missing", "old"]
        run["report"] = junit(xml)
        b["record"] = envelope(RUN, run)
        b["checkedReport"] = junit(xml)
        for f in b["folders"]:
            f["plan"]["tests"] = ["left", "missing", "odd", "old"]
        a = grade(b)
        self.assertFalse(a["matching"])
        self.assertEqual(a["rows"][0]["caseHistory"], {
            "passed": ["old"], "failed": [], "skipped": ["left"], "absent": ["missing"],
            "unknown": ["odd"], "otherFailures": ["other"]})
        self.assertIn("missing", a["overview"][0])
        self.assertIn("left", a["overview"][0])
        self.assertIn("odd", a["overview"][0])
        self.assertNotEqual(a["action"], "inspect_failures")
        doc = package(b)
        changed = json.loads(doc["payload"])
        changed["assessment"]["rows"][0]["caseHistory"]["passed"].append("missing")
        doc.update(payload=canonical(changed).decode(), sha256=digest(changed))
        with self.assertRaises(Invalid):
            reopen(doc)

    def test_replay_101_retains_suite_level_advice(self):
        b = self.basis(EX / "failed.run.json", EX / "failure.xml", EX / "zero.plan.json")
        doc = package(b, {"selected": "B", "note": "review"})
        data = json.loads(doc["payload"])
        data["version"] = "1.0.1"
        data["assessment"] = grade(b, version="1.0.1")
        doc.update(payload=canonical(data).decode(), sha256=digest(data))
        self.assertEqual(reopen(doc)["assessment"]["action"], "inspect_failures")
        self.assertEqual(grade(b)["action"], "rerun_requested_tests")

    def test_skip_empty_count_conflict_and_duplicate(self):
        original = X.read_text()
        path = self.base / "warning.xml"
        cases = [
            ("<testsuite/>", "empty_report"),
            (original.replace('tests="2"', 'tests="8"'), "suite_warning"),
            (original.replace('test_full_refund"/>', 'test_full_refund"><skipped/></testcase>'), "not_all_passed"),
            (original.replace('test_full_refund"/>', 'test_full_refund" status="notrun"/>'), "not_all_passed"),
            (original.replace("test_zero_is_rejected", "other"), "case_list"),
        ]
        for content, issue in cases:
            path.write_bytes(content.encode())
            run = load(R)["data"]
            run["report"] = junit(path)
            b = self.basis(xml=path)
            b["record"] = envelope(RUN, run)
            a = grade(b)
            self.assertIn(issue, a["runIssues"] + a["runGaps"])
            self.assertNotEqual(a["action"], "inspect_failures")
            self.assertFalse(a["matching"])
        path.write_bytes(original.replace("test_full_refund", "test_zero_is_rejected").encode())
        with self.assertRaises(Invalid):
            junit(path)

    def test_existing_report_and_same_workspace_not_two(self):
        with self.assertRaises(Invalid):
            start(self.b, P, X, self.base / "begin.json")
        self.at[0] = ("A", self.b)
        self.assertFalse(self.assess()["matching"])

    def test_command_is_inert_and_cli_replay(self):
        old = contents(self.b)
        q = plan(P)
        q["command"] = "NEVER_RUN > changed.txt"
        q["title"] = "title </script><script>throw 1</script>"
        plan_file = self.base / "scope.json"
        plan_file.write_bytes(canonical(q))
        rec = self.base / "record.json"
        begin = self.base / "before.json"
        report = self.base / "new.xml"
        common = ["--plan", plan_file, "--report", report]
        capture = self.runner("begin", self.b, *common, "--out", begin)
        self.assertEqual(capture["inputs"], q["inputs"])
        self.assertIn("配置", capture["beforeTesting"])
        self.assertIn("操作者", capture["scopeNotice"])
        report.write_bytes(X.read_bytes())
        self.runner("seal", self.b, *common, "--start", begin, "--exit", "0", "--out", rec)
        out = self.base / "one.html"
        r = self.runner("check", "--record", rec, *common, "--at", "A", self.a,
                        "--at", "B", self.b, "--out", out)
        self.assertEqual(r["assessment"]["matching"], ["B"])
        self.assertNotIn(q["title"], out.read_text(encoding="utf8"))
        self.assertNotIn(str(self.base), out.read_text(encoding="utf8"))
        self.assertNotIn("0 < requested", out.read_text(encoding="utf8"))
        self.assertEqual(contents(self.b), old)
        self.assertFalse((self.base / "changed.txt").exists())
        (self.b / "src/refund.py").write_text("changed")
        saved = self.base / "picked.json"
        op = self.runner("open", out, "--choose", "A", "--note", "仍要重测", "--out", saved)
        self.assertEqual(op["review"]["selected"], "A")
        self.assertEqual(op["assessment"]["matching"], ["B"])
        self.assertTrue(self.runner("open", saved)["replay"])
        digest_before = digest(load(saved))
        self.runner("open", out, "--out", saved, code=2)
        self.assertEqual(digest(load(saved)), digest_before)
        self.assertFalse(self.assess(record=rec, xml=report, req=plan_file)["matching"])

    def test_changed_during_capture(self):
        start_file, xml, rec = [self.base / p for p in ("start.json", "suite.xml", "record.json")]
        start(self.b, P, xml, start_file)
        (self.b / "src/late.py").write_text("late")
        xml.write_bytes(X.read_bytes())
        with self.assertRaises(Invalid):
            seal(self.a, P, start_file, xml, 0, rec)
        seal(self.b, P, start_file, xml, 0, rec)
        result = self.assess(rec, xml)
        self.assertIn("changed_during_run", result["runIssues"])
        self.assertFalse(result["matching"])

    def test_bad_input_is_not_a_report(self):
        output = self.base / "broken.json"
        self.runner("check", "--record", R, "--report", EX / "bad.xml", "--plan", P,
                    "--at", "B", self.b, "--out", output, code=2)
        self.assertFalse(output.exists())
        with self.assertRaises(Invalid):
            start(self.b, P, self.base / "new.xml", self.b / "must-not-write.json")

    def test_scope_paths_are_bounded(self):
        data = plan(P)
        p = self.base / "input.json"
        for invalid in ("../one", ".git", "source/../../data", ".env", "src/*.py"):
            data["inputs"] = [invalid]
            p.write_bytes(canonical(data))
            with self.assertRaises(Invalid):
                plan(p)

    def test_link_inside_input(self):
        try:
            (self.b / "src/ref").symlink_to(self.a / "src/refund.py")
        except OSError:
            self.skipTest("Platform does not permit creation of a symlink")
        self.assertIn("unsafe_or_unreadable", self.assess()["rows"][1]["gaps"])

    def test_receipt_or_saved_verdict_edit(self):
        obj = load(R)
        obj["data"]["exit"] = 7
        p = self.base / "changed.json"
        p.write_bytes(canonical(obj))
        with self.assertRaises(Invalid):
            self.basis(p)
        obj = package(self.basis())
        body = json.loads(obj["payload"])
        body["assessment"]["matching"] = ["A"]
        obj["payload"] = canonical(body).decode()
        obj["sha256"] = digest(body)
        with self.assertRaises(Invalid):
            reopen(obj)

    def test_search_keeps_failures_and_abstains(self):
        receipts = [R, EX / "revert.run.json", EX / "failed.run.json"]
        self.assertEqual(find("退款发布版失败", receipts)["candidates"][0]["exit"], 1)
        self.assertEqual(find("登录短信验证码的测试", receipts)["candidates"], [])
        for mode in ("keyword", "latest", "rank"):
            hits = find("昨晚退款那次", receipts, mode=mode)
            self.assertEqual(len(hits["candidates"]), 3)
            self.assertIsNone(hits["selected"])
        v = find("退钱撤掉改动", receipts, load(EX / "aliases.json"))
        self.assertEqual(v["candidates"][0]["source"], "revert.run.json")


if __name__ == "__main__":
    unittest.main(verbosity=2)
