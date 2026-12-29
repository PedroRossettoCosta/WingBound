"""Finds undeclared names in Luau files: a local used above its declaration, a typo, a missing require.

    python tools/luau/check_names.py                          every .luau file under src
    python tools/luau/check_names.py path [path ...]          these files or folders
    python tools/luau/check_names.py --ref origin/feat/demo2  src as it is in that branch or commit

Exit code: 0 clean, 1 undeclared names found, 2 a file could not be read as Luau (so it was not checked).
In Roblox such a name is a global that nobody set, so it is nil and calling it crashes.
Not a type checker: it does not look at fields (Config.Typo), types, or whether a value can be nil.
"""
import io
import pathlib
import re
import subprocess
import sys
import tarfile

ROOT = pathlib.Path(__file__).resolve().parents[2]

BUILTINS = set("""
_G _VERSION assert collectgarbage error gcinfo getfenv getmetatable ipairs loadstring newproxy next pairs pcall print rawequal rawget
rawlen rawset require select setfenv setmetatable tonumber tostring type typeof unpack xpcall
bit32 buffer coroutine debug math os string table task utf8 vector
game workspace script shared Game Workspace Enum delay elapsedTime printidentity settings spawn stats tick time UserSettings version wait warn
Axes BrickColor CatalogSearchParams CFrame Color3 ColorSequence ColorSequenceKeypoint Content DateTime DockWidgetPluginGuiInfo Faces
FloatCurveKey Font Instance NumberRange NumberSequence NumberSequenceKeypoint OverlapParams Path2DControlPoint PathWaypoint
PhysicalProperties Random Ray RaycastParams Region3 Region3int16 RotationCurveKey SecurityCapabilities SharedTable TweenInfo UDim UDim2
ValueCurveKey Vector2 Vector2int16 Vector3 Vector3int16
""".split())
KEYWORDS = set("and break do else elseif end false for function if in local nil not or repeat return then true until while".split())
BINARY = set("or and < > <= >= ~= == .. + - * / // % ^".split())
COMPOUND = set("+= -= *= /= //= %= ^= ..=".split())

SPACE = re.compile(r"\s+|--\[(=*)\[.*?\]\1\]|--(?!\[=*\[)[^\n]*", re.S)
TOKEN = re.compile(r"""(?P<name>[A-Za-z_]\w*)|(?P<num>0[xX][0-9a-fA-F_]+|0[bB][01_]+|(?:\d[\d_]*(?:\.(?!\.)[\d_]*)?|\.\d[\d_]*)(?:[eE][+-]?[\d_]+)?)
|(?P<str>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|\[(?P<eq>=*)\[.*?\](?P=eq)\])
|(?P<op>\.\.\.|\.\.=|//=|\.\.|::|->|==|~=|<=|>=|\+=|-=|\*=|/=|\^=|%=|//|[-+*/%^\#<>=(){}\[\];:,.?|&@])""", re.X | re.S)


class Unreadable(Exception):
    pass


def lex(src, name):
    """Tokens as [kind, text, line]. A backtick string becomes: interp, then `{ expression }` for each hole."""
    out, i, line = [], 0, 1
    holes = []  # brace depth inside each open backtick hole
    end = len(src)

    def template(i):
        """Reads backtick text from i up to a hole or the closing backtick."""
        nonlocal line
        while i < end:
            c = src[i]
            if c == "\\":
                line += src[i + 1:i + 2] == "\n"
                i += 2
            elif c == "`":
                out.append(["op", "`end", line])
                return i + 1
            elif c == "{":
                out.append(["op", "`{", line])
                holes.append(0)
                return i + 1
            elif c == "\n":
                break
            else:
                i += 1
        raise Unreadable("%s:%d: backtick string is not closed" % (name, line))

    while i < end:
        m = SPACE.match(src, i)
        if m:
            line += m[0].count("\n")
            i = m.end()
            continue
        if src[i] == "`":
            out.append(["interp", "`", line])
            i = template(i + 1)
            continue
        m = TOKEN.match(src, i)
        if not m:
            raise Unreadable("%s:%d: cannot read %r" % (name, line, src[i:i + 20]))
        kind = next(k for k in ("name", "num", "str", "op") if m[k] is not None)
        text = m[0]
        if holes and text == "}" and holes[-1] == 0:
            holes.pop()
            out.append(["op", "}`", line])
            i = template(m.end())
            continue
        if holes and text in "{}":
            holes[-1] += 1 if text == "{" else -1
        out.append(["kw" if text in KEYWORDS else kind, text, line])
        line += text.count("\n")
        i = m.end()
    out.append(["eof", "<end of file>", line])
    return out


