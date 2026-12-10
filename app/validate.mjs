// Checks the picker against real history and runs basic unit tests.
//
// Out-of-sample test: number popularity is learned from rounds 88-700 only, then each
// round 701-1253 is classified as "flagged" or "clean" using only what was known before
// it. If the filter works, clean winning combos should have had fewer winners than
// random tickets would give, and flagged ones more.
//
// Usage: node app/validate.mjs
import { readFileSync, writeFileSync } from "node:fs";
import assert from "node:assert/strict";
import { RULES, flags, generate, checkTicket, popularityCutoff, mulberry32, TOTAL_COMBOS, generatePension, checkPension } from "./picker.js";

const draws = JSON.parse(readFileSync(new URL("../data/draws/lotto645.json", import.meta.url)));
const comb = (n, k) => { let r = 1; for (let i = 0; i < k; i++) r = (r * (n - i)) / (i + 1); return r; };
const P4 = (comb(6, 4) * comb(39, 2)) / TOTAL_COMBOS;
const TRAIN = [88, 700];

// ---- unit tests ----
{
  const d = { n: [1, 2, 3, 4, 5, 6], b: 7 };
  assert.deepEqual(checkTicket([1, 2, 3, 4, 5, 6], d), { hit: 6, bonus: false, rank: 1 });
  assert.equal(checkTicket([1, 2, 3, 4, 5, 7], d).rank, 2);
  assert.equal(checkTicket([1, 2, 3, 4, 5, 8], d).rank, 3);
  assert.equal(checkTicket([1, 2, 3, 4, 9, 8], d).rank, 4);
  assert.equal(checkTicket([1, 2, 3, 10, 9, 8], d).rank, 5);
  assert.equal(checkTicket([1, 2, 11, 10, 9, 8], d).rank, null);
  const ctx = { perNumber: {}, pastKeys: new Set(["1,5,8,16,28,33"]), lastDraw: [6, 12, 16, 20, 32, 41], popularityCutoff: 99 };
  assert.ok(flags([1, 5, 8, 16, 28, 33], ctx).includes("past_winner"));
  assert.ok(flags([30, 31, 32, 35, 36, 37], ctx).includes("narrow"));
  assert.ok(flags([2, 3, 5, 6, 12, 20], ctx).includes("birthday"));
  assert.ok(flags([5, 10, 15, 20, 25, 30], ctx).includes("pattern"));
  assert.ok(flags([1, 8, 15, 22, 33, 44], ctx).includes("slip_line")); // column 1
  assert.deepEqual(flags([4, 13, 27, 35, 39, 45], ctx), []);
  const rand = mulberry32(42);
  const { picks } = generate(5, { ...ctx, pastKeys: new Set(), popularityCutoff: 99 }, rand);
  assert.equal(picks.length, 5);
  for (const p of picks) {
    assert.equal(new Set(p).size, 6);
    assert.ok(p.every((n) => n >= 1 && n <= 45));
  }
  // pension: 10 tickets, endings 0-9 once each, each group twice, all distinct
  for (let seed = 1; seed <= 50; seed++) {
    const t = generatePension(mulberry32(seed));
    assert.equal(t.length, 10);
    assert.deepEqual(t.map((x) => +x.six[5]).sort(), [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]);
    for (let g = 1; g <= 5; g++) assert.equal(t.filter((x) => x.group === g).length, 2);
    assert.equal(new Set(t.map((x) => x.six)).size, 10);
    assert.ok(t.every((x) => /^\d{6}$/.test(x.six)));
    // exactly one ticket wins at least 7th prize against any draw
    const draw = { g: 3, s: String(seed * 7919 % 1000000).padStart(6, "0"), bs: "000000" };
    assert.ok(t.filter((x) => checkPension(x, draw).rank).length >= 1);
  }
  const pd = { g: 4, s: "408182", bs: "123456" };
  assert.equal(checkPension({ group: 4, six: "408182" }, pd).rank, 1);
  assert.equal(checkPension({ group: 2, six: "408182" }, pd).rank, 2);
  assert.equal(checkPension({ group: 2, six: "908182" }, pd).rank, 3);
  assert.equal(checkPension({ group: 2, six: "998182" }, pd).rank, 4);
  assert.equal(checkPension({ group: 2, six: "999182" }, pd).rank, 5);
  assert.equal(checkPension({ group: 2, six: "999982" }, pd).rank, 6);
  assert.equal(checkPension({ group: 2, six: "999992" }, pd).rank, 7);
  assert.equal(checkPension({ group: 2, six: "999999" }, pd).rank, null);
  assert.equal(checkPension({ group: 1, six: "123456" }, pd).bonus, true);
  console.log("unit tests: ok");
}

// ---- learn number popularity from training rounds ----
const ratio4 = (d) => d.rank4_winners / ((d.total_sales / 1000) * P4);
const perNumber = {};
for (let n = 1; n <= 45; n++) {
  const r = draws.filter((d) => d.round >= TRAIN[0] && d.round <= TRAIN[1] && d.numbers.includes(n)).map(ratio4);
  perNumber[n] = r.reduce((a, b) => a + b, 0) / r.length;
}
const cutoff = popularityCutoff(perNumber, mulberry32(7));

// ---- classify test rounds ----
const groups = { clean: [], flagged: [] };
const byRule = Object.fromEntries(RULES.map((r) => [r.id, []]));
for (let i = 0; i < draws.length; i++) {
  const d = draws[i];
  if (d.round <= TRAIN[1]) continue;
  const ctx = {
    perNumber,
    pastKeys: new Set(draws.slice(0, i).map((x) => x.numbers.join(","))),
    lastDraw: draws[i - 1].numbers,
    popularityCutoff: cutoff,
  };
  const f = flags(d.numbers, ctx);
  const row = { w1: d.rank1_winners, e1: d.total_sales / 1000 / TOTAL_COMBOS, r4: ratio4(d) };
  (f.length ? groups.flagged : groups.clean).push(row);
  for (const id of f) byRule[id].push(row);
}

const summarize = (rows) => rows.length ? {
  rounds: rows.length,
  rank1_vs_random: +(rows.reduce((a, r) => a + r.w1, 0) / rows.reduce((a, r) => a + r.e1, 0)).toFixed(3),
  rank4_vs_random: +(rows.reduce((a, r) => a + r.r4, 0) / rows.length).toFixed(3),
} : { rounds: 0 };

const result = {
  train_rounds: TRAIN, test_rounds: [TRAIN[1] + 1, draws.at(-1).round],
  clean: summarize(groups.clean), flagged: summarize(groups.flagged),
  by_rule: Object.fromEntries(Object.entries(byRule).map(([k, v]) => [k, summarize(v)])),
};
console.log(JSON.stringify(result, null, 1));
writeFileSync(new URL("./validation.js", import.meta.url),
  "// Generated by app/validate.mjs - do not edit by hand.\nexport default " + JSON.stringify(result) + ";\n");
