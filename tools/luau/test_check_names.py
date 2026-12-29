"""Tests check_names.py on small Luau snippets. Run: python tools/luau/test_check_names.py"""
import sys

from check_names import Unreadable, check

# (Luau, names that must be reported)
CASES = [
    # use before declaration, the T-081 crash
    ("local function a() return b() end\nlocal function b() end\na()", ["b"]),
    ("local function b() end\nlocal function a() return b() end\na()", []),
    ("local b\nlocal function a() return b() end\nfunction b() end", []),
    ("local function f(n) return n > 0 and f(n - 1) end", []),
    ("local f = function() return f() end", ["f"]),
    ("local x = x", ["x"]),
    # scopes end
    ("do local x = 1 end print(x)", ["x"]),
    ("if true then local x = 1 else print(x) end", ["x"]),
    ("for i, v in pairs({}) do print(i, v) end print(i)", ["i"]),
    ("for i = 1, i do end", ["i"]),
    ("repeat local done = true until done", []),
    ("while true do local q = 1 break end return q", ["q"]),
    ("local function f(a, ...) return a, ... end return a", ["a"]),
    ("local t = {} function t:go(n) return self, n end function t.stop() return self end", ["self"]),
    # writes
    ("count = 1", ["count"]),
    ("count += 1", ["count"]),
    ("function go() end", ["go"]),
    ("function M.go() end", ["M"]),
    ("local a a, b = 1, 2", ["b"]),
    ("local t = {} t.x, t[k] = 1, 2", ["k"]),
    # places a name hides
    ("local s = `hp {hp} of {({n = {1}}).n[1]} \\{no}` print(s, `{`{deep}`}`)", ["hp", "deep"]),
    ("print({ key = 1, [idx] = val })", ["idx", "val"]),
    ("local v = if a then b elseif c then d else e", ["a", "b", "c", "d", "e"]),
    ("print 'x' require { thing }", ["thing"]),
    ("local o = {} o.size = o:fit(wide).tall", ["wide"]),
    ("print(1 + -two ^ 3 .. 'x', not #three, 1..four)", ["two", "three", "four"]),
    # not names: comments, strings, fields, types
    ("--[[ nope() ]] --[==[ ]] nope ]==] -- nope\nprint([[ nope ]], [=[ ]] ]=], 'no\\'pe', 0x1F, 1e-3, 1_000, .5)", []),
    ("type A<T, U... = ...any> = { read x: T, [string]: (n: number, ...any) -> (T?, U...) } & B.C | 'on' | nil", []),
    ("export type R = typeof(later.x) local later = {}", []),
    ("local function f<T>(a: T, ...: number): (T, number) return (a :: any) :: T, 1 end", []),
    ("local x: Map<string, Array<number>>= nil print(x)", []),
    ("local g: <T>(T) -> T, h: () -> () = nil, nil print(g, h)", []),
    ("local type = type local continue = 1 continue = 2 for _ = 1, 2 do continue end type(continue)", []),
    ("@native local function f() end return f", []),
]


def main():
    bad = 0
    for src, want in CASES:
        try:
            got = [h.split("'")[1] for h in check(src)]
        except Unreadable as e:
            got = str(e)
        if got != want:
            bad += 1
            print("FAIL %r\n  want %s\n  got  %s" % (src, want, got))
    for src in ("local x = = 1", "if a then", "print('open", "local s = `a {1`", "f() end", "x"):
        try:
            check(src)
        except Unreadable:
            continue
        bad += 1
        print("FAIL broken code was accepted: %r" % src)
    line = check("local a = `x\\\ny`\n--[[\n\n]]\nlocal b = [[\n]]\nnope()")[0]
    if not line.startswith("test:8:"):
        bad += 1
        print("FAIL wrong line: " + line)
    print("%d cases, %d failed" % (len(CASES) + 7, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
