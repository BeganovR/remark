import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from cursor import tail


class Node:
    def __init__(self, *children, focused=False, selected=False):
        self.children = children
        self.focused = focused
        self.selected = selected
        self.requests = []
        self.get_text = Mock(return_value='x')

    def get_process_id(self):
        return 42

    def get_child_count(self):
        return len(self.children)

    def get_child_at_index(self, index):
        self.requests.append(index)
        return self.children[index]

    def get_state_set(self):
        return self

    def contains(self, state):
        return state == 'editable' or self.focused

    def get_role(self):
        return 'text'

    def get_n_selections(self):
        return int(self.selected)

    def get_caret_offset(self):
        return 3


class CursorTests(unittest.TestCase):
    def read(self, app):
        api = SimpleNamespace(init=Mock(), get_desktop=Mock(return_value=Node(app)),
                              StateType=SimpleNamespace(FOCUSED='focused', EDITABLE='editable'),
                              Role=SimpleNamespace(TEXT='text', ENTRY='entry', PARAGRAPH='paragraph'))
        gi = SimpleNamespace(require_version=Mock())
        with patch.dict(sys.modules, {'gi': gi, 'gi.repository': SimpleNamespace(Atspi=api)}):
            return tail(42)

    def test_requests(self):
        for focus in (79, 0, None):
            with self.subTest(focus=focus):
                app = Node(*(Node(focused=i == focus) for i in range(80)))
                result = self.read(app)
                print('focus', focus, 'requests', len(app.requests), 'result', repr(result))
                self.assertEqual(result, '' if focus is None else 'x')
                if focus is not None:
                    app.children[focus].get_text.assert_called_once_with(2, 3)
                self.assertEqual(app.requests, list(range(79, -1 if focus is None else focus - 1, -1)))

    def test_selection(self):
        field = Node(focused=True, selected=True)
        self.assertEqual(self.read(Node(field)), '')
        field.get_text.assert_not_called()

    def test_nested_limit(self):
        for step in (500, 501):
            with self.subTest(step=step):
                # App, six branches of 81 nodes each, then one partial branch and field.
                branches = [Node(*([None] * 80)) for _ in range(6)]
                partial = Node(*([None] * (step - 489)))
                field = Node(focused=True)
                app = Node(field, partial, *branches)
                self.assertEqual(self.read(app), 'x' if step == 500 else '')
                self.assertEqual(app.requests, list(range(7, -1 if step == 500 else 0, -1)))
