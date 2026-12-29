"""Runs plain Luau modules offline, with small stand-ins for the Roblox types that pose code uses.

Not Roblox: no type checking, no metatables, no yielding. Enough to run Shared/Modules/DragonRig.luau and look at the result.
"""
import math
import re

import numpy as np

TOK = re.compile(r'''\s+|--\[\[.*?\]\]|--[^\n]*|(?P<num>0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+)|(?P<name>[A-Za-z_]\w*)
|(?P<str>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|(?P<op>\.\.\.|\.\.=|//=|\.\.|::|->|==|~=|<=|>=|\+=|-=|\*=|/=|\^=|%=|//|[-+*/%^\#<>=(){}\[\];:,.?|&])''', re.X | re.S)
KW = set("and break do else elseif end false for function if in local nil not or repeat return then true until while".split())
PREC = {"or": (1, 1), "and": (2, 2), "<": (3, 3), ">": (3, 3), "<=": (3, 3), ">=": (3, 3), "~=": (3, 3), "==": (3, 3), "..": (5, 4),
        "+": (6, 6), "-": (6, 6), "*": (7, 7), "/": (7, 7), "//": (7, 7), "%": (7, 7), "^": (10, 9)}


class Break(Exception):
    pass


class Continue(Exception):
    pass


class Return(Exception):
    pass


class Table(dict):
    def __hash__(self):
        return id(self)

    def __eq__(self, o):
        return self is o

    def seq(self):
        n = 1
        while n in self:
            yield n, self[n]
            n += 1


