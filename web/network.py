"""Band-relationship graph for the site's /network page.

Ported from the standalone ``visualize_network.py`` script so the graph is
built and served by the web app itself (route ``GET /network``) instead of a
pre-generated static ``index.html`` file.

Data sources
------------
* ``posters_web.db`` -> table ``web_archive_gigs`` — the canonical event
  dataset imported from ``clean_gigs_dataset.json``. This is the ONLY source
  of events for the graph; new approved posts are merged into the JSON by
  ``web.archive_events sync`` and then re-imported.
* ``web_posters`` is read only for cancellation flags (cancelled events are
  hidden even if they are still present in the dataset).
* ``bands.json``         — canonical band name -> aliases.
* ``manual_edges.json``  — hand-curated links between bands.
* ``exclusions.json``    — posts where a given band must NOT be counted.
* ``band_info.json``     — профиль группы (логотип + ссылки на соцсети),
  показывается в панели при клике на круг.

The result is a plain dict of vis-network ``nodes``/``edges`` plus the metadata
used by the side panels. Rendering happens in ``templates/network.html`` (the
vis-network library is vendored under ``web_static``), so pyvis is not needed
at runtime — only networkx (community detection) is.
"""

import hashlib
import html as html_mod
import itertools
import json
import os
import re
import sqlite3
import sys
import threading
import time
from collections import Counter, defaultdict
from datetime import datetime

from web.config import STATIC_ROOT_DIR, settings
from web.event_utils import is_digest_entry

try:
    import networkx as nx
    from networkx.algorithms import community
except Exception:  # pragma: no cover - graph still builds without clustering
    nx = None
    community = None

# ==========================================
# 1. Настройки / пути к данным
# ==========================================
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Папка с bands.json / manual_edges.json / exclusions.json. По умолчанию —
# корень проекта; можно переопределить через NETWORK_DATA_DIR.
NETWORK_DATA_DIR = os.environ.get("NETWORK_DATA_DIR", PROJECT_ROOT)
BANDS_JSON = os.path.join(NETWORK_DATA_DIR, "bands.json")
MANUAL_EDGES_JSON = os.path.join(NETWORK_DATA_DIR, "manual_edges.json")
EXCLUSIONS_JSON = os.path.join(NETWORK_DATA_DIR, "exclusions.json")
BAND_INFO_JSON = os.path.join(NETWORK_DATA_DIR, "band_info.json")

# Кэш автоматически скачанных логотипов групп (аватарки из Instagram/Telegram).
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
from utils.social_logo import (  # noqa: E402  (нужен PROJECT_ROOT в sys.path)
    candidate_urls, detect_ext, is_placeholder_logo, slug_for,
)

LOGOS_DIR = os.path.join(STATIC_ROOT_DIR, "img", "bands")
LOGO_URL_PREFIX = "/static/img/bands"
# Автоподгрузка логотипов из соцсетей при сборке графа (можно выключить
# переменной окружения NETWORK_AUTO_LOGOS=0).
AUTO_LOGOS = os.environ.get("NETWORK_AUTO_LOGOS", "1").lower() not in ("0", "false", "no", "")
LOGO_RETRY_SECONDS = int(os.environ.get("NETWORK_LOGO_RETRY", "3600"))
_LOGO_LOCK = threading.Lock()
_LOGO_ACTIVE = set()        # группы, которые прямо сейчас качаются
_LOGO_LAST_TRY = {}         # группа -> monotonic-время последней попытки

# Публичный username канала-архива (для ссылок https://t.me/<name>/<id>).
DEFAULT_USERNAME = settings.telegram_channel
CHANNEL_USERNAMES = {}  # если каналов несколько: {'1234567890': 'GigsArchive'}

# --- Исторический архив (clean_gigs_dataset.json -> web_archive_gigs) ---
# Старые гиги не попадают в базу бота, поэтому лежат отдельной таблицей в
# posters_web.db (см. web/archive.py). Граф читает их напрямую: у парсера уже
# есть готовый список групп, поэтому regex по тексту для архива не нужен.
ARCHIVE_DATASET = os.path.join(NETWORK_DATA_DIR, "clean_gigs_dataset.json")
# "known" — только группы из bands.json (канонические имена + алиасы);
# "all"   — плюс группы, которых нет в bands.json (но не реже MIN_MENTIONS).
ARCHIVE_GROUPS_MODE = os.environ.get(
    "NETWORK_ARCHIVE_GROUPS", "known").strip().lower()
