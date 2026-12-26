"""Small helpers for the pages that draw lists into their own dom nodes (New Dawn, 2026-12-26).

    dom.esc(x)            text made safe for HTML. EVERY value that a person typed goes through it.
    dom.put(node, html)   replace what a dom node shows
    dom.actions(node, fn) one click handler for a whole page: <button data-do="save" data-id="7"> calls fn("save", "7", element)
    dom.val(node, name)   the value of the field with data-f="name" inside node
    dom.keep(node, draw)  redraw without losing the keyboard focus (elements with data-key)
"""
import anvil.js
from anvil.js import window


def esc(x):
    s = "" if x is None else str(x)
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;")


def lines(x):
    return esc(x).replace("\n", "<br>")


def put(node, html):
    node.innerHTML = html


def show(node, on):
    node.hidden = not on


def actions(node, fn):
    busy = {"on": False}

    def click(event):
        el = event.target.closest("[data-do]") if getattr(event.target, "closest", None) else None
        if not el or not node.contains(el) or el.disabled or str(el.tagName) in ("INPUT", "SELECT", "TEXTAREA"):
            return
        run(event, el)

    def change(event):
        el = event.target.closest("[data-do]")
        if el and str(el.tagName) in ("INPUT", "SELECT", "TEXTAREA"):
            run(None, el)

    def run(event, el):
        if event is not None and str(el.tagName) == "BUTTON":
            event.preventDefault()
        if busy["on"]:
            return
        busy["on"] = True
        try:
            fn(el.getAttribute("data-do"), el.getAttribute("data-id") or "", el)
        finally:
            busy["on"] = False

    def key(event):
        el = event.target
        if event.key == "Enter" and str(el.tagName) == "INPUT" and el.getAttribute("data-enter"):
            event.preventDefault()
            fn(el.getAttribute("data-enter"), "", el)

    node.addEventListener("click", anvil.js.report_exceptions(click))
    node.addEventListener("change", anvil.js.report_exceptions(change))
    node.addEventListener("keydown", anvil.js.report_exceptions(key))


def val(node, name):
    el = node.querySelector('[data-f="%s"]' % name)
    return str(el.value) if el else ""


def keep(node, draw):
    el = window.document.activeElement
    key = el.getAttribute("data-key") if el and node.contains(el) else None
    draw()
    if key:
        el = node.querySelector('[data-key="%s"]' % window.CSS.escape(key))
        if el and not el.disabled:
            getattr(el, "focus")()


def ul(items, cls="rpn-list"):
    return '<ul class="%s">%s</ul>' % (cls, "".join("<li>%s</li>" % esc(x) for x in items))


def link(src):
    return '<a href="%s" target="_blank" rel="noopener">%s</a>' % (esc(src["url"]), esc(src["name"])) if src else ""
