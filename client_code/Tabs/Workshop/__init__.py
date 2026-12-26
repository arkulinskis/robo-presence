from anvil import *
import anvil.server
from anvil.js import window

from ._anvil_designer import WorkshopTemplate
from ... import dom, router, rp, state

WORD = {"ok": "Good", "bad": "Look here", "wait": "Later", "cant": "By hand"}


class Workshop(WorkshopTemplate):
    """The robot page's Workshop tab (the owner only): every wiring step to tick, what the software can really tell about it,
    links to programs, patrol and fault finder, and the seven-day test log with photos (server_code/Workshop.py)."""

    def __init__(self, **properties):
        super().__init__(**properties)
        self.page = rp.loose(None)
        self.w = rp.loose(None)
        self._for = None
        dom.actions(self.dom_nodes["tab"], self._do)

    def show_robot(self, page):
        """Called again by every status tick that changed something: reload quietly, but never while somebody types."""
        self.page = page
        el = window.document.activeElement
        if self._for == page.R["id"] and el and self.dom_nodes["tab"].contains(el) and str(el.tagName) in ("INPUT", "TEXTAREA"):
            return
        d = anvil.server.call_s("workshop_get", page.R["id"])
        if not d.get("ok"):
            state.toast(d.get("error") or "", "error")
            return
        first = self._for != page.R["id"]
        self._for = page.R["id"]
        n = self.dom_nodes
        rid = page.R["id"]
        n["code_link"].setAttribute("href", router.href("code", rid))
        n["patrol_link"].setAttribute("href", router.href("patrol", rid))
        n["faults_link"].setAttribute("href", router.href("faults", rid))
        if first:
            n["day"].value = "%04d-%02d-%02d" % self._today()
            dom.show(n["day_part"], False)
        self._draw(d["workshop"])

    def _today(self):
        t = window.eval("new Date()")
        return (int(t.getFullYear()), int(t.getMonth()) + 1, int(t.getDate()))

    def _draw(self, w):
        self.w = w
        n = self.dom_nodes
        self._draw_steps()
        dom.put(n["checks"], "".join('<li class="%s"><b>%s</b>%s</li>' % (c["state"], WORD[c["state"]], dom.esc(c["text"])) for c in w["checks"]))
        c = w["calib"]
        n["calib"].textContent = ("Measured: %s cm and %s degrees a second at the slowest gear." % (c["cm_s"], c["deg_s"]) if c else
                                  "Speed not measured yet. Programs and patrols need it: open the Code page of this robot and use Measure it once.")
        days = len([e for e in w["log"] if (e["minutes"] or 0) > 0])
        n["log_say"].textContent = ("This build carries the public tested mark. Thank you." if w["tested"] else
                                    "Sent in. Somebody reads it before the mark appears." if w["sent"] else
                                    "%d of %d days with driving." % (min(days, w["needed"]), w["needed"]))
        n["send"].hidden = bool(w["sent"] or w["tested"]) or days < w["needed"]
        dom.put(n["log"], "".join(
            '<div class="rpn-day"><b>%s</b><div><p>%d minutes.%s%s%s</p><div class="rpn-pics">%s</div><div class="rpn-row">'
            '<button type="button" class="ui-btn sm" data-do="edit" data-id="%s">Edit</button><button type="button" class="ui-btn sm" data-do="photo" data-id="%s">Add a photo</button>'
            '<button type="button" class="ui-btn ghost sm" data-do="drop_day" data-id="%s" aria-label="Delete %s">Delete</button></div></div></div>' % (
                dom.esc(state.short_date(e["day"])), e["minutes"] or 0, " <b>Fault:</b> " + dom.lines(e["fault"]) if e["fault"] else "",
                " <b>Fix:</b> " + dom.lines(e["fix"]) if e["fix"] else "", " " + dom.lines(e["note"]) if e["note"] else "",
                "".join(self._pic(p) for p in e["photos"]), e["day"], e["day"], e["day"], dom.esc(state.short_date(e["day"]))) for e in w["log"])
            or "<p>No day written down yet.</p>")
        dom.show(n["wiring_part"], bool(w["steps"]))
        dom.show(n["phone_part"], not w["steps"])

    def _pic(self, p):
        return ('<span><button type="button" class="ui-btn sm" data-do="see" data-id="%s">Photo%s</button><button type="button" class="ui-btn ghost sm" data-do="drop_photo" data-id="%s" aria-label="Delete this photo">×</button></span>'
                % (dom.esc(p["id"]), "" if p["status"] == "approved" else " (waits for approval)" if p["status"] == "pending" else " (not public)", dom.esc(p["id"])))

    def _draw_steps(self):
        w, n = self.w, self.dom_nodes
        done = [s for s in w["steps"] if s["id"] in w["wired"]]
        n["wired"].textContent = "%d of %d steps done." % (len(done), len(w["steps"]))
        html, group = "", None
        for s in w["steps"]:
            if s["group"] != group:
                group = s["group"]
                html += "<h3 class='rpn-gap'>%s</h3>" % dom.esc(group)
            html += '<label class="rpn-check"><input type="checkbox" data-do="tick" data-id="%s" data-key="%s"%s><span>%s<small>%s</small></span></label>' % (
                dom.esc(s["id"]), dom.esc(s["id"]), " checked" if s["id"] in w["wired"] else "", dom.esc(s["title"]), dom.esc(s["text"]))
        dom.keep(n["steps"], lambda: dom.put(n["steps"], html))

    def _do(self, what, ident, el):
        rid, n = self.page.R["id"], self.dom_nodes
        d = None
        if what == "tick":
            d = state.call("workshop_tick", rid, ident, bool(el.checked))
            if d:
                self.w["wired"] = d["wired"]
            self._draw_steps()
            return
        if what == "again":
            d = state.call("workshop_get", rid)
        elif what == "add_day":
            for k in ("minutes", "fault", "fix", "note"):
                n[k].value = ""
            dom.show(n["day_part"], True)
            n["minutes"].focus()
            return
        elif what == "edit":
            e = next((x for x in self.w["log"] if x["day"] == ident), None)
            if e:
                n["day"].value = e["day"]
                for k in ("minutes", "fault", "fix", "note"):
                    n[k].value = str(e[k]) if e[k] is not None else ""
                dom.show(n["day_part"], True)
                n["minutes"].focus()
            return
        elif what == "cancel_day":
            dom.show(n["day_part"], False)
            return
        elif what == "save_day":
            d = state.call("log_save", rid, str(n["day"].value), {"minutes": str(n["minutes"].value), "fault": str(n["fault"].value), "fix": str(n["fix"].value), "note": str(n["note"].value)})
            if d:
                dom.show(n["day_part"], False)
                state.toast("Saved.", "ok")
        elif what == "drop_day":
            if confirm("Its photos go too.", title="Delete this day?", buttons=[("Cancel", False), ("Delete", True)], role="app-dialog"):
                d = state.call("log_delete", rid, ident)
        elif what == "send":
            d = state.call("log_send", rid)
            if d:
                state.toast("Sent. Thank you for testing.", "ok")
        elif what == "photo":
            rp.RP.pickPhoto(lambda data, error: self._photo(ident, data, error))
            return
        elif what == "see":
            p = state.call("photo_view", ident)
            if p:
                box = HtmlTemplate(html='<img class="rpn-see" alt="Photo of the robot" src="%s">' % dom.esc(p["src"]))
                alert(box, title="Photo", buttons=[("Close", None)], role="app-dialog", large=True)
            return
        elif what == "drop_photo":
            d = state.call("photo_delete", ident)
        if d and d.get("workshop"):
            self._draw(d["workshop"])

    def _photo(self, day, data, error):
        if error:
            state.toast(error, "error")
            return
        d = state.call("photo_add", self.page.R["id"], "log", data, day)
        if d:
            self._draw(d["workshop"])
            state.toast("Added. Only you see it until it's approved.", "ok")
