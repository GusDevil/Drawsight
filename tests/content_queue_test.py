import json
import os
import re
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock

from tools.facebook_post import DEMAND_TOPICS, LINK_WORDS, NOT_ADVICE_IN, explainer_card, lang_of, posted_today_from, queue_due, reel_items, topics_of
from tools.instagram_post import ig_caption
from work.model_lab.source_monitor import SOURCES

ROOT = Path(__file__).resolve().parent.parent
QUEUE = json.loads((ROOT / 'content/queue.json').read_text())
LANG_LINES = {'en': ('not immigration advice', 'in the first comment.', 'first comment'),
              'fr': ("pas un avis en matière d'immigration", 'dans le premier commentaire.', 'premier commentaire'),
              'es': ('no es asesoría de inmigración', 'en el primer comentario.', 'primer comentario')}


class QueueRules(unittest.TestCase):
    item = {'tag': 'Planned A', 'label': 'Guide', 'after': '2026-12-29', 'approved': True}

    def setUp(self):   # these tests check the slots; the daily floor on top of them is tested in playbook_test.DailyFloor
        patcher = mock.patch('tools.facebook_post.behind', lambda *a, **k: False); patcher.start(); self.addCleanup(patcher.stop)

    def entry(self, tag, when):
        return {'message': f'{tag}\nmore', 'created_time': when.astimezone().isoformat()}

    def test_daily_windows_and_cap(self):
        q = [self.item, {**self.item, 'tag': 'Planned B', 'label': 'Myth or fact'}]
        tue = lambda h: datetime(2026, 12, 29, h, 23)
        self.assertEqual(queue_due(q, '', [], tue(9)), [])                                           # mornings: the forecast post
        self.assertEqual([i['tag'] for i in queue_due(q, '', [], tue(12))], ['Planned A'])          # midday
        self.assertEqual(queue_due(q, '', [self.entry('Planned A', tue(12))], tue(13)), [])          # one midday
        self.assertEqual(queue_due(q, '', [self.entry('Planned A', tue(12))], tue(15)), [])          # no afternoon post on a short queue
        self.assertEqual(len(queue_due(q, 'Planned A', [self.entry('Planned A', tue(12))], tue(17))), 1)   # evening
        self.assertEqual(queue_due(q, '', [], datetime(2027, 1, 2, 13))[0]['tag'], 'Planned A')      # weekends post too
        self.assertEqual(queue_due(q, '', [], datetime(2027, 1, 4, 13))[0]['tag'], 'Planned A')      # Monday midday too
        self.assertEqual(queue_due([{**self.item, 'approved': False}], '', [], tue(12)), [])
        self.assertEqual(queue_due([{**self.item, 'after': '2027-01-05'}], '', [], tue(12)), [])

    def test_third_slot_only_with_a_deep_queue_and_no_fixed_daily_cap(self):
        tue = lambda h: datetime(2026, 12, 29, h, 23)
        midday = [self.entry('P0', tue(12))]
        deep = [{**self.item, 'tag': f'P{i}'} for i in range(21)]
        self.assertEqual(len(queue_due(deep, 'P0', midday, tue(15))), 1)                             # afternoon opens with 20+ waiting
        self.assertEqual(queue_due(deep[:12], 'P0', midday, tue(15)), [])                            # not with 11 waiting
        busy = midday + [self.entry(f'Round #{n}', tue(10)) for n in (1, 2, 3)] + [self.entry('Draw watch', tue(9))]
        self.assertEqual(len(queue_due(deep, 'P0', busy, tue(17))), 1)                              # no fixed daily cap (owner, 2026-12-26)

    def test_durable_log_stops_repeats_and_evergreen_guides_return_after_8_weeks(self):
        q = [{**self.item, 'tag': 'Old guide'}, {**self.item, 'tag': 'Evergreen guide', 'evergreen': True}]
        tue = datetime(2026, 12, 29, 13)
        log = {'Old guide': '2026-12-01', 'Evergreen guide': '2026-12-01', 'Video: Old guide': '2026-12-02', 'Video: Evergreen guide': '2027-01-20'}
        self.assertEqual(queue_due(q, '', [], tue, log=log), [])                                        # scrolled out of view, still not repeated
        later = datetime(2027, 1, 26, 13)                                                                # 8 weeks on
        self.assertEqual([i['tag'] for i in queue_due(q, '', [], later, log=log)], ['Evergreen guide'])

    def test_learned_rules_change_slot_format_and_cap(self):
        tue = lambda h: datetime(2026, 12, 29, h, 23)
        q = [{**self.item, 'tag': 'Card'}, {**self.item, 'tag': 'Deck', 'slides': [{'title': 't', 'points': ['p']}]}]
        self.assertEqual(queue_due(q, '', [], tue(13))[0]['tag'], 'Card')                                      # queue order
        self.assertEqual(queue_due(q, '', [], tue(13), learned={'format': {'facebook': 'carousel'}})[0]['tag'], 'Deck')
        afternoon = {'slot': {'facebook': 'afternoon'}}
        self.assertEqual(queue_due(q, '', [], tue(13), learned=afternoon), [])                                  # midday moved
        self.assertEqual(len(queue_due(q, '', [], tue(15), learned=afternoon)), 1)
        four = [self.entry(f'Round #{n}', tue(9)) for n in range(4)]
        self.assertEqual(queue_due(q, '', four, tue(13), learned={'daily_max': {'facebook': 4}}), [])           # fatigue guard

    def test_variety_and_priority(self):
        q = [{**self.item, 'tag': 'Guide 2'}, {**self.item, 'tag': 'Myth 1', 'label': 'Myth or fact'},
             {**self.item, 'tag': 'Urgent', 'label': 'Guide', 'priority': 5}]
        yesterday = [self.entry('Planned A', datetime(2026, 12, 28, 18))]
        q_with_prev = q + [self.item]
        # yesterday was a Guide: the urgent guide still wins on priority (5-1.5 > 3), otherwise the myth beats the plain guide
        self.assertEqual(queue_due(q_with_prev, 'Planned A', yesterday, datetime(2026, 12, 29, 13))[0]['tag'], 'Urgent')
        self.assertEqual(queue_due(q_with_prev[:2] + [self.item], 'Planned A', yesterday, datetime(2026, 12, 29, 13))[0]['tag'], 'Video: Planned A')   # same score: the Reel first (owner, 2026-12-29)
        self.assertEqual(queue_due(q_with_prev[:2] + [self.item], 'Planned A', yesterday, datetime(2026, 12, 29, 13), log={'Video: Planned A': '2026-12-28'})[0]['tag'], 'Myth 1')

    def test_demand_boosts_what_people_ask_about(self):
        q = [{**self.item, 'tag': 'CRS guide', 'topics': ['crs']}, {**self.item, 'tag': 'Funds guide', 'topics': ['funds']}]
        tue_9 = datetime(2026, 12, 29, 13)
        self.assertEqual(queue_due(q, '', [], tue_9)[0]['tag'], 'CRS guide')                              # queue order
        self.assertEqual(queue_due(q, '', [], tue_9, demand={'funds': 3})[0]['tag'], 'Funds guide')       # people are asking
        self.assertEqual(topics_of('How much money do I need in the bank?'), ['funds'])
        self.assertIn('timing', topics_of('When is the next draw?'))
        self.assertEqual(topics_of('hello'), ['general'])

    def test_platform_routing(self):
        q = [{**self.item, 'platforms': ['facebook']}]
        tue_9 = datetime(2026, 12, 29, 13)
        self.assertEqual(len(queue_due(q, '', [], tue_9, platform='facebook')), 1)
        self.assertEqual(queue_due(q, '', [], tue_9, platform='instagram'), [])
        self.assertEqual(len(queue_due([self.item], '', [], tue_9, platform='telegram')), 1)   # owner, 2026-12-28: 6 a day on each platform, Telegram too

    def test_posted_today_reads_local_dates(self):
        now = datetime(2026, 12, 29, 12)
        posts = [self.entry('Planned A', now)]
        self.assertTrue(posted_today_from(posts, ['Planned A'], now))
        self.assertFalse(posted_today_from(posts, ['Planned B'], now))
        self.assertFalse(posted_today_from([{'message': 'Planned A', 'created_time': '2026-12-01T10:00:00+0000'}], ['Planned A'], now))


