"""The robot page's Workshop tab (New Dawn, 2026-12-26): wiring ticks, what the software can tell about the wiring, the test
log with photos, calibration, patrol routes, and the public "tested" mark of the reference build.

  robots.workshop = {"wired": [step ids], "calib": {"cm_s", "deg_s"}, "routes": [{id, name, steps}],
                     "log": {"YYYY-MM-DD": {minutes, fault, fix, note, at}}, "sent": ISO or None}
  robot_photos    = one row per picture (log day or build sheet). Pictures lose their EXIF data here; other people see one
                    only after an admin has approved it.

"Tested" is never automatic: the owner writes seven different days, sends them in, and an admin reads them.
"""
import base64
import datetime as dt
import re
from urllib.parse import quote

import anvil
import anvil.server
import anvil.tables as tables
from anvil.tables import app_tables

from . import common as C
from . import Handbook, HouseRules, Parts, Robots, Stops

DAYS_NEEDED = 7
MAX_ROUTES = 5
MAX_STEPS = 30
MAX_PHOTOS = 20
MAX_PHOTO_BYTES = 400000
DAY_RE = re.compile(r"^20\d\d-\d\d-\d\d$")
STEP_LIMITS = {"forward": (5, 300), "back": (5, 100), "left": (5, 360), "right": (5, 360), "wait": (1, 60), "look": (-80, 80),
               "snapshot": (0, 0)}


def _ws(r):
    v = C.col(r, "workshop", {})
    return v if isinstance(v, dict) else {}


def _save(r, **changes):
    return C.set_col(r, "workshop", dict(_ws(r), **changes))


def _num(v, lo, hi):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return max(lo, min(hi, f)) if f == f else None


# ------------------------------------------------------------------------------------------- wiring
def steps(r):
    cfg = r["config"] or {}
    if cfg.get("board") == "browser":
        return []
    out = [{"id": a, "title": b, "text": c, "group": "Power"} for a, b, c in Handbook.POWER]
    for w in Handbook.pin_rows(cfg):
        out.append({"id": w["id"], "title": "%s: %s" % (w["label"], w["wire"]), "text": "to " + w["to"], "group": w["label"]})
    return out


def checks(r):
    """What the software can really tell, each with a state: ok | bad | wait | cant."""
    cfg = r["config"] or {}
    parts = cfg.get("parts") or []
    out = []
    problems = Parts.clean(cfg)[1] if cfg else ["No parts yet."]
    out.append({"state": "bad" if problems else "ok", "text": problems[0] if problems else "No pin is used twice, and every part has its pins."})
    for n in Parts.pin_warnings(cfg)[:3]:
        out.append({"state": "bad", "text": n if isinstance(n, str) else str(n)})
    online = Robots.is_online(r)
    if not r["last_seen"]:
        out.append({"state": "wait", "text": "The robot hasn't called in yet. After the install command, this line knows more."})
    elif not online:
        out.append({"state": "wait", "text": "The robot is offline, so the lines below are from its last visit."})
    else:
        out.append({"state": "ok", "text": "The robot is online: power, memory card, Wi-Fi and pairing work."})
    m = r["manifest"] if isinstance(r["manifest"], dict) else None
    tel = r["telemetry"] or {}
    if m:
        have = {c.get("id") for c in (m.get("controls") or []) + (m.get("sensors") or [])}
        missing = [p["label"] for p in parts if p["id"] not in have]
        if missing:
            out.append({"state": "bad", "text": "The robot couldn't start: %s. Look in its Log tab for the reason." % ", ".join(missing[:4])})
        else:
            out.append({"state": "ok", "text": "Every part's program started on the robot."})
        for p in parts:
            if p["type"] == "distance":
                v = tel.get(p["id"])
                good = isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0
                out.append({"state": "ok" if good else "bad", "text": "%s reads %d cm. Hold a hand in front of it: the number must follow." % (p["label"], v)
                            if good else "%s sends no number: check trigger, echo and the two resistors." % p["label"]})
            if p["type"] == "gauge" and p.get("unit") == "V" and isinstance(tel.get(p["id"]), (int, float)):
                out.append({"state": "ok", "text": "%s reads %.1f V. Compare it once with a meter." % (p["label"], tel[p["id"]])})
    out.append({"state": "cant", "text": "Whether a motor or servo wire sits in the right hole. The Pi sends a signal and hears nothing back: "
                                         "put the robot on a mug and press each arrow."})
    out.append({"state": "cant", "text": "Whether the fuse, the switch and the resistors are there. Look, and measure before you power up."})
    return out


