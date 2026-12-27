"""One separate generalization check. Never copy the local standard library into reports."""

import hashlib
import json
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import zipfile
from pathlib import Path

FILES = """argparse base64 bisect calendar cmd code codecs configparser contextlib copy csv
dataclasses difflib enum filecmp fnmatch functools glob heapq inspect ipaddress linecache
mimetypes operator pathlib pickle pprint queue random re/__init__ shutil socket string
tarfile tempfile textwrap threading timeit tokenize traceback types typing unittest/case
urllib/parse uuid warnings weakref webbrowser xmlrpc/client""".split()
CASES = [
    ("ArgumentParser.parse_args", "argparse"),
    ("TemporaryDirectory.cleanup", "tempfile"),
    ("urlsplit", "urllib/parse"),
    ("Thread.join", "threading"),
    ("Path.read_text", "pathlib"),
    ("SequenceMatcher.get_matching_blocks", "difflib"),
    ("Where does Python normalize an IPv6 address?", "ipaddress"),
    ("Wo werden CSV-Spalten in Wörterbücher gelesen?", "csv"),
    ("Which file guesses a MIME type from a filename?", "mimetypes"),
    ("Where are shell wildcard patterns translated to regular expressions?", "fnmatch"),
    ("How do I wrap a paragraph to fit a given width?", "textwrap"),
    ("Where is a recursive directory tree copied?", "shutil"),
    ("Where are dataclass fields collected?", "dataclasses"),
    ("Where is the queue for priority items implemented?", "queue"),
    ("Wie wird die Kalenderwoche eines Monats dargestellt?", "calendar"),
    ("Where are named tuples created?", None),
    ("Where is the SMTP mail client?", None),
    ("Where is the TLS certificate loader?", None),
    ("find UnrelatedWidgetProtocol", None),
]


def worker(implementation, root):
    sys.path.insert(0, implementation)
    from codecompass_slice.indexer import RepositoryIndexer
    from codecompass_slice.query_service import SliceQueryService

    args = dict(repo_root=root, index_path=Path(root).parent / "index.json")
    index = RepositoryIndexer(**args).index()
    service = SliceQueryService(**args)
    result = []
    for q, module in CASES:
        files = [x["path"] for x in service.query(q, limit=5)["results"]]
        expected = module + ".py" if module else None
        result.append(
            dict(query=q, expected=expected, paths=files, rank=files.index(expected) + 1 if expected in files else None)
        )
    print(
        json.dumps(
            dict(
                manifest=index.manifest_hash,
                rows=result,
                top1=sum(x["rank"] == 1 for x in result),
                top5=sum(bool(x["rank"]) for x in result),
                empty=sum(not x["paths"] and not x["expected"] for x in result),
            )
        )
    )


def main():
    from core_benchmark import CORPUS, CORPUS_SHA, ROOT, check
    check(CORPUS, CORPUS_SHA)
    with tempfile.TemporaryDirectory() as work:
        source = Path(sysconfig.get_path("stdlib"))
        dest = Path(work) / "source"
        old = Path(work) / "old"
        with zipfile.ZipFile(CORPUS) as z:
            z.extractall(old)
        report = {"python": sys.version.split()[0], "files": {}}
        for name in FILES:
            f = Path(name + ".py")
            (dest / f).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(source / f, dest / f)
            report["files"][str(f)] = hashlib.sha256((dest / f).read_bytes()).hexdigest()
        for label, impl in [("baseline", old), ("current", ROOT)]:
            data = json.loads(subprocess.check_output([sys.executable, "-IB", __file__, str(impl), str(dest)]))
            report[label] = data
            print(label, data["top1"], data["top5"], data["empty"])
        (ROOT / "reports/core-stdlib.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) == 3:
        worker(*sys.argv[1:])
    else:
        main()