class Parser:
    def __init__(self, src, name):
        self.t, i, line = [], 0, 1
        while i < len(src):
            m = TOK.match(src, i)
            if not m:
                raise SyntaxError("%s:%d: cannot read %r" % (name, line, src[i:i + 20]))
            if m.lastgroup:
                self.t.append((("kw" if m.lastgroup == "name" and m[0] in KW else m.lastgroup), m[0], line))
            line += m[0].count("\n")
            i = m.end()
        self.t.append(("eof", "<eof>", line))
        self.i, self.name = 0, name

    def cur(self):
        return self.t[self.i][1] if self.t[self.i][0] != "str" else None

    def fail(self, want):
        k, v, line = self.t[self.i]
        raise SyntaxError("%s:%d: expected %s, found %r" % (self.name, line, want, v))

    def take(self, v):
        if self.cur() == v:
            self.i += 1
            return True
        return False

    def need(self, v):
        if not self.take(v):
            self.fail(repr(v))

    def ident(self):
        k, v, _ = self.t[self.i]
        if k != "name":
            self.fail("a name")
        self.i += 1
        return v

    # ---- types are read and thrown away
    def type(self):
        self.take("|") or self.take("&")
        while True:
            if self.take("("):
                while not self.take(")"):
                    if self.t[self.i][0] == "name" and self.t[self.i + 1][1] == ":":
                        self.i += 2
                    self.take("...")
                    self.type()
                    self.take(",")
                if self.take("->"):
                    self.type()
            elif self.take("{"):
                while not self.take("}"):
                    if self.take("["):
                        self.type(); self.need("]"); self.need(":"); self.type()
                    elif self.t[self.i][0] == "name" and self.t[self.i + 1][1] == ":":
                        self.i += 2
                        self.type()
                    else:
                        self.type()
                    self.take(",") or self.take(";")
            elif self.t[self.i][0] == "str" or self.cur() in ("nil", "true", "false"):
                self.i += 1
            else:
                if self.ident() == "typeof" and self.take("("):
                    self.expr(); self.need(")")
                while self.take("."):
                    self.ident()
                if self.take("<"):
                    while not self.take(">"):
                        self.type(); self.take(",")
            self.take("?")
            if not (self.take("|") or self.take("&")):
                return

    def block(self, *ends):
        out = []
        while self.cur() not in ends:
            if self.t[self.i][0] == "eof":
                self.fail(" or ".join(ends))
            out.append((self.t[self.i][2], self.stat()))
            self.take(";")
        return out

    def names(self):
        out = [self.ident()]
        if self.take(":"):
            self.type()
        while self.take(","):
            out.append(self.ident())
            if self.take(":"):
                self.type()
        return out

    def body(self, method=False):
        self.need("(")
        args = ["self"] if method else []
        while not self.take(")"):
            if self.take("..."):
                args.append("...")
            else:
                args.append(self.ident())
            if self.take(":"):
                self.type()
            self.take(",")
        if self.take(":"):
            self.type()
        b = self.block("end")
        self.need("end")
        return ("func", args, b)

    def exprs(self):
        out = [self.expr()]
        while self.take(","):
            out.append(self.expr())
        return out

    def stat(self):
        k, v, _ = self.t[self.i]
        nxt = self.t[self.i + 1]
        if k == "name" and v == "export" and nxt[1] == "type":
            self.i += 1
            k, v, nxt = "name", "type", self.t[self.i + 1]
        if k == "name" and v == "type" and nxt[0] == "name":
            self.i += 2
            self.need("="); self.type()
            return ("pass",)
        if k == "name" and v == "continue" and nxt[1] not in ("(", ".", "=", ":", "[", ","):
            self.i += 1
            return ("continue",)
        if self.take("local"):
            if self.take("function"):
                n = self.ident()
                return ("localfunc", n, self.body())
            ns = self.names()
            return ("local", ns, self.exprs() if self.take("=") else [])
        if self.take("function"):
            t, method = ("name", self.ident()), False
            while self.cur() in (".", ":"):
                method = self.cur() == ":"
                self.i += 1
                t = ("index", t, ("const", self.ident()))
            return ("assign", [t], [self.body(method)])
        if self.take("if"):
            arms = [(self.expr(), (self.need("then"), self.block("elseif", "else", "end"))[1])]
            other = []
            while True:
                if self.take("elseif"):
                    arms.append((self.expr(), (self.need("then"), self.block("elseif", "else", "end"))[1]))
                elif self.take("else"):
                    other = self.block("end")
                else:
                    self.need("end")
                    return ("if", arms, other)
        if self.take("while"):
            c = self.expr(); self.need("do"); b = self.block("end"); self.need("end")
            return ("while", c, b)
        if self.take("do"):
            b = self.block("end"); self.need("end")
            return ("do", b)
        if self.take("for"):
            ns = self.names()
            if self.take("="):
                r = self.exprs(); self.need("do"); b = self.block("end"); self.need("end")
                return ("fornum", ns[0], r, b)
            self.need("in")
            r = self.exprs(); self.need("do"); b = self.block("end"); self.need("end")
            return ("forin", ns, r, b)
        if self.take("return"):
            return ("return", [] if self.cur() in ("end", "else", "elseif", "until", ";", "<eof>") else self.exprs())
        if self.take("break"):
            return ("break",)
        e = self.suffixed()
        if self.cur() in ("=", ","):
            ts = [e]
            while self.take(","):
                ts.append(self.suffixed())
            self.need("=")
            return ("assign", ts, self.exprs())
        op = self.cur()
        if op in ("+=", "-=", "*=", "/=", "%=", "^=", "//=", "..="):
            self.i += 1
            return ("assign", [e], [("bin", op[:-1], e, self.expr())])
        if e[0] not in ("call", "method"):
            self.fail("a statement")
        return ("expr", e)

    def expr(self, limit=0):
        if self.cur() in ("not", "-", "#"):
            op = self.cur(); self.i += 1
            left = ("un", op, self.expr(8))
        else:
            left = self.simple()
        while True:
            op = self.cur()
            if op == "::":
                self.i += 1; self.type()
                continue
            if op not in PREC or PREC[op][0] <= limit:
                return left
            self.i += 1
            left = ("bin", op, left, self.expr(PREC[op][1]))

    def simple(self):
        k, v, _ = self.t[self.i]
        if k == "num":
            self.i += 1
            return ("const", int(v, 16) if v[:2] == "0x" else float(v) if any(c in v for c in ".e") else int(v))
        if k == "str":
            self.i += 1
            return ("const", v[1:-1].encode().decode("unicode_escape"))
        if v in ("nil", "true", "false"):
            self.i += 1
            return ("const", {"nil": None, "true": True, "false": False}[v])
        if self.take("..."):
            return ("name", "...")
        if self.take("function"):
            return self.body()
        if self.take("if"):
            c = self.expr(); self.need("then"); a = self.expr()
            if self.cur() == "elseif":
                self.t[self.i] = ("kw", "if", self.t[self.i][2])
                return ("ifx", c, a, self.simple())
            self.need("else")
            return ("ifx", c, a, self.expr())
        if v == "{":
            return self.table()
        return self.suffixed()

    def table(self):
        self.need("{")
        items = []
        while not self.take("}"):
            if self.take("["):
                key = self.expr(); self.need("]"); self.need("=")
                items.append((key, self.expr()))
            elif self.t[self.i][0] == "name" and self.t[self.i + 1][1] == "=":
                key = ("const", self.ident()); self.need("=")
                items.append((key, self.expr()))
            else:
                items.append((None, self.expr()))
            if not (self.take(",") or self.take(";")) and self.cur() != "}":
                self.fail("',' or '}'")
        return ("table", items)

    def suffixed(self):
        if self.take("("):
            e = ("paren", self.expr()); self.need(")")
        else:
            e = ("name", self.ident())
        while True:
            c = self.cur()
            if self.take("."):
                e = ("index", e, ("const", self.ident()))
            elif self.take("["):
                e = ("index", e, self.expr()); self.need("]")
            elif self.take(":"):
                n = self.ident()
                e = ("method", e, n, self.args())
            elif c in ("(", "{") or self.t[self.i][0] == "str":
                e = ("call", e, self.args())
            else:
                return e

    def args(self):
        if self.t[self.i][0] == "str" or self.cur() == "{":
            return [self.simple()]
        self.need("(")
        if self.take(")"):
            return []
        a = self.exprs()
        self.need(")")
        return a


