#!/usr/bin/env python3
"""Build the per-language pages, SEO tags and sitemap.

index.html (English) is the only page you edit by hand. This script:

1. Adds canonical, hreflang, social sharing (Open Graph) tags to index.html,
   between the <!-- seo:start --> and <!-- seo:end --> markers.
2. Writes de/index.html, zh/index.html, ru/index.html and it/index.html:
   a copy of index.html with the text already translated (from the
   dictionary in js/main.js), so search engines that do not run JavaScript,
   such as Baidu and Yandex, still see each language.
3. Writes sitemap.xml with every language listed for each page.

Run it after any change to index.html or the translations:

    python3 tools/build_langs.py

tools/bust.sh runs it for you. At launch, change SITE below to the real
domain and run it again.
"""
import html
import json
import os
import re

SITE = "https://mua-avara.github.io/Avara-Hotels/"  # at launch: "https://YOUR-DOMAIN/"

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

# code, hreflang, <html lang>, og:locale
LANGS = [
    ("en", "en", "en", "en_GB"),
    ("de", "de", "de", "de_DE"),
    ("zh", "zh-Hans", "zh-CN", "zh_CN"),
    ("ru", "ru", "ru", "ru_RU"),
    ("it", "it", "it", "it_IT"),
]

OG_IMAGE = "images/og-image.jpg"
OG_IMAGE_ALT = "Avara Sands and the SABLE restaurant at dusk, Hoarafushi"

# Head text that the page dictionary does not cover. Translations need a
# native speaker check, like the rest of the site.
META = {
    "title": {
        "en": "Avara Sands | Hoarafushi, Northern Maldives",
        "de": "Avara Sands | Hoarafushi, Norden der Malediven",
        "zh": "Avara Sands | 霍拉富希岛，马尔代夫北部",
        "ru": "Avara Sands | Хоарафуши, север Мальдив",
        "it": "Avara Sands | Hoarafushi, nord delle Maldive",
    },
    "description": {
        "en": "Avara Sands, a boutique guesthouse on Hoarafushi in Ha Atoll, northern Maldives. Rooms, island excursions, dining at SABLE and holiday offers.",
        "de": "Avara Sands, ein Boutique-Gästehaus auf Hoarafushi im Ha-Atoll, im Norden der Malediven. Zimmer, Inselausflüge, Dinieren im SABLE und Urlaubsangebote.",
        "zh": "Avara Sands 是一家精品客栈，位于马尔代夫北部哈环礁的霍拉富希岛。客房、海岛游览、SABLE 餐厅用餐与度假优惠。",
        "ru": "Avara Sands — бутик-гестхаус на острове Хоарафуши в атолле Ха, на севере Мальдив. Номера, экскурсии по островам, ужины в SABLE и предложения для отпуска.",
        "it": "Avara Sands, una guesthouse boutique a Hoarafushi, nell'Atollo Ha, nel nord delle Maldive. Camere, escursioni sulle isole, cene al SABLE e offerte vacanza.",
    },
    "og_description": {
        "en": "A boutique guesthouse in Ha Atoll, northern Maldives. Island days, sandbanks, dolphin cruises and dining at SABLE.",
        "de": "Ein Boutique-Gästehaus im Ha-Atoll, im Norden der Malediven. Inseltage, Sandbänke, Delfinfahrten und Dinieren im SABLE.",
        "zh": "马尔代夫北部哈环礁的一家精品客栈。海岛时光、沙洲、观豚巡游，以及在 SABLE 用餐。",
        "ru": "Бутик-гестхаус в атолле Ха на севере Мальдив. Островные дни, песчаные косы, прогулки к дельфинам и ужины в SABLE.",
        "it": "Una guesthouse boutique nell'Atollo Ha, nel nord delle Maldive. Giornate sull'isola, banchi di sabbia, crociere con i delfini e cene al SABLE.",
    },
}

# Same rules as apply() in js/main.js
SKIP_TAGS = {"script", "style", "svg", "video"}
SKIP_IDS = {"cal-g", "cal-t", "rs-sum", "rs-c1", "rs-c2", "act-t", "act-p"}
SKIP_CLASSES = {"fs-h", "rs-err"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "source", "track", "wbr"}

