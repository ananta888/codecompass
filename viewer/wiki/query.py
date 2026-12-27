"""Read-only, offline lexical and one-hop graph lookup over index.py's SQLite file."""

import argparse
import json
import re
import sqlite3
from pathlib import Path


def query(db, text, limit):
    terms = list(dict.fromkeys(re.findall(r"[^\W_]{2,64}", text, flags=re.UNICODE)))[:24]
    if not terms:
        return []
    match = " OR ".join(f'"{term}"' for term in terms)
    hits = {}
    for title, heading, body, rank in db.execute(
        """
        SELECT title,heading,body,bm25(search,12,4,1) AS score FROM search
        WHERE search MATCH ? ORDER BY score, rowid LIMIT ?
    """,
        (match, 20 * limit),
    ):
        hits.setdefault(title, dict(title=title, heading=heading, text=body, score=-rank))
    # Freeze seeds before graph expansion. Prevent repeated walks over cycles.
    seeds = [(k, v["score"]) for k, v in list(hits.items())[:4]]
    bonuses = {}
    for title, weight in seeds:
        for linked, factor in db.execute(
            """
            SELECT dst,0.20 FROM edges WHERE src=?
            UNION ALL SELECT src,0.10 FROM edges WHERE dst=?
        """,
            (title, title),
        ):
            if bonuses.get(linked, (0, None))[0] < weight * factor:
                bonuses[linked] = (weight * factor, title)
    for linked, (score, via) in bonuses.items():
        hit = hits.setdefault(linked, dict(title=linked, score=0))
        hit.update(score=hit["score"] + score, via=via)
    result = sorted(hits.values(), key=lambda h: (-h["score"], h["title"]))[:limit]
    for hit in result:
        obj = json.loads(db.execute("SELECT data FROM pages WHERE title=?", (hit["title"],)).fetchone()[0])
        if "text" not in hit:
            hit.update(obj["sections"][0])
        hit.update((k, obj[k]) for k in ("revision", "url", "license", "attribution"))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("question")
    parser.add_argument("--limit", type=int, default=5, choices=range(1, 21))
    args = parser.parse_args()
    connection = sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True)
    print(json.dumps(query(connection, args.question, args.limit), ensure_ascii=False, indent=2))
