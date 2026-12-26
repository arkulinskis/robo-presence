from anvil import *
import anvil.server

from ._anvil_designer import SwapsTemplate
from ... import dom

KIND = {"voltage": "Voltage", "driver": "Driver", "pins": "Pins", "settings": "Settings", "parts": "Parts"}


class Swaps(SwapsTemplate):
    """#swaps (anyone): you have another part than the reference build. What else must change, with the datasheet beside it."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        d = anvil.server.call("handbook")
        dom.put(self.dom_nodes["list"], "".join(
            '<section class="rpn-swap"><div><h3>%s</h3><p>instead of the %s. %s</p><p class="rpn-src">%s</p></div><dl>%s</dl></section>' % (
                dom.esc(s["to"]), dom.esc(s["from"]), dom.esc(s["why"]), "<br>".join(dom.link(x) for x in s["src"] if x),
                "".join("<dt>%s</dt><dd>%s</dd>" % (dom.esc(KIND.get(x["kind"], x["kind"].title())), dom.esc(x["text"])) for x in s["do"]))
            for s in d["swaps"]))
        self.dom_nodes["checked"].textContent = "Datasheets were read on %s." % d["checked"]
