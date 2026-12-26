import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from tools.policy_watch import (HOLD, WATCH, change_issue, held_sources, keys_in, kind_of, news_issue, news_items,
                                open_new, page_lines, from_report, text_diff)

PAGE = """<html><body><nav><a>Menu</a></nav><main property="mainContentOfPage">
<h1>Comprehensive Ranking System (CRS) criteria</h1>
<p>Job offer points: <strong>50</strong> points.</p><ul><li>Age</li><li>Education</li></ul>
<p>Line one<br/>line two</p><script>var x = 1;</script>
<section class="pagedetails"><dl id="wb-dtmd"><dt>Date modified:</dt><dd><time>2026-11-18</time></dd></dl></section>
</main><footer>Footer text</footer></body></html>"""


def page(points='50', modified='2026-11-18', extra=''):
    return PAGE.replace('<strong>50</strong>', f'<strong>{points}</strong>').replace('2026-11-18', modified).replace('</ul>', f'</ul>{extra}')


class PageText(unittest.TestCase):
    def test_main_text_only_without_page_details_scripts_or_nav(self):
        lines = page_lines(page())
        self.assertEqual(lines[0], 'Comprehensive Ranking System (CRS) criteria')
        self.assertIn('Job offer points: 50 points.', lines)
        self.assertIn('Line one', lines); self.assertIn('line two', lines)
        for gone in ('Menu', 'var x = 1;', 'Footer text', 'Date modified:', '2026-11-18'):
            self.assertNotIn(gone, ' | '.join(lines))

    def test_cosmetic_edit_is_not_a_change(self):
        self.assertEqual(text_diff(page(modified='2026-11-18'), page(modified='2026-12-20')), ([], []))

    def test_real_change_is_reported_both_ways(self):
        added, removed = text_diff(page('50'), page('100'))
        self.assertEqual(added, ['Job offer points: 100 points.'])
        self.assertEqual(removed, ['Job offer points: 50 points.'])

    def test_moved_block_is_not_a_change(self):
        a = '<main><p>Alpha</p><p>Beta</p><p>Gamma</p></main>'
        b = '<main><p>Beta</p><p>Gamma</p><p>Alpha</p></main>'
        self.assertEqual(text_diff(a, b), ([], []))

    def test_kind(self):
        self.assertEqual(kind_of(['Job offer points: 100 points.']), 'crs_rules')
        self.assertEqual(kind_of(['Healthcare occupations list updated (NOC 31102)']), 'category')
        self.assertEqual(kind_of(['You must have one year of work experience']), 'program_rules')
        self.assertEqual(kind_of(['Contact us by mail']), 'other')


class Issues(unittest.TestCase):
    SRC = {'id': 'ircc_crs_criteria', 'topic': 'CRS points', 'url': 'https://www.canada.ca/x.html'}

    def test_rule_change_holds_content(self):
        issue = change_issue(self.SRC, 'a' * 64, ['Job offer points: 100 points.'], ['Job offer points: 50 points.'])
        self.assertEqual(issue['labels'], [WATCH, HOLD])
        self.assertIn('> Job offer points: 100 points.', issue['body'])
        self.assertIn('sources=ircc_crs_criteria', issue['body'])

    def test_other_change_only_alerts(self):
        issue = change_issue(self.SRC, 'b' * 64, ['Contact us by mail'], [])
        self.assertEqual(issue['labels'], [WATCH])

    def test_unknown_change_holds_only_key_rule_pages(self):
        self.assertEqual(change_issue(self.SRC, None, [], [])['labels'], [WATCH, HOLD])
        other = {**self.SRC, 'id': 'ontario_pnp'}
        self.assertEqual(change_issue(other, None, [], [])['labels'], [WATCH])

    def test_holds_come_from_open_hold_issues_only(self):
        hold = change_issue(self.SRC, 'c' * 64, ['Job offer points: 0 points.'], [])
        issues = [{'state': 'open', 'labels': [{'name': WATCH}, {'name': HOLD}], 'body': hold['body']},
                  {'state': 'closed', 'labels': [{'name': WATCH}, {'name': HOLD}],
                   'body': hold['body'].replace('ircc_crs_criteria', 'ircc_high_wage')}]
        self.assertEqual(held_sources(issues), {'ircc_crs_criteria'})
        self.assertEqual(keys_in(issues), {'ircc_crs_criteria:cccccccccccc', 'ircc_high_wage:cccccccccccc'})

    def test_same_change_is_opened_once(self):
        issue = change_issue(self.SRC, 'd' * 64, ['x points'], [])
        self.assertEqual(open_new([issue, dict(issue)], dry=True), 0)  # dry run opens nothing but de-duplicates


