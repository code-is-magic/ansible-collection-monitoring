"""Small local Grafana API fixture; writes its assigned port to a file."""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit


class Handler(BaseHTTPRequestHandler):
    accounts = []
    tokens = {}
    minted = 0
    token_names = {}
    reject = False
    reject_after_mint = False
    writable = False

    def log_message(self, format, *args):
        pass  # Fixture requests can contain credentials.

    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/state':
            return self.reply(200, {'accounts': self.accounts, 'minted': self.minted, 'tokens': len(self.tokens)})
        if path == '/api/serviceaccounts/search':
            return self.reply(200, {'serviceAccounts': self.accounts})
        if path.endswith('/tokens'):
            return self.reply(200, [{'id': key, 'name': self.token_names[key]} for key in self.tokens])
        if path == '/api/user':
            token = self.headers.get('Authorization', '').removeprefix('Bearer ')
            if token not in self.tokens.values() or self.reject:
                return self.reply(401, {})
            return self.reply(200, {'id': 1, 'login': 'sa-viewer'})
        if path == '/api/search':
            return self.reply(200, [{'title': 'Example'}])
        self.reply(404, {})

    def do_POST(self):
        path = urlsplit(self.path).path
        body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))) or b'{}')
        if path == '/shutdown':
            self.reply(200, {})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        if path == '/control':
            for key, value in body.items():
                setattr(Handler, key, value)
            return self.reply(200, {})
        if path == '/api/serviceaccounts':
            self.accounts.append({'id': 1, 'name': body['name'], 'role': body['role'], 'isDisabled': False})
            return self.reply(201, self.accounts[-1])
        if path.endswith('/tokens'):
            if body['name'] in self.token_names.values():
                return self.reply(409, {})
            Handler.minted += 1
            Handler.reject = self.reject_after_mint
            token = 'glsa_fixture_' + str(self.minted)
            self.tokens[str(self.minted)] = token
            self.token_names[str(self.minted)] = body['name']
            return self.reply(200, {'id': self.minted, 'key': token})
        if path == '/api/dashboards/db':
            return self.reply(200 if self.writable else 403, {})
        self.reply(404, {})

    def do_DELETE(self):
        token_id = self.path.rsplit('/', 1)[-1]
        self.tokens.pop(token_id, None)
        self.token_names.pop(token_id, None)
        self.reply(200, {})


server = HTTPServer(('127.0.0.1', 0), Handler)
with open(sys.argv[1], 'w', encoding='utf-8') as port_file:
    port_file.write(str(server.server_port))
server.serve_forever()
server.server_close()
