"""Получить ЛОГОТИП (аватар) группы по ссылке на соцсеть.

Поддерживает:
  * Instagram **профиль** — ``https://www.instagram.com/<user>/``.
    Аватар отдаётся в ``<meta property="og:image">``, НО только «ботовым»
    user-agent'ам (facebookexternalhit / Twitterbot / Googlebot). Обычному
    браузеру Instagram отдаёт JS-стену без og:image, поэтому здесь для
    instagram.com подставляется crawler-UA.
  * Instagram **пост** — ``instagram.com/p/<code>/`` — делегируется в
    ``utils.image_link.fetch_image_from_link`` (уже есть в проекте).
  * Telegram — ``https://t.me/<user>`` (канал или аккаунт). Превью-страница
    содержит ``og:image`` с аватаркой и отдаётся без логина (тем же приёмом
    пользуется ``web/logo.py`` для логотипа канала).

Публичный API:
    profile_page_url(url) -> str | None
    fetch_logo(url, *, timeout, max_bytes, trace) -> LinkedImage | None

Ручная проверка:
    python3 -m utils.social_logo https://t.me/GigsArchive --save logo.jpg
"""

from __future__ import annotations

import html as html_lib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional

from utils.image_link import LinkedImage, fetch_image_from_link, is_instagram_link

DEFAULT_TIMEOUT = 20.0
DEFAULT_MAX_BYTES = 6 * 1024 * 1024       # аватарки маленькие, с запасом
MAX_HTML_BYTES = 4 * 1024 * 1024

# Instagram отдаёт og:image только краулерам — иначе вернёт JS-стену.
CRAWLER_UA = "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)"
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/122.0 Safari/537.36")
# Мобильный UA + app-id для неофициального JSON-API Instagram (без логина).
_IG_APP_UA = ("Instagram 219.0.0.12.117 Android (26/8.0.0; 480dpi; 1080x1920; "
              "OnePlus; 6T; OnePlus; qcom; en_US; 262221487)")
_IG_APP_ID = "936619743392459"

# og:image в любом порядке атрибутов (property/name может идти до или после content)
_OG_IMAGE_PATTERNS = (
    re.compile(r'<meta\b[^>]*?(?:property|name)\s*=\s*["\']og:image(?::secure_url)?["\']'
               r'[^>]*?content\s*=\s*["\']([^"\']+)["\']', re.I | re.S),
    re.compile(r'<meta\b[^>]*?content\s*=\s*["\']([^"\']+)["\'][^>]*?'
               r'(?:property|name)\s*=\s*["\']og:image(?::secure_url)?["\']', re.I | re.S),
)

_IG_HOST = "instagram.com"
_TG_HOSTS = ("t.me", "telegram.me", "telegram.dog", "telegram.org")

_IG_PROFILE_RE = re.compile(
    r'^https?://(?:www\.)?instagram\.com/([A-Za-z0-9_.]+)/?(?:[?#].*)?$', re.I)
_TG_PROFILE_RE = re.compile(
    r'^https?://(?:www\.)?(?:t\.me|telegram\.me)/(?:s/)?([A-Za-z0-9_]+)/?(?:[?#].*)?$',
    re.I)


def _host(url: str) -> str:
    m = re.match(r'^https?://([^/]+)', url.strip(), re.I)
    return (m.group(1) if m else "").lower().lstrip("www.")


def _is_instagram(url: str) -> bool:
    return _IG_HOST in _host(url)


def _is_telegram(url: str) -> bool:
    return any(h in _host(url) for h in _TG_HOSTS)


# --- общие утилиты (используются и web/network.py, и fetch_band_logos.py) ---
PLACEHOLDER_HOSTS = ("example.com", "example.org", "example.net")

_EXT_BY_MAGIC = (
    (b"\xff\xd8\xff", ".jpg"),
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"GIF8", ".gif"),
)


def detect_ext(data: bytes) -> str:
    for magic, ext in _EXT_BY_MAGIC:
        if data.startswith(magic):
            return ext
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return ".jpg"


def slug_for(name: str) -> str:
    """Безопасное имя файла для группы. Кириллица -> стабильный band-<hash>."""
    s = re.sub(r"[^0-9A-Za-z]+", "-", name or "").strip("-").lower()
    if not s:
        import hashlib
        s = "band-" + hashlib.md5((name or "").encode("utf-8")).hexdigest()[:10]
    return s[:60]


def is_placeholder_logo(url: str) -> bool:
    """Пусто или заведомо «рыбный» URL (example.com) — считаем, что лого нет."""
    if not url:
        return True
    low = url.lower()
    return any(h in low for h in PLACEHOLDER_HOSTS)


