"""Maintain ``clean_gigs_dataset.json`` as the single source of event truth.

The /network graph reads only the imported dataset (``web_archive_gigs``).
This module edits the JSON itself:

* ``dedupe`` — merge multiple posts that describe the same gig;
* ``sync``   — parse new approved ``web_posters`` from ``posters_web.db`` with
  the same band-matching algorithm the graph uses, then merge them into the
  dataset (deduplicating against existing events).

Typical workflow::

    python -m web.archive_events dedupe --write --reimport
    python -m web.archive_events sync   --write --reimport

Without ``--write`` both commands are a dry run: they only print what would
change. ``--reimport`` reloads the JSON into ``web_archive_gigs`` (replace
mode), so the graph picks the changes up immediately.
"""

import argparse
import difflib
import json
import os
import re
import sqlite3
import unicodedata
from collections import defaultdict
from itertools import combinations
from pathlib import Path

from web.archive import DEFAULT_DATASET, import_archive
from web.config import PROJECT_ROOT, settings
from web.event_utils import is_digest_entry
from web.network import _compile_band_pattern, _poster_link, _regex_bands, strip_html

BANDS_JSON = os.path.join(PROJECT_ROOT, "bands.json")
NON_BAND_JSON = os.path.join(PROJECT_ROOT, "non_band_groups.json")

STOPWORDS = frozenset("""
афиша концерт концерты билеты билет вход руб byn минск гродно брест витебск
гомель могилев сегодня завтра вчера пятница суббота воскресенье понедельник
вторник среда четверг начало время 00 21 19 20 18 17 16 15 10 11 12 13 14 22
23 24 club bar клуб бар паб pub rock рок music live band группа групп grodno
the and with for from this that поддержке
""".split())

SUFFIX_RE = re.compile(r"\b(band|music|group|tribute|live|official|doom)\b",
                       re.IGNORECASE)


# ---------------------------------------------------------------- helpers
def _load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as exc:
        print(f"[archive_events] cannot read {path}: {exc}")
        return default


def load_bands():
    return {
        str(k).strip(): [str(a).strip() for a in v if str(a).strip()]
        for k, v in _load_json(BANDS_JSON, {}).items()
        if str(k).strip()
    }


def load_non_band():
    """Venues/media/people/noise/malformed names (``review`` is excluded)."""
    raw = _load_json(NON_BAND_JSON, {})
    names = set()
    if not isinstance(raw, dict):
        return names
    for category, entries in raw.items():
        if category == "review":
            continue
        if isinstance(entries, dict):
            names.update(str(k).strip().casefold() for k in entries)
        elif isinstance(entries, (list, tuple)):
            names.update(str(k).strip().casefold() for k in entries)
    return names


def _lookup(bands):
    result = {}
    for canonical, aliases in bands.items():
        result[canonical.casefold()] = canonical
        for alias in aliases:
            result[alias.casefold()] = canonical
    return result


def _norm(value):
    value = unicodedata.normalize("NFKC", str(value or "")).casefold()
    value = value.replace("ё", "е")
    value = re.sub(r"[^\w]+", " ", value, flags=re.UNICODE)
    return re.sub(r"\s+", " ", value).strip()


def _group_key(name, lookup):
    raw = str(name or "").strip()
    if not raw:
        return ""
    raw = lookup.get(raw.casefold(), raw)
    value = _norm(raw)
    value = SUFFIX_RE.sub(" ", value)
    return re.sub(r"\s+", " ", value).strip()


def _group_match(a, b):
    if not a or not b:
        return False
    if a == b:
        return True
    ca, cb = a.replace(" ", ""), b.replace(" ", "")
    if not ca or not cb:
        return False
    if ca == cb:
        return True
    if min(len(ca), len(cb)) >= 4 and (ca in cb or cb in ca):
        return True
    return difflib.SequenceMatcher(None, ca, cb).ratio() >= 0.88


def _group_jaccard(groups_a, groups_b):
    if not groups_a or not groups_b:
        return 0.0
    used = set()
    intersection = 0
    for a in groups_a:
        for index, b in enumerate(groups_b):
            if index not in used and _group_match(a, b):
                used.add(index)
                intersection += 1
                break
    union = len(groups_a) + len(groups_b) - intersection
    return intersection / union if union else 0.0


