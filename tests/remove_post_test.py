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

    def test_refuses_short_tags(self):
        with mock.patch('sys.argv', ['remove_post.py', '--tag', 'Round']):
            with self.assertRaises(SystemExit):
                rp.main()
