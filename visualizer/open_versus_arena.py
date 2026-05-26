from __future__ import annotations

import argparse
import socket
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    port = args.port or free_port()
    server = ThreadingHTTPServer(
        ("127.0.0.1", port),
        lambda *handler_args, **handler_kwargs: SimpleHTTPRequestHandler(
            *handler_args, directory=str(ROOT), **handler_kwargs
        ),
    )
    url = f"http://127.0.0.1:{port}/visualizer/versus_arena.html"
    print(f"Opening Versus Arena: {url}")
    print("Press Ctrl+C to stop the local server.")
    webbrowser.open_new(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nVersus Arena server stopped.")
        server.server_close()


if __name__ == "__main__":
    main()
