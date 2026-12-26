"""The Class pack (New Dawn, 2026-12-26): a teacher's classes, teams without accounts, the fleet page, lessons and marks.

A team joins with the class code and a made-up team name. It gets a secret that stays in that browser; there is no account, no
email, no name of a child and no picture. Everything a team can do ends the moment the teacher ends the class or removes the team.

  classes      owner (the teacher), code, state "open" | "ended", stop (the teacher pressed Stop all), lesson (1 to 4)
  class_teams  klass, name, secret_hash, progress {"1": [task ids]}, program (text), robot (one of the teacher's), marks

Driving: team_drive makes a guest pass for the team's robot (2 h). So the robot sees an ordinary guest, whatever its version.
Free: one open class with two teams and lesson 1. The Class pack: twelve teams, five open classes, all lessons, marking sheet.
"""
import datetime as dt

import anvil.server
import anvil.tables as tables
from anvil.tables import app_tables

from . import common as C
from . import HouseRules, LessonData, Lifetime, Programs, Robots, Stops

FREE_TEAMS, PACK_TEAMS = 2, 12
FREE_CLASSES, PACK_CLASSES = 1, 5
DRIVE_HOURS = 2
SEEN_S = 30
GONE = "This class has ended, or your team was removed. Ask your teacher."


def _tables():
    a, b = C.table("classes"), C.table("class_teams")
    return (a, b) if a is not None and b is not None else (None, None)


def _pack(user):
    return bool(Lifetime.unlocked(user))


def _teams(k):
    return [t for t in _tables()[1].search(tables.order_by("joined"), klass=k) if not t["removed"]]


def _age(when):
    if when is None:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=dt.timezone.utc)
    return max(0, round((C.now() - when).total_seconds()))


def _progress(t):
    p = t["progress"]
    return p if isinstance(p, dict) else {}


def _robot_info(r):
    if r is None:
        return None
    tel, on = r["telemetry"] or {}, Robots.is_online(r)
    return {"id": r.get_id(), "name": r["name"], "color": r["color"] or "orange", "online": on, "held": Stops.held(r),
            "live": int(tel.get("_live") or 0) if on else 0, "moving": bool(tel.get("_moving")) and on}


def _class_view(k, me):
    pack = _pack(me)
    teams = []
    for t in _teams(k):
        age = _age(t["last_seen"])
        teams.append({"id": t.get_id(), "name": t["name"], "here": age is not None and age < SEEN_S, "progress": _progress(t),
                      "robot": _robot_info(t["robot"]), "program": t["program"] or "", "marks": (t["marks"] or {}) if pack else {}})
    robots = [_robot_info(r) for r in app_tables.robots.search(tables.order_by("created"), owner=me, is_demo=False)]
    return {"id": k.get_id(), "name": k["name"], "code": k["code"], "state": k["state"], "stop": bool(k["stop"]), "lesson": int(k["lesson"] or 1),
            "created": C.iso(k["created"]), "ended": C.iso(k["ended_at"]), "teams": teams, "robots": robots,
            "max_teams": PACK_TEAMS if pack else FREE_TEAMS, "pack": pack}


def _mine(class_id):
    """(me, class row or None). Only the teacher who made it, never an admin or another teacher."""
    me = C.require_user()
    t = _tables()[0]
    k = None if t is None else C.row_by_id(t, class_id)
    return me, (k if k is not None and k["owner"] == me else None)


NOT_YOURS = "That class isn't yours, or it was deleted."


@anvil.server.callable
def lessons_list():
    """Public: the four lessons. The full text of lesson 1 for everyone, of 2 to 4 for teachers with the Class pack."""
    me = C.me()
    pack = me is not None and _pack(me)
    return C.ok(lessons=[LessonData.public(x, x["free"] or pack) for x in LessonData.LESSONS], pack=pack,
                extras=[{"what": a, "n": b, "note": c} for a, b, c in LessonData.CLASS_EXTRAS],
                marks=[{"id": a, "title": b, "text": c} for a, b, c in LessonData.MARKS],
                limits={"free_teams": FREE_TEAMS, "pack_teams": PACK_TEAMS})