def _routes(r):
    v = _ws(r).get("routes")
    return v if isinstance(v, list) else []


def _photos(r, kind=None):
    t = C.table("robot_photos")
    if t is None:
        return []
    return [p for p in t.search(robot=r) if kind is None or p["kind"] == kind]


def _photo_info(p):
    return {"id": p.get_id(), "kind": p["kind"], "day": p["day"], "status": p["status"]}


def view(r):
    ws = _ws(r)
    log = ws.get("log") if isinstance(ws.get("log"), dict) else {}
    pics = _photos(r)
    tested = C.get_setting("reference_tested") or {}
    return {"steps": steps(r), "wired": ws.get("wired") or [], "checks": checks(r), "calib": ws.get("calib") or None,
            "routes": _routes(r), "sent": ws.get("sent"), "needed": DAYS_NEEDED,
            "tested": tested.get("robot") == r.get_id(),
            "log": [dict({k: v.get(k) for k in ("minutes", "fault", "fix", "note")}, day=d,
                         photos=[_photo_info(p) for p in pics if p["kind"] == "log" and p["day"] == d])
                    for d, v in sorted(log.items(), reverse=True)],
            "sheet_photos": [_photo_info(p) for p in pics if p["kind"] == "sheet"]}


def _owner(robot_id):
    return Robots.require_owner(robot_id)[1]


NOT_YOURS = "Only the robot's owner can open its workshop."


@anvil.server.callable(require_user=True)
def workshop_get(robot_id):
    r = _owner(robot_id)
    return C.fail(NOT_YOURS) if r is None else C.ok(workshop=view(r))


@anvil.server.callable(require_user=True)
@tables.in_transaction
def workshop_tick(robot_id, step_id, on):
    """Tick or untick one wiring step (one at a time, so two open tabs don't undo each other)."""
    r = _owner(robot_id)
    if r is None:
        return C.fail(NOT_YOURS)
    known = [s["id"] for s in steps(r)]
    if step_id not in known:
        return C.fail("That step isn't on this robot's list any more. Reload the page.")
    done = [s for s in (_ws(r).get("wired") or []) if s in known and s != step_id]
    if on:
        done.append(step_id)
    if not _save(r, wired=done):
        return C.fail(HouseRules.SCHEMA_MSG)
    return C.ok(wired=done)


# ------------------------------------------------------------------------------------------- calibration
@anvil.server.callable(require_user=True)
@tables.in_transaction
def calib_save(robot_id, cm_in_2s, deg_in_2s):
    """The owner measured: how far it drove and how far it turned in two seconds at the slowest gear."""
    r = _owner(robot_id)
    if r is None:
        return C.fail(NOT_YOURS)
    cm, deg = _num(cm_in_2s, 0, 1000), _num(deg_in_2s, 0, 3600)
    if not cm or not deg or cm < 4 or deg < 10:
        return C.fail("Write both numbers: centimetres driven and degrees turned in two seconds.")
    if not _save(r, calib={"cm_s": round(cm / 2, 1), "deg_s": round(deg / 2, 1)}):
        return C.fail(HouseRules.SCHEMA_MSG)
    return C.ok(workshop=view(r))


