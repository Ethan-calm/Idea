"""Score the picks in a V31 result file against the official draws in data/draws/.

Each V31 result file holds the picks for its next round (next_rounds). Once that round has
been drawn, this script checks every ticket.

Usage: python3 analysis/score_v31_picks.py data/raw/v31_dec04/lottery_v31_dec04_result.json
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOTTO = {r["round"]: r for r in json.loads((ROOT / "data/draws/lotto645.json").read_text(encoding="utf-8"))}
PENSION = {r["round"]: r for r in json.loads((ROOT / "data/draws/pension720.json").read_text(encoding="utf-8"))}
LOTTO_PRIZE_FIXED = {4: 50000, 5: 5000}  # ranks 1-3 vary by round
PENSION_PRIZE = {1: 1000, 2: 5000, 3: 50000, 4: 100000, 5: 1000000}  # by matching digits from the end


def score_lotto(picks, draw):
    rows = []
    for p in picks:
        hit = sorted(set(p["numbers"]) & set(draw["numbers"]))
        bonus = draw["bonus"] in p["numbers"]
        n = len(hit)
        rank = 1 if n == 6 else 2 if n == 5 and bonus else 3 if n == 5 else 4 if n == 4 else 5 if n == 3 else None
        prize = draw[f"rank{rank}_prize"] if rank else 0
        rows.append({"model": p["model"], "numbers": p["numbers"], "hit": n, "matched": hit, "rank": rank, "prize": prize})
    return rows


def score_pension(picks, draw):
    rows = []
    for p in picks:
        suffix = 0
        for a, b in zip(p["six"][::-1], draw["six"][::-1]):
            if a != b:
                break
            suffix += 1
        if suffix == 6:
            raise SystemExit("6-digit match: check 1st/2nd prize by hand")
        rows.append({"model": p["model"], "group": p["group"], "six": p["six"], "group_hit": p["group"] == draw["group"],
                     "suffix": suffix, "prize": PENSION_PRIZE.get(suffix, 0)})
    return rows


def main(path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    nr = d["next_rounds"]
    out = {"source": Path(path).name, "lotto_round": nr["lotto"], "pension_round": nr["pension"]}
    if nr["lotto"] in LOTTO:
        draw = LOTTO[nr["lotto"]]
        rows = score_lotto(d["lotto_recommendations"], draw)
        out["lotto"] = {"draw": draw["numbers"], "bonus": draw["bonus"], "tickets": rows,
                        "hits_sum": sum(r["hit"] for r in rows), "prize": sum(r["prize"] for r in rows)}
    if nr["pension"] in PENSION:
        draw = PENSION[nr["pension"]]
        rows = score_pension(d["pension_recommendations"], draw)
        out["pension"] = {"draw": f"{draw['group']}조 {draw['six']}", "tickets": rows, "prize": sum(r["prize"] for r in rows)}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return out


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ROOT / "data/raw/v31_dec04/lottery_v31_dec04_result.json")
