import unittest
from formatting import format_text


class Format(unittest.TestCase):
    def test_vocabulary(self):
        cfg = {'vocabulary': {'код': 'code', 'код ревью': 'review', 'а+б': 'sum'}}
        self.assertEqual(format_text('Код ревью код кодер а+б', '', cfg), 'review code кодер sum')

    def test_modes(self):
        cfg = {'apps': {'kitty': 'literal', 'writer': 'prose', 'chat': 'chat'}, 'vocabulary': {'git': 'Git'}}
        self.assertEqual(format_text('git status', 'kitty', cfg), 'git status')
        self.assertEqual(format_text('думаю что можно но позже ', 'writer', cfg), 'Думаю, что можно, но позже. ')
        self.assertEqual(format_text('когда идём', 'writer', cfg), 'Когда идём?')
        self.assertEqual(format_text('Можно. ', 'chat', cfg), 'Можно ')
        self.assertEqual(format_text('Нет...', 'chat', cfg), 'Нет...')
        self.assertEqual(format_text('test --flag', '', {}), 'test --flag')