# ------------------------------------------------------------------------------------------- the test log
@anvil.server.callable(require_user=True)
@tables.in_transaction
def log_save(robot_id, day, entry):
    r = _owner(robot_id)
    if r is None:
        return C.fail(NOT_YOURS)
    entry = entry if isinstance(entry, dict) else {}
    try:
        d = dt.date.fromisoformat(str(day))
    except ValueError:
        return C.fail("Choose a day.")
    if d > (C.now() + dt.timedelta(hours=14)).date():
        return C.fail("That day hasn't happened yet.")
    minutes = _num(entry.get("minutes"), 0, 1440)
    if minutes is None:
        return C.fail("How many minutes did it drive? Write 0 if it didn't.")
    log = dict(_ws(r).get("log") or {})
    if str(d) not in log and len(log) >= 60:
        return C.fail("The log holds 60 days. Delete one first.")
    log[str(d)] = {"minutes": round(minutes), "fault": C.text(entry.get("fault"), 400, multiline=True),
                   "fix": C.text(entry.get("fix"), 400, multiline=True), "note": C.text(entry.get("note"), 400, multiline=True),
                   "at": C.iso(C.now())}
    if not _save(r, log=log):
        return C.fail(HouseRules.SCHEMA_MSG)
    return C.ok(workshop=view(r))


@anvil.server.callable(require_user=True)
@tables.in_transaction
def log_delete(robot_id, day):
    r = _owner(robot_id)
    if r is None:
        return C.fail(NOT_YOURS)
    log = dict(_ws(r).get("log") or {})
    log.pop(str(day), None)
    _save(r, log=log)
    for p in _photos(r, "log"):
        if p["day"] == str(day):
            p.delete()
    return C.ok(workshop=view(r))


def days_done(r):
    return len([1 for v in (_ws(r).get("log") or {}).values() if (v.get("minutes") or 0) > 0])


@anvil.server.callable(require_user=True)
@tables.in_transaction
def log_send(robot_id):
    """Ask for the public "tested" mark. An admin reads the log first."""
    r = _owner(robot_id)
    if r is None:
        return C.fail(NOT_YOURS)
    n = days_done(r)
    if n < DAYS_NEEDED:
        return C.fail("The mark needs %d different days with driving. You have %d." % (DAYS_NEEDED, n))
    if not _save(r, sent=C.iso(C.now())):
        return C.fail(HouseRules.SCHEMA_MSG)
    return C.ok(workshop=view(r))


# ------------------------------------------------------------------------------------------- photos
def clean_jpeg(data):
    """bytes of a JPEG without EXIF, comments or other extras (place, time, phone), or None."""
    if len(data) < 200 or data[:3] != b"\xff\xd8\xff":
        return None
    out, i = bytearray(b"\xff\xd8"), 2
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            return None
        m = data[i + 1]
        if m == 0xDA:  # the picture itself starts: keep the rest
            end = data.find(b"\xff\xd9", i)
            return bytes(out + data[i:end + 2]) if end > 0 else None
        n = int.from_bytes(data[i + 2:i + 4], "big")
        if n < 2:
            return None
        if m == 0xEE or not (0xE1 <= m <= 0xEF or m == 0xFE):
            out += data[i:i + 2 + n]
        i += 2 + n
    return None


@anvil.server.callable(require_user=True)
def photo_add(robot_id, kind, data_b64, day=None):
    r = _owner(robot_id)
    if r is None:
        return C.fail(NOT_YOURS)
    t = C.table("robot_photos")
    if t is None:
        return C.fail(HouseRules.SCHEMA_MSG)
    if kind not in ("log", "sheet"):
        return C.fail("That picture has no place to go.")
    if kind == "log" and (not DAY_RE.match(str(day or "")) or str(day) not in (_ws(r).get("log") or {})):
        return C.fail("Save that day's log first, then add its photo.")
    if C.rate_limited("photo_add", 30, 3600):
        return C.fail("That's a lot of photos in one hour. Try again later.")
    if len(_photos(r)) >= MAX_PHOTOS:
        return C.fail("A robot keeps %d photos. Delete one first." % MAX_PHOTOS)
    s = str(data_b64 or "")
    if len(s) > MAX_PHOTO_BYTES * 4 // 3 + 100:
        return C.fail("That photo is too big.")
    try:
        raw = base64.b64decode(s.split(",")[-1], validate=True)
    except ValueError:
        raw = b""
    pic = clean_jpeg(raw)
    if pic is None:
        return C.fail("That isn't a photo this page can read. Try a JPEG or PNG.")
    t.add_row(robot=r, kind=kind, day=str(day) if kind == "log" else None, media=anvil.BlobMedia("image/jpeg", pic, name="robot.jpg"),
              status="pending", at=C.now(), note="")
    return C.ok(workshop=view(r))