def _place_key(value):
    value = _norm(value).replace("&", " ")
    value = re.sub(r"\s+", " ", value).strip()
    if "tnt" in value:
        return "tnt"
    if "camel" in value:
        return "camel"
    if "beer" in value and ("wine" in value or "вино" in value):
        return "beer wine"
    if "growling" in value:
        return "growling"
    if "five" in value and ("no" in value or "нет" in value):
        return "five-no"
    if "реактор" in value:
        return "реактор"
    if "брюгге" in value:
        return "брюгге"
    return value


def _text_tokens(entry):
    text = ((entry.get("message_description") or "") + " "
            + (entry.get("photo_text") or ""))
    text = re.sub(r"https?://\S+", " ", text)
    text = _norm(text)
    return {word for word in text.split()
            if len(word) >= 3 and word not in STOPWORDS}


def _text_jaccard(tokens_a, tokens_b):
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / len(tokens_a | tokens_b)


def _prepare(entry, lookup, non_band):
    groups = set()
    for name in entry.get("groups") or []:
        key = _group_key(name, lookup)
        if key and key not in non_band:
            groups.add(key)
    return groups, _place_key(entry.get("place")), _text_tokens(entry)


def is_duplicate(a, b):
    """True when two prepared events (same date) describe the same gig."""
    groups_a, place_a, text_a = a
    groups_b, place_b, text_b = b
    if not groups_a and not groups_b:
        return False

    group_score = _group_jaccard(groups_a, groups_b)
    # Do not merge a short specific lineup into a large roundup/digest post.
    # Only applies when both sides have groups: an empty group list is often
    # just a parser miss on a ticket/announcement post.
    if (groups_a and groups_b
            and max(len(groups_a), len(groups_b))
            > 2 * min(len(groups_a), len(groups_b)) + 2
            and group_score < 0.6):
        return False

    text_score = _text_jaccard(text_a, text_b)
    place_match = bool(
        place_a and place_b
        and (place_a == place_b or place_a in place_b or place_b in place_a)
    )
    group_contains_place = bool(
        place_match
        and ((place_a and any(place_a in g for g in groups_a))
             or (place_b and any(place_b in g for g in groups_b)))
    )
    return bool(
        group_score >= 0.6
        or (place_match and group_score >= 0.25)
        or (place_match and text_score >= 0.25)
        or (group_score >= 0.4 and text_score >= 0.2)
        or text_score >= 0.55
        or group_contains_place
        or ((not groups_a or not groups_b) and place_match and text_score >= 0.25)
    )


def _merge_entry_into(base, extra, lookup, non_band):
    """Merge ``extra`` into ``base``; canonical entries win on conflicts."""
    merged = dict(base)
    merged["link"] = base.get("link") or extra.get("link")

    group_keys, groups = [], []
    for entry in (base, extra):
        for name in entry.get("groups") or []:
            key = _group_key(name, lookup)
            if not key or key in non_band:
                continue
            if any(_group_match(key, existing) for existing in group_keys):
                continue
            group_keys.append(key)
            groups.append(lookup.get(str(name).strip().casefold())
                          or str(name).strip())
    merged["groups"] = groups

    if not merged.get("event_date"):
        merged["event_date"] = extra.get("event_date") or ""
    if not merged.get("place"):
        merged["place"] = extra.get("place") or ""
    if not merged.get("message_description"):
        merged["message_description"] = extra.get("message_description") or ""
    if not merged.get("photo_text"):
        merged["photo_text"] = extra.get("photo_text") or ""

    times = [t for t in (base.get("message_time"), extra.get("message_time")) if t]
    if times:
        merged["message_time"] = min(times)

    duplicates = list(merged.get("duplicate_links") or [])
    for entry in (base, extra):
        for link in entry.get("duplicate_links") or []:
            if link and link not in duplicates:
                duplicates.append(link)
    extra_link = extra.get("link")
    if extra_link and extra_link != merged["link"] and extra_link not in duplicates:
        duplicates.append(extra_link)
    merged["duplicate_links"] = duplicates
    return merged


def _merge_cluster(members, dataset, canonical, lookup, non_band):
    merged = dict(dataset[canonical])
    merged["link"] = canonical
    for key in members:
        if key == canonical:
            continue
        merged = _merge_entry_into(merged, dataset[key], lookup, non_band)
    return merged


