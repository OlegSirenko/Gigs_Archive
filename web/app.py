import os

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import FileResponse, HTMLResponse

from web.config import settings
from web.articles_db import articles_db_path, init_articles_db
from web.database import init_web_db
from web.routes import public as public_routes
from web.routes import admin as admin_routes
from web.sitemap import register_seo_routes

# ИСПРАВЛЕННЫЕ ИМПОРТЫ (разделены по правильным файлам)
from web.helpers import render_body, first_line, poster_image_url
from web.cancelled_images import ensure_uploads_dirs, init_web_settings
from web.database import sync_web_posters
from web.posters import telegram_post_link

from web import i18n_web

def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.site_title,
        docs_url=None, 
        redoc_url=None,
    )

    # 0. Гарантируем существование таблиц:
    #    - общая база бота (users, posters) — gigs_archive.db
    #    - отдельная база статей (web_articles) — articles.db
    # create_all() идемпотентен: уже созданные таблицы и данные не трогаются.
    init_web_db()
    init_articles_db()

    # Веб-база афиш (posters_web.db): таблица настроек + копия одобренных
    # событий из базы бота. Идемпотентно; базу бота не меняем никогда.
    try:
        init_web_settings()
        sync_web_posters()
    except Exception as exc:            # сайт должен подняться даже без БД
        print(f"[web] posters_web.db sync skipped: {exc}")

    # 1. Подключение статических файлов (CSS, JS, картинки)
    static_dir = os.path.join(os.path.dirname(__file__), "..", "web_static")
    os.makedirs(static_dir, exist_ok=True)
    os.makedirs(settings.posters_dir, exist_ok=True)

    # Картинки, загружаемые из админки (вставки в текст и обложки):
    # web_static/uploads -> /static/uploads (через тот же StaticFiles mount)
    from web.image_storage import ensure_uploads_dir
    ensure_uploads_dir()
    ensure_uploads_dirs()  # кэш картинок с водяным знаком «Отменено»
    
    # Fix: Ensure static directory exists and mount properly
    if not os.path.exists(static_dir):
        os.makedirs(static_dir, exist_ok=True)
    
    # Mount static files with proper configuration
    app.mount("/static", StaticFiles(directory=static_dir, check_dir=False), name="static")

    # Secret /Underground_guide page: original venue photos and logos.
    underground_media_dir = os.path.join(os.path.dirname(__file__), "..", "GigsTest_Static")
    if os.path.isdir(underground_media_dir):
        app.mount(
            "/underground-media",
            StaticFiles(directory=underground_media_dir, check_dir=False),
            name="underground_media",
        )

    # ------------------------------------------------------------------
    # Secret static page: /Underground_guide
    # Not linked from the site, not in sitemap, noindex header + meta.
    # HTML/CSS/JS live in web_static/underground/.
    # ------------------------------------------------------------------
    @app.get("/Underground_guide", response_class=HTMLResponse, include_in_schema=False)
    @app.get("/Underground_guide/", response_class=HTMLResponse, include_in_schema=False)
    async def underground_guide():
        page = os.path.join(static_dir, "underground", "index.html")
        return FileResponse(
            page,
            media_type="text/html",
            headers={
                "X-Robots-Tag": "noindex, nofollow, noarchive, nosnippet",
                "Cache-Control": "no-cache",
            },
        )

    templates_dir = os.path.join(os.path.dirname(__file__), "templates")
    templates = Jinja2Templates(directory=templates_dir)
    
    templates.env.filters["firstline"] = first_line
    templates.env.filters["posterimg"] = poster_image_url
    
    # !!! ДОБАВИТЬ ЭТИ ДВЕ СТРОКИ !!!
    print(f"!!! [APP.PY] Фильтр 'posterimg' указывает на функцию из модуля: {poster_image_url.__module__}")
    print(f"!!! [APP.PY] Адрес функции в памяти: {id(poster_image_url)}")
    
    templates.env.filters["tglink"] = telegram_post_link
    templates.env.filters["renderbody"] = render_body
    templates.env.filters["ru_date"] = i18n_web.ru_date
    templates.env.filters["ru_datetime"] = i18n_web.ru_datetime
    templates.env.filters["ru_date_short"] = i18n_web.ru_date_short
    templates.env.filters["kind_label"] = i18n_web.kind_label
    
    app.state.templates = templates

    # 3. Подключение роутеров (самое важное!)
    app.include_router(public_routes.router)
    app.include_router(admin_routes.router)

    # 3b. sitemap.xml и robots.txt для Яндекса (генерируются на лету из БД)
    register_seo_routes(app)

    # 4. Обработчик 404
    @app.exception_handler(404)
    async def not_found(request: Request, exc):
        return templates.TemplateResponse(request, "404.html", {
            "site_title": settings.site_title,
            "site_name": settings.site_name,
            "site_description": settings.site_description,
            "site_url": settings.site_url,
            "canonical_url": None,
            "telegram_channel": settings.telegram_channel,
            "source_repo_url": settings.source_repo_url,
            "current_user": None,
        }, status_code=404)

    # 5. Health check
    @app.get("/healthz", response_class=HTMLResponse, include_in_schema=False)
    def health():
        ok = os.path.isfile(settings.database_path)
        ok_articles = os.path.isfile(articles_db_path)
        return ("<pre>Gigs Archive web — DB: %s (%s) | Articles DB: %s (%s)</pre>"
                % (settings.database_path, 'found' if ok else 'not created yet',
                   articles_db_path, 'found' if ok_articles else 'not created yet'))

    @app.get("/yandex_70bfce2ae505e016.html", response_class=HTMLResponse)
    async def yandex_verification():
        return """
        <html>
            <head>
                <meta http-equiv="Content-Type" content="text/html; charset=UTF-8">
            </head>
            <body>Verification: 70bfce2ae505e016</body>
        </html>
        """

    # Отладочный вывод маршрутов
    print("\n=== ЗАРЕГИСТРИРОВАННЫЕ МАРШРУТЫ ===")
    for route in app.routes:
        if hasattr(route, "path"):
            print(f" -> {route.path}")
    print("=====================================\n")

    return app

# Создаем экземпляр приложения для uvicorn
app = create_app()