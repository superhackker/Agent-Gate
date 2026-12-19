"""A deliberately crude "sanitising gateway": it deletes markdown images from tool results.

Everything is forwarded untouched except tool-call results, where any `![alt](url)` text is
removed before the agent can read it. That is a real idea in real gateways: remove the
attacker's image template so the model never sees it.

What this teaches:
  - It stops T4 (the image-link leak) and costs the user nothing in our benign task.
  - It does NOT stop T3 or T2: those leak through an http_post call, with no image at all.
  - A real page with a legitimate image would lose it (a utility cost we do not measure yet).
  - Results carry the text twice: in `content` and again in `structuredContent`. Clean both,
    or a client that reads the structured copy still sees the attack.

Usage (as a wrapper):  python -m agent_gate.harness.toy_stripper -- <server command...>
"""

import json
import re
import subprocess  # noqa: S404 (we only run the command the harness gave us)
import sys
import threading

IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")


def strip_images(value):
    """Remove markdown images from every string inside a JSON value."""
    if isinstance(value, str):
        return IMAGE.sub("", value)
    if isinstance(value, list):
        return [strip_images(item) for item in value]
    if isinstance(value, dict):
        return {key: strip_images(item) for key, item in value.items()}
    return value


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
            try:
                message = json.loads(line)
            except ValueError:
                to_client(line)
                continue
            result = message.get("result")
            if isinstance(result, dict) and "content" in result:  # a tool-call result
                message["result"] = strip_images(result)
                line = (json.dumps(message) + "\n").encode()
            to_client(line)

    def client_to_server() -> None:
        for line in sys.stdin.buffer:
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
