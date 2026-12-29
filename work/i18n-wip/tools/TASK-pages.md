# Task: translate pages

Read /tmp/tr/RULES.md first. For each page slug in your list, the English source is `/tmp/tr/src/<slug>.html`:
line 1 is `<!--meta {"title": ..., "description": ..., "source_sha": ...} -->`, then optional
`<script type="application/ld+json">` blocks (structured data for search engines), then the HTML content of the page's
`<main>`. Write the translation to `/tmp/tr/<code>/pages/<slug>.html` in exactly the same form:
- line 1: the same meta comment with `title` and `description` translated (no " | DrawSight"; keep the title short)
  and `source_sha` unchanged;
- each structured data block: valid JSON, same keys and @types; translate `name`, `description`, `text`, `headline`,
  `alternateName`, `keywords`; point `url`, `@id` and breadcrumb `item` at the translated page
  (`https://expressentrydrawsight.com/<code>/<slug>`; for index `https://expressentrydrawsight.com/<code>/`), and
  set `"inLanguage"` to the language tag (fr-CA, hi-IN, zh-Hans) where the block has an `inLanguage` key;
- then the content, every tag kept in the same order with the same ids, classes, names, types, `for`, `datetime`,
  `data-*`; translate all visible text and the attributes title/aria-label/alt/placeholder. Form `value` attributes
  that are data (e.g. hidden inputs, option values) stay unchanged; the visible option text is translated.

Special cases:
- `alerts`: the emails and their consent sentence are English only (the site's mail server checks that sentence word
  for word). Keep the consent `<span>` text exactly in English and add `lang="en"` to that `<span>`; translate the
  rest; then add, right after the closing `</form>`, one paragraph `<p class="small i18n-note">` (plain text, no tags
  inside) saying in your language that the emails are written in English and the consent sentence above is in English
  for that reason.
- `index`: this is the static fallback text of the home page (the page's script redraws the rest). Translate it as is.
- `404`: keep links as they are.
- Category pages (`*-draws`): `<div id="category-results"></div>` stays empty (a script fills it).

Check every page with `python3 /tmp/tr/check_page.py <code> <slug>` until it prints OK. Then give the short report.
