import unittest
from formatting import format_text


class Format(unittest.TestCase):
    def test_comma_before_no_after_latin_letters(self):
        prose = {'apps': {'writer': 'prose'}}
        for word in ('build', 'API'):
            expected = f'Проверил {word}, но тесты упали.'
            for comma in ('', ','):
                raw = f'Проверил {word}{comma} но тесты упали'
                with self.subTest(raw=raw):
                    self.assertEqual(format_text(raw, 'writer', prose), expected)
                for mode in ('literal', 'chat'):
                    self.assertEqual(format_text(raw, 'writer', {'apps': {'writer': mode}}), raw)
        raw = 'Проверил build НО тесты упали'
        self.assertEqual(format_text(raw, 'writer', prose), raw + '.')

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

    def test_commands(self):
        cfg = {'commands': True, 'corrections': True, 'apps': {'term': 'literal'}}
        raw = 'Встреча в пятницу, ой, в четверг ремарк новый абзац ремарк с большой буквы спасибо'
        self.assertEqual(format_text(raw, '', cfg), 'Встреча в четверг\n\nСпасибо')
        for app, opts in [('term',cfg), ('',{})]:
            self.assertEqual(format_text(raw, app, opts), raw)
        raw = 'Оставить. Убрать. Ремарк, удали последнее предложение. Дальше'
        self.assertEqual(format_text(raw, '', cfg), 'Оставить. Дальше')
        self.assertEqual(format_text('ой как хорошо', '', cfg), 'ой как хорошо')

    def test_technical(self):
        cfg = {'technical': True}
        self.assertEqual(format_text('запусти гид и проверь статус', '', cfg), 'запусти Git и проверь статус')
        self.assertEqual(format_text('статус пулреквест', '', cfg), 'статус pull request')
        self.assertEqual(format_text('пул реквестов', '', cfg), 'пул реквестов')
        self.assertEqual(format_text('пулреквест', '', {}), 'пулреквест')
        for original in ('Гид покажет путь', 'запусти гид по городу', 'запусти гид и послушай'):
            self.assertEqual(format_text(original, '', cfg), original)

    def test_context(self):
        from formatting import join_context, field_tail
        self.assertEqual(join_context('привет', '.'), ' Привет')
        self.assertEqual(join_context('да', 'а'), ' да')
        self.assertEqual(join_context('да', ' '), 'да')
        self.assertEqual(join_context('да', '('), 'да')
        self.assertEqual(join_context('да', '\n'), 'Да')
        self.assertEqual(field_tail({'class':'kitty'}, ['writer']), '')
