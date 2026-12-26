"""Emit one guarded Studio MCP execute_luau payload, without enabling HTTP."""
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    rows = manifest(parser.parse_args().checkout)
    template = Path(__file__).with_name("apply.luau").read_text(encoding="utf8")
    payload = json.dumps(rows, separators=(",", ":"))
    if "]====]" in payload:
        raise ValueError("Long string delimiter in source")
    print(template.replace("MANIFEST_JSON", payload))
