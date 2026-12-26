import json

from anvil import *
import anvil.server
from anvil.js import window

from ._anvil_designer import CourseTemplate
from ... import dom, router, rp, state

HOW = {"hand": "by hand", "code": "with a program"}
START = "# Your way through this week's course\n# distance() tells how far the next wall is\nwhile distance() > 25:\n    forward(10)\nleft(90)\n"


class Course(CourseTemplate):
    """#course (anyone): one maze a week, the same for everybody, drawn from the week's name by a fixed rule (server_code/Course.py).
    The page records the steering; the server drives it again and keeps ITS time. #course/plan[/<week>]: the floor plan to print."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        n = self.dom_nodes
        self.lab = rp.loose(None)
        self.editor = rp.loose(None)
        self.done = rp.loose(None)
        self.who = state.store_get("rp_course_who")
        if not self.who:
            self.who = str(window.crypto.randomUUID()).replace("-", "")
            state.store_set("rp_course_who", self.who)
        self.d = anvil.server.call("course_get", str(self.who))
        self.weeks = [{"week": self.d["week"], "maze": self.d["maze"], "board": self.d["board"]}] + self.d["old"]
        plan = bool(args) and args[0] == "plan"
        dom.show(n["play_part"], not plan)
        dom.show(n["plan_part"], plan)
        dom.actions(n["page"], self._do)
        if plan:
            w = next((x for x in self.weeks if len(args) > 1 and x["week"] == args[1]), self.weeks[0])
            self.week = w
            n["plan_title"].textContent = "Floor plan, week %s" % w["week"].split("-W")[-1]
            dom.put(n["plan"], str(rp.RP.floorPlan(rp.js_value(w["maze"]), "Add a Robot, week " + w["week"])))
            return
        self.week = self.weeks[0]
        dom.put(n["weeks"], "".join('<option value="%s">%s</option>' % (dom.esc(w["week"]), "This week" if i == 0 else "Week %s, to practise" % dom.esc(w["week"].split("-W")[-1]))
                                    for i, w in enumerate(self.weeks)))
        n["ends"].textContent = "The next one comes on %s, your time." % rp.fmt_dt(self.d["ends"])
        dom.show(n["finish_part"], False)
        dom.show(n["editor_part"], False)
        self._board()

    @handle("", "show")
    def form_show(self, **event_args):
        if self.lab is None and not self.dom_nodes["play_part"].hidden:
            self._make(False)

    def _make(self, with_code):
        n = self.dom_nodes
        if self.lab is not None:
            self.lab.dispose()
        s = rp.js_value({"arena": self.week["maze"], "course": True, "output": with_code})
        s["onStart"] = self._start
        s["onFinish"] = self._finish
        if with_code:
            if self.editor is None:
                o = rp.js_value({"code": str(state.store_get("rp_course_code") or START), "view": "text"})
                o["onCode"] = lambda t: state.store_set("rp_course_code", t)
                self.editor = rp.RP.codeEditor(n["editor"], o)
            s["askCode"] = self.editor.code
            s["onLine"] = self.editor.line
            s["onRun"] = self.editor.lock
        self.lab = rp.RP.labScreen(n["screen"], s)

    def _start(self):
        self.done = None
        dom.show(self.dom_nodes["finish_part"], False)
        if self.week["week"] != self.d["week"]:
            return True  # an old week is for practice: no ticket, no time on the board
        d = anvil.server.call_s("course_start")
        self.ticket = d.get("ticket") if d.get("ok") else None
        return bool(self.ticket)

    def _finish(self, log, ms, how):
        n = self.dom_nodes
        if self.week["week"] != self.d["week"]:
            return
        self.done = {"log": json.loads(log), "how": how}
        n["finish_say"].textContent = "%s, driven %s. Put it on the board?" % (str(rp.RP.time(ms)), HOW.get(how, how))
        n["team"].value = state.store_get("rp_course_team") or ""
        dom.show(n["finish_part"], True)

    def _board(self):
        b = self.week["board"]
        self.dom_nodes["board_title"].textContent = "Best times this week" if self.week is self.weeks[0] else "Best times that week"
        dom.put(self.dom_nodes["board"], "".join(
            '<li class="%s"><span>%d.</span><span>%s <small>%s%s</small></span><span class="ms">%s</span></li>' % (
                "me" if r.get("me") else "", r["place"], dom.esc(r["name"]), HOW.get(r["how"], ""),
                ", %s" % state.plural(r["bumps"], "bump") if r["bumps"] else "", str(rp.RP.time(r["ms"]))) for r in b)
            or '<li><span></span><span>Nobody yet. Yours could be the first.</span></li>')

    def _do(self, what, ident, el):
        n = self.dom_nodes
        if what == "week":
            self.week = next(w for w in self.weeks if w["week"] == str(el.value))
            self.lab.reset(rp.js_value(self.week["maze"]))
            dom.show(n["finish_part"], False)
            self._board()
        elif what == "mode":
            code = ident == "code"
            for b in list(rp.loose(n["modes"].querySelectorAll("button"))):
                b.setAttribute("aria-pressed", "true" if b.getAttribute("data-id") == ident else "false")
            dom.show(n["editor_part"], code)
            self._make(code)
        elif what == "send" and self.done:
            name = str(n["team"].value)
            d = state.call("course_finish", self.ticket, name, self.done["log"], self.done["how"], str(self.who))
            if d:
                state.store_set("rp_course_team", name)
                self.done = None
                self.weeks[0]["board"] = d["board"]
                dom.show(n["finish_part"], False)
                self._board()
                state.toast("The server drove it again: %s.%s" % (str(rp.RP.time(d["ms"])), "" if d["best"] else " Your earlier time was better, so that one stays."), "ok")
        elif what == "print":
            window.print()
        elif what == "plan":
            router.go("course", "plan", self.week["week"])

    def leave(self):
        if self.lab is not None:
            self.lab.dispose()
