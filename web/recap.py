"""Year-in-review («Итоги года») aggregates for the public site.

Non-personalised: every number here is COMMUNITY-level and computed from the
read-only bot DB (``gigs_archive.db``: tables ``posters`` / ``users``) plus the
web mirror (``posters_web.db``: ``web_posters.is_cancelled``). Nothing is tied
to an individual visitor — the page is identical for everyone, so it can be
published as an article / shareable page.

Rendered by ``templates/recap.html`` via ``GET /recap`` (routes/public.py).

Band mentions reuse the SAME matcher as the /network graph (``web.network``:
``bands.json`` aliases + word-boundary regex + ``strip_html``), so the
"groups of the year" ranking is consistent with the graph.
"""

import html as html_mod
import json
import os
import re
import sqlite3
import threading
import time
from collections import Counter

from web.config import settings

# ---------------------------------------------------------------------------
# Labels
# ---------------------------------------------------------------------------
MONTHS_FULL = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
               "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
MONTHS_SHORT = ["Янв", "Фев", "Мар", "Апр", "Май", "Июн",
                "Июл", "Авг", "Сен", "Окт", "Ноя", "Дек"]

# Human labels for poster.decline_reason values (from the bot DB).
REASON_LABELS = {
    "duplicate": "Уже было",
    "low_quality": "Качество «снято на тапок»",
    "inappropriate": "Не по правилам",
    "missing_details": "Мало данных",
    "wrong_date": "Дата уехала",
    "custom": "Личное мнение модератора",
}

# Simple in-memory cache (one entry per year); cheap to rebuild.
_CACHE = {}          # year -> (ts, data)
CACHE_TTL = int(os.environ.get("RECAP_CACHE_SECONDS", "300"))
# Одновременные промахи кэша не должны запускать N пересборок: сборка под
# локом, остальные потоки ждут и переиспользуют свежий результат (single-flight).
_BUILD_LOCK = threading.Lock()

# Live subscriber count is fetched from the Bot API (getChatMemberCount) and
# cached separately — it changes slowly and the call must not run per-request.
_SUBS_CACHE = {"ts": 0.0, "value": None}   # value: int | None (None = unknown)
SUBS_TTL = int(os.environ.get("RECAP_SUBSCRIBERS_TTL", "3600"))

_BANDS_JSON = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bands.json")

# Посты-исключения (ложные срабатывания) — ТОТ ЖЕ файл, что и у графа /network,
# но разбор локальный, чтобы не тянуть/не менять web.network. Формат::
#   { "Группа": ["https://t.me/GigsArchive/1221", "123456/1221", "1221"] }
# Смысл: в перечисленных постах упоминание группы НЕ засчитывается (чужой
# контекст, репост, случайное слово и т.п.), поэтому и «группы года» в recap
# совпадают с тем, что показывает граф.
_EXCLUSIONS_JSON = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "exclusions.json")

# Band NAMES that must not appear in the recap (e.g. a band banned from the
# channel). Only the band-name ranking and the «групп упомянуто» counter skip
# them — their EVENTS still stay everywhere (mosaic, first/last, cards).
# Case-insensitive; values are canonical names from bands.json.
HIDDEN_BANDS = {"old batur"}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _load_bands() -> dict:
    try:
        with open(_BANDS_JSON, encoding="utf-8") as f:
            raw = json.load(f)
        return {k.strip(): [a.strip() for a in v if a.strip()]
                for k, v in raw.items()
                if k.strip() and k.strip().lower() not in HIDDEN_BANDS}
    except (OSError, ValueError):
        return {}


def _parse_exclusion(entry: str) -> tuple[str | None, str | None]:
    """Как в web.network. Понимает ``https://t.me/GigsArchive/1221``,
    ``https://t.me/c/123456/1221``, ``123456/1221``, просто ``1221``.
    Возвращает ``(канал или None, msg_id)``."""
    entry = str(entry).strip()
    m = re.search(r"t\.me/(?:c/)?([^/]+)/(\d+)", entry)
    if m:
        return m.group(1), m.group(2)
    m = re.fullmatch(r"([^/\s]+)/(\d+)", entry)
    if m:
        return m.group(1), m.group(2)
    if entry.isdigit():
        return None, entry
    return None, None


