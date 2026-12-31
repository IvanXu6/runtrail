"""Transparent shortlisting for an agent. No automatic selection or claim of execution."""
from __future__ import annotations

from collections import Counter
from math import log
from pathlib import Path
import re
import unicodedata

from .evidence import run_reasons, validate_run
from .files import label, load, require


def terms(sentence):
    result = []
    segments = re.findall(r"[a-z0-9]+|[\u3400-\u9fff]+", unicodedata.normalize("NFKC", sentence).lower())
    for text in segments:
        if re.match("[a-z0-9]", text):
            result.append(text)
        else:
            result.extend(text[i:i + 2] for i in range(len(text) - 1))
            if len(text) == 1:
                result.append(text)
    return result


def find(query, paths, aliases=None, mode="rank"):
    label(query, "query", 500)
    require(0 < len(paths) <= 100, "Choose 1–100 explicit receipt files")
    if aliases is not None:
        require(isinstance(aliases, dict) and len(aliases) <= 128, "Expected an alias object")
        for a, b in aliases.items():
            query = query.replace(label(a, "alias", 80), label(b, "replacement", 80))
    q = set(terms(query)) - {"测试", "检查", "那次", "那轮", "昨晚", "的测", "test", "tests", "the", "that", "a"}
    records, vectors = [], []
    for p in paths:
        record = load(p)
        r = validate_run(record)
        values = r["report"]["cases"].values()
        tokens = " ".join([r["plan"]["title"], r["plan"]["command"], *r["plan"]["context"].values(),
                           *r["plan"]["tests"], *(f"{n} {k}" for k, n in Counter(values).items())])
        vectors.append(Counter(terms(tokens)))
        records.append({"id": r["id"], "title": r["plan"]["title"], "finished": r["finished"],
                        "source": Path(p).name, "sha256": record["sha256"], "exit": r["exit"],
                        "issues": run_reasons(r), "context": r["plan"]["context"], "counts": dict(Counter(values))})
    n = len(records)
    freqs = Counter(t for v in vectors for t in v)
    avg = max(1, sum(sum(v.values()) for v in vectors) / n)
    for rec, v in zip(records, vectors):
        rec["hits"] = sorted(v.keys() & q)
        length = sum(v.values()) / avg
        score = sum(log(1 + (n - freqs[w] + 0.5) / (freqs[w] + 0.5))
                    * (2.2 * v[w]) / (v[w] + 1.2 * (.25 + .75 * length)) for w in rec["hits"])
        rec["score"] = round(score, 6) if mode == "rank" else len(rec["hits"])
    if mode == "latest":
        records.sort(key=lambda r: r["finished"], reverse=True)
    else:
        records = [r for r in records if r["hits"]]
        records.sort(key=lambda r: (-r["score"], r["id"]))
    return {"format": "runtrail/search-1", "method": mode, "candidates": records, "selected": None,
            "next": ("Check the original title and variant. Ask which run, or none. Never infer a pass." if records else
                     "No matching terms in these records. Request a receipt or a different test name.")}
