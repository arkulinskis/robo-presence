"""Stopping robots from anywhere on the website (New Dawn, 2026-12-26).

STOP in the cockpit goes straight to the robot (WebRTC). This is the other way round, for whoever isn't in the cockpit:
the owner on any page, a teacher with eight robots. It goes through the server:

  1. robots.hold = {"on": true, by, at} and every open drive of that robot ends;
  2. the robot learns it on its next check-in (every second while someone is connected): it drops its pilots, which stops
     the wheels. That works with robot code of any age, because "ended" sessions were always obeyed. Robot code 1.1.0
     also stops at once on "hold" and refuses to drive until the stop is released;
  3. nobody can connect again until the owner releases it.

If the robot has no internet, this stop can't reach it. Then its own watchdog counts: no command for half a second =
wheels off, and class robots (hold.leash) also stop when they haven't reached the website for LEASH_S seconds.
None of this replaces a power switch on the robot.
"""
import anvil.server
import anvil.tables as tables
from anvil.tables import app_tables

from . import common as C

LEASH_S = 12
OPEN = ("waiting", "delivered", "answered")


def _hold(r):
    v = C.col(r, "hold", {})
    return v if isinstance(v, dict) else {}


def held(r):
    return bool(_hold(r).get("on"))


def leash(r):
    return LEASH_S if _hold(r).get("leash") else 0


def set_leash(r, on):
    return C.set_col(r, "hold", dict(_hold(r), leash=bool(on)))


def message(r):
    """Why nobody can drive right now, or None."""
    if r is None or r["is_demo"] or not held(r):
        return None
    return "%s was stopped by its owner. It can be driven again once they release the stop." % (r["name"] or "The robot")


def end_all(r):
    n = 0
    for state in OPEN:
        for s in app_tables.sessions.search(robot=r, state=state):
            s["state"] = "ended"
            n += 1
    return n


def stop(r, by):
    """Hold one robot (its owner or teacher). Even without the hold column its drives end."""
    from . import Robots
    if held(r):
        end_all(r)
        return
    C.set_col(r, "hold", dict(_hold(r), on=True, by=C.text(by, 40), at=C.iso(C.now())))
    n = end_all(r)
    Robots.add_event(r, "stop", "Stopped from the website by %s%s." % (by, " (%d connected)" % n if n else ""))


def release(r):
    from . import Robots
    if held(r):
        C.set_col(r, "hold", dict(_hold(r), on=False))
        Robots.add_event(r, "info", "The stop was released.")


def _mine_and_shared(me):
    mine = list(app_tables.robots.search(owner=me, is_demo=False))
    shared = [s["robot"] for s in app_tables.shares.search(user=me) if s["robot"] is not None and not s["robot"]["is_demo"]]
    return mine, shared


@anvil.server.callable(require_user=True)
def robots_live():
    """The stop bar on every page: which of my robots (or robots shared with me) someone is driving, or are held."""
    from . import Robots
    me = C.require_user()
    mine, shared = _mine_and_shared(me)
    out, online = [], False
    for r, own in [(r, True) for r in mine] + [(r, False) for r in shared]:
        on = Robots.is_online(r)
        online = online or on
        tel = r["telemetry"] or {}
        live = int(tel.get("_live") or 0) if on else 0
        if live or (own and held(r)):
            out.append({"id": r.get_id(), "name": r["name"], "mine": own, "live": live, "moving": bool(tel.get("_moving")) and on,
                        "held": held(r)})
    return C.ok(robots=out, online=online, any=bool(mine or shared))


@anvil.server.callable(require_user=True)
@tables.in_transaction
def robots_stop(robot_ids=None):
    """One button: every robot of mine stops and stays stopped; a robot shared with me loses its connected pilots
    (viewers may press STOP in the cockpit too). robot_ids: only these; None = all."""
    me = C.require_user()
    want = set(robot_ids) if isinstance(robot_ids, list) else None
    mine, shared = _mine_and_shared(me)
    n = 0
    for r in mine:
        if want is None or r.get_id() in want:
            stop(r, C.name_of(me))
            n += 1
    for r in shared:
        if want is None or r.get_id() in want:
            n += 1 if end_all(r) else 0
    return C.ok(stopped=n)


@anvil.server.callable(require_user=True)
@tables.in_transaction
def robots_release(robot_ids=None):
    me = C.require_user()
    want = set(robot_ids) if isinstance(robot_ids, list) else None
    n = 0
    for r in app_tables.robots.search(owner=me, is_demo=False):
        if held(r) and (want is None or r.get_id() in want):
            release(r)
            n += 1
    return C.ok(released=n)
