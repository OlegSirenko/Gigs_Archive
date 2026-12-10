"""Import the parsed old-gig archive into ``posters_web.db``.

The archive is produced by an external parser and shipped as
``clean_gigs_dataset.json``: a dict keyed by the public post link, where every
value looks like::

    {
      "link": "https://t.me/GigsArchive/159",
      "message_time": "2022-07-04T14:00:03",
      "message_description": "#Афиша ...",
      "photo_text": "БОЛЬШОЙ ТЕАТР ...",
      "place": "Большой театр Беларуси",
      "groups": ["Любовный напиток"],
      "event_date": "2022-07-11",
      "duplicate_links": ["https://t.me/nenavizhu_rock/395"]
    }

Rows land in the ``web_archive_gigs`` table (see ``web.database.ArchiveGig``)
and are consumed by the /network graph (``web.network``). Import is an upsert
keyed by ``link``, so it can be re-run after the parser produces a newer file:

    python -m web.archive                       # default dataset path
    python -m web.archive path/to/file.json     # explicit path
    python -m web.archive --replace             # wipe the table first
    python -m web.archive --stats               # only show what is stored

On web-app startup ``autoload_if_empty()`` imports the dataset automatically
when the table is still empty, so a fresh deployment needs no manual step.
Disable it with ``WEB_ARCHIVE_AUTOLOAD=0``.
"""

import argparse
import json
import os
import re
import sqlite3
import sys
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from web.config import PROJECT_ROOT, settings
from web.database import ArchiveGig, init_web_db, web_engine

DEFAULT_DATASET = os.environ.get(
    "WEB_ARCHIVE_DATASET",
    os.path.join(PROJECT_ROOT, "clean_gigs_dataset.json"),
)

_LINK_RE = re.compile(r"t\.me/(?:c/)?([^/\s]+)/(\d+)")


def _clean_str(value) -> str:
    return str(value).strip() if value is not None else ""


def _parse_datetime(value) -> str | None:
    """``2022-07-04T14:00:03`` -> ``2022-07-04 14:00:03`` (or None)."""
    value = _clean_str(value)
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime(
            "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def _parse_date(value) -> str | None:
    """Return an ISO ``YYYY-MM-DD`` string, or None for unparsable values."""
    value = _clean_str(value)
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10]).isoformat()
    except ValueError:
        return None


def _message_id(link: str) -> int | None:
    match = _LINK_RE.search(_clean_str(link))
    return int(match.group(2)) if match else None


def _normalize_groups(raw) -> list[str]:
    """Strip, drop empties and remove case-insensitive duplicates."""
    if not isinstance(raw, (list, tuple)):
        return []
    seen = set()
    result = []
    for item in raw:
        group = _clean_str(item)
        if not group:
            continue
        key = group.casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(group)
    return result


def normalize_dataset(raw: dict) -> list[dict]:
    """Turn the parser's dict into rows ready for SQLite."""
    if not isinstance(raw, dict):
        raise ValueError("dataset must be a JSON object keyed by post link")
    rows = []
    for key, entry in raw.items():
        if not isinstance(entry, dict):
            continue
        link = _clean_str(entry.get("link") or key)
        if not link:
            continue
        duplicate_links = [
            _clean_str(item)
            for item in (entry.get("duplicate_links") or [])
            if _clean_str(item)
        ]
        rows.append({
            "link": link,
            "channel_message_id": _message_id(link),
            "message_time": _parse_datetime(entry.get("message_time")),
            "event_date": _parse_date(entry.get("event_date")),
            "place": _clean_str(entry.get("place")) or None,
            "message_description": _clean_str(entry.get("message_description")) or None,
            "photo_text": _clean_str(entry.get("photo_text")) or None,
            "groups_json": json.dumps(
                _normalize_groups(entry.get("groups")), ensure_ascii=False),
            "duplicate_links_json": json.dumps(duplicate_links, ensure_ascii=False),
        })
    return rows


_UPSERT_SQL = """
INSERT INTO web_archive_gigs
    (link, channel_message_id, message_time, event_date, place,
     message_description, photo_text, groups_json, duplicate_links_json,
     imported_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
ON CONFLICT(link) DO UPDATE SET
    channel_message_id  = excluded.channel_message_id,
    message_time        = excluded.message_time,
    event_date          = excluded.event_date,
    place               = excluded.place,
    message_description = excluded.message_description,
    photo_text          = excluded.photo_text,
    groups_json         = excluded.groups_json,
    duplicate_links_json = excluded.duplicate_links_json,
    imported_at         = CURRENT_TIMESTAMP
"""


