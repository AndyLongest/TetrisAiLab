from __future__ import annotations

import argparse
import json
import mimetypes
import socket
import sys
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]


class ReplayHandler(SimpleHTTPRequestHandler):
    replay_path: Path

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, format: str, *args) -> None:
        return

    def do_GET(self) -> None:
        path = unquote(self.path.split("?", 1)[0])
        if path == "/api/replay":
            self._send_replay()
            return
        super().do_GET()

    def _send_replay(self) -> None:
        payload = self.replay_path.read_text(encoding="utf-8")
        json.loads(payload)
        data = payload.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def guess_type(self, path: str) -> str:
        guessed, _ = mimetypes.guess_type(path)
        if guessed:
            return guessed
        return super().guess_type(path)


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("replay", help="Path to replay JSON")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()

    replay_path = Path(args.replay).resolve()
    if not replay_path.exists():
        raise SystemExit(f"Replay not found: {replay_path}")

    ReplayHandler.replay_path = replay_path
    port = args.port or free_port()
    server = ThreadingHTTPServer(("127.0.0.1", port), ReplayHandler)
    url = f"http://127.0.0.1:{port}/visualizer/replay_theater.html?replay=server"
    print(f"Opening Replay Theater: {url}")
    print("Press Ctrl+C to stop the local replay server.")
    webbrowser.open_new(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nReplay server stopped.")
        server.server_close()


if __name__ == "__main__":
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    main()