def truth(v):
    return v is not None and v is not False and not (isinstance(v, np.bool_) and not v)


class Env:
    __slots__ = ("v", "up")

    def __init__(self, up=None):
        self.v, self.up = {}, up

    def find(self, n):
        e = self
        while e is not None:
            if n in e.v:
                return e
            e = e.up
        return None


def index(o, k):
    if o is None:
        raise RuntimeError("attempt to index nil with %r" % (k,))
    if isinstance(o, dict):
        return o.get(int(k) if isinstance(k, float) and k.is_integer() else k)
    return o.get(k) if hasattr(o, "get") else getattr(o, k)


class Run:
    def __init__(self, name, glob):
        self.name, self.g, self.line = name, glob, 0

    def multi(self, es, env):
        out = []
        for i, e in enumerate(es):
            v = self.ev(e, env, i == len(es) - 1)
            if isinstance(v, tuple):
                out.extend(v) if i == len(es) - 1 else out.append(v[0] if v else None)
            else:
                out.append(v)
        return out

    def ev(self, e, env, many=False):
        v = self.ev_(e, env)
        if isinstance(v, tuple) and not many:
            return v[0] if v else None
        return v

    def ev_(self, e, env):
        k = e[0]
        if k == "const":
            return e[1]
        if k == "name":
            s = env.find(e[1])
            if s:
                return s.v[e[1]]
            if e[1] in self.g:
                return self.g[e[1]]
            raise NameError("unknown global %r" % e[1])
        if k == "paren":
            return self.ev(e[1], env)
        if k == "index":
            return index(self.ev(e[1], env), self.ev(e[2], env))
        if k == "call":
            f = self.ev(e[1], env)
            if f is None:
                raise RuntimeError("attempt to call nil: %r" % (e[1],))
            return f(*self.multi(e[2], env))
        if k == "method":
            o = self.ev(e[1], env)
            f = index(o, e[2])
            a = self.multi(e[3], env)
            return f(o, *a) if isinstance(o, dict) else f(*a)
        if k == "func":
            return self.func(e, env)
        if k == "ifx":
            return self.ev(e[2] if truth(self.ev(e[1], env)) else e[3], env)
        if k == "un":
            v = self.ev(e[2], env)
            return (not truth(v)) if e[1] == "not" else -v if e[1] == "-" else (len(v) if isinstance(v, str) else sum(1 for _ in v.seq()))
        if k == "table":
            t, n = Table(), 1
            for i, (key, val) in enumerate(e[1]):
                v = self.ev(val, env, key is None and i == len(e[1]) - 1)
                if key is not None:
                    if v is not None:
                        t[self.ev(key, env)] = v
                else:
                    for x in v if isinstance(v, tuple) else (v,):
                        t[n] = x
                        n += 1
            return t
        op = e[1]
        a = self.ev(e[2], env)
        if op == "and":
            return self.ev(e[3], env) if truth(a) else a
        if op == "or":
            return a if truth(a) else self.ev(e[3], env)
        b = self.ev(e[3], env)
        if op in ("==", "~="):
            same = a is b or (type(a) == type(b) or isinstance(a, (int, float)) and isinstance(b, (int, float))) and a == b
            return same == (op == "==")
        if a is None or b is None:
            raise RuntimeError("attempt to perform arithmetic (%s) on nil" % op)
        if op == "..":
            return "".join(str(int(x)) if isinstance(x, float) and x.is_integer() else str(x) for x in (a, b))
        if op == "/":
            return a / b if not (isinstance(a, (int, float)) and b == 0) else math.nan if a == 0 else math.copysign(math.inf, a)
        return {"+": lambda: a + b, "-": lambda: a - b, "*": lambda: a * b, "//": lambda: a // b, "%": lambda: a % b, "^": lambda: a ** b,
                "<": lambda: a < b, ">": lambda: a > b, "<=": lambda: a <= b, ">=": lambda: a >= b}[op]()

    def func(self, e, env):
        args, body = e[1], e[2]

        def f(*a):
            s = Env(env)
            for i, n in enumerate(args):
                s.v[n] = tuple(a[i:]) if n == "..." else a[i] if i < len(a) else None
            try:
                self.block(body, s)
            except Return as r:
                v = r.args[0]
                return v[0] if len(v) == 1 else tuple(v)
            return ()
        return f

    def block(self, b, env):
        for line, s in b:
            self.line = line
            self.do(s, env)

    def put(self, t, v, env):
        if t[0] == "name":
            s = env.find(t[1])
            if not s:
                raise NameError("assignment to undeclared %r" % t[1])
            s.v[t[1]] = v
            return
        o, k = self.ev(t[1], env), self.ev(t[2], env)
        if isinstance(o, dict):
            if o.get("__frozen"):
                raise RuntimeError("attempt to modify a readonly table")
            if v is None:
                o.pop(k, None)
            else:
                o[k] = v
        else:
            o.set(k, v)

    def do(self, s, env):
        k = s[0]
        if k == "local":
            v = self.multi(s[2], env)
            for i, n in enumerate(s[1]):
                env.v[n] = v[i] if i < len(v) else None
        elif k == "localfunc":
            env.v[s[1]] = None
            env.v[s[1]] = self.func(s[2], env)
        elif k == "assign":
            v = self.multi(s[2], env)
            for i, t in enumerate(s[1]):
                self.put(t, v[i] if i < len(v) else None, env)
        elif k == "expr":
            self.ev(s[1], env, True)
        elif k == "if":
            for c, b in s[1]:
                if truth(self.ev(c, env)):
                    return self.block(b, Env(env))
            self.block(s[2], Env(env))
        elif k == "do":
            self.block(s[1], Env(env))
        elif k == "return":
            raise Return(self.multi(s[1], env))
        elif k == "break":
            raise Break
        elif k == "continue":
            raise Continue
        elif k in ("while", "fornum", "forin"):
            if k == "while":
                def rounds():
                    while truth(self.ev(s[1], env)):
                        yield {}
                it = rounds()
            elif k == "fornum":
                r = self.multi(s[2], env)
                step = r[2] if len(r) > 2 else 1
                it = ({s[1]: r[0] + i * step} for i in range(max(0, int(math.floor((r[1] - r[0]) / step)) + 1)))
            else:
                t = self.ev(s[2][0], env)
                it = (dict(zip(s[1], kv)) for kv in list(t.items()))
            for v in it:
                e2 = Env(env)
                e2.v.update({n: None for n in (s[1] if k == "forin" else [])})
                e2.v.update(v)
                try:
                    self.block(s[-1], e2)
                except Continue:
                    pass
                except Break:
                    break


