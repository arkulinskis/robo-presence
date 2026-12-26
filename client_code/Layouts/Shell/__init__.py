import datetime

from anvil import *
import anvil.js
from anvil.js import window

from ._anvil_designer import ShellTemplate
from ... import auth, lifetime, router, state

THEMES = ["auto", "light", "dark"]


class Shell(ShellTemplate):
    """The frame around every page: header (menu for members, Sign in / Get started for visitors), the account menu,
    the footer and the phone tab bar. Pages use it with <anvil-form layout="Robo_Presence.Layouts.Shell">.

    Anvil keeps ONE Shell while pages come and go (open_form only swaps the "content" slot when the layout matches),
    so everything that depends on who is signed in or which page is open is drawn in refresh(), which router.show()
    calls after every page change. Never only in __init__."""

    def __init__(self, **properties):
        super().__init__(**properties)
        self.copyright_label.text = "© %d Add a Robot" % datetime.date.today().year
        self._outside = anvil.js.report_exceptions(self._close_menu_outside)
        self._keys = anvil.js.report_exceptions(self._key)
        self._bar: dict = {"live": [], "held": [], "timer": None, "who": None}
        self.dom_nodes["stop_button"].addEventListener("click", anvil.js.report_exceptions(self._stop_robots))
        self.dom_nodes["free_button"].addEventListener("click", anvil.js.report_exceptions(self._free_robots))
        self._space = anvil.js.report_exceptions(self._stop_key)
        self._look = anvil.js.report_exceptions(self._watch)
        self.refresh("")

    def refresh(self, page):
        me = state.me()
        self.classes.update({"signed-in": bool(me), "signed-out": not me})
        node = anvil.js.get_dom_node(self)
        shell = node if node.classList.contains("ui-shell") else node.querySelector(".ui-shell")
        if shell:  # page-<name> on the frame, for page-wide rules (the landing page clips its sideways art)
            for c in [c for c in str(shell.className).split() if c.startswith("page-")]:
                shell.classList.remove(c)
            shell.classList.add("page-" + (page or "none"))
        self.member_actions.visible = bool(me)
        self.guest_actions.visible = not me and page != "auth"
        self.tabbar.visible = bool(me)
        self.menu.visible = False
        state.set_attr(self.brand, "href", "#garage" if me else "#landing")
        links = router.nav_links(page)  # guests see Test drive and Guide too
        self.nav_panel.items = links
        self.tab_panel.items = [x for x in links if x["page"] in router.TABBAR] if me else []
        self.tab_profile.classes["on"] = page == "profile"
        if me:
            self.avatar_button.text = state.initials(me.get("name"))
            self.menu_name.text = me.get("name") or ""
            self.menu_email.text = me.get("email") or ""
            self.admin_link.visible = bool(me.get("is_admin"))
            self.lifetime_link.visible = lifetime.gate_on() and not lifetime.unlocked()
        self._show_theme()
        who = me.get("id") if me else None
        if who != self._bar["who"] or page in ("robot", "garage"):
            self._bar["who"] = who
            self._soon(300)

    # ---- the stop bar: on every page while a robot of yours moves, or is held (server_code/Stops.py)
    def _soon(self, ms):
        if self._bar["timer"] is not None:
            window.clearTimeout(self._bar["timer"])
        self._bar["timer"] = window.setTimeout(self._look, ms)

    def _watch(self):
        self._bar["timer"] = None
        if not state.me():
            self._draw_bar([], False)
            return
        if window.document.hidden:
            self._soon(4000)
            return
        d = state.call_quiet("robots_live")
        if not isinstance(d, dict) or not d.get("ok"):
            self._soon(15000)
            return
        self._draw_bar(d["robots"], True)
        if d["any"]:
            self._soon(3000 if d["robots"] else 6000 if d["online"] else 30000)

    def _draw_bar(self, robots, on):
        n = self.dom_nodes
        live = [r for r in robots if r["live"] and not r["held"]]
        held = [r for r in robots if r["held"]]
        self._bar["live"], self._bar["held"] = live, held
        bar = n["stopbar"]
        bar.hidden = not (live or held)
        bar.classList.toggle("held", bool(held) and not live)
        n["stop_button"].hidden = not live
        n["free_button"].hidden = not held or bool(live)
        names = ", ".join(r["name"] for r in (live or held))
        text = ""
        if live:
            moving = [r for r in live if r["moving"]]
            text = "%s %s." % (", ".join(r["name"] for r in moving) if moving else names,
                               ("is moving" if len(moving) == 1 else "are moving") if moving else ("has a pilot" if len(live) == 1 else "have pilots"))
        elif held:
            text = "%s %s stopped. Nobody can drive until you allow it." % (names, "is" if len(held) == 1 else "are")
        if str(n["stop_text"].textContent) != text:
            n["stop_text"].textContent = text

    def _stop_robots(self, event):
        ids = [r["id"] for r in self._bar["live"]]
        d = state.call_quiet("robots_stop", ids)
        if d and d.get("ok"):
            state.toast("Stop sent. It reaches the robot in about one to three seconds. Close to it? Use its switch.", "ok")
        else:
            state.toast("The stop didn't get through. Use the switch on the robot. Without a signal it stops by itself.", "error")
        self._soon(50)

    def _free_robots(self, event):
        if state.call("robots_release", [r["id"] for r in self._bar["held"]]):
            self._soon(50)

    def _stop_key(self, event):
        """Space stops, as in the cockpit, unless somebody types or presses a button with it."""
        if getattr(event, "key", None) != " " or not self._bar["live"] or event.defaultPrevented:
            return
        if event.target.closest("input, textarea, select, button, a, summary, [contenteditable]"):
            return
        event.preventDefault()
        self._stop_robots(event)

    def lifetime_click(self, event):
        self.menu.visible = False
        lifetime.offer("Class Pack")

    # ---- account menu
    @handle("avatar_button", "click")
    def avatar_button_click(self, **event_args):
        self.menu.visible = not self.menu.visible

    def _close_menu_outside(self, event):
        if self.menu.visible and not event.target.closest(".anvil-role-avatar, .ui-menu .ui-seg"):
            self.menu.visible = False

    def _key(self, event):
        if getattr(event, "key", None) == "Escape":
            self.menu.visible = False

    @handle("", "show")
    def form_show(self, **event_args):
        window.document.addEventListener("click", self._outside, True)
        window.document.addEventListener("keydown", self._keys)
        window.document.addEventListener("keydown", self._space)
        self._soon(300)

    @handle("", "hide")
    def form_hide(self, **event_args):
        window.document.removeEventListener("click", self._outside, True)
        window.document.removeEventListener("keydown", self._keys)
        window.document.removeEventListener("keydown", self._space)
        if self._bar["timer"] is not None:
            window.clearTimeout(self._bar["timer"])
            self._bar["timer"] = None

    def theme_click(self, event):
        state.set_theme(event.currentTarget.getAttribute("data-theme-set"))
        self._show_theme()

    def _show_theme(self):
        t = state.theme()
        for name, el in zip(THEMES, [self.theme_auto, self.theme_light, self.theme_dark]):
            el.classes["on"] = name == t

    def feedback_click(self, event):
        self.menu.visible = False
        state.feedback()

    def sign_out_click(self, event):
        auth.sign_out()
        state.toast("Signed out. See you soon!")
        router.go("landing")