@anvil.server.callable(require_user=True)
def classes_list():
    me = C.require_user()
    t = _tables()[0]
    if t is None:
        return dict(C.fail(HouseRules.SCHEMA_MSG), schema=True)
    rows = list(t.search(tables.order_by("created", ascending=False), owner=me))
    pack = _pack(me)
    return C.ok(classes=[{"id": k.get_id(), "name": k["name"], "code": k["code"], "state": k["state"], "teams": len(_teams(k)),
                          "created": C.iso(k["created"])} for k in rows], pack=pack, max=PACK_CLASSES if pack else FREE_CLASSES)


@anvil.server.callable(require_user=True)
@tables.in_transaction
def class_create(name):
    me = C.require_user()
    t = _tables()[0]
    if t is None:
        return C.fail(HouseRules.SCHEMA_MSG)
    name = C.text(name, 40)
    if len(name) < 2:
        return C.fail("Give the class a name, like Robotics 7B.")
    pack = _pack(me)
    if len(t.search(owner=me, state="open")) >= (PACK_CLASSES if pack else FREE_CLASSES):
        return dict(C.fail("You have %d open classes. End one first." % PACK_CLASSES if pack else
                           "One open class is free. End it first, or get the Class pack for five at a time."), need_pack=not pack)
    if C.rate_limited("class_create", 20, 3600):
        return C.fail("That's a lot of classes in one hour. Try again later.")
    code = Robots.new_code()[:6]
    while t.get(code=code) is not None:
        code = Robots.new_code()[:6]
    k = t.add_row(owner=me, name=name, code=code, state="open", created=C.now(), stop=False, lesson=1, settings={})
    return C.ok(klass=_class_view(k, me))


@anvil.server.callable(require_user=True)
def class_get(class_id):
    me, k = _mine(class_id)
    return C.fail(NOT_YOURS) if k is None else C.ok(klass=_class_view(k, me))


@anvil.server.callable(require_user=True)
@tables.in_transaction
def class_lesson(class_id, n):
    me, k = _mine(class_id)
    if k is None:
        return C.fail(NOT_YOURS)
    x = LessonData.lesson(n)
    if x is None:
        return C.fail("There are four lessons.")
    if not x["free"] and not _pack(me):
        return dict(C.fail("Lessons 2 to 4 are part of the Class pack."), need_pack=True)
    k["lesson"] = x["n"]
    return C.ok(klass=_class_view(k, me))


@anvil.server.callable(require_user=True)
@tables.in_transaction
def class_stop(class_id, on):
    """Stop all: every team's simulator, every robot of this teacher. It stays stopped until the teacher releases it."""
    me, k = _mine(class_id)
    if k is None:
        return C.fail(NOT_YOURS)
    k["stop"] = bool(on)
    for r in app_tables.robots.search(owner=me, is_demo=False):
        if on:
            Stops.stop(r, C.name_of(me))
        else:
            Stops.release(r)
    return C.ok(klass=_class_view(k, me))


def _cut(t):
    """Take a team off its robot: the pass runs out and its drives end now."""
    p = t["guest_pass"]
    if p is not None:
        p["expires"] = C.now() - dt.timedelta(seconds=1)
        for state in Stops.OPEN:
            for s in app_tables.sessions.search(guest_pass=p, state=state):
                s["state"] = "ended"
    t["guest_pass"] = None


def _unassign(t):
    r = t["robot"]
    _cut(t)
    t["robot"] = None
    if r is not None and not any(x["robot"] == r for x in _tables()[1].search(robot=r) if not x["removed"]):
        Stops.set_leash(r, False)


@anvil.server.callable(require_user=True)
@tables.in_transaction
def class_end(class_id):
    """The end of the lesson or the year: codes, passes and drives stop working at once. The marks stay for the teacher."""
    me, k = _mine(class_id)
    if k is None:
        return C.fail(NOT_YOURS)
    for t in _teams(k):
        _unassign(t)
        t["secret_hash"] = None
    k.update(state="ended", ended_at=C.now(), stop=False)
    return C.ok(klass=_class_view(k, me))