class QueueContent(unittest.TestCase):
    def test_every_item_is_complete_sourced_and_safe(self):
        ids = {s['id'] for s in SOURCES} | {'ircc_news'}
        tags = [i['tag'] for i in QUEUE]
        self.assertEqual(len(tags), len(set(tags)))
        for it in QUEUE:
            self.assertTrue(it['caption'].startswith(it['tag'] + '\n'), it['tag'])   # the tag is how repeats are prevented
            advice, comment, gone = LANG_LINES[it.get('lang', 'en')]   # French and Spanish posts carry the same lines in their language
            self.assertIn(advice, it['caption'].lower(), it['tag'])
            self.assertIn(comment, it['caption'], it['tag'])
            self.assertNotIn(gone, ig_caption(it['caption']), it['tag'])
            if it.get('lang'): self.assertTrue(it.get('source_line'), it['tag'])   # the card footer in the post's language
            self.assertEqual(lang_of(it['caption']), it.get('lang', 'en'), it['tag'])   # Bluesky's language tag
            self.assertEqual(advice, NOT_ADVICE_IN[it.get('lang', 'en')])   # the posters' table says the same
            self.assertTrue(set(it['sources']) <= ids and it['sources'], it['tag'])
            target, _, anchor = it['link'].partition('#')
            self.assertTrue((ROOT / 'site' / target).is_file(), it['tag'])
            if anchor: self.assertIn(f'id="{anchor}"', (ROOT / 'site' / target).read_text(), it['tag'])
            self.assertRegex(it['after'], r'^\d{4}-\d{2}-\d{2}$')
            self.assertTrue(explainer_card(it).startswith(b'\x89PNG'))
            if it.get('slides'):
                from tools.facebook_post import carousel_cards
                cards = carousel_cards(it)
                self.assertEqual(len(cards), len(it['slides']) + 1)
                self.assertLessEqual(len(cards), 10)   # Instagram carousels hold at most 10
            for h in it.get('hooks', []):   # alternative openings (A/B) fit the cover too
                self.assertTrue(explainer_card({**it, 'points': [h]}).startswith(b'\x89PNG'), it['tag'])
            known = {t for t, _ in DEMAND_TOPICS}
            self.assertTrue(it.get('topics') and set(it['topics']) <= known, it['tag'])


class OtherLanguages(unittest.TestCase):
    """French and Spanish posts (queue 'lang'): each platform rewrites their link line the way it rewrites the English one."""
    fr = 'Titre\nLe tableau complet est dans le premier commentaire.\nSource : IRCC. Pas un avis en matière d\'immigration.'
    es = 'Título\nLa tabla completa está en el primer comentario.\nFuente: IRCC. No es asesoría de inmigración.'

    def test_each_platform_rewrites_the_link_line(self):
        from tools.facebook_post import reel_description
        from tools.telegram_post import tg_caption
        from tools.youtube_post import description
        self.assertIn('Le tableau complet est sur le site : lien dans la bio.', ig_caption(self.fr))
        self.assertIn('Les liens se trouvent sur le site : lien dans la bio.', ig_caption('Les liens se trouvent dans le premier commentaire.'))
        self.assertIn('La tabla completa está en el sitio: enlace en la bio.', ig_caption(self.es))
        self.assertIn('est ici : https://x.example/a', tg_caption(self.fr, 'https://x.example/a'))
        self.assertIn('está aquí: https://x.example/a', description(self.es, 'https://x.example/a'))
        self.assertIn('est ci-dessous.', reel_description(self.fr, 'Lien : https://x.example/a'))
        self.assertEqual((lang_of(self.fr), lang_of(self.es), lang_of('A guide is in the first comment.')), ('fr', 'es', 'en'))
        self.assertEqual(set(LINK_WORDS), {'fr', 'es'})

    def test_cards_and_reels_keep_the_language(self):
        from tools.facebook_post import carousel_cards, reel_video
        it = next(i for i in QUEUE if i.get('lang') == 'fr' and i.get('slides'))
        self.assertEqual(len(carousel_cards(it)), len(it['slides']) + 1)
        with mock.patch('reels.reel', lambda cards, words, kind='guide': cards):
            cards = reel_video({**it, 'format': 'reel'})
        self.assertGreaterEqual(len(cards), len(it['slides']) + 2)   # cover, slides, end card (in French)
        from tools.facebook_post import guide_video
        with mock.patch('motion_reel.guide_reel', lambda *a: self.fail('English voice on a French guide')), mock.patch('reels.reel', lambda cards, words, kind='guide': b'MP4'):
            self.assertEqual(guide_video(it), {'video': b'MP4'})   # the card Reel, never the English voice


if __name__ == '__main__':
    unittest.main()


class NewsPosts(unittest.TestCase):
    def test_ircc_announcements_post_immediately_and_only_when_relevant(self):
        from unittest import mock
        import tools.facebook_post as fb
        items = [{'title': 'Canada announces 2027 Express Entry categories', 'link': 'https://www.canada.ca/en/news/a.html',
                  'published': '2027-02-10T14:00:00+00:00', 'summary': 'New category-based selection priorities for 2027.'},
                 {'title': 'Minister visits a museum', 'link': 'https://www.canada.ca/en/news/b.html',
                  'published': '2027-02-10T15:00:00+00:00', 'summary': 'A visit.'}]
        fb._news = None
        with mock.patch('policy_watch.fetch', lambda url: b''), mock.patch('policy_watch.news_items', lambda data, now, days: items):
            posts = fb.news_posts(datetime(2027, 2, 10, 12), 'facebook')
        fb._news = None
        self.assertEqual([p[0] for p in posts], ['IRCC update: Canada announces 2027 Express Entry categories'])
        tag, caption, card, link = posts[0]
        self.assertEqual(link, 'https://www.canada.ca/en/news/a.html')
        self.assertIn('not immigration advice', caption.lower())
        self.assertNotIn('first comment', ig_caption(caption))
        self.assertTrue(card().startswith(b'\x89PNG'))


class PoolPosts(unittest.TestCase):
    def test_new_pool_snapshot_posts_with_totals_and_change(self):
        from tools.facebook_post import pool_post
        pool = {'latest': {'asof': '2027-01-10', 'bands': {'601-1200': 500, '501-600': 40000, '491-500': 11000, '481-490': 12000, '0-300': 1000}},
                'series': [{'date': '2027-01-03', 'total': 64000}, {'date': '2027-01-10', 'total': 64500}]}
        posts = pool_post(pool, datetime(2027, 1, 12, 9))
        self.assertEqual(len(posts), 1)
        tag, caption, card, link = posts[0]
        self.assertIn('64,500 candidates', caption)
        self.assertIn('40,500 with a CRS score above 500', caption)
        self.assertIn('Up 500 since', caption)
        self.assertTrue(link.endswith('pool.html'))
        self.assertEqual(pool_post(pool, datetime(2027, 2, 1, 9)), [])   # stale snapshots are not posted
        self.assertTrue(card().startswith(b'\x89PNG'))


