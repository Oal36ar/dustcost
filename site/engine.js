// The dust engine, in the browser. A port of readcsv.py, owndata.py and money.py; tests/test_engine.py checks it against them.
// Runs as a page script, as a worker (own-worker.js) and in Node. Nothing here talks to the network.
'use strict';
const Dust = (() => {
const DAY = 864e5, parse = s => Date.parse(s + 'T00:00:00Z') / DAY, iso = d => new Date(d * DAY).toISOString().slice(0, 10), yearOf = d => new Date(d * DAY).getUTCFullYear(), monthOf = d => new Date(d * DAY).getUTCMonth(), doyOf = d => d - Date.UTC(yearOf(d), 0, 1) / DAY + 1;
const median = a => { const s = Float64Array.from(a).sort(), n = s.length; return n ? (s[(n - 1) >> 1] + s[n >> 1]) / 2 : NaN; }, sum = a => { let s = 0; for (const v of a) s += v; return s; }, clip = (v, a, b) => v < a ? a : v > b ? b : v;
class BadFile extends Error {}

// ---------------------------------------------------------------- reading a file (readcsv.py)
const DATE = ['date', 'day', 'time', 'timestamp', 'datetime', 'period'], ENERGY = ['kwh', 'mwh', 'wh', 'energy', 'yield', 'generation', 'production', 'output', 'pv'], WASHED = ['cleaned', 'washed', 'cleaning', 'clean', 'wash'], SUN = ['irradiance', 'irradiation', 'insolation', 'poa', 'ghi'], YES = ['1', 'true', 'yes', 'y', 'x'], UNIT = {mwh: 1000, kwh: 1, wh: .001};
const num = (s, comma) => { s = String(s).trim().replace(/[^\d,.\-+eE]/g, ''); if (!s || '-+.,'.includes(s)) return NaN; s = comma ? s.replace(/\./g, '').replace(/,/g, '.') : s.replace(/,/g, ''); return s === '' ? NaN : Number(s); };
function split(text, sep) {        // rows of a delimited file, with quotes
  const rows = []; let row = [], cell = '', q = false;
  for (let i = 0; i < text.length; i++) { const c = text[i];
    if (q) { if (c === '"') { if (text[i + 1] === '"') { cell += '"'; i++; } else q = false; } else cell += c; }
    else if (c === '"' && cell === '') q = true; else if (c === sep) { row.push(cell); cell = ''; } else if (c === '\n') { row.push(cell); rows.push(row); row = []; cell = ''; } else cell += c; }
  row.push(cell); rows.push(row); return rows;
}
function dates(raw) {
  const m = raw.map(r => /^\s*(\d{1,4})[-/. ](\d{1,2})[-/. ](\d{1,4})/.exec(r)), bad = m.map((x, i) => x ? -1 : i).filter(i => i >= 0);
  if (bad.length > .1 * raw.length) throw new BadFile(`I cannot read the dates, for example "${raw[bad[0]]}". Please use year-month-day, such as 2024-03-31.`);
  const build = o => { const out = []; for (const x of m) { if (!x) { out.push(NaN); continue; } let y = +x[1 + o.indexOf('y')]; const mo = +x[1 + o.indexOf('m')], d = +x[1 + o.indexOf('d')]; if (y < 100) y += 2000; const t = Date.UTC(y, mo - 1, d), k = new Date(t); if (k.getUTCMonth() !== mo - 1 || k.getUTCDate() !== d || mo < 1) return null; out.push(t / DAY); } return out; };
  const c = (m.every(x => !x || x[1].length === 4) ? [build('ymd')] : [build('dmy'), build('mdy')]).filter(Boolean);
  if (!c.length) throw new BadFile('Some dates do not exist in the calendar. Please use year-month-day, such as 2024-03-31.');
  if (c.length === 2) { const jump = c.map(d => { const u = uniq(d); return u.length > 1 ? median(u.slice(1).map((v, i) => v - u[i])) : 0; });
    if (jump[0] === jump[1] && c[0].some((v, i) => v !== c[1][i] && !(isNaN(v) && isNaN(c[1][i])))) throw new BadFile('I cannot tell day from month in these dates. Please use year-month-day, such as 2024-03-31.'); return c[jump[1] < jump[0] ? 1 : 0]; }
  return c[0];
}
const uniq = d => [...new Set(d.filter(v => !isNaN(v)))].sort((a, b) => a - b);
function readCsv(text) {
  const lines = text.replace(/^\ufeff/, '').split(/\r\n|\r|\n/).filter(l => l.trim()); if (lines.length < 3) throw new BadFile('The file is empty or has only a line or two.');
  if (/^PK\u0003|^%PDF|\u0000/.test(text.slice(0, 200))) throw new BadFile('This is not a text file. If it is a spreadsheet, save it as CSV first.');
  let sep = ';', most = -1; for (const s of ';\t,') { const v = median(lines.slice(0, 50).map(l => l.split(s).length - 1)); if (v > most) { most = v; sep = s; } }
  const rows = split(lines.join('\n'), sep), notes = [], words = c => c.toLowerCase().split(/[^a-z]+/).filter(Boolean), has = (c, K) => words(c).some(w => K.includes(w));
  const h = rows.slice(0, 30).findIndex(r => r.some(c => has(c, DATE)) && r.some(c => has(c, ENERGY))); if (h < 0) throw new BadFile('I need a header line with a date column and an energy column, such as: date,kwh');
  const head = rows[h], col = (K, skip = []) => head.findIndex((c, i) => has(c, K) && !skip.includes(i)), di = col(DATE), en = head.map((c, i) => i).filter(i => has(head[i], ENERGY) && i !== di && !has(head[i], SUN) && !has(head[i], WASHED));
  if (!en.length) throw new BadFile('I need an energy column, such as: date,kwh');
  const ei = en.find(i => words(head[i]).includes('kwh')) ?? en[0], wi = col(WASHED, [di, ei]), si = col(SUN, [di, ei]); if (en.length > 1) notes.push(`Used the column "${head[ei]}" for energy.`);
  const body = rows.slice(h + 1).filter(r => r.length > Math.max(di, ei) && r[di].trim()); if (!body.length) throw new BadFile('There are no rows under the header.');
  const sample = body.map(r => r[ei].trim()), comma = sep !== ',' && sample.some(v => v.includes(',')) && !sample.some(v => (/,\d{3}\.\d/.test(v) || /\.\d+$/.test(v)) && !v.split('.').at(-1).includes(','));
  let day = dates(body.map(r => r[di])); const u = Object.keys(UNIT).find(k => words(head[ei]).includes(k)); if (!u) notes.push(`The column "${head[ei]}" has no unit, so I took it as kWh.`);
  const cell = (r, i) => i >= 0 && i < r.length ? r[i].trim() : ''; let R = body.map((r, i) => ({d: day[i], k: num(r[ei], comma) * UNIT[u || 'kwh'], w: YES.includes(cell(r, wi).toLowerCase()), s: si >= 0 ? num(cell(r, si), comma) : NaN}));
  if (!R.some(r => isFinite(r.k))) throw new BadFile(`The column "${head[ei]}" has no numbers in it.`);
  R = R.filter(r => !isNaN(r.d)).sort((a, b) => a.d - b.d); const U = uniq(R.map(r => r.d)), first = U[0], n = U.at(-1) - first + 1, per = R.length / U.length; if (n > 40000) throw new BadFile('Some dates are decades apart. Please check the date column.');
  const good = R.map(r => r.k).filter(isFinite), step = good.slice(1).map((v, i) => v - good[i]), rising = good.length > 20 && step.filter(v => v >= 0).length / step.length > .98 && good.at(-1) > 5 * Math.max(median(step.map(Math.abs)), 1e-9) && good.at(-1) > good[0];
  if (U.length > 1 && median(U.slice(1).map((v, i) => v - U[i])) >= 20) throw new BadFile('These look like monthly totals. Dust shows up day by day, so I need daily readings; monthly totals cannot separate dust from weather.');
  let out = new Float64Array(n).fill(NaN); const cleaned = new Uint8Array(n), sun = new Float64Array(n).fill(NaN);
  if (rising) { notes.push('The readings only ever go up, so I read them as a meter counter and took the daily differences.'); const end = new Float64Array(n).fill(NaN); for (const r of R) if (isFinite(r.k)) end[r.d - first] = r.k; for (let i = 1; i < n; i++) out[i] = end[i] - end[i - 1]; }
  else if (per > 1.5) { notes.push(`Added up about ${Math.round(per)} readings a day into daily totals.`); const c = new Float64Array(n), t = new Float64Array(n); for (const r of R) if (isFinite(r.k)) { c[r.d - first]++; t[r.d - first] += r.k; } const m = median(c.filter(v => v > 0)); out = t.map((v, i) => c[i] >= .8 * m && c[i] ? v : NaN); }
  else { if (per > 1) notes.push('Some days appear twice; I kept the last reading of each.'); for (const r of R) out[r.d - first] = r.k; }
  const neg = out.filter(v => v < 0).length; if (neg) { notes.push(`Ignored ${neg} days with negative energy.`); out = out.map(v => v < 0 ? NaN : v); }
  for (const r of R) { const i = r.d - first; if (r.w) cleaned[i] = 1; if (isFinite(r.s)) sun[i] = (sun[i] || 0) + r.s; }
  const miss = out.filter(isNaN).length; if (miss) notes.push(`${miss} of ${n} days have no usable reading and were skipped.`);
  return {first, kwh: out, cleaned, sun: sun.some(isFinite) ? sun : null, notes};
}

// ---------------------------------------------------------------- weather file (scripts/build_tiles.py)
const bytes = s => typeof atob === 'function' ? Uint8Array.from(atob(s), c => c.charCodeAt(0)) : new Uint8Array(Buffer.from(s, 'base64'));
const tileName = (la, lo) => { const c = v => Math.floor(v / 10) * 10; return `${c(la)}_${c(Math.min(lo, 179.99))}.json`; };
function weatherAt(tile, la, lo) {
  let best = -1, bd = 9; tile.cells.forEach((c, i) => { const d = (c[0] - la) ** 2 + ((c[1] - lo) * Math.cos(la * Math.PI / 180)) ** 2; if (d < bd) { bd = d; best = i; } }); if (best < 0 || bd > 2.3) return null;
  const n = tile.days, nr = Math.ceil(n / 2), nb = Math.ceil(n / tile.block), S = bytes(tile.sun), R = bytes(tile.rain), U = bytes(tile.dust), Q = bytes(tile.temp), lg = Math.log(tile.dustRange[1] / tile.dustRange[0]), sun = new Float64Array(n), rain = new Float64Array(n), dust = new Float64Array(n);
  for (let d = 0; d < n; d++) { const s = S[best * n + d], r = R[best * nr + (d >> 1)], u = U[best * nb + (d / tile.block | 0)]; sun[d] = s === 255 ? NaN : s * tile.sunStep; rain[d] = tile.rainEdges[d & 1 ? r & 15 : r >> 4]; dust[d] = u ? tile.dustRange[0] * Math.exp((u - 1) / 254 * lg) : 0; }
  return {start: parse(tile.start), sun, rain, dust, temp: [...Q.subarray(best * 12, best * 12 + 12)].map(v => v / 2 - 60)};      // dust: g/m2 a day on flat glass
}

// ---------------------------------------------------------------- sunlight to kWh: one day's sun spread over its hours, then the yield chain in short form
const rad = Math.PI / 180, SYS = 1 - .97 * .98 * .98 * .995 * .985 * .99;
const defaultTilt = la => clip(Math.abs(la), 10, 35);
/** Hourly output of 1 kW of clean panels, before the inverter. H: kWh/m2 that day on flat ground; T: mean air temperature. */
function dcDay(H, doy, T, s, out) {
  const ph = s.lat * rad, dec = 23.45 * rad * Math.sin(2 * Math.PI * (284 + doy) / 365), cosws = clip(-Math.tan(ph) * Math.tan(dec), -1, 1), ws = Math.acos(cosws), e0 = 1 + .033 * Math.cos(2 * Math.PI * doy / 365), H0 = 24 / Math.PI * 1.3608 * e0 * (Math.cos(ph) * Math.cos(dec) * Math.sin(ws) + ws * Math.sin(ph) * Math.sin(dec)), kt = clip(H / Math.max(H0, .05), 0, .85), fd = kt < .17 ? .99 : clip(1.188 - 2.272 * kt + 9.473 * kt ** 2 - 21.865 * kt ** 3 + 14.648 * kt ** 4, .2, .99);
  const a = .409 + .5016 * Math.sin(ws - 60 * rad), b = .6609 - .4767 * Math.sin(ws - 60 * rad), g = new Float64Array(24), f = new Float64Array(24); let G = 0, F = 0;
  for (let h = 0; h < 24; h++) { const c = Math.cos((h + .5 - 12) * 15 * rad) - cosws; if (Math.abs(h + .5 - 12) * 15 * rad < ws && c > 0) { f[h] = c; g[h] = c * (a + b * Math.cos((h + .5 - 12) * 15 * rad)); F += c; G += g[h]; } }
  for (let h = 0; h < 24; h++) { out[h] = 0; if (!G || g[h] <= 0) continue;
    const w = (h + .5 - 12) * 15 * rad, cz = Math.sin(ph) * Math.sin(dec) + Math.cos(ph) * Math.cos(dec) * Math.cos(w), glob = H * g[h] / G, dif = Math.min(glob, fd * H * f[h] / F), ext = 1.361 * e0, dni = Math.min((glob - dif) / Math.max(cz, .065), ext);
    const E = -Math.cos(dec) * Math.sin(w), N = Math.cos(ph) * Math.sin(dec) - Math.sin(ph) * Math.cos(dec) * Math.cos(w); let nx, ny, nz;       // direction to the sun; panel normal
    if (s.tracking) { let r = Math.atan2(E, cz); const p = Math.abs(Math.cos(r)) / .35; if (p < 1) r -= Math.sign(r) * Math.acos(p); r = clip(r, -60 * rad, 60 * rad); nx = Math.sin(r); ny = 0; nz = Math.cos(r); } else { const t = s.tilt * rad, z = s.azimuth * rad; nx = Math.sin(t) * Math.sin(z); ny = Math.sin(t) * Math.cos(z); nz = Math.cos(t); }
    const ci = Math.max(0, E * nx + N * ny + cz * nz), Ai = dni / ext, beam = dni * ci, sky = dif * (Ai * Math.min(ci / Math.max(cz, .065), 5) + (1 - Ai) * (1 + nz) / 2), gr = .2 * glob * (1 - nz) / 2, poa = beam + sky + gr;
    const seen = beam * (ci > .05 ? clip(1 - .05 * (1 / ci - 1), 0, 1) : 0) + .95 * sky + .9 * gr, cell = T + 5 * Math.cos(2 * Math.PI * (h - 14.5) / 24) + poa * 1000 * .81 / (s.roof ? 20 : 29); out[h] = seen * Math.max(0, 1 - .0035 * (cell - 25)) * (1 - SYS); }
}
function ac(dc, dcac) { if (dc <= 0) return 0; const lim = 1 / dcac / .96, z = dc / lim; return Math.min(Math.max(0, .96 / .9637 * (-.0162 * z - .0059 / z + .9858) * dc), .96 * lim) * .97; }

// ---------------------------------------------------------------- what a kWh is worth (money.py)
const SHAPES = {home: [1.03, .9, .8, .73, .7, .69, .68, .76, .89, .94, .95, 1.01, 1.04, .95, .94, .93, .92, .98, 1.15, 1.41, 1.5, 1.49, 1.39, 1.22], business: [.58, .5, .48, .47, .46, .48, .56, .69, .82, 1.06, 1.27, 1.35, 1.36, 1.37, 1.38, 1.38, 1.39, 1.4, 1.39, 1.36, 1.31, 1.23, .99, .72], mixed: [.78, .71, .67, .65, .63, .66, .74, .83, .91, 1.05, 1.13, 1.17, 1.19, 1.16, 1.16, 1.17, 1.17, 1.19, 1.24, 1.28, 1.27, 1.23, 1.1, .91], constant: Array(24).fill(1)};
const STEPS = (() => { const v = [-1.282, -.524, 0, .524, 1.282].map(z => Math.exp(.25 * z)), m = sum(v) / 5; return v.map(x => x / m); })(), LEVELS = 33, GAP = .8 / 32;
/** Clean and dusty output: table[level][day * 24 + hour], kWh. dc: hourly, 1 kW, clean, before the inverter. */
function outputTable(dc, kwp, dcac) { return Array.from({length: LEVELS}, (_, g) => Float32Array.from(dc, v => ac(v * (1 - g * GAP), dcac) * kwp)); }
const at = (T, d, loss) => { const v = clip(loss / GAP, 0, LEVELS - 1 - 1e-6), k = v | 0, w = v - k; return T[k][d] * (1 - w) + T[k + 1][d] * w; };
function checkTariff(t) {        // returns a plain message if something is missing
  if (t.sell == null) t.sell = t.buy; t.netting ||= 'hour'; t.shape ||= 'mixed'; if (t.sell === t.buy && t.limit == null) return '';
  if (t.selfUse == null && t.useKwh == null) return 'Also give the share of your solar you use on site, or the electricity you use per day.';
  if (t.limit === 0 && t.useKwh == null) return 'With no export allowed, the self-use share says nothing. Give the electricity you use per day instead.';
  if (t.netting !== 'hour' && t.useKwh == null) return 'Monthly or yearly netting needs the electricity you use per day.'; return '';
}
class Meter {
  constructor(out, t, first, dusty) {
    const D = out[0].length / 24, simple = t.sell === t.buy && t.limit == null, shape = SHAPES[t.shape].map(v => v / 24); this.t = t; this.D = D; let use = Infinity; const lim = t.limit ?? Infinity;
    if (!simple || t.useKwh != null) { if (t.useKwh != null) use = t.useKwh; else {
      const real = new Float64Array(D * 24); let top = 1e-9; for (let d = 0; d < D; d++) { let s = 0; for (let h = 0; h < 24; h++) { const v = clip((dusty ? dusty[d] : 0) / GAP, 0, LEVELS - 1 - 1e-6), k = v | 0, w = v - k; s += real[d * 24 + h] = out[k][d * 24 + h] * (1 - w) + out[k + 1][d * 24 + h] * w; } top = Math.max(top, s); }
      const share = k => { let u = 0, e = 0; for (let i = 0; i < real.length; i++) { const g = real[i]; if (g <= 0) continue; const need = shape[i % 24] * k; for (const q of STEPS) { const a = Math.min(g, need * q); u += a; e += Math.min(g - a, lim); } } return u / Math.max(u + e, 1e-12); };
      let lo = 0, hi = top * 50; for (let i = 0; i < 40; i++) { const m = (lo + hi) / 2; if (share(m) < t.selfUse) lo = m; else hi = m; } use = hi; } }
    this.use = use; const mk = () => out.map(() => new Float64Array(D)); this.out = mk(); this.used = mk(); this.sold = mk();
    for (let g = 0; g < LEVELS; g++) for (let d = 0; d < D; d++) { let O = 0, U = 0, S = 0; for (let h = 0; h < 24; h++) { const v = out[g][d * 24 + h]; if (!(v > 0)) continue; O += v; if (use === Infinity) { U += v; continue; } const need = use * shape[h]; for (const q of STEPS) { const a = Math.min(v, need * q); U += a / 5; S += Math.min(v - a, lim) / 5; } } this.out[g][d] = O; this.used[g][d] = U; this.sold[g][d] = S; }
    let m = -1, last = null; this.period = Int32Array.from({length: D}, (_, d) => { if (t.netting === 'year') return Math.floor((D - 1 - d) / 365); if (t.netting === 'month') { const k = monthOf(first + d); if (k !== last) { m++; last = k; } return m; } return d; });
    this.need = new Float64Array(Math.max(...[this.period[0], this.period[D - 1]]) + 1); for (let d = 0; d < D; d++) this.need[this.period[d]] += use; this.value0 = this.value(() => 0);
  }
  value(loss) {      // loss: day -> share of light lost
    const {t, D} = this; if (t.netting === 'hour') { let v = 0; for (let d = 0; d < D; d++) { const l = loss(d); v += t.buy * at(this.used, d, l) + t.sell * at(this.sold, d, l); } return v; }
    const tot = new Float64Array(this.need.length); for (let d = 0; d < D; d++) { const l = loss(d); tot[this.period[d]] += at(this.used, d, l) + at(this.sold, d, l); } let v = 0; for (let p = 0; p < tot.length; p++) { const u = Math.min(tot[p], this.need[p]); v += t.buy * u + t.sell * (tot[p] - u); } return v;
  }
  lost(loss) { return this.value0 - this.value(loss); }
  where(loss) { let u = 0, e = 0, a = 0; for (let d = 0; d < this.D; d++) { const l = loss(d); u += this.used[0][d] - at(this.used, d, l); e += this.sold[0][d] - at(this.sold, d, l); a += this.out[0][d] - at(this.out, d, l); } return [u, e, Math.max(a - u - e, 0)]; }
}

// ---------------------------------------------------------------- the dust fit (owndata.py)
const SIZE = .25, AGEING = .02, SEASON = .1, HALF = .03, DRIFT_DAYS = 20, CLOUD = 2, WASH = [1, 2.5, 5, 10, 20], EDGE = [.15, .4, .7, .9], LEFT0 = .65, HAND = .15, TRUST = .5, VARY = .7, KNOT = 45, MEMORY = 90, DRIFTS = [.025, .045, .08], DRIFT_P = [.35, .45, .2], MIN_DAYS = 45, LOWRANK = [SIZE, AGEING, SEASON, SEASON, HALF, HALF], P0 = 5;
const erf = x => { const s = x < 0 ? -1 : 1; x = Math.abs(x); const t = 1 / (1 + .3275911 * x); return s * (1 - ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - .284496736) * t + .254829592) * t * Math.exp(-x * x)); };
const phi = x => (1 + erf(x / Math.SQRT2)) / 2, hsu = (m, cap) => cap * erf(.17 * Math.max(m, 0) ** .8473 * .3437 / cap);
function lossTable(cap) {        // loss at 4096 dust masses, even steps in the square root: the full formula costs too much a million times over
  const n = 4096, top = Math.sqrt(400), k = (n - 1) / top, L = new Float64Array(n + 1); for (let i = 0; i <= n; i++) L[i] = hsu((i / k) ** 2, cap); return m => { const v = Math.min(Math.sqrt(m) * k, n - 1), i = v | 0; return L[i] + (L[i + 1] - L[i]) * (v - i); };
}
function matchYearly(dust, rain, loss, cap) {
  const f = lossTable(cap), skip = Math.min(60, Math.floor(dust.length / 3)), xs = [], ys = [];
  for (let i = 0; i < 60; i++) { const k = .01 * 10000 ** (i / 59); let m = 0, s = 0; for (let d = 0; d < dust.length; d++) { m = (rain[d] >= 5 ? 0 : m) + k * dust[d]; if (d >= skip) s += f(m); } xs.push(Math.log(Math.max(s / (dust.length - skip), 1e-9))); ys.push(Math.log(k)); }
  const v = Math.log(loss); if (v <= xs[0]) return Math.exp(ys[0]); for (let i = 1; i < 60; i++) if (v <= xs[i]) return Math.exp(ys[i - 1] + (ys[i] - ys[i - 1]) * (v - xs[i - 1]) / Math.max(xs[i] - xs[i - 1], 1e-12)); return Math.exp(ys[59]);
}
const random = seed => { let a = seed >>> 0, spare = null; const u = () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; return {u, n: () => { if (spare !== null) { const s = spare; spare = null; return s; } const r = Math.sqrt(-2 * Math.log(1 - u())), t = 2 * Math.PI * u(); spare = r * Math.sin(t); return r * Math.cos(t); }}; };
function chol(A, n) { const L = new Float64Array(n * n); for (let i = 0; i < n; i++) for (let j = 0; j <= i; j++) { let s = A[i * n + j]; for (let k = 0; k < j; k++) s -= L[i * n + k] * L[j * n + k]; L[i * n + j] = i === j ? Math.sqrt(s) : s / L[j * n + j]; } return L; }
/** Everything that is not dust, as a Gaussian: size, ageing and season (six fixed shapes) plus a slow drift plus daily noise.
 *  The drift has no memory beyond yesterday, so a Kalman filter does in T steps what owndata.py does with a T x T matrix. Same answer. */
