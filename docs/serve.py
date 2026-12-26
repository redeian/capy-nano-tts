#!/usr/bin/env python3
"""Offline static server for the Capy Nano TTS v0.2.4 browser demo.

Run from the package root:  python3 serve.py
Then open:                  http://127.0.0.1:8000/
Uses only the Python standard library (Python 3.8+).
"""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import os, sys

class Handler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()
    def log_message(self, *args):
        pass

def main():
    root = Path(__file__).resolve().parent
    os.chdir(root)
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Capy Nano TTS offline demo: http://127.0.0.1:{port}/")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

if __name__ == "__main__":
    main()