class WeekReview(unittest.TestCase):
    def test_friday_evening_recap_of_the_weeks_rounds(self):
        from tools.facebook_post import week_review
        rounds = [{'n': 470, 'date': '2027-01-05', 'name': 'Canadian Experience Class', 'size': 3000, 'cutoff': 520, 'type': 'CEC'},
                  {'n': 469, 'date': '2026-12-30', 'name': 'Provincial Nominee Program', 'size': 700, 'cutoff': 710, 'type': 'PNP'}]
        sc = {'live': [{'round': 470, 'forecast': 516.4}]}
        posts = week_review(rounds, sc, datetime(2027, 1, 8, 20))
        self.assertEqual(len(posts), 1)
        tag, caption, card, link = posts[0]
        self.assertTrue(tag.startswith('Week in review: week of January 4, 2027'))
        self.assertIn('Round #470', caption); self.assertNotIn('#469', caption)   # only this week's rounds
        self.assertIn('our forecast 516', caption)
        self.assertEqual(week_review(rounds, sc, datetime(2027, 1, 8, 10)), [])   # evenings only
        self.assertEqual(week_review(rounds, sc, datetime(2027, 1, 15, 20)), [])  # no rounds that week
        self.assertTrue(card().startswith(b'\x89PNG'))


class ForecastDesk(unittest.TestCase):
    def week(self, p_now, p_next):
        fc = {'rows': [{'size': 3000, 'cutoff': 520.4, 'low': 510, 'high': 531}]}
        return {'this_week': {'monday': '2027-01-04', 'expected': [{'type': 'CEC', 'name': 'Canadian Experience Class', 'p_now': p_now, 'forecast': fc},
                                                                   {'type': 'PNP', 'name': 'Provincial Nominee Program', 'p_now': p_now / 2, 'forecast': fc}]},
                'next_week': {'monday': '2027-01-11', 'expected': [{'type': 'CEC', 'name': 'Canadian Experience Class', 'p_before_week': p_next, 'forecast': fc},
                                                                   {'type': 'French', 'name': 'French-language proficiency', 'p_before_week': p_next, 'forecast': fc}]}}

    rounds = [{'n': i, 'date': d, 'type': 'CEC'} for i, d in enumerate(['2026-11-10', '2026-11-24', '2026-12-08', '2026-12-22'])]

    def test_draw_week_lists_chances_left_and_explains(self):
        from tools.facebook_post import forecast_desk
        tag, caption, card, link = forecast_desk(self.week(0.8, 0.5), self.rounds, datetime(2027, 1, 5, 9))[0]
        self.assertTrue(tag.startswith('Draw watch:'))
        self.assertIn('Canadian Experience Class: 80% ·', caption)
        self.assertIn('Provincial Nominee Program: 40% ·', caption)   # every kind of round, not just the likeliest
        self.assertIn("IRCC's last Canadian Experience Class round was 14 days ago; recent ones came a median 14 days apart.", caption)
        self.assertIn('IRCC does not announce round dates', caption)
        self.assertTrue(card().startswith(b'\x89PNG'))

    def test_off_week_and_weekends_spotlight_one_category_of_the_coming_week(self):
        from tools.facebook_post import forecast_desk
        tag, caption, _, link = forecast_desk(self.week(0.05, 0.6), self.rounds, datetime(2027, 1, 6, 9))[0]
        self.assertTrue(tag.startswith('Category spotlight:'))
        self.assertIn('week of January 11, 2027', caption)
        sat = forecast_desk(self.week(0.8, 0.6), self.rounds, datetime(2027, 1, 9, 9))[0][0]
        sun = forecast_desk(self.week(0.8, 0.6), self.rounds, datetime(2027, 1, 10, 9), sat)[0][0]   # Saturday's is in the recent posts
        self.assertTrue(sat.startswith('Category spotlight:') and sun.startswith('Category spotlight:'))
        self.assertNotEqual(sat.split(',')[0], sun.split(',')[0])   # a different category each day
        again = forecast_desk(self.week(0.8, 0.6), self.rounds, datetime(2027, 1, 9, 10), sat)[0][0]
        self.assertEqual(again, sat)   # a later run the same morning picks the same spotlight, so it is not posted twice
        self.assertEqual(forecast_desk(self.week(0.8, 0.6), self.rounds, datetime(2027, 1, 4, 9)), [])   # Monday: the outlook
        self.assertEqual(len(forecast_desk(self.week(0.8, 0.6), self.rounds, datetime(2027, 1, 11, 9))), 1)   # a Monday with no outlook still gets one
        self.assertEqual(forecast_desk(self.week(0.8, 0.6), self.rounds, datetime(2027, 1, 5, 15)), [])  # mornings only

    def test_monthly_record_includes_misses(self):
        from tools.facebook_post import month_record
        sc = {'live': [{'round': 1, 'date': '2026-12-02', 'actual': 520, 'forecast': 518, 'in_range': True},
                       {'round': 2, 'date': '2026-12-16', 'actual': 424, 'forecast': 400.1, 'in_range': False},
                       {'round': 3, 'date': '2027-01-03', 'actual': 500, 'forecast': 501, 'in_range': True}]}
        tag, caption, _, link = month_record(sc, datetime(2027, 1, 2, 20))[0]
        self.assertEqual(tag, 'Forecast record: December 2026')
        self.assertIn('2 rounds forecast', caption); self.assertIn('1 within 5 points', caption)
        self.assertIn('largest: round #2 (24 points)', caption)
        self.assertEqual(month_record(sc, datetime(2027, 1, 12, 20)), [])


