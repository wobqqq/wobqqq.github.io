"""Store buttons on every game page: a real "Get it on <store>" link where the game is live,
a shining "Coming soon to <store>" badge where it is not yet.

Which game is live where comes from the published "Other games" catalog in this repo
(catalog/v1/rustore.json, appgallery.json, written by the orchestrator's `make game-live` /
`make catalog-publish` from its PUBLISHED.md), so the pages never disagree with the games.
Game pages are copied here from each game's `website/` folder with both buttons as links:
run this after every copy and after every catalog publish (idempotent; tool/breadcrumbs.py
runs it too).

    python3 tool/stores.py .

A badge keeps its store URL in data-href, so the button comes back as a link once the game
is published there.
"""
import json
import pathlib
import re
import sys

SITE = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '.')
STORES = {
    'rustore': ('RuStore', re.compile(r'rustore\.ru/')),
    'appgallery': ('AppGallery', re.compile(r'appgallery\.huawei\.com/')),
}
TEXT = {
    'ru': {'link': 'Скачать в {}', 'soon': 'Скоро в {}', 'title': 'Игра скоро появится в {}'},
    'en': {'link': 'Get it on {}', 'soon': 'Coming soon to {}', 'title': 'The game is coming soon to {}'},
}
# Keeps the page's own button look and adds a sparkle and a slow shine; not clickable.
STYLE = ('<!-- stores:start --><style>'
         '.store.soon{position:relative;overflow:hidden;cursor:default;pointer-events:none;'
         'outline:2px dashed color-mix(in srgb,currentColor 55%,transparent);outline-offset:-7px}'
         '.store.soon .spark{display:inline-block;margin-right:.35em;animation:soonSpark 2.4s ease-in-out infinite}'
         '.store.soon::after{content:"";position:absolute;inset:0;pointer-events:none;'
         'background:linear-gradient(110deg,transparent 35%,rgba(255,255,255,.5) 50%,transparent 65%);'
         'transform:translateX(-110%);animation:soonShine 3.8s ease-in-out infinite}'
         '@keyframes soonShine{55%,100%{transform:translateX(110%)}}'
         '@keyframes soonSpark{50%{transform:scale(1.25) rotate(12deg)}}'
         '@media (prefers-reduced-motion:reduce){.store.soon::after{display:none}.store.soon .spark{animation:none}}'
         '</style><!-- stores:end -->')
MARK = re.compile(r'\s*<!-- stores:start -->.*?<!-- stores:end -->', re.S)
BUTTON = re.compile(r'<(a|span)\b([^>]*\bclass="store\b[^"]*"[^>]*)>'
                    r'(?:<span class="spark"[^>]*>[^<]*</span>)?[^<]*</\1>')


def live():
    out = {}
    for store in STORES:
        doc = json.loads((SITE / 'catalog/v1' / f'{store}.json').read_text(encoding='utf-8'))
        out[store] = {g['slug'] for g in doc['games']}
    return out


def attr(attrs, name):
    m = re.search(rf'\b{name}="([^"]*)"', attrs)
    return m.group(1) if m else None


def button(m, slug, lang, published):
    attrs = m.group(2)
    url = attr(attrs, 'href') or attr(attrs, 'data-href') or ''
    store = next((s for s, (_, rx) in STORES.items() if rx.search(url)), None)
    if store is None:
        return m.group(0)
    name = STORES[store][0]
    classes = [c for c in attr(attrs, 'class').split() if c != 'soon']
    t = TEXT[lang]
    if slug in published[store]:
        return f'<a class="{" ".join(classes)}" href="{url}">{t["link"].format(name)}</a>'
    return (f'<span class="{" ".join(classes + ["soon"])}" data-href="{url}" title="{t["title"].format(name)}">'
            f'<span class="spark" aria-hidden="true">✨</span>{t["soon"].format(name)}</span>')


def apply(page, slug, lang, published):
    src = MARK.sub('', page.read_text(encoding='utf-8'))
    block = re.search(r'<p class="stores">.*?</p>', src, re.S)
    if not block or '</head>' not in src:
        print(f'skip {page}: no <p class="stores"> or </head>')
        return 0
    new = BUTTON.sub(lambda m: button(m, slug, lang, published), block.group(0))
    soon = new.count('class="spark"')
    src = src[:block.start()] + new + src[block.end():]
    if soon:
        src = src.replace('</head>', f'{STYLE}\n</head>', 1)
    page.write_text(src, encoding='utf-8')
    return soon


published = live()
pages = badges = 0
for folder in sorted(d for d in SITE.iterdir() if d.is_dir() and (d / 'privacy.html').exists()):
    for lang, page in (('ru', folder / 'index.html'), ('en', folder / 'en' / 'index.html')):
        if page.exists():
            badges += apply(page, folder.name, lang, published)
            pages += 1
print(f'OK   store buttons on {pages} pages ({badges} "coming soon")')
