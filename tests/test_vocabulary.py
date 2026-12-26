import unittest
from pathlib import Path
from unittest.mock import patch
import vocabulary as vocab


class Vocabulary(unittest.TestCase):
    def test_conflict(self):
        self.assertEqual(vocab.merge({'a':'A'}, {'b':'B'}), {'a':'A','b':'B'})
        for invalid in [{'A':'B'}, {'a':'x\n'}, {'apps':{}}]:
            with self.assertRaises(ValueError):
                vocab.merge({'a':'A'}, invalid)

    def test_transfer(self):
        def inspect(command, check, timeout):
            self.assertEqual(timeout, 30)
            self.assertEqual(command[:2], ['cdms','cp'])
            self.assertEqual(vocab.load(Path(command[2])), {'term':'replacement'})
            self.assertEqual(command[3], 'peer:remark-vocabulary.json')
        with patch.object(vocab.subprocess, 'run', side_effect=inspect):
            vocab.send({'term':'replacement'}, 'peer')
            with self.assertRaises(ValueError):
                vocab.send({}, '--option')

class Correction(unittest.TestCase):
    def test_confirm_single_change(self):
        from vocabulary import suggest
        self.assertEqual(suggest('Делаю пул реквест.', 'Делаю pull request.'), {'пул реквест':'pull request'})
        for a,b in [('1','2'), ('начало','начало конец'), ('a b c','d b e')]:
            self.assertFalse(suggest(a,b))