class Checker:
    """Reads one file and follows its scopes as it goes, the way Luau does."""

    def __init__(self, src, name):
        self.name = name
        self.t = lex(src.lstrip("\ufeff"), name)
        self.i = 0
        self.scopes = [set()]
        self.declared = {}  # name: lines where a local, argument or loop variable of that name starts
        self.uses = []      # (line, name, what)
        self.quiet = 0      # inside typeof(...) in a type: never runs

    # ---- tokens
    @property
    def cur(self):
        kind, text, _ = self.t[self.i]
        return text if kind in ("op", "kw", "name") else None

    def peek(self, n=1):
        return self.t[min(self.i + n, len(self.t) - 1)]

    def fail(self, want):
        _, text, line = self.t[self.i]
        raise Unreadable("%s:%d: expected %s, found %r" % (self.name, line, want, text))

    def take(self, text):
        if self.cur == text:
            self.i += 1
            return True
        return False

    def need(self, text):
        if not self.take(text):
            self.fail(repr(text))

    def ident(self):
        kind, text, line = self.t[self.i]
        if kind != "name":
            self.fail("a name")
        self.i += 1
        return text, line

    # ---- scopes
    def declare(self, found):
        for name, line in found:
            self.scopes[-1].add(name)
            self.declared.setdefault(name, []).append(line)

    def use(self, name, line, what):
        if not self.quiet and name not in BUILTINS and not any(name in s for s in self.scopes):
            self.uses.append((line, name, what))

    def scoped(self, *ends, first=()):
        self.scopes.append(set())
        self.declare(first)
        self.block(*ends)
        self.scopes.pop()

    # ---- types: read past, nothing in them runs
    def generics(self):
        """After '<', up to and with '>'."""
        while not self.take(">"):
            if self.cur == ">=":  # Name<T>= value
                self.t[self.i][1] = "="
                return
            self.type()
            if self.take("="):
                self.type()
            if not self.take(",") and self.cur not in (">", ">="):
                self.fail("'>'")

    def type(self):
        self.take("|") or self.take("&")
        while True:
            kind, text, _ = self.t[self.i]
            if self.take("..."):
                self.type()
            elif text == "<" and kind == "op":
                self.i += 1
                self.generics()
                continue
            elif self.take("("):
                while not self.take(")"):
                    if self.peek(0)[0] == "name" and self.peek()[1] == ":":
                        self.i += 2
                    self.type()
                    if not self.take(",") and self.cur != ")":
                        self.fail("')'")
                if self.take("->"):
                    self.type()
            elif self.take("{"):
                while not self.take("}"):
                    if self.cur in ("read", "write") and (self.peek()[0] == "name" or self.peek()[1] == "["):
                        self.i += 1
                    if self.take("["):
                        self.type()
                        self.need("]")
                        self.need(":")
                    elif self.peek(0)[0] == "name" and self.peek()[1] == ":":
                        self.i += 2
                    self.type()
                    if not (self.take(",") or self.take(";")) and self.cur != "}":
                        self.fail("'}'")
            elif kind == "str" or text in ("nil", "true", "false"):
                self.i += 1
            elif text == "typeof" and self.peek()[1] == "(":
                self.i += 2
                self.quiet += 1
                self.expr()
                self.quiet -= 1
                self.need(")")
            else:
                self.ident()
                while self.take("."):
                    self.ident()
                if self.take("<"):
                    self.generics()
                self.take("...")
            while self.take("?"):
                pass
            if not (self.take("|") or self.take("&")):
                return

    # ---- statements
    def block(self, *ends):
        while self.cur not in ends:
            if self.t[self.i][0] == "eof":
                if "<eof>" in ends:
                    return
                self.fail(" or ".join(ends))
            self.stat()
            self.take(";")

    def typed(self):
        """One name with an optional type."""
        found = self.ident()
        if self.take(":"):
            self.type()
        return found

    def typed_list(self):
        found = [self.typed()]
        while self.take(","):
            found.append(self.typed())
        return found

    def function(self, method=False):
        if self.take("<"):
            self.generics()
        self.need("(")
        args = []
        while not self.take(")"):
            if self.take("..."):
                if self.take(":"):
                    self.type()
            else:
                args.append(self.typed())
            if not self.take(",") and self.cur != ")":
                self.fail("')'")
        if self.take(":"):
            self.type()
        self.scopes.append({"self"} if method else set())
        self.scoped("end", first=args)
        self.scopes.pop()
        self.need("end")

    def stat(self):
        kind, text, _ = self.t[self.i]
        while self.take("@"):
            self.ident()
            text = self.cur
        if kind == "name":
            after = self.peek()
            if text == "export" and after[1] == "type":
                self.i += 1
                text, after = "type", self.peek()
            if text == "type" and after[0] == "name":
                self.i += 2
                if self.take("<"):
                    self.generics()
                self.need("=")
                return self.type()
            if text == "continue" and after[1] not in ("(", ".", "=", ":", "[", ",", "{") and after[1] not in COMPOUND:
                self.i += 1
                return
        if self.take("local"):
            if self.take("function"):
                self.declare([self.ident()])
                return self.function()
            found = self.typed_list()
            if self.take("="):
                self.exprs()
            return self.declare(found)
        if self.take("function"):
            name, line = self.ident()
            self.use(name, line, "is read" if self.cur in (".", ":") else "is set as a global (missing 'local'?)")
            method = False
            while not method and self.cur in (".", ":"):
                method = self.cur == ":"
                self.i += 1
                self.ident()
            return self.function(method)
        if self.take("if"):
            self.expr()
            self.need("then")
            self.scoped("elseif", "else", "end")
            while self.take("elseif"):
                self.expr()
                self.need("then")
                self.scoped("elseif", "else", "end")
            if self.take("else"):
                self.scoped("end")
            return self.need("end")
        if self.take("while"):
            self.expr()
            self.need("do")
            self.scoped("end")
            return self.need("end")
        if self.take("do"):
            self.scoped("end")
            return self.need("end")
        if self.take("repeat"):
            self.scopes.append(set())
            self.block("until")
            self.need("until")
            self.expr()  # the condition still sees the locals of the body
            self.scopes.pop()
            return
        if self.take("for"):
            found = self.typed_list()
            if not self.take("="):
                self.need("in")
            self.exprs()
            self.need("do")
            self.scoped("end", first=found)
            return self.need("end")
        if self.take("return"):
            if self.cur not in ("end", "else", "elseif", "until", ";") and self.t[self.i][0] != "eof":
                self.exprs()
            return
        if self.take("break"):
            return
        targets = [self.target()]
        while self.take(","):
            targets.append(self.target())
        if self.cur in COMPOUND:
            self.i += 1
            return self.expr()
        if self.take("="):
            return self.exprs()
        if len(targets) > 1 or targets[0] != "call":
            self.fail("a statement")

    # ---- expressions
    def target(self):
        """The start of an assignment or call. A bare name on the left of '=' is a write, not a read."""
        if self.t[self.i][0] == "name" and self.peek()[1] in ("=", ",") and self.peek()[0] == "op":
            name, line = self.ident()
            self.use(name, line, "is set as a global (missing 'local'?)")
            return "name"
        return self.suffixed()

    def exprs(self):
        self.expr()
        while self.take(","):
            self.expr()

    def expr(self):
        """Order of operations does not matter for names, so this just walks along."""
        while True:
            while self.cur in ("not", "-", "#"):
                self.i += 1
            self.simple()
            while self.take("::"):
                self.type()
            if self.cur not in BINARY:
                return
            self.i += 1

    def simple(self):
        kind, _, _ = self.t[self.i]
        if kind in ("num", "str") or self.cur in ("nil", "true", "false", "..."):
            self.i += 1
        elif kind == "interp":
            self.interp()
        elif self.cur == "@" or self.cur == "function":
            while self.take("@"):
                self.ident()
            self.need("function")
            self.function()
        elif self.take("if"):
            self.expr()
            self.need("then")
            self.expr()
            while self.take("elseif"):
                self.expr()
                self.need("then")
                self.expr()
            self.need("else")
            self.expr()
        elif self.cur == "{":
            self.table()
        else:
            self.suffixed()

    def interp(self):
        self.i += 1
        while not self.take("`end"):
            self.need("`{")
            self.expr()
            self.need("}`")

    def table(self):
        self.need("{")
        while not self.take("}"):
            if self.take("["):
                self.expr()
                self.need("]")
                self.need("=")
            elif self.t[self.i][0] == "name" and self.peek()[:2] == ["op", "="]:
                self.i += 2
            self.expr()
            if not (self.take(",") or self.take(";")) and self.cur != "}":
                self.fail("',' or '}'")

    def suffixed(self):
        if self.take("("):
            self.expr()
            self.need(")")
        else:
            name, line = self.ident()
            self.use(name, line, "is read")
        last = "name"
        while True:
            kind = self.t[self.i][0]
            if self.take("."):
                self.ident()
                last = "field"
            elif self.take("["):
                self.expr()
                self.need("]")
                last = "field"
            elif self.take(":"):
                self.ident()
                self.args()
                last = "call"
            elif self.cur in ("(", "{") or kind in ("str", "interp"):
                self.args()
                last = "call"
            else:
                return last

    def args(self):
        kind = self.t[self.i][0]
        if kind == "str":
            self.i += 1
        elif kind == "interp":
            self.interp()
        elif self.cur == "{":
            self.table()
        else:
            self.need("(")
            if not self.take(")"):
                self.exprs()
                self.need(")")

    def run(self):
        self.block("<eof>")
        out = []
        for line, name, what in self.uses:
            later = [n for n in self.declared.get(name, ()) if n >= line]
            hint = "; a local with this name starts later, on line %d" % later[0] if later else ""
            out.append("%s:%d: '%s' %s but not declared here%s" % (self.name, line, name, what, hint))
        return out