class NextWeekAndReels(unittest.TestCase):
    fc = {'rows': [{'size': 3000, 'cutoff': 520.4, 'low': 510, 'high': 531}]}

    def week(self, p_now):
        return {'this_week': {'monday': '2027-01-04', 'expected': [{'type': 'CEC', 'name': 'Canadian Experience Class', 'p_now': p_now}]},
                'next_week': {'monday': '2027-01-11', 'expected': [{'type': 'CEC', 'name': 'Canadian Experience Class', 'p_before_week': 0.6, 'forecast': self.fc}]}}

    def test_full_next_week_forecast_every_evening_outside_draw_weeks(self):
        from tools.facebook_post import next_week_forecast
        tag, caption, card, link = next_week_forecast(self.week(0.1), datetime(2027, 1, 6, 19, 23))[0]
        self.assertEqual(tag, "Next week's forecast, every category, January 6, 2027")
        self.assertIn('week of January 11, 2027', caption)
        self.assertIn('Canadian Experience Class: 60% ·', caption)
        self.assertEqual(next_week_forecast(self.week(0.8), datetime(2027, 1, 6, 19)), [])       # draw week: the Draw watch covers it
        self.assertEqual(len(next_week_forecast(self.week(0.8), datetime(2027, 1, 8, 19))), 1)   # Friday on: always next week
        self.assertEqual(next_week_forecast(self.week(0.1), datetime(2027, 1, 4, 19)), [])       # Monday: the outlook
        self.assertEqual(next_week_forecast(self.week(0.1), datetime(2027, 1, 6, 17)), [])       # evening slot is the explainer's
        moved = next_week_forecast(self.week(0.1), datetime(2027, 1, 7, 19), {'Canadian Experience Class': [0.5, 515]})[0][1]
        self.assertIn('Changed since our last forecast: Canadian Experience Class: chance 50% to 60%, cutoff about 515 to 520', moved)
        same = next_week_forecast(self.week(0.1), datetime(2027, 1, 7, 19), {'Canadian Experience Class': [0.59, 519]})[0][1]
        self.assertIn('No change of 5 points of chance or 3 points of cutoff', same)

    def test_guides_become_reels_a_day_later_on_reel_platforms_only(self):
        guide = {'tag': 'Guide X', 'label': 'Guide', 'after': '2026-12-20', 'approved': True, 'caption': 'Guide X\nbody',
                 'slides': [{'title': 's', 'points': ['p']}], 'checked': 'Dec 25, 2026', 'title': 'Guide X', 'points': ['p'], 'link': 'x.html'}
        posted = lambda d: [{'message': 'Guide X\nbody', 'created_time': datetime(2026, 12, d, 12).astimezone().isoformat()}]
        self.assertEqual(queue_due([guide], 'Guide X', posted(29), datetime(2026, 12, 29, 13)), [])            # same day: wait
        reel = queue_due([guide], 'Guide X', posted(25), datetime(2026, 12, 29, 13))[0]
        self.assertEqual((reel['tag'], reel['format'], reel['label']), ('Video: Guide X', 'reel', 'Guide video'))
        self.assertEqual(queue_due([guide], 'Guide X', posted(25), datetime(2026, 12, 29, 13), platform='threads'), [])
        self.assertEqual(queue_due([guide], 'Guide X\nVideo: Guide X', posted(25), datetime(2026, 12, 29, 13)), [])   # once

    @unittest.skipUnless(__import__('shutil').which('ffmpeg'), 'ffmpeg not installed')
    def test_reel_meets_meta_specs(self):
        import subprocess, tempfile
        from tools.facebook_post import reel_video
        it = next(i for i in QUEUE if i.get('slides'))
        with tempfile.NamedTemporaryFile(suffix='.mp4') as f:
            f.write(reel_video(it)); f.flush()
            info = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', f.name],
                                             capture_output=True, text=True, check=True).stdout)
        v = next(s for s in info['streams'] if s['codec_type'] == 'video'); a = next(s for s in info['streams'] if s['codec_type'] == 'audio')
        self.assertEqual((v['codec_name'], v['width'], v['height'], v['pix_fmt'], v['r_frame_rate']), ('h264', 1080, 1920, 'yuv420p', '30/1'))
        self.assertEqual((a['codec_name'], a['sample_rate'], a['channels']), ('aac', '48000', 2))
        self.assertTrue(3 <= float(info['format']['duration']) <= 90)

    def test_links_to_our_pages_are_counted_and_official_links_are_not(self):
        from tools.facebook_post import track
        now = datetime(2027, 1, 5, 9)
        self.assertEqual(track('https://expressentrydrawsight.com/forecasts.html', 'fb', 'Draw watch: January 5, 2027', now),
                         'https://expressentrydrawsight.com/go/fb/forecast-0105/forecasts.html')
        self.assertEqual(track('https://expressentrydrawsight.com/whats-changed.html#crs-november-2026', 'bs', 'Myth: x', now),
                         'https://expressentrydrawsight.com/go/bs/guide-0105/whats-changed.html#crs-november-2026')
        self.assertEqual(track('https://www.canada.ca/en/x.html', 'fb', 'IRCC update: y', now), 'https://www.canada.ca/en/x.html')

    def test_genuine_question_goes_before_the_source_line(self):
        from tools.facebook_post import queued
        it = next(i for i in QUEUE if i.get('question'))
        caption = queued(it)[1]
        self.assertLess(caption.index(it['question']), caption.index('\nSource:'))
        self.assertNotIn(it['question'], it['caption'])                    # the queue itself is unchanged
        self.assertNotRegex(it['question'].lower(), r'comment (yes|below)|your (score|case|profile)')

    def test_story_picture_is_a_9_16_jpeg(self):
        import io
        from PIL import Image
        from tools.reels import story
        from tools.facebook_post import explainer_card
        im = Image.open(io.BytesIO(story(explainer_card({'label': 'L', 'title': 'T', 'points': ['p'], 'checked': 'today'}))))
        self.assertEqual((im.format, im.size), ('JPEG', (1080, 1920)))


class ReferencePosts(unittest.TestCase):
    rounds = [{'n': 1, 'date': '2026-12-02', 'type': 'CEC', 'size': 6000, 'cutoff': 547},
              {'n': 2, 'date': '2026-12-09', 'type': 'PNP', 'size': 772, 'cutoff': 707},
              {'n': 3, 'date': '2026-12-16', 'type': 'CEC', 'size': 3000, 'cutoff': 540},
              {'n': 4, 'date': '2025-06-01', 'type': 'STEM', 'size': 500, 'cutoff': 480}]

    def test_sunday_cutoff_board_lists_the_latest_round_of_each_kind(self):
        from tools.facebook_post import cutoff_board
        tag, caption, cards, link = cutoff_board(self.rounds, datetime(2026, 12, 27, 15, 23))[0]
        self.assertIn('Canadian Experience Class: 540 on December 16, 2026 (3,000 invited)', caption)
        self.assertNotIn('547', caption); self.assertNotIn('STEM', caption)   # older round of a kind, and kinds not seen in a year
        self.assertLess(caption.index('Canadian Experience'), caption.index('Provincial'))   # newest first
        self.assertEqual(len(cards()), 2)
        self.assertEqual(cutoff_board(self.rounds, datetime(2026, 12, 26, 15)), [])   # Sundays only

    def test_year_review_counts_rounds_and_invitations(self):
        from tools.facebook_post import year_review
        tag, caption, cards, link = year_review(self.rounds, datetime(2027, 1, 3, 20, 23))[0]
        self.assertEqual(tag, 'Express Entry in 2026: the full year')
        self.assertIn('3 rounds and 9,772 invitations to apply', caption)
        self.assertIn('Canadian Experience Class: 9,000 invitations', caption)
        self.assertEqual(year_review(self.rounds, datetime(2027, 1, 4, 20)), [])


class ContextAwareness(unittest.TestCase):
    def test_same_dates_in_past_years_only_when_unusual(self):
        from datetime import date
        from tools.facebook_post import same_week_line
        rounds = [{'date': d} for d in ('2024-01-09', '2025-01-08', '2026-01-07', '2025-12-23')]
        self.assertEqual(same_week_line(rounds, date(2027, 1, 4)), '')              # rounds every year: nothing unusual to say
        self.assertIn('(December 21 to December 27)', same_week_line(rounds, date(2026, 12, 21)))
        self.assertIn('IRCC held rounds in 1 of them', same_week_line(rounds, date(2026, 12, 21)))

    def test_planned_posts_on_a_freshly_announced_topic_wait(self):
        from unittest import mock
        import tools.facebook_post as fb
        q = [{'tag': 'Funds guide', 'label': 'Guide', 'after': '2026-12-20', 'approved': True, 'topics': ['funds'], 'sources': ['x'],
              'caption': 'Funds guide\\nx', 'link': 'proof-of-funds.html', 'title': 'Funds', 'points': ['p'], 'checked': 'today'}]
        news = [{'title': 'Proof of funds amounts updated', 'summary': 'New settlement funds for Express Entry.', 'link': 'https://www.canada.ca/x', 'published': '2026-12-29'}]
        with mock.patch.object(fb, '_news', news), mock.patch.object(fb.json, 'load', side_effect=lambda f: q if 'queue' in f.name else json.loads(open(f.name).read())), \
             mock.patch.object(fb, 'QUEUE_FILE', fb.Path(fb.QUEUE_FILE)), mock.patch.object(fb, 'demand_counts', lambda now: {}):
            todo = fb.plan('site', '', [], datetime(2026, 12, 29, 13, 23))
        self.assertNotIn('Funds guide', [t[0] for t in todo])


