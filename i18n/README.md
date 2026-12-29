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
- `strings.json`: every sentence the site's JavaScript shows (menus, the CRS calculator, the forecast summary), English to translation.
  `{name}` placeholders and HTML tags must stay. `python3 tools/build_languages.py --keys` lists every key.
- `pages/<page>.html`: a translated guide. Line 1 is `<!--meta {"title": ..., "description": ..., "source_sha": ...} -->`; the rest is
  the translated content of the English page's `<main>`. `source_sha` is `tools/build_languages.py --source-sha <page>`: when the English
  page changes, the translated page shows a notice sending readers to the English page until it is translated again.
- `glossary.json`: the fixed terms (IRCC's own French terms; English names kept, with a short explanation, in Hindi and Chinese).

`python3 tools/build_languages.py` writes `site/<code>/*.html` and `site/assets/i18n/<code>.js`. Never edit those by hand; the tests fail
when they are out of date.

## Review before a language goes live
Status `review` (now: French, Hindi, Chinese): the pages exist at `/fr/`, `/hi/`, `/zh/` with a "not yet checked" notice, hidden from search
engines, the sitemap and the English pages, so a reviewer can read them on a phone. Their social posts and subtitles stay off.

A native speaker who knows Express Entry checks every page and `strings.json` against the English and against IRCC. Then:
set `status` to `live` with `reviewed_by` and `reviewed_on`, run the build, open a PR. Going live adds, on the English pages only:
the language switch, hreflang links, the sitemap entries, and a first-visit redirect for phones set to that language
(a visitor's own choice in the switch always wins; Chinese in Traditional script is not sent to the Simplified pages).

## Adding a language
Add it to `languages.json` (`status: planned`), then create `strings.json`, `glossary.json` and the pages, and set `status: review`.
Right-to-left languages (Arabic, Persian, Urdu) set `"dir": "rtl"`; the stylesheet already flips borders and list indents.
