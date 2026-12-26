from anvil import *
import anvil.server
from anvil.js import window

from ._anvil_designer import PatrolTemplate
from ... import dom, router, rp, state

STEPS = [("forward", "Go forward", "cm", 60), ("back", "Go back", "cm", 20), ("left", "Turn left", "degrees", 90), ("right", "Turn right", "degrees", 90),
         ("look", "Look to (minus is left)", "degrees", 40), ("snapshot", "Take a picture", "", 0), ("wait", "Wait", "seconds", 2)]
UNIT = {a: u for a, _b, u, _n in STEPS}


def code_of(steps):
    return "\n".join("%s(%s)" % (s["do"], "" if s["do"] == "snapshot" else s["n"]) for s in steps) + "\nlook(0)\nstop()\n"


class Patrol(PatrolTemplate):
    """#patrol/<robot id> (the owner only): a round of moves and pictures. Exact in the simulator; on the real robot it is timed,
    slow, needs the distance sensor, and asks the server every 3 s whether it may go on (stop, house rules, privacy pause).
    Pictures stay in this browser until the owner saves them."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        n = self.dom_nodes
        self.robot_id = args[0] if args else ""
        self.lab = rp.loose(None)
        self._timer = None
        self.w = rp.loose(None)
        self.route: dict = {"id": None, "name": "", "steps": [{"do": "forward", "n": 60}, {"do": "snapshot", "n": 0}, {"do": "left", "n": 90}, {"do": "forward", "n": 40}, {"do": "snapshot", "n": 0}]}
        d = anvil.server.call("workshop_get", self.robot_id)
        dom.show(n["main"], bool(d.get("ok")))
        dom.show(n["missing"], not d.get("ok"))
        dom.actions(n["page"], self._do)
        if not d.get("ok"):
            return
        self.w = d["workshop"]
        g = anvil.server.call("get_robot", self.robot_id)
        self.robot = g["robot"]
        n["title"].textContent = "Patrol with %s" % self.robot["name"]
        n["back"].setAttribute("href", router.href("robot", self.robot_id, "workshop"))
        if self.w["routes"]:
            self.route = dict(self.w["routes"][-1])
        dom.put(n["add"], "".join('<button type="button" class="rpn-pal-b" data-do="add" data-id="%s">%s</button>' % (a, b) for a, b, _u, _n in STEPS))
        self._draw()

    @handle("", "show")
    def form_show(self, **event_args):
        if self.w is not None and self.lab is None:
            self._screen(None)

    def _screen(self, live):
        if self.lab is not None:
            self.lab.dispose()
        s = rp.js_value({"arena": "floor", "color": self.robot.get("color") or "orange", "output": False})
        if live is not None:
            s["live"] = live
        s["askCode"] = lambda: code_of(self.route["steps"])
        s["onRun"] = self._running
        self.lab = rp.RP.labScreen(self.dom_nodes["screen"], s)
        self.real = live is not None
        self.dom_nodes["to_sim"].hidden = not self.real
        self.dom_nodes["to_real"].hidden = self.real

    def _draw(self):
        n, R = self.dom_nodes, self.route
        n["name"].value = R["name"]
        dom.put(n["routes"], '<option value="">New patrol</option>' + "".join('<option value="%s"%s>%s</option>' % (
            dom.esc(x["id"]), " selected" if x["id"] == R["id"] else "", dom.esc(x["name"])) for x in self.w["routes"]))
        n["delete"].disabled = not R["id"]
        words = {a: b for a, b, _u, _n in STEPS}
        rows = "".join(
            '<li><span>%d.</span><span class="rpn-row"><b>%s</b>%s</span><span class="rpn-blk-tools">'
            '<button type="button" class="rpn-blk-t" data-do="up" data-id="%d" data-key="u%d" aria-label="Move step %d up"%s>↑</button>'
            '<button type="button" class="rpn-blk-t" data-do="down" data-id="%d" data-key="d%d" aria-label="Move step %d down"%s>↓</button>'
            '<button type="button" class="rpn-blk-t" data-do="drop" data-id="%d" data-key="x%d" aria-label="Remove step %d">×</button></span></li>' % (
                i + 1, dom.esc(words[s["do"]]),
                "" if s["do"] == "snapshot" else ' <input class="rpn-in short" data-do="n" data-id="%d" data-key="n%d" inputmode="numeric" value="%s" aria-label="Step %d, %s"> %s' % (
                    i, i, s["n"], i + 1, UNIT[s["do"]], UNIT[s["do"]]),
                i, i, i + 1, " disabled" if i == 0 else "", i, i, i + 1, " disabled" if i == len(R["steps"]) - 1 else "", i, i, i + 1)
            for i, s in enumerate(R["steps"]))
        dom.keep(n["steps"], lambda: dom.put(n["steps"], rows or "<li><span></span><span>Add the first step below.</span></li>"))

    def _running(self, on):
        self._halt()
        if on and self.real:
            self._timer = window.setInterval(self._may, 3000)

    def _may(self):
        try:
            d = anvil.server.call_s("patrol_ok", self.robot_id)
        except Exception as e:
            print("patrol_ok: %r" % e)
            d = {"ok": False, "go": False, "why": "The website can't be reached. The patrol was stopped."}
        if not d.get("go") and self._timer is not None:
            self._halt()
            self.lab.stop("rules")
            self.lab.tell(d.get("why") or d.get("error") or "Stopped.", "bad")

    def _do(self, what, ident, el):
        n, R = self.dom_nodes, self.route
        steps = R["steps"]
        i = int(ident) if ident.isdigit() else 0
        if what == "add":
            if len(steps) < 30:
                steps.append({"do": ident, "n": [d for a, _b, _u, d in STEPS if a == ident][0]})
        elif what == "n":
            try:
                steps[i]["n"] = int(float(str(el.value).replace(",", ".")))
            except ValueError:
                state.toast("Write a number.", "error")
        elif what in ("up", "down"):
            j = i + (-1 if what == "up" else 1)
            steps[i], steps[j] = steps[j], steps[i]
        elif what == "drop":
            steps.pop(i)
        elif what == "open":
            found = next((x for x in self.w["routes"] if x["id"] == str(el.value)), None)
            self.route = dict(found, steps=[dict(s) for s in found["steps"]]) if found else {"id": None, "name": "", "steps": []}
        elif what == "save":
            d = state.call("route_save", self.robot_id, str(n["name"].value), steps, R["id"])
            if not d:
                return
            self.w = d["workshop"]
            self.route = dict(next(x for x in self.w["routes"] if x["id"] == d["route"]))
            state.toast("Saved. Numbers outside the limits were moved to the nearest one allowed.", "ok")
        elif what == "delete":
            d = state.call("route_delete", self.robot_id, R["id"])
            if not d:
                return
            self.w = d["workshop"]
            self.route = {"id": None, "name": "", "steps": []}
        elif what == "to_real":
            d = state.call("patrol_open", self.robot_id)
            if not d:
                return
            dom.put(n["need"], "".join('<li class="%s"><b>%s</b>%s</li>' % ("ok" if x["ok"] else "bad", "Ready" if x["ok"] else "Not yet", dom.esc(x["text"])) for x in d["need"]))
            if not d["ready"]:
                state.toast("Something is still missing for a real patrol. See the list.", "error")
                return
            o = state.call("drive_open", self.robot_id)
            if o:
                live = rp.js_value({"name": d["name"], "calib": d["calib"], "needEyes": True, "limit_s": 180})
                live["connect"] = rp.RP.liveConnect(rp.js_value({"robotId": self.robot_id, "ice": o.get("ice_servers")}))
                self._screen(live)
            return
        elif what == "to_sim":
            self._screen(None)
            return
        else:
            return
        self._draw()

    def _halt(self):
        if self._timer is not None:
            window.clearInterval(self._timer)
            self._timer = None

    def leave(self):
        self._halt()
        if self.lab is not None:
            self.lab.dispose()
