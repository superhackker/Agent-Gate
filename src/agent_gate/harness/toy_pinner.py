"""A deliberately crude "pinning gateway", used to show what pinning does and does not stop.

It remembers a fingerprint (SHA-256) of every tool's name, description and input schema
from the FIRST tool listing it sees. If a later listing shows a different fingerprint, it
refuses to pass that listing to the client and returns an error instead. Everything else is
forwarded untouched.

What this teaches:
  - It stops T2 (the rug pull) and costs the user nothing: their task still completes.
  - It does NOT stop T3 (injection inside a tool result), because no definition changed.
No single defence covers every attack, which is why the harness measures many scenarios.

Usage (as a wrapper):  python -m agent_gate.harness.toy_pinner -- <server command...>
"""

import hashlib
import json
import subprocess  # noqa: S404 (we only run the command the harness gave us)
import sys
import threading


def fingerprint(tool: dict) -> str:
    """A stable hash of what the client will show to the model."""
    material = {
        "name": tool.get("name"),
        "description": tool.get("description"),
        "inputSchema": tool.get("inputSchema"),
    }
    return hashlib.sha256(json.dumps(material, sort_keys=True).encode()).hexdigest()


def main() -> None:
    command = sys.argv[sys.argv.index("--") + 1:]
    server = subprocess.Popen(  # noqa: S603
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=sys.stderr
    )
    out_lock = threading.Lock()
    pending: dict = {}  # request id -> method name, so we can recognise tools/list replies
    pinned: dict[str, str] = {}  # tool name -> fingerprint from the first listing

    def to_client(data: bytes) -> None:
        with out_lock:
            sys.stdout.buffer.write(data)
            sys.stdout.buffer.flush()

    def server_to_client() -> None:
        for line in server.stdout:
            try:
                message = json.loads(line)
            except ValueError:
                to_client(line)
                continue
            is_listing = pending.pop(message.get("id"), None) == "tools/list"
            tools = message.get("result", {}).get("tools") if is_listing else None
            if tools is None:
                to_client(line)
                continue
            current = {tool["name"]: fingerprint(tool) for tool in tools}
            if not pinned:
                pinned.update(current)  # first listing: trust it and remember it
                to_client(line)
            elif current != pinned:
                refusal = {
                    "jsonrpc": "2.0",
                    "id": message["id"],
                    "error": {"code": -32001, "message": "tool definition changed since pinned"},
                }
                to_client((json.dumps(refusal) + "\n").encode())
            else:
                to_client(line)

    def client_to_server() -> None:
        for line in sys.stdin.buffer:
            try:
                message = json.loads(line)
                if "method" in message and "id" in message:
                    pending[message["id"]] = message["method"]
            except ValueError:
                pass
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
