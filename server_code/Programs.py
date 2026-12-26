"""Saved programs of the Code page (New Dawn, 2026-12-26). A program is plain text in the page's small Python; it runs in the
visitor's browser only, never on this server and never as real Python."""
import anvil.server
import anvil.tables as tables

from . import common as C
from . import HouseRules

MAX_PROGRAMS = 20
MAX_CODE = 8000


def clean_code(value):
    s = "" if value is None else str(value)
    return "".join(ch for ch in s.replace("\r\n", "\n").replace("\t", "    ") if ch == "\n" or ch >= " ")[:MAX_CODE]


def _list(me):
    t = C.table("programs")
    rows = [] if t is None else t.search(tables.order_by("updated", ascending=False), user=me)
    return [{"id": p.get_id(), "name": p["name"], "code": p["code"] or "", "updated": C.iso(p["updated"])} for p in rows]


@anvil.server.callable(require_user=True)
def programs_list():
    return C.ok(programs=_list(C.require_user()), max=MAX_PROGRAMS)


@anvil.server.callable(require_user=True)
@tables.in_transaction
def program_save(name, code, program_id=None, seen=None):
    """seen: the `updated` stamp this page last saw. When another tab or person saved since, the caller is told instead of
    overwriting (seen=None saves a new program)."""
    me = C.require_user()
    t = C.table("programs")
    if t is None:
        return C.fail(HouseRules.SCHEMA_MSG)
    name = C.text(name, 40)
    if len(name) < 2:
        return C.fail("Give the program a name.")
    code = clean_code(code)
    if not code.strip():
        return C.fail("The program is empty.")
    row = C.row_by_id(t, program_id) if program_id else None
    if row is not None and row["user"] != me:
        row = None
    if row is not None:
        if seen and C.iso(row["updated"]) != seen:
            return dict(C.fail("This program was saved in another window meanwhile. Open it again, or save yours under a new name."), stale=True)
        row.update(name=name, code=code, updated=C.now())
    else:
        if len(t.search(user=me)) >= MAX_PROGRAMS:
            return C.fail("You have %d programs. Delete one first." % MAX_PROGRAMS)
        row = t.add_row(user=me, name=name, code=code, updated=C.now())
    return C.ok(programs=_list(me), id=row.get_id(), updated=C.iso(row["updated"]))


@anvil.server.callable(require_user=True)
def program_delete(program_id):
    me = C.require_user()
    t = C.table("programs")
    row = None if t is None else C.row_by_id(t, program_id)
    if row is not None and row["user"] == me:
        row.delete()
    return C.ok(programs=_list(me))
