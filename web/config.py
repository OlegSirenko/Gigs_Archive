"""
Web-specific configuration.

Loaded from environment variables / .env (same file the bot uses).
All values have safe defaults so the site can boot without extra setup:
  - ADMIN_USERNAMES falls back to an empty list -> use `python -m web.manage add-admin ...`
    which writes web/admins.json.
  - SECRET_KEY is auto-generated and persisted to web/.secret_key on first run.
"""

import json
import os
import secrets

WEB_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(WEB_DIR)
STATIC_ROOT_DIR = os.path.join(PROJECT_ROOT, "web_static")


def _parse_env_file(path: str) -> dict:
    result = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            result[key.strip()] = value.strip().strip("'\"")
    return result


def _load_dotenv_once():
    """Load project .env into os.environ (without overriding real env vars)."""
    env_path = os.path.join(PROJECT_ROOT, ".env")
    if not os.path.isfile(env_path):
        return
    try:
        from dotenv import load_dotenv
        load_dotenv(env_path, override=False)
        return
    except ImportError:
        pass
    for key, value in _parse_env_file(env_path).items():
        os.environ.setdefault(key, value)


_load_dotenv_once()


def _get_secret_key() -> str:
    """SECRET_KEY env var > persisted web/.secret_key > newly generated one."""
    env_key = os.environ.get("SECRET_KEY")
    if env_key:
        return env_key
    key_file = os.path.join(WEB_DIR, ".secret_key")
    if os.path.isfile(key_file):
        with open(key_file) as f:
            key = f.read().strip()
        if key:
            return key
    key = secrets.token_hex(32)
    try:
        with open(key_file, "w") as f:
            f.write(key)
    except OSError:
        pass
    return key