def _ensure_table() -> None:
    ArchiveGig.__table__.create(bind=web_engine, checkfirst=True)


def import_archive(path: str | None = None, replace: bool = False,
                   quiet: bool = False) -> dict:
    """Upsert the dataset into ``web_archive_gigs`` and return import stats."""
    path = path or DEFAULT_DATASET
    if not os.path.isfile(path):
        raise FileNotFoundError(f"archive dataset not found: {path}")

    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    rows = normalize_dataset(raw)

    _ensure_table()
    with sqlite3.connect(settings.web_database_path) as conn:
        conn.execute("PRAGMA busy_timeout=15000")
        if replace:
            conn.execute("DELETE FROM web_archive_gigs")
            existing = set()
        else:
            existing = {r[0] for r in conn.execute(
                "SELECT link FROM web_archive_gigs")}
        values = [
            (r["link"], r["channel_message_id"], r["message_time"],
             r["event_date"], r["place"], r["message_description"],
             r["photo_text"], r["groups_json"], r["duplicate_links_json"])
            for r in rows
        ]
        conn.executemany(_UPSERT_SQL, values)
        conn.commit()
        total = conn.execute(
            "SELECT COUNT(*) FROM web_archive_gigs").fetchone()[0]
        dates = conn.execute(
            "SELECT MIN(event_date), MAX(event_date) FROM web_archive_gigs"
        ).fetchone()

    stats = {
        "file": path,
        "read": len(rows),
        "inserted": sum(1 for r in rows if r["link"] not in existing),
        "updated": sum(1 for r in rows if r["link"] in existing),
        "total": total,
        "groups": sum(len(json.loads(r["groups_json"])) for r in rows),
        "date_min": dates[0],
        "date_max": dates[1],
    }
    if not quiet:
        print(f"[archive] {path}")
        print(f"[archive] read={stats['read']} inserted={stats['inserted']} "
              f"updated={stats['updated']} total={stats['total']} "
              f"groups={stats['groups']} "
              f"dates={stats['date_min']}..{stats['date_max']}")
    return stats


def autoload_if_empty(path: str | None = None, quiet: bool = False) -> dict | None:
    """Import the dataset once, when the archive table is still empty.

    This makes a fresh install show historical events on /network without a
    separate manual command. Any problem is logged and swallowed so the web
    app still boots. Controlled by ``WEB_ARCHIVE_AUTOLOAD`` (default on).
    """
    if os.environ.get("WEB_ARCHIVE_AUTOLOAD", "1").lower() in (
            "0", "false", "no", "off"):
        return None
    path = path or DEFAULT_DATASET
    if not os.path.isfile(path):
        return None
    try:
        _ensure_table()
        with sqlite3.connect(settings.web_database_path) as conn:
            count = conn.execute(
                "SELECT COUNT(*) FROM web_archive_gigs").fetchone()[0]
        if count:
            return None
        return import_archive(path, quiet=quiet)
    except Exception as exc:  # noqa: BLE001 - startup must never fail here
        print(f"[archive] autoload skipped: {exc}")
        return None


def stored_stats() -> dict:
    """Read-only overview of what is currently in the table."""
    _ensure_table()
    with sqlite3.connect(settings.web_database_path) as conn:
        total = conn.execute(
            "SELECT COUNT(*) FROM web_archive_gigs").fetchone()[0]
        dates = conn.execute(
            "SELECT MIN(event_date), MAX(event_date) FROM web_archive_gigs"
        ).fetchone()
        by_channel = conn.execute(
            "SELECT CASE WHEN link LIKE '%/nenavizhu_rock/%' "
            "THEN 'nenavizhu_rock' ELSE 'GigsArchive' END AS ch, COUNT(*) "
            "FROM web_archive_gigs GROUP BY ch ORDER BY COUNT(*) DESC"
        ).fetchall()
    return {"total": total, "date_min": dates[0], "date_max": dates[1],
            "by_channel": by_channel}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Import clean_gigs_dataset.json into posters_web.db")
    parser.add_argument("path", nargs="?", default=None,
                        help="dataset path (default: clean_gigs_dataset.json)")
    parser.add_argument("--replace", action="store_true",
                        help="delete existing archive rows before importing")
    parser.add_argument("--stats", action="store_true",
                        help="only print stored row counts")
    args = parser.parse_args(argv)

    init_web_db()
    if args.stats:
        print(json.dumps(stored_stats(), ensure_ascii=False, indent=2))
        return 0
    import_archive(args.path, replace=args.replace)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
