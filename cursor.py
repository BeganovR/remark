"""Read only the single preceding character from a focused editor."""
import sys


def _children(item):
    for index in reversed(range(min(80, item.get_child_count()))):
        yield item.get_child_at_index(index)


def tail(pid):
    import gi
    gi.require_version('Atspi', '2.0')
    from gi.repository import Atspi as A
    A.init()
    root = A.get_desktop(0)
    stack = [root.get_child_at_index(i) for i in range(root.get_child_count())]
    stack = [app for app in stack if app and app.get_process_id() == pid]
    stack = [reversed(stack)]
    remaining = 500
    while stack and remaining:
        try:
            item = next(stack[-1])
        except StopIteration:
            stack.pop()
            continue
        remaining -= 1
        if not item:
            continue
        state = item.get_state_set()
        if state.contains(A.StateType.FOCUSED):
            if (item.get_role() not in (A.Role.TEXT, A.Role.ENTRY, A.Role.PARAGRAPH)
                    or not state.contains(A.StateType.EDITABLE) or item.get_n_selections()):
                return ''
            pos = item.get_caret_offset()
            return item.get_text(pos-1, pos) if pos > 0 else ''
        stack.append(_children(item))
    return ''


if __name__ == '__main__':
    sys.stdout.write(tail(int(sys.argv[1])))