class Launch(unittest.TestCase):
    def test_launch_posts_forecast_next_week_and_a_guide_whatever_the_hour(self):
        from unittest import mock
        import tools.facebook_post as fb
        # no GitHub token: held() otherwise reads the hold issues and, where that read fails (a dev machine), pauses every post
        no_token = mock.patch.dict('os.environ', {'GH_TOKEN': '', 'GITHUB_TOKEN': ''})
        with mock.patch.object(fb, '_news', []), mock.patch.object(fb, 'demand_counts', lambda now: {}), \
             mock.patch.object(fb, 'forecast_history', lambda now, save=None: None), no_token, mock.patch.object(fb, 'CARDS_RETIRED', False):   # the guides' own path
            night = datetime(2026, 12, 26, 2, 15)
            normal = [t[0] for t in fb.plan('site', '', [], night)]
            launched = [t[0] for t in fb.plan('site', '', [], night, launch=True)]
        self.assertEqual([t for t in normal if not t.startswith(('Round #', 'IRCC update'))], [])
        self.assertTrue(any(t.startswith(('Category spotlight', 'Draw watch')) for t in launched))
        self.assertIn("Next week's forecast, every category, December 26, 2026", launched)
        self.assertTrue(any(t in {i['tag'] for i in QUEUE} for t in launched))
        guide = next(t for t in launched if t in {i['tag'] for i in QUEUE})
        with mock.patch.object(fb, '_news', []), mock.patch.object(fb, 'demand_counts', lambda now: {}), \
             mock.patch.object(fb, 'forecast_history', lambda now, save=None: None), no_token:
            again = [t[0] for t in fb.plan('site', guide, [{'message': guide + '\nx', 'created_time': night.astimezone().isoformat()}], night, launch=True)]
        self.assertFalse(any(t in {i['tag'] for i in QUEUE} for t in again))   # a second launch the same day adds no second guide

    def test_reel_pack_saved_once_without_links(self):
        import tempfile, os
        from tools.reels import save_pack
        with tempfile.TemporaryDirectory() as d:
            save_pack('Video: Guide X', 'Video: Guide X\nDetails are in the first comment.\nSource: IRCC.', b'mp4', folder=d)
            save_pack('Video: Guide X', 'changed', b'other', folder=d)
            self.assertEqual(open(os.path.join(d, 'video-guide-x.mp4'), 'rb').read(), b'mp4')
            self.assertNotIn('first comment', open(os.path.join(d, 'video-guide-x.txt')).read())


class VideoOnlyAndLaunchDay(unittest.TestCase):
    item = {'tag': 'Planned A', 'label': 'Guide', 'after': '2026-12-20', 'approved': True}

    def test_youtube_gets_every_guide_reel_straight_away_and_never_again(self):
        deck = {**self.item, 'tag': 'Deck', 'slides': [{'title': 't', 'points': ['p']}], 'evergreen': True, 'caption': 'Deck\nx'}
        got = queue_due([deck], '', [], datetime(2026, 12, 29, 13), platform='youtube')
        self.assertEqual((got[0]['tag'], got[0]['evergreen']), ('Video: Deck', False))
        card = {**self.item, 'caption': 'Planned A\nx', 'title': 'A', 'points': ['p'], 'checked': 'x'}
        self.assertEqual(queue_due([card], '', [], datetime(2026, 12, 29, 13), platform='youtube')[0]['tag'], 'Video: Planned A')   # single-card guides too

    def test_a_night_launch_adds_to_the_day(self):
        q = [self.item, {**self.item, 'tag': 'Planned B', 'label': 'Myth'}]
        launch = [{'message': 'Planned A\nx', 'created_time': datetime(2026, 12, 26, 2, 30).astimezone().isoformat()}]
        self.assertEqual(queue_due(q, 'Planned A', launch, datetime(2026, 12, 26, 12, 23))[0]['tag'], 'Planned B')   # midday still posts


class MoreVideo(unittest.TestCase):
    def test_daily_forecast_reel_goes_to_reel_platforms_only(self):
        from unittest import mock
        import tools.facebook_post as fb
        with mock.patch.object(fb, '_news', []), mock.patch.object(fb, 'demand_counts', lambda now: {}), \
             mock.patch.object(fb, 'forecast_history', lambda now, save=None: None):
            fbk = [t for t in fb.plan('site', '', [], datetime(2026, 12, 27, 15, 23)) if t[0].startswith('Video: Express Entry chances')]
            thr = [t for t in fb.plan('site', '', [], datetime(2026, 12, 27, 15, 23), platform='threads') if t[0].startswith('Video:')]
        self.assertEqual(len(fbk), 1); self.assertEqual(thr, [])
        self.assertIn('Trades: ', fbk[0][1])   # every kind of round in the caption

    @unittest.skipUnless(__import__('shutil').which('ffmpeg'), 'ffmpeg not installed')
    def test_single_card_guide_reel_renders(self):
        from tools.facebook_post import reel_video
        it = next(i for i in QUEUE if not i.get('slides'))
        self.assertTrue(reel_video(it)[4:8] == b'ftyp')

    @mock.patch('tools.facebook_post.behind', lambda *a, **k: False)   # the slots alone; the floor is tested in playbook_test
    def test_9_pm_slot_is_always_open(self):   # the last evening sweet spot, without waiting for audience data
        item = {'tag': 'P', 'label': 'Guide', 'after': '2026-12-20', 'approved': True}
        deep = [{**item, 'tag': f'P{i}'} for i in range(34)]   # 31 still waiting after today's 3
        night = datetime(2026, 12, 29, 21, 23)
        posted = [{'message': f'P{i}\nx', 'created_time': datetime(2026, 12, 29, h, 23).astimezone().isoformat()} for i, h in ((0, 12), (1, 15), (2, 17))]
        self.assertEqual(len(queue_due(deep, 'P0 P1 P2', posted, night)), 1)
        self.assertEqual(len(queue_due(deep[:25], 'P0 P1 P2', posted, night)), 1)


class AfterRound(unittest.TestCase):
    week = {'made_at': '2027-01-06T15:00', 'this_week': {'monday': '2027-01-04', 'expected': [
        {'type': 'PNP', 'name': 'Provincial Nominee Program', 'p_now': 0.7, 'forecast': {'rows': [{'size': 700, 'cutoff': 710.2, 'low': 690, 'high': 730}]}},
        {'type': 'CEC', 'name': 'Canadian Experience Class', 'p_now': 0.0, 'forecast': {'rows': [{'size': 3000, 'cutoff': 520.0, 'low': 510, 'high': 531}]}}]},
        'next_week': {'monday': '2027-01-11', 'expected': []}}
    rounds = [{'n': 470, 'date': '2027-01-06', 'type': 'CEC', 'name': 'Canadian Experience Class', 'size': 3000, 'cutoff': 518}]

    def test_recalculated_chances_follow_the_result(self):
        from tools.facebook_post import after_round
        self.assertEqual(after_round(self.week, self.rounds, '', datetime(2027, 1, 6, 16)), [])                 # result first
        tag, caption, cards, link = after_round(self.week, self.rounds, 'Round #470 result', datetime(2027, 1, 6, 16))[0]
        self.assertEqual(tag, "What's next after round #470")
        self.assertIn('Canadian Experience Class: 0%', caption); self.assertIn('Most likely next: Provincial Nominee Program (70%)', caption)
        stale = {**self.week, 'made_at': '2027-01-05T15:00'}
        self.assertEqual(after_round(stale, self.rounds, 'Round #470', datetime(2027, 1, 6, 16)), [])           # waits for the re-forecast

    def test_spotlight_features_the_next_likely_round_first(self):
        from tools.facebook_post import forecast_desk
        fc = {'rows': [{'size': 3000, 'cutoff': 520.4, 'low': 510, 'high': 531}]}
        week = {'this_week': {'expected': []}, 'next_week': {'monday': '2027-01-11', 'expected': [
            {'type': 'CEC', 'name': 'Canadian Experience Class', 'p_before_week': 0.3, 'forecast': fc},
            {'type': 'PNP', 'name': 'Provincial Nominee Program', 'p_before_week': 0.9, 'forecast': fc}]}}
        self.assertIn('Provincial Nominee Program', forecast_desk(week, [], datetime(2027, 1, 8, 9))[0][0])
        posted = 'Category spotlight: Provincial Nominee Program, January 8, 2027'
        self.assertIn('Canadian Experience Class', forecast_desk(week, [], datetime(2027, 1, 9, 9), posted)[0][0])


