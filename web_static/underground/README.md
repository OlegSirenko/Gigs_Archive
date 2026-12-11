# /Underground_guide — secret page

Static HTML/CSS/JS for the unlisted Belarus Underground guide + Tinder-style
quiz. Served by FastAPI at **`/Underground_guide`** (route in `web/app.py`).

- `index.html` — the page itself (noindex, not linked from the site)
- `style.css` — Gigs Archive theme: gold/red/purple, Anton + Special Elite
- `app.js` — bilingual copy, swipe engine, scoring key, result rendering,
  venue description modals (photos + promo video), lightbox
- `logos/<Folder>.webp` — 520 px logo thumbnails for the logo wall / results
- `thumbs/<Folder>/*.webp` — 900 px gallery thumbnails

Original photos and logos are served from `GigsTest_Static/` through the
`/underground-media` mount and are only loaded in the lightbox.

## Language

The page is fully bilingual:

- **English is the default** (`/Underground_guide`).
- Switch with the `EN / RU` control in the header; the URL becomes
  `/Underground_guide?lang=ru` for a shareable Russian version.
- The switch updates the intro, logo wall, venue descriptions, quiz questions,
  result texts, labels and buttons, and preserves quiz progress.

## Venue cards

Every card in the logo wall opens an animated modal with the venue description
from the guide, address, ticket price, opening hours, Instagram/map links, a
photo strip (click a photo for the full-size lightbox) and the venue's promo
videos, when they exist. Closing the modal pauses any playing video. Scroll
position resets each time another venue is opened.

The hero title **BELARUS UNDERGROUND** intentionally stays in English in both
language versions.

## Credits and sources

The author credit is embedded in the page and in `<meta name="author">`:

> Селицкая Виктория. Chief Marketing Officer of Gigs Archive

In the EN layout the author is shown as **Sialitskaya Viktoryia**; in the RU
layout — **Селицкая Виктория**. The credits block above the footer names the
author and states that photos and videos come from the venues' official
Instagram accounts. Each venue modal also shows its own source line.

## Photos and videos

The modal photo strip uses `GigsTest_Static/<folder>` thumbnails from
`thumbs/<folder>/`. Full-size images open in the lightbox.

Videos are listed in `VIDEOS` in `app.js` and served through
`/underground-media/<folder>/<file>`. Every venue folder now has a
`promo_video.mp4`; `Saltland` also has `promo_video_2.mp4`, which appears as a
second tab in the player. To add a video, drop the file into the venue folder
and add its filename to `VIDEOS`.

## Folder → result mapping

| Quiz key | Venue | GigsTest_Static folder |
|---|---|---|
| BW | BW.spot | `BW` |
| AP | Accidental Point | `AccidentalPoint` |
| R | «Реактор» / Reactor | `Reactor` |
| TNT | TNT Rock Club | `TNT` |
| FN | BAR FIVE-NO | `Bar5Grodno` |
| SL | Saltland Crew | `Saltland` |
| CO | COYOTE Pub & Club | `Cayote` |
| VTB | Rock Club VTB (Vitebsk, Nekrasova 2A) | `RokiPub` (logo only, no photos yet) |

The quiz weights in `app.js` mirror the key from `GIG_QUIZ_bars.docx`
(including the 12–14 blitz tie-break). If photos are added/replaced, regenerate
the matching thumbnails into `thumbs/<Folder>/` and add the filenames to the
`GALLERY` object in `app.js`.
