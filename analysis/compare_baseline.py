"""Compare the V31 simulation results against what pure random picks would produce.

Reads the runlog printed by lottery_v31_dec04.py and writes:
  - data/processed/v31_dec04_summary.json  (structured data for the app)
  - prints a plain-text report

Usage: python analysis/compare_baseline.py [path/to/runlog.txt]
"""
import ast
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNLOG = ROOT / "data/raw/v31_dec04/lottery_v31_runlog.txt"
OUT = ROOT / "data/processed/v31_dec04_summary.json"


# ---------- theory: Lotto 6/45 ----------
def comb(n, k):
    return math.comb(n, k)


LOTTO_P = {k: comb(6, k) * comb(39, 6 - k) / comb(45, 6) for k in range(7)}
LOTTO_MEAN = sum(k * p for k, p in LOTTO_P.items())  # 0.8
LOTTO_SD = math.sqrt(sum((k - LOTTO_MEAN) ** 2 * p for k, p in LOTTO_P.items()))
LOTTO_P_GE3 = sum(p for k, p in LOTTO_P.items() if k >= 3)

# ---------- theory: Pension 720+ (each digit uniform 0-9, group uniform 1-5) ----------
PENSION = {
    "group_pct": 20.0,
    "suffix_ge1_pct": 10.0,
    "suffix_ge2_pct": 1.0,
    "front5_mean": 0.5,
    "front5_sd": math.sqrt(5 * 0.1 * 0.9),
    "position_mean": 0.6,
    "position_sd": math.sqrt(6 * 0.1 * 0.9),
}


def binom_tail(n, k, p):
    """P(X >= k) for X ~ Binomial(n, p)."""
    return sum(comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k, n + 1))


def z(mean, mu, sd, n):
    return round((mean - mu) / (sd / math.sqrt(n)), 2) if n else None


def parse_runlog(path):
    data = {"lotto_recs": [], "pension_recs": []}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        if line.startswith("LOTTO "):
            _, _, rest = line.split(" ", 2)
            data["lotto_recs"].append(ast.literal_eval(rest))
        elif line.startswith("PENSION "):
            _, _, rest = line.split(" ", 2)
            data["pension_recs"].append(ast.literal_eval(rest))
        else:
            key, _, rest = line.partition(":") if line.split(" ")[0].endswith(":") else line.partition(" ")
            if key in ("Pension",):  # "Pension OOS {...}" / "Pension checks: {...}"
                key2, _, rest = rest.strip().partition(" ")
                key = f"Pension {key2.rstrip(':')}"
            elif key == "Lot":
                key2, _, rest = rest.strip().partition(" ")
                key = f"Lot {key2.rstrip(':')}"
            elif key == "Last":
                key2, _, rest = rest.strip().partition(" ")
                key = f"Last {key2.rstrip(':')}"
            rest = rest.strip()
            try:
                data[key] = json.loads(rest)
            except json.JSONDecodeError:
                data[key] = ast.literal_eval(rest)
    return data