class Quizzes(unittest.TestCase):
    def test_quiz_cards_and_evening_once_a_day(self):
        from tools.facebook_post import quiz_cards
        quiz = next(i for i in QUEUE if i.get('options'))
        q, a = quiz_cards(quiz)
        self.assertTrue(q.startswith(b'\x89PNG') and a.startswith(b'\x89PNG'))
        self.assertTrue(0 <= quiz['answer'] < len(quiz['options']) <= 4 and len(quiz['explanation']) <= 200)
        guide = {'tag': 'G', 'label': 'Guide', 'after': '2026-12-20', 'approved': True, 'priority': 1}
        qz = {**quiz, 'after': '2026-12-20', 'priority': 9}
        self.assertEqual(queue_due([guide, qz], '', [], datetime(2026, 12, 29, 13))[0]['tag'], 'G')            # midday: no quiz
        self.assertEqual(queue_due([guide, qz], '', [], datetime(2026, 12, 29, 17, 23))[0]['tag'], qz['tag'])  # evening: quiz
        done = [{'message': qz['tag'] + '\nx', 'created_time': datetime(2026, 12, 29, 17, 23).astimezone().isoformat()}]
        qz2 = {**qz, 'tag': 'Quiz: another'}
        got = queue_due([guide, qz, qz2], qz['tag'], done, datetime(2026, 12, 29, 21, 23), learned={'quiz_slot': {'facebook': 'night'}})
        self.assertNotIn('Quiz: another', [g['tag'] for g in got])   # one quiz a day

    def test_telegram_gets_a_native_quiz_poll(self):
        from unittest import mock
        import tools.telegram_post as tp
        quiz = next(i for i in QUEUE if i.get('options'))
        calls = []
        fake_bot = lambda method, token, fields=None, photo=None, files=None: calls.append((method, fields)) or {}
        with mock.patch.object(tp, 'bot', fake_bot), mock.patch.object(tp, 'state', lambda n, d=None: {'posted': []} if d is None else d), \
             mock.patch.object(tp, 'plan', lambda *a, **k: [(quiz['tag'], quiz['caption'], lambda: [b'x'], 'https://expressentrydrawsight.com/x')]), \
             mock.patch.object(tp, 'after_post', lambda *a: None), mock.patch.dict('os.environ', {'TELEGRAM_BOT_TOKEN': 't', 'TELEGRAM_CHANNEL': '@c'}), \
             mock.patch('sys.argv', ['telegram_post.py']):
            tp.main()
        self.assertEqual(calls[0][0], 'sendPoll')
        self.assertEqual((calls[0][1]['type'], calls[0][1]['correct_option_id']), ('quiz', quiz['answer']))


class ReelLink(unittest.TestCase):
    def test_a_reel_carries_its_tracked_link_below_the_caption(self):
        from tools.facebook_post import HOME, link_line, reel_description
        line = link_line(HOME + 'forecasts.html', 'Video: Guide A', datetime(2026, 12, 28, 12))
        self.assertTrue(line.startswith('Forecasts and your score chances: ' + HOME + 'go/fb/'))
        desc = reel_description('Video: Guide A\nDetails are in the first comment.\nSource: IRCC.', line)
        self.assertNotIn('first comment', desc); self.assertIn('Details are below.', desc); self.assertTrue(desc.endswith(line))
        self.assertEqual(link_line('https://www.canada.ca/x.html', 'T', datetime(2026, 12, 28)), 'Official IRCC announcement: https://www.canada.ca/x.html')


class LinkComment(unittest.TestCase):
    def test_first_target_that_takes_the_comment_wins(self):
        from tools.facebook_post import link_comment
        tried = []
        def post(target):
            tried.append(target)
            if target == 'p1': raise RuntimeError('Facebook refused POST p1/comments: HTTP 400')
        self.assertTrue(link_comment(['p1', 'v1', 'v2'], 'line', 't', post)); self.assertEqual(tried, ['p1', 'v1'])
        self.assertFalse(link_comment([], 'line', 't', post))


class ReelLive(unittest.TestCase):
    def test_comments_wait_until_facebook_has_published_the_reel(self):
        from tools.facebook_post import reel_live
        steps = iter([{'video_status': 'processing', 'publishing_phase': {'status': 'not_started'}},
                      {'video_status': 'processing', 'publishing_phase': {'status': 'in_progress'}},
                      {'video_status': 'ready', 'publishing_phase': {'status': 'complete'}}])
        naps = []
        self.assertTrue(reel_live('v', 't', get=lambda: next(steps), sleep=naps.append)); self.assertEqual(len(naps), 2)
        self.assertIsNone(reel_live('v', 't', get=lambda: {'video_status': 'error'}, sleep=naps.append))   # refused, not slow
        self.assertFalse(reel_live('v', 't', tries=3, get=lambda: {'video_status': 'processing'}, sleep=lambda s: None))
        def refused(): raise RuntimeError('Facebook refused GET v: HTTP 500')
        self.assertFalse(reel_live('v', 't', get=refused, sleep=lambda s: None))


