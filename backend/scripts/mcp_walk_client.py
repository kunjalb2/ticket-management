"""Quickstart walk driver (feature 017 T026): speak JSON-RPC to the MCP
server over stdio and print the responses. Usage:

    python scripts/mcp_walk_client.py <calls.jsonl>

Each line of the input file is sent as one JSON-RPC message, 1s apart.
"""

import json
import subprocess
import sys
import threading
import time


def reader(proc: subprocess.Popen) -> None:
    for raw in proc.stdout:
        line = raw.strip()
        if line:
            print("<<", line[:600])


def main() -> None:
    script = sys.argv[1]
    with open(script, encoding="utf-8") as f:
        messages = [line for line in f if line.strip()]
    proc = subprocess.Popen(
        [sys.executable, "-m", "mcp_server"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    t = threading.Thread(target=reader, args=(proc,), daemon=True)
    t.start()
    for message in messages:
        proc.stdin.write(message.strip() + "\n")
        proc.stdin.flush()
        time.sleep(1.5)
    time.sleep(1.5)
    proc.terminate()


if __name__ == "__main__":
    main()