def candidate_urls(entry: dict) -> list:
    """Ссылки профиля для попытки скачать аватар, в порядке предпочтения:
    Instagram-профиль -> Telegram -> Instagram-пост -> прочее."""
    urls = []
    for key in ("instagram", "telegram"):        # явные поля, если есть
        v = entry.get(key)
        if isinstance(v, str) and v.strip():
            urls.append(v.strip())
    social = entry.get("social") or {}
    if isinstance(social, dict):
        for v in social.values():
            if isinstance(v, str) and v.strip():
                urls.append(v.strip())
    seen, uniq = set(), []
    for u in urls:
        if u and u not in seen:
            seen.add(u)
            uniq.append(u)
    return sorted(uniq, key=_url_rank)


def _url_rank(url: str) -> int:
    """Порядок предпочтения источника аватарки (меньше — важнее)."""
    is_post = is_instagram_link(url)
    if profile_page_url(url) and not is_post:
        return 0 if "instagram" in url.lower() else 1
    if _is_telegram(url):
        return 1
    if is_post:
        return 2
    return 3


def profile_page_url(url: str) -> Optional[str]:
    """Привести ссылку на профиль/канал к странице, у которой og:image = аватар.

    Возвращает None, если ссылка не похожа на профиль соцсети.
    """
    if not url:
        return None
    url = url.strip().split()[0]
    if not url.lower().startswith(("http://", "https://")):
        url = "https://" + url

    m = _TG_PROFILE_RE.match(url)
    if m:
        return f"https://t.me/{m.group(1)}"

    m = _IG_PROFILE_RE.match(url)
    if m:
        name = m.group(1)
        # /p, /reel, /explore ... — это не профиль
        if name.lower() in ("p", "reel", "reels", "tv", "explore", "stories"):
            return None
        return f"https://www.instagram.com/{name}/"

    # уже какая-то страница известной соцсети — пробуем как есть
    if _is_telegram(url) or _is_instagram(url):
        return url
    return None


def _looks_like_image(data: bytes, content_type: str = "") -> bool:
    if content_type.lower().startswith("image/"):
        return True
    return data.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n",
                            b"GIF87a", b"GIF89a", b"BM"))


def _http_get(url: str, *, timeout: float, max_bytes: int, user_agent: str,
              referer: str = "", trace: Optional[list] = None):
    """GET с ограничением размера -> (final_url, headers, body) | None."""
    def log(msg):
        if trace is not None:
            trace.append(msg)

    headers = {
        "User-Agent": user_agent,
        "Accept": "text/html,image/*,*/*;q=0.8",
        "Accept-Language": "ru,en;q=0.8",
    }
    if referer:
        headers["Referer"] = referer
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            final_url = resp.geturl() or url
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            body = resp.read(max_bytes + 1)
    except urllib.error.HTTPError as e:
        log(f"[logo]   HTTP {e.code}: {e.reason}")
        return None
    except urllib.error.URLError as e:
        log(f"[logo]   сеть: {e.reason!r}")
        return None
    except (ValueError, TimeoutError, OSError) as e:
        log(f"[logo]   сеть: {e!r}")
        return None
    if len(body) > max_bytes:
        log(f"[logo]   ответ слишком большой: {len(body)} > {max_bytes}")
        return None
    return final_url, hdrs, body


def _download_image(image_url, *, referer="", timeout, max_bytes,
                    trace=None, user_agent=BROWSER_UA):
    """Скачать картинку по прямому URL -> LinkedImage | None."""
    if not image_url:
        return None
    got = _http_get(image_url, timeout=timeout, max_bytes=max_bytes,
                    user_agent=user_agent, referer=referer, trace=trace)
    if not got:
        return None
    final, headers, data = got
    ctype = (headers.get("content-type") or "").split(";")[0].strip()
    if not _looks_like_image(data, ctype):
        if trace is not None:
            trace.append(f"[logo]   не картинка ({ctype or '?'})")
        return None
    return LinkedImage(data=data, content_type=ctype, image_url=final,
                       source_url=referer)


def _og_image_from_page(page_url, *, user_agent, timeout, max_bytes, trace=None):
    """GET страницы профиля и достать аватар из og:image (или прямую картинку)."""
    page = _http_get(page_url, timeout=timeout, max_bytes=MAX_HTML_BYTES,
                     user_agent=user_agent, trace=trace)
    if not page:
        return None
    final_url, headers, body = page
    ctype = (headers.get("content-type") or "").split(";")[0].strip().lower()
    if _looks_like_image(body, ctype):
        return LinkedImage(data=body, content_type=ctype, image_url=final_url,
                           source_url=page_url)
    markup = body.decode("utf-8", errors="replace")
    image_url = None
    for pat in _OG_IMAGE_PATTERNS:
        m = pat.search(markup)
        if m:
            image_url = html_lib.unescape(m.group(1).strip())
            break
    if not image_url:
        if trace is not None:
            trace.append("[logo]   og:image не найден (закрыт / нет аватарки?)")
        return None
    if "rsrc.php" in image_url:  # заставка приложения Instagram, а не аватар
        if trace is not None:
            trace.append("[logo]   og:image = иконка приложения, пропуск")
        return None
    if trace is not None:
        trace.append(f"[logo]   og:image: {image_url}")
    return _download_image(image_url, referer=page_url, timeout=timeout,
                           max_bytes=max_bytes, trace=trace, user_agent=user_agent)


