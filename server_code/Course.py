"""The weekly course (New Dawn, 2026-12-26): one virtual maze per ISO week, the same for everybody.

The maze comes from a fixed rule: the week's name ("2026-W52") is the seed, nothing else. 5 by 4 squares of 60 cm = 3.0 by 2.4 m,
so it can be taped on a floor.

Times are worked out HERE: the browser sends the steering it recorded, thirty steps a second, and this file drives the same
robot through the same maze. A browser can't send a time, only a drive. A run also has to have taken as long as it claims.
The physics must stay the same as theme/assets/rp-world.js (tools/testing/test_world.py compares the two).
"""
import hashlib
import math
import datetime as dt

import anvil.server
import anvil.tables as tables

from . import common as C
from . import HouseRules, Robots

COLS, ROWS, CELL = 5, 4, 0.6
DT = 1 / 30
VMAX, WMAX = 0.35, 2.2        # m/s, rad/s
ACC, WACC = 1.0, 9.0          # m/s2, rad/s2
RADIUS = 0.1
BUMP_MS = 2000
MAX_STEPS = 30 * 180
KEEP = 20


def week_name(when=None):
    y, w, _d = (when or C.now()).isocalendar()
    return "%d-W%02d" % (y, w)


class _Rng:
    """A steady stream of numbers from a text (sha256 blocks), the same in every Python."""
    def __init__(self, seed):
        self.seed, self.n = seed, 0

    def below(self, k):
        self.n += 1
        h = hashlib.sha256(("addarobot-course:%s:%d" % (self.seed, self.n)).encode()).digest()
        return int.from_bytes(h[:6], "big") % k


def maze(week):
    """{"walls": [[x1, y1, x2, y2]...], "start", "goal", "w", "h"} in metres. Every square can be reached, with three extra openings."""
    rng = _Rng(week)
    open_ = set()
    seen, stack = {(0, 0)}, [(0, 0)]
    while stack:
        x, y = stack[-1]
        near = [(x + a, y + b) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)) if 0 <= x + a < COLS and 0 <= y + b < ROWS and (x + a, y + b) not in seen]
        if not near:
            stack.pop()
            continue
        nxt = near[rng.below(len(near))]
        open_.add(tuple(sorted([(x, y), nxt])))
        seen.add(nxt)
        stack.append(nxt)
    shut = sorted(e for e in [((x, y), (x + 1, y)) for x in range(COLS - 1) for y in range(ROWS)] +
                  [((x, y), (x, y + 1)) for x in range(COLS) for y in range(ROWS - 1)] if e not in open_)
    for _ in range(3):
        open_.add(shut.pop(rng.below(len(shut))))
    w, h = COLS * CELL, ROWS * CELL
    walls = [[0, 0, w, 0], [w, 0, w, h], [0, h, w, h], [0, 0, 0, h]]
    for x in range(1, COLS):       # upright walls, joined when they continue
        y = 0
        while y < ROWS:
            y0 = y
            while y < ROWS and ((x - 1, y), (x, y)) not in open_:
                y += 1
            if y > y0:
                walls.append([x * CELL, y0 * CELL, x * CELL, y * CELL])
            y += 1
    for y in range(1, ROWS):
        x = 0
        while x < COLS:
            x0 = x
            while x < COLS and ((x, y - 1), (x, y)) not in open_:
                x += 1
            if x > x0:
                walls.append([x0 * CELL, y * CELL, x * CELL, y * CELL])
            x += 1
    walls = [[round(v, 3) for v in a] for a in walls]
    right = ((0, 0), (1, 0)) in open_
    return {"w": round(w, 3), "h": round(h, 3), "walls": walls, "start": [CELL / 2, CELL / 2, 0 if right else math.pi / 2],
            "goal": [round(w - CELL / 2, 3), round(h - CELL / 2, 3), 0.2]}


def _r6(v):
    return math.floor(v * 1e6 + 0.5) / 1e6


def _toward(v, target, step):
    return min(target, v + step) if v < target else max(target, v - step)


def step(s, turn, fwd, walls):
    """One thirtieth of a second. s = [x, y, heading, speed, turning speed, touching, bumps]. Same as RP.World.step."""
    s[3] = _toward(s[3], fwd * VMAX, ACC * DT)
    s[4] = _toward(s[4], turn * WMAX, WACC * DT)
    s[2] = _r6(s[2] + s[4] * DT)
    x, y = s[0] + math.cos(s[2]) * s[3] * DT, s[1] + math.sin(s[2]) * s[3] * DT
    hit = False
    for _ in range(2):
        for x1, y1, x2, y2 in walls:
            px, py = min(max(x, x1), x2), min(max(y, y1), y2)
            dx, dy = x - px, y - py
            d2 = dx * dx + dy * dy
            if d2 < RADIUS * RADIUS:
                d = math.sqrt(d2)
                if d < 1e-6:
                    x, y = s[0], s[1]
                else:
                    x, y = px + dx / d * RADIUS, py + dy / d * RADIUS
                hit = True
    s[0], s[1] = _r6(x), _r6(y)
    if hit:
        if s[5] <= 0 and abs(s[3]) > 0.05:
            s[6] += 1
        s[5] = 15
        s[3] = s[3] * 0.8
    else:
        s[5] -= 1
    return s


def drive(m, log):
    """(milliseconds with bumps, bumps, steps) or None when the drive doesn't reach the goal. log = [[steps, turn, forward]...],
    turn and forward from -20 to 20."""
    s = [m["start"][0], m["start"][1], m["start"][2], 0.0, 0.0, 0, 0]
    gx, gy, gr = m["goal"]
    n = 0
    for part in log:
        k, turn, fwd = part
        for _ in range(k):
            step(s, turn / 20, fwd / 20, m["walls"])
            n += 1
            if (s[0] - gx) ** 2 + (s[1] - gy) ** 2 < gr * gr:
                return round(n * DT * 1000) + s[6] * BUMP_MS, s[6], n
    return None


