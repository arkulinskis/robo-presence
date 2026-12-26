"""Public build sheets (2026-11-20): makers share how their robot is built, and anyone can copy it.

  #builds          every public build + the showroom robots (anyone, no account)
  #build/<id>      one build: robot picture, brain, camera, parts with drivers and pins, what the pilot gets,
                   the owner's story; "Try it in the simulator" (anyone); "Build one like this" (signed in: copies
                   the parts into a new robot of your own and opens its Install tab)

An owner switches it on in the robot's Overview tab (optional column robots.build_sheet = {"public", "story"}, read
through Robots.sheet_of, so the app works before the Schema Mismatch alert is accepted). A build sheet never shows
camera access, the robot's IP, host name, notes, logs, passes or the owner's email: only the parts and the owner's
display name (never derived from the email).
"""
import anvil.server
from anvil.tables import TransactionConflict, app_tables
import anvil.tables as tables

from . import common as C
from . import DemoData, Handbook, Parts, Robots, Workshop

BOARD_LABEL = {"pi": "Raspberry Pi", "pi_arduino": "Raspberry Pi + Arduino", "browser": "Phone or laptop"}
DRIVER_LABEL = {"tb6612": "TB6612FNG", "l298n": "L298N", "drv8833": "DRV8833", "arduino": "Arduino", "sim": "simulated",
                "gpio": "Pi GPIO", "pca9685": "PCA9685", "pwm": "Pi PWM", "espeak": "espeak speaker", "plugin": "plugin",
                "cpu_temp": "Pi CPU sensor", "wifi": "Wi-Fi signal", "hcsr04": "HC-SR04"}
MAX_STORY = 1200


def _public(r):
    if r is None:
        return False
    s = Robots.sheet_of(r)
    return bool(r["is_demo"]) or (s["public"] and not s["hidden"])


def _maker(r):
    u = r["owner"]
    return (u["display_name"] or "").strip() if u is not None and u["display_name"] else "A maker"


def _cost(sheet):
    return "%s %d" % (sheet["currency"] or "USD", sheet["cost"]) if sheet["cost"] is not None else None


def _summary(r):
    pics = [] if r["is_demo"] else Workshop.public_photos(r, "sheet")
    cfg = r["config"] or {}
    parts = cfg.get("parts") or []
    sheet = Robots.sheet_of(r)
    story = sheet["story"] or (r["notes"] if r["is_demo"] else "") or ""
    return {"id": r.get_id(), "name": r["name"], "color": r["color"] or "orange", "maker": _maker(r),
            "board": cfg.get("board") or "pi", "board_label": BOARD_LABEL.get(cfg.get("board"), "Raspberry Pi"),
            "parts": len(parts), "types": [p.get("type") for p in parts], "story": C.text(story, 160),
            "demo": bool(r["is_demo"]), "cost": _cost(sheet), "photo": pics[0]["url"] if pics else None,
            "tested": (C.get_setting("reference_tested") or {}).get("robot") == r.get_id()}


@anvil.server.callable
def builds_list():
    """Public: the build gallery (public builds first, newest first, then the showroom)."""
    DemoData.ensure_loaded()
    mine = []
    for r in app_tables.robots.search(tables.order_by("created", ascending=False), is_demo=False):
        if _public(r):
            mine.append(_summary(r))
        if len(mine) >= 60:
            break
    showroom = [_summary(r) for r in app_tables.robots.search(tables.order_by("created"), is_demo=True)]
    return C.ok(builds=mine + showroom, shared=len(mine))


@anvil.server.callable
def build_get(robot_id):
    """Public: one build sheet (only if its owner made it public, or it's a showroom robot)."""
    r = Robots.get_robot_row(robot_id)
    if not _public(r):
        return C.fail("This build sheet isn't public (or the robot was deleted).")
    cfg = r["config"] or {}
    cam = cfg.get("camera") or {}
    parts = []
    for p in cfg.get("parts") or []:
        pins = p.get("pins") or {}
        parts.append({"id": p.get("id"), "type": p.get("type"), "label": p.get("label") or p.get("id"),
                      "driver": DRIVER_LABEL.get(p.get("driver"), p.get("driver") or ""),
                      "pins": ", ".join("%s %s" % (k.replace("_", " "), v) for k, v in pins.items())})
    out = _summary(r)
    me = C.me()
    out.update(story=C.text(Robots.sheet_of(r)["story"] or (r["notes"] if r["is_demo"] else ""), MAX_STORY, multiline=True),
               camera="%s, %s fps%s%s" % (cam.get("size") or "640x480", cam.get("fps") or 24,
                                          ", microphone" if cam.get("audio") else "",
                                          ", push-to-talk speaker" if cam.get("talk", True) else ""),
               part_list=parts, manifest=Parts.manifest_from_config(cfg, r["name"]),
               photos=[] if r["is_demo"] else [x["url"] for x in Workshop.public_photos(r, "sheet")],
               changes=Robots.sheet_of(r)["changes"], wires=Handbook.pin_rows(cfg),
               mine=bool(me is not None and r["owner"] == me and not r["is_demo"]))
    return C.ok(build=out)