def main():
    raw = parse_runlog(sys.argv[1] if len(sys.argv) > 1 else RUNLOG)
    cum = raw["Cumulative"]
    oos = raw["OOS"]
    p_oos = raw["Pension OOS"]

    # ----- Lotto: published picks vs random theory -----
    lotto_models = {}
    for m, v in oos.items():
        n = v["games"]
        ge3 = v["hit3"] + v["hit4"]
        lotto_models[m] = {
            "games": n,
            "mean_hits": v["mean"],
            "z_vs_theory": z(v["mean"], LOTTO_MEAN, LOTTO_SD, n),
            "hit3_plus": ge3,
            "hit3_plus_expected": round(n * LOTTO_P_GE3, 2),
            "prize": v["prize"],
        }
    tot_games = sum(v["games"] for v in oos.values())
    tot_hits = sum(v["sum_hits"] for v in oos.values())
    tot_ge3 = sum(v["hit3"] + v["hit4"] for v in oos.values())
    lotto_total = {
        "games": tot_games,
        "mean_hits": round(tot_hits / tot_games, 4),
        "mean_hits_theory": round(LOTTO_MEAN, 4),
        "z_vs_theory": z(tot_hits / tot_games, LOTTO_MEAN, LOTTO_SD, tot_games),
        "hit3_plus": tot_ge3,
        "hit3_plus_expected": round(tot_games * LOTTO_P_GE3, 2),
        "p_value_hit3_plus_at_least_observed": round(binom_tail(tot_games, tot_ge3, LOTTO_P_GE3), 3),
    }

    # ----- Pension backtest vs theory -----
    pbt = {}
    for window, models in raw["PBT"].items():
        pbt[window] = {}
        for m, v in models.items():
            n = v["evaluated"]
            pbt[window][m] = {
                "evaluated": n,
                "group_pct": v["group_pct"],
                "suffix_ge1_pct": v["suffix_pct"][0],
                "suffix_ge2_pct": v["suffix_pct"][1],
                "front5_mean": v["front5_mean"],
                "front5_z": z(v["front5_mean"], PENSION["front5_mean"], PENSION["front5_sd"], n),
                "position_mean": v["position_mean"],
                "position_z": z(v["position_mean"], PENSION["position_mean"], PENSION["position_sd"], n),
            }

    cost = cum["cost_lotto"] + cum["cost_pension"]
    paid = cum["payout_lotto"] + cum["payout_pension"]
    summary = {
        "source": "lottery_v31_dec04 runlog (ChatGPT trial run, iteration 31)",
        "last_draws": raw["Last draw"],
        "cumulative_17weeks": {
            **cum,
            "return_pct_lotto": round(100 * cum["payout_lotto"] / cum["cost_lotto"], 1),
            "return_pct_pension": round(100 * cum["payout_pension"] / cum["cost_pension"], 1),
            "net_total": paid - cost,
            "return_pct_total": round(100 * paid / cost, 1),
        },
        "theory": {
            "lotto_match_prob": {str(k): round(p, 7) for k, p in LOTTO_P.items()},
            "lotto_mean_hits": round(LOTTO_MEAN, 4),
            "lotto_p_hit3_plus": round(LOTTO_P_GE3, 5),
            "pension": {k: round(v, 4) for k, v in PENSION.items()},
        },
        "lotto_oos_total": lotto_total,
        "lotto_oos_by_model": lotto_models,
        "lotto_backtest_recent20": raw["LBT"],
        "pension_oos_8weeks": p_oos,
        "pension_backtest": pbt,
        "next_picks": {"lotto": raw["lotto_recs"], "pension": raw["pension_recs"]},
    }
    for r in summary["next_picks"]["lotto"]:
        r["numbers"] = list(r["numbers"])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # ----- report -----
    c = summary["cumulative_17weeks"]
    print(f"17주 누적: 비용 {cost:,}원, 당첨금 {paid:,}원, 손익 {paid - cost:,}원 (회수율 {c['return_pct_total']}%)")
    print(f"  로또 회수율 {c['return_pct_lotto']}%, 연금 회수율 {c['return_pct_pension']}%")
    t = lotto_total
    print(f"\n로또 실전 {t['games']}게임: 평균 일치 {t['mean_hits']} (무작위 이론 {t['mean_hits_theory']}, z={t['z_vs_theory']})")
    print(f"  3개 이상 일치 {t['hit3_plus']}회 (무작위 기대 {t['hit3_plus_expected']}회, 이 이상 나올 확률 {t['p_value_hit3_plus_at_least_observed']})")
    for m, v in sorted(lotto_models.items(), key=lambda kv: -kv[1]["mean_hits"]):
        print(f"  {m:4s} {v['games']:3d}게임  평균 {v['mean_hits']:.3f}  z={v['z_vs_theory']:+.2f}  3개+ {v['hit3_plus']} (기대 {v['hit3_plus_expected']})")
    print("\n연금 백테스트 (100회차 창) — 이론: 조 20%, 끝자리 10%, 앞5자리 평균 0.5")
    for m, v in pbt["100"].items():
        print(f"  {m:4s} 조 {v['group_pct']:5.2f}%  끝자리 {v['suffix_ge1_pct']:5.2f}%  앞5 {v['front5_mean']:.3f} (z={v['front5_z']:+.2f})")
    print(f"\nwrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
