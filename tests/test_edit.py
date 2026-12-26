import unittest
from unittest.mock import patch
import edit_selection as edit


class Editing(unittest.TestCase):
    def test_cleanup(self):
        self.assertEqual(edit.clean('Привет привет , друг!\nДа да'), 'Привет, друг!\nДа')

    @patch('edit_selection.http.client.HTTPConnection')
    def test_local_only(self, connect):
        response = connect.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"response":"result"}'
        self.assertEqual(edit.generate('text', 'local:1', 'Edit'), 'result')
        connect.assert_called_once_with('127.0.0.1', 11434, timeout=60)
        response.status = 302
        with self.assertRaises(ValueError):
            edit.generate('text', 'local:1', 'Edit')
        with self.assertRaises(ValueError):
            edit.generate('text', 'cloud:1', 'Edit')

    @patch('edit_selection.preview')
    @patch('edit_selection.generate', return_value='Hello')
    @patch('edit_selection.subprocess.check_output', return_value='Привет'.encode())
    @patch('sys.argv', ['edit_selection.py', '--model', 'test', '--translate', 'English'])
    def test_translation_preview(self, read, generate, preview):
        edit.main()
        self.assertIn('English', generate.call_args.args[2])
        preview.assert_called_once_with('Привет', 'Hello')
