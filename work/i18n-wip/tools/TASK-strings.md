# Task: translate interface strings

Read /tmp/tr/RULES.md first. Input: `/tmp/tr/<code>/keys-<n>.json`, a JSON list of English strings the site's JavaScript
shows (sentences, labels, table headers, chart labels, aria-labels, messages, machine-written model descriptions).
Output: `/tmp/tr/<code>/strings-<n>.json`, a JSON object `{"<English key exactly as given>": "<translation>", ...}` with
every key of your list and nothing else. Write it in several passes if it is long (e.g. build it in a Python script,
or append batches), but the final file must be one valid JSON object, UTF-8, not escaped (`ensure_ascii=False`).

Context for tricky keys: search the site code to see where a string is shown:
`grep -n "the key text" /home/claude/drawsight/site/assets/*.js`. Short keys like 'Size', 'Mon', 'best', 'Date'
are table headers, weekday abbreviations or labels; translate them as such (weekdays: the language's standard short
weekday). Keys that are complete URLs: see RULES. Keys with `<a href="{url}">` keep the tag.

Check with `python3 /tmp/tr/check_strings.py <code> <n>` until it prints OK. Then give the short report.