def _ig_profile_pic(username, *, timeout, trace=None):
    """Аватар профиля Instagram через неофициальный JSON-API (без логина)."""
    api = (f"https://i.instagram.com/api/v1/users/web_profile_info/"
           f"?username={urllib.parse.quote(username)}")
    req = urllib.request.Request(api, headers={
        "User-Agent": _IG_APP_UA, "x-ig-app-id": _IG_APP_ID,
        "Accept": "*/*", "Accept-Language": "en-US,en;q=0.9",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(2 * 1024 * 1024)
    except Exception as exc:  # noqa: BLE001 - любой сбой -> без аватарки
        if trace is not None:
            trace.append(f"[logo]   IG api: {type(exc).__name__}")
        return None
    try:
        data = json.loads(raw.decode("utf-8", errors="replace"))
        user = (data.get("data") or {}).get("user") or {}
        pic = user.get("profile_pic_url_hd") or user.get("profile_pic_url")
    except (ValueError, AttributeError):
        pic = None
    if trace is not None:
        trace.append(f"[logo]   IG api pic: {str(pic)[:70]}")
    return pic


def _unavatar(kind, username, *, referer="", timeout, max_bytes, trace=None):
    """Запасной агрегатор аватарок unavatar.io (Instagram/Telegram и др.)."""
    return _download_image(f"https://unavatar.io/{kind}/{username}", referer=referer,
                           timeout=timeout, max_bytes=max_bytes, trace=trace)


def fetch_logo(
    url: str,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    max_bytes: int = DEFAULT_MAX_BYTES,
    trace: Optional[list] = None,
) -> Optional[LinkedImage]:
    """Скачать аватар по ссылке на профиль/пост/канал. Никогда не бросает.

    Пробует по очереди надёжные источники:
      * Instagram — JSON-API -> og:image (краулер) -> unavatar.io;
      * Telegram  — og:image (t.me) -> unavatar.io.
    """
    def log(msg):
        if trace is not None:
            trace.append(msg)

    if not url:
        return None
    url = url.strip()

    # Ссылка на пост Instagram — уже есть готовый загрузчик.
    if is_instagram_link(url):
        log("[logo] Instagram-пост -> utils.image_link.fetch_image_from_link")
        return fetch_image_from_link(url, timeout=timeout, max_bytes=max_bytes,
                                     trace=trace)

    page_url = profile_page_url(url)
    if not page_url:
        log(f"[logo] не похоже на профиль соцсети: {url!r}")
        return None

    if _is_instagram(page_url):
        m = _IG_PROFILE_RE.match(page_url)
        username = m.group(1) if m else ""
        log(f"[logo] Instagram-профиль: {username}")
        if username:
            pic = _ig_profile_pic(username, timeout=timeout, trace=trace)
            img = _download_image(pic, referer="https://www.instagram.com/",
                                  timeout=timeout, max_bytes=max_bytes, trace=trace)
            if img:
                return img
        img = _og_image_from_page(page_url, user_agent=CRAWLER_UA, timeout=timeout,
                                  max_bytes=max_bytes, trace=trace)
        if img:
            return img
        if username:
            img = _unavatar("instagram", username, referer=page_url,
                            timeout=timeout, max_bytes=max_bytes, trace=trace)
            if img:
                return img
        return None

    # Telegram (канал/аккаунт)
    log(f"[logo] Telegram: {page_url}")
    img = _og_image_from_page(page_url, user_agent=BROWSER_UA, timeout=timeout,
                              max_bytes=max_bytes, trace=trace)
    if img:
        return img
    m = _TG_PROFILE_RE.match(page_url)
    username = m.group(1) if m else ""
    if username:
        img = _unavatar("telegram", username, referer=page_url, timeout=timeout,
                        max_bytes=max_bytes, trace=trace)
        if img:
            return img
    return None


# --------------------------------------------------------------------------- #
#                    CLI: ручная проверка (python -m utils.social_logo)       #
# --------------------------------------------------------------------------- #
def _cli() -> int:
    import argparse
    import sys

    ap = argparse.ArgumentParser(description="Скачать аватар по ссылке на профиль соцсети")
    ap.add_argument("url", help="Instagram-профиль / Telegram-канал / Instagram-пост")
    ap.add_argument("--save", help="куда сохранить картинку (иначе не сохранять)")
    ap.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    args = ap.parse_args()

    trace: list = []
    img = fetch_logo(args.url, timeout=args.timeout, trace=trace)
    for line in trace:
        print(line, file=sys.stderr)
    if not img:
        print("не удалось получить логотип", file=sys.stderr)
        return 1
    print(f"OK: {len(img.data)} байт, type={img.content_type or '?'}, "
          f"url={img.image_url}")
    if args.save:
        with open(args.save, "wb") as f:
            f.write(img.data)
        print(f"сохранено -> {args.save}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