def check(src, name="test"):
    return Checker(src, name).run()


def on_disk(paths):
    for p in map(pathlib.Path, paths):
        files = sorted(p.rglob("*.luau")) + sorted(p.rglob("*.lua")) if p.is_dir() else [p]
        for f in files:
            yield f.as_posix(), f.read_text(encoding="utf-8")


def in_git(ref):
    tar = subprocess.run(["git", "-C", str(ROOT), "archive", ref, "src"], capture_output=True)
    if tar.returncode:
        sys.exit("git could not read %s: %s" % (ref, tar.stderr.decode(errors="replace").strip()))
    with tarfile.open(fileobj=io.BytesIO(tar.stdout)) as t:
        for m in t:
            if m.isfile() and m.name.endswith((".luau", ".lua")):
                yield m.name, t.extractfile(m).read().decode("utf-8")


def main(argv):
    if argv[:1] == ["--ref"] and len(argv) == 2:
        files = in_git(argv[1])
    elif any(a.startswith("-") for a in argv):
        print(__doc__)
        return 2
    else:
        files = on_disk(argv or [ROOT / "src"])
    count, hits, unreadable = 0, [], []
    for name, src in files:
        count += 1
        try:
            hits += check(src, name)
        except Unreadable as e:
            unreadable.append(str(e))
    for h in hits:
        print(h)
    for u in unreadable:
        print("NOT CHECKED " + u)
    print("%d files, %d undeclared names, %d not checked" % (count, len(hits), len(unreadable)))
    if not count:
        print("no Luau files found")
    return 2 if unreadable or not count else 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
