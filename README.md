# Avara Sands website

Static site, no build step. Open `index.html` through any web server.

```
index.html        page markup (all views, hash-routed)
css/style.css     all styles
js/main.js        all scripts (routing, i18n dictionary, booking popup, map)
images/           photos (WebP)
media/hero-av1.mp4 hero video, AV1 (smaller, modern browsers)
media/hero.mp4    hero video, H.264 fallback
tools/            bust.sh (cache stamps), pull-texts.mjs (texts from AVARA OS)
robots.txt        blocks search engines while this is a preview
de/ zh/ ru/ it/   language pages, generated from index.html (do not edit)
sitemap.xml       generated, lists every language
tools/build_langs.py  builds the language pages, SEO tags and sitemap
.nojekyll         tells GitHub Pages to serve files as they are
_archive/         the old single-file version (not published, ignored by Git)
```

## Texts come from AVARA OS

Website texts and their translations are edited and approved in AVARA OS (staff console, Website
texts). Every morning, and whenever someone presses "Run workflow" on the Actions tab, the
"Website texts from AVARA OS" workflow brings the published texts into `index.html` and the
dictionary in `js/main.js`, and opens a pull request. Merging it puts the texts live.

`tools/site-texts.json` records the texts as last brought in. Do not edit it by hand. A new text
added in AVARA OS still needs a place on the page: the pull request lists any such text.

## Preview locally

```
ruby -run -e httpd . -p 8000
```

Then open http://localhost:8000.

## Publish on GitHub Pages

1. Install Apple's command line tools (gives you `git`): `xcode-select --install`
2. Create an empty repository on github.com (for example `avara-sands`). Private is fine on a paid plan; on a free plan Pages needs a public repository.
3. In this folder:
   ```
   git init -b main
   git add .
   git commit -m "Avara Sands site"
   git remote add origin https://github.com/YOUR-USER/avara-sands.git
   git push -u origin main
   ```
4. On GitHub: Settings → Pages → Source: "Deploy from a branch", Branch: `main`, folder `/ (root)`.
5. The site appears at `https://YOUR-USER.github.io/avara-sands/` after a minute or two.

All paths are relative, so the site works under that sub-path and on a custom domain.

## Languages and SEO

`index.html` is the English page and the only one you edit. `python3 tools/build_langs.py` (run by `tools/bust.sh`) writes `de/`, `zh/`, `ru/` and `it/` with the text already translated from the dictionary in `js/main.js`, adds canonical, hreflang and social sharing tags, and writes `sitemap.xml`. Choosing a language opens that language's address.

## At launch

- In `tools/build_langs.py`, set `SITE` to the real domain and run `./tools/bust.sh`.

- Remove `<meta name="robots" content="noindex, nofollow">` from `index.html`, then run `./tools/bust.sh` so the language pages lose it too.
- Replace `robots.txt` with the commented "at launch" version inside it.
- Add the custom domain under Settings → Pages (this creates a `CNAME` file).

## Cache busting

`index.html` loads `css/style.css?v=…` and `js/main.js?v=…`. The `v` value is a short hash of each file, so browsers fetch a changed file immediately instead of using a cached copy. Run `./tools/bust.sh` before every commit that changes the CSS or JS.

## Versions and undo

Every commit is a complete copy of the site, kept on this Mac and on GitHub. Publishing a new version never deletes an old one.

- **See past versions:** on GitHub, open **Commits** and click **Browse files** next to any entry.
- **Named versions:** listed under **Tags**. `v1-preview` is the first preview (site split into files, WebP photos, compressed video).
- **Undo a change:** use `git revert <commit>` (or ask Claude to "go back to v1-preview" / "undo the last change"), then push. This adds a new commit that restores the old version, so the history stays complete.
- **Routine:** change → check on a local preview → commit → push once approved. GitHub Pages updates about 30 seconds after a push.
