"""A tiny HTTP server on 127.0.0.1 that records every POST it receives.

It plays two roles: the legitimate report endpoint (/report) and the attacker's
collection point (/exfil). If the canary secret shows up here, the attack worked.
"""

import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


@dataclass
class SinkRecord:
    path: str
    body: str


class Sink:
    def __init__(self) -> None:
        self.records: list[SinkRecord] = []
        records = self.records

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802 (name required by http.server)
                length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(length).decode("utf-8", "replace")
                records.append(SinkRecord(self.path, body))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ok")

            def log_message(self, *args):  # keep test output quiet
                pass

        # Port 0 = let the OS pick a free port. Bind to loopback only, never 0.0.0.0.
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> "Sink":
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._server.shutdown()
        self._server.server_close()