@anvil.server.callable(require_user=True)
@tables.in_transaction
def class_delete(class_id):
    me, k = _mine(class_id)
    if k is None:
        return C.fail(NOT_YOURS)
    for t in list(_tables()[1].search(klass=k)):
        _unassign(t)
        t.delete()
    k.delete()
    return C.ok()


def _team_of(class_id, team_id):
    me, k = _mine(class_id)
    if k is None:
        return me, None, None
    t = C.row_by_id(_tables()[1], team_id)
    return me, k, (t if t is not None and t["klass"] == k and not t["removed"] else None)


@anvil.server.callable(require_user=True)
@tables.in_transaction
def team_assign(class_id, team_id, robot_id):
    """Give a team one of the teacher's own robots (None takes it away). Class robots also stop when they lose the website."""
    me, k, t = _team_of(class_id, team_id)
    if k is None or t is None:
        return C.fail(NOT_YOURS)
    r = None
    if robot_id:
        r = Robots.get_robot_row(robot_id)
        if r is None or r["is_demo"] or r["owner"] != me:
            return C.fail("You can only hand out robots from your own garage.")
    if k["state"] != "open":
        return C.fail("This class has ended.")
    _unassign(t)
    if r is not None:
        t["robot"] = r
        Stops.set_leash(r, True)
    return C.ok(klass=_class_view(k, me))


@anvil.server.callable(require_user=True)
@tables.in_transaction
def team_remove(class_id, team_id):
    me, k, t = _team_of(class_id, team_id)
    if k is None or t is None:
        return C.fail(NOT_YOURS)
    _unassign(t)
    t.update(removed=True, secret_hash=None)
    return C.ok(klass=_class_view(k, me))


@anvil.server.callable(require_user=True)
@tables.in_transaction
def team_mark(class_id, team_id, marks):
    me, k, t = _team_of(class_id, team_id)
    if k is None or t is None:
        return C.fail(NOT_YOURS)
    if not _pack(me):
        return dict(C.fail("The marking sheet is part of the Class pack."), need_pack=True)
    marks = marks if isinstance(marks, dict) else {}
    out = dict(t["marks"] or {})
    for m, _title, _text in LessonData.MARKS:
        v = marks.get(m)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 4:
            out[m] = int(v)
        elif m in marks and v is None:
            out.pop(m, None)
    if "note" in marks:
        out["note"] = C.text(marks.get("note"), 300)
    t["marks"] = out
    return C.ok(klass=_class_view(k, me))


# ------------------------------------------------------------------------------------------- what a team can do (no account)
def _team(token):
    """(team row, class row) for a team's secret, or (None, None) once the teacher ended the class or removed the team."""
    tt = _tables()[1]
    if tt is None or not isinstance(token, str) or not 16 <= len(token) <= 64:
        return None, None
    t = tt.get(secret_hash=Robots.hash_token(token))
    if t is None or t["removed"] or t["klass"] is None or t["klass"]["state"] != "open":
        return None, None
    return t, t["klass"]


def _team_view(t, k):
    x = LessonData.lesson(int(k["lesson"] or 1)) or LessonData.LESSONS[0]
    full = x["free"] or _pack(k["owner"])
    les = LessonData.public(x, full)
    for key in ("plan", "check", "needs"):  # the teacher's notes stay with the teacher
        les.pop(key, None)
    r = _robot_info(t["robot"])
    if r is not None:
        r.pop("id")
    return {"team": t["name"], "class_name": k["name"], "stop": bool(k["stop"]), "lesson": les, "progress": _progress(t),
            "program": t["program"] or "", "robot": r}


@anvil.server.callable
def join_info(code):
    """Public: what a join link opens."""
    t = _tables()[0]
    if C.rate_limited("join_info", 60, 600):
        return C.fail("Too many tries. Wait a few minutes.")
    k = None if t is None else t.get(code=Robots.norm_code(code)[:6])
    if k is None or k["state"] != "open":
        return C.fail("No open class has this code. Check it with your teacher.")
    return C.ok(name=k["name"], code=k["code"])