ATOM = """<feed xmlns="http://www.w3.org/2005/Atom">
<entry><title>Canada announces 2027 Express Entry categories</title><link href="https://www.canada.ca/en/news/a.html"/>
<published>2026-12-24T14:00:00Z</published><summary>New category-based selection priorities.</summary></entry>
<entry><title>Minister visits a museum</title><link href="https://www.canada.ca/en/news/b.html"/>
<published>2026-12-24T15:00:00Z</published><summary>A visit.</summary></entry>
<entry><title>Express Entry update from last month</title><link href="https://www.canada.ca/en/news/c.html"/>
<published>2026-11-01T15:00:00Z</published><summary>Old.</summary></entry>
</feed>"""


class News(unittest.TestCase):
    def test_recent_relevant_releases_only(self):
        items = news_items(ATOM.encode(), datetime(2026, 12, 25, 12, tzinfo=timezone.utc))
        self.assertEqual([i['title'] for i in items], ['Canada announces 2027 Express Entry categories'])
        issue = news_issue(items[0])
        self.assertEqual(issue['labels'], [WATCH, HOLD])  # Express Entry news pauses time-sensitive queued posts
        self.assertIn('sources=ircc_news', issue['body'])
        other = news_issue({'title': 'Permanent residence update', 'link': 'https://www.canada.ca/x', 'published': '', 'summary': 'Levels.'})
        self.assertEqual(other['labels'], [WATCH])
        self.assertIn('https://www.canada.ca/en/news/a.html', issue['body'])


class Report(unittest.TestCase):
    def test_report_turns_changed_pages_into_issues(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); (d / 'snapshots').mkdir()
            (d / 'snapshots' / 'old').write_text(page('50')); (d / 'snapshots' / 'new').write_text(page('100'))
            (d / 'snapshots' / 'old2').write_text(page(modified='2026-01-01')); (d / 'snapshots' / 'new2').write_text(page(modified='2026-02-02'))
            rows = [{'id': 'ircc_crs_criteria', 'topic': 'CRS points', 'url': 'https://www.canada.ca/x.html', 'format': 'html',
                     'status': 'changed', 'previous_sha256': 'old', 'sha256': 'new'},
                    {'id': 'ircc_high_wage', 'topic': 'High wage', 'url': 'https://www.canada.ca/y.html', 'format': 'html',
                     'status': 'changed', 'previous_sha256': 'old2', 'sha256': 'new2'},
                    {'id': 'ircc_rounds_page', 'topic': 'Rounds', 'url': 'https://www.canada.ca/z.html', 'format': 'html',
                     'status': 'changed', 'previous_sha256': 'old', 'sha256': 'new'},
                    {'id': 'ircc_fsw_requirements', 'topic': 'FSW', 'url': 'https://www.canada.ca/w.html', 'format': 'html',
                     'status': 'unchanged', 'sha256': 'new'}]
            (d / 'latest_report.json').write_text(json.dumps({'sources': rows}))
            issues = from_report(d)
        self.assertEqual(len(issues), 1)  # cosmetic-only, draw-listing and unchanged pages raise nothing
        self.assertIn('crs_rules', issues[0]['title'])


if __name__ == '__main__':
    unittest.main()