function gauss(t, doy, sd, drift) {
  const T = t.length, K = new Float64Array(T), S = new Float64Array(T), F = new Float64Array(T); let P = drift * drift, half = 0, mean = 0; for (const v of t) mean += v / T;
  for (let i = 0; i < T; i++) { const V = P + sd[i] * sd[i]; K[i] = P / V; S[i] = 1 / Math.sqrt(V); half += Math.log(V) / 2; const f = i < T - 1 ? Math.exp(-(t[i + 1] - t[i]) / DRIFT_DAYS) : 0; F[i] = f; P = f * f * (P - K[i] * P) + drift * drift * (1 - f * f); }
  const white = x => { const w = new Float64Array(T); let m = 0; for (let i = 0; i < T; i++) { const e = x[i] - m; w[i] = e * S[i]; m = F[i] * (m + K[i] * e); } return w; };
  const back = y => { const x = new Float64Array(T); let l = 0; for (let i = T - 1; i >= 0; i--) { x[i] = y[i] * S[i] + F[i] * K[i] * l; l = -y[i] * S[i] + F[i] * (1 - K[i]) * l; } return x; };
  const V = LOWRANK.map((s, j) => white(Float64Array.from({length: T}, (_, i) => { const w = 2 * Math.PI * doy[i] / 365.25; return s * [1, (t[i] - mean) / 365.25, Math.sin(w), Math.cos(w), Math.sin(2 * w), Math.cos(2 * w)][j]; }))), M = new Float64Array(36);
  for (let a = 0; a < 6; a++) for (let b = 0; b < 6; b++) { let s = a === b ? 1 : 0; for (let i = 0; i < T; i++) s += V[a][i] * V[b][i]; M[a * 6 + b] = s; } const L = chol(M, 6); for (let a = 0; a < 6; a++) half += Math.log(L[a * 7]);
  const low = p => { const r = new Float64Array(6); for (let a = 0; a < 6; a++) { let s = p[a]; for (let k = 0; k < a; k++) s -= L[a * 6 + k] * r[k]; r[a] = s / L[a * 7]; } return r; }, up = p => { const r = new Float64Array(6); for (let a = 5; a >= 0; a--) { let s = p[a]; for (let k = a + 1; k < 6; k++) s -= L[k * 6 + a] * r[k]; r[a] = s / L[a * 7]; } return r; }, dots = w => V.map(v => { let s = 0; for (let i = 0; i < T; i++) s += v[i] * w[i]; return s; });
  return {half, K, S, F, V, L, quad(x) { const w = white(x), r = low(dots(w)); let q = 0; for (const v of w) q += v * v; for (const v of r) q -= v * v; return q; }, solve(x) { const w = white(x), r = up(low(dots(w))); for (let i = 0; i < T; i++) for (let a = 0; a < 6; a++) w[i] -= V[a][i] * r[a]; return back(w); }};
}
/** kwh, clean, dust, rain, cleaned, doy: one per day. before: {dust, rain} for the year up to day one. through: output left at each dust level per day, or null. */
function fit(o) {
  const {kwh, clean, dust, rain, before, mult, sd, cap = .5, trust = TRUST, particles: N0 = 800, seed = 0, through = null, onStep} = o, T = kwh.length, cleaned = o.cleaned || new Uint8Array(T), rng = random(seed + 1), loss = lossTable(cap);
  const q = kwh.map((v, i) => clean[i] > 0 && v > 0 ? v / clean[i] : NaN), mid = median([...q].filter(isFinite)), fault = new Uint8Array(T), ok = [];
  for (let i = 0; i < T; i++) { fault[i] = q[i] < .35 * mid || isFinite(kwh[i]) && clean[i] > 0 && kwh[i] <= 0 ? 1 : 0; if (isFinite(q[i]) && !fault[i] && q[i] < 2.5 * mid) ok.push(i); }
  const n0 = ok.length; if (n0 < MIN_DAYS) throw new BadFile(`Only ${n0} days could be used. At least ${MIN_DAYS} are needed.`);
  const left = (l, d) => through ? Math.log(Math.max(at(through, d, l), 1e-3)) : Math.log1p(-l), T0 = before ? before.dust.length : 0, all = T0 + T, D = new Float64Array(all), W = new Float64Array(all); if (before) { D.set(before.dust); W.set(before.rain); } D.set(dust, T0); W.set(rain, T0);
  const nk = Math.ceil((all + KNOT) / KNOT), KC = new Float64Array(nk * nk); for (let i = 0; i < nk; i++) for (let j = 0; j < nk; j++) KC[i * nk + j] = Math.exp(-Math.abs(i - j) * KNOT / MEMORY) + (i === j ? 1e-9 : 0); const C = chol(KC, nk), X = P0 + nk;
  const norm = Float64Array.from({length: all}, (_, d) => { const k = d / KNOT | 0, w = d / KNOT - k; let s = 0; for (let j = 0; j < nk; j++) s += (C[k * nk + j] * (1 - w) + (k + 1 < nk ? C[(k + 1) * nk + j] : 0) * w) ** 2; return VARY / Math.sqrt(s); });
  function world(x, N) {       // x: X rows of N independent normals
    const L = new Float32Array(T * N), rate = new Float32Array(T * N), end = new Float64Array(N), m0 = new Float64Array(N), hand = new Float64Array(N), base = new Float64Array(N), wash = new Float64Array(N), keep = new Float64Array(N), knots = new Float64Array(nk);
    for (let p = 0; p < N; p++) {
      const u = phi(x[N + p]); let w = 0; while (w < 4 && u > EDGE[w]) w++; const thr = wash[p] = WASH[w], v = phi(x[2 * N + p]), kp = keep[p] = v < LEFT0 ? 0 : .8 * (v - LEFT0) / .35, start = phi(x[3 * N + p]) > .5, hd = hand[p] = HAND * phi(x[4 * N + p]), b = base[p] = mult * Math.exp(sd * x[p]);
      for (let i = 0; i < nk; i++) { let s = 0; for (let j = 0; j <= i; j++) s += C[i * nk + j] * x[(P0 + j) * N + p]; knots[i] = s; }
      let m = 0; for (let d = 0; d < all; d++) { const k = d / KNOT | 0, f = d / KNOT - k, r = b * Math.exp(norm[d] * (knots[k] * (1 - f) + (k + 1 < nk ? knots[k + 1] : 0) * f)), i = d - T0; if (i === 0) { if (!start) m = 0; m0[p] = m; } if (i >= 0 && cleaned[i]) m *= hd; m = (W[d] >= thr ? m * kp : m) + r * D[d]; if (i >= 0) { L[i * N + p] = loss(m); rate[i * N + p] = r; } } end[p] = m;
    } return {L, rate, end, m0, hand, base, wash, keep, N};
  }
  const t = Float64Array.from(ok), dd = ok.map(i => o.doy[i]), y = Float64Array.from(ok, i => Math.log(q[i])), shape = Float64Array.from(ok, i => { let top = 1e-9; for (let j = Math.max(0, i - 15); j <= Math.min(T - 1, i + 15); j++) if (clean[j] > top) top = clean[j]; return 1 + CLOUD * clip(1 - clean[i] / top, 0, 1); });
  let heavy = new Float64Array(n0).fill(1); const x0 = Float64Array.from({length: X * N0}, rng.n), first = world(x0, N0); let ref = Float64Array.from(ok, (i, j) => y[j] - left(median(first.L.subarray(i * N0, (i + 1) * N0)), i));
  const dif = Array.from(ref.subarray(1), (v, i) => Math.abs(v - ref[i])); let noise = Math.max(1.48 * median(dif) / Math.SQRT2 / median(shape), .01), drift = .04, G; const sds = n => shape.map((s, i) => n * s * heavy[i]);
  function tune() { const score = (n, f) => { const g = gauss(t, dd, sds(n), f); return -g.quad(ref) / 2 - g.half - Math.log(f / .04) ** 2 / 2 / .25; };
    for (const s of [1.5, 1.2]) for (let k = 0; k < 4; k++) { let b = [-Infinity]; for (const [n, f] of [[noise, drift], [noise * s, drift], [noise / s, drift], [noise, drift * s], [noise, drift / s]]) { const c = score(n, f); if (c > b[0]) b = [c, n, f]; } if (b[1] === noise && b[2] === drift) break; [, noise, drift] = b; }
    const g = gauss(t, dd, sds(noise), drift).solve(ref); heavy = heavy.map((h, i) => { const e = (noise * shape[i] * h) ** 2 * g[i]; return Math.max(1, Math.sqrt((4 + (e / (noise * shape[i])) ** 2) / 5)); }); }
  function chi(v) {       // every dust history is judged under every drift size
    const N = v.N, Z = new Float64Array(n0 * N); for (let i = 0; i < n0; i++) for (let p = 0, a = ok[i] * N; p < N; p++) Z[i * N + p] = y[i] - left(v.L[a + p], ok[i]);
    const S = new Float64Array(N).fill(-Infinity); for (const g of G) { const m = new Float64Array(N), qd = new Float64Array(N), R = new Float64Array(6 * N);
      for (let i = 0; i < n0; i++) { const s = g.S[i], k = g.K[i], f = g.F[i], r = i * N, [v0, v1, v2, v3, v4, v5] = g.V, a = v0[i], b = v1[i], c = v2[i], d = v3[i], e = v4[i], h = v5[i]; for (let p = 0; p < N; p++) { const z = Z[r + p] - m[p], w = z * s; m[p] = f * (m[p] + k * z); qd[p] += w * w; R[p] += a * w; R[N + p] += b * w; R[2 * N + p] += c * w; R[3 * N + p] += d * w; R[4 * N + p] += e * w; R[5 * N + p] += h * w; } }
      const r = new Float64Array(6); for (let p = 0; p < N; p++) { let e = qd[p]; for (let a = 0; a < 6; a++) { let s = R[a * N + p]; for (let k = 0; k < a; k++) s -= g.L[a * 6 + k] * r[k]; r[a] = s / g.L[a * 7]; e -= r[a] * r[a]; } const l = g.lp - e / 2, b = Math.max(S[p], l); S[p] = b + Math.log(Math.exp(S[p] - b) + Math.exp(l - b)); } } return S;
  }
  let v, N; for (let stage = 0; stage < 2; stage++) {
    tune(); G = DRIFTS.map((f, i) => { const g = gauss(t, dd, sds(noise), f); g.lp = Math.log(DRIFT_P[i]) - g.half; return g; }); N = stage ? N0 : N0 >> 1; let x = new Float64Array(X * N); for (let r = 0; r < X; r++) x.set(x0.subarray(r * N0, r * N0 + N), r * N); let ll = chi(world(x, N)), b = 0, beta = .5;
    while (b < trust) {
      const top = Math.max(...ll), ess = c => { let s = 0, s2 = 0; for (const l of ll) { const w = Math.exp((c - b) * (l - top)); s += w; s2 += w * w; } return s * s / s2; }; let nb = trust; if (ess(trust) < .5 * N) { let lo = b, hi = trust; for (let i = 0; i < 25; i++) { const m = (lo + hi) / 2; if (ess(m) > .5 * N) lo = m; else hi = m; } nb = Math.max(lo, b + 1e-5); }
      const w = ll.map(l => Math.exp((nb - b) * (l - top))), tot = sum(w), nx = new Float64Array(x.length), nl = new Float64Array(N), u0 = rng.u(); let c = w[0], k = 0; for (let p = 0; p < N; p++) { while (k < N - 1 && c / tot < (u0 + p) / N) c += w[++k]; nl[p] = ll[k]; for (let r = 0; r < X; r++) nx[r * N + p] = x[r * N + k]; } x = nx; ll = nl; b = nb; onStep?.((stage + b / trust) / 2);
      for (let mv = 0, end = b < trust ? 4 : 8; mv < end; mv++) { const y2 = x.slice(), c1 = Math.sqrt(1 - beta * beta); for (let i = 0; i < y2.length; i++) if (!(mv % 2) || rng.u() < .4) y2[i] = c1 * x[i] + beta * rng.n(); const ln = chi(world(y2, N)); let yes = 0; for (let p = 0; p < N; p++) if (Math.log(rng.u()) < b * (ln[p] - ll[p])) { yes++; ll[p] = ln[p]; for (let r = 0; r < X; r++) x[r * N + p] = y2[r * N + p]; } beta = clip(beta * Math.exp(yes / N - .3), .05, .95); }
    }
    v = world(x, N); ref = Float64Array.from(ok, (i, j) => { let s = 0; for (let p = 0; p < N; p++) s += v.L[i * N + p]; return y[j] - left(s / N, i); });
  }
  const zbar = Float64Array.from(ok, (i, j) => { let s = 0; for (let p = 0; p < N; p++) s += left(v.L[i * N + p], i); return y[j] - s / N; }), alpha = gauss(t, dd, sds(noise), drift).solve(zbar), used = new Uint8Array(T); for (const i of ok) used[i] = 1;
  return {...v, prior: first, ok: used, days: n0, fault, noise, drift, size: Math.exp(SIZE ** 2 * sum(alpha)), cap, loss, seed};
}
/** Low, middle, high (or any shares) of equally likely values. */
function quantiles(v, q = [.1, .5, .9]) { const s = Float64Array.from(v).sort(), n = s.length; return q.map(u => { const a = clip(u * n - .5, 0, n - 1), i = Math.min(a | 0, n - 2); return s[i] + (s[i + 1] - s[i]) * (a - i); }); }
function shareLost(L, N, w) { const s = new Float64Array(N), tot = sum(w); for (let i = 0; i < w.length; i++) if (w[i]) for (let p = 0; p < N; p++) s[p] += L[i * N + p] * w[i]; return quantiles(s.map(v => v / tot)); }

