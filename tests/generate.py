"""Rebuild the public, explicitly fictional examples. No test commands are read or executed."""
from pathlib import Path
import sys

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))

from rt.files import canonical, plan, snapshot
from rt.evidence import RUN, envelope, junit
from rt.compare import package, observe
from rt.view import render

base = root / "examples"


def write(p, data):
    raw = data if isinstance(data, bytes) else data.encode("utf8")
    if "--write" in sys.argv:
        p.write_bytes(raw)
    else:
        assert p.read_bytes() == raw, f"Regenerate: {p.name}"


def sample_records():
    recipe = plan(base / "refund.plan.json")
    files = snapshot(base / "right/payments", recipe["inputs"])["files"]
    for number, name, title, hour, variant, report in (
        (1, "refund", recipe["title"], "10:50", "debug", "refund.xml"),
        (2, "failed", "退款 · 发布版重跑失败", "11:10", "release", "failure.xml"),
        (3, "revert", "退款 · 暂时回退后可用", "11:30", "debug", "refund.xml"),
    ):
        scope = {**recipe, "title": title, "context": {**recipe["context"], "variant": variant}}
        fake = {"id": f"{number:016x}", "started": f"2026-01-10T{hour}:00.000000Z",
                "finished": f"2026-01-10T{hour}:31.000000Z", "synthetic": True, "plan": scope,
                "before": files, "after": files, "missing": [],
                "exit": int(number == 2), "report": junit(base / report)}
        write(base / (name + ".run.json"), canonical(envelope(RUN, fake)) + b"\n")


def gallery():
    at = [("A", base / "left/payments"), ("B", base / "right/payments")]
    results = []
    for request, report in (("refund", "refund.xml"), ("release", "refund.xml"), ("refund", None)):
        b = observe(base / "refund.run.json", base / report if report else None,
                    base / (request + ".plan.json"), at, [])
        b["checkedAt"] = "2026-01-11T08:10:00.000000Z"
        results.append(package(b, demo=True))
    mixed = observe(base / "failed.run.json", base / "failure.xml", base / "zero.plan.json", at, [])
    mixed["checkedAt"] = "2026-01-11T08:10:00.000000Z"
    results.append(package(mixed, demo=True))
    write(root / "index.html", render(results))


if __name__ == "__main__":
    sample_records()
    if "--receipts-only" not in sys.argv:
        gallery()
    print("Synthetic examples " + ("rebuilt" if "--write" in sys.argv else "verified"))