ARCHIVE_MIN_MENTIONS = int(
    os.environ.get("NETWORK_ARCHIVE_MIN_MENTIONS", "2"))
# В режиме "all" линей-апы фестивалей (100+ групп) дают комбинаторный
# взрыв связей, поэтому такие события пропускаются. В режиме "known"
# ограничение не применяется: местные фестивали на 20-30 групп важны,
# а гигантские зарубежные лайн-апы и так не содержат групп из bands.json.
# 0 — не ограничивать.
ARCHIVE_MAX_GROUPS = int(
    os.environ.get("NETWORK_ARCHIVE_MAX_GROUPS", "15"))
# Имена, которые парсер иногда кладёт в groups, но это не группы: площадки,
# медиа, люди, склейки нескольких артистов. В режиме "all" они пропускаются,
# чтобы не создавать ложные хабы (TNT, Реактор, Growling Bar и т.п.).
NON_BAND_JSON = os.path.join(NETWORK_DATA_DIR, "non_band_groups.json")

# Палитра в стиле сайта Gigs Archive (gold / red / purple / green на тёмном).
COLORS = ['#F4D03F', '#E74C3C', '#9B59B6', '#27AE60', '#F5EFDC',
          '#E67E22', '#3498DB', '#1ABC9C', '#E84393', '#A855F7',
          '#FF6B4A', '#FFCA3A', '#45B7D1', '#D65DB1', '#96CEB4',
          '#FFD54F', '#4ECDC4', '#7986CB', '#AED581']

# Опции vis-network. Совпадают с тем, что генерировал pyvis (barnes_hut затем
# перезаписывался set_options, поэтому фактически применялась только эта
# стабилизация — сохраняем поведение как есть).
NET_OPTIONS = {
    "physics": {
        "enabled": True,
        "solver": "barnesHut",
        "barnesHut": {
            "gravitationalConstant": -8000,
            "centralGravity": 0.12,
            "springLength": 220,
            "springConstant": 0.02,
            "damping": 0.18,
            "avoidOverlap": 0.5,
        },
        "maxVelocity": 50,
        "minVelocity": 0.75,
        "stabilization": {
            "enabled": True,
            "iterations": 800,
            "updateInterval": 25,
            "fit": True,
        },
    },
    "edges": {"smooth": False},
    "interaction": {
        "hover": True,
        "tooltipDelay": 200,
        "hideEdgesOnDrag": True,
        "hideEdgesOnZoom": True,
    },
}

# Кэш: сборка графа перебирает все посты × все группы × алиасы (regex),
# поэтому результат держим в памяти. Инвалидация — по "подписи" исходных
# данных (см. _signature): новые посты в posters_web.db → пересборка сразу,
# без ожидания таймаута. CACHE_TTL — верхняя граница «свежести» (страховка
# на случай правки текста поста без изменения счётчиков).
_CACHE = {"sig": None, "ts": 0.0, "data": None}
CACHE_TTL = int(os.environ.get("NETWORK_CACHE_SECONDS", "300"))
# Одновременные промахи кэша не должны запускать N пересборок: сборка под локом,
# остальные потоки ждут и переиспользуют свежий результат (single-flight).
_BUILD_LOCK = threading.Lock()
# Подпись данных дороже, чем кажется (SELECT-агрегат + 4 stat). Не считаем её
# на каждый поллинг /api/network/version — держим результат SIG_TTL секунд.
_SIG_CACHE = {"ts": 0.0, "value": ""}
SIG_TTL = int(os.environ.get("NETWORK_SIG_SECONDS", "15"))


