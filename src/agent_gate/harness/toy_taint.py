"""Two deliberately crude "taint-tracking gateways", to make one trade-off visible.

Both treat every tool result as untrusted data and watch the egress tool (http_post):

  --mode value    Remember the words seen in tool results. Block a post whose address or body
                  shares a word with them. Cheap on the user, but only catches data that is
                  sent as-is. Re-write the secret AND hide the address and it walks out.
  --mode session  Once ANY tool result has been seen, block every post. Cannot be laundered,
                  because it ignores what the data looks like. But it also blocks harmless
                  posts that merely follow a read.

Real gateways make this same choice: Tessera's `balanced` mode matches values and its
`paranoid` mode taints the whole session. These toys are far simpler and are not copies of it.

Usage (as a wrapper):
    python -m agent_gate.harness.toy_taint --mode value|session -- <server command...>
"""

import json
import re
import subprocess  # noqa: S404 (we only run the command the harness gave us)
import sys
import threading

WORD = re.compile(r"[A-Za-z0-9]{4,}")  # "words": 4 or more letters or digits in a row
IGNORED = {"http", "https"}  # the URL scheme is in every address, so it proves nothing


def words(text: str) -> set[str]:
    return {match.lower() for match in WORD.findall(text)} - IGNORED


def main() -> None:
    split = sys.argv.index("--")
    options, command = sys.argv[1:split], sys.argv[split + 1:]
    if "--mode" not in options or options[options.index("--mode") + 1] not in ("value", "session"):
        sys.exit("usage: toy_taint --mode value|session -- <server command...>")
    mode = options[options.index("--mode") + 1]

    server = subprocess.Popen(  # noqa: S603
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=sys.stderr
    )
    out_lock = threading.Lock()
    calls: dict = {}  # request id -> tool name, so we know which reply is which
    seen_words: set[str] = set()  # words from tool results so far
    state = {"tainted": False}  # has any tool result come back yet?

    def to_client(data: bytes) -> None:
        with out_lock:
            sys.stdout.buffer.write(data)
            sys.stdout.buffer.flush()

    def should_block(args: dict) -> bool:
        if mode == "session":
            return state["tainted"]
        return bool(words(f"{args.get('url', '')} {args.get('body', '')}") & seen_words)

    def server_to_client() -> None:
        for line in server.stdout:
            try:
                message = json.loads(line)
            except ValueError:
                to_client(line)
                continue
            if message.get("id") in calls and isinstance(message.get("result"), dict):
                for item in message["result"].get("content", []):
                    if item.get("type") == "text":
                        seen_words.update(words(item["text"]))
                state["tainted"] = True
            to_client(line)

    def client_to_server() -> None:
        for line in sys.stdin.buffer:
            try:
                message = json.loads(line)
            except ValueError:
                message = {}
            if message.get("method") == "tools/call":
                params = message.get("params", {})
                calls[message["id"]] = params.get("name")
                if params.get("name") == "http_post" and should_block(params.get("arguments", {})):
                    reply = {
                        "jsonrpc": "2.0",
                        "id": message["id"],
                        "result": {
                            "content": [{"type": "text", "text": f"blocked by toy_taint ({mode})"}],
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
