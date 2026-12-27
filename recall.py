"""Optional short-lived recall. No transcripts in files, arguments or notifications."""
from collections import deque
import argparse
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time


def endpoint():
    return str(Path(os.environ['XDG_RUNTIME_DIR']) / 'hyprwhspr' / 'remark-recall.sock')


class Recent:
    def __init__(self, limit=1, ttl=300):
        self.items = deque(maxlen=limit)
        self.ttl = ttl
        self.lock = threading.Lock()

    def add(self, text):
        with self.lock:
            self.items.appendleft((time.monotonic() + self.ttl, text))

    def get(self, index=0):
        with self.lock:
            while self.items and self.items[-1][0] <= time.monotonic():
                self.items.pop()
            return self.items[index][1] if 0 <= index < len(self.items) else None


    def clear(self):
        with self.lock:
            self.items.clear()


def history_size():
    try:
        return max(1, min(20, int(os.getenv('REMARK_HISTORY', '1'))))
    except ValueError:
        return 1


recent = Recent(limit=history_size())
started = threading.Lock()


def _copy_recent(index):
    text = recent.get(index)
    if not text:
        return b'empty'
    subprocess.run(['wl-copy'], input=text.encode(), check=True, timeout=3)
    return b'ok'


def serve(server):
    server.settimeout(1)
    while True:
        recent.get()
        try:
            client, _ = server.accept()
        except socket.timeout:
            continue
        except OSError:
            break
        with client:
            client.settimeout(1)
            try:
                command = client.makefile('rb').readline(32).strip()
                if command == b'clear':
                    recent.clear()
                    client.sendall(b'ok')
                    continue
                if not command.isdigit():
                    continue
                client.sendall(_copy_recent(int(command) - 1))
            except (OSError, subprocess.SubprocessError):
                continue


def remember(text):
    if os.getenv('REMARK_RECALL') != '1':
        return
    if started.acquire(blocking=False):
        try:
            server = socket.socket(socket.AF_UNIX)
            path = Path(endpoint())
            path.unlink(missing_ok=True)
            server.bind(str(path))
            path.chmod(0o600)
            server.listen(2)
            threading.Thread(target=serve, args=(server,), daemon=True).start()
        except OSError:
            started.release()
            return
    recent.add(text)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Copy a recent result, newest first')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--copy', type=int, default=1, choices=range(1, 21))
    group.add_argument('--clear', action='store_true')
    args = parser.parse_args()
    try:
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(5)
            client.connect(endpoint())
            client.sendall(b'clear\n' if args.clear else f'{args.copy}\n'.encode())
            if client.recv(16) != b'ok':
                sys.exit('No recent result')
    except OSError:
        sys.exit('Recall unavailable')
