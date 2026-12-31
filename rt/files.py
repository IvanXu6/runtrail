"""Read declared local inputs. Never run a command or consult Git."""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json
import os
import re
import stat
import unicodedata

MAX_FILES = 4096
MAX_BYTES = 256 * 1024 * 1024
MAX_DATA = 24 * 1024 * 1024
CONTROL = re.compile(r"[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069\ud800-\udfff]")


class Invalid(ValueError):
    """Bad inputs. No report should be written."""


def require(ok, message):
    if not ok:
        raise Invalid(message)


def label(s, name="text", limit=512):
    require(isinstance(s, str) and 0 < len(s) <= limit and s.strip() == s
            and not CONTROL.search(s), f"{name}: use 1–{limit} visible characters, no surrounding spaces")
    return s


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def hx(raw):
    return sha256(raw).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf8")


def digest(obj):
    return hx(canonical(obj))


def equal_object(pairs):
    result = {}
    for key, val in pairs:
        require(key not in result, f"Duplicate JSON field: {key!r}")
        result[key] = val
    return result


def loads(data):
    try:
        if isinstance(data, bytes):
            data = data.decode("utf-8-sig")
        obj = json.loads(data, object_pairs_hook=equal_object, parse_constant=lambda s: require(False, "Bad number"))
        require(isinstance(obj, dict), "Expected a JSON object")
        canonical(obj)
        return obj
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise Invalid("Invalid UTF-8 JSON. Use the original export, not a chat transcript.") from exc


def special(st):
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x400)


def local(p):
    """Reject network paths, special entries and linked parent directories."""
    raw = os.fspath(p)
    require(not raw.startswith(("\\\\", "//")), "Use a local path, not a network share")
    a = Path(os.path.abspath(raw))
    for part in reversed([a, *a.parents]):
        try:
            st = part.lstat()
        except FileNotFoundError:
            break
        require(not special(st), f"Link or reparse point blocked: {part.name}")
    return a


def read_bytes(p, cap=MAX_DATA):
    a = local(p)
    st = a.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_size <= cap, f"Expected a regular file ≤ {cap} bytes: {a.name}")
    with a.open("rb") as f:
        data = f.read(cap + 1)
    require(len(data) == st.st_size and token(st) == token(a.lstat()), f"File changed while reading: {a.name}")
    return data


def load(p):
    return loads(read_bytes(p))


def token(st):
    # On Windows lstat exposes birth time as ctime while fstat can expose metadata-change time.
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns,
            st.st_ctime_ns if os.name != "nt" else None, stat.S_IFMT(st.st_mode))


def clean_rel(name):
    label(name, "relative path")
    parts = name.split("/")
    require(all(p and p not in (".", "..") and p.casefold() != ".git"
                and not p.endswith((" ", ".")) and not any(c in p for c in ':\\*?"<>|')
                for p in parts), f"Expected a safe relative file or subtree, no globs: {name!r}")
    for part in parts:
        lowered = part.casefold()
        require(lowered not in (".ssh", ".aws", ".npmrc", ".pypirc", "credentials", "id_rsa", "id_ed25519")
                and not lowered.startswith(".env") and not lowered.endswith((".pem", ".p12", ".key", ".pfx")),
                "Possible local credential in declared scope. Narrow the input list.")
    return name


def key(name):
    return unicodedata.normalize("NFC", name).casefold()


def validate_plan(raw):
    required = {"title", "command", "tests", "inputs", "context"}
    require(isinstance(raw, dict) and required <= set(raw)
            and not set(raw) - required - {"unknown"}, "Plan needs title, command, tests, inputs, context and optional unknown")
    for field in ("title", "command"):
        label(raw[field], field, 1000)
    for field, limit in (("tests", 2000), ("inputs", 256), ("unknown", 40)):
        vals = raw.get(field, [])
        require(isinstance(vals, list) and int(field != "unknown") <= len(vals) <= limit, f"Check the list: {field}")
        for v in vals:
            label(v, field)
        require(len(vals) == len(set(vals)), f"Duplicate {field} entry")
    ctx = raw["context"]
    require(isinstance(ctx, dict) and 0 < len(ctx) <= 50,
            "Declare the runtime/build variant in context, or list missing conditions under unknown")
    for k, v in ctx.items():
        label(k, "condition", 80)
        label(v, "condition value", 200)
    inputs = sorted(raw["inputs"])
    seen = set()
    for name in inputs:
        path = key(clean_rel(name))
        require(path not in seen and all(not (path.startswith(p + "/") or p.startswith(path + "/")) for p in seen),
                f"Overlapping or ambiguous inputs: {name}")
        seen.add(path)
    return {**raw, "inputs": inputs, "tests": sorted(raw["tests"]), "unknown": sorted(raw.get("unknown", []))}


