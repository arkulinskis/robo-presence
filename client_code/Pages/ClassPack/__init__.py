import json

from anvil import *
import anvil.server
from anvil.js import window

from ._anvil_designer import ClassPackTemplate
from ... import dom, lifetime, router, rp, state


class ClassPack(ClassPackTemplate):
    """#class (anyone sees what it is; teachers see their classes) and #class/<id>: one class. The code for the board, the
    fleet (every team, what it did, its robot), one button that stops everything, the lessons, the marking sheet, the end.
    It asks the server every 4 s and redraws only the part that changed, never under somebody's hands."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        n = self.dom_nodes
        self.id = args[0] if args and state.me() else None
        self.k = rp.loose(None)
        self._timer = None
        self._seen: dict = {}
        self.lessons = anvil.server.call("lessons_list")
        dom.actions(n["page"], self._do)
        dom.show(n["one_part"], False)
        dom.show(n["list_part"], not self.id)
        dom.show(n["about_part"], not self.id)
        if self.id:
            d = anvil.server.call("class_get", self.id)
            if not d.get("ok"):
                state.toast(d.get("error") or "", "error")
                self.id = None
                dom.show(n["list_part"], True)
                dom.show(n["about_part"], True)
            else:
                self.k = d["klass"]
                dom.show(n["one_part"], True)
                self._draw()
                if self.k["state"] == "open":
                    self._timer = window.setInterval(self._tick, 4000)
        if not self.id:
            self._list()

    # ---- all classes
    def _list(self):
        n = self.dom_nodes
        L = self.lessons
        dom.show(n["guest_part"], not state.me())
        dom.show(n["mine_part"], bool(state.me()))
        if state.me():
            d = anvil.server.call("classes_list")
            rows = d.get("classes") or []
            n["mine_say"].textContent = d.get("error") or ("" if rows else "No class yet. Give it a name and you get a code for the board.")
            dom.put(n["classes"], "".join(
                '<li><a href="%s"><b>%s</b></a> · %s · %s</li>' % (dom.esc(router.href("class", c["id"])), dom.esc(c["name"]), state.plural(c["teams"], "team"),
                                                                   "code <span class='rpn-pin'>%s</span>" % dom.esc(c["code"]) if c["state"] == "open" else "ended") for c in rows))
        dom.put(n["lessons"], "".join(
            '<li><a href="#lesson/%d"><b>%d. %s</b></a> · %d minutes%s<br>%s</li>' % (
                x["n"], x["n"], dom.esc(x["title"]), x["minutes"], "" if x["full"] else " · in the Class Pack", dom.esc(x["aim"])) for x in L["lessons"]))
        dom.put(n["marks_about"], "".join("<li><b>%s</b><br>%s</li>" % (dom.esc(m["title"]), dom.esc(m["text"])) for m in L["marks"]))
        s = lifetime.status()
        sell = lifetime.gate_on() and not lifetime.unlocked()
        dom.show(n["buy_part"], sell)
        n["price"].textContent = "Class Pack: $%s once per teacher." % (s.get("price") or 59)
        parts = anvil.server.call("handbook")["parts"]
        dom.put(n["shopping"], "".join('<tr><td class="n">%s</td><td><b>%s</b></td><td>%s</td></tr>' % (a, dom.esc(b), dom.esc(c)) for a, b, c in
                                       [("%d ×" % (p["n"] * 8), p["what"], "%s for one, %d per robot" % (p["price"], p["n"])) for p in parts] +
                                       [("%d ×" % e["n"], e["what"], e["note"]) for e in L["extras"][1:]]))

    # ---- one class
    def _part(self, name, html):
        """Redraw one part only when it changed and nobody is typing in it."""
        node = self.dom_nodes[name]
        el = window.document.activeElement
        if self._seen.get(name) == html or (el and node.contains(el) and str(el.tagName) in ("SELECT", "INPUT", "TEXTAREA")):
            return
        self._seen[name] = html
        dom.keep(node, lambda: dom.put(node, html))

    def _draw(self):
        k, n = self.k, self.dom_nodes
        open_ = k["state"] == "open"
        n["title"].textContent = k["name"]
        n["code"].textContent = k["code"]
        dom.show(n["join_part"], open_)
        dom.show(n["ended_part"], not open_)
        dom.show(n["end_button"], open_)
        dom.show(n["delete_button"], not open_)
        n["stop_button"].hidden = not open_ or k["stop"]
        n["free_button"].hidden = not open_ or not k["stop"]
        self._part("stop_say", '<p class="rpn-say bad"><b>Everything is stopped.</b> The robots drop their pilots at their next check-in, one to three seconds. '
                   'A robot without Wi-Fi stops by itself after 12 seconds at most.</p>' if k["stop"] else "")
        L = self.lessons["lessons"]
        cur = next((x for x in L if x["n"] == k["lesson"]), L[0])
        self._part("lesson", "".join('<button type="button" data-do="lesson" data-id="%d" data-key="l%d" aria-pressed="%s">%d. %s</button>' % (
            x["n"], x["n"], "true" if x["n"] == k["lesson"] else "false", x["n"], dom.esc(x["title"])) for x in L))
        n["lesson_link"].setAttribute("href", "#lesson/%d" % cur["n"])
        tasks = [t["id"] for t in cur.get("tasks") or []]
        rows = []
        for t in k["teams"]:
            got = t["progress"].get(str(k["lesson"])) or []
            r = t["robot"]
            opts = '<option value="">No robot</option>' + "".join('<option value="%s"%s>%s%s</option>' % (
                dom.esc(x["id"]), " selected" if r and r["id"] == x["id"] else "", dom.esc(x["name"]), "" if x["online"] else " (offline)") for x in k["robots"])
            say = "" if not r else ("Stopped" if r["held"] else "Driving now" if r["moving"] else "Connected" if r["live"] else "Online" if r["online"] else "Offline")
            rows.append(
                '<div class="rpn-team"><h3>%s</h3><div><span class="rpn-dots" role="img" aria-label="%d of %d tasks done">%s</span><small>%s</small></div>'
                '<div>%s</div><div class="rpn-row">%s%s</div></div>' % (
                    dom.esc(t["name"]), len([x for x in tasks if x in got]), len(tasks), "".join('<i class="%s"></i>' % ("on" if x in got else "") for x in tasks),
                    "Here now" if t["here"] else "Away",
                    ('<select class="rpn-in" data-do="assign" data-id="%s" data-key="r%s" aria-label="Robot of %s">%s</select><small>%s</small>' % (
                        dom.esc(t["id"]), dom.esc(t["id"]), dom.esc(t["name"]), opts, say) if open_ and k["robots"] else ""),
                    '<button type="button" class="ui-btn sm" data-do="program" data-id="%s" data-key="p%s">Program</button>' % (dom.esc(t["id"]), dom.esc(t["id"])) if t["program"] else "",
                    '<button type="button" class="ui-btn ghost sm" data-do="remove" data-id="%s" data-key="x%s" aria-label="Remove %s">Remove</button>' % (
                        dom.esc(t["id"]), dom.esc(t["id"]), dom.esc(t["name"])) if open_ else ""))
        self._part("teams", "".join(rows) or "<p>No team has joined yet. Write the code on the board and give out the address.</p>")
        n["teams_title"].textContent = "Teams (%d of %d)" % (len(k["teams"]), k["max_teams"])
        dom.show(n["marks_part"], bool(k["teams"]))
        dom.show(n["marks_buy"], not k["pack"])
        dom.show(n["marks_table"], bool(k["pack"]))
        dom.show(n["print_marks"], bool(k["pack"]))
        if k["pack"]:
            head = "<tr><th>Team</th>%s<th>Sum</th><th>Note</th></tr>" % "".join("<th>%s</th>" % dom.esc(m["title"]) for m in self.lessons["marks"])
            body = ""
            for t in k["teams"]:
                m = t["marks"]
                cells = "".join('<td><select class="rpn-in" data-do="mark" data-id="%s|%s" data-key="m%s%s" aria-label="%s, %s">%s</select></td>' % (
                    dom.esc(t["id"]), q["id"], dom.esc(t["id"]), q["id"], dom.esc(t["name"]), dom.esc(q["title"]),
                    '<option value=""></option>' + "".join('<option%s>%d</option>' % (" selected" if m.get(q["id"]) == i else "", i) for i in range(5)))
                    for q in self.lessons["marks"])
                body += '<tr><td><b>%s</b></td>%s<td>%s</td><td><input class="rpn-in" data-do="note" data-id="%s" data-key="n%s" maxlength="300" value="%s" aria-label="Note about %s"></td></tr>' % (
                    dom.esc(t["name"]), cells, sum(m.get(q["id"]) or 0 for q in self.lessons["marks"]), dom.esc(t["id"]), dom.esc(t["id"]), dom.esc(m.get("note") or ""), dom.esc(t["name"]))
            self._part("marks", head + body)

    def _tick(self):
        if window.document.hidden or not self.k:
            return
        d = state.call_quiet("class_get", self.k["id"])
        if d and d.get("ok") and self._timer is not None:
            self.k = d["klass"]
            self._draw()

    def _act(self, fn, *args):
        d = anvil.server.call(fn, self.k["id"], *args)
        if not d.get("ok"):
            if d.get("need_pack"):
                lifetime.offer("Class Pack")
            else:
                state.toast(d.get("error") or "That didn't work.", "error")
            self._seen.clear()
            self._draw()
            return False
        self.k = d["klass"]
        self._draw()
        return True

    def _do(self, what, ident, el):
        n = self.dom_nodes
        if what == "create":
            d = anvil.server.call("class_create", str(n["name"].value))
            if d.get("ok"):
                router.go("class", d["klass"]["id"])
            elif d.get("need_pack"):
                lifetime.offer("Class Pack")
            else:
                state.toast(d.get("error") or "", "error")
        elif what == "buy":
            if not state.me():
                router.remember_after("#class")
                router.go("auth", "signup")
                return
            lifetime.offer("Class Pack")
        elif what == "copy":
            loc = window.location
            rp.copy(str(loc.origin) + str(loc.pathname) + "#join/" + self.k["code"], "The link")
        elif what == "stop":
            self._act("class_stop", True)
        elif what == "free":
            self._act("class_stop", False)
        elif what == "lesson":
            self._act("class_lesson", int(ident))
        elif what == "assign":
            if self._act("team_assign", ident, str(el.value) or None) and el.value:
                state.toast("They can drive it now. One adult at the switch, please.", "ok")
        elif what == "remove":
            t = next((x for x in self.k["teams"] if x["id"] == ident), None)
            if t and confirm("Their page stops working at once. They can join again with the code.", title="Remove %s?" % t["name"],
                             buttons=[("Cancel", False), ("Remove", True)], role="app-dialog"):
                self._act("team_remove", ident)
        elif what == "program":
            t = next((x for x in self.k["teams"] if x["id"] == ident), None)
            if t:
                alert(Label(text=t["program"], role="rpn-listing"), title="Program of %s" % t["name"], buttons=[("Close", None)], role="app-dialog")
        elif what == "mark":
            team, m = ident.split("|")
            self._act("team_mark", team, {m: int(el.value) if str(el.value) else None})
        elif what == "note":
            self._act("team_mark", ident, {"note": str(el.value)})
        elif what == "end":
            if confirm("Every team's page, every pass and every drive stops now. Names, tasks and marks stay for you until you delete the class.",
                       title="End this class?", buttons=[("Cancel", False), ("End class", True)], role="app-dialog"):
                if self._act("class_end"):
                    self._halt()
        elif what == "delete":
            if confirm("Team names, tasks, programs and marks are deleted for good.", title="Delete this class?",
                       buttons=[("Cancel", False), ("Delete", True)], role="app-dialog"):
                if state.call("class_delete", self.k["id"]):
                    router.go("class")
        elif what == "print":
            window.print()

    def _halt(self):
        if self._timer is not None:
            window.clearInterval(self._timer)
            self._timer = None

    def leave(self):
        self._halt()