class WebSettings:
    def __init__(self):
        # --- Database (shared with the Telegram bot) ---
        # If .env sets DATABASE_PATH but the file doesn't exist yet, fall back
        # to the project's conventional DB name so both apps point at one file.
        db_path = os.environ.get("DATABASE_PATH", "gigs_archive.db")
        if not os.path.isabs(db_path) and not os.path.isfile(db_path):
            alt = os.path.join(PROJECT_ROOT, "gigs_archive.db")
            if os.path.isfile(alt):
                db_path = alt
        if not os.path.isabs(db_path):
            db_path = os.path.join(PROJECT_ROOT, db_path)
        self.database_path = db_path
        self.database_url = f"sqlite:///{db_path}"

        # --- Web-only database (posters_web.db) ---
        # The site keeps its own small DB for the events it displays: only the
        # APPROVED ones are copied here, with the few columns the web needs
        # (id / caption / event_date / is_cancelled). This file is written by
        # the WEB APP ONLY — the bot never sees it.
        wdb = os.environ.get("WEB_POSTERS_DATABASE_PATH", "posters_web.db")
        if not os.path.isabs(wdb):
            wdb = os.path.join(PROJECT_ROOT, wdb)
        self.web_database_path = wdb
        self.web_database_url = f"sqlite:///{wdb}"

        # --- Sync policy: gigs_archive.db -> posters_web.db ---
        # posters_web.db is refreshed from the bot DB at three trigger points:
        #   1. on web app startup (web/app.py);
        #   2. admin panel button POST /admin/posters/sync;
        #   3. lazily on public page requests, at most once every N minutes
        #      (web/routes/public.py::_refresh_web_db_throttled).
        # Set to 0 to disable trigger point 3 (startup + admin only).
        self.sync_min_interval_minutes = int(
            os.environ.get("WEB_SYNC_MIN_INTERVAL", "5"))

        # --- "Canceled" watermark over poster images ---
        # Word drawn diagonally in red on the poster picture of a cancelled
        # event (see web/cancelled_images.py). Editable in the admin panel
        # (settings table inside posters_web.db); this env value is the default.
        self.cancelled_label_ru = os.environ.get(
            "CANCELLED_LABEL_RU", os.environ.get("CANCELLED_LABEL", "Отменено"))
        self.cancelled_label_en = os.environ.get(
            "CANCELLED_LABEL_EN", "Canceled")
        # Rendered watermarks cache (kept OUT of /web_static/uploads, which is
        # reserved for article-editor uploads).
        self.watermarks_dir = os.environ.get(
            "WATERMARKS_DIR",
            os.path.join(STATIC_ROOT_DIR, "img", "watermarks"))

        # --- Auth ---
        self.secret_key = _get_secret_key()
        # Comma-separated usernames allowed to log in as admin
        # (Telegram usernames, case-insensitive). Also see web/admins.json.
        self.admin_usernames = {
            u.strip().lstrip("@").lower()
            for u in os.environ.get("ADMIN_USERNAMES", "").split(",")
            if u.strip()
        }
        self.admins_json_path = os.path.join(WEB_DIR, "admins.json")
        # Permanent admin passwords (PBKDF2 hashes) — web/admin_passwords.json
        self.admin_passwords_path = os.path.join(WEB_DIR, "admin_passwords.json")

        # --- Session cookie ---
        self.session_cookie_name = "gigs_session"
        self.session_max_age = 60 * 60 * 24 * 7  # 1 week

        # --- Site meta ---
        self.site_title = os.environ.get("SITE_TITLE", "GigsArchive")
        # Short brand name used in <title> and og:site_name (keeps search
        # engines from showing long marketing titles like "Gigs Archive — ...").
        self.site_name = os.environ.get("SITE_NAME", "GigsArchive")
        # Meta description shown in search results (Google/Yandex snippets).
        self.site_description = os.environ.get(
            "SITE_DESCRIPTION",
            "GigsArchive — все концерты на одной стене: афиши, которые "
            "публикует сообщество через Telegram-бота, собраны, проверены "
            "и сохранены.",
        )
        # Absolute public origin of the site, used to build absolute URLs in
        # sitemap.xml (Yandex requires full http(s)://host/... addresses).
        # Example: SITE_URL=https://gigs-archive.ru  (trailing slash optional)
        # If not set, the Host header of the incoming request is used.
        self.site_url = os.environ.get("SITE_URL", "").rstrip("/")
        # Public Telegram channel username (links are built as https://t.me/<name>)
        self.telegram_channel = os.environ.get("TELEGRAM_CHANNEL", "GigsArchive")

        # --- Скрытая тестовая карта /network_test ---
        # По умолчанию включена, но нигде не linked и закрыта от индексации.
        # NETWORK_TEST_KEY (если задан) превращает URL в /network_test?key=...
        self.network_test_enabled = os.environ.get(
            "NETWORK_TEST_ENABLED", "1").strip().lower() not in (
                "0", "false", "no", "off", "")
        self.network_test_key = os.environ.get("NETWORK_TEST_KEY", "").strip()

        # --- Community growth (shown on /recap) ---
        # Where the Telegram audience started and where it is now. ``start`` is
        # a fixed historical fact; ``now`` is only a fallback — when the Bot API
        # is reachable the live channel member count (getChatMemberCount) wins.
        self.community_start_subscribers = int(
            os.environ.get("COMMUNITY_START_SUBSCRIBERS", "158"))
        self.community_now_subscribers = int(
            os.environ.get("COMMUNITY_NOW_SUBSCRIBERS", "370"))
        # Public repo with the source code of the bot + website (link in the
        # footer). Set SOURCE_REPO_URL="" to hide the link entirely.
        self.source_repo_url = os.environ.get(
            "SOURCE_REPO_URL",
            "https://github.com/OlegSirenko/Gigs_Archive",
        ).strip()
        self.bot_token = os.environ.get("BOT_TOKEN", "NONE")
        # --- Logo ---
        # The site logo lives in web_static/img/. If it is missing, the
        # `python -m web.logo` command downloads the channel's photo from
        # Telegram (no login required) into that folder.
        self.logo_url = None
        for _ext in ("jpg", "png", "webp"):
            _p = os.path.join(STATIC_ROOT_DIR, "img", f"logo.{_ext}")
            if os.path.isfile(_p):
                self.logo_path = _p
                self.logo_url = f"/img/logo.{_ext}"
                break
        else:
            self.logo_path = os.path.join(STATIC_ROOT_DIR, "img", "logo.jpg")

        # --- Telegram poster images (re-posted from the bot/channel) ---
        # Public Bot API endpoint that serves channel photos, e.g.
        # https://raw.gigs-archive.example.org/photos/{chat_id}_{message_id}.jpg
        self.poster_image_url_template = os.environ.get(
            "POSTER_IMAGE_URL_TEMPLATE", ""
        )
        # Local folder used by the telegram importer to download photos into
        self.posters_dir = os.environ.get(
            "POSTERS_DIR",
            os.path.join(os.path.dirname(WEB_DIR), "web_static", "posters"),
        )
        # Static mount point served by the app
        self.static_url_path = "/static"

        # --- Telegram API (used only by the importer script) ---
        self.bot_token = os.environ.get("BOT_TOKEN", "")
        self.main_channel_id = os.environ.get("MAIN_CHANNEL_ID", "")

    def admins_file_usernames(self) -> set:
        """Extra admin usernames stored in web/admins.json."""
        try:
            with open(self.admins_json_path, encoding="utf-8") as f:
                data = json.load(f)
            return {str(u).lstrip("@").lower() for u in data.get("admins", [])}
        except (OSError, ValueError):
            return set()

    def is_admin_username(self, username: str | None) -> bool:
        if not username:
            return False
        return username.lstrip("@").lower() in self.all_admin_usernames()

    def all_admin_usernames(self) -> set:
        return self.admin_usernames | self.admins_file_usernames()

    def add_admin_username(self, username: str):
        username = username.lstrip("@").lower()
        current = sorted(self.all_admin_usernames())
        if username not in current:
            current.append(username)
        with open(self.admins_json_path, "w", encoding="utf-8") as f:
            json.dump({"admins": current}, f, indent=2, ensure_ascii=False)

    # ---------- permanent admin passwords ----------

    def admin_password_hashes(self) -> dict:
        """username -> password-hash record (web/admin_passwords.json)."""
        try:
            from web.passwords import AdminPasswordStore
            return AdminPasswordStore(self.admin_passwords_path)._read()
        except Exception:
            return {}

    def has_admin_password(self, username: str | None) -> bool:
        if not username:
            return False
        return username.lstrip("@").lower() in self.admin_password_hashes()

    def verify_admin_password(self, username: str | None, password: str | None) -> bool:
        """True if `username` is an admin AND the password matches its hash."""
        if not self.is_admin_username(username):
            return False
        from web.passwords import password_store
        return password_store.verify(username, password)

    @property
    def poster_image_base(self) -> str:
        """Directory of locally imported poster images (served under /static/posters)."""
        return self.posters_dir


settings = WebSettings()
