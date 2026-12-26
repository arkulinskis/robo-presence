"""Shared server helpers: time, permissions, input cleaning, rate limits, app settings.

Every other server module imports this as `from . import common as C`.
Rules every callable follows:
  - check who is calling (C.me() / C.require_user() / C.require_admin()) before touching data
  - return JSON-friendly values only (dicts, lists, str, numbers, bools, None); dates via C.iso()
  - expected problems return C.fail("Message the user can read"); the page shows it
"""
import datetime as dt
import re

import anvil.server
import anvil.users
from anvil.tables import TransactionConflict, app_tables


def now():
    return dt.datetime.now(dt.timezone.utc)


def iso(v):
    """date/datetime -> ISO string (datetimes in UTC), anything else unchanged."""
    if isinstance(v, dt.datetime):
        if v.tzinfo is None:
            v = v.replace(tzinfo=dt.timezone.utc)
        return v.astimezone(dt.timezone.utc).isoformat()
    if isinstance(v, dt.date):
        return v.isoformat()
    return v


def fail(message):
    return {"ok": False, "error": message}


def ok(**data):
    data["ok"] = True
    return data


def text(value, limit=200, multiline=False):
    """Clean user text: str, trimmed, length-capped; single-line unless multiline."""
    s = "" if value is None else str(value)
    s = s.replace("\r\n", "\n").strip()
    if not multiline:
        s = re.sub(r"\s+", " ", s)
    else:
        s = re.sub(r"\n{3,}", "\n\n", s)
    return s[:limit]


def me():
    return anvil.users.get_user()


def require_user():
    u = anvil.users.get_user()
    if u is None:
        raise anvil.server.PermissionDenied("Please sign in first.")
    return u


def is_admin(user):
    return bool(user is not None and user["is_admin"])


def require_admin():
    u = require_user()
    if not is_admin(u):
        raise anvil.server.PermissionDenied("Only admins can do that.")
    return u


def name_of(user):
    """The name other people see: only what the person typed, never anything made from their email address."""
    if user is None:
        return "Someone"
    return (user["display_name"] or "").strip() or "A maker"


def table(name):
    """A table added on the new-dawn branch, or None until the database has it (Schema Mismatch alert)."""
    try:
        return getattr(app_tables, name)
    except TransactionConflict:
        raise
    except Exception:
        return None


def col(row, name, default=None):
    """An optional column: `default` while the database doesn't have it yet."""
    try:
        v = row[name]
    except TransactionConflict:
        raise
    except Exception:
        return default
    return default if v is None else v


def set_col(row, name, value):
    """Write an optional column; False while the database doesn't have it yet."""
    try:
        row[name] = value
        return True
    except TransactionConflict:
        raise
    except Exception as e:
        print("[%s] can't save: %r" % (name, e))
        return False


# Names strangers and other classes can read (class teams, the weekly course). A short list: it stops the obvious, a
# teacher or admin removes the rest.
BAD_WORDS = ("fuck", "shit", "cunt", "bitch", "nigg", "fagg", "rape", "porn", "penis", "vagina", "dick", "cock", "pussy", "slut",
             "whore", "nazi", "hitler", "bastard", "wank", "arsehole", "asshole", "retard", "suicide", "putain", "merde", "salope", "encul")
LEET = str.maketrans("013457@$!", "oieastasi")


def team_name(value):
    """(clean name, None) or (None, why not): 2 to 24 letters and digits, no addresses, no phone numbers, no swearing."""
    s = text(value, 40)
    s = re.sub(r"[^\w \-'&.]", "", s).strip(" .-_'")
    if not 2 <= len(s) <= 24:
        return None, "A team name has 2 to 24 letters or numbers."
    if "@" in str(value) or re.search(r"\.(com|net|org|io|ca|fr|uk|lv)\b|www|http", s, re.I) or re.search(r"\d[\d \-.]{5,}\d", s):
        return None, "Use a made-up team name: no email, web address or phone number."
    flat = re.sub(r"[^a-z]", "", s.lower().translate(LEET))
    if any(w in flat for w in BAD_WORDS):
        return None, "Please choose another team name."
    return s, None


def row_by_id(table, row_id):
    """get_by_id that returns None for a missing or malformed id (ids come from the browser)."""
    if not isinstance(row_id, str) or not row_id:
        return None
    try:
        return table.get_by_id(row_id)
    except TransactionConflict:
        raise
    except Exception:
        return None


def rate_limited(key, limit, seconds):
    """True if this browser session already did `key` `limit` times in the last `seconds`."""
    stamp = now()
    store = "rate_" + key
    recent = [t for t in (anvil.server.session.get(store) or [])
              if (stamp - dt.datetime.fromisoformat(t)).total_seconds() < seconds]
    if len(recent) >= limit:
        return True
    getattr(anvil.server, "session")[store] = recent + [stamp.isoformat()]
    return False


def get_setting(key, default=None):
    row = app_tables.app_settings.get(key=key)
    return default if row is None else row["value"]


def set_setting(key, value):
    row = app_tables.app_settings.get(key=key)
    if row is None:
        app_tables.app_settings.add_row(key=key, value=value)
    else:
        row["value"] = value
