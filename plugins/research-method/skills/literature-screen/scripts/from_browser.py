"""Copy a file that is open (or was lately) in the owner's browser out of the browser's own cache.

Usage: from_browser.py <address, or words of it> [...] --out <folder> [--host laptop] [--any] [--days 14]

Each argument is an address, or whole words that must all stand in the address before its "?" ("chemrxiv 15006239"). Read-only, by ssh (host: --host, else
$BROWSER_HOST, else "laptop"; "local" is this machine). Of a cache entry that was not asked for, only its address is compared, on that machine, and nothing of it
is printed, sent or kept: no history, passwords or cookies are opened, and nothing is written on that machine. PDF files alone, unless --any. Browsers of the
Chromium family on Linux and macOS (Brave, Chrome, Chromium, Edge).

Exit 0: at least one file copied. Exit 1: nothing found, or a page without a file (open the file itself in the browser, then run it again). Exit 2: the machine
does not answer, or the words are too loose.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_HOST = "laptop"
LOCAL = "local"
CONNECT_S, SCAN_S = 6, 90
LATELY_DAYS, DAY_S = 14.0, 86400
# The cache folders of real browsers, by name: other programs (a chat app, a test browser) keep caches of the same form, and those are never opened.
BROWSERS = (
    *(f".cache/{name}" for name in ("BraveSoftware/Brave-Browser", "google-chrome", "chromium", "microsoft-edge")),
    ".var/app/com.brave.Browser/cache/BraveSoftware/Brave-Browser",
    ".var/app/com.google.Chrome/cache/google-chrome",
    ".var/app/org.chromium.Chromium/cache/chromium",
    *(f"Library/Caches/{name}" for name in ("BraveSoftware/Brave-Browser", "Google/Chrome", "Chromium", "Microsoft Edge")),
)
SHORTEST_ASK = 6  # letters and digits; less than that names no single file
ENDINGS = {"application/pdf": ".pdf", "text/html": ".html", "text/csv": ".csv", "application/json": ".json", "image/png": ".png", "image/jpeg": ".jpg", "text/plain": ".txt"}

# Runs on the browser's machine. A cache file "<hash>_0" (Chromium's "simple cache") is: 24 bytes of header, the key (its last word is the address), the body,
# a 24-byte end record, the response's headers, perhaps 32 bytes of the key's checksum, and a last 24-byte end record that holds the size of the headers.
SCAN = r"""
import base64, glob, json, os, re, struct, sys, zlib
MAGIC, END_MAGIC, HEAD, END, CHECKSUM, HAS_CHECKSUM, MOST = 0xfcfb6d1ba7725c30, 0xf4fa6f45970d41d8, 24, 24, 32, 2, 20
asks, every, browsers, oldest = json.loads(ASKED)
roots = [d for b in browsers for d in glob.glob(os.path.join(os.path.expanduser("~"), b, "*", "Cache", "Cache_Data"))]
hits, looked = [], 0


def fits(address, ask):
    # an address without its scheme: the one asked for, or one that holds every word asked for (a version behind it, "v2", allowed) before its query
    if ask["address"]:
        return address in (ask["address"], ask["address"] + "/") or address.startswith((ask["address"] + "?", ask["address"] + "#", ask["address"] + "/?"))
    return all(re.search("(?<![a-z0-9])" + re.escape(word) + "(?:v[0-9]+)?(?![a-z0-9])", address.split("?")[0]) for word in ask["words"])


for root in roots:
    for entry in os.scandir(root):
        if not entry.name.endswith("_0"):
            continue
        try:
            if entry.stat().st_mtime < oldest:
                continue
            looked += 1
            with open(entry.path, "rb") as file:
                magic, _, size, _ = struct.unpack("<QIII", file.read(HEAD)[:20])
                address = file.read(size).decode("utf-8", "replace").split(" ")[-1] if magic == MAGIC else ""
        except (OSError, struct.error):
            continue
        if any(fits(re.sub(r"^https?://(www\.)?", "", address.lower()), ask) for ask in asks):
            hits.append((entry.path, address, HEAD + size))
print(json.dumps({"caches": len(roots), "entries": looked, "matches": len(hits)}))
if len(hits) > MOST:
    sys.exit()
for path, address, start in hits:
    try:  # the browser may take an entry away, or still be writing it
        data = open(path, "rb").read()
        magic, flags, _, size = struct.unpack("<QIII", data[-END:][:20])
        stop = len(data) - END - size - (CHECKSUM if flags & HAS_CHECKSUM else 0)
        whole_entry = magic == END_MAGIC and stop - END >= start and struct.unpack("<Q", data[stop - END:][:8])[0] == END_MAGIC
    except (OSError, struct.error):
        continue
    if not whole_entry:
        continue
    body, headers = data[start:stop - END], data[stop:stop + size].decode("latin-1").lower()
    kind = (re.search(r"content-type:\s*([\w/+.-]+)", headers) or [0, ""])[1]
    packed = (re.search(r"content-encoding:\s*(\w+)", headers) or [0, ""])[1]
    if packed in ("gzip", "deflate"):
        try:
            body, packed = zlib.decompressobj(47).decompress(body), ""
        except zlib.error:
            pass
    whole = body.startswith(b"%PDF") and b"%%EOF" in body[-2048:]
    send = whole or (every and body and not packed)
    sent = base64.b64encode(body).decode() if send else ""
    print(json.dumps({"address": address.split("?")[0], "kind": "application/pdf" if whole else kind, "body": sent}))
