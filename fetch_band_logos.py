#!/usr/bin/env python3
"""Заполнить логотипы групп в ``band_info.json`` из ссылок на соцсети.

Для каждой группы в ``band_info.json`` скрипт берёт ссылки из поля ``social``
(и/или отдельных полей ``instagram`` / ``telegram``), скачивает аватарку
профиля/канала и кладёт файл в ``web_static/img/bands/``, прописывая в
``band_info.json`` поле ``logo`` (путь ``/static/img/bands/<файл>``).

Ссылки ищет пользователь — скрипт лишь автоматизирует картинку.

Примеры:
    python3 fetch_band_logos.py                 # где logo пусто или example.com
    python3 fetch_band_logos.py --force         # перекачать все
    python3 fetch_band_logos.py --band "Le Fu"  # одна группа
    python3 fetch_band_logos.py --dry-run       # ничего не писать, показать
"""

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from web.config import STATIC_ROOT_DIR
from utils.social_logo import (
    candidate_urls, detect_ext, fetch_logo, is_placeholder_logo, slug_for,
)

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("NETWORK_DATA_DIR", PROJECT_ROOT)
DEFAULT_BAND_INFO = os.path.join(DATA_DIR, "band_info.json")

LOGOS_DIR = os.path.join(STATIC_ROOT_DIR, "img", "bands")
LOGO_URL_PREFIX = "/static/img/bands"


def _save_logo(data: bytes, slug: str) -> str:
    os.makedirs(LOGOS_DIR, exist_ok=True)
    # убираем прежние варианты с другим расширением для этого slug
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


def main() -> int:
    ap = argparse.ArgumentParser(description="Скачать логотипы групп в band_info.json")
    ap.add_argument("--data", default=DEFAULT_BAND_INFO, help="путь к band_info.json")
    ap.add_argument("--force", action="store_true", help="перекачать даже если logo уже есть")
    ap.add_argument("--band", action="append", help="только указанные группы (можно несколько)")
    ap.add_argument("--dry-run", action="store_true", help="ничего не писать на диск")
    ap.add_argument("--delay", type=float, default=1.0, help="пауза между запросами, сек")
    args = ap.parse_args()

    if not os.path.isfile(args.data):
        print(f"нет файла {args.data}", file=sys.stderr)
        return 2
    with open(args.data, encoding="utf-8") as f:
        info = json.load(f)
    if not isinstance(info, dict):
        print("band_info.json должен быть объектом", file=sys.stderr)
        return 2

    bands = [b for b in info if not str(b).startswith("_")]
    if args.band:
        wanted = {b.strip().lower() for b in args.band}
        bands = [b for b in bands if b.lower() in wanted]

    changed = 0
    for band in bands:
        entry = info[band]
        if not isinstance(entry, dict):
            continue
        existing = str(entry.get("logo") or "").strip()
        # example.com и прочие «рыбные» значения считаем незаполненными
        if existing and not is_placeholder_logo(existing) and not args.force:
            print(f"skip  {band}: logo уже задан")
            continue
        urls = candidate_urls(entry)
        if not urls:
            print(f"---   {band}: нет ссылок на соцсети")
            continue

        logo = None
        for u in urls:
            logo = fetch_logo(u)
            if logo:
                break
        if not logo:
            print(f"FAIL  {band}: не удалось получить аватар ({', '.join(urls)})")
            continue

        if args.dry_run:
            print(f"DRY   {band} <- {logo.image_url} ({len(logo.data)} b)")
            continue

        entry["logo"] = _save_logo(logo.data, slug_for(band))
        changed += 1
        print(f"OK    {band} -> {entry['logo']}")
        time.sleep(max(0.0, args.delay))

    if changed and not args.dry_run:
        with open(args.data, "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, indent=2)
        print(f"\nобновлено: {changed}  ->  {args.data}")
    elif not changed:
        print("\nизменений нет")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