class ForecastFill(unittest.TestCase):
    week = {'this_week': {'monday': '2026-12-28', 'expected': []},
            'next_week': {'monday': '2027-01-04', 'expected': [
                {'type': 'PNP', 'name': 'Provincial Nominee Program', 'p_before_week': 0.897,
                 'forecast': {'rows': [{'size': 772, 'cutoff': 707.3, 'low': 604, 'high': 811}], 'models_size': 772}}]}}

    def test_numbers_come_from_the_latest_forecast_for_the_posts_week(self):
        from tools.facebook_post import with_forecast
        it = {'tag': 'T', 'week': '2027-01-04', 'caption': 'T\n{chance:PNP} chance, cutoff about {cutoff:PNP} if {size:PNP} are invited', 'points': ['{chance:PNP}']}
        out = with_forecast(it, self.week)
        self.assertEqual(out['caption'], 'T\n90% chance, cutoff about 707 if 772 are invited')
        self.assertEqual(out['points'], ['90%'])
        self.assertIsNone(with_forecast({**it, 'week': '2027-01-11'}, self.week))                     # that week's forecast is gone
        self.assertIsNone(with_forecast({**it, 'caption': 'T {chance:CEC}'}, self.week))              # category missing: wait
        plain = {'tag': 'P', 'caption': 'P'}
        self.assertIs(with_forecast(plain, self.week), plain)

    def test_until_stops_a_dated_post(self):
        item = {'tag': 'Dated', 'label': 'Checklist', 'after': '2027-01-02', 'until': '2027-01-03', 'approved': True}
        self.assertEqual(len(queue_due([item], '', [], datetime(2027, 1, 2, 13))), 1)
        self.assertEqual(queue_due([item], '', [], datetime(2027, 1, 4, 13)), [])

    def test_every_dated_forecast_item_can_be_filled_now(self):
        from tools.facebook_post import FILL, carousel_cards, explainer_card, with_forecast
        week = json.loads((ROOT / 'site/data/week.json').read_text())
        for it in QUEUE:
            if FILL.search(json.dumps(it)):
                self.assertTrue(it.get('week') and it.get('until'), it['tag'])
                filled = with_forecast(it, week)
                if filled is None: continue   # the forecast has moved past this item's week
                self.assertIsNone(FILL.search(json.dumps(filled)))
                self.assertTrue(explainer_card(filled).startswith(b'\x89PNG'))
                if filled.get('slides'): self.assertTrue(all(c.startswith(b'\x89PNG') for c in carousel_cards(filled)))

    def test_reels_of_a_dated_post_do_not_jump_the_queue(self):
        from tools.facebook_post import reel_items
        item = {'tag': 'Dated', 'label': 'Guide', 'after': '2026-12-29', 'approved': True, 'priority': 9}
        now = datetime(2026, 12, 31, 13)
        reel = reel_items([item], 'Dated', [], now, log={'Dated': '2026-12-29'})
        self.assertEqual([r['priority'] for r in reel], [5])
        self.assertEqual([r['priority'] for r in reel_items([item], '', [], now, platform='youtube')], [5])   # VIDEO_ONLY too

    def test_a_post_set_for_an_hour_waits_for_it_and_its_reel_joins_the_usual_plan(self):
        mon = lambda h: datetime(2026, 12, 28, h, 23)
        plain = {'tag': 'Planned A', 'label': 'Guide', 'after': '2026-12-26', 'approved': True}
        timed = {'tag': 'Timed', 'label': 'Guide', 'after': '2026-12-26', 'approved': True, 'extra': True, 'at': 14,
                 'slides': [{'title': 't', 'points': ['p']}]}
        self.assertEqual(queue_due([plain, timed], '', [], mon(12))[0]['tag'], 'Planned A')
        self.assertEqual(queue_due([plain, timed], 'Planned A', [], mon(14))[0]['tag'], 'Timed')
        reel = reel_items([timed], 'Timed', [{'message': 'Timed\nx', 'created_time': '2026-12-20T15:00:00+00:00'}], mon(10))[0]
        self.assertNotIn('at', reel); self.assertNotIn('extra', reel)

    def test_a_reel_set_for_an_hour_goes_out_then_on_top_of_the_plan(self):
        tue = lambda h: datetime(2026, 12, 29, h, 23)
        done = {'tag': 'Guide X', 'label': 'Guide', 'after': '2026-12-26', 'approved': True, 'reel_at': 16,
                'slides': [{'title': 't', 'points': ['p']}]}
        plain = {'tag': 'Planned A', 'label': 'Guide', 'after': '2026-12-26', 'approved': True}
        out = [{'message': 'Guide X\nx', 'created_time': '2026-12-27T15:00:00+00:00'}]
        reel = reel_items([done], 'Guide X', out, tue(10))[0]
        self.assertEqual((reel['tag'], reel['at'], reel['extra']), ('Video: Guide X', 16, True)); self.assertNotIn('reel_at', reel)
        self.assertEqual(queue_due([done, plain], 'Guide X', out, tue(12))[0]['tag'], 'Planned A')
        out.insert(0, {'message': 'Planned A\nx', 'created_time': tue(12).astimezone().isoformat()})
        self.assertEqual(queue_due([done, plain], 'Guide X\nPlanned A', out, tue(16))[0]['tag'], 'Video: Guide X')
        out.insert(0, {'message': 'Video: Guide X\nx', 'created_time': tue(16).astimezone().isoformat()})
        more = [done, plain, {**plain, 'tag': 'Planned B'}]
        self.assertEqual(queue_due(more, 'Guide X\nPlanned A\nVideo: Guide X', out, tue(17))[0]['tag'], 'Planned B')   # the set Reel takes no slot

    def test_extra_posts_go_out_on_top_of_the_days_plan(self):
        tue = lambda h: datetime(2026, 12, 29, h, 23)
        plain = {'tag': 'Planned A', 'label': 'Guide', 'after': '2026-12-26', 'approved': True}
        extra = {'tag': 'Dated', 'label': 'Guide', 'after': '2026-12-29', 'approved': True, 'priority': 9, 'extra': True}
        q = [plain, extra]
        self.assertEqual(queue_due(q, '', [], tue(12))[0]['tag'], 'Dated')
        out = [{'message': 'Dated\nx', 'created_time': tue(12).astimezone().isoformat()}]
        self.assertEqual(queue_due(q, 'Dated', out, tue(13))[0]['tag'], 'Planned A')    # the usual midday post still goes
        self.assertEqual(queue_due([plain, {**extra, 'after': '2026-12-30'}], '', [], tue(12))[0]['tag'], 'Planned A')


class ReelsFirst(unittest.TestCase):
    """Owner, 2026-12-29: Reels are prioritised as they give more value, while the other formats keep posting; the new
    motion Reels replace the old posts they were made to replace, and only while they run."""
    @mock.patch('tools.facebook_post.behind', lambda *a, **k: False)
    def test_a_reel_goes_before_another_format_at_the_same_score_and_formats_take_turns(self):
        tue = lambda h: datetime(2026, 12, 29, h, 23)
        guide = {'tag': 'Guide G', 'label': 'Explainer', 'after': '2026-12-20', 'approved': True, 'slides': [{'title': 't', 'points': ['p']}]}
        plain = [{'tag': f'Plain {i}', 'label': 'Guide', 'after': '2026-12-20', 'approved': True, 'slides': [{'title': 't', 'points': ['p']}]} for i in range(3)]
        out = [{'message': 'Guide G\nx', 'created_time': '2026-12-27T15:00:00+00:00'}]
        self.assertEqual(queue_due([guide] + plain, 'Guide G', out, tue(12))[0]['tag'], 'Video: Guide G')
        out.insert(0, {'message': 'Video: Guide G\nx', 'created_time': tue(12).astimezone().isoformat()})
        self.assertEqual(queue_due([guide] + plain, 'Guide G\nVideo: Guide G', out, tue(17))[0]['tag'], 'Plain 0')

    def test_old_posts_give_way_to_the_motion_reels_only_while_they_run(self):
        old = {'tag': 'Old wait post', 'label': 'Guide', 'after': '2026-12-20', 'approved': True, 'replaced_by': 'refresh'}
        tue = datetime(2026, 12, 29, 12, 23)
        with mock.patch.dict('os.environ', {'MOTION_REELS': ''}):
            self.assertEqual([i['tag'] for i in queue_due([old], '', [], tue)], ['Old wait post'])   # off: the old post keeps its slot
        with mock.patch.dict('os.environ', {'MOTION_REELS': 'on'}):
            self.assertEqual(queue_due([old], '', [], tue), [])

    def test_every_replaced_post_names_a_motion_reel(self):
        ids = {r['id'] for r in json.loads((ROOT / 'content/reels/relatable.json').read_text())['reels']}
        named = [i['replaced_by'] for i in QUEUE if 'replaced_by' in i]
        self.assertEqual(len(named), 4)
        self.assertLessEqual(set(named), ids)


class ReelOnly(unittest.TestCase):
    def test_a_reel_only_post_goes_out_as_its_reel_on_reel_platforms_and_as_itself_elsewhere(self):
        import facebook_post as fb
        it = {'tag': 'Guide X', 'label': 'Guide', 'approved': True, 'after': '2026-01-01', 'slides': [{}], 'reel_only': True, 'reel_at': 12}
        now = fb.datetime(2026, 12, 29, 12, 5)
        reels = fb.reel_items([it], '', [], now, platform='instagram')
        self.assertEqual([(r['tag'], r['at'], r['extra']) for r in reels], [('Video: Guide X', 12, True)])
        self.assertEqual(fb.ready_items([it], '', now, platform='facebook'), [])
        self.assertEqual([r['tag'] for r in fb.ready_items([it], '', now, platform='telegram')], ['Guide X'])


