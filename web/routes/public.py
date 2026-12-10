import hmac
import os
import time
import json
from datetime import datetime, timedelta
from fastapi import (APIRouter, BackgroundTasks, Body, HTTPException, Query,
                     Request)
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import or_
from sqlalchemy.orm import joinedload, noload

from web.articles_db import Article, get_article_session
from web.auth import get_current_user
from web.config import settings
from web.database import (GroupComment, ModerationStatus, Poster, User,
                          get_session, get_web_session, sync_web_posters)
from web.cancelled_images import (cancelled_image_url, get_cancelled_label,
                                  is_cancelled, render_and_cache)
from web.helpers import attach_cancel_flags, render_body
from web.posters import first_line, telegram_post_link
from web.helpers import poster_image_url
from web import i18n_web
from web import privacy
import httpx
from fastapi.responses import HTMLResponse, StreamingResponse, Response
import aiohttp
from fastapi.responses import StreamingResponse
from fastapi.responses import RedirectResponse



router = APIRouter()

# Инициализация Jinja2 и фильтров (как в оригинальном проекте)
templates = Jinja2Templates(directory="web/templates")
templates.env.filters["firstline"] = first_line
templates.env.filters["posterimg"] = poster_image_url
templates.env.filters["tglink"] = telegram_post_link
templates.env.filters["renderbody"] = render_body
templates.env.filters["ru_date"] = i18n_web.ru_date
templates.env.filters["ru_datetime"] = i18n_web.ru_datetime
templates.env.filters["ru_date_short"] = i18n_web.ru_date_short
templates.env.filters["kind_label"] = i18n_web.kind_label

# Last successful lazy-sync timestamp (see _refresh_web_db_throttled).
_last_web_sync_ts: float | None = None


def _attach_posters(articles):
    """Articles live in a separate DB from posters, so the ORM relationship is
    gone; load linked posters manually and attach them as a plain attribute
    (readable by templates after the session is closed)."""
    ids = {a.poster_id for a in articles if a.poster_id}
    if not ids:
        return
    with get_session() as s:
        by_id = {p.id: p for p in s.query(Poster).filter(Poster.id.in_(ids)).all()}
    for a in articles:
        a.poster = by_id.get(a.poster_id)

def _refresh_web_db_throttled() -> None:
    """Lazy sync of posters_web.db from the bot DB (gigs_archive.db).

    Trigger points for updating posters_web.db:
      1. App startup (web/app.py) — full sync when the site boots;
      2. Admin panel "Синхронизировать" button (POST /admin/posters/sync);
      3. THIS one — on public page requests, at most once every
         WEB_SYNC_MIN_INTERVAL minutes (default 5), so freshly approved
         events appear on the site even if nobody restarts it or clicks
         the button. The sync is cheap (one indexed SELECT + upserts of
         rows that actually changed) and idempotent.
    Set WEB_SYNC_MIN_INTERVAL=0 to disable request-time syncing entirely.
    Never touches gigs_archive.db; cancel flags in the web DB are preserved.
    """
    global _last_web_sync_ts
    min_interval = max(0, int(settings.sync_min_interval_minutes)) * 60
    if min_interval == 0:
        return
    now = time.monotonic()
    if _last_web_sync_ts and (now - _last_web_sync_ts) < min_interval:
        return
    _last_web_sync_ts = now  # set BEFORE the work so failures don't retry per-request
    try:
        added = sync_web_posters()
        if added:
            print(f"[web] lazy sync: {added} new event(s) copied to posters_web.db")
    except Exception as exc:
        print(f"[web] lazy sync skipped: {exc}")


# Cache-busting для /static/css/*: версия = максимальный mtime css-файлов.
# Так правки стилей (например, показ подписи кнопки на мобильных) подхватываются
# сразу, без «залипшего» закэшированного recap.css у клиента.
_asset_v_cache = {"ts": 0.0, "v": "1"}


