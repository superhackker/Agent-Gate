"""Transparent stdio pass-through that logs every MCP message.

Usage:  python wire_tap.py LOGFILE -- <server command...>

It sits between an MCP client (our stdin/stdout) and a real MCP server
(a subprocess) and copies newline-delimited JSON messages both ways,
writing each one to LOGFILE as "C->S <json>" or "S->C <json>".
This is the seed of the Phase 1 proxy: it changes nothing, it only watches.
"""
import subprocess
import sys
import threading


def pump(src, dst, log, label, lock):
    for line in src:
        with lock:
            log.write(f"{label} {line.decode('utf-8', 'replace').rstrip()}\n")
            log.flush()
        dst.write(line)
        dst.flush()
    try:
        dst.close()
    except OSError:
        pass


def main():
    logfile = sys.argv[1]
    cmd = sys.argv[sys.argv.index("--") + 1:]
    server = subprocess.Popen(
        cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=sys.stderr
    )
    lock = threading.Lock()
    with open(logfile, "w", encoding="utf-8") as log:
        up = threading.Thread(
            target=pump, args=(sys.stdin.buffer, server.stdin, log, "C->S", lock)
        )
        down = threading.Thread(
            target=pump, args=(server.stdout, sys.stdout.buffer, log, "S->C", lock)
        )
        up.start()
        down.start()
        down.join()
        up.join(timeout=1)
    server.wait()


if __name__ == "__main__":
    main()
