"""Band-relationship graph for the site's /network page.

Ported from the standalone ``visualize_network.py`` script so the graph is
built and served by the web app itself (route ``GET /network``) instead of a
pre-generated static ``index.html`` file.

Data sources
------------
* ``posters_web.db`` -> table ``web_posters`` — approved, non-cancelled events
  (the same lightweight mirror the rest of the site reads).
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
        "stabilization": {"enabled": True, "iterations": 300, "fit": True}
    }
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
def _build_data():
    bands_dict = _load_bands()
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
    exclusion_hits = 0

    db_path = settings.web_database_path
    rows = []
    if os.path.isfile(db_path):
        try:
            with sqlite3.connect(db_path) as conn:
                cursor = conn.cursor()
                rows = cursor.execute(
                    """
                    SELECT id, caption, event_date, channel_chat_id,
                           channel_message_id, is_verified
                    FROM web_posters
                    WHERE COALESCE(is_cancelled, 0) = 0
                    """
                ).fetchall()
        except sqlite3.Error as exc:
            print(f"[network] не удалось прочитать {db_path}: {exc}")
    else:
        print(f"[network] БД не найдена: {db_path}")

    for row in rows:
        post_id, caption, event_date, chat_id, msg_id, is_verified = row
        if not caption:
            continue

        clean_post = strip_html(caption)
        found_bands = []
        event_date_iso = ""

        date_str = "Дата не указана"
        if event_date:
            try:
                event_date_iso = str(event_date)[:10]
                dt = datetime.strptime(event_date_iso, '%Y-%m-%d')
                date_str = dt.strftime('%d.%m.%Y')
            except ValueError:
                event_date_iso = ""

        # Публичная ссылка вида https://t.me/GigsArchive/1380
        link = ""
        chat_str = ""
        msg_str = str(msg_id) if msg_id else ""

        if chat_id and msg_id:
            chat_str = str(chat_id)
            if chat_str.startswith('-100'):
                chat_str = chat_str[4:]
            elif chat_str.startswith('-'):
                chat_str = chat_str[1:]
            username = CHANNEL_USERNAMES.get(chat_str) or DEFAULT_USERNAME
            link = f"https://t.me/{username}/{msg_id}"

        for canonical, aliases in bands_dict.items():
            # Исключение: группа не учитывается в этом посте вообще
            if msg_str and is_excluded(canonical, chat_str, msg_str):
                exclusion_hits += 1
                continue

            search_terms = [canonical] + aliases
            for term in search_terms:
                if not term:
                    continue
                if re.search(r'(?<![\w])' + re.escape(term) + r'(?![\w])',
                             clean_post, re.IGNORECASE):
                    found_bands.append(canonical)
                    band_mentions[canonical] += 1
                    node_metadata[canonical].append({
                        'date': date_str, 'event_date': event_date_iso,
                        'event_id': post_id, 'link': link,
                    })
                    break

        unique_bands = list(set(found_bands))
        if unique_bands:
            events.append({
                "id": post_id,
                "date": date_str,
                "event_date": event_date_iso,
                "description": clean_post,
                "link": link,
                "groups": sorted(unique_bands),
                "is_verified": bool(is_verified),
            })
        if len(unique_bands) >= 2:
            for b1, b2 in itertools.combinations(sorted(unique_bands), 2):
                edge_metadata[(b1, b2)].append({
                    'date': date_str, 'event_date': event_date_iso,
                    'event_id': post_id, 'link': link,
                })

    # ---- Ручные связи ----
    for edge in manual_edges:
        b1, b2 = sorted([edge['source'], edge['target']])
        date_str = edge.get('date', 'Вручную')
        link = edge.get('link', '')
        note = edge.get('note', '')

        # исключения действуют и на ручные связи
        ch, mid = parse_exclusion(link)
        if mid and (is_excluded(b1, ch or '', mid) or is_excluded(b2, ch or '', mid)):
            exclusion_hits += 1
            continue

        edge_metadata[(b1, b2)].append({'date': date_str, 'link': link, 'note': note})
        if b1 not in band_mentions:
            band_mentions[b1] = 0
        if b2 not in band_mentions:
            band_mentions[b2] = 0

        # не дублируем событие, если этот же пост уже дал упоминание группы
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
            communities = list(community.greedy_modularity_communities(G_nx))
            for i, comm in enumerate(communities):
                for band in comm:
                    band_to_community[band] = i
            n_communities = len(communities)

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
            title = f"{band}\nУпоминаний: {count}\nКлан: #{comm_id + 1}"
        else:
            color = '#7c7869'
            title = f"{band}\nУпоминаний: {count}\nОдиночка"

        # Круглый узел (shape "dot") — название группы рисуется рядом с
        # кругом, а не внутри него (как в оригинальном visualize_network.py).
        nodes.append({
            "id": band, "label": band, "value": size,
            "color": color, "title": title,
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
        edge_width = 1 + (weight * 1.5)
        opacity = min(0.2 + (weight * 0.15), 0.9)

        def sort_key(x):
            return (datetime.strptime(x['date'], '%d.%m.%Y')
                    if x['date'] not in ('Вручную', 'Дата не указана')
                    else datetime.min)
        sorted_occ = sorted(occurrences, key=sort_key)
        tooltip = f"{b1} + {b2}\n\n" + "\n".join(o['date'] for o in sorted_occ)

        # Стабильный id связи (b1|b2) — нужен для инкрементального обновления
        # графа на клиенте (DiffNodesAndEdges по id) и для карточки связи.
        edges.append({
            "id": f"{b1}|{b2}", "from": b1, "to": b2,
            "value": weight, "title": tooltip,
            "color": {"color": '#F4D03F', "opacity": opacity},
            "width": edge_width,
        })

    edge_metadata_json = {f"{b1}|{b2}": v for (b1, b2), v in edge_metadata.items()}

    return {
        "nodes": nodes,
        "edges": edges,
        "node_metadata": dict(node_metadata),
        "edge_metadata": edge_metadata_json,
        "events": events,
        "band_info": band_info,
        "options": NET_OPTIONS,
        "stats": {
            "nodes": len(added_nodes),
            "edges": len(edges),
            "communities": n_communities,
            "exclusions": exclusion_hits,
            "profiles": len(band_info),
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
        else:
            parts.append("nodb")
    except sqlite3.Error:
        parts.append("dberr")
    for path in (BANDS_JSON, MANUAL_EDGES_JSON, EXCLUSIONS_JSON, BAND_INFO_JSON):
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
