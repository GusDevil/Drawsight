# Work in progress: the whole site in French, Hindi and Chinese (paused Dec 29, 2026 by Ian to save usage)

Done (committed on this branch): every on-screen string in site/assets/*.js passes through T() (English output checked
byte-identical on every page); tools/build_languages.py builds every page of the site per language.

Translations finished here, not yet moved into i18n/ (they were checked with tools/check_strings.py / check_page.py):
- strings: fr part 2, hi parts 1 and 2, zh part 2 (<code>/strings-<n>.json for keys in <code>/keys-<n>.json)
- pages: all 21 new pages in each language (<code>/pages/), structured data for the 7 older guides (<code>/guides/)
Still to do: fr and zh strings part 1 (keys-1.json); merge into i18n/<code>/strings.json and pages/; add the JSON-LD
blocks to the old guides; run build_languages.py; add the English-leftover test (tools/make.py + scan.js on page.js
renders); fonts for Hindi/Chinese; native-speaker check before anything goes live.
Task briefs and rules for translators: tools/RULES.md, TASK-strings.md, TASK-pages.md.