CURRENCIES = ("USD", "CAD", "EUR", "GBP", "AUD")


def _put_sheet(r, value):
    try:
        r["build_sheet"] = value
        return None
    except TransactionConflict:
        raise
    except Exception as e:
        print("[build_sheet] can't save: %r" % e)
        from . import HouseRules
        return C.fail(HouseRules.SCHEMA_MSG)


@anvil.server.callable(require_user=True)
@tables.in_transaction
def sheet_save(robot_id, public, story="", extras=None):
    """extras (since New Dawn): {"cost": number or None, "currency", "changes"}; None keeps what was there."""
    me, r = Robots.require_owner(robot_id)
    if r is None:
        return C.fail("Only the robot's owner can share its build sheet.")
    old = Robots.sheet_of(r)
    value = {"public": bool(public), "story": C.text(story, MAX_STORY, multiline=True), "cost": old["cost"], "currency": old["currency"],
             "changes": old["changes"], "hidden": old["hidden"], "reports": old["reports"]}
    if isinstance(extras, dict):
        cost = extras.get("cost")
        try:
            cost = round(float(cost)) if cost not in (None, "") else None
        except (TypeError, ValueError):
            return C.fail("Write the cost as a number, like 140.")
        if cost is not None and not 0 <= cost <= 100000:
            return C.fail("Write the cost as a number, like 140.")
        value.update(cost=cost, currency=extras.get("currency") if extras.get("currency") in CURRENCIES else "USD",
                     changes=C.text(extras.get("changes"), 600, multiline=True))
    bad = _put_sheet(r, value)
    if bad:
        return bad
    Robots.add_event(r, "info", "Build sheet is public." if value["public"] else "Build sheet is private.")
    return C.ok(robot=Robots.detail(r, "owner"))


@anvil.server.callable
@tables.in_transaction
def build_report(robot_id, why):
    """Public: tell the admin that a build sheet shows something it shouldn't."""
    r = Robots.get_robot_row(robot_id)
    if r is None or r["is_demo"] or not _public(r):
        return C.fail("This build sheet isn't public.")
    if C.rate_limited("build_report", 5, 3600):
        return C.fail("Thank you, we have your reports already.")
    s = Robots.sheet_of(r)
    bad = _put_sheet(r, dict(r["build_sheet"] or {}, reports=(s["reports"] + [C.text(why, 200) or "No reason given"])[-10:]))
    return bad or C.ok()


@anvil.server.callable(require_user=True)
@tables.in_transaction
def build_hide(robot_id, hide):
    """Admin: take a build sheet out of the gallery (or put it back and clear its reports)."""
    C.require_admin()
    r = Robots.get_robot_row(robot_id)
    if r is None or r["is_demo"]:
        return C.fail("That robot is gone.")
    bad = _put_sheet(r, dict(r["build_sheet"] or {}, hidden=bool(hide), reports=Robots.sheet_of(r)["reports"] if hide else []))
    return bad or C.ok()


@anvil.server.callable(require_user=True)
def build_clone(robot_id, name=None):
    """Copy a public build's parts into a new robot of your own (it opens on its Install tab)."""
    me = C.require_user()
    r = Robots.get_robot_row(robot_id)
    if not _public(r):
        return C.fail("This build sheet isn't public any more.")
    if len(app_tables.robots.search(owner=me, is_demo=False)) >= Robots.MAX_ROBOTS:
        return C.fail("That's %d robots already. Delete one first." % Robots.MAX_ROBOTS)
    if C.rate_limited("create_robot", 10, 3600):
        return C.fail("That's a lot of new robots in one hour. Try again later.")
    name = C.text(name, 40) or ("My " + (r["name"] or "robot"))[:40]
    if len(name) < 2:
        return C.fail("Give your robot a name (at least 2 characters).")
    cfg = r["config"] or {}
    new = Robots.new_robot_row(me, name, cfg.get("board") or "pi", r["color"] or "orange", config=cfg,
                               note="Robot created from the build sheet of %s by %s." % (r["name"], _maker(r)))
    return C.ok(robot={"id": new.get_id(), "name": new["name"]})
