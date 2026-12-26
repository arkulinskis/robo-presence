from anvil import *
import anvil.server
from anvil.js import window

from ._anvil_designer import LessonTemplate
from ... import dom, lifetime, router, state


class Lesson(LessonTemplate):
    """#lesson/<1 to 4> (anyone): one lesson plan, made to be printed. 2 to 4 open with the Class Pack (the server decides)."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        n = self.dom_nodes
        d = anvil.server.call("lessons_list")
        i = int(args[0]) if args and args[0] in ("1", "2", "3", "4") else 1
        x = d["lessons"][i - 1]
        n["title"].textContent = "Lesson %d: %s" % (x["n"], x["title"])
        n["aim"].textContent = "%d minutes. %s" % (x["minutes"], x["aim"])
        dom.put(n["others"], " · ".join('<a href="#lesson/%d"%s>%d. %s</a>' % (y["n"], ' aria-current="page"' if y["n"] == i else "", y["n"], dom.esc(y["title"])) for y in d["lessons"]))
        dom.show(n["full"], bool(x["full"]))
        dom.show(n["locked"], not x["full"])
        dom.actions(n["page"], self._do)
        if not x["full"]:
            return
        dom.put(n["needs"], dom.ul(x["needs"]))
        dom.put(n["plan"], "".join('<tr><td class="n"><b>%d min</b></td><td>%s</td></tr>' % (p["min"], dom.esc(p["text"])) for p in x["plan"]))
        dom.put(n["tasks"], "".join("<li>%s</li>" % dom.esc(t["text"]) for t in x["tasks"]))
        n["code"].textContent = x["code"]
        n["check"].textContent = x["check"]
        n["safety"].textContent = x["safety"]

    def _do(self, what, ident, el):
        if what == "print":
            window.print()
        elif not state.me():
            router.remember_after("#class")
            router.go("auth", "signup")
        else:
            lifetime.offer("Class Pack")
