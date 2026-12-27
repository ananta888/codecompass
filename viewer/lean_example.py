"""Combine the compact Lean index with the offline lesson export. No server."""

import json
import sys
from collections import Counter
from pathlib import Path

root, cards, dest = map(Path, sys.argv[1:])
graph = json.loads((root / "lean-index.json").read_text())
rows, _ = json.loads(cards.read_text().split('type="application/json">')[1].split("</script>")[0])
by_id = {r["key"]: r for r in rows}
assert len(by_id) == 7088 and by_id.keys() <= {n["id"] for n in graph["nodes"]}
domains = {}
for k, r in by_id.items():
    domains.setdefault(k.split(":")[1], Counter())[r["domain"]] += 1
labels = dict(
    analytic="Analysis",
    arithmetic="Arithmetik",
    algebra="Algebra",
    geometry="Geometrie",
    representations="Darstellungen",
    local="Lokale Theorie",
    construction="Konstruktion",
    final="Schluss",
)
base = "https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/"
nodes = []
for n in graph["nodes"]:
    k, p = n["id"], n["file"]
    r = by_id.get(k, {})
    line = k.split(":")[2] if k.startswith("lean:") else ""
    dom = r.get("domain") or (domains[p].most_common(1)[0][0] if p in domains else "Grundlagen")
    a = dict(
        name=n["name"].split("/")[-1],
        file=p,
        domain_id=labels.get(dom, dom),
        url=base + p + ("#L" + line if line else ""),
        content=r.get("explanation", n["content"]),
    )
    if r:
        a.update(Karte=r["i"], Lean=r.get("excerpt", n["content"]))
    nodes.append(dict(node_id=k, node_type=n["kind"], attributes=a))
edges = [dict(source_id=e["source_id"], target_id=e["target_id"], relation=e["edge_type"]) for e in graph["edges"]]
dest.write_text(
    json.dumps(
        dict(
            source_ref="GRH · Lean",
            source_kind="lean",
            nodes=nodes,
            edges=edges,
            notice=(root / "NOTICE").read_text() + "\n" + (root / "LICENSE").read_text(),
        ),
        ensure_ascii=False,
        separators=(",", ":"),
    )
)