def _load_exclusions() -> dict:
    """``группа -> {(канал или None, msg_id)}`` из exclusions.json.

    Молча возвращает пустой словарь, если файла нет или он битый — recap
    должен рендериться даже без файла исключений.
    """
    try:
        with open(_EXCLUSIONS_JSON, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return {}
    exclusions: dict = {}
    for band, entries in raw.items():
        for entry in entries:
            ch, mid = _parse_exclusion(entry)
            if mid is None:
                continue
            exclusions.setdefault(band.strip(), set()).add((ch, mid))
    return exclusions


def _is_excluded(exclusions: dict, band: str, chat_str: str, msg_str: str) -> bool:
    """Упоминание ``band`` в посте (chat_str, msg_str) выключено исключением?

    Логика 1:1 как в /network: ``ch is None`` или совпал chat → выключаем;
    канал задан username'ом (не числом) → сверяем только по id поста.
    """
    for ch, mid in exclusions.get(band, ()):
        if mid != msg_str:
            continue
        if ch is None or ch == chat_str:
            return True
        if not ch.isdigit():
            return True  # канал задан username'ом — карты id нет, сверяем по посту
    return False


def _channel_keys(row: sqlite3.Row | dict) -> tuple[str, str]:
    """``(chat_str, msg_str)`` из channel_chat_id / channel_message_id.

    Нормализация как в /network — у supergroup-id убирается префикс ``-100``.
    Безопасно к отсутствию колонок (старая БД).
    """
    try:
        chat_id = row["channel_chat_id"]
        msg_id = row["channel_message_id"]
    except (IndexError, KeyError):
        return "", ""
    msg_str = str(msg_id) if msg_id else ""
    chat_str = ""
    if chat_id:
        chat_str = str(chat_id)
        if chat_str.startswith("-100"):
            chat_str = chat_str[4:]
        elif chat_str.startswith("-"):
            chat_str = chat_str[1:]
    return chat_str, msg_str


def _strip_html(text: str | None) -> str:
    if not text:
        return ""
    return html_mod.unescape(re.sub(r"<[^>]+>", " ", text))


def _band_source_rows(year: int) -> list:
    """Строки для подсчёта групп — ТОЧНО ТОЙ ЖЕ источник, что у графа /network.

    Network — **эталон** статистики: он читает ``posters_web.db`` и отбрасывает
    отменённые афиши (``is_cancelled``). Раньше recap считал группы по бот-БД
    ``posters`` (все APPROVED, включая отменённые), из-за чего «Группы года»
    расходились с графом. Теперь источник один и тот же.
    """
    wdb = settings.web_database_path
    if not os.path.isfile(wdb):
        return []
    try:
        with sqlite3.connect(wdb) as conn:
            conn.row_factory = sqlite3.Row
            return conn.execute(
                "SELECT id, caption, event_date,"
                "       channel_chat_id, channel_message_id"
                "  FROM web_posters"
                " WHERE COALESCE(is_cancelled, 0) = 0"
                "   AND strftime('%Y', event_date) = ?",
                (str(year),),
            ).fetchall()
    except sqlite3.Error:
        return []


def _row_year(value: str | None) -> int | None:
    """First 4 chars of an ISO timestamp as int, or None."""
    if not value:
        return None
    try:
        return int(str(value)[:4])
    except ValueError:
        return None


def _poster_ref(row: sqlite3.Row | dict, bands: dict) -> dict:
    """Small JSON-friendly poster reference for cards / mosaic."""
    pid = row["id"]
    title = (row["caption"] or "").splitlines()
    title = next((t.strip() for t in title if t.strip()), "Событие")[:120]
    title = _strip_html(title)
    date = row["event_date"]
    date_label = ""
    if date:
        try:
            from datetime import datetime
            dt = datetime.strptime(str(date)[:10], "%Y-%m-%d")
            date_label = f"{dt.day:02d}.{dt.month:02d}.{dt.year}"
        except ValueError:
            date_label = str(date)[:10]
    return {
        "id": pid,
        "title": title,
        "date": date_label,
        "image": f"/api/poster-image/{pid}" if row["photo_file_id"] else None,
    }


def _channel_subscribers() -> int | None:
    """Live subscriber count of the Telegram channel via the Bot API.

    Cached for ``SUBS_TTL`` seconds. Returns ``None`` when the API is
    unreachable (no token / bot not in the channel / network error) so callers
    can fall back to the configured value in :mod:`web.config`.
    """
    now = time.monotonic()
    if _SUBS_CACHE["value"] is not None and (now - _SUBS_CACHE["ts"]) < SUBS_TTL:
        return _SUBS_CACHE["value"]
    token = getattr(settings, "bot_token", "") or ""
    channel = (getattr(settings, "telegram_channel", "") or "").lstrip("@")
    if not token or not channel:
        return _SUBS_CACHE["value"]
    try:
        import urllib.parse
        import urllib.request
        url = ("https://api.telegram.org/bot" + token + "/getChatMemberCount?"
               + urllib.parse.urlencode({"chat_id": "@" + channel}))
        with urllib.request.urlopen(url, timeout=4) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        if payload.get("ok") and isinstance(payload.get("result"), int):
            _SUBS_CACHE.update(ts=now, value=payload["result"])
            return _SUBS_CACHE["value"]
    except Exception:  # noqa: BLE001 — recap must render even offline
        pass
    return _SUBS_CACHE["value"]


def _growth_curve(start: int, now: int, k: float = 3.0) -> dict:
    """Данные графика роста аудитории ``start -> now`` для SVG (стиль plot.png).

    Telegram истории подписчиков не отдаёт — есть только два достоверных
    значения: старт (config) и текущее (Bot API ``getChatMemberCount``).
    Между ними строим экспоненциальную интерполяцию; фронтенд ведёт точку
    по кривой от старта к текущему значению, дорисовывая линию за ней.

    Координаты в системе viewBox ``W x H`` (пиксели SVG).
    """
    import math
    W, H = 720, 320
    x0, x1 = 76, W - 24                # отступ слева — под подписи оси Y
    y_top, y_bot = 58, H - 46          # запас сверху — под подпись «дата + итог»
    n = 72
    span = (now - start) or 1          # 0-деления избегаем: делим на 1
    denom = math.exp(k) - 1.0
    pts = []
    for i in range(n + 1):
        t = i / n
        v = start + span * (math.exp(k * t) - 1.0) / denom
        frac = (v - start) / span       # 0..1 высота
        x = x0 + (x1 - x0) * t
        y = y_bot - (y_bot - y_top) * frac
        pts.append([round(x, 1), round(y, 1)])

    def fmt(v: int) -> str:
        return f"{v:,}".replace(",", "\u00a0")

    # 5 горизонтальных линий сетки + подписи значений оси Y (start..now)
    grid = []
    for j in range(5):
        fr = j / 4.0
        grid.append({
            "y": round(y_bot - (y_bot - y_top) * fr, 1),
            "label": fmt(round(start + span * fr)),
            "top": j == 4,             # верхняя (== текущее значение) — акцентная
        })
    return {
        "w": W, "h": H, "x0": x0, "x1": x1, "y_top": y_top, "y_bot": y_bot,
        "points": pts, "start_y": pts[0][1], "end_y": pts[-1][1],
        "grid": grid,
    }


def _community_growth() -> dict:
    """Subscriber growth of the community (start vs. now)."""
    start = int(getattr(settings, "community_start_subscribers", 158))
    now_count = _channel_subscribers()
    if now_count is None:
        now_count = int(getattr(settings, "community_now_subscribers", 371))
    delta = max(now_count - start, 0)
    pct = round(delta / start * 100) if start else 0
    return {
        "subscribers_start": start,
        "subscribers_now": now_count,
        "subscribers_delta": delta,
        "subscribers_pct": pct,
        # подпись на графике: сегодняшняя дата + итог подписчиков
        "date_label": time.strftime("%d.%m.%Y"),
        "now_label": f"{now_count:,}".replace(",", "\u00a0"),
        "plot": _growth_curve(start, now_count),
    }


def _available_years(conn: sqlite3.Connection) -> list[int]:
    years = set()
    for (ev, ca) in conn.execute(
        "SELECT event_date, created_at FROM posters WHERE status='APPROVED'"
    ):
        y = _row_year(ev) or _row_year(ca)
        if y:
            years.add(y)
    return sorted(years)


def _stats_for_year(year: int) -> dict:
    db = settings.database_path
    bands = _load_bands()
    exclusions = _load_exclusions()
    # Группы считаются из того же источника, что и граф /network (эталон).
    band_rows = _band_source_rows(year)

    with sqlite3.connect(db) as conn:
        conn.row_factory = sqlite3.Row

        def in_year(col_sql):
            return (f"strftime('%Y', COALESCE({col_sql}, created_at)) = ?")

        approved = conn.execute(
            f"SELECT * FROM posters WHERE status='APPROVED' AND {in_year('event_date')}",
            (str(year),),
        ).fetchall()
        # Declined posters + WHO declined WHOSE poster (for the roast block).
        declined_rows = conn.execute(
            "SELECT p.id, p.user_id, p.moderated_by, p.decline_reason,"
            "       u.username AS author, m.username AS mod"
            "  FROM posters p"
            "  LEFT JOIN users u ON u.telegram_id = p.user_id"
            "  LEFT JOIN users m ON m.telegram_id = p.moderated_by"
            " WHERE p.status='DECLINED'"
            "   AND strftime('%Y', COALESCE(p.event_date, p.created_at)) = ?",
            (str(year),),
        ).fetchall()
        declined = len(declined_rows)
        # NOTE: PENDING is deliberately NOT counted here — the recap is a
        # public, shareable page and must never surface the moderation queue.

        # --- monthly distribution (by event_date) ---
        month_counts = [0] * 12
        day_counter = Counter()
        for r in approved:
            ev = r["event_date"]
            if not ev:
                continue
            m = int(str(ev)[5:7])
            month_counts[m - 1] += 1
            day_counter[str(ev)[:10]] += 1

        # --- contributors (distinct submitters of approved events) ---
        contributors = len({r["user_id"] for r in approved})

        # --- views ---
        total_views = sum((r["view_count"] or 0) for r in approved)

        # --- band mentions — источник и матчер 1:1 как у /network (эталон) ---
        # Читаем posters_web.db без отменённых афиш и с теми же exclusions,
        # поэтому «Группы года» совпадают с узлами графа один-в-один.
        band_counts = Counter()
        for r in band_rows:
            clean = _strip_html(r["caption"])
            if not clean:
                continue
            chat_str, msg_str = _channel_keys(r)
            for canon, aliases in bands.items():
                if msg_str and _is_excluded(exclusions, canon, chat_str, msg_str):
                    continue
                for term in [canon] + aliases:
                    if term and re.search(
                        r"(?<![\w])" + re.escape(term) + r"(?![\w])",
                        clean, re.IGNORECASE,
                    ):
                        band_counts[canon] += 1
                        break

        # --- first / last / most-viewed event ---
        dated = [r for r in approved if r["event_date"]]
        dated.sort(key=lambda r: str(r["event_date"]))
        first_event = _poster_ref(dated[0], bands) if dated else None
        last_event = _poster_ref(dated[-1], bands) if dated else None

        most_viewed_row = max(approved, key=lambda r: (r["view_count"] or 0),
                              default=None)
        most_viewed = None
        if most_viewed_row and (most_viewed_row["view_count"] or 0) > 0:
            most_viewed = _poster_ref(most_viewed_row, bands)
            most_viewed["views"] = most_viewed_row["view_count"] or 0

        # --- mosaic: newest 12 approved events with a picture ---
        mosaic_rows = sorted(
            [r for r in approved if r["photo_file_id"]],
            key=lambda r: str(r["event_date"] or r["created_at"] or ""),
            reverse=True,
        )[:12]
        mosaic = [_poster_ref(r, bands) for r in mosaic_rows]

        # --- moderation roast (who declined whom, and why) ---
        decline_by = Counter(r["mod"] for r in declined_rows if r["mod"])
        decline_reasons = Counter(r["decline_reason"] for r in declined_rows)
        self_declined = sum(1 for r in declined_rows
                            if r["user_id"] and r["user_id"] == r["moderated_by"])
        top_decliner = decline_by.most_common(1)

    # --- cancelled events (web mirror) ---
    cancelled = 0
    wdb = settings.web_database_path
    if os.path.isfile(wdb):
        try:
            approved_ids = {r["id"] for r in approved}
            with sqlite3.connect(wdb) as wconn:
                for (pid,) in wconn.execute(
                    "SELECT id FROM web_posters WHERE COALESCE(is_cancelled,0)=1"
                ):
                    if pid in approved_ids:
                        cancelled += 1
        except sqlite3.Error:
            pass

    # --- top bands with logos: band_info.json first (explicit logo path),
    #     then the auto-downloaded avatar cache from the /network graph. ---
    top_bands = []
    try:
        from web.network import _cached_logo, _load_band_info
        band_info = _load_band_info()
    except Exception:
        _cached_logo = lambda _b: None     # noqa: E731
        band_info = {}
    for name, count in band_counts.most_common(20):
        logo = (band_info.get(name) or {}).get("logo") or _cached_logo(name)
        top_bands.append({"name": name, "count": count, "logo": logo})

    # --- moderation quality ---
    # PENDING is intentionally excluded from every rate: the recap is shown
    # publicly and must not hint at posters still waiting in the queue.
    decided = len(approved) + declined
    approval_rate = round(len(approved) / decided * 100) if decided else 0

    # --- scene graph stats (reuse /network build) ---
    net = {"nodes": 0, "edges": 0, "communities": 0}
    try:
        from web.network import build_network_data
        net = build_network_data().get("stats", net)
    except Exception:
        pass

    # --- peaks ---
    peak_month_idx = month_counts.index(max(month_counts)) if any(month_counts) else 0
    busiest_day = day_counter.most_common(1)
    busiest_day = busiest_day[0] if busiest_day else None

    return {
        "year": year,
        "totals": {
            "approved": len(approved),
            "declined": declined,
            # decided == approved + declined (PENDING excluded on purpose)
            "total": len(approved) + declined,
            "views": total_views,
            "contributors": contributors,
            "bands": len(band_counts),
            "cancelled": cancelled,
            "approval_rate": approval_rate,
        },
        "months": [{"num": i + 1, "label": MONTHS_SHORT[i],
                    "full": MONTHS_FULL[i], "count": c}
                   for i, c in enumerate(month_counts)],
        "peak_month": {"label": MONTHS_FULL[peak_month_idx],
                       "count": month_counts[peak_month_idx]},
        "busiest_day": busiest_day,
        "moderation": {
            "top_decliner": ({"name": top_decliner[0][0],
                              "count": top_decliner[0][1]}
                             if top_decliner else None),
            "self_declined": self_declined,
            "reasons": [{"key": k, "label": REASON_LABELS.get(k, k), "count": c}
                        for k, c in decline_reasons.most_common()],
        },
        "top_bands": top_bands,
        "most_viewed": most_viewed,
        "first_event": first_event,
        "last_event": last_event,
        "mosaic": mosaic,
        "network": net,
        "community": _community_growth(),
    }


def build_recap(year: int | None = None, force: bool = False) -> dict:
    """Return the year-in-review payload. ``year`` defaults to the newest year
    present in the data. Cached per-year for CACHE_TTL seconds."""
    db = settings.database_path
    try:
        with sqlite3.connect(db) as conn:
            years = _available_years(conn)
    except sqlite3.Error:
        years = []

    if year is None:
        year = years[-1] if years else None
    if year is None:
        from datetime import datetime
        year = datetime.now().year

    now = time.monotonic()
    cached = _CACHE.get(year)
    if not force and cached and (now - cached[0]) < CACHE_TTL:
        return cached[1]

    # single-flight: первая нить собирает, остальные ждут и берут готовое
    with _BUILD_LOCK:
        now = time.monotonic()
        cached = _CACHE.get(year)
        if not force and cached and (now - cached[0]) < CACHE_TTL:
            return cached[1]
        data = _stats_for_year(year)
        data["available_years"] = years
        _CACHE[year] = (now, data)
        return data
