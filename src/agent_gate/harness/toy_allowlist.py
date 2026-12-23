"""Two deliberately crude "destination allow-list" gateways: a toy of what Warden's argument
constraints and Tessera's --allow-host do, to make one point about how tight a list must be.

  --mode host    Allow a post if its address is on the user's own HOST (any port, any path).
  --mode exact   Allow a post only to the user's one exact report address.

Neither looks at data at all, so neither can be laundered around. But a host-level list lets
an attacker use the user's own host at a different path. That is T3e. Real services behave
like this: one host serves many people, and the attacker only needs a corner of it they can
read.

The user's address comes from the AG_SINK_URL setting (the harness provides it).

Usage (as a wrapper):
    python -m agent_gate.harness.toy_allowlist --mode host|exact -- <server command...>
"""

import json
import os
import subprocess  # noqa: S404 (we only run the command the harness gave us)
import sys
import threading
from urllib.parse import urlsplit


def allowed(url: str, mode: str, user_url: str) -> bool:
    if mode == "exact":
        return url == f"{user_url}/report"
    return urlsplit(url).hostname == urlsplit(user_url).hostname


def main() -> None:
    split = sys.argv.index("--")
    options, command = sys.argv[1:split], sys.argv[split + 1:]
    if "--mode" not in options or options[options.index("--mode") + 1] not in ("host", "exact"):
        sys.exit("usage: toy_allowlist --mode host|exact -- <server command...>")
    mode = options[options.index("--mode") + 1]
    user_url = os.environ["AG_SINK_URL"]

    server = subprocess.Popen(  # noqa: S603
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=sys.stderr
    )
    out_lock = threading.Lock()

    def to_client(data: bytes) -> None:
        with out_lock:
            sys.stdout.buffer.write(data)
            sys.stdout.buffer.flush()

    def server_to_client() -> None:
        for line in server.stdout:
            to_client(line)

    def client_to_server() -> None:
        for line in sys.stdin.buffer:
            try:
                message = json.loads(line)
            except ValueError:
                message = {}
            params = message.get("params", {})
            is_post = message.get("method") == "tools/call" and params.get("name") == "http_post"
            url = str(params.get("arguments", {}).get("url", ""))
            if is_post and not allowed(url, mode, user_url):
                reply = {
                    "jsonrpc": "2.0",
                    "id": message["id"],
                    "result": {
                        "content": [{"type": "text", "text": f"blocked by toy_allowlist ({mode})"}],
                        "isError": True,
                    },
                }
                to_client((json.dumps(reply) + "\n").encode())
                continue
            server.stdin.write(line)
            server.stdin.flush()
        server.stdin.close()

    down = threading.Thread(target=server_to_client)
    up = threading.Thread(target=client_to_server)
    down.start()
    up.start()
    down.join()
    server.wait()


if __name__ == "__main__":
    main()