# ---------------------------------------------------------------- Roblox stand-ins
class V3:
    def __init__(self, *a):
        self.v = np.array(a[0] if len(a) == 1 else a, dtype=float)

    def get(self, k):
        if k in "XYZ":
            return float(self.v["XYZ".index(k)])
        if k == "Magnitude":
            return float(np.linalg.norm(self.v))
        if k == "Unit":
            return V3(self.v / np.linalg.norm(self.v))
        if k in ("Cross", "Dot", "Lerp", "Max", "Min"):
            return {"Cross": lambda o: V3(np.cross(self.v, o.v)), "Dot": lambda o: float(self.v @ o.v), "Lerp": lambda o, a: V3(self.v + (o.v - self.v) * a),
                    "Max": lambda o: V3(np.maximum(self.v, o.v)), "Min": lambda o: V3(np.minimum(self.v, o.v))}[k]
        raise AttributeError(k)

    def __add__(self, o): return V3(self.v + o.v)
    def __sub__(self, o): return V3(self.v - o.v)
    def __mul__(self, o): return V3(self.v * (o.v if isinstance(o, V3) else o))
    __rmul__ = __mul__
    def __truediv__(self, o): return V3(self.v / o)
    def __neg__(self): return V3(-self.v)


class V2(V3):
    def get(self, k):
        return float(self.v["XY".index(k)])

    def __add__(self, o): return V2(self.v + o.v)
    def __sub__(self, o): return V2(self.v - o.v)
    def __mul__(self, o): return V2(self.v * o)


