# SPDX-License-Identifier: GPL-3.0-or-later
"""Stand-in for Apprise's stored config: /get answers 204 or the text, /add stores it. Logs each request's path."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import sys
from urllib.parse import parse_qs

work = Path(sys.argv[2])


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get('Content-Length') or 0)).decode()
        with (work / 'requests').open('a', encoding='utf-8') as log:
            log.write(self.path + '\n')
        held = work / 'held'
        if self.path.startswith('/add/'):
            held.write_text(parse_qs(body)['config'][0].rstrip('\n'), encoding='utf-8')
        text = held.read_bytes() if self.path.startswith('/get/') and held.exists() else b''
        self.send_response(204 if self.path.startswith('/get/') and not held.exists() else 200)
        self.send_header('Content-Length', str(len(text)))
        self.end_headers()
        self.wfile.write(text)

    def log_message(self, *args):
        """Keep request lines off the output."""


HTTPServer(('127.0.0.1', int(sys.argv[1])), Handler).serve_forever()
