#!/usr/bin/env python3
"""Checks bsl against the original sl, frame by frame.

usage: tests/frames.py path/to/bsl path/to/sl.c

Builds sl.c against a stand-in curses that dumps every frame, then replays bsl's bytes through a
strict little terminal. Every frame of sl must show up on it, in order.
"""
from concurrent.futures import ProcessPoolExecutor
import fcntl, os, pty, re, struct, subprocess, sys, tempfile, termios

FAKE = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define ERR (-1)
#define OK 0
#define TRUE 1
#define FALSE 0
static int LINES, COLS; static char *G; static void *stdscr;
static void initscr(void) { LINES = atoi(getenv("L")); COLS = atoi(getenv("C"));
    G = malloc(LINES * COLS); memset(G, ' ', LINES * COLS); }
static int mvaddch(int y, int x, char c) {
    if (y < 0 || x < 0 || y >= LINES || x >= COLS) return ERR;
    G[y * COLS + x] = c; return y == LINES - 1 && x == COLS - 1 ? ERR : OK; }
#define refresh() fwrite(G, 1, LINES * COLS, stdout)
#define noecho()
#define curs_set(a)
#define nodelay(a, b) (void)stdscr
#define leaveok(a, b)
#define scrollok(a, b)
#define getch()
#define mvcur(a, b, c, d)
#define endwin()
"""
SIZES = [(24, 80), (50, 200), (8, 30), (1, 1), (3, 5), (12, 31), (13, 32), (14, 33), (40, 64), (30, 97), (70, 300)]
ENTER, LEAVE = b"\x1b[?1049h\x1b[?25l\x1b[H\x1b[2J", b"\x1b[?25h\x1b[?1049l"
TOKEN = re.compile(rb"\x1b\[(\d*)(?:;(\d+))?([CHP])|\r+\n|[ -~]")


def run(bsl, rows, cols, flags):
    m, s = pty.openpty()
    fcntl.ioctl(s, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    p = subprocess.Popen([bsl, "-w" + flags], stdin=s, stdout=s, stderr=s)
    os.close(s)
    out = b""
    while True:
        try: b = os.read(m, 65536)
        except OSError: break
        if not b: break
        out += b
    os.close(m)
    assert p.wait() == 0, "exit status"
    return out


def check(ref, bsl, rows, cols, flags):
    want = subprocess.run([ref, "-" + flags], env={"L": str(rows), "C": str(cols)}, stdout=subprocess.PIPE, check=True).stdout
    size = rows * cols
    frames = [want[i:i + size] for i in range(0, len(want), size)]
    out = run(bsl, rows, cols, flags)
    assert out.startswith(ENTER) and out.endswith(LEAVE), "enter/leave"
    out = out[len(ENTER):-len(LEAVE)]
    grid, y, x, k, at = bytearray(b" " * size), 0, 0, 0, 0
    while k < len(frames) and grid == frames[k]: k += 1
    while at < len(out):
        t = TOKEN.match(out, at)
        assert t, f"unknown bytes {out[at:at + 20]!r}"
        at, tok = t.end(), t[0]
        if t[3] == b"H":
            y, x = int(t[1]) - 1, int(t[2]) - 1
            assert y < rows and x < cols
        elif t[3] == b"C":
            x += int(t[1]); assert x < cols
        elif t[3] == b"P":
            assert x < cols
            i = y * cols
            grid[i + x:i + cols] = grid[i + x + 1:i + cols] + b" "
        elif tok[-1:] == b"\n":
            y, x = y + 1, 0; assert y < rows
        else:
            assert x < cols, "wrapped"
            grid[y * cols + x] = tok[0]; x += 1
        while k < len(frames) and grid == frames[k]: k += 1
    assert k == len(frames), f"only {k} of {len(frames)} frames matched"
    return len(frames)


def main():
    bsl, source = map(os.path.abspath, sys.argv[1:3])
    with tempfile.TemporaryDirectory() as d:
        open(d + "/curses.h", "w").write(FAKE)
        text = open(source).read().replace("usleep(40000);", "")
        open(d + "/sl.c", "w").write(text)
        ref = d + "/ref"
        subprocess.run(["cc", "-O1", "-w", "-I" + d, "-I" + os.path.dirname(source), "-o", ref, d + "/sl.c"], check=True)
        jobs = [(ref, bsl, rows, cols, engine + extra)
                for rows, cols in SIZES for engine in ("", "l", "c", "lc") for extra in ("", "a", "F", "aF")]
        with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
            results = list(pool.map(attempt, jobs))
    bad = [r for r in results if isinstance(r, str)]
    print("\n".join(bad) or f"ok: {sum(results)} frames identical over {len(jobs)} shows")
    sys.exit(bool(bad))


def attempt(job):
    try: return check(*job)
    except AssertionError as e: return f"FAIL {job[2]}x{job[3]} -{job[4]}: {e}"


if __name__ == "__main__":
    main()
