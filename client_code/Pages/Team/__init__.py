from anvil import *
import anvil.server
from anvil.js import window

from ._anvil_designer import TeamTemplate
from ... import dom, router, rp, state


class Team(TeamTemplate):
    """#team (a class team, no account): the lesson's tasks, the program editor, the simulator and, when the teacher gave them
    one, the real robot through a two-hour pass. Asks every 4 s: a new lesson, the stop, the end of the class."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        n = self.dom_nodes
        self.lab = rp.loose(None)
        self.editor = rp.loose(None)
        self.view = rp.loose(None)
        self._timer = None
        self.on_robot = False
        self.token = state.store_get("rp_team")
        dom.show(n["team_part"], False)
        dom.show(n["gone_part"], True)
        dom.actions(n["page"], self._do)
        if not self.token:
            n["gone_say"].textContent = "This browser isn't in a class yet."
            return
        d = anvil.server.call("team_get", self.token)
        if not d.get("ok"):
            self._gone(d)
            return
        self.view = d["view"]
        dom.show(n["gone_part"], False)
        dom.show(n["team_part"], True)

    @handle("", "show")
    def form_show(self, **event_args):
        if self.view is None or self.lab is not None:
            return
        o = rp.js_value({"code": self.view["program"] or self.view["lesson"].get("code") or ""})
        self.editor = rp.RP.codeEditor(self.dom_nodes["editor"], o)
        self._simulator()
        self._draw()
        self._timer = window.setInterval(self._tick, 4000)

    def _screen(self, live):
        if self.lab is not None:
            self.lab.dispose()
        s = rp.js_value({"arena": "floor", "color": ((self.view or {}).get("robot") or {}).get("color") or "orange"})
        if live is not None:
            s["live"] = live
        s["askCode"] = self.editor.code
        s["onLine"] = self.editor.line
        s["onRun"] = self.editor.lock
        self.editor.lock(False)
        self.lab = rp.RP.labScreen(self.dom_nodes["screen"], s)
        self.on_robot = live is not None

    def _simulator(self):
        self._screen(None)

    def _gone(self, d):
        n = self.dom_nodes
        self._halt()
        if self.lab is not None:
            self.lab.dispose()
        if d.get("gone"):
            state.store_set("rp_team", None)
        n["gone_say"].textContent = d.get("error") or ""
        dom.show(n["team_part"], False)
        dom.show(n["gone_part"], True)

    def _draw(self):
        v, n = self.view, self.dom_nodes
        L = v["lesson"]
        n["team"].textContent = v["team"]
        n["klass"].textContent = v["class_name"]
        n["lesson"].textContent = "Lesson %d: %s" % (L["n"], L["title"])
        n["aim"].textContent = L["aim"]
        n["safety"].textContent = L.get("safety") or ""
        dom.show(n["stopped"], bool(v["stop"]))
        got = v["progress"].get(str(L["n"])) or []
        html = "".join('<label class="rpn-check"><input type="checkbox" data-do="task" data-id="%s" data-key="%s"%s><span>%s</span></label>' % (
            dom.esc(t["id"]), dom.esc(t["id"]), " checked" if t["id"] in got else "", dom.esc(t["text"])) for t in L.get("tasks") or [])
        if getattr(self, "_tasks", None) != html:
            self._tasks = html
            dom.keep(n["tasks"], lambda: dom.put(n["tasks"], html))
        r = v["robot"]
        dom.show(n["robot_part"], bool(r) or self.on_robot)
        if r:
            n["robot_say"].textContent = "Your teacher gave you %s. It is %s." % (r["name"], "stopped by your teacher" if r["held"] else "online" if r["online"] else "offline: is its switch on?")
        n["to_robot"].hidden = self.on_robot or not r
        n["to_sim"].hidden = not self.on_robot

    def _tick(self):
        if window.document.hidden or self.view is None:
            return
        d = state.call_quiet("team_get", self.token)
        if not d or self._timer is None:
            return
        if not d.get("ok"):
            if d.get("gone"):
                self._gone(d)
            return
        was, self.view = self.view, d["view"]
        if self.view["stop"] and not was["stop"]:
            self.lab.stop("teacher")
        if self.on_robot and not self.view["robot"]:
            self._simulator()
            state.toast("Your teacher took the robot back.")
        self._draw()

    def _do(self, what, ident, el):
        if what == "task":
            d = anvil.server.call("team_task", self.token, ident, bool(el.checked))
        elif what == "hand_in":
            d = anvil.server.call("team_program", self.token, str(self.editor.code()))
            if d.get("ok"):
                state.toast("Your teacher can see it now.", "ok")
        elif what == "example":
            self.editor.setCode(self.view["lesson"].get("code") or "")
            return
        elif what == "to_robot":
            d = anvil.server.call("team_drive", self.token)
            if d.get("ok"):
                o = anvil.server.call("drive_open", None, d["pass_token"])
                if not o.get("ok"):
                    state.toast(o.get("error") or "", "error")
                    return
                live = rp.js_value({"name": d["robot"], "calib": d["calib"], "limit_s": 180})
                live["connect"] = rp.RP.liveConnect(rp.js_value({"pass": d["pass_token"], "pilot": self.view["team"], "ice": o.get("ice_servers")}))
                self._screen(live)
                self._draw()
                return
        elif what == "to_sim":
            self._simulator()
            self._draw()
            return
        elif what == "leave":
            if confirm("Your ticks and your handed-in program stay with your teacher. To come back you need a new team name.", title="Leave the team?",
                       buttons=[("Cancel", False), ("Leave", True)], role="app-dialog"):
                state.store_set("rp_team", None)
                router.go("join")
            return
        else:
            return
        if d.get("ok"):
            self.view = d["view"]
            self._draw()
        elif d.get("gone"):
            self._gone(d)
        else:
            state.toast(d.get("error") or "That didn't work.", "error")

    def _halt(self):
        if self._timer is not None:
            window.clearInterval(self._timer)
            self._timer = None

    def leave(self):
        self._halt()
        if self.lab is not None:
            self.lab.dispose()