# ---------------------------------------------------------------- dedupe
def dedupe_dataset(dataset, bands, non_band):
    lookup = _lookup(bands)
    order = list(dataset)
    index = {key: i for i, key in enumerate(order)}
    prepared = {key: _prepare(dataset[key], lookup, non_band) for key in order}

    parent = {key: key for key in order}

    def find(key):
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    def union(a, b):
        root_a, root_b = find(a), find(b)
        if root_a != root_b:
            parent[root_b] = root_a

    digest = {key: is_digest_entry(dataset[key]) for key in order}

    by_date = defaultdict(list)
    for key in order:
        date = dataset[key].get("event_date")
        if date and not digest[key]:
            by_date[date].append(key)
    for keys in by_date.values():
        for a, b in combinations(keys, 2):
            if is_duplicate(prepared[a], prepared[b]):
                union(a, b)

    # Cross-post references: if a duplicate link is present as an event key,
    # treat the two posts as the same event.
    for key in order:
        if digest[key]:
            continue
        for link in dataset[key].get("duplicate_links") or []:
            if link in dataset and link != key and not digest[link]:
                union(key, link)

    clusters = defaultdict(list)
    for key in order:
        clusters[find(key)].append(key)

    def score(key):
        groups, _place, _text = prepared[key]
        entry = dataset[key]
        return (
            len(groups),
            bool(entry.get("event_date")),
            bool(entry.get("place")),
            len(entry.get("photo_text") or ""),
            len(entry.get("message_description") or ""),
            -index[key],
        )

    canonical_by_root = {}
    merged_by_root = {}
    for root, members in clusters.items():
        if len(members) == 1:
            continue
        canonical = max(members, key=score)
        canonical_by_root[root] = canonical
        merged_by_root[root] = _merge_cluster(
            members, dataset, canonical, lookup, non_band)

    result = {}
    emitted = set()
    for key in order:
        root = find(key)
        if root in emitted:
            continue
        emitted.add(root)
        if len(clusters[root]) == 1:
            result[key] = dataset[key]
        else:
            canonical = canonical_by_root[root]
            result[canonical] = merged_by_root[root]

    cluster_info = []
    for root, members in clusters.items():
        if len(members) < 2:
            continue
        canonical = canonical_by_root[root]
        cluster_info.append({
            "canonical": canonical,
            "links": members,
            "date": dataset[canonical].get("event_date"),
            "groups_before": [dataset[k].get("groups") or [] for k in members],
            "groups_after": result[canonical].get("groups") or [],
        })
    cluster_info.sort(key=lambda item: (-len(item["links"]), item["date"] or ""))

    stats = {
        "events_before": len(dataset),
        "events_after": len(result),
        "clusters": len(cluster_info),
        "events_merged_away": len(dataset) - len(result),
        "digest_events": sum(1 for key in order if digest[key]),
    }
    return result, cluster_info, stats


# ---------------------------------------------------------------- sync
def _load_posters():
    db_path = settings.web_database_path
    if not os.path.isfile(db_path):
        return []
    try:
        with sqlite3.connect(db_path) as conn:
            return conn.execute(
                """
                SELECT id, caption, event_date, channel_chat_id,
                       channel_message_id
                FROM web_posters
                WHERE COALESCE(is_cancelled, 0) = 0
                ORDER BY id
                """
            ).fetchall()
    except sqlite3.Error as exc:
        print(f"[archive_events] cannot read web_posters: {exc}")
        return []


def parse_poster(row, pattern, mapping):
    post_id, caption, event_date, chat_id, msg_id = row
    if not caption:
        return None
    link = _poster_link(chat_id, msg_id)
    if not link:
        link = f"https://t.me/{settings.telegram_channel}/{post_id}"
    date_iso = str(event_date)[:10] if event_date else ""
    message_time = ""
    return {
        "link": link,
        "message_time": message_time,
        "message_description": caption,
        "photo_text": "",
        "place": "",
        "groups": sorted(_regex_bands(strip_html(caption), pattern, mapping)),
        "event_date": date_iso,
        "duplicate_links": [],
    }


def _find_duplicate(entry, dataset, prepared_cache, lookup, non_band):
    date = entry.get("event_date")
    if not date or is_digest_entry(entry):
        return None
    prepared = _prepare(entry, lookup, non_band)
    for key, existing in dataset.items():
        if existing.get("event_date") != date or is_digest_entry(existing):
            continue
        if is_duplicate(prepared, prepared_cache[key]):
            return key
    return None


