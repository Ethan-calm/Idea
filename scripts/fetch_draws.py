"""Download all past draw results from dhlottery.co.kr.

Writes:
  data/draws/lotto645.json   all Lotto 6/45 rounds (numbers, bonus, winners and prizes per rank)
  data/draws/pension720.json all Pension 720+ rounds (group, six digits, bonus)
  data/draws/lotto645.csv / pension720.csv  same data as CSV

Run again any time: it only asks for rounds it does not have yet.
Usage: python3 scripts/fetch_draws.py
"""
import csv
import datetime
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/draws"
BASE = "https://www.dhlottery.co.kr"
DELAY = 1.0  # seconds between requests, to be polite to the site


def get_json(path, params, referer):
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": f"{BASE}{referer}",
    })
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # network hiccup: back off and retry
            if attempt == 3:
                raise
            print(f"  retry after error: {e}")
            time.sleep(2 ** (attempt + 1))


def load(path):
    return {int(r["round"]): r for r in json.loads(path.read_text(encoding="utf-8"))} if path.exists() else {}


def save(path, rows, fields):
    rows = sorted(rows.values(), key=lambda r: r["round"])
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    with path.with_suffix(".csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(fields)
        for r in rows:
            w.writerow([" ".join(map(str, r[k])) if isinstance(r[k], list) else r[k] for k in fields])


def lotto_row(x):
    ymd = x["ltRflYmd"]
    row = {
        "round": x["ltEpsd"],
        "date": f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}",
        "numbers": [x[f"tm{i}WnNo"] for i in range(1, 7)],
        "bonus": x["bnsWnNo"],
        "total_sales": x.get("wholEpsdSumNtslAmt"),
        "round_sales_field": x.get("rlvtEpsdSumNtslAmt"),
    }
    for k in range(1, 6):
        row[f"rank{k}_winners"] = x.get(f"rnk{k}WnNope")
        row[f"rank{k}_prize"] = x.get(f"rnk{k}WnAmt")
    # winType1..3: 1st-prize tickets by how they were bought (auto / manual / semi-auto)
    row["rank1_auto"], row["rank1_manual"], row["rank1_semi"] = x.get("winType1"), x.get("winType2"), x.get("winType3")
    return row


def fetch_lotto():
    path = OUT / "lotto645.json"
    rows = load(path)
    if any("round_sales_field" not in r for r in rows.values()):
        rows = {}  # older file without the newer fields: download everything again
    have = set(rows)
    # Round 1 was drawn on 2002-12-07 and there is one draw a week, so estimate the
    # latest round from today's date and step back until the site knows it.
    guess = (datetime.date.today() - datetime.date(2002, 12, 7)).days // 7 + 1
    batch = []
    for epsd in range(guess, guess - 4, -1):
        batch = get_json("/lt645/selectPstLt645InfoNew.do", {"srchDir": "center", "srchLtEpsd": str(epsd)}, "/lt645/result")["data"]["list"]
        if batch:
            break
        time.sleep(DELAY)
    while batch:
        for x in batch:
            rows[x["ltEpsd"]] = lotto_row(x)
        oldest = min(x["ltEpsd"] for x in batch)
        print(f"lotto: got down to round {oldest}")
        if oldest <= 1 or oldest in have:
            break
        time.sleep(DELAY)
        batch = get_json("/lt645/selectPstLt645InfoNew.do", {"srchDir": "older", "srchCursorLtEpsd": str(oldest)}, "/lt645/result")["data"]["list"]
    fields = ["round", "date", "numbers", "bonus", "total_sales", "round_sales_field"] + [f"rank{k}_{t}" for k in range(1, 6) for t in ("winners", "prize")] + ["rank1_auto", "rank1_manual", "rank1_semi"]
    save(path, rows, fields)
    return rows


def fetch_pension():
    path = OUT / "pension720.json"
    data = get_json("/pt720/selectPstPt720WnList.do", {}, "/pt720/result")["data"]["result"]
    rows = {}
    for x in data:
        ymd = x["psltRflYmd"]
        rows[x["psltEpsd"]] = {
            "round": x["psltEpsd"],
            "date": f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}",
            "group": int(x["wnBndNo"]),
            "six": x["wnRnkVl"],
            "bonus": x["bnsRnkVl"],
        }
    save(path, rows, ["round", "date", "group", "six", "bonus"])
    return rows


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pension = fetch_pension()
    print(f"pension: {len(pension)} rounds")
    time.sleep(DELAY)
    lotto = fetch_lotto()
    rounds = sorted(lotto)
    missing = sorted(set(range(1, rounds[-1] + 1)) - set(rounds))
    print(f"lotto: {len(lotto)} rounds ({rounds[0]}..{rounds[-1]}), missing: {missing or 'none'}")


if __name__ == "__main__":
    main()
