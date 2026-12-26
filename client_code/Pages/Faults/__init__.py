from anvil import *
import anvil.server

from ._anvil_designer import FaultsTemplate
from ... import dom, router, rp, state


class Faults(FaultsTemplate):
    """#faults[/<robot id>] (anyone): what you see, then three checks with a drawing each, easiest first. With one of your robots
    in the address, the faults of parts it doesn't have are left out."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        n = self.dom_nodes
        faults = anvil.server.call("handbook")["faults"]
        if args and state.me():
            d = anvil.server.call("get_robot", args[0])
            if d.get("ok"):
                r = d["robot"]
                m = r.get("manifest") or {}
                have = [p.get("type") for p in (m.get("controls") or []) + (m.get("sensors") or [])]
                faults = [f for f in faults if f["part"] not in ("drive", "servo", "distance", "say", "gauge") or f["part"] in have]
                dom.put(n["who"], 'Only what fits %s. <a href="#faults">Show all faults</a> · <a href="%s">Back to the robot</a>'
                        % (dom.esc(r["name"]), dom.esc(router.href("robot", r["id"], "workshop"))))
        dom.put(n["list"], "".join(
            '<details class="rpn-fault"%s><summary>%s</summary><div class="rpn-three">%s</div></details>' % (
                " open" if i == 0 else "", dom.esc(f["title"]),
                "".join('<div>%s<h3>%d. %s</h3><p>%s</p></div>' % (str(rp.RP.drawing(c["draw"])), j + 1, dom.esc(c["q"]), dom.esc(c["a"]))
                        for j, c in enumerate(f["checks"])))
            for i, f in enumerate(faults)))