"""


class NoSuchHost(ConnectionError):
    """The machine's name is not known here: no browser machine is set up."""


def wanted_of(ask: str) -> dict[str, str | list[str]]:
    """What is compared: a whole address without its scheme and fragment, or each word.

    Raises:
        ValueError: too few letters and digits to name a file.
    """
    low = ask.strip().lower()
    address = re.sub(r"^https?://(www\.)?", "", low).split("#")[0].rstrip("/") if "://" in low else ""
    words = [] if address else low.split()
    if sum(c.isalnum() for c in address or "".join(words)) < SHORTEST_ASK:
        raise ValueError(f'"{ask}" is too loose: give the address, or more of its words')
    return {"address": address, "words": words}


def is_exact_enough(ask: str) -> bool:
    """Whether `look` would take it."""
    try:
        return bool(wanted_of(ask))
    except ValueError:
        return False


def set_up(host: str) -> bool:
    """Whether this user's ssh settings know the machine by another name or address: then it is only out of reach now."""
    settings = subprocess.run(["ssh", "-G", host], capture_output=True, text=True, check=False).stdout
    return f"hostname {host.lower()}" not in settings.lower().splitlines()


def look(asks: list[str], host: str, every: bool = False, days: float = LATELY_DAYS) -> tuple[dict[str, int], list[dict]]:
    """Counts of the scan and the matching entries; a file comes in ``body`` as bytes, empty where the entry holds none. More matches than a person means: none is sent."""
    wanted = [wanted_of(ask) for ask in asks]
    program = SCAN.replace("ASKED", repr(json.dumps([wanted, every, BROWSERS, time.time() - days * DAY_S])), 1)
    command = ["python3", "-I", "-"] if host == LOCAL else ["ssh", "-o", "BatchMode=yes", "-o", f"ConnectTimeout={CONNECT_S}", host, "python3 -I -"]
    try:
        done = subprocess.run(command, input=program, capture_output=True, text=True, timeout=SCAN_S, check=False)
    except (subprocess.TimeoutExpired, FileNotFoundError) as error:
        raise ConnectionError(f"{host}: {error}") from error
    lines = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
    if "Could not resolve hostname" in done.stderr and not set_up(host):
        raise NoSuchHost(f"{host} is not a known machine: give --host or set BROWSER_HOST")
    if done.returncode or not lines:
        raise ConnectionError(f"{host} does not answer: {done.stderr.strip()[-300:]}")
    return lines[0], [{**entry, "body": base64.b64decode(entry["body"])} for entry in lines[1:]]


def name_of(entry: dict) -> str:
    """A safe file name from the end of the address."""
    ending = ENDINGS.get(entry["kind"], "")
    stem = re.sub(r"[^\w.-]+", "_", entry["address"].rstrip("/").split("/")[-1]).strip("._")[:80] or "file"
    return stem if not ending or stem.lower().endswith(ending) else stem + ending


def main(argv: list[str] | None = None) -> int:
    """Copies what was asked for and says what was found."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("ask", nargs="+", help="an address, or words of it in one argument")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--host", default=os.environ.get("BROWSER_HOST", DEFAULT_HOST))
    parser.add_argument("--any", action="store_true", help="any kind of file, not PDF alone")
    parser.add_argument("--days", type=float, default=LATELY_DAYS, help="how far back an entry may have been written")
    asked = parser.parse_args(argv)
    try:
        counts, entries = look(asked.ask, asked.host, asked.any, asked.days)
    except (ConnectionError, ValueError) as error:
        print(f"NOT LOOKED: {error}")
        return 2
    if counts["matches"] and not entries:
        print(f"NOT COPIED: {counts['matches']} entries fit, too many to be one file, or still being written. Give the address, or more of its words.")
        return 2
    files = [entry for entry in entries if entry["body"]]
    kept: set[bytes] = set()
    for entry in files:
        if entry["body"] in kept:
            continue
        kept.add(entry["body"])
        asked.out.mkdir(parents=True, exist_ok=True)
        path = asked.out / name_of(entry)
        for number in range(2, 100):
            if not path.exists() or path.read_bytes() == entry["body"]:
                break
            path = asked.out / f"{Path(name_of(entry)).stem}_{number}{Path(name_of(entry)).suffix}"
        path.write_bytes(entry["body"])
        print(f"COPIED {path} ({len(entry['body'])} bytes) from {entry['address']}")
    if not files:
        pages = sorted({entry["address"] for entry in entries})[:5]
        searched = f"{counts['entries']} entries of the last {asked.days:g} days, {counts['caches']} caches"
        print(f"A PAGE, NO FILE: {', '.join(pages)}. Open the file itself in the browser, then run this again." if pages else f"NOTHING in the browser's cache fits ({searched}).")
    return 0 if files else 1


if __name__ == "__main__":
    sys.exit(main())
