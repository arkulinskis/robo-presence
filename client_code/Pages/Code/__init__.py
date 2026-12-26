from anvil import *
import anvil.server
from anvil.js import window

from ._anvil_designer import CodeTemplate
from ... import dom, router, rp, state

STARTERS = [
    ("square", "A square", "# A square with a loop\nfor i in range(4):\n    forward(60)\n    left(90)\nstop()\n"),
    ("walls", "Look for walls", "# Drive until something is near, then turn\nfor i in range(12):\n    if distance() > 45:\n        forward(25)\n    else:\n        left(70)\nstop()\n"),
    ("photos", "Four pictures", "# Look around and take pictures\nforward(60)\nfor way in range(-60, 61, 40):\n    look(way)\n    snapshot()\nlook(0)\nprint(\"Done\")\n"),
]


class Code(CodeTemplate):
    """#code (anyone) and #code/<robot id> (your own robot): blocks with the matching Python beside them. The text is what is
    saved. It runs in this browser only (rp-code.js: a worker without network): on the simulator, or on a robot over the
    cockpit's own link, at the slowest gear, under the same STOP, watchdog, house rules and privacy pause."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.robot_id = args[0] if args else None
        self.robot = rp.loose(None)
        self.calib = rp.loose(None)
        self.live = rp.loose(None)
        self.lab = rp.loose(None)
        self.editor = rp.loose(None)
        self.programs, self.current = [], {"id": None, "updated": None}
        n = self.dom_nodes
        self.problem = ""
        mine = []
        if state.me():
            mine = [r for r in (state.call_quiet("get_garage") or {}).get("mine") or [] if r.get("board") != "none"]
            self.programs = (state.call_quiet("programs_list") or {}).get("programs") or []
        if self.robot_id:
            if not state.me():
                self.problem = "Sign in to run a program on your robot. The simulator below is open to everyone."
            else:
                d = anvil.server.call("drive_open", self.robot_id)
                if d.get("ok") and not d["robot"].get("demo") and d.get("role") != "viewer":
                    self.live, self.robot = d, d["robot"]
                    w = state.call_quiet("workshop_get", self.robot_id)
                    self.calib = ((w or {}).get("workshop") or {}).get("calib") if w and w.get("ok") else None
                else:
                    self.problem = d.get("error") or "This robot can't run your programs. The simulator can."
        dom.put(n["where"], '<option value="">The simulator</option>' + "".join(
            '<option value="%s"%s>%s%s</option>' % (dom.esc(r["id"]), " selected" if self.robot and r["id"] == self.robot["id"] else "",
                                                    dom.esc(r["name"]), "" if r.get("online") else " (offline)") for r in mine))
        dom.show(n["where_part"], bool(mine))
        dom.show(n["save_part"], bool(state.me()))
        dom.show(n["guest_part"], not state.me())
        dom.show(n["problem"], bool(self.problem))
        n["problem"].textContent = self.problem
        dom.put(n["starters"], "".join('<button type="button" class="ui-btn" data-do="starter" data-id="%s">%s</button>' % (a, b) for a, b, _c in STARTERS))
        dom.show(n["robot_part"], bool(self.robot))
        self._draw_programs()
        self._draw_calib()
        dom.actions(n["page"], self._do)

    @handle("", "show")
    def form_show(self, **event_args):
        if self.lab is not None:
            return
        n = self.dom_nodes
        code = state.store_get("rp_code") or STARTERS[0][2]
        o = rp.js_value({"code": str(code)})
        o["onCode"] = self._typed
        self.editor = rp.RP.codeEditor(n["editor"], o)
        s = rp.js_value({"arena": "floor", "color": (self.robot or {}).get("color") or "orange"})
        if self.live is not None:
            live = rp.js_value({"name": self.robot["name"], "calib": self.calib, "limit_s": 180})
            live["connect"] = rp.RP.liveConnect(rp.js_value({"robotId": self.robot["id"], "ice": self.live.get("ice_servers")}))
            s["live"] = live
        s["askCode"] = self.editor.code
        s["onLine"] = self.editor.line
        s["onRun"] = self.editor.lock
        self.lab = rp.RP.labScreen(n["screen"], s)

    def _typed(self, text):
        state.store_set("rp_code", text)

    def _draw_programs(self):
        n = self.dom_nodes
        dom.put(n["programs"], '<option value="">Open a saved program</option>' + "".join(
            '<option value="%s"%s>%s</option>' % (dom.esc(p["id"]), " selected" if p["id"] == self.current["id"] else "", dom.esc(p["name"])) for p in self.programs))
        n["delete"].disabled = not self.current["id"]

    def _draw_calib(self):
        n = self.dom_nodes
        if not self.robot:
            return
        c = self.calib
        n["calib_say"].textContent = ("Measured: %s cm and %s degrees a second." % (c["cm_s"], c["deg_s"]) if c else
                                      "Not measured yet. Until then the page guesses 12 cm and 60 degrees a second, so 50 cm can be 30 or 80.")

    def _do(self, what, ident, el):
        n = self.dom_nodes
        if what == "where":
            router.go("code", str(el.value) or None)
        elif what == "starter":
            self.lab.stop()
            self.current = {"id": None, "updated": None}
            n["name"].value = ""
            self.editor.setCode([c for a, _b, c in STARTERS if a == ident][0])
            self._typed(self.editor.code())
            self._draw_programs()
        elif what == "open":
            p = next((x for x in self.programs if x["id"] == str(el.value)), None)
            if p:
                self.lab.stop()
                self.current = {"id": p["id"], "updated": p["updated"]}
                n["name"].value = p["name"]
                self.editor.setCode(p["code"])
                self._typed(p["code"])
                self._draw_programs()
        elif what in ("save", "copy"):
            new = what == "copy"
            d = anvil.server.call("program_save", str(n["name"].value), str(self.editor.code()), None if new else self.current["id"],
                                  None if new else self.current["updated"])
            if not d.get("ok"):
                state.toast(d.get("error") or "That didn't work.", "error")
                return
            self.programs, self.current = d["programs"], {"id": d["id"], "updated": d["updated"]}
            self._draw_programs()
            state.toast("Saved.", "ok")
        elif what == "delete":
            if confirm("The text is gone for good.", title="Delete this program?", buttons=[("Cancel", False), ("Delete", True)], role="app-dialog"):
                d = state.call("program_delete", self.current["id"])
                if d:
                    self.programs, self.current = d["programs"], {"id": None, "updated": None}
                    n["name"].value = ""
                    self._draw_programs()
        elif what in ("cal_forward", "cal_turn"):
            try:
                self.lab.hold(2000, 0.35 if what == "cal_turn" else 0, 0 if what == "cal_turn" else 0.35)
            except Exception as e:
                print("calibration: %r" % e)
                state.toast("Connect to the robot first, and keep the way free.", "error")
        elif what == "cal_save":
            d = state.call("calib_save", self.robot["id"], dom.val(n["page"], "cm"), dom.val(n["page"], "deg"))
            if d:
                state.toast("Saved. The page now counts with your numbers.", "ok")
                router.show()

    def leave(self):
        if self.lab is not None:
            self.lab.dispose()
