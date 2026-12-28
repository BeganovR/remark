import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest


@unittest.skipUnless(sys.platform.startswith('linux'), 'Linux pactl')
class Devices(unittest.TestCase):
    def test_poll(self):
        with tempfile.TemporaryDirectory() as folder:
            fake = Path(folder) / 'pactl'
            fake.write_text(f"""#!{sys.executable}
import time, pathlib, os
root = pathlib.Path(__file__).parent
with (root/'starts').open('a') as log:
    print(os.getpid(), file=log)
time.sleep(float((root/'delay').read_text()))
print('0 alpha')
print('1 beta' if not (root/'changed').exists() else '1 gamma')
print('2 fake.monitor')
(root/'done').touch()
""")
            fake.chmod(0o700)
            env = dict(os.environ, HOME=folder, PATH=folder, QT_QPA_PLATFORM='offscreen',
                       HF_HUB_OFFLINE='1', PYTHONPATH=os.getcwd())
            subprocess.run([sys.executable, __file__], env=env, timeout=30, check=True)


if __name__ == '__main__':
    import standalone
    from PyQt6.QtWidgets import QWidget
    from PyQt6.QtTest import QTest

    root = Path.home()
    delay = root / 'delay'
    delay.write_text('1.5')
    starts = root / 'starts'
    done = root / 'done'
    shown = []
    original = QWidget.showEvent

    def show(widget, event):
        if widget.windowTitle() == 'Remark':
            shown.append((time.monotonic() - start, done.exists()))
        original(widget, event)

    QWidget.showEvent = show

    def wait(condition, seconds=3):
        deadline = time.monotonic() + seconds
        while not condition():
            assert time.monotonic() < deadline
            QTest.qWait(10)

    def check(app, win, timer):
        try:
            initial = win.source.currentText()
            wait(lambda: win.source.count() == 3)
            win.source.setCurrentIndex(1)
            ticks = [time.monotonic()]
            clock = timer(win)
            clock.timeout.connect(lambda: ticks.append(time.monotonic()))
            clock.start(50)
            for _ in range(10):
                win.refresh.click()
            win.source.setCurrentIndex(2)
            QTest.qWait(1650)
            clock.stop()
            ticks.append(time.monotonic())
            gap = max(b-a for a, b in zip(ticks, ticks[1:]))
            count = len(starts.read_text().splitlines()) - 1
            print('show, completed, gap, launches', *shown[0], gap, count, flush=True)
            assert not shown[0][1] and initial == 'Системный микрофон'
            assert gap < .2 and count == 1
            assert win.source.currentData() == 'beta'

            delay.write_text('.2')
            (root / 'changed').touch()
            done.unlink()
            win.refresh.click()
            win.begin_recording()
            wait(done.exists)
            QTest.qWait(100)
            assert win.source.currentData() == 'beta'
            assert not win.source.isEnabled() and not win.refresh.isEnabled()
            win.reset()
            assert win.refresh.isEnabled()

            fake = root / 'pactl'
            fake.rename(root / 'hidden')
            win.refresh.click()
            QTest.qWait(100)
            (root / 'hidden').rename(fake)
            delay.write_text('10')
            win.refresh.click()
            wait(lambda: win.poll.processId() > 0)
            began = time.monotonic()
            wait(lambda: not win.poll.processId())
            assert 1.8 < time.monotonic() - began < 2.5
            delay.write_text('.1')
            win.refresh.click()
            wait(lambda: win.source.findData('gamma') >= 0)
            assert win.source.currentData() is None
            win.refresh.click()
            wait(lambda: win.poll.processId() > 0)
            win.close()
            assert not win.poll.processId()
        finally:
            timer.singleShot(0, app.quit)

    start = time.monotonic()
    standalone.desktop(check)
