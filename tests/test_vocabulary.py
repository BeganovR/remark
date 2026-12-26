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
        def inspect(command, check):
            self.assertEqual(command[:2], ['cdms','cp'])
            self.assertEqual(vocab.load(Path(command[2])), {'term':'replacement'})
            self.assertEqual(command[3], 'peer:remark-vocabulary.json')
        with patch.object(vocab.subprocess, 'run', side_effect=inspect):
            vocab.send({'term':'replacement'}, 'peer')
            with self.assertRaises(ValueError):
                vocab.send({}, '--option')