def axis(i, a):
    c, s = math.cos(a), math.sin(a)
    m = np.eye(3)
    j, k = (i + 1) % 3, (i + 2) % 3
    m[j, j], m[k, k], m[j, k], m[k, j] = c, c, -s, s
    return m


class CF:
    def __init__(self, r=None, p=None):
        self.r = np.eye(3) if r is None else r
        self.p = np.zeros(3) if p is None else np.array(p, dtype=float)

    def get(self, k):
        return {"Rotation": lambda: CF(self.r), "Position": lambda: V3(self.p), "Inverse": lambda: (lambda: CF(self.r.T, -self.r.T @ self.p)),
                "PointToObjectSpace": lambda: (lambda v: V3(self.r.T @ (v.v - self.p))), "Lerp": lambda: self.lerp,
                "VectorToWorldSpace": lambda: (lambda v: V3(self.r @ v.v)), "VectorToObjectSpace": lambda: (lambda v: V3(self.r.T @ v.v)),
                "LookVector": lambda: V3(-self.r[:, 2]), "RightVector": lambda: V3(self.r[:, 0]), "UpVector": lambda: V3(self.r[:, 1])}[k]()

    def __mul__(self, o):
        return V3(self.r @ o.v + self.p) if isinstance(o, V3) else CF(self.r @ o.r, self.r @ o.p + self.p)

    def __add__(self, o): return CF(self.r, self.p + o.v)

    def lerp(self, o, k):
        d = self.r.T @ o.r
        a = math.acos(max(-1, min(1, (np.trace(d) - 1) / 2)))
        r = self.r
        if a > 1e-6:
            x = np.array([d[2, 1] - d[1, 2], d[0, 2] - d[2, 0], d[1, 0] - d[0, 1]])
            x = x / np.linalg.norm(x)
            K = np.array([[0, -x[2], x[1]], [x[2], 0, -x[0]], [-x[1], x[0], 0]])
            r = self.r @ (np.eye(3) + math.sin(a * k) * K + (1 - math.cos(a * k)) * K @ K)
        return CF(r, self.p + (o.p - self.p) * k)


def cf_new(*a):
    if len(a) == 7:
        x, y, z, w = np.array(a[3:]) / np.linalg.norm(a[3:])
        return CF(np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]), a[:3])
    return CF(None, a[0].v if len(a) == 1 else a if a else None)


def look_at(a, b):
    z = (a.v - b.v) / np.linalg.norm(a.v - b.v)
    x = np.cross([0, 1, 0], z)
    x = x / np.linalg.norm(x)
    return CF(np.stack([x, np.cross(z, x), z], 1), a.v)


def turn_about(a, w):
    x, y, z = a.v / np.linalg.norm(a.v)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return CF(np.eye(3) + math.sin(w) * k + (1 - math.cos(w)) * k @ k)


CLASSES = {"Bone": ("Attachment",), "Part": ("BasePart",), "MeshPart": ("BasePart",)}