TOKEN = re.compile(r"<!--.*?-->|<script\b.*?</script\s*>|<style\b.*?</style\s*>|<[^>]+>|[^<]+",
                   re.S | re.I)
ATTR = re.compile(r"""([^\s=/>]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?""")


def url(code):
    return SITE + ("" if code == "en" else code + "/")


def load_dict():
    src = open(os.path.join(ROOT, "js", "main.js"), encoding="utf-8").read()
    i = src.index("var DICT=") + len("var DICT=")
    d, _ = json.JSONDecoder().raw_decode(src[i:])
    return d


def attrs_of(tag):
    m = re.match(r"<\s*([a-zA-Z0-9-]+)", tag)
    body = tag[m.end():].rstrip(">").rstrip("/") if m else ""
    out = {}
    for a in ATTR.finditer(body):
        v = a.group(2) if a.group(2) is not None else a.group(3) if a.group(3) is not None else a.group(4) or ""
        out[a.group(1).lower()] = html.unescape(v)
    return out


def esc_text(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def esc_attr(s):
    return esc_text(s).replace('"', "&quot;")


def translate_body(doc, lang, D):
    t = D["t"].get(lang, {})
    h = D["h"].get(lang, {})
    tr = lambda s: t.get(s, s)
    out, stack, in_body, missing = [], [], False, set()
    toks = [m.group(0) for m in TOKEN.finditer(doc)]
    i = 0
    while i < len(toks):
        tok = toks[i]
        if tok.startswith("<!--") or tok.lower().startswith(("<script", "<style", "<!doctype")):
            out.append(tok)
        elif tok.startswith("</"):
            name = tok[2:].strip(" >\n").lower()
            for k in range(len(stack) - 1, -1, -1):
                if stack[k][0] == name:
                    del stack[k:]
                    break
            out.append(tok)
        elif tok.startswith("<"):
            name = re.match(r"<\s*([a-zA-Z0-9-]+)", tok).group(1).lower()
            a = attrs_of(tok)
            classes = set(a.get("class", "").split())
            if name == "body":
                in_body = True
            if in_body and "aria-label" in a and "fs-h" not in classes:
                lab = a["aria-label"]
                if tr(lab) != lab:
                    tok = re.sub(r"""aria-label\s*=\s*("[^"]*"|'[^']*')""",
                                 lambda _m: 'aria-label="%s"' % esc_attr(tr(lab)), tok, count=1)
            out.append(tok)
            if "fs-h" in classes and in_body:
                # replace the whole inner HTML, like apply() does
                j, inner = i + 1, []
                while not toks[j].lower().startswith("</" + name):
                    inner.append(toks[j])
                    j += 1
                key = a.get("aria-label") or html.unescape(re.sub(r"<[^>]*>", "", "".join(inner)))
                out.append(h.get(key, "".join(inner)))
                if key not in h:
                    missing.add(key)
                i = j
                continue
            if name not in VOID and not tok.endswith("/>"):
                stack.append((name, classes, a.get("id")))
        else:
            skip = (not in_body) or any(
                n in SKIP_TAGS or (c & SKIP_CLASSES) or i_d in SKIP_IDS for n, c, i_d in stack)
            o = html.unescape(tok)
            s = o.strip()
            if not skip and s:
                r = tr(s)
                if r != s:
                    tok = esc_text(o.replace(s, r, 1))
                elif re.search(r"[A-Za-z]{3}", s):
                    missing.add(s)
            out.append(tok)
        i += 1
    return "".join(out), missing


def set_meta(doc, lang):
    title = META["title"][lang]
    doc = re.sub(r"<title>.*?</title>", "<title>%s</title>" % esc_text(title), doc, count=1, flags=re.S)
    for sel, val in [('name="description"', META["description"][lang]),
                     ('property="og:title"', title),
                     ('property="og:description"', META["og_description"][lang])]:
        doc = re.sub(r'(<meta %s content=")[^"]*(")' % re.escape(sel),
                     lambda m: m.group(1) + esc_attr(val) + m.group(2), doc, count=1)
    return doc


def seo_block(lang, html_lang, locale):
    L = ['<!-- seo:start (generated by tools/build_langs.py, do not edit by hand) -->',
         '<link rel="canonical" href="%s">' % url(lang)]
    for code, hl, _, _ in LANGS:
        L.append('<link rel="alternate" hreflang="%s" href="%s">' % (hl, url(code)))
    L.append('<link rel="alternate" hreflang="x-default" href="%s">' % url("en"))
    L += ['<meta property="og:url" content="%s">' % url(lang),
          '<meta property="og:locale" content="%s">' % locale]
    for code, _, _, loc in LANGS:
        if code != lang:
            L.append('<meta property="og:locale:alternate" content="%s">' % loc)
    L += ['<meta property="og:image" content="%s%s">' % (SITE, OG_IMAGE),
          '<meta property="og:image:width" content="1200">',
          '<meta property="og:image:height" content="630">',
          '<meta property="og:image:alt" content="%s">' % esc_attr(OG_IMAGE_ALT),
          '<meta name="twitter:image" content="%s%s">' % (SITE, OG_IMAGE)]
    if lang == "en":
        # A visitor who chose another language before goes straight to it.
        # Search engines keep no saved choice, so they always see English here.
        L.append("<script>(function(){try{var m=location.search.match(/[?&]lang=(de|zh|ru|it)\\b/),"
                 "l=m?m[1]:localStorage.getItem('avara-lang');if(/^(de|zh|ru|it)$/.test(l||''))"
                 "location.replace(l+'/'+location.hash)}catch(e){}})()</script>")
    L.append("<!-- seo:end -->")
    return "\n".join(L)


def put_seo(doc, block):
    if "<!-- seo:start" in doc:
        return re.sub(r"<!-- seo:start.*?<!-- seo:end -->", lambda _m: block, doc, count=1, flags=re.S)
    return re.sub(r'(<meta name="twitter:card"[^>]*>)', lambda m: m.group(1) + "\n" + block, doc, count=1)


def main():
    D = load_dict()
    path = os.path.join(ROOT, "index.html")
    src = open(path, encoding="utf-8").read()
    src = put_seo(src, seo_block("en", "en", "en_GB"))
    open(path, "w", encoding="utf-8").write(src)

    for code, hl, html_lang, locale in LANGS[1:]:
        doc = put_seo(src, seo_block(code, html_lang, locale))
        doc = set_meta(doc, code)
        doc = re.sub(r'<html lang="[^"]*"', '<html lang="%s" data-lang="%s"' % (html_lang, code), doc, count=1)
        # assets live one folder up
        doc = re.sub(r"""(\s(?:src|href|poster|srcset)\s*=\s*["'])(?=(?:images|media|css|js)/)""",
                     r"\1../", doc)
        doc = doc.replace("<!DOCTYPE html>",
                          "<!DOCTYPE html>\n<!-- Generated from ../index.html by tools/build_langs.py. Edit index.html, not this file. -->", 1)
        doc, missing = translate_body(doc, code, D)
        os.makedirs(os.path.join(ROOT, code), exist_ok=True)
        open(os.path.join(ROOT, code, "index.html"), "w", encoding="utf-8").write(doc)
        print("%s/index.html written, %d English strings without a %s translation" % (code, len(missing), code.upper()))
        if os.environ.get("SHOW_MISSING"):
            for s in sorted(missing):
                print("   ", s[:100])

    links = "".join('\n    <xhtml:link rel="alternate" hreflang="%s" href="%s"/>' % (hl, url(c)) for c, hl, _, _ in LANGS)
    links += '\n    <xhtml:link rel="alternate" hreflang="x-default" href="%s"/>' % url("en")
    entries = "".join("\n  <url>\n    <loc>%s</loc>%s\n  </url>" % (url(c), links) for c, _, _, _ in LANGS)
    sm = ('<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
          'xmlns:xhtml="http://www.w3.org/1999/xhtml">%s\n</urlset>\n' % entries)
    open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8").write(sm)
    print("sitemap.xml written")


if __name__ == "__main__":
    main()