def _photo_row(photo_id):
    t = C.table("robot_photos")
    return None if t is None else C.row_by_id(t, photo_id)


@anvil.server.callable(require_user=True)
def photo_view(photo_id):
    """The owner's own picture, also while it waits for approval (admins see it in order to approve it)."""
    me = C.require_user()
    p = _photo_row(photo_id)
    if p is None or p["robot"] is None or not (p["robot"]["owner"] == me or C.is_admin(me)):
        return C.fail("That photo isn't here.")
    return C.ok(src="data:image/jpeg;base64," + base64.b64encode(p["media"].get_bytes()).decode("ascii"))


@anvil.server.callable(require_user=True)
def photo_delete(photo_id):
    me = C.require_user()
    p = _photo_row(photo_id)
    if p is None or p["robot"] is None or p["robot"]["owner"] != me:
        return C.fail("That photo isn't here.")
    r = p["robot"]
    p.delete()
    return C.ok(workshop=view(r))


@anvil.server.http_endpoint("/photo")
def photo_public(id=None, **q):
    p = _photo_row(id)
    r = p["robot"] if p is not None else None
    if p is None or r is None or p["status"] != "approved" or not (Robots.sheet_of(r)["public"] or p["kind"] == "log"):
        return anvil.server.HttpResponse(404, "Not found")
    return anvil.server.HttpResponse(200, p["media"], headers={"Cache-Control": "public, max-age=600"})


def public_photos(r, kind):
    base = anvil.server.get_api_origin()
    return [{"url": "%s/photo?id=%s" % (base, quote(p.get_id())), "day": p["day"]} for p in _photos(r, kind) if p["status"] == "approved"]


# ------------------------------------------------------------------------------------------- patrol
def clean_steps(raw):
    out = []
    for s in (raw if isinstance(raw, list) else [])[:MAX_STEPS]:
        do = s.get("do") if isinstance(s, dict) else None
        if do not in STEP_LIMITS:
            continue
        lo, hi = STEP_LIMITS[do]
        n = _num(s.get("n"), lo, hi)
        out.append({"do": do, "n": round(n) if n is not None else lo})
    return out


@anvil.server.callable(require_user=True)
@tables.in_transaction
def route_save(robot_id, name, route_steps, route_id=None):
    r = _owner(robot_id)
    if r is None:
        return C.fail("Only the robot's owner can plan a patrol.")
    name = C.text(name, 40)
    todo = clean_steps(route_steps)
    if len(name) < 2:
        return C.fail("Give the patrol a name.")
    if not todo:
        return C.fail("Add at least one step.")
    routes = [x for x in _routes(r) if x.get("id") != route_id]
    if len(routes) >= MAX_ROUTES:
        return C.fail("A robot keeps %d patrols. Delete one first." % MAX_ROUTES)
    rid = route_id if any(x.get("id") == route_id for x in _routes(r)) else Robots.new_token(6)
    routes.append({"id": rid, "name": name, "steps": todo})
    if not _save(r, routes=routes):
        return C.fail(HouseRules.SCHEMA_MSG)
    return C.ok(workshop=view(r), route=rid)


@anvil.server.callable(require_user=True)
@tables.in_transaction
def route_delete(robot_id, route_id):
    r = _owner(robot_id)
    if r is None:
        return C.fail("Only the robot's owner can plan a patrol.")
    _save(r, routes=[x for x in _routes(r) if x.get("id") != route_id])
    return C.ok(workshop=view(r))


