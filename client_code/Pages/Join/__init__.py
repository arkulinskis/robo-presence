from anvil import *

from ._anvil_designer import JoinTemplate
from ... import router, state


class Join(JoinTemplate):
    """#join[/<code>] (anyone): a team joins a class with the teacher's code and a made-up name. The team's secret stays in this browser."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        state.set_control_attr(self.code_box, "maxlength", 9)
        state.set_control_attr(self.code_box, "autocomplete", "off")
        state.set_control_attr(self.name_box, "maxlength", 20)
        state.set_control_attr(self.name_box, "autocomplete", "off")
        self.code_box.text = args[0] if args else ""
        self.old_part.visible = bool(state.store_get("rp_team"))
        self.klass_label.text = ""
        state.live(self.klass_label)
        if args:
            self._look()

    def _look(self):
        d = state.call_quiet("join_info", self.code_box.text or "")
        self.klass_label.text = "" if not d else "Class: %s" % d["name"] if d.get("ok") else d.get("error") or ""

    @handle("code_box", "lost_focus")
    def code_box_lost_focus(self, **event_args):
        if (self.code_box.text or "").strip():
            self._look()

    @handle("name_box", "pressed_enter")
    def name_box_pressed_enter(self, **event_args):
        self.join_button_click()

    @handle("join_button", "click")
    def join_button_click(self, **event_args):
        d = state.call("team_join", self.code_box.text or "", self.name_box.text or "")
        if d:
            state.store_set("rp_team", d["token"])
            router.go("team")
