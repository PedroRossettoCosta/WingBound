"""Write a checkout's scripts into a COPY of a binary .rbxl, without Studio.

    python tools/dev_sync/patch_place.py <checkout> <in.rbxl> <out.rbxl> [extra src folder]

Only replaces Source of scripts that already exist in the place (create empty ones in Studio first).
The second src folder is for git-ignored modules (TCSword*). Reads the result back and compares all
sources before it reports OK. Never write over the place that Studio has open.
"""
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from sync import manifest  # noqa: E402

HEAD = {"Shared": ("ReplicatedStorage", "Shared"), "Server": ("ServerScriptService", "Server"),
        "Client": ("StarterPlayer", "StarterPlayerScripts", "Client")}
MAGIC = b"<roblox!\x89\xff\r\n\x1a\n"


def lz4(src, size):
    out = bytearray(); i = 0
    while i < len(src):
        tok = src[i]; i += 1
        n = tok >> 4
        if n == 15:
            while True:
                b = src[i]; i += 1; n += b
                if b != 255: break
        out += src[i:i + n]; i += n
        if i >= len(src): break
        off = src[i] | src[i + 1] << 8; i += 2
        n = (tok & 15) + 4
        if n == 19:
            while True:
                b = src[i]; i += 1; n += b
                if b != 255: break
        p = len(out) - off
        if off >= n: out += out[p:p + n]
        else:
            for k in range(n): out.append(out[p + k])
    assert len(out) == size
    return bytes(out)


ZSTD = {}


def unzstd(bodies):
    """All zstd chunks in one go through Node (Python 3.12 has no zstd)."""
    js = ("const z=require('zlib'),b=require('fs').readFileSync(0);let i=0,o=[];"
          "while(i<b.length){const n=b.readUInt32LE(i);const d=z.zstdDecompressSync(b.subarray(i+4,i+4+n));"
          "const h=Buffer.alloc(4);h.writeUInt32LE(d.length);o.push(h,d);i+=4+n}process.stdout.write(Buffer.concat(o))")
    raw = subprocess.run(["node", "-e", js], input=b"".join(struct.pack("<I", len(b)) + b for b in bodies),
                         stdout=subprocess.PIPE, check=True).stdout
    i = 0
    for b in bodies:
        n = struct.unpack("<I", raw[i:i + 4])[0]; ZSTD[b] = raw[i + 4:i + 4 + n]; i += 4 + n


def read(path):
    raw = Path(path).read_bytes()
    assert raw[:14] == MAGIC, "not a binary rbxl"
    i = 32; chunks = []
    while i < len(raw):
        name, c, u = raw[i:i + 4], *struct.unpack("<II", raw[i + 4:i + 12])
        body = raw[i + 16:i + 16 + (c or u)]
        chunks.append([name, raw[i:i + 16 + (c or u)], body, c, u]); i += 16 + (c or u)
    bodies = [c[2] for c in chunks if c[3] and c[2][:4] == b"\x28\xb5\x2f\xfd" and c[2] not in ZSTD]
    if bodies: unzstd(bodies)
    return raw[:32], chunks


def data(ch):
    _, _, body, c, u = ch
    if not c: return body
    if body[:4] == b"\x28\xb5\x2f\xfd":
        out = ZSTD.get(body)
        assert out is not None and len(out) == u
        return out
    return lz4(body, u)


def refs(b, n):
    v = []; acc = 0
    for k in range(n):
        x = b[k] << 24 | b[n + k] << 16 | b[2 * n + k] << 8 | b[3 * n + k]
        acc += (x >> 1) ^ -(x & 1); v.append(acc)
    return v


def text(b, i):
    n = struct.unpack("<I", b[i:i + 4])[0]
    return b[i + 4:i + 4 + n], i + 4 + n


def scan(chunks):
    classes, names, parent, sources = {}, {}, {}, {}
    for k, ch in enumerate(chunks):
        if ch[0] not in (b"INST", b"PROP", b"PRNT"): continue
        b = data(ch)
        if ch[0] == b"INST":
            cid = struct.unpack("<I", b[:4])[0]; cname, i = text(b, 4)
            n = struct.unpack("<I", b[i + 1:i + 5])[0]
            classes[cid] = (cname.decode(), refs(b[i + 5:], n))
        elif ch[0] == b"PROP":
            cid = struct.unpack("<I", b[:4])[0]; prop, i = text(b, 4)
            if prop not in (b"Name", b"Source") or b[i] != 1: continue
            i += 1; vals = []
            for r in classes[cid][1]:
                v, i = text(b, i); vals.append(v)
            if prop == b"Name": names.update(zip(classes[cid][1], vals))
            else: sources[k] = (cid, vals, b[:4] + struct.pack("<I", 6) + b"Source\x01")
        else:
            n = struct.unpack("<I", b[1:5])[0]
            parent = dict(zip(refs(b[5:], n), refs(b[5 + 4 * n:], n)))
    def path(r):
        out = []
        while r in names or r in parent:
            out.append(names.get(r, b"?").decode("utf8", "replace")); r = parent.get(r, -1)
            if r == -1: break
        return tuple(reversed(out))
    where = {}
    for k, (cid, vals, _) in sources.items():
        for j, r in enumerate(classes[cid][1]): where.setdefault(path(r), []).append((k, j))
    return sources, where


def main():
    checkout, src, dst = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    assert Path(src).resolve() != Path(dst).resolve(), "write to a copy"
    want = {HEAD[p[0]] + tuple(p[1:]): s.replace("\r\n", "\n").encode() for p, _, s, _ in manifest(checkout)}
    if len(sys.argv) > 4:
        for f in Path(sys.argv[4]).rglob("TCSword*.luau"):
            want.setdefault(HEAD["Shared"] + ("Mocap", f.stem), f.read_text(encoding="utf-8-sig").replace("\r\n", "\n").encode())
    head, chunks = read(src); sources, where = scan(chunks)
    missing = [p for p in want if len(where.get(p, [])) != 1]
    if missing: sys.exit("not exactly once in the place: " + ", ".join("/".join(p) for p in missing))
    changed = []; touched = set()
    for p, s in want.items():
        k, j = where[p][0]
        if sources[k][1][j] != s: sources[k][1][j] = s; touched.add(k); changed.append("/".join(p[-2:]))
    for k in touched:
        body = sources[k][2] + b"".join(struct.pack("<I", len(v)) + v for v in sources[k][1])
        chunks[k][1] = b"PROP" + struct.pack("<III", 0, len(body), 0) + body
    Path(dst).write_bytes(head + b"".join(c[1] for c in chunks))
    back, where2 = scan(read(dst)[1])
    bad = [p for p, s in want.items() if back[where2[p][0][0]][1][where2[p][0][1]] != s]
    extra = ["/".join(p) for p in where2 if p[:len(HEAD["Client"])] == HEAD["Client"] or p[:2] in (HEAD["Shared"], HEAD["Server"]) if p not in want]
    print("changed", len(changed), changed); print("only in place:", extra)
    print("OK, %d scripts match" % len(want) if not bad else "MISMATCH %s" % bad)


if __name__ == "__main__":
    main()