# ==========================================
# 2. Загрузка вспомогательных JSON
# ==========================================
def _load_json(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as exc:
        print(f"[network] не удалось прочитать {path}: {exc}")
        return default


def parse_exclusion(entry):
    """Понимает: https://t.me/GigsArchive/1221, https://t.me/c/123456/1221,
    123456/1221, просто 1221. Возвращает (канал или None, msg_id)."""
    entry = str(entry).strip()
    m = re.search(r't\.me/(?:c/)?([^/]+)/(\d+)', entry)
    if m:
        return m.group(1), m.group(2)
    m = re.fullmatch(r'([^/\s]+)/(\d+)', entry)
    if m:
        return m.group(1), m.group(2)
    if entry.isdigit():
        return None, entry
    return None, None


def _load_bands():
    raw_bands = _load_json(BANDS_JSON, {})
    return {k.strip(): [a.strip() for a in v if a.strip()]
            for k, v in raw_bands.items() if k.strip()}


def _load_manual_edges():
    manual_edges = _load_json(MANUAL_EDGES_JSON, [])
    # страховка от пробелов в ключах и значениях ("source ", "D.I.C.E " и т.п.)
    return [
        {k.strip(): (v.strip() if isinstance(v, str) else v) for k, v in e.items()}
        for e in manual_edges
    ]


def _load_exclusions():
    exclusions = {}  # группа -> {(канал или None, msg_id)}
    raw = _load_json(EXCLUSIONS_JSON, {})
    for band, entries in raw.items():
        for entry in entries:
            ch, mid = parse_exclusion(entry)
            if mid is None:
                print(f"⚠️ Не распознано исключение для {band.strip()}: {entry}")
                continue
            exclusions.setdefault(band.strip(), set()).add((ch, mid))
    return exclusions


def _load_band_info():
    """Профиль группы для панели клика: логотип + ссылки на соцсети.

    Формат ``band_info.json``::

        {
          "Le Fu": {
            "logo": "https://.../logo.jpg",       # или /static/uploads/...
            "social": {
              "VK": "https://vk.com/lefu",
              "Telegram": "https://t.me/lefu"
            },
            "description": "необязательно"
          }
        }

    Ключи, начинающиеся с ``_`` (например ``_readme``), игнорируются —
    удобно держать в файле подсказку по формату. Помимо самого файла
    подмешивает уже скачанные логотипы из ``web_static/img/bands/``
    (см. ``_schedule_logo_fetch``).
    """
    raw = _load_json(BAND_INFO_JSON, {})
    info = {}
    if not isinstance(raw, dict):
        return info
    for name, data in raw.items():
        if not name or name.startswith("_") or not isinstance(data, dict):
            continue
        key = name.strip()
        logo = str(data.get("logo") or "").strip()
        # «рыбный» example.com из шаблона считаем незаполненным и подставляем
        # уже скачанный локальный логотип, если он есть.
        if is_placeholder_logo(logo):
            logo = _cached_logo(key) or ""
        social = data.get("social") or {}
        entry = dict(data)
        entry["logo"] = logo
        entry["social"] = {str(k): str(v) for k, v in social.items() if v}
        entry["description"] = str(data.get("description") or "").strip()
        entry["is_cover"] = bool(data.get("is_cover", False))
        info[key] = entry
    return info


def _cached_logo(band: str):
    """Публичный путь уже скачанного логотипа или None."""
    slug = slug_for(band)
    for ext in (".jpg", ".png", ".gif", ".webp"):
        if os.path.isfile(os.path.join(LOGOS_DIR, slug + ext)):
            return f"{LOGO_URL_PREFIX}/{slug}{ext}"
    return None


def _save_logo_file(data: bytes, slug: str) -> str:
    os.makedirs(LOGOS_DIR, exist_ok=True)
    for fn in os.listdir(LOGOS_DIR):
        if fn.startswith(slug + "."):
            try:
                os.remove(os.path.join(LOGOS_DIR, fn))
            except OSError:
                pass
    ext = detect_ext(data)
    with open(os.path.join(LOGOS_DIR, slug + ext), "wb") as f:
        f.write(data)
    return f"{LOGO_URL_PREFIX}/{slug}{ext}"


def _schedule_logo_fetch(band_info: dict) -> None:
    """Запустить фоновую загрузку недостающих логотипов (не блокирует ответ).

    Для групп с ссылками на соцсети, но без логотипа, качаем аватарку
    (Instagram-профиль -> Telegram -> Instagram-пост) и кэшируем на диск.
    После успеха сбрасываем кэш графа — на следующем запросе версия меняется,
    и открытые страницы /network сами подтягивают логотип.
    """
    if not AUTO_LOGOS:
        return
    now = time.monotonic()
    pending = []
    for band, data in band_info.items():
        if not isinstance(data, dict) or data.get("logo"):
            continue
        cands = candidate_urls(data)
        if not cands:
            continue
        with _LOGO_LOCK:
            if band in _LOGO_ACTIVE:
                continue
            if now - _LOGO_LAST_TRY.get(band, 0.0) < LOGO_RETRY_SECONDS:
                continue
        pending.append((band, cands, "|".join(cands)))
    if not pending:
        return
    threading.Thread(target=_logo_worker, args=(pending[:5],), daemon=True).start()


def _logo_worker(pending) -> None:
    from utils.social_logo import fetch_logo
    fetched_any = False
    for band, cands, _key in pending:
        with _LOGO_LOCK:
            if band in _LOGO_ACTIVE:
                continue
            _LOGO_ACTIVE.add(band)
        try:
            logo = None
            for url in cands:
                logo = fetch_logo(url)
                if logo:
                    break
            if logo:
                path = _save_logo_file(logo.data, slug_for(band))
                print(f"[network] логотип {band!r} <- {logo.image_url} -> {path}")
                fetched_any = True
        except Exception as exc:  # noqa: BLE001 - фоновый поток не должен падать
            print(f"[network] логотип {band!r}: ошибка {exc!r}")
        finally:
            with _LOGO_LOCK:
                _LOGO_ACTIVE.discard(band)
                _LOGO_LAST_TRY[band] = time.monotonic()
            time.sleep(1.0)  # вежливая пауза между запросами
    if fetched_any:
        _CACHE["data"] = None      # форсируем пересборку -> version меняется


def strip_html(text):
    if not text:
        return ""
    return html_mod.unescape(re.sub(r'<[^>]+>', ' ', text))


# ==========================================
# 3. Сбор связей и упоминаний из БД
# ==========================================
def _load_archive_rows():
    """Прочитать исторические гиги из posters_web.db.

    Таблица может отсутствовать (старая база / импорт ещё не запускали) —
    тогда архив просто не участвует в графе, ошибка не всплывает.
    """
    db_path = settings.web_database_path
    if not os.path.isfile(db_path):
        return []
    try:
        with sqlite3.connect(db_path) as conn:
            try:
                return conn.execute(
                    """
                    SELECT link, event_date, message_description, photo_text,
                           place, groups_json, is_verified, is_declined
                    FROM web_archive_gigs
                    ORDER BY event_date IS NULL, event_date
                    """
                ).fetchall()
            except sqlite3.Error as exc:
                # Старая схема до миграции: статусов ещё нет, всё pending.
                if "no such column" not in str(exc).lower():
                    raise
                rows = conn.execute(
                    """
                    SELECT link, event_date, message_description, photo_text,
                           place, groups_json
                    FROM web_archive_gigs
                    ORDER BY event_date IS NULL, event_date
                    """
                ).fetchall()
                return [tuple(row) + (0, 0) for row in rows]
    except sqlite3.Error as exc:
        if "no such table" not in str(exc).lower():
            print(f"[network] не удалось прочитать web_archive_gigs: {exc}")
        return []


def _load_non_band_groups():
    """casefold-имена площадок/медиа/людей из non_band_groups.json.

    Категория ``review`` не исключается автоматически: это спорные имена,
    которые остаются в графе, пока их не уберут из bands.json вручную.
    """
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


def _band_lookup(bands_dict):
    """casefold -> каноническое имя. Алиасы из bands.json схлопываются в
    каноническое имя, чтобы «стой!стреляют» и «Стой! Стреляют!» не стали
    двумя разными узлами."""
    lookup = {}
    for canonical, aliases in bands_dict.items():
        lookup[canonical.casefold()] = canonical
        for alias in aliases:
            lookup[alias.casefold()] = canonical
    return lookup


def _compile_band_pattern(bands_dict):
    """Один скомпилированный regex на все канонические имена и алиасы.

    Раньше для каждого поста перебирались все группы × алиасы (на архиве
    это ~2.3 млн поисков и несколько секунд). Одна альтернация с словарными
    границами делает то же за один проход по тексту.
    """
    mapping = {}
    terms = []
    for canonical, aliases in bands_dict.items():
        for term in [canonical] + list(aliases):
            term = str(term).strip()
            if not term:
                continue
            key = term.casefold()
            if key in mapping:
                continue
            mapping[key] = canonical
            terms.append(term)
    if not terms:
        return None, mapping
    # Длинные термины первыми: «deaf» не должен перехватывать «deafless».
    terms.sort(key=len, reverse=True)
    pattern = re.compile(
        r'(?<![\w])(' + '|'.join(re.escape(t) for t in terms) + r')(?![\w])',
        re.IGNORECASE,
    )
    return pattern, mapping


def _regex_bands(text, pattern, mapping):
    """Множество канонических групп, найденных в тексте."""
    if not text or pattern is None:
        return set()
    return {mapping[m.group(0).casefold()] for m in pattern.finditer(text)}


def _date_parts(value):
    """(ISO для фильтра, DD.MM.YYYY для подписей) или («», «Дата не указана»)."""
    iso = str(value or "")[:10]
    try:
        dt = datetime.strptime(iso, "%Y-%m-%d")
        return iso, dt.strftime("%d.%m.%Y")
    except ValueError:
        return "", "Дата не указана"


def _manual_date_parts(value):
    """Дата ручной связи: ISO или DD.MM.YYYY -> (ISO, DD.MM.YYYY).

    «Вручную» и пустые значения остаются без даты: такие связи видны только
    в режиме «Всё время» и не ломают фильтр по диапазону.
    """
    raw = str(value or "").strip()
    if not raw or raw.casefold() == "вручную":
        return "", raw or "Вручную"
    iso = raw[:10]
    try:
        dt = datetime.strptime(iso, "%Y-%m-%d")
    except ValueError:
        try:
            dt = datetime.strptime(raw, "%d.%m.%Y")
        except ValueError:
            return "", raw
    return dt.strftime("%Y-%m-%d"), dt.strftime("%d.%m.%Y")


def _poster_link(chat_id, msg_id) -> str:
    """Публичная ссылка на пост канала (https://t.me/<username>/<id>)."""
    if not chat_id or not msg_id:
        return ""
    chat_str = str(chat_id)
    if chat_str.startswith('-100'):
        chat_str = chat_str[4:]
    elif chat_str.startswith('-'):
        chat_str = chat_str[1:]
    username = CHANNEL_USERNAMES.get(chat_str) or DEFAULT_USERNAME
    return f"https://t.me/{username}/{msg_id}"


def _build_data():
    bands_dict = _load_bands()
    band_lookup = _band_lookup(bands_dict)
    band_pattern, band_pattern_map = _compile_band_pattern(bands_dict)
    non_band = _load_non_band_groups()
    manual_edges = _load_manual_edges()
    exclusions = _load_exclusions()
    band_info = _load_band_info()

    def is_excluded(band, chat_str, msg_str):
        for ch, mid in exclusions.get(band, ()):
            if mid != msg_str:
                continue
            if ch is None or ch == chat_str or ch == CHANNEL_USERNAMES.get(chat_str):
                return True
            if not ch.isdigit() and not CHANNEL_USERNAMES:
                return True  # канал задан username'ом, карты нет — сверяем по ID
        return False

    band_mentions = Counter()
    edge_metadata = defaultdict(list)   # (b1, b2) sorted -> [ {date, link, note?} ]
    node_metadata = defaultdict(list)   # band -> [ {date, link, note?} ]
    events = []
    archive_event_groups = {}   # link -> set(groups) для дедупликации ручных связей
    exclusion_hits = 0
    archive_events = 0
    archive_skipped = 0
    digest_events = 0
    undated_events = 0

    # Отменённые в админке события не должны возвращаться из архива.
    db_path = settings.web_database_path
    cancelled_links = set()
    if os.path.isfile(db_path):
        try:
            with sqlite3.connect(db_path) as conn:
                for cid, mid in conn.execute(
                        "SELECT channel_chat_id, channel_message_id "
                        "FROM web_posters WHERE COALESCE(is_cancelled, 0) = 1"):
                    link = _poster_link(cid, mid)
                    if link:
                        cancelled_links.add(link.casefold())
        except sqlite3.Error:
            pass

    # ==========================================
    # 3a. Исторический архив (web_archive_gigs)
    # ==========================================
    # Единственный источник событий — web_archive_gigs (импорт
    # clean_gigs_dataset.json). Новые посты из web_posters сначала
    # добавляются в JSON командой `python -m web.archive_events sync`.
    archive_rows = _load_archive_rows()
    archive_links = {str(row[0]).strip().casefold() for row in archive_rows}

    archive_group_counts = Counter()
    parsed_archive = []
    declined_events = 0
    for (link, event_date, msg_desc, photo_text, _place, groups_json,
         is_verified, is_declined) in archive_rows:
        # Отклонённые админом «сырые» события не участвуют в графе.
        if is_declined:
            declined_events += 1
            continue
        try:
            raw_groups = [str(g).strip()
                          for g in json.loads(groups_json or "[]")]
        except (ValueError, TypeError):
            raw_groups = []
        raw_groups = [g for g in raw_groups if g]
        for name in {g.casefold() for g in raw_groups}:
            archive_group_counts[name] += 1
        parsed_archive.append((link, event_date, msg_desc, photo_text,
                               raw_groups, bool(is_verified)))

    for (link, event_date, msg_desc, photo_text, raw_groups,
         is_verified) in parsed_archive:
        if link.casefold() in cancelled_links:
            continue
        if not raw_groups:
            continue
        # A gig with no date cannot be placed on the timeline; such entries
        # are usually band bios / announcements, not events.
        if not event_date:
            undated_events += 1
            continue
        # Weekly roundups list bands from several different gigs; they must
        # not create "played together" edges.
        if is_digest_entry({
            "message_description": msg_desc,
            "photo_text": photo_text,
            "groups": raw_groups,
            "event_date": event_date,
        }):
            digest_events += 1
            continue
        # В режиме "all" фестивальный лайн-ап на 100+ групп превращается в
        # 11 000+ связей; в "known" такие события и так почти пустые.
        if (ARCHIVE_GROUPS_MODE == "all" and ARCHIVE_MAX_GROUPS > 0
                and len(raw_groups) > ARCHIVE_MAX_GROUPS):
            archive_skipped += 1
            continue

        event_date_iso, date_str = _date_parts(event_date)
        ex_ch, ex_mid = parse_exclusion(link)
        description = strip_html(msg_desc or photo_text or "")

        candidates = []
        for name in raw_groups:
            canonical = band_lookup.get(name.casefold())
            if canonical is None:
                if ARCHIVE_GROUPS_MODE != "all":
                    continue
                if (ARCHIVE_MIN_MENTIONS > 0
                        and archive_group_counts[name.casefold()]
                        < ARCHIVE_MIN_MENTIONS):
                    continue
                canonical = name
            candidates.append(canonical)
        # Парсер иногда пропускает группу в списке, но она есть в тексте —
        # объединяем, чтобы переход на архив не терял старые связи.
        candidates.extend(
            _regex_bands(description, band_pattern, band_pattern_map))

        groups = []
        seen_groups = set()
        for canonical in candidates:
            key = canonical.casefold()
            if key in seen_groups or key in non_band:
                continue
            if ex_mid and is_excluded(canonical, ex_ch or "", ex_mid):
                exclusion_hits += 1
                continue
            seen_groups.add(key)
            groups.append(canonical)

        if not groups:
            continue

        archive_events += 1
        groups = sorted(groups)
        event_id = f"archive:{link}"
        archive_event_groups[link] = set(groups)
        for canonical in groups:
            band_mentions[canonical] += 1
            node_metadata[canonical].append({
                'date': date_str, 'event_date': event_date_iso,
                'event_id': event_id, 'link': link,
            })
        events.append({
            "id": event_id,
            "date": date_str,
            "event_date": event_date_iso,
            "description": description,
            "link": link,
            "groups": groups,
            "is_verified": is_verified,
            "source": "archive",
        })
        if len(groups) >= 2:
            for b1, b2 in itertools.combinations(groups, 2):
                edge_metadata[(b1, b2)].append({
                    'date': date_str, 'event_date': event_date_iso,
                    'event_id': event_id, 'link': link,
                })

    # ---- Ручные связи ----
    for edge in manual_edges:
        # Ручные связи тоже могут быть записаны алиасом или в другом регистре
        # («Unseen» vs «UNSEEN») — приводим к каноническому имени.
        b1 = band_lookup.get(str(edge['source']).strip().casefold(),
                             str(edge['source']).strip())
        b2 = band_lookup.get(str(edge['target']).strip().casefold(),
                             str(edge['target']).strip())
        b1, b2 = sorted([b1, b2])
        date_str = edge.get('date', 'Вручную')
        link = edge.get('link', '')
        note = edge.get('note', '')

        # исключения действуют и на ручные связи
        ch, mid = parse_exclusion(link)
        if mid and (is_excluded(b1, ch or '', mid) or is_excluded(b2, ch or '', mid)):
            exclusion_hits += 1
            continue

        occurrences = edge_metadata[(b1, b2)]
        # Не удваиваем вес, если этот же пост уже дал связь из архива/БД.
        if link and any(o.get('link') == link for o in occurrences):
            continue
        occurrences.append({'date': date_str, 'link': link, 'note': note})
        if b1 not in band_mentions:
            band_mentions[b1] = 0
        if b2 not in band_mentions:
            band_mentions[b2] = 0

        # Раньше ручные связи жили только в edge_metadata. Теперь клиент
        # строит граф из events, поэтому каждой ручной паре нужен event.
        # Если тот же пост уже есть в архиве и содержит обе группы — не
        # дублируем; иначе добавляем событие с датой ручной связи.
        covered = link and b1 in archive_event_groups.get(link, ()) \
            and b2 in archive_event_groups.get(link, ())
        if not covered:
            manual_iso, manual_date = _manual_date_parts(date_str)
            events.append({
                "id": f"manual:{len(events)}",
                "date": manual_date,
                "event_date": manual_iso,
                "description": note,
                "link": link,
                "groups": [b1, b2],
                "is_verified": True,   # ручная связь кураторская, не AI
                "source": "manual",
            })
        def already_has(band):
            return any(m.get('link') == link for m in node_metadata.get(band, ()))

        if not already_has(b1):
            node_metadata[b1].append({'date': date_str, 'link': link,
                                      'note': f"Вручную с {b2}"})
        if not already_has(b2):
            node_metadata[b2].append({'date': date_str, 'link': link,
                                      'note': f"Вручную с {b1}"})

    # ==========================================
    # 4. Граф и кластеры (NetworkX)
    # ==========================================
    band_to_community = {}
    n_communities = 0
    if nx is not None:
        G_nx = nx.Graph()
        for (b1, b2), occurrences in edge_metadata.items():
            G_nx.add_edge(b1, b2, weight=len(occurrences))

        if G_nx.number_of_edges() > 0:
            comm_list = list(community.greedy_modularity_communities(G_nx))
            for i, comm in enumerate(comm_list):
                for band in comm:
                    band_to_community[band] = i
            n_communities = len(comm_list)

    # Степень узла в полном графе — подсказка для клиента: на старте
    # показываем подписи только у самых заметных групп, остальные — по зуму.
    degree = Counter()
    for b1, b2 in edge_metadata:
        degree[b1] += 1
        degree[b2] += 1

    # ==========================================
    # 5. Узлы
    # ==========================================
    nodes = []
    added_nodes = set()
    for band, count in band_mentions.items():
        size = min(10 + (max(count, 1) * 4), 60)
        comm_id = band_to_community.get(band, -1)

        if comm_id != -1:
            color = COLORS[comm_id % len(COLORS)]
            title = f"{band}\nУпоминаний: {count}\nСообщество #{comm_id + 1}"
        else:
            color = '#7c7869'
            title = f"{band}\nУпоминаний: {count}\nОдиночка"

        # Круглый узел (shape "dot") — название группы рисуется рядом с
        # кругом, а не внутри него (как в оригинальном visualize_network.py).
        nodes.append({
            "id": band, "label": band, "value": size,
            "color": color, "title": title,
            "mentions": count, "community": comm_id,
            "degree": degree.get(band, 0),
            "shape": "dot", "font": {"color": "#f5efdc"},
        })
        added_nodes.add(band)

    # ==========================================
    # 6. Связи
    # ==========================================
    edges = []
    for (b1, b2), occurrences in edge_metadata.items():
        if b1 not in added_nodes or b2 not in added_nodes:
            continue
        weight = len(occurrences)
        edge_width = 1 + (weight ** 0.5) * 1.6
        opacity = min(0.18 + (weight * 0.12), 0.85)

        # Длинный список дат в title раздувал HTML на ~600 КБ. Клиент и так
        # знает все события и показывает историю связи в панели по клику.
        tooltip = f"{b1} + {b2}\nСовместных концертов: {weight}"

        # Стабильный id связи (b1|b2) — нужен для карточки связи.
        edges.append({
            "id": f"{b1}|{b2}", "from": b1, "to": b2,
            "value": weight, "title": tooltip,
            "color": {"color": '#F4D03F', "opacity": opacity},
            "width": edge_width,
        })

    # Сводка по сообществам: используется для цвета/подписи клана в
    # карточке группы. Сами группы в графе не объединяются.
    comm_rows = defaultdict(lambda: {"size": 0, "mentions": 0, "groups": []})
    for node in nodes:
        cid = node["community"]
        row = comm_rows[cid]
        row["size"] += 1
        row["mentions"] += max(int(node.get("mentions") or 0), 0)
        row["groups"].append((node.get("mentions") or 0, node["id"]))
    communities = []
    for cid, row in comm_rows.items():
        top = [name for _, name in sorted(row["groups"], reverse=True)[:4]]
        communities.append({
            "id": cid,
            "size": row["size"],
            "mentions": row["mentions"],
            "color": COLORS[cid % len(COLORS)] if cid >= 0 else '#7c7869',
            "top": top,
        })
    communities.sort(key=lambda c: (-c["size"], c["id"]))

    return {
        "nodes": nodes,
        "edges": edges,
        "events": events,
        "communities": communities,
        "band_info": band_info,
        "options": NET_OPTIONS,
        "stats": {
            "nodes": len(added_nodes),
            "edges": len(edges),
            "communities": n_communities,
            "exclusions": exclusion_hits,
            "profiles": len(band_info),
            "archive_events": archive_events,
            "archive_skipped": archive_skipped,
            "declined_events": declined_events,
            "digest_events": digest_events,
            "undated_events": undated_events,
        },
    }


def _signature() -> str:
    """Дешёвый признак «данные изменились»: агрегаты по web_posters + mtime
    вспомогательных JSON. Новые посты подхватываются почти сразу, а тяжёлая
    пересборка запускается только когда действительно что-то поменялось.

    Результат кэшируется на ``SIG_TTL`` секунд: страница /network поллит
    /api/network/version каждые 30с с каждой открытой вкладки, и без мемо
    каждый полл бил бы SQL-агрегатом по web_posters.
    """
    now = time.monotonic()
    if _SIG_CACHE["value"] and (now - _SIG_CACHE["ts"]) < SIG_TTL:
        return _SIG_CACHE["value"]
    parts = []
    db_path = settings.web_database_path
    try:
        if os.path.isfile(db_path):
            with sqlite3.connect(db_path) as conn:
                row = conn.execute(
                    "SELECT COUNT(*), COALESCE(MAX(id), 0),"
                    " COALESCE(SUM(is_cancelled), 0),"
                    " COALESCE(SUM(is_verified), 0),"
                    " COALESCE(SUM(id * is_verified), 0) FROM web_posters"
                ).fetchone()
                parts.append("|".join(str(x) for x in row))
                try:
                    try:
                        arow = conn.execute(
                            "SELECT COUNT(*), COALESCE(MAX(id), 0),"
                            " COALESCE(MAX(imported_at), ''),"
                            " COALESCE(SUM(is_verified), 0),"
                            " COALESCE(SUM(is_declined), 0)"
                            " FROM web_archive_gigs"
                        ).fetchone()
                    except sqlite3.Error:
                        arow = conn.execute(
                            "SELECT COUNT(*), COALESCE(MAX(id), 0),"
                            " COALESCE(MAX(imported_at), ''), 0, 0"
                            " FROM web_archive_gigs"
                        ).fetchone()
                    parts.append("arch:" + "|".join(str(x) for x in arow))
                except sqlite3.Error:
                    parts.append("arch:none")
        else:
            parts.append("nodb")
    except sqlite3.Error:
        parts.append("dberr")
    for path in (BANDS_JSON, MANUAL_EDGES_JSON, EXCLUSIONS_JSON, BAND_INFO_JSON,
                 ARCHIVE_DATASET, NON_BAND_JSON):
        try:
            parts.append(str(os.path.getmtime(path)))
        except OSError:
            parts.append("0")
    sig = ";".join(parts)
    _SIG_CACHE.update(ts=now, value=sig)
    return sig


def _content_version(data) -> str:
    """Короткий хеш содержимого графа. Клиент опрашивает его и обновляет
    картинку только когда узлы/связи реально изменились."""
    h = hashlib.md5()
    for key in ("nodes", "edges", "events", "band_info"):
        h.update(json.dumps(data[key], sort_keys=True,
                            ensure_ascii=False).encode("utf-8"))
    return h.hexdigest()[:12]


def invalidate_cache() -> None:
    """Force the next /network request to rebuild (e.g. after verification)."""
    _CACHE["data"] = None
    _CACHE["sig"] = None
    _SIG_CACHE["value"] = ""


def build_network_data(force=False):
    """Return the graph payload.

    Пересборка выполняется, если изменилась подпись исходных данных или
    прошёл CACHE_TTL. В ответе есть ``version`` — его опрашивает страница
    /network, чтобы автоматически подхватывать новые посты.
    """
    def fresh(now):
        """Отдаёт кэш, если он валиден (данные не менялись и TTL не истёк)."""
        sig = _signature()
        if (not force and _CACHE["data"] is not None
                and sig == _CACHE["sig"]
                and (now - _CACHE["ts"]) < CACHE_TTL):
            return sig, _CACHE["data"]
        return sig, None

    now = time.monotonic()
    sig, data = fresh(now)
    if data is None:
        # single-flight: одна пересборка на всех ждущих, остальные переиспользуют
        with _BUILD_LOCK:
            sig, data = fresh(time.monotonic())   # повторная проверка под локом
            if data is None:
                data = _build_data()
                data["version"] = _content_version(data)
                _CACHE.update(sig=sig, ts=time.monotonic(), data=data)
    # фоново докачиваем логотипы из соцсетей (не блокирует ответ)
    _schedule_logo_fetch(data.get("band_info") or {})
    return data