def _clean_log(raw):
    if not isinstance(raw, list) or not 1 <= len(raw) <= 4000:
        return None
    out, total = [], 0
    for p in raw:
        if not isinstance(p, (list, tuple)) or len(p) != 3:
            return None
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or v != int(v) for v in p):
            return None
        k, a, b = (int(v) for v in p)
        if not (1 <= k <= MAX_STEPS and -20 <= a <= 20 and -20 <= b <= 20):
            return None
        total += k
        out.append([k, a, b])
    return out if total <= MAX_STEPS else None


def _board(week, who=None):
    t = C.table("course_runs")
    rows = [] if t is None else [r for r in t.search(tables.order_by("ms"), week=week) if not r["hidden"]]
    return [{"place": i + 1, "name": r["name"], "ms": round(r["ms"]), "bumps": int(r["bumps"] or 0), "how": r["how"],
             "me": bool(who) and r["who"] == who} for i, r in enumerate(rows[:KEEP])]


@anvil.server.callable
def course_get(who=None):
    """Public: this week's course, its times, and the last three weeks to practise on."""
    now = C.now()
    week = week_name(now)
    ends = (now + dt.timedelta(days=8 - now.isocalendar()[2])).replace(hour=0, minute=0, second=0, microsecond=0)
    old = [week_name(now - dt.timedelta(days=7 * i)) for i in (1, 2, 3)]
    return C.ok(week=week, ends=C.iso(ends), maze=maze(week), board=_board(week, Robots.hash_token(who) if isinstance(who, str) else None),
                old=[{"week": w, "maze": maze(w), "board": _board(w)[:3]} for w in old], cell=CELL, bump_ms=BUMP_MS)


@anvil.server.callable
def course_start():
    """The clock starts on the server too: a run can't be handed in sooner than it lasted."""
    if C.rate_limited("course_start", 200, 3600):
        return C.fail("That's a lot of runs in one hour. Take a break.")
    ticket = Robots.new_token(8)
    old = anvil.server.session.get("course_tickets") or {}
    keep = dict(sorted(old.items(), key=lambda kv: kv[1])[-4:])
    keep[ticket] = C.iso(C.now())
    getattr(anvil.server, "session")["course_tickets"] = keep
    return C.ok(ticket=ticket, week=week_name())


@anvil.server.callable
@tables.in_transaction
def course_finish(ticket, name, log, how="hand", who=None):
    """Replay the drive, keep the best time of this name. `who` is a secret of this browser: it owns the name for the week."""
    t = C.table("course_runs")
    if t is None:
        return C.fail(HouseRules.SCHEMA_MSG)
    started = (anvil.server.session.get("course_tickets") or {}).get(ticket) if isinstance(ticket, str) else None
    if not started:
        return C.fail("This run wasn't started here, or the page was open too long. Drive it again.")
    clean, why = C.team_name(name)
    if clean is None:
        return C.fail(why)
    log = _clean_log(log)
    if log is None:
        return C.fail("This run can't be read. Drive it again (three minutes at most).")
    if C.rate_limited("course_finish", 60, 3600):
        return C.fail("That's a lot of runs in one hour. Take a break.")
    begun = dt.datetime.fromisoformat(started)
    week = week_name(begun)
    got = drive(maze(week), log)
    if got is None:
        return C.fail("The drive didn't reach the finish on the server's course. Reload the page and try again.")
    ms, bumps, n = got
    if (C.now() - begun).total_seconds() < n * DT * 0.9 - 0.5:
        return C.fail("This run was handed in faster than it was driven.")
    left = dict(anvil.server.session.get("course_tickets") or {})
    left.pop(ticket, None)
    getattr(anvil.server, "session")["course_tickets"] = left
    who = Robots.hash_token(who) if isinstance(who, str) and 12 <= len(who) <= 64 else None
    if who is None:
        return C.fail("This browser can't keep its team. Reload the page.")
    row = next((r for r in t.search(week=week) if (r["name"] or "").lower() == clean.lower()), None)
    if row is not None and row["who"] != who:
        return C.fail("Another team has that name this week. Choose a different one.")
    if row is not None and row["hidden"]:
        return C.fail("Please choose another team name.")
    how = "code" if how == "code" else "hand"
    better = row is None or ms < row["ms"]
    if row is None:
        t.add_row(week=week, name=clean, who=who, user=C.me(), ms=ms, how=how, bumps=bumps, at=C.now(), hidden=False)
    elif better:
        row.update(ms=ms, how=how, bumps=bumps, at=C.now())
    return C.ok(ms=ms, bumps=bumps, best=better, board=_board(week, who))


@anvil.server.callable(require_user=True)
def course_admin(week=None):
    C.require_admin()
    t = C.table("course_runs")
    rows = [] if t is None else list(t.search(tables.order_by("ms"), week=week or week_name()))[:100]
    return C.ok(week=week or week_name(), runs=[{"id": r.get_id(), "name": r["name"], "ms": round(r["ms"]), "how": r["how"], "hidden": bool(r["hidden"])} for r in rows])


@anvil.server.callable(require_user=True)
def course_hide(run_id, hide):
    C.require_admin()
    t = C.table("course_runs")
    r = None if t is None else C.row_by_id(t, run_id)
    if r is None:
        return C.fail("That run is gone.")
    r["hidden"] = bool(hide)
    return C.ok()
