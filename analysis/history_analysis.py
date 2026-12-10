"""Analyse the full draw history from data/draws/ (run scripts/fetch_draws.py first).

1. Randomness checks: are numbers / digits / groups drawn evenly?
2. Do "hot" or "cold" numbers predict the next draw? (walk-forward backtest)
3. Which numbers and patterns do players pick most? Estimated from how many
   winners each round had compared with how many would be expected if every
   ticket were random. Popular patterns mean more people share a prize.

Writes data/processed/history_summary.json and prints a report.
Usage: python3 analysis/history_analysis.py
"""
import json
import math
import random
import statistics
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOTTO = json.loads((ROOT / "data/draws/lotto645.json").read_text(encoding="utf-8"))
PENSION = json.loads((ROOT / "data/draws/pension720.json").read_text(encoding="utf-8"))
OUT = ROOT / "data/processed/history_summary.json"

C = math.comb
TOTAL = C(45, 6)
P_RANK4 = C(6, 4) * C(39, 2) / TOTAL  # exactly 4 numbers match
P_RANK5 = C(6, 3) * C(39, 3) / TOTAL  # exactly 3 numbers match
PRICE_CHANGE_ROUND = 88  # a game cost 2,000 won up to round 87, 1,000 won since


# ---------- statistics helpers (no scipy) ----------
def gammainc_upper_reg(s, x):
    """Regularised upper incomplete gamma Q(s, x)."""
    if x <= 0:
        return 1.0
    if x < s + 1:  # series for P, then 1 - P
        term = total = 1.0 / s
        n = s
        for _ in range(1000):
            n += 1
            term *= x / n
            total += term
            if abs(term) < abs(total) * 1e-15:
                break
        return 1.0 - total * math.exp(-x + s * math.log(x) - math.lgamma(s))
    # continued fraction for Q
    b = x + 1 - s
    c = 1 / 1e-300
    d = 1 / b
    h = d
    for i in range(1, 1000):
        an = -i * (i - s)
        b += 2
        d = an * d + b
        d = 1e-300 if abs(d) < 1e-300 else d
        c = b + an / c
        c = 1e-300 if abs(c) < 1e-300 else c
        d = 1 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-15:
            break
    return math.exp(-x + s * math.log(x) - math.lgamma(s)) * h


def chi_square_uniform(counts):
    n = sum(counts)
    k = len(counts)
    exp = n / k
    chi2 = sum((c - exp) ** 2 / exp for c in counts)
    return round(chi2, 2), k - 1, round(gammainc_upper_reg((k - 1) / 2, chi2 / 2), 3)


# ---------- 1. randomness ----------
def lotto_randomness():
    freq = Counter(n for r in LOTTO for n in r["numbers"])
    counts = [freq[n] for n in range(1, 46)]
    chi2, df, p = chi_square_uniform(counts)
    sums = [sum(r["numbers"]) for r in LOTTO]
    odd = Counter(sum(n % 2 for n in r["numbers"]) for r in LOTTO)
    # theoretical odd-count distribution: 23 odd, 22 even numbers
    odd_theory = {k: C(23, k) * C(22, 6 - k) / TOTAL for k in range(7)}
    consec = sum(any(b - a == 1 for a, b in zip(r["numbers"], r["numbers"][1:])) for r in LOTTO)
    p_consec = 1 - C(40, 6) / TOTAL  # P(at least one consecutive pair)
    top = sorted(range(1, 46), key=lambda n: -freq[n])
    return {
        "rounds": len(LOTTO),
        "number_freq": {n: freq[n] for n in range(1, 46)},
        "expected_per_number": round(6 * len(LOTTO) / 45, 1),
        "most_drawn": [(n, freq[n]) for n in top[:5]],
        "least_drawn": [(n, freq[n]) for n in top[-5:]],
        "chi_square": {"chi2": chi2, "df": df, "p_value": p},
        "sum_mean": round(statistics.mean(sums), 2),
        "sum_mean_theory": 138.0,
        "odd_count_pct": {k: round(100 * odd[k] / len(LOTTO), 1) for k in range(7)},
        "odd_count_pct_theory": {k: round(100 * v, 1) for k, v in odd_theory.items()},
        "has_consecutive_pct": round(100 * consec / len(LOTTO), 1),
        "has_consecutive_pct_theory": round(100 * p_consec, 1),
    }


