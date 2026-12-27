"""Read verified German Wikimedia exports in bounded HTTP ranges. No raw dump cache."""

import argparse
import bz2
import concurrent.futures as cf
import gzip
import hashlib
import json
import os
import re
import time
from http.client import IncompleteRead
from pathlib import Path
from urllib.request import Request, urlopen

from index import categories, compact, redirect, xml_pages
from provision import MIB, catalog

# Cache articles likely to be relevant for an early pilot. The exact pass uses
# the discovered category graph, never this heuristic.
CANDIDATE = re.compile(
    r"<math\b|\[\[Kategorie:[^\]\n]*(?:mathemat|geometr|algebra|analysis|topolog|zahlentheor|stochastik|statistik|logik|kombinatorik|mengenlehre|graphentheor|wahrscheinlichkeit|funktionalanalys|arithmetik|trigonometr|differentialgleich|kategorientheor|vektorraum|gruppentheor|maßtheor|kryptograph|numerik)",
    re.I,
)


def block(url, start, end, size):
    for attempt in range(6):
        try:
            headers = {
                "User-Agent": "CodeCompass/1.0 (https://github.com/ananta888/codecompass)",
                "Range": f"bytes={start}-{end}",
                "Accept-Encoding": "identity",
            }
            with urlopen(Request(url, headers=headers), timeout=100) as r:
                if r.status != 206 or r.headers.get("Content-Range") != f"bytes {start}-{end}/{size}":
                    raise ValueError("Unexpected HTTP range")
                raw = r.read(end - start + 2)
                if len(raw) != end - start + 1:
                    raise ValueError("Short download")
                return raw
        except (OSError, ValueError, IncompleteRead) as err:
            if attempt == 5 or getattr(err, "code", 0) in (401, 403, 404):
                raise
            time.sleep(min(90, max(2**attempt, int(getattr(err, "headers", {}).get("Retry-After", "0") or 0))))


class Stream:
    def __init__(self, url, size, digest, chunk=32 * MIB):
        self.url, self.size, self.digest, self.chunk = url, size, digest, chunk
        self.pos = 0
        self.sha = hashlib.sha256()
        self.pending = None
        self.pool = cf.ThreadPoolExecutor(1)
        self.data = memoryview(b"")

    def schedule(self):
        if self.pos < self.size:
            self.pending = self.pool.submit(
                block, self.url, self.pos, min(self.size, self.pos + self.chunk) - 1, self.size
            )

    def read(self, n):
        if not self.data:
            if self.pos == self.size:
                if self.sha.hexdigest() != self.digest:
                    raise ValueError("SHA256 mismatch")
                return b""
            if self.pending is None:
                self.schedule()
            self.data = memoryview(self.pending.result())
            self.sha.update(self.data)
            self.pos += len(self.data)
            self.schedule()
            print(self.url.rsplit("/", 1)[-1], self.pos, "/", self.size, flush=True)
        part, self.data = self.data[:n], self.data[n:]
        return part.tobytes()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.pool.shutdown(cancel_futures=True)


def extract(job):
    url, size, digest, root, chosen = job
    name = url.rsplit("/", 1)[-1]
    out = root / (name + ".jsonl.gz")
    stamp = root / (name + ".verified.json")
    if stamp.exists() and out.exists():
        info = json.loads(stamp.read_text())
        with out.open("rb") as f:
            if info["input"] == digest and hashlib.file_digest(f, "sha256").hexdigest() == info["output"]:
                return info
    part = out.with_suffix(".partial")
    counts = dict(read=0, articles=0, categories=0, redirects=0)
    with (
        Stream(url, size, digest) as src,
        bz2.BZ2File(src, "rb") as xml,
        gzip.open(part, "wt", compresslevel=2, encoding="utf-8") as f,
    ):
        for page in xml_pages(xml):
            counts["read"] += 1
            if page["ns"] == "14":
                if chosen is not None:
                    continue
                page["categories"] = categories(page)
                page.pop("text")
                counts["categories"] += 1
            elif dest := redirect(page):
                if chosen is not None:
                    continue
                page["redirect"] = dest
                page.pop("text")
                counts["redirects"] += 1
            else:
                if chosen is None:
                    if not CANDIDATE.search(page["text"]):
                        continue
                elif chosen.isdisjoint(categories(page)):
                    continue
                counts["articles"] += 1
            f.write(compact(page) + "\n")
        if src.pos != size or src.sha.hexdigest() != digest:
            raise ValueError("Missing bytes or SHA256 mismatch")
    with part.open("rb") as f:
        info = dict(input=digest, output=hashlib.file_digest(f, "sha256").hexdigest(), **counts)
    os.replace(part, out)
    stamp.write_text(compact(info))
    return info


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("--snapshot")
    p.add_argument("--workers", type=int, choices=range(1, 5), default=2)
    a = p.parse_args()
    date, folder, files = catalog(a.snapshot)
    root = a.work / date / "discovery"
    root.mkdir(exist_ok=True, parents=True)
    (root / "source.json").write_text(compact(dict(url=folder, files=files)))
    with cf.ProcessPoolExecutor(a.workers) as pool:
        for info in pool.map(extract, [(folder + n, s, h, root, None) for n, (s, h) in files.items()]):
            print(info, flush=True)
