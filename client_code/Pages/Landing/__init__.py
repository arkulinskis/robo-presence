from anvil import *
import anvil.js

from ._anvil_designer import LandingTemplate
from ... import rp, state

# The app's video on the Addanapp YouTube channel (APP_MAKER/youtube/manifest.json), shown in the Watch section.
YT_VIDEO = "pQIaK50iWAY"
# The step-by-step how-to video (APP_MAKER/youtube/watch_both.py), the second frame in the Watch section.
YT_HOWTO = "NnJ4ZB52ac4"


class Landing(LandingTemplate):
    """#landing (Persuade; also "About" for members): the workbench as the first screen (RP.bench: put parts on a robot and
    drive it), how it works, "your robot tells the cockpit what it has", stopping, questions, the Watch section (YouTube). Static copy
    lives in the template; members get "Open your garage" instead of "Start your garage"."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self._bench = rp.loose(None)
        self.dom_nodes["still"].innerHTML = rp.art("orange", pan=14, tilt=6, eyes="on")
        if state.me():
            state.set_attr(self.hero_cta, "href", "#garage")
            anvil.js.get_dom_node(self.hero_cta).innerHTML = '<i class="ic ic-robot"></i>Open your garage'
            state.set_attr(self.band_cta, "href", "#garage")
            anvil.js.get_dom_node(self.band_cta).textContent = "Open your garage"
        self.dom_nodes["yt_cover"].addEventListener("click", self._play)
        self.dom_nodes["yt_cover_howto"].addEventListener("click", self._play_howto)

    @handle("", "show")
    def form_show(self, **event_args):
        if self._bench is None:
            self._bench = rp.RP.bench(self.dom_nodes["bench"])

    def leave(self):
        if self._bench is not None:
            self._bench.stop()
            self._bench = None

    def _play(self, event):
        """Swap the video's cover for YouTube's player (privacy-enhanced); nothing loads from YouTube before this click."""
        self.dom_nodes["yt_frame"].innerHTML = (
            '<iframe src="https://www.youtube-nocookie.com/embed/' + YT_VIDEO + '?autoplay=1&rel=0&playsinline=1" '
            'title="Add a Robot video" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen '
            'referrerpolicy="strict-origin-when-cross-origin"></iframe>')


    def _play_howto(self, event):
        """Swap the how-to video's cover for YouTube's player (privacy-enhanced); nothing loads from YouTube before this click."""
        self.dom_nodes["yt_frame_howto"].innerHTML = (
            '<iframe src="https://www.youtube-nocookie.com/embed/' + YT_HOWTO + '?autoplay=1&rel=0&playsinline=1" '
            'title="Add a Robot how-to video" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen '
            'referrerpolicy="strict-origin-when-cross-origin"></iframe>')