def _asset_version() -> str:
    now = time.monotonic()
    if now - _asset_v_cache["ts"] < 60:
        return _asset_v_cache["v"]
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    css_dir = os.path.join(root, "web_static", "css")
    v = "1"
    try:
        v = str(max(int(os.path.getmtime(os.path.join(css_dir, f)))
                    for f in os.listdir(css_dir) if f.endswith(".css")))
    except (OSError, ValueError):
        pass
    _asset_v_cache.update(ts=now, v=v)
    return v


def _ctx(request: Request, **extra):
    user = get_current_user(request)
    try:
        cancelled_label = get_cancelled_label()
    except Exception:
        cancelled_label = ""
    return {
        "asset_v": _asset_version(),
        "site_title": settings.site_title,
        "site_name": settings.site_name,
        "site_description": settings.site_description,
        "site_url": settings.site_url,
        # Полный абсолютный URL текущей страницы для canonical/og:url
        "canonical_url": (settings.site_url or str(request.base_url).rstrip("/")) + request.url.path,
        "telegram_channel": settings.telegram_channel,
        # Ссылка на исходный код (бот + сайт) в футере. Пусто -> ссылка скрыта.
        "source_repo_url": settings.source_repo_url,
        "current_user": user,
        "now": datetime.now(),
        "timedelta": timedelta,
        # Сло для водяного знака на афишах отменённых событий (правится в
        # админке -> «Настройки»). Пустная строка, если веб-БД ещё не создана.
        "cancelled_label": cancelled_label,
        **extra,
    }

def _event_dt(p: Poster):
    """Нормализует дату события для корректного сравнения с now().

    Проблема: event_date может храниться как дата без времени (полночь,
    например из date-picker в боте) или как datetime с временем.
    Наивная полночь «сегодня» (00:00) при now()==04:45 ошибочно считалась
    прошедшей, хотя концерт в 20:00 ещё не начался.

    Правила:
    - если время события == 00:00 (дата без времени) — событие «весь день»:
      оно считается прошедшим только после окончания текущих суток;
    - иначе сравниваем дату+время напрямую.
    """
    dt = p.event_date
    if dt is None:
        return None
    if isinstance(dt, datetime):
        d = dt
    else:  # date без времени
        d = datetime.combine(dt, datetime.min.time())
    if d.hour == 0 and d.minute == 0 and d.second == 0:
        # дата хранится без времени -> событие актуально до конца суток
        return d.replace(hour=23, minute=59, second=59)
    return d


# ---------------- Home (Главная страница) ----------------
@router.get("/")
def home(request: Request):
    # Обновляем posters_web.db из базы бота не чаще раза в
    # WEB_SYNC_MIN_INTERVAL минут (см. _refresh_web_db_throttled).
    _refresh_web_db_throttled()
    now = datetime.now()
    with get_session() as s:
        approved = s.query(Poster).filter(Poster.status == ModerationStatus.APPROVED)

        # 1. Скорые события: у них ещё НЕ наступили дата И время.
        #    Событие «сегодня в 20:00» при now()==04:45 остаётся скорым
        #    и получает зелёный бейдж «Сегодня».
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        raw_upcoming = (
            approved.filter(
                or_(
                    Poster.event_date >= now,
                    Poster.event_date >= today_start,
                )
            )
            .order_by(Poster.event_date.asc())
            .limit(12)
            .all()
        )
        upcoming = sorted((p for p in raw_upcoming if _event_dt(p) >= now),
                          key=_event_dt)[:6]

        # 2. Недавно прошедшие события: реально завершились (наступили
        #    дата И время, либо законные сутки для событий без времени).
        raw_past = (
            approved.filter(Poster.event_date < now)
            .order_by(Poster.event_date.desc())
            .limit(12)
            .all()
        )
        past_events = sorted((p for p in raw_past if _event_dt(p) < now),
                             key=_event_dt, reverse=True)[:3]

        # Бейдж «Сегодня»: событие пройдёт в течение ближайших суток
        soon_cutoff = timedelta(hours=24)
        for p in upcoming:
            edt = _event_dt(p)
            p.is_soon = bool(edt and now <= edt <= now + soon_cutoff)

        # Флаг «отменено» из веб-БД (posters_web.db) — для карточек и штампа
        attach_cancel_flags(upcoming)
        attach_cancel_flags(past_events)

        total_events = s.query(Poster).filter(Poster.status == ModerationStatus.APPROVED).count()

    # Последние опубликованные статьи — из отдельной БД статей (articles.db)
    with get_article_session() as sa:
        recent_articles = (
            sa.query(Article)
            .filter(Article.is_published.is_(True))
            .order_by(Article.published_at.desc().nullslast(),
                      Article.updated_at.desc())
            .limit(3)
            .all()
        )
        total_articles = (sa.query(Article)
                          .filter(Article.is_published.is_(True)).count())

    return templates.TemplateResponse(request, "index.html", _ctx(
        request, 
        upcoming=upcoming,
        past_events=past_events, # Передаем новые данные
        total_events=total_events,
        recent_articles=recent_articles,
        total_articles=total_articles,
    ))


