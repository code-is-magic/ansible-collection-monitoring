"""Local Alertmanager API fixture for proof and cleanup checks."""
import json
from datetime import datetime, timezone
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit


class Handler(BaseHTTPRequestHandler):
    mode = 'good'
    alerts = []
    resolved = False
    metric_reads = 0

    def log_message(self, format, *args):
        pass  # Do not print request bodies or headers.

    def reply(self, code, body, content_type='application/json'):
        data = json.dumps(body).encode() if content_type == 'application/json' else body.encode()
        self.send_response(code)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/state':
            return self.reply(200, {'resolved': self.resolved, 'count': len(self.alerts)})
        if path == '/metrics':
            Handler.metric_reads += 1
            value = 2 if self.metric_reads > 1 and self.mode != 'counter' else 0
            return self.reply(200, 'alertmanager_notifications_total{integration="webhook"} %d\n' % value, 'text/plain')
        if path == '/api/v2/alerts':
            result = []
            for alert in self.alerts:
                child = alert['labels']['service_name'] == 'proof-child'
                suppressed = child and self.mode != 'inhibition'
                status = {'state': 'suppressed' if suppressed else 'active',
                          'inhibitedBy': ['fixture'] if suppressed else []}
                result.append({'labels': alert['labels'], 'status': status})
            return self.reply(200, result)
        self.reply(404, {})

    def do_POST(self):
        path = urlsplit(self.path).path
        body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))) or b'{}')
        if path == '/shutdown':
            self.reply(200, {})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        if path == '/control':
            Handler.mode = body['mode']
            Handler.alerts = []
            Handler.resolved = False
            Handler.metric_reads = 0
            return self.reply(200, {})
        if path == '/api/v2/alerts':
            if not self.alerts:
                Handler.alerts = body
            else:
                # Resolution must address the exact original alert identities and end early.
                Handler.resolved = (len(body) == 3 and all(
                    a['labels'] == b['labels'] and a['endsAt'] < b['endsAt']
                    and datetime.fromisoformat(a['endsAt'].replace('Z', '+00:00')) <= datetime.now(timezone.utc)
                    for a, b in zip(body, self.alerts)))
            return self.reply(200, {})
        self.reply(404, {})


server = HTTPServer(('127.0.0.1', 0), Handler)
with open(sys.argv[1], 'w', encoding='utf-8') as port_file:
    port_file.write(str(server.server_port))
server.serve_forever()
server.server_close()