def pension_randomness():
    groups = Counter(r["group"] for r in PENSION)
    out = {"rounds": len(PENSION), "group_chi_square": chi_square_uniform([groups[g] for g in range(1, 6)])}
    out["group_counts"] = {g: groups[g] for g in range(1, 6)}
    out["position_chi_square"] = []
    for i in range(6):
        c = Counter(r["six"][i] for r in PENSION)
        out["position_chi_square"].append(chi_square_uniform([c[str(d)] for d in range(10)]))
    return out


# ---------- 2. hot / cold walk-forward backtest ----------
def hot_cold_backtest(window=100, seed=1):
    rng = random.Random(seed)
    res = {"hot": [], "cold": [], "random": []}
    for t in range(window, len(LOTTO)):
        past = Counter(n for r in LOTTO[t - window:t] for n in r["numbers"])
        ranked = sorted(range(1, 46), key=lambda n: (-past[n], n))
        actual = set(LOTTO[t]["numbers"])
        res["hot"].append(len(actual & set(ranked[:6])))
        res["cold"].append(len(actual & set(ranked[-6:])))
        res["random"].append(len(actual & set(rng.sample(range(1, 46), 6))))
    sd = 0.784  # sd of matches for one random ticket
    out = {}
    for k, v in res.items():
        m = statistics.mean(v)
        out[k] = {
            "games": len(v),
            "mean_hits": round(m, 4),
            "z_vs_0.8": round((m - 0.8) / (sd / math.sqrt(len(v))), 2),
            "hit3_plus_pct": round(100 * sum(x >= 3 for x in v) / len(v), 2),
        }
    out["theory"] = {"mean_hits": 0.8, "hit3_plus_pct": 2.34}
    return out


# ---------- 3. what do players pick? ----------
def popularity():
    """Winners vs expected for random tickets. Ratio > 1: many players picked these numbers."""
    rows = []
    for r in LOTTO:
        if r["round"] < PRICE_CHANGE_ROUND or not r.get("total_sales"):
            continue
        tickets = r["total_sales"] / 1000
        rows.append({
            "round": r["round"],
            "numbers": r["numbers"],
            "r4": r["rank4_winners"] / (tickets * P_RANK4),
            "r5": r["rank5_winners"] / (tickets * P_RANK5),
            "rank1_winners": r["rank1_winners"],
            "rank1_expected": tickets / TOTAL,
        })

    def avg(xs, key):
        return round(statistics.mean(x[key] for x in xs), 3) if xs else None

    # per-number popularity: average 4-match ratio of rounds where that number was drawn
    per_number = {n: avg([x for x in rows if n in x["numbers"]], "r4") for n in range(1, 46)}
    ranked = sorted(per_number, key=lambda n: -per_number[n])

    def bucket(fn):
        groups = {}
        for x in rows:
            groups.setdefault(fn(x["numbers"]), []).append(x)
        return {k: {"rounds": len(v), "rank4_ratio": avg(v, "r4"), "rank1_winners_per_expected":
                    round(sum(y["rank1_winners"] for y in v) / sum(y["rank1_expected"] for y in v), 2)}
                for k, v in sorted(groups.items())}

    top_rounds = sorted(rows, key=lambda x: -x["rank1_winners"] / x["rank1_expected"])[:10]
    auto = sum(r.get("rank1_auto") or 0 for r in LOTTO)
    manual = sum(r.get("rank1_manual") or 0 for r in LOTTO)
    semi = sum(r.get("rank1_semi") or 0 for r in LOTTO)
    return {
        "rounds_used": len(rows),
        "method": "rank4 ratio = 4-match winners / (tickets sold x P(4 match)). 1.0 = as many as random tickets would give.",
        "per_number_rank4_ratio": per_number,
        "most_picked_numbers": [(n, per_number[n]) for n in ranked[:10]],
        "least_picked_numbers": [(n, per_number[n]) for n in ranked[-10:]],
        "by_count_le31": bucket(lambda ns: sum(n <= 31 for n in ns)),
        "by_consecutive_pairs": bucket(lambda ns: sum(b - a == 1 for a, b in zip(ns, ns[1:]))),
        "by_max_number": bucket(lambda ns: "max<=31" if max(ns) <= 31 else "max>31"),
        "most_shared_rank1_rounds": [
            {"round": x["round"], "numbers": x["numbers"], "rank1_winners": x["rank1_winners"],
             "expected": round(x["rank1_expected"], 1)} for x in top_rounds],
        "rank1_by_purchase": {"auto": auto, "manual": manual, "semi_auto": semi},
    }