def sync_from_db(dataset, bands, non_band):
    lookup = _lookup(bands)
    pattern, mapping = _compile_band_pattern(bands)
    prepared_cache = {
        key: _prepare(entry, lookup, non_band)
        for key, entry in dataset.items()
    }

    stats = {
        "posters": 0,
        "already_in_dataset": 0,
        "merged_into_existing": 0,
        "added": 0,
    }
    # A post can already be present as a duplicate_links entry of a merged
    # event (dedupe keeps one canonical link and records the others there).
    link_to_key = {}
    for key, entry in dataset.items():
        link_to_key.setdefault(key, key)
        for duplicate in entry.get("duplicate_links") or []:
            link_to_key.setdefault(duplicate, key)

    added_links = []
    for row in _load_posters():
        entry = parse_poster(row, pattern, mapping)
        if not entry:
            continue
        stats["posters"] += 1
        link = entry["link"]

        if is_digest_entry(entry):
            if link not in dataset:
                dataset[link] = entry
                prepared_cache[link] = _prepare(entry, lookup, non_band)
                stats["added"] += 1
                stats["digests_added"] = stats.get("digests_added", 0) + 1
            else:
                dataset[link] = _merge_entry_into(
                    dataset[link], entry, lookup, non_band)
                prepared_cache[link] = _prepare(dataset[link], lookup, non_band)
            continue

        if link in link_to_key:
            key = link_to_key[link]
            dataset[key] = _merge_entry_into(
                dataset[key], entry, lookup, non_band)
            prepared_cache[key] = _prepare(dataset[key], lookup, non_band)
            stats["already_in_dataset"] += 1
            continue

        duplicate_key = _find_duplicate(
            entry, dataset, prepared_cache, lookup, non_band)
        if duplicate_key:
            dataset[duplicate_key] = _merge_entry_into(
                dataset[duplicate_key], entry, lookup, non_band)
            prepared_cache[duplicate_key] = _prepare(
                dataset[duplicate_key], lookup, non_band)
            link_to_key[link] = duplicate_key
            stats["merged_into_existing"] += 1
            continue

        dataset[link] = entry
        link_to_key[link] = link
        prepared_cache[link] = _prepare(entry, lookup, non_band)
        stats["added"] += 1
        added_links.append(link)

    deduped, clusters, dedupe_stats = dedupe_dataset(dataset, bands, non_band)
    stats.update(dedupe_stats)
    stats["clusters_after_sync"] = len(clusters)
    stats["added_links"] = added_links
    stats["dedupe_clusters"] = clusters
    return deduped, stats


# ---------------------------------------------------------------- CLI
def _save_dataset(path, dataset):
    text = json.dumps(dataset, ensure_ascii=False, indent=2)
    tmp = f"{path}.tmp"
    Path(tmp).write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _print_clusters(clusters, limit=30):
    for cluster in clusters[:limit]:
        print(f"  {cluster['date']}: " + " <> ".join(cluster["links"]))
        print(f"      -> {cluster['groups_after']}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Dedupe clean_gigs_dataset.json and merge new DB posts")
    sub = parser.add_subparsers(dest="command", required=True)

    for name in ("dedupe", "sync"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--path", default=DEFAULT_DATASET)
        cmd.add_argument("--write", action="store_true",
                         help="write changes back to the JSON file")
        cmd.add_argument("--reimport", action="store_true",
                         help="reload the JSON into web_archive_gigs")

    args = parser.parse_args(argv)
    path = args.path
    bands = load_bands()
    non_band = load_non_band()
    dataset = _load_json(path, None)
    if not isinstance(dataset, dict):
        print(f"not a JSON object: {path}")
        return 1

    if args.command == "dedupe":
        result, clusters, stats = dedupe_dataset(dataset, bands, non_band)
        print(f"[dedupe] {stats}")
        _print_clusters(clusters)
    else:
        result, stats = sync_from_db(dataset, bands, non_band)
        print(f"[sync] posters={stats['posters']} "
              f"already={stats['already_in_dataset']} "
              f"merged={stats['merged_into_existing']} "
              f"added={stats['added']} "
              f"events={stats['events_before']}->{stats['events_after']} "
              f"clusters={stats['clusters']}")
        _print_clusters(stats.get("dedupe_clusters") or [])

    if args.write:
        _save_dataset(path, result)
        print(f"[write] {path}: {len(result)} events")
    if args.reimport:
        if not args.write:
            print("[reimport] ignored: use --write together with --reimport")
        else:
            import_archive(path, replace=True)
    if not args.write:
        print("[dry-run] no files changed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