// ---------------------------------------------------------------- an owner's file, start to finish
const EVERY = [7, 14, 30, 60, 90, 180, 365];
/** o: text, tile, lat, lon, kwp, curve {mid, low, high: yearly loss if never cleaned, from the map}, tariff, washCost, tilt, azimuth, tracking, roof, dcac, cap */
function analyse(o, onStep) {
  const missing = o.tariff && checkTariff(o.tariff); if (missing) throw new BadFile(missing);
  const r = readCsv(o.text), notes = [...r.notes], w = weatherAt(o.tile, o.lat, o.lon); if (!w) throw new BadFile('There is no bundled weather for this spot. Pick the nearest point on land.');
  const s = {lat: o.lat, lon: o.lon, tilt: o.tilt ?? defaultTilt(o.lat), azimuth: o.azimuth ?? (o.lat >= 0 ? 180 : 0), tracking: !!o.tracking, roof: !!o.roof}, dcac = o.dcac || 1.2, cap = o.cap ?? .5, end = w.start + w.sun.length;
  const a = Math.max(r.first, w.start), b = Math.min(r.first + r.kwh.length, end); if (b - a < MIN_DAYS) throw new BadFile(`This page carries weather from ${iso(w.start)} to ${iso(end - 1)}. Your file runs from ${iso(r.first)} to ${iso(r.first + r.kwh.length - 1)}. For other dates, use the command-line tool below.`);
  if (a > r.first || b < r.first + r.kwh.length) notes.push(`Used ${iso(a)} to ${iso(b - 1)}, the part this page has weather for.`);
  const T = b - a, cut = v => v.slice(a - r.first, b - r.first), kwh = cut(r.kwh), cleaned = cut(r.cleaned), own = r.sun && cut(r.sun), days = Array.from({length: T}, (_, i) => a + i), doy = days.map(doyOf), k0 = a - w.start, dc = new Float64Array(T * 24), buf = new Float64Array(24), cosT = Math.cos((s.tracking ? 25 : s.tilt) * rad);
  if (kwh.filter(isFinite).length < MIN_DAYS) throw new BadFile(`The file has ${kwh.filter(isFinite).length} usable days. I need at least ${MIN_DAYS}, and 90 or more is better.`);
  for (let i = 0; i < T; i++) { const H = w.sun[k0 + i]; if (isFinite(H)) { dcDay(H, doy[i], w.temp[monthOf(days[i])], s, buf); dc.set(buf, i * 24); } }
  const table = outputTable(dc, o.kwp, dcac), daily = table.map(g => Float64Array.from({length: T}, (_, i) => { let v = 0; for (let h = 0; h < 24; h++) v += g[i * 24 + h]; return v; })); let clean = Float64Array.from(daily[0], (v, i) => isFinite(w.sun[k0 + i]) && v > 0 ? v : NaN);
  if (own) { clean = own.map((h, i) => isFinite(h) && h > 0 ? h * o.kwp * .8 * (1 - .0035 * (w.temp[monthOf(days[i])] - 5)) : NaN); notes.push('Used your own irradiance readings instead of satellite sunlight.'); }
  if (clean.filter(isFinite).length < MIN_DAYS) throw new BadFile(own ? 'The irradiance column covers too few days. Remove it to use satellite sunlight instead.' : 'Too few of these days have sunlight data.');
  const q = median([...kwh].map((v, i) => v / clean[i]).filter(isFinite)); if (!(q > .25 && q < 2.5)) throw new BadFile(`Your output is ${q.toPrecision(2)} times what a ${o.kwp} kW system should make here. Please check the system size, the place and the energy unit.`);
  const dust = w.dust.map(v => v * cosT), Y3 = 1096, near = Array.from({length: 366}, (_, k) => { let n = 0, t = 0; for (let d = 0; d < Y3; d++) if (Math.abs(((doyOf(w.start + d) - k - 1 + 548) % 365) - 183) <= 7) { n++; t += dust[d]; } return t / Math.max(n, 1); });
  const B = {dust: new Float64Array(365), rain: new Float64Array(365)}; let made = 0; for (let i = 0; i < 365; i++) { const d = k0 - 365 + i; if (d >= 0) { B.dust[i] = dust[d]; B.rain[i] = w.rain[d]; } else { made++; const e = ((d % 1096) + 1096) % 1096; B.dust[i] = near[doyOf(w.start + d) - 1]; B.rain[i] = w.rain[e]; } }
  const D = dust.slice(k0, k0 + T), Rn = w.rain.slice(k0, k0 + T), mult = matchYearly(dust.subarray(0, Y3), w.rain.subarray(0, Y3), Math.max(o.curve.mid, 1e-4), cap), sd = Math.max(Math.log(o.curve.high / o.curve.low) / 2 / 1.2816, .05);
  let through = daily.map((g, l) => g.map((v, i) => daily[0][i] > 0 ? v / daily[0][i] : 1 - l * GAP)), hides = 0; for (let l = 1; l < 17; l++) { let n = 0, t = 0; for (let i = 0; i < T; i++) { n += (through[l][i] - 1 + l * GAP) * daily[0][i]; t += daily[0][i]; } hides = Math.max(hides, n / t); }
  if (hides <= .002) through = null;
  const f = fit({kwh, clean, dust: D, rain: Rn, before: B, mult, sd, cleaned, doy, cap, through, onStep, seed: o.seed || 0}), N = f.N, base = clean.map((v, i) => f.ok[i] ? v * f.size : 0), lose = through ? (l, d) => 1 - at(through, d, l) : l => l, O = new Float32Array(T * N), PO = new Float32Array(T * f.prior.N);
  for (let i = 0; i < T; i++) { for (let p = 0; p < N; p++) O[i * N + p] = lose(f.L[i * N + p], i); for (let p = 0; p < f.prior.N; p++) PO[i * f.prior.N + p] = lose(f.prior.L[i * f.prior.N + p], i); }
  const share = shareLost(O, N, base), before = shareLost(PO, f.prior.N, base), total = sum(base), daily3 = days.map((_, i) => quantiles(O.subarray(i * N, (i + 1) * N))), mean = Float64Array.from(days, (_, i) => sum(O.subarray(i * N, (i + 1) * N)) / N), meanL = Float64Array.from(days, (_, i) => sum(f.L.subarray(i * N, (i + 1) * N)) / N);
  const out = {first: a, days: f.days, T, kwh: share.map(v => v * total), share, before, size: f.size, daily: daily3, today: daily3[T - 1], ratio: Array.from(kwh, (v, i) => v / clean[i] / f.size), ok: f.ok, cleaned, rain: Rn, notes, actual: sum([...kwh].filter(isFinite)), faultDays: sum(f.fault), faultKwh: sum(days.map((_, i) => f.fault[i] ? clean[i] * f.size * (1 - mean[i]) - kwh[i] : 0)), learned: 1 - (share[2] - share[0]) / Math.max(before[2] - before[0], 1e-9), hides, noise: f.noise, kwp: o.kwp, lat: o.lat, lon: o.lon};
  const scale = (tab, k) => tab.map(g => g.map((v, i) => v * k(i / 24 | 0))), tar = o.tariff; let meter = null;
  if (tar) {       // money, hour by hour
    meter = new Meter(scale(table, i => f.ok[i] && daily[0][i] > 0 ? base[i] / daily[0][i] : 0), tar, a, meanL); const cash = Float64Array.from({length: N}, (_, p) => meter.lost(d => f.L[d * N + p])), wh = [0, 0, 0]; for (let p = 0; p < N; p += 4) meter.where(d => f.L[d * N + p]).forEach((v, i) => wh[i] += v * 4 / N); out.cash = quantiles(cash); out.split = wh; out.each = sum(cash) / N / Math.max(sum(mean.map((v, i) => v * base[i])), 1e-9); out.tariff = tar;
    if (tar.netting === 'year' && T < 330) notes.push('The file covers less than a year, so the yearly netting was worked out on the days you gave.');
  }
  out.worth = []; for (let i = 0; i < T; i++) if (cleaned[i]) {       // each marked wash: the same record without it
    const L2 = new Float32Array(T * N); for (let p = 0; p < N; p++) { let m = f.m0[p]; for (let d = 0; d < T; d++) { if (cleaned[d] && d !== i) m *= f.hand[p]; m = (Rn[d] >= f.wash[p] ? m * f.keep[p] : m) + f.rate[d * N + p] * D[d]; L2[d * N + p] = f.loss(m); } }
    out.worth.push({day: days[i], kwh: quantiles(Float64Array.from({length: N}, (_, p) => { let s = 0; for (let d = i; d < T; d++) if (base[d]) s += base[d] * (lose(L2[d * N + p], d) - O[d * N + p]); return s; }))[1], cash: meter ? quantiles(Float64Array.from({length: N}, (_, p) => meter.lost(d => L2[d * N + p]) - meter.lost(d => f.L[d * N + p])))[1] : null}); }
  if (tar && o.washCost != null) {       // the coming year, under each of the three bundled years of weather
    const rng = random(7), P = 200, now = new Float64Array(P * 3), cost = EVERY.map(() => new Float64Array(P * 3)), fix = f.size * (own ? sum(clean.map((v, i) => isFinite(v) ? v : 0)) / sum(clean.map((v, i) => isFinite(v) ? daily[0][i] : 0)) : 1), t2 = {...tar}; if (meter.use !== Infinity) { t2.useKwh = meter.use; t2.selfUse = null; }
    for (let yr = 0; yr < 3; yr++) { const ix = Array.from({length: 365}, (_, i) => ((doy[T - 1] % 365) + i + 365 * yr) % 1095), dc2 = new Float64Array(365 * 24); ix.forEach((d, i) => { const H = w.sun[d]; dcDay(isFinite(H) ? H : 0, doyOf(w.start + d), w.temp[monthOf(w.start + d)], s, buf); dc2.set(buf, i * 24); }); const m2 = new Meter(outputTable(dc2, o.kwp * fix, dcac), t2, w.start + ix[0], null);
      for (let g = 0; g < P; g++) { const p = rng.u() * N | 0, rate = f.base[p] * Math.exp(VARY * rng.n()), L = new Float64Array(365), run = (every, m) => { for (let i = 0; i < 365; i++) { if (every < 365 && i % every === 0) m *= f.hand[p]; const d = ix[i]; m = (w.rain[d] >= f.wash[p] ? m * f.keep[p] : m) + rate * dust[d]; L[i] = f.loss(m); } return m2.lost(d => L[d]); }; const never = run(365, f.end[p]); now[yr * P + g] = never - run(365, f.end[p] * f.hand[p]); EVERY.forEach((n, j) => cost[j][yr * P + g] = (n >= 365 ? never : run(n, f.end[p])) + (n >= 365 ? 0 : Math.ceil(365 / n) * o.washCost)); } onStep?.(1); }
    out.now = quantiles(now); let pays = 0; for (let g = 0; g < P; g++) if ((now[g] + now[P + g] + now[2 * P + g]) / 3 > o.washCost) pays++; out.pays = pays / P; out.plan = EVERY.map((n, j) => [n, sum(cost[j]) / cost[j].length]); const best = out.plan.reduce((x, y) => y[1] < x[1] ? y : x); out.best = best[0]; out.saves = out.plan.at(-1)[1] - best[1]; out.washCost = o.washCost;
  }
  return out;
}
/** Money lost in a year at each steady loss from 0 to 80%, for the map's price panel. kwhYear: the map's clean yearly output, so both panels agree. */
function yearlyMoney(tile, la, lo, kwp, kwhYear, t, dusty) {
  const w = weatherAt(tile, la, lo); if (!w) return null; const n = 1096, s = {lat: la, tilt: defaultTilt(la), azimuth: la >= 0 ? 180 : 0}, dc = new Float64Array(n * 24), buf = new Float64Array(24); for (let d = 0; d < n; d++) { const H = w.sun[d]; if (isFinite(H)) { dcDay(H, doyOf(w.start + d), w.temp[monthOf(w.start + d)], s, buf); dc.set(buf, d * 24); } }
  let tab = outputTable(dc, kwp, 1.2); const k = kwhYear * n / 365.25 / Math.max(sum(tab[0]), 1e-9); tab = tab.map(g => g.map(v => v * k)); const m = new Meter(tab, t, w.start, new Float64Array(n).fill(dusty / 2)), X = Array.from({length: 81}, (_, i) => m.lost(() => i / 100) / n * 365.25), wh = m.where(() => dusty), gone = sum(wh); return {lost: v => { const a = clip(v * 100, 0, 79.999), i = a | 0; return X[i] + (X[i + 1] - X[i]) * (a - i); }, split: wh.map(v => v / Math.max(gone, 1e-9)), each: m.lost(() => dusty) / Math.max(gone, 1e-9), use: m.use};
}
return {BadFile, readCsv, weatherAt, tileName, dcDay, ac, outputTable, checkTariff, Meter, fit, gauss, quantiles, shareLost, matchYearly, analyse, yearlyMoney, defaultTilt, iso, parse, doyOf, monthOf, EVERY, SHAPES, hsu};
})();
if (typeof module !== 'undefined') module.exports = Dust;