class ChancesOnlyWhenChanged(unittest.TestCase):
    def test_the_chances_reel_waits_until_its_numbers_change(self):
        import facebook_post as fb
        week = json.loads(Path('site/data/week.json').read_text())
        now = fb.datetime(2026, 12, 29, 15, 23)
        first = [t for t in fb.video_events(week, [], None, '', now) if 'chances' in t[0]]
        self.assertEqual(len(first), 1)
        posted = first[0][0] + '\n' + first[0][1]
        later = now.replace(day=30)
        self.assertEqual([t for t in fb.video_events(week, [], None, posted, later) if 'chances' in t[0]], [])
        e = max(week['next_week']['expected'], key=lambda e: e.get('p_before_week') or 0)
        e['p_before_week'] = (e['p_before_week'] or 0) / 2
        self.assertEqual(len([t for t in fb.video_events(week, [], None, posted, later) if 'chances' in t[0]]), 1)


class DrawWeek(unittest.TestCase):
    """Owner, 2026-12-29: after the week's snapshot lock and through a draw week, the machine posts more and explains each beat."""
    row = {'size': 3000, 'cutoff': 520, 'low': 510, 'high': 530}
    wk = {'monday': '2027-01-04', 'lock': {'basis': 'pool_snapshot', 'locked_at': '2027-01-05T12:00', 'snapshot_as_of': '2027-01-03'},
          'expected': [{'type': 'CEC', 'name': 'Canadian Experience Class', 'p_now': 0.6, 'forecast': {'rows': [row]}}]}

    def test_locked_in_posts_once_per_snapshot_lock(self):
        from tools.facebook_post import locked_in, headline_row
        with mock.patch('tools.facebook_post.headline_row', lambda f: (f.get('rows') or [None])[0]):
            out = locked_in({'this_week': self.wk}, datetime(2027, 1, 5, 13))
            self.assertEqual(len(out), 1)
            self.assertIn('locked forecasts', out[0][1]); self.assertIn('12:00 Toronto time', out[0][1])
            self.assertEqual(locked_in({'this_week': {**self.wk, 'lock': {**self.wk['lock'], 'basis': 'week_start'}}}, datetime(2027, 1, 5, 13)), [])

    def test_week_so_far_waits_for_the_second_round_and_its_whats_next(self):
        from tools.facebook_post import week_so_far
        r = lambda n, d: {'n': n, 'name': 'CEC', 'date': d, 'size': 3000, 'cutoff': 520, 'ours': {'forecast': 518, 'low': 508, 'high': 528, 'in_range': True}}
        week = {'this_week': {**self.wk, 'happened': [r(470, '2027-01-05'), r(471, '2027-01-06')]}}
        with mock.patch('tools.facebook_post.headline_row', lambda f: (f.get('rows') or [None])[0]):
            self.assertEqual(week_so_far(week, [], '', datetime(2027, 1, 6, 15)), [])
            out = week_so_far(week, [], "What's next after round #471", datetime(2027, 1, 6, 15))
        self.assertIn('6,000 invitations this week so far', out[0][1])
        self.assertIn('locked call 518', out[0][1])

    def test_draw_week_raises_the_floor(self):
        from tools import facebook_post as fp
        now = datetime(2027, 1, 5, 20, 30)
        posted = [{'created_time': datetime(2027, 1, 5, h, 0).astimezone().isoformat()} for h in (10, 12, 14, 16, 18, 19)]
        self.assertTrue(fp.behind(posted, now, moment='build_up'))   # 6 by 8 PM is behind in a draw week
        self.assertFalse(fp.behind(posted, now, moment='quiet'))


class VideoFirst(unittest.TestCase):
    def test_picture_posts_become_video_on_facebook_and_instagram_only(self):
        from tools import facebook_post as fp
        t = ('Draw watch: Jan 5', 'cap', lambda: [b'a', b'b'], 'link')
        with mock.patch.object(fp, 'with_end_card', lambda cs, words, checked, **k: b'mp4:%d' % len(cs)):
            tag, cap, make, link = fp.as_video(t, date(2027, 1, 5))
            self.assertEqual((tag, cap, make()['video']), ('Draw watch: Jan 5', 'cap', b'mp4:2'))
        for keep in ('Round #470', 'Quiz: x', 'Video: x'):
            self.assertIs(fp.as_video((keep, '', None, ''), date(2027, 1, 5))[2], None)
        self.assertEqual(fp.VIDEO_FIRST, ('facebook', 'instagram'))
        table = "Next week's forecast, every category, Jan 3"
        self.assertIs(fp.as_video((table, '', None, ''), date(2027, 1, 3))[2], None)          # Sunday: the one carousel, the full table
        self.assertIsNot(fp.as_video((table, '', None, ''), date(2027, 1, 5))[2], None)       # other days: a voiced video
        self.assertIsNot(fp.as_video(('Latest Express Entry cutoffs, Jan 5', '', None, ''), date(2027, 1, 5))[2], None)


class TorontoSlots(unittest.TestCase):
    @mock.patch('tools.facebook_post.behind', lambda *a, **k: False)
    def test_nothing_before_toronto_morning_and_9_pm_is_the_last_slot(self):
        from tools.facebook_post import queue_due
        item = {'tag': 'P', 'label': 'Guide', 'after': '2026-12-20', 'approved': True}
        q = [{**item, 'tag': f'P{i}'} for i in range(10)]
        for h in (1, 4, 22, 23): self.assertEqual(queue_due(q, '', [], datetime(2026, 12, 30, h, 23)), [], h)

    def test_the_floor_fills_toward_the_sweet_spots(self):
        from tools.facebook_post import behind
        at = lambda h, m=23: datetime(2026, 12, 30, h, m)
        self.assertTrue(behind([], at(9)))                       # the morning slot
        one = [{'created_time': at(9).astimezone().isoformat()}]
        self.assertFalse(behind(one, at(11)))                    # nothing more till noon
        self.assertTrue(behind(one, at(12)))


class NoLinksInCaptions(unittest.TestCase):
    def test_facebook_and_instagram_captions_carry_no_links(self):
        from tools.facebook_post import no_links, LINKISH
        c = 'Check your own CRS score, free, at expressentrydrawsight.com.\nSource: IRCC on canada.ca. Join t.me/DrawSight. https://x.ca/p'
        for p, pointer in (('facebook', 'first comment'), ('instagram', 'link in bio')):
            out = no_links(c, p)
            self.assertIsNone(LINKISH.search(out), out)
            self.assertIn(pointer, out)


class EveryVideoSpeaks(unittest.TestCase):
    def test_card_videos_get_a_script_from_the_caption_facts(self):
        from tools.facebook_post import spoken_lines
        c = 'Draw watch: Jan 5\nA CEC round is 60% likely.\nWhy: 3 rounds in 6 weeks.\nEvery category is in the first comment.\nDrawSight is independent: not IRCC.'
        self.assertEqual(spoken_lines(c), ['Draw watch: Jan 5', 'A CEC round is 60% likely.', 'Why: 3 rounds in 6 weeks.'])


class UrgentOnly(unittest.TestCase):
    def test_paused_playbook_lets_only_rounds_news_and_pool_data_through(self):
        from tools import facebook_post as fp
        with mock.patch.dict(os.environ, {'POSTING': 'urgent_only'}), \
             mock.patch.object(fp, 'due', lambda *a, **k: [('Round #470', 'c', lambda: b'', 'l')]), \
             mock.patch.object(fp, 'news_posts', lambda *a, **k: []), mock.patch.object(fp, 'pool_post', lambda *a, **k: []), \
             mock.patch.object(fp, 'forecast_desk', lambda *a, **k: [('Draw watch: Jan 5', 'c', lambda: b'', 'l')]), \
             mock.patch('episodes.scheduled', lambda now: [(9, 'letter')]), mock.patch('episodes.approved_row', lambda name: True):
            tags = [t[0] for t in fp.plan('site', '', [], datetime(2026, 12, 30, 9, 23))]
        self.assertEqual(tags, ['Round #470', 'Video: The 600-point letter'])   # the reviewed scheduled episode still goes out in its slot
