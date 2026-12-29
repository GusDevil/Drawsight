# DrawSight in other languages

English stays the main site. These folders add language versions without changing the English pages until a language is checked.

## Which languages, and why
`languages.json` lists them, each with its reason. They were chosen from IRCC's Express Entry Year-End Report 2024 (Table 15a,
invitations by country of citizenship; the latest report, checked Dec 29, 2026) and Statistics Canada's 2021 census language data:

| Wave | Language | Main reason (IRCC, invitations in 2024) |
|---|---|---|
| 1 | French | Canada's other official language; 25% of invitations had French-language points; Cameroon (2nd), Morocco, Algeria, France in the top 10 |
| 1 | Hindi | India 1st: 43,004 of 98,903 invitations |
| 1 | Chinese (Simplified) | China 4th (3,689; 3rd in 2022 and 2023) |
| 2 | Punjabi, Arabic, Persian, Urdu | Indian families in Canada; Morocco and Algeria; Iran; Pakistan |

A country of citizenship is not a language (India has many), so this order is a judgement from the data, not an IRCC figure.
Every Express Entry candidate has passed an English or French test, so the translations are for comfort, families and trust,
and the official IRCC pages stay in English and French.

## What each language has
- `strings.json`: every sentence the site's JavaScript shows (menus, calculator, forecasts, results, charts, messages), English to
  translation, plus the machine's data labels (`{p1}`, `{p2}`... stand for the numbers in a machine-written sentence).
  `{name}` placeholders and HTML tags must stay. `python3 tools/build_languages.py --keys --missing <code>` lists what a language lacks.
- `pages/<page>.html`: one file for every page of the English site except the calculator (its script draws it). Line 1 is
  `<!--meta {"title": ..., "description": ..., "source_sha": ...} -->`, then the page's structured data, then the translated content
  of the English page's `<main>`. `tools/build_languages.py --source <page>` prints what to translate, with the right `source_sha`:
  when the English page changes, the translated page shows a notice sending readers to the English page until it is translated again.
- Every on-screen string in `site/assets/*.js` goes through `T()`; `tests/languages_test.py` draws every page with a test language and
  fails if any English is left.
- `glossary.json`: the fixed terms (IRCC's own French terms; English names kept, with a short explanation, in Hindi and Chinese).

`python3 tools/build_languages.py` writes `site/<code>/*.html` and `site/assets/i18n/<code>.js`. Never edit those by hand; the tests fail
when they are out of date.

## Review before a language goes live
French, Hindi and Chinese went live on Dec 29, 2026 after a self-review (every number, date, official name and warning
checked against the English and IRCC's French pages); Ian chose to skip the native-speaker check. Each translated page has a
"Report a translation error" link. Status `review`: the pages exist at `/fr/`, `/hi/`, `/zh/` with a "not yet checked" notice, hidden from search
engines, the sitemap and the English pages, so a reviewer can read them on a phone. Their social posts and subtitles stay off.

A native speaker who knows Express Entry checks every page and `strings.json` against the English and against IRCC. Then:
set `status` to `live` with `reviewed_by` and `reviewed_on`, run the build, open a PR. Going live adds, on the English pages only:
the language switch, hreflang links, the sitemap entries, and a first-visit redirect for phones set to that language
(a visitor's own choice in the switch always wins; Chinese in Traditional script is not sent to the Simplified pages).

## Adding a language
Add it to `languages.json` (`status: planned`), then create `strings.json`, `glossary.json` and the pages, and set `status: review`.
Right-to-left languages (Arabic, Persian, Urdu) set `"dir": "rtl"`; the stylesheet already flips borders and list indents.
