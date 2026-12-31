"""A local HTTP endpoint for the offline health check."""
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass  # Keep test request details out of logs.

    def do_GET(self):
        self.send_response(200)
        self.end_headers()


server = HTTPServer(('127.0.0.1', 0), Handler)
with open(sys.argv[1], 'w', encoding='utf-8') as output:
    output.write(str(server.server_port))
server.serve_forever()