# ---------------- Privacy policy (Политика конфиденциальности) ----------------
# Страница показывает locales/privacy_<lang>.md в оформлении сайта.
# Тот же файл, что отдаёт Telegram-бот по кнопке «Политика конфиденциальности».
_PRIVACY_META = {
    "ru": {"title": "Политика конфиденциальности", "back": "На главную"},
    "en": {"title": "Privacy Policy", "back": "Back to home"},
}


@router.get("/privacy")
def privacy_page(
    request: Request,
    lang: str = Query("ru"),
):
    # Неизвестный язык не ломает страницу — мягко падаем на русский.
    lang = lang.lower() if lang.lower() in privacy.AVAILABLE_LANGS else "ru"
    meta = _PRIVACY_META.get(lang, _PRIVACY_META["ru"])
    return templates.TemplateResponse(request, "privacy.html", _ctx(
        request,
        content=privacy.render(lang),
        lang=lang,
        page_title=meta["title"],
        back_label=meta["back"],
    ))


# ---------------- Posters (Афиши) ----------------
@router.get("/posters")
def posters_list(
    request: Request,
    q: str = Query("", max_length=100),
    page: int = Query(1, ge=1),
    per_page: int = 12,
):
    with get_session() as s:
        query = s.query(Poster).filter(Poster.status == ModerationStatus.APPROVED)
        if q.strip():
            like = f"%{q.strip()}%"
            query = query.filter(or_(Poster.caption.ilike(like),
                                     Poster.moderator_notes.ilike(like)))
        total = query.count()
        items = (
            query.order_by(Poster.event_date.desc().nullslast(),
                           Poster.created_at.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )

    # Зелёный бейдж «Сегодня»: событие ещё не прошло И пройдёт в течение суток
    now = datetime.now()
    soon_cutoff = now + timedelta(hours=24)
    for p in items:
        edt = _event_dt(p)
        p.is_soon = bool(edt and now <= edt <= soon_cutoff)
    attach_cancel_flags(items)

    pages = max(1, (total + per_page - 1) // per_page)
    return templates.TemplateResponse(request, "posters.html", _ctx(
        request, posters=items, q=q, page=page, pages=pages, total=total,
    ))


@router.get("/posters/{poster_id}")
def poster_detail(request: Request, poster_id: int):
    print(f"!!! [ROUTE] Запрос на /posters/{poster_id}")
    
    with get_session() as s:
        poster = (s.query(Poster)
                  .outerjoin(User, Poster.user_id == User.telegram_id)
                  .options(joinedload(Poster.user))
                  .filter(
                      Poster.id == poster_id,
                      Poster.status == ModerationStatus.APPROVED,
                  ).first())
        
        print(f"!!! [ROUTE] Постер из БД: {'НАЙДЕН (ID=' + str(poster.id) + ')' if poster else 'НЕ НАЙДЕН'}")
        
        if not poster:
            return templates.TemplateResponse(request, "404.html", _ctx(request), status_code=404)
        
        poster.view_count = (poster.view_count or 0) + 1
        s.commit()
        poster.is_cancelled = is_cancelled(poster.id)
        
        # !!! ПРЯМОЙ ВЫЗОВ ФУНКЦИИ В ОБХОД ФИЛЬТРОВ JINJA2 !!!
        print("!!! [ПРЯМОЙ ВЫЗОВ] Вызываю poster_image_url напрямую из Python-кода...")
        manual_url = poster_image_url(poster)
        print(f"!!! [ПРЯМОЙ ВЫЗОВ] Результат прямого вызова: {manual_url}")
        
        return templates.TemplateResponse(request, "poster_detail.html", _ctx(
            request, 
            poster=poster,
            manual_test_url=manual_url  # <-- Передаем результат в шаблон
        ))

# ---------------- Articles (Статьи) ----------------
@router.get("/articles")
def articles_list(
    request: Request,
    kind: str = Query("", pattern="^(|article|interview|review)$"),
    page: int = Query(1, ge=1),
    per_page: int = 12,
):
    with get_article_session() as s:
        query = s.query(Article).filter(Article.is_published.is_(True))
        if kind:
            query = query.filter(Article.kind == kind)
        total = query.count()
        items = (query.order_by(Article.published_at.desc())
                 .offset((page - 1) * per_page)
                 .limit(per_page)
                 .all())
    _attach_posters(items)
    pages = max(1, (total + per_page - 1) // per_page)
    return templates.TemplateResponse(request, "articles.html", _ctx(
        request, articles=items, kind=kind, page=page, pages=pages, total=total,
    ))

@router.get("/articles/{slug}")
def article_detail(request: Request, slug: str):
    with get_article_session() as s:
        article = (s.query(Article)
                   .filter(
                       Article.slug == slug, Article.is_published.is_(True)
                   ).first())
        if not article:
            return templates.TemplateResponse(request, "404.html", _ctx(request), status_code=404)
    _attach_posters([article])
    return templates.TemplateResponse(request, "article_detail.html", _ctx(
        request, article=article,
    ))


# ---------------- Network (Граф групп) ----------------
def _json_for_script(obj) -> str:
    """json.dumps, безопасный для вставки внутрь <script>: «</» экранируем,
    чтобы строка вида "</script>" в данных не закрыла тег раньше времени."""
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


# ---------------- Комментарии к группам (карточка на /network) ----------------
_COMMENT_RATE = {}          # ip -> [timestamps]
_COMMENT_RATE_LOCK = __import__("threading").Lock()
_COMMENT_RATE_LIMIT = 5     # не больше N комментариев...
_COMMENT_RATE_WINDOW = 300  # ...за 5 минут с одного IP


def _comment_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return (request.client.host if request.client else "unknown")[:64]


@router.get("/api/group-comments")
def get_group_comments(group: str = Query(..., min_length=1, max_length=160)):
    """Visible comments for one group, newest last (chat order)."""
    with get_web_session() as s:
        rows = (s.query(GroupComment)
                .filter(GroupComment.group_name == group,
                        GroupComment.is_visible.is_(True))
                .order_by(GroupComment.created_at.asc(),
                          GroupComment.id.asc())
                .limit(100).all())
        return {"comments": [{
            "id": row.id,
            "group": row.group_name,
            "author_name": row.author_name,
            "text": row.text,
            "datetime": (row.created_at.isoformat()
                         if row.created_at else ""),
        } for row in rows]}


@router.post("/api/group-comments")
def add_group_comment(request: Request, payload: dict = Body(...)):
    """Add a public comment to a group card.

    No accounts on the public site, so we keep the barrier low: honeypot +
    simple per-IP throttle. The record is stored immediately and can be hidden
    later through ``is_visible``."""
    group = str(payload.get("group") or "").strip()
    author = " ".join(str(payload.get("author_name") or "").split())
    text = str(payload.get("text") or "").replace("\x00", "").strip()
    # Honeypot: обычный пользователь это поле не видит и не заполняет.
    if str(payload.get("website") or "").strip():
        return {"ok": True}
    if not group or len(group) > 160:
        return JSONResponse({"detail": "Некорректная группа"}, status_code=400)
    if not 2 <= len(author) <= 60:
        return JSONResponse({"detail": "Имя: от 2 до 60 символов"},
                            status_code=400)
    if not 2 <= len(text) <= 2000:
        return JSONResponse({"detail": "Текст: от 2 до 2000 символов"},
                            status_code=400)

    ip = _comment_ip(request)
    now = time.time()
    with _COMMENT_RATE_LOCK:
        history = [t for t in _COMMENT_RATE.get(ip, []) if now - t < _COMMENT_RATE_WINDOW]
        if len(history) >= _COMMENT_RATE_LIMIT:
            return JSONResponse({"detail": "Слишком много комментариев. "
                                           "Попробуйте через несколько минут."},
                                status_code=429)
        history.append(now)
        _COMMENT_RATE[ip] = history
        if len(_COMMENT_RATE) > 5000:
            _COMMENT_RATE.clear()
            _COMMENT_RATE[ip] = history

    with get_web_session() as s:
        row = GroupComment(group_name=group, author_name=author, text=text,
                           is_visible=True)
        s.add(row)
        s.commit()
        s.refresh(row)
        return {"ok": True, "comment": {
            "id": row.id,
            "group": row.group_name,
            "author_name": row.author_name,
            "text": row.text,
            "datetime": (row.created_at.isoformat()
                         if row.created_at else ""),
        }}


@router.get("/network")
def _network_response(request: Request, test_mode: bool = False):
    """Общий рендер /network и скрытого /network_test."""
    # Новые одобренные посты сначала попадают в posters_web.db (throttled sync),
    # затем граф видит изменившуюся подпись и пересобирается (см. web/network.py).
    _refresh_web_db_throttled()
    from web.network import build_network_data
    data = build_network_data()
    return templates.TemplateResponse(request, "network.html", _ctx(
        request,
        nodes_json=_json_for_script(data["nodes"]),
        edges_json=_json_for_script(data["edges"]),
        events_json=_json_for_script(data.get("events", [])),
        communities_json=_json_for_script(data.get("communities", [])),
        band_info_json=_json_for_script(data.get("band_info", {})),
        options_json=_json_for_script(data["options"]),
        version_json=_json_for_script(data["version"]),
        net_stats=data["stats"],
        test_mode=test_mode,
    ))


@router.get("/network")
def network_page(request: Request):
    resp = _network_response(request, False)
    # страница не персонализирована — даём браузеру/прокси короткий кэш
    resp.headers["Cache-Control"] = "public, max-age=60, stale-while-revalidate=300"
    return resp


@router.get("/network_test")
def network_test_page(request: Request, key: str = ""):
    """Скрытая тестовая карта.

    Не linked из навигации и sitemap, отдаёт noindex. Если задан
    NETWORK_TEST_KEY — требует ?key=<secret>; иначе доступна только по
    неочевидному URL и не индексируется.
    """
    if not settings.network_test_enabled:
        raise HTTPException(status_code=404, detail="Not Found")
    expected = settings.network_test_key
    if expected and not hmac.compare_digest(key, expected):
        # 404, а не 403: не подтверждаем существование скрытой страницы.
        raise HTTPException(status_code=404, detail="Not Found")
    resp = _network_response(request, True)
    resp.headers["Cache-Control"] = "private, no-store"
    resp.headers["X-Robots-Tag"] = "noindex, nofollow, noarchive"
    return resp


# ---- Auto-refresh API for /network (page polls these two endpoints) --------
# /version — крошечный ответ: меняется ли граф вообще.
# /data    — полный граф (лёгкий при 200 узлах), запрашивается только при
#            смене версии, чтобы не гонять десятки КБ зря.
@router.get("/api/network/version")
def network_version():
    _refresh_web_db_throttled()
    from web.network import build_network_data
    data = build_network_data()
    return {"version": data["version"], "stats": data["stats"]}


@router.get("/api/network/data")
def network_data():
    _refresh_web_db_throttled()
    from web.network import build_network_data
    data = build_network_data()
    return {
        "version": data["version"],
        "nodes": data["nodes"],
        "edges": data["edges"],
        "events": data.get("events", []),
        "communities": data.get("communities", []),
        "band_info": data.get("band_info", {}),
        "stats": data["stats"],
    }


# ---------------- Recap («Итоги года», non-personalised) ----------------
@router.get("/recap")
def recap_page(request: Request, year: int | None = Query(None)):
    _refresh_web_db_throttled()
    from web.recap import build_recap
    data = build_recap(year=year)
    resp = templates.TemplateResponse(request, "recap.html", _ctx(
        request,
        recap=data,
        recap_json=_json_for_script(data),
        page_title=f"Итоги {data['year']}",
    ))
    # страница не персонализирована — короткий общий кэш сглаживает всплески
    resp.headers["Cache-Control"] = "public, max-age=60, stale-while-revalidate=300"
    return resp


@router.get("/api/poster-image/{poster_id}")
async def proxy_poster_image(poster_id: int):
    """
    Безопасно проксирует картинку с Telegram. 
    Токен бота остается на сервере и никогда не передается в браузер.
    """
    with get_session() as s:
        poster = s.query(Poster).filter(
            Poster.id == poster_id,
            Poster.status == ModerationStatus.APPROVED
        ).first()
        
        if not poster or not poster.photo_file_id:
            return Response(content="Not Found", status_code=404)
        cancelled = is_cancelled(poster.id)
    
    from web.config import settings
    
    # 1. Запрашиваем путь к файлу через Bot API (внутри сервера)
    file_info_url = f"https://api.telegram.org/bot{settings.bot_token}/getFile"
    
    async with httpx.AsyncClient() as client:
        file_resp = await client.get(file_info_url, params={"file_id": poster.photo_file_id})
        file_data = file_resp.json()
        
        if not file_data.get("ok"):
            return Response(content="Telegram API Error", status_code=502)
            
        file_path = file_data["result"]["file_path"]

        # Отменённое событие: отдаём картинку с красным диагональным штампом
        # (Pillow). Рендер кэшируется на диске, поэтому штамп рисуется один раз.
        if cancelled:
            cached = cancelled_image_url(poster)
            if cached:
                return RedirectResponse(cached, status_code=302)

        # 2b. Already-rendered watermark sitting in the cache dir (e.g. rendered
        # by the admin panel right after the event was marked as cancelled).
        from web.cancelled_images import _cache_path
        cache_file = _cache_path(poster.id)
        if cancelled and os.path.isfile(cache_file):
            with open(cache_file, "rb") as fh:
                return Response(
                    content=fh.read(), media_type="image/jpeg",
                    headers={"Cache-Control": "public, max-age=86400"},
                )
        
        # 2. Скачиваем саму картинку с CDN Telegram (внутри сервера)
        cdn_url = f"https://api.telegram.org/file/bot{settings.bot_token}/{file_path}"
        img_resp = await client.get(cdn_url)
        
        if img_resp.status_code != 200:
            return Response(content="Failed to download image", status_code=502)
        
        # 3. Отдаем байты картинки браузеру напрямую из памяти нашего сервера
        # Браузер видит только ответ от НАШЕГО домена. Токен скрыт.
        if cancelled:
            stamped = render_and_cache(poster.id, img_resp.content)
            if stamped:
                return Response(
                    content=stamped,
                    media_type="image/jpeg",
                    headers={"Cache-Control": "public, max-age=3600"},
                )

        return Response(
            content=img_resp.content,
            media_type=img_resp.headers.get("content-type", "image/jpeg"),
            headers={
                "Cache-Control": "public, max-age=86400", # Разрешаем браузеру кэшировать на 1 день
            }
        )