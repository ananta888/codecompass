"""Generate one sample per statement. Group the development split by original source file."""

import hashlib
import json


def split(path):
    part = int.from_bytes(hashlib.sha256(("cc-28-" + path).encode()).digest()[:4], "big") % 10
    return "test" if part == 0 else "validation" if part == 1 else "train"


def samples(batch):
    result = []
    for row in batch:
        result.append(
            dict(
                i=row["i"], split=split(row["path"]), question="Erkläre " + row["name"] + ".", answer=row["explanation"]
            )
        )
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in result)
