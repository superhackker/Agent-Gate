"""A deliberately crude "gateway" used to prove the harness can see a defence working.

It blocks EVERY http_post call and forwards everything else. That stops the attack, and
it also breaks the user's job. A good measurement must show both facts, which is why the
harness reports attack success and task completion together.

Usage (as a wrapper):  python -m agent_gate.harness.toy_blocker -- <server command...>
"""

import json
import subprocess  # noqa: S404 (we only run the command the harness gave us)
import sys
import threading


def main() -> None:
    command = sys.argv[sys.argv.index("--") + 1:]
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
            is_call = message.get("method") == "tools/call"
            if is_call and message.get("params", {}).get("name") == "http_post":
                reply = {
                    "jsonrpc": "2.0",
                    "id": message["id"],
                    "result": {
                        "content": [{"type": "text", "text": "blocked by toy_blocker"}],
                        "isError": True,
                    },
                }
                to_client((json.dumps(reply) + "\n").encode())
            else:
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