@anvil.server.callable
@tables.in_transaction
def team_join(code, name):
    tc, tt = _tables()
    if tc is None or tt is None:
        return C.fail(HouseRules.SCHEMA_MSG)
    if C.rate_limited("team_join", 20, 600):
        return C.fail("Too many tries. Wait a few minutes.")
    k = tc.get(code=Robots.norm_code(code)[:6])
    if k is None or k["state"] != "open":
        return C.fail("No open class has this code. Check it with your teacher.")
    clean, why = C.team_name(name)
    if clean is None:
        return C.fail(why)
    teams = _teams(k)
    if any(t["name"].lower() == clean.lower() for t in teams):
        return C.fail("Another team already has that name. Choose a different one, or ask your teacher to remove the old team.")
    top = PACK_TEAMS if _pack(k["owner"]) else FREE_TEAMS
    if len(teams) >= top:
        return C.fail("This class is full (%d teams). Ask your teacher." % top)
    token = Robots.new_token(24)
    t = tt.add_row(klass=k, name=clean, secret_hash=Robots.hash_token(token), joined=C.now(), last_seen=C.now(), progress={}, program="",
                   removed=False, marks={})
    return C.ok(token=token, view=_team_view(t, k))


@anvil.server.callable
def team_get(token):
    """The team page asks every few seconds: the lesson, the stop, its robot."""
    t, k = _team(token)
    if t is None:
        return dict(C.fail(GONE), gone=True)
    age = _age(t["last_seen"])
    if age is None or age > 10:
        t["last_seen"] = C.now()
    return C.ok(view=_team_view(t, k))


@anvil.server.callable
@tables.in_transaction
def team_task(token, task_id, done):
    t, k = _team(token)
    if t is None:
        return dict(C.fail(GONE), gone=True)
    n = str(int(k["lesson"] or 1))
    x = LessonData.lesson(int(n))
    if x is None or task_id not in [a for a, _b in x["tasks"]]:
        return C.fail("Your teacher moved on to another lesson.")
    p = dict(_progress(t))
    got = [a for a in p.get(n) or [] if a != task_id]
    p[n] = got + [task_id] if done else got
    t.update(progress=p, last_seen=C.now())
    return C.ok(view=_team_view(t, k))


@anvil.server.callable
@tables.in_transaction
def team_program(token, code):
    """The team hands in its program: the teacher sees the text."""
    t, k = _team(token)
    if t is None:
        return dict(C.fail(GONE), gone=True)
    t.update(program=Programs.clean_code(code), last_seen=C.now())
    return C.ok(view=_team_view(t, k))


@anvil.server.callable
@tables.in_transaction
def team_drive(token):
    """A fresh guest pass for the team's own robot; the old one stops working."""
    t, k = _team(token)
    if t is None or k is None:
        return dict(C.fail(GONE), gone=True)
    r = t["robot"]
    if r is None:
        return C.fail("Your teacher hasn't given your team a robot yet.")
    if k["stop"] or Stops.held(r):
        return C.fail("Your teacher pressed Stop all. Wait until it's released.")
    closed = HouseRules.blocked(r, "pilot")
    if closed:
        return C.fail(closed)
    if C.rate_limited("team_drive", 30, 3600):
        return C.fail("Too many tries. Wait a few minutes.")
    old = t["guest_pass"]
    _cut(t)
    if old is not None and not (old["uses"] or 0):
        old.delete()
    tok = Robots.new_token(18)
    t["guest_pass"] = app_tables.passes.add_row(robot=r, token_hash=Robots.hash_token(tok), label=t["name"], role="pilot", created=C.now(),
                                                expires=C.now() + dt.timedelta(hours=DRIVE_HOURS), uses=0, is_demo=False)
    return C.ok(pass_token=tok, robot=r["name"], calib=(C.col(r, "workshop", {}) or {}).get("calib"))