def patrol_blocked(r):
    """Why the robot may not patrol right now, or None. A privacy pause stops the owner's patrol too."""
    m = Stops.message(r)
    if m:
        return m
    if HouseRules.status(r)["paused"]:
        return "%s has a privacy pause. End the pause first: no pictures are taken while it runs." % r["name"]
    if not HouseRules.status(r)["open"]:
        return "Visiting hours are closed. A patrol keeps to them as well."
    return None


@anvil.server.callable(require_user=True)
def patrol_open(robot_id):
    """May this patrol start on the real robot? Everything that must be true, in one list."""
    r = _owner(robot_id)
    if r is None:
        return C.fail("Only the robot's owner can start a patrol.")
    why = patrol_blocked(r)
    parts = (r["config"] or {}).get("parts") or []
    eyes = [p for p in parts if p["type"] == "distance"]
    need = [
        {"ok": why is None, "text": why or "No stop, no privacy pause, inside visiting hours."},
        {"ok": Robots.is_online(r), "text": "The robot is online."},
        {"ok": any((p.get("stop_at") or 0) >= 20 for p in eyes), "text": "Its distance sensor stops it at 20 cm or more (Parts, Pause forward under)."},
        {"ok": bool(_ws(r).get("calib")), "text": "You measured its speed in the Workshop tab."},
    ]
    return C.ok(ready=all(n["ok"] for n in need), need=need, calib=_ws(r).get("calib"), name=r["name"])


@anvil.server.callable(require_user=True)
def patrol_ok(robot_id):
    """Asked every few seconds while a patrol drives: False stops it at once."""
    r = _owner(robot_id)
    why = "This robot isn't yours any more." if r is None else patrol_blocked(r)
    return C.ok(go=why is None, why=why)


# ------------------------------------------------------------------------------------------- admin
@anvil.server.callable(require_user=True)
def workshop_admin():
    C.require_admin()
    t = C.table("robot_photos")
    pics = list(t.search(status="pending")) if t is not None else []
    sent, reported = [], []
    for r in app_tables.robots.search(is_demo=False):
        ws, sheet = _ws(r), Robots.sheet_of(r)
        if ws.get("sent"):
            v = view(r)
            sent.append({"id": r.get_id(), "name": r["name"], "maker": C.name_of(r["owner"]), "sent": ws["sent"], "days": days_done(r),
                         "log": v["log"], "tested": v["tested"]})
        if sheet["reports"] or sheet["hidden"]:
            reported.append({"id": r.get_id(), "name": r["name"], "maker": C.name_of(r["owner"]), "why": sheet["reports"], "hidden": sheet["hidden"]})
    return C.ok(photos=[dict(_photo_info(p), robot=p["robot"]["name"], maker=C.name_of(p["robot"]["owner"])) for p in pics[:40] if p["robot"] is not None],
                sent=sent, reported=reported)


@anvil.server.callable(require_user=True)
def photo_decide(photo_id, approve):
    C.require_admin()
    p = _photo_row(photo_id)
    if p is None:
        return C.fail("That photo is gone.")
    p["status"] = "approved" if approve else "hidden"
    return C.ok()


@anvil.server.callable(require_user=True)
@tables.in_transaction
def reference_confirm(robot_id, on):
    """The public "built and tested" mark on #reference. Only an admin who has read the log gives it."""
    C.require_admin()
    if not on:
        C.set_setting("reference_tested", {})
        return C.ok()
    r = Robots.get_robot_row(robot_id)
    if r is None or r["is_demo"] or not _ws(r).get("sent") or days_done(r) < DAYS_NEEDED:
        return C.fail("This robot's log isn't complete or wasn't sent in.")
    pics = public_photos(r, "log")
    C.set_setting("reference_tested", {
        "robot": r.get_id(), "name": r["name"], "maker": C.name_of(r["owner"]), "at": C.iso(C.now()), "days": days_done(r),
        "log": [dict({k: e[k] for k in ("day", "minutes", "fault", "fix", "note")}, photos=[p["url"] for p in pics if p["day"] == e["day"]])
                for e in reversed(view(r)["log"])]})
    Robots.add_event(r, "info", "An admin read the test log: this build now carries the tested mark.")
    return C.ok()