def main():
    summary = {
        "data": {"lotto_rounds": [LOTTO[0]["round"], LOTTO[-1]["round"]], "lotto_dates": [LOTTO[0]["date"], LOTTO[-1]["date"]],
                 "pension_rounds": [PENSION[0]["round"], PENSION[-1]["round"]], "pension_dates": [PENSION[0]["date"], PENSION[-1]["date"]]},
        "lotto_randomness": lotto_randomness(),
        "pension_randomness": pension_randomness(),
        "hot_cold_backtest_100": hot_cold_backtest(),
        "popularity": popularity(),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    lr = summary["lotto_randomness"]
    print(f"== 로또 {lr['rounds']}회차 무작위성")
    print(f"  번호별 기대 {lr['expected_per_number']}회, 최다 {lr['most_drawn']}, 최소 {lr['least_drawn']}")
    print(f"  카이제곱 {lr['chi_square']}  (p>0.05면 고르게 뽑힌 것과 차이 없음)")
    print(f"  합계 평균 {lr['sum_mean']} (이론 138), 연속번호 포함 {lr['has_consecutive_pct']}% (이론 {lr['has_consecutive_pct_theory']}%)")
    print(f"  홀수 개수 분포 실제 {lr['odd_count_pct']}\n               이론 {lr['odd_count_pct_theory']}")
    pr = summary["pension_randomness"]
    print(f"== 연금 {pr['rounds']}회차: 조 {pr['group_counts']} 카이제곱 {pr['group_chi_square']}")
    print(f"  자리별 카이제곱 (chi2, df, p): {pr['position_chi_square']}")
    print("== 핫/콜드 백테스트 (직전 100회 기준, 다음 회차 예측)")
    for k in ("hot", "cold", "random"):
        v = summary["hot_cold_backtest_100"][k]
        print(f"  {k:6s} {v['games']}회  평균 일치 {v['mean_hits']} (z={v['z_vs_0.8']:+.2f})  3개+ {v['hit3_plus_pct']}%")
    pp = summary["popularity"]
    print(f"== 사람들이 많이 고르는 번호 ({pp['rounds_used']}회차, 4등 당첨자 비율 기준)")
    print(f"  인기 번호: {pp['most_picked_numbers']}")
    print(f"  비인기 번호: {pp['least_picked_numbers']}")
    print(f"  31 이하 개수별: {pp['by_count_le31']}")
    print(f"  최대번호: {pp['by_max_number']}")
    print(f"  연속쌍 수별: {pp['by_consecutive_pairs']}")
    print("  1등이 가장 많이 나온 회차:")
    for x in pp["most_shared_rank1_rounds"]:
        print(f"    {x['round']}회 {x['numbers']} 1등 {x['rank1_winners']}명 (무작위 기대 {x['expected']}명)")
    print(f"  1등 구매방식 합계: {pp['rank1_by_purchase']}")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
