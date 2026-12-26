"""Emit guarded Studio MCP execute_luau batches, without enabling HTTP."""
import argparse
import json
from pathlib import Path

SUFFIXES = {".server": "Script", ".legacy": "Script", ".client": "LocalScript",
            ".local": "LocalScript"}
ROOTS = {"Shared", "Server", "Client"}


def manifest(checkout):
    src = checkout.resolve(strict=True) / "src"
    seen = set()
    rows = []
    for path in sorted(src.rglob("*")):
        if not path.is_file() or path.name == ".gitkeep":
            continue
        parts = list(path.relative_to(src).parts)
        if parts[0] not in ROOTS or path.suffix not in (".lua", ".luau"):
            raise ValueError(path)
        stem = Path(path.stem)
        kind = SUFFIXES.get(stem.suffix, "ModuleScript")
        parts[-1] = stem.name if kind == "ModuleScript" else stem.stem
        if tuple(parts) in seen:
            raise ValueError(f"Duplicate destination {parts}")
        seen.add(tuple(parts))
        source = path.read_text(encoding="utf-8-sig")
        checksum = 0
        for byte in source.encode():
            checksum = (checksum * 31 + byte) % 2**32
        rows.append([parts, kind, source, checksum])
    if {row[0][0] for row in rows} != ROOTS:
        raise ValueError("Expected all three src roots")
    return rows


MAX_JSON = 400_000
SEPARATOR = "\n-- DEV_SYNC_NEXT_BATCH\n"


def encode(rows):
    payload = json.dumps(rows, separators=(",", ":"))
    if "]====]" in payload or len(payload) > MAX_JSON:
        raise ValueError("Unsafe delimiter or oversized script/index")
    return payload


def batches(rows):
    template = Path(__file__).with_name("apply.luau").read_text(encoding="utf8")
    group = []
    length = 2
    for row in rows:
        size = len(encode(row)) + 1
        if group and length + size > MAX_JSON:
            yield template.replace("MANIFEST_JSON", encode(group))
            group = []
            length = 2
        group.append(row)
        length += size
    if group:
        yield template.replace("MANIFEST_JSON", encode(group))
    index = [[path, kind, False, checksum] for path, kind, _, checksum in rows]
    yield template.replace("MANIFEST_JSON", encode(index))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--batch", type=int, help="One-based batch, or 0 for count")
    args = parser.parse_args()
    chunks = list(batches(manifest(args.checkout)))
    if args.batch is None:
        print(SEPARATOR.join(chunks))
    elif args.batch == 0:
        print(len(chunks))
    elif 1 <= args.batch <= len(chunks):
        print(chunks[args.batch - 1])
    else:
        parser.error("Invalid batch number")
