"""HTTP routes for the golf swing analyzer."""

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlsplit


class RequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if urlsplit(self.path).path == "/health":
            status = HTTPStatus.OK
            payload = {"status": "ok"}
        else:
            status = HTTPStatus.NOT_FOUND
            payload = {"error": "not found"}

        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
