"""Re-run the same 12 five-card Lean prompts, optionally appending WikiIndex hits."""
from concurrent.futures import ThreadPoolExecutor
import json
import sys
from pathlib import Path
from time import monotonic
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from scripts.lean_chain_benchmark import complete, SYSTEM, digest, ID_HASHES, SETTINGS, SYSTEM_HASH
assert digest(SYSTEM)==SYSTEM_HASH
def run(row):
    assert digest("\n".join(row["ids"]))==ID_HASHES[row["i"]-1]
    ctx=row['context']
    hit=hits.get(str(row['i']))
    if hit:
        ctx+='\nHintergrundwissen, kein Lean-Beleg:\n'+hit['text']
    prompt=f"<|im_start|>system\n{SYSTEM}<|im_end|>\n<|im_start|>user\nQuellen:\n{ctx}\n\nFrage: {row['q']}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    start=monotonic()
    out=complete(int(sys.argv[1]),{'prompt':prompt})
    return dict(i=row['i'],answer=out['content'],sha256=digest(prompt),input=out['tokens_evaluated'],output=out['tokens_predicted'],stop=out['stop_type'],seconds=round(monotonic()-start,2))
if __name__=='__main__':
    hits=json.loads(Path(sys.argv[2]).read_text()) if len(sys.argv)>2 else {}
    if hits:assert set(hits)==set(map(str,range(1,13)))
    with ThreadPoolExecutor(4) as pool:
        for out in pool.map(run,json.loads((HERE/'cases.json').read_text())):
            print(json.dumps(out,ensure_ascii=False),flush=True)
