"""A short-lived local Prometheus targets API for the offline scenario."""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass  # The fixture never logs URLs, which can contain credentials.

    def do_GET(self):
        pool = parse_qs(urlsplit(self.path).query).get('scrapePool', [''])[0]
        targets = [] if pool == 'empty' else [
            {'scrapeUrl': 'http://example.com/a', 'health': 'up', 'lastError': ''},
            {'scrapeUrl': 'http://example.com/b', 'health': 'down' if pool == 'down' else 'up',
             'lastError': 'failed http://user:fixture-secret@example.com/metrics?token=fixture-secret'},
        ]
        body = json.dumps({'status': 'success', 'data': {'activeTargets': targets}}).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(body)


server = HTTPServer(('127.0.0.1', 0), Handler)
server.timeout = 60
with open(sys.argv[1], 'w', encoding='utf-8') as output:
    output.write(str(server.server_port))
while server.handle_request() is None:
    pass