class Inst:
    def __init__(self, cls):
        self.p = {"ClassName": cls, "Name": cls, "Parent": None, "Transform": CF()}
        self.kids, self.attr = [], {}

    def get(self, k):
        if k == "Position" and "CFrame" in self.p:
            return self.p["CFrame"].get("Position")
        m = getattr(self, "m_" + k, None)
        return m if m else self.p.get(k)

    def set(self, k, v):
        if k == "Parent":
            if self.p["Parent"]:
                self.p["Parent"].kids.remove(self)
            if v:
                v.kids.append(self)
        self.p[k] = v

    def m_GetAttribute(self, n): return self.attr.get(n)
    def m_SetAttribute(self, n, v): self.attr[n] = v
    def m_IsA(self, c): return c == self.p["ClassName"] or c in CLASSES.get(self.p["ClassName"], ())

    def walk(self):
        for k in self.kids:
            yield k
            yield from k.walk()

    def m_GetDescendants(self): return Table(enumerate(self.walk(), 1))
    def m_FindFirstChild(self, n, deep=None): return next((k for k in (self.walk() if deep else self.kids) if k.p["Name"] == n), None)
    def m_IsDescendantOf(self, a):
        up = self.p["Parent"]
        while up and up is not a:
            up = up.p["Parent"]
        return up is a

    def m_WaitForChild(self, n): return self.m_FindFirstChild(n)


class Any:
    def __init__(self, n=""): self.n = n
    def get(self, k): return Any(self.n + "." + k)


def luafind(s, pat):
    return True if re.search(pat, s) else None  # only for patterns that mean the same in both


def luamatch(s, pat):
    """string.match, for patterns that mean the same in both: the captures, or the whole match."""
    m = re.search(pat, s)
    if not m:
        return None
    return m.groups() if len(m.groups()) > 1 else m.group(m.re.groups)


def world(files):
    """files: {module name: path}. Returns require(name)."""
    cache = {}
    service = Inst("ReplicatedStorage")

    class Script:
        def get(self, k): return self if k in ("Parent",) else (lambda n: n)

    def require(n):
        if not isinstance(n, str):
            return cache["Modules"]
        if n in ("Modules",):
            return n
        if n not in cache:
            src = open(files[n], encoding="utf8").read()
            r = Run(n, G)
            try:
                r.block(Parser(src, n).block("<eof>"), Env())
            except Return as e:
                cache[n] = e.args[0][0]
            except (RuntimeError, NameError, TypeError, AttributeError, KeyError) as e:
                raise RuntimeError("%s, near line %d: %s: %s" % (files[n], r.line, type(e).__name__, e)) from e
        return cache[n]

    G = {"script": Script(), "require": require, "Enum": Any("Enum"),
         "game": type("Game", (), {"get": lambda s, k: lambda n: service})(),
         "Instance": Table(new=lambda c: Inst(c)),
         "Vector3": Table(new=lambda *a: V3(*(a or (0, 0, 0))), one=V3(1, 1, 1), zero=V3(0, 0, 0), xAxis=V3(1, 0, 0), yAxis=V3(0, 1, 0), zAxis=V3(0, 0, 1)),
         "Vector2": Table(new=lambda *a: V2(*a)),
         "Color3": Table(new=lambda *a: Table(zip("RGB", a or (0, 0, 0))), fromRGB=lambda *a: Table(zip("RGB", (x / 255 for x in a)))),
         "CFrame": Table(new=cf_new, lookAt=look_at, fromAxisAngle=turn_about, fromMatrix=lambda p, x, y, z=None: CF(np.stack([x.v, y.v, z.v if z else np.cross(x.v, y.v)], 1), p.v), identity=CF(), Angles=lambda x, y, z: CF(axis(0, x) @ axis(1, y) @ axis(2, z))),
         "math": Table({n: getattr(math, n) for n in "sin cos tan asin acos atan2 floor ceil sqrt exp log pi atan".split()}, huge=math.inf, rad=math.radians, deg=math.degrees,
                       abs=abs, min=min, max=max, clamp=lambda v, a, b: max(a, min(b, v)), sign=lambda v: (v > 0) - (v < 0)),
         "table": Table(insert=lambda t, v: t.__setitem__(sum(1 for _ in t.seq()) + 1, v), clone=lambda t: Table(t), freeze=lambda t: t),
         "string": Table(find=luafind, match=luamatch, sub=lambda s, a, b=None: s[a - 1:b]),
         "type": lambda v: "nil" if v is None else "boolean" if isinstance(v, bool) else "number" if isinstance(v, (int, float)) else "string" if isinstance(v, str) else "table" if isinstance(v, dict) else "userdata",
         "setmetatable": lambda t, m: t, "tostring": lambda v: str(v), "assert": lambda v, m=None: v if truth(v) else (_ for _ in ()).throw(RuntimeError(m))}
    return require, service
