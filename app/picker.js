// Lotto 6/45 pick generator that avoids combinations many players choose.
//
// Every combination has the same 1 in 8,145,060 chance of winning. What changes is how
// many other people share the prize if it wins. This module draws uniformly at random
// and rejects combinations that match patterns players over-pick, so a winning ticket
// is less likely to be split.
//
// Works in the browser (ES module) and in Node (for tests).

export const TOTAL_COMBOS = 8145060;

// Lotto slip layout: 7 numbers per row (1-7, 8-14, ... 43-45).
const slipRow = (n) => Math.floor((n - 1) / 7);
const slipCol = (n) => (n - 1) % 7;

function maxSame(ns, keyFn) {
  const c = new Map();
  for (const n of ns) c.set(keyFn(n), (c.get(keyFn(n)) || 0) + 1);
  return Math.max(...c.values());
}

// mean of per-number popularity ratios (1.0 = average)
export function popularityScore(ns, perNumber) {
  return ns.reduce((s, n) => s + (perNumber[n] ?? 1), 0) / ns.length;
}

// Each rule: id, Korean label shown to users, and test(ns, ctx) -> true when the combo is "popular".
// Kept only rules supported by app/validate.mjs (3+ consecutive numbers, repeated endings and
// overlap with the last draw were tested and showed no effect, so they were removed).
export const RULES = [
  { id: "past_winner", label: "과거 1등 조합과 같음",
    test: (ns, ctx) => ctx.pastKeys.has(ns.join(",")) },
  { id: "birthday", label: "6개 모두 31 이하 (생일 범위)",
    test: (ns) => ns[5] <= 31 },
  { id: "small", label: "12 이하 숫자 4개 이상",
    test: (ns) => ns.filter((n) => n <= 12).length >= 4 },
  { id: "narrow", label: "번호가 좁은 구간에 몰림 (최대-최소 < 20)",
    test: (ns) => ns[5] - ns[0] < 20 },
  { id: "slip_line", label: "용지의 한 줄(가로/세로)에 4개 이상",
    test: (ns) => maxSame(ns, slipRow) >= 4 || maxSame(ns, slipCol) >= 4 },
  { id: "pattern", label: "등간격·배수 패턴",
    test: (ns) => {
      const gaps = ns.slice(1).map((n, i) => n - ns[i]);
      if (gaps.every((g) => g === gaps[0])) return true;
      for (let k = 3; k <= 9; k++) if (ns.every((n) => n % k === 0)) return true;
      return false;
    } },
  { id: "popular_numbers", label: "인기 번호 비중이 높음",
    test: (ns, ctx) => popularityScore(ns, ctx.perNumber) > ctx.popularityCutoff },
];

// Which rules flag this combination (sorted numbers).
export function flags(ns, ctx) {
  return RULES.filter((r) => r.test(ns, ctx)).map((r) => r.id);
}

export function randomCombo(rand) {
  const pool = Array.from({ length: 45 }, (_, i) => i + 1);
  for (let i = 0; i < 6; i++) {
    const j = i + Math.floor(rand() * (45 - i));
    [pool[i], pool[j]] = [pool[j], pool[i]];
  }
  return pool.slice(0, 6).sort((a, b) => a - b);
}

// Cutoff above which a combination's number popularity counts as "high":
// the given quantile of the score over random combinations.
export function popularityCutoff(perNumber, rand, quantile = 0.7, samples = 20000) {
  const s = [];
  for (let i = 0; i < samples; i++) s.push(popularityScore(randomCombo(rand), perNumber));
  s.sort((a, b) => a - b);
  return s[Math.floor(quantile * (samples - 1))];
}

// Build the rule context from app data.
export function makeContext(data, rand) {
  const perNumber = data.perNumber;
  return {
    perNumber,
    pastKeys: new Set(data.draws.map((d) => d.n.join(","))),
    lastDraw: data.draws[data.draws.length - 1].n,
    popularityCutoff: data.popularityCutoff ?? popularityCutoff(perNumber, rand),
  };
}

// Draw `count` combinations uniformly among those no rule flags.
// Combinations within one set share at most `maxOverlap` numbers.
export function generate(count, ctx, rand, { maxOverlap = 2, maxTries = 200000 } = {}) {
  const picks = [];
  let tries = 0;
  while (picks.length < count && tries < maxTries) {
    tries++;
    const ns = randomCombo(rand);
    if (flags(ns, ctx).length) continue;
    if (picks.some((p) => p.filter((n) => ns.includes(n)).length > maxOverlap)) continue;
    picks.push(ns);
  }
  return { picks, tries };
}

// Match count and rank of a ticket against a draw ({n: [6], b: bonus}).
export function checkTicket(ns, draw) {
  const hit = ns.filter((n) => draw.n.includes(n)).length;
  const bonus = ns.includes(draw.b);
  const rank = hit === 6 ? 1 : hit === 5 && bonus ? 2 : hit === 5 ? 3 : hit === 4 ? 4 : hit === 3 ? 5 : null;
  return { hit, bonus, rank };
}

// Browser default: cryptographically secure random in [0, 1).
export function cryptoRand() {
  const a = new Uint32Array(1);
  crypto.getRandomValues(a);
  return a[0] / 2 ** 32;
}

// Seeded PRNG for tests and reproducible runs.
export function mulberry32(seed) {
  return function () {
    seed |= 0; seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
