from anvil import *
import anvil.server
from anvil.js import window

from ._anvil_designer import ReferenceTemplate
from ... import dom, router, rp, state


class Reference(ReferenceTemplate):
    """#reference (anyone): the one build this site recommends, with every part, wire, voltage and source. It says at the top
    that nobody has built it yet, until an owner's seven-day log is confirmed by an admin (Workshop.reference_confirm)."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        n = self.dom_nodes
        d = anvil.server.call("handbook")
        t = d.get("tested")
        if t:
            dom.put(n["status"], '<div class="rpn-say good"><p><b>Built and tested by %s.</b> %s drove on %d days, and every fault was written down. The log is at the end of this page.</p></div>'
                    % (dom.esc(t["maker"]), dom.esc(t["name"]), t["days"]))
        else:
            dom.put(n["status"], '<div class="rpn-say"><p><b>Not yet built and tested by us.</b> The parts were chosen from datasheets and the code was tested in software. '
                                 'Nobody has driven this exact robot. The two lists below say what was checked and what wasn\'t.</p></div>')
        dom.put(n["software"], dom.ul(d["software"], "rpn-list rpn-tick"))
        dom.show(n["untested_part"], not t)
        dom.put(n["untested"], dom.ul(d["untested"], "rpn-list rpn-not"))
        dom.put(n["parts"], "".join(
            '<tr><td class="n">%d ×</td><td><b>%s</b></td><td>%s</td><td class="n">%s</td><td class="rpn-src">%s</td></tr>'
            % (p["n"], dom.esc(p["what"]), dom.esc(p["spec"]), dom.esc(p["price"]), dom.link(p.get("source"))) for p in d["parts"]))
        dom.put(n["power"], "".join("<li><b>%s</b><br>%s</li>" % (dom.esc(p["title"]), dom.esc(p["text"])) for p in d["power"]))
        dom.put(n["pins"], "".join('<tr><td><b>%s</b></td><td>%s</td><td class="rpn-pin">%s</td></tr>'
                                   % (dom.esc(p["label"]), dom.esc(p["wire"]), dom.esc(p["to"])) for p in d["pins"]))
        dom.put(n["safety"], dom.ul(d["safety"]))
        dom.put(n["filming"], dom.ul(d["filming"]))
        dom.put(n["sources"], "".join("<li>%s</li>" % dom.link(s) for s in d["sources"]))
        n["checked"].textContent = "Prices and datasheets were looked up on %s." % d["checked"]
        dom.show(n["log_part"], bool(t))
        if t:
            dom.put(n["log"], "".join(
                '<div class="rpn-day"><b>%s</b><div><p>%d minutes of driving.%s%s%s</p><div class="rpn-pics">%s</div></div></div>' % (
                    dom.esc(state.short_date(e["day"])), e.get("minutes") or 0,
                    " <b>Fault:</b> " + dom.lines(e["fault"]) if e.get("fault") else " No fault.",
                    " <b>Fix:</b> " + dom.lines(e["fix"]) if e.get("fix") else "", " " + dom.lines(e["note"]) if e.get("note") else "",
                    "".join('<img src="%s" alt="The robot on day %d" loading="lazy">' % (dom.esc(u), i + 1) for u in e.get("photos") or []))
                for i, e in enumerate(t["log"])))
        dom.actions(n["page"], self._do)
        self._view = rp.loose(None)

    @handle("", "show")
    def form_show(self, **event_args):
        if self._view is None:
            self._view = rp.RP.robotView(self.dom_nodes["model"], rp.js_value({"board": "pi", "parts": [
                {"id": "drive", "type": "drive"}, {"id": "pan", "type": "servo", "group": "head"}, {"id": "distance", "type": "distance"}]}), "orange")

    def _do(self, what, ident, el):
        if what == "print":
            window.print()
        elif what == "build":
            if not state.me():
                router.remember_after("#reference")
                router.go("auth", "signup")
                return
            d = state.call("create_robot", "Reference robot", "pi", "orange")
            if d:
                state.toast("Reference robot is in your garage, with its parts and pins. Tick off the wiring here.", "ok")
                router.go("robot", d["robot"]["id"], "workshop")

    def leave(self):
        if self._view is not None:
            self._view.stop()
