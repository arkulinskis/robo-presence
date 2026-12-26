"""The robot program's safety rules, with simulated parts and simulated drop-outs (no hardware, no server, no aiortc).

    python tools/testing/test_robot.py        prints ALL OK, or the first failure; also the measured stopping times

Also compiles and runs the Arduino sketch's logic on this computer when a C++ compiler is there (tools/testing/sketch_host.py).
"""
import asyncio
import json
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "robot"))
from robopresence.robot import Robot  # noqa: E402
from robopresence import __main__ as M  # noqa: E402

CFG = {"parts": [{"id": "drive", "type": "drive", "driver": "sim", "max_speed": 0.8},
                 {"id": "horn", "type": "button", "driver": "sim"},
                 {"id": "distance", "type": "distance", "driver": "sim"}], "safety": {"watchdog_ms": 500}}


class Pilot:
    def __init__(self, name="Ana", role="pilot"):
        self.id, self.pilot, self.role, self.got = name, name, role, []

    def send_text(self, text):
        self.got.append(json.loads(text))

    def send(self, m):
        self.got.append(m)


def speed(r):
    d = r.part("drive")
    return abs(d.left) + abs(d.right)


async def push(r, p, seconds, x=0, y=0.6):
    end, n = time.monotonic() + seconds, getattr(p, "n", 0)
    while time.monotonic() < end:
        n += 1
        r.handle(p, json.dumps({"t": "drive", "x": x, "y": y, "s": n}))
        await asyncio.sleep(0.05)
    p.n = n


async def until_still(r, limit=3.0):
    t0 = time.monotonic()
    while speed(r) > 0:
        assert time.monotonic() - t0 < limit, "still moving after %.1f s" % limit
        await asyncio.sleep(0.005)
    return time.monotonic() - t0


async def main():
    notes = []
    r = Robot(sim=True, notify=lambda k, t: notes.append(t))
    r.build(CFG, "Test")
    loop = asyncio.get_running_loop().create_task(r.run())
    a, viewer = Pilot("Ana"), Pilot("Vera", "viewer")
    r.join(a)
    r.join(viewer)

    await push(r, a, 0.4)
    assert speed(r) > 0.5, "drives"
    t = await until_still(r)
    print("the signal drops: wheels at zero after %.2f s" % t)
    assert t < 0.8, t

    await push(r, a, 0.3)
    r.handle(viewer, json.dumps({"t": "stop"}))
    assert speed(r) == 0, "STOP works at once, also for a viewer"
    await push(r, a, 0.3)
    assert speed(r) == 0, "a held joystick can't restart the wheels after STOP"
    await push(r, a, 0.1, 0, 0)
    await push(r, a, 0.2)
    assert speed(r) > 0, "let go once, then it drives"
    await until_still(r)
    r.handle(a, json.dumps({"t": "stop"}))
    await push(r, a, 0.2)
    assert speed(r) > 0, "STOP while standing still doesn't swallow the next push"

    r.contact({"ok": True, "hold": True})
    assert speed(r) == 0
    await push(r, a, 0.3)
    assert speed(r) == 0, "held from the website"
    r.contact({"ok": True})      # an older server never says hold: released
    await push(r, a, 0.2)
    assert speed(r) == 0, "still pushing: has to let go"
    await push(r, a, 0.1, 0, 0)
    await push(r, a, 0.2)
    assert speed(r) > 0
    r.contact({"ok": True, "leash_s": 0.6})
    t0 = time.monotonic()
    await push(r, a, 1.0)
    assert speed(r) == 0 and any("no contact with the website" in n for n in notes), "the leash"
    r.contact({"ok": True})
    await push(r, a, 0.1, 0, 0)

    r.handle(a, json.dumps({"t": "press", "id": "horn", "down": True}))
    assert r.part("horn").value is True
    await asyncio.sleep(2.8)
    assert r.part("horn").value is False, "a silent pilot lets go of the horn"

    await push(r, a, 0.3)
    r.leave(a)
    assert speed(r) == 0, "the driver disconnects"

    r.join(a)
    r.start_guard()
    a.n = 0
    await push(r, a, 0.3)
    t0 = time.monotonic()
    while speed(r) > 0:              # the main loop hangs: nothing awaited here
        assert time.monotonic() - t0 < 2.5
        time.sleep(0.005)
    print("the program's main loop hangs: wheels at zero after %.2f s" % (time.monotonic() - t0))
    r.stop_guard()
    loop.cancel()
    assert r.manifest()["protocol"] == 1

    class A:
        config = str(ROOT / "no-such-dir" / "robot.json")
    assert M.cmd_halt(A) == 0, "halt without a config does nothing"
    print("ALL OK")


asyncio.run(main())
