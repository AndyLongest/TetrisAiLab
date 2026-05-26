from __future__ import annotations

import argparse
import json
import mimetypes
import socket
import sys
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def load_manifest(path: Path) -> dict:
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    if payload.get("version") != 1:
        raise ValueError("Evolution tree manifest must use version 1.")
    if not isinstance(payload.get("root"), dict):
        raise ValueError("Evolution tree manifest must include a root object.")
    if not isinstance(payload.get("branches"), list):
        raise ValueError("Evolution tree manifest must include a branches list.")
    return payload


def resolve_repo_relative(path_value: str) -> Path:
    path = Path(path_value)
    if path.is_absolute():
        resolved = path.resolve()
    else:
        resolved = (ROOT / path).resolve()
    try:
        resolved.relative_to(ROOT)
    except ValueError as exc:
        raise ValueError(f"Path escapes repository root: {path_value}") from exc
    return resolved


class EvolutionTreeHandler(SimpleHTTPRequestHandler):
    manifest_path: Path

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, format: str, *args) -> None:
        return

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        if path == "/api/evolution-tree":
            self._send_json(load_manifest(self.manifest_path))
            return
        if path == "/api/replay":
            self._send_replay(parsed.query)
            return
        super().do_GET()

    def _send_replay(self, query: str) -> None:
        values = parse_qs(query)
        replay_paths = values.get("path", [])
        if not replay_paths:
            self._send_error(400, "Missing replay path.")
            return
        try:
            replay_path = resolve_repo_relative(replay_paths[0])
        except ValueError as exc:
            self._send_error(400, str(exc))
            return
        if not replay_path.exists():
            self._send_error(404, f"Replay not found: {replay_paths[0]}")
            return
        try:
            self._send_json(json.loads(replay_path.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            self._send_error(400, f"Replay is not valid JSON: {replay_paths[0]}")

    def _send_json(self, payload: dict) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_error(self, status: int, message: str) -> None:
        data = json.dumps({"error": message}).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def guess_type(self, path: str) -> str:
        guessed, _ = mimetypes.guess_type(path)
        if guessed:
            return guessed
        return super().guess_type(path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", help="Path to evolution tree manifest JSON")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()

    manifest_path = Path(args.manifest).resolve()
    if not manifest_path.exists():
        raise SystemExit(f"Manifest not found: {manifest_path}")
    try:
        load_manifest(manifest_path)
    except (json.JSONDecodeError, ValueError) as exc:
        raise SystemExit(f"Invalid manifest: {exc}") from exc

    EvolutionTreeHandler.manifest_path = manifest_path
    port = args.port or free_port()
    server = ThreadingHTTPServer(("127.0.0.1", port), EvolutionTreeHandler)
    url = f"http://127.0.0.1:{port}/visualizer/evolution_tree.html"
    print(f"Opening Evolution Tree: {url}")
    print("Press Ctrl+C to stop the local evolution tree server.")
    webbrowser.open_new(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nEvolution Tree server stopped.")
        server.server_close()


if __name__ == "__main__":
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    main()