def plan(p):
    return validate_plan(load(p))


def enumerate_tree(root, inputs):
    """Inventory twice. Refuse incomplete readings rather than treating them as matches."""
    table, names, gaps = {}, set(), []
    total = 0
    pending = [(i, True) for i in reversed(inputs)]
    while pending:
        rel, declared = pending.pop()
        require(len(table) < MAX_FILES * 2, "Too many entries. Narrow the input directories.")
        clean_rel(rel)
        norm = key(rel)
        require(norm not in names, f"Ambiguous case or spelling: {rel}")
        names.add(norm)
        p = root / rel
        try:
            if declared:
                local(p)
            st = p.lstat()
        except FileNotFoundError:
            if not declared:
                raise Invalid("A file disappeared while scanning. Retry on a stable folder.")
            gaps.append(rel)
            continue
        require(not special(st), "Link or reparse point inside inputs: " + rel)
        if stat.S_ISDIR(st.st_mode):
            table[rel] = ("dir", token(st))
            children = []
            with os.scandir(p) as items:
                for entry in items:
                    children.append(entry.name)
                    require(len(children) + len(table) + len(pending) <= MAX_FILES * 2,
                            "Too many entries. Narrow the input directories.")
            pending.extend((rel + "/" + name, False) for name in sorted(children, reverse=True))
        else:
            require(stat.S_ISREG(st.st_mode), "Unsupported input: " + rel)
            total += st.st_size
            require(total <= MAX_BYTES, "More than 256 MiB. Narrow the input directories.")
            table[rel] = ("file", token(st))
    return table, gaps


def snapshot(folder, inputs):
    root = local(folder)
    require(root.is_dir(), "Folder missing or unavailable")
    before, missing = enumerate_tree(root, inputs)
    files = {}
    for rel, (kind, original) in before.items():
        if kind == "dir":
            continue
        require(len(files) < MAX_FILES, "More than 4096 files. Narrow the input directories.")
        p = root / rel
        with p.open("rb") as stream:
            require(token(os.fstat(stream.fileno())) == original, f"Changed before read: {rel}")
            value = sha256()
            count = 0
            while block := stream.read(512 * 1024):
                count += len(block)
                require(count <= original[2], f"Changed during read: {rel}")
                value.update(block)
            require(count == original[2] and token(os.fstat(stream.fileno())) == original, f"Changed during read: {rel}")
        files[rel] = value.hexdigest()
    require(enumerate_tree(root, inputs) == (before, missing), "Directory changed during scan. Retry on a stable folder.")
    # Empty directories are not evidence of tests or code.
    for name in inputs:
        if name not in missing and not any(f == name or f.startswith(name + "/") for f in files):
            missing.append(name)
    return {"files": files, "missing": sorted(missing)}


def outside(dest, folders, new=True):
    p = local(dest)
    for folder in folders:
        require(not p.is_relative_to(Path(os.path.abspath(folder))), "Write outputs outside all compared workspaces")
    require(p.parent.is_dir(), "Create the output folder first")
    if new:
        require(not p.exists(), f"Output already exists: {p.name}. Choose a new name.")
    return p


def save(path, content, protected=()):
    p = outside(path, protected)
    data = content if isinstance(content, bytes) else content.encode("utf8")
    require(len(data) <= MAX_DATA, "Output exceeds 24 MiB. Split the comparison.")
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(fd, "wb") as out:
        out.write(data)
    return p


def locator(p):
    return hx(os.path.normcase(os.fspath(local(p))).encode("utf8"))
