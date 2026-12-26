import unittest
from unittest import mock

from tools import remove_post as rp


class Remove(unittest.TestCase):
    def test_only_exact_first_lines_are_removed(self):
        posts = {'1/posts': {'data': [{'id': 'a', 'message': 'Tag X\nbody'}, {'id': 'b', 'message': 'Tag X, longer\nbody'},
                                      {'id': 'c', 'message': 'Other'}]}}
        deleted = []
        def graph(verb, path, token, **k):
            if verb == 'DELETE': deleted.append(path); return {}
            return posts.get(path, {})
        with mock.patch.object(rp, 'graph', graph):
            self.assertEqual(rp.facebook('1', 't', 'Tag X', dry=False), 1)
        self.assertEqual(deleted, ['a'])

    def test_telegram_deletes_saved_ids_and_recent_updates_once(self):
        import telegram_post as tp
        calls = []
        def bot(method, token, fields=None, **k):
            calls.append((method, fields))
            if method == 'getUpdates':
                return [{'channel_post': {'message_id': 9, 'text': 'Tag X\nbody', 'chat': {'username': 'DrawSight'}}},
                        {'channel_post': {'message_id': 7, 'caption': 'Tag X', 'chat': {'username': 'DrawSight'}}},
                        {'channel_post': {'message_id': 5, 'text': 'Other', 'chat': {'username': 'DrawSight'}}}]
            return True
        log = [{'tag': 'Tag X', 'ids': [7, 8]}, {'tag': 'Other', 'ids': [5]}, {'tag': 'Tag X, older'}]
        with mock.patch.object(tp, 'bot', bot):
            self.assertEqual(rp.telegram('t', '@DrawSight', 'Tag X', dry=False, log=log), 3)
        self.assertEqual([f['message_id'] for m, f in calls if m == 'deleteMessage'], [7, 8, 9])
        self.assertEqual(tp.ids([{'message_id': 1}, {'message_id': 2}]) + tp.ids({'message_id': 3}) + tp.ids(None) + tp.ids(True), [1, 2, 3])

    def test_refuses_short_tags(self):
        with mock.patch('sys.argv', ['remove_post.py', '--tag', 'Round']):
            with self.assertRaises(SystemExit):
                rp.main()
