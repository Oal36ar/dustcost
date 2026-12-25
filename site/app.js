{
const $ = i => document.getElementById(i), esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const PRICE = {'South Africa': .149, Ghana: .186, Nigeria: .15, Egypt: .052, 'United Arab Emirates': .12};      // official business tariffs in USD; sources in docs/references.md
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const FIELDS = ['kwp', 'cur', 'price', 'cc', 'pw', 'now', 'ml', 'md', 'sell', 'lim', 'self', 'use', 'shape', 'net', 'tilt', 'az', 'mount', 'inv'], Z90 = 1.2816, FONT = '"Atkinson Hyperlegible Next", system-ui, sans-serif';
const tiles = new Map(); let priced = null;
let G, B, idx, E, cities = [], lines = [], pt = {la: 13.51, lo: 2.11, name: 'Niamey, Niger'}, view = {z: 1, la: 12, lo: 10}, layer = 0, priceTouched = false, off, R = null, last;

const app = window.app = {};        // what own.js borrows
// ---- formatting ----
const f0 = v => Math.round(v).toLocaleString('en-US');
const sig = v => { if (v < 0) return '−' + sig(-v); if (v < .5) return '0'; const m = 10 ** Math.max(0, Math.floor(Math.log10(v)) - 1); return f0(Math.round(v / m) * m); };
const pc = v => v < .0995 ? (v * 100).toFixed(1) + '%' : Math.round(v * 100) + '%';
const num = (i, d) => { const v = parseFloat($(i).value); return isFinite(v) && v >= 0 ? v : d; };
const css = n => getComputedStyle(document.body).getPropertyValue(n);
const dark = () => { const t = document.documentElement.dataset.theme; return t ? t === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches; };

// ---- grid: one byte per value, loss = (byte / 255)^2 ----
const b64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
const raw = (row, k) => B[row * G.n + k], val = (row, k) => (raw(row, k) / 255) ** 2;
const RAMP = {
  light: [[[236, 231, 220], [226, 190, 122], [199, 122, 48], [138, 61, 28], [58, 20, 13]], [[236, 231, 220], [168, 196, 224], [31, 95, 168]]],
  dark: [[[43, 45, 45], [104, 66, 38], [183, 104, 43], [233, 176, 92], [255, 240, 200]], [[43, 45, 45], [45, 84, 126], [125, 180, 238]]]};
const TOP = .5;
const ramp = () => RAMP[dark() ? 'dark' : 'light'][layer];
const mix = (R, t) => { t = Math.min(Math.max(t, 0), 1) * (R.length - 1); const i = Math.min(R.length - 2, t | 0); return R[i].map((c, j) => c + (R[i + 1][j] - c) * (t - i)); };
const shade = k => layer ? raw(34, k) / 255 : Math.sqrt(val(13, k) / TOP);          // square-root scale keeps low-loss land readable
function decode() { const bits = b64(G.land); B = b64(G.bytes); idx = new Int32Array(G.rows * 900).fill(-1); let k = 0; for (let i = 0; i < idx.length; i++) if (bits[i >> 3] >> (7 - (i & 7)) & 1) idx[i] = k++; }
function paint() {
  if (!G) return; off = document.createElement('canvas'); off.width = 900; off.height = G.rows; const o = off.getContext('2d'), im = o.createImageData(900, G.rows), r = ramp();
  for (let i = 0; i < idx.length; i++) { if (idx[i] < 0) continue; const c = mix(r, shade(idx[i])), p = ((G.rows - 1 - (i / 900 | 0)) * 900 + i % 900) * 4; im.data.set([c[0], c[1], c[2], 255], p); }
  o.putImageData(im, 0, 0);
  const g = `linear-gradient(90deg,${r.map(c => `rgb(${c})`)})`;
  $('key').innerHTML = layer ? `Evidence behind the prediction<i style="background:${g}"></i><span><b>None nearby</b><b>Strong</b></span>` : `Energy lost in a year without cleaning<i style="background:${g}"></i><span style="position:relative;height:1.4em">${[0, .05, .12, .25, .5].map(v => { const x = Math.sqrt(v / TOP) * 100; return `<b style="position:absolute;left:${x}%;transform:translateX(${x > 90 ? -100 : x < 5 ? 0 : -50}%)">${v * 100 | 0}%${v === TOP ? '+' : ''}</b>`; }).join('')}</span>`;
  $('mapcap').innerHTML = layer ? '<b>Where the model is guessing.</b> Pale land has a climate unlike any field reading it learned from, so its ranges are wide. Blue circles are the readings. Numbered squares are where a new one would help most.' : '<b>Dust costs most where the air is dusty and rain is rare.</b> Middle estimate for panels left a full year with only rain to wash them. Blue circles mark the 29 places with field readings. The United States is corrected separately, because measurements there were about a fifth of the global estimate. Tap anywhere on land.';
}
function cell(la, lo) { const r = Math.round((la - G.lat0) / G.step), c = ((Math.round((lo + 180) / G.step) % 900) + 900) % 900; let best = -1, bd = 9; for (let a = -2; a < 3; a++) for (let b = -2; b < 3; b++) { const y = r + a, x = (c + b + 900) % 900; if (y < 0 || y >= G.rows) continue; const k = idx[y * 900 + x], d = a * a + b * b; if (k >= 0 && d < bd) { bd = d; best = k; } } return best; }

// ---- map ----
const cv = $('map'), cx = cv.getContext('2d'), M = {l: 40, b: 26, t: 1, r: 1};
const geo = () => { const W = cv.clientWidth, H = cv.clientHeight, w = W - M.l - M.r, h = H - M.t - M.b, s = Math.max(w / 360, h / 128) * view.z; return {W, H, w, h, s, x: lo => M.l + (lo - view.lo) * s + w / 2, y: la => M.t + (view.la - la) * s + h / 2, lo: x => view.lo + (x - M.l - w / 2) / s, la: y => view.la - (y - M.t - h / 2) / s}; };
function draw() {
  const W = cv.parentNode.clientWidth, H = Math.max(300, (W - M.l - M.r) * 128 / 360 + M.t + M.b), d = devicePixelRatio || 1; cv.style.height = H + 'px';
  if (cv.width !== Math.round(W * d) || cv.height !== Math.round(H * d)) { cv.width = Math.round(W * d); cv.height = Math.round(H * d); }
  const ink = css('--ink'), bg = css('--bg'), line = css('--line'), soft = css('--soft'), real = css('--real'), P = getComputedStyle($('go')), INK = P.backgroundColor, BG = P.color;
  cx.setTransform(d, 0, 0, d, 0, 0); cx.fillStyle = BG; cx.fillRect(0, 0, W, H); if (!off) return;
  let g = geo(); const hw = g.w / 2 / g.s, hh = g.h / 2 / g.s; view.lo = Math.max(-180 + hw, Math.min(180 - hw, view.lo)); view.la = Math.max(-56 + hh, Math.min(72 - hh, view.la)); g = geo();
  const C = getComputedStyle($('mapcap')).color, step = [60, 30, 20, 10, 5, 2, 1].find(s => s * g.s > 70) ? [1, 2, 5, 10, 20, 30, 60].find(s => s * g.s > 70) : 60, a0 = Math.ceil(g.la(M.t + g.h) / step) * step, o0 = Math.ceil(g.lo(M.l) / step) * step;
  cx.font = `13px ${FONT}`; cx.lineWidth = 1; cx.strokeStyle = dark() ? '#2a2f33' : '#e6e7e8'; cx.fillStyle = C; cx.textBaseline = 'middle'; cx.textAlign = 'right';
  for (let a = a0; a <= g.la(M.t); a += step) { const y = g.y(a); cx.beginPath(); cx.moveTo(M.l, y); cx.lineTo(W - M.r, y); cx.stroke(); if (y > 8 && y < M.t + g.h - 4) cx.fillText(a ? Math.abs(a) + '°' + (a > 0 ? 'N' : 'S') : '0°', M.l - 6, y); }
  cx.textAlign = 'center'; cx.textBaseline = 'top';
  for (let a = o0; a <= g.lo(W - M.r); a += step) { const x = g.x(a); cx.beginPath(); cx.moveTo(x, M.t); cx.lineTo(x, M.t + g.h); cx.stroke(); if (x > M.l + 12 && x < W - 20) cx.fillText(a ? Math.abs(a) + '°' + (a > 0 ? 'E' : 'W') : '0°', x, M.t + g.h + 8); }
  cx.save(); cx.beginPath(); cx.rect(M.l, M.t, g.w, g.h); cx.clip(); cx.imageSmoothingEnabled = false;
  cx.drawImage(off, g.x(-180.2), g.y(G.lat0 + (G.rows - .5) * G.step), 360 * g.s, G.rows * G.step * g.s);
  cx.strokeStyle = dark() ? '#0009' : '#ffffffd0'; cx.lineWidth = .7; cx.beginPath();
  for (const l of lines) for (let i = 0; i < l.length; i += 2) cx[i && Math.abs(l[i] - l[i - 2]) < 90 && Math.abs(l[i]) < 179.8 ? 'lineTo' : 'moveTo'](g.x(l[i]), g.y(l[i + 1])); cx.stroke();
  const blue = dark() ? '#4a8fd6' : '#1f5fa8', small = W < 600;
  if (E) { for (const s of E.uniq) { cx.beginPath(); cx.arc(g.x(s.lon), g.y(s.lat), small ? 3.2 : 4.5, 0, 7); cx.fillStyle = blue; cx.strokeStyle = '#fff'; cx.lineWidth = 1.5; cx.fill(); cx.stroke(); }
    if (layer) { cx.textAlign = 'center'; cx.textBaseline = 'middle'; cx.font = `600 13px ${FONT}`; E.next.forEach((n, i) => { const x = g.x(n[3]), y = g.y(n[2]); cx.fillStyle = BG; cx.strokeStyle = INK; cx.lineWidth = 1.5; cx.fillRect(x - 9, y - 9, 18, 18); cx.strokeRect(x - 9, y - 9, 18, 18); cx.fillStyle = INK; cx.fillText(i + 1, x, y + 1); }); } }
  const x = g.x(pt.lo), y = g.y(pt.la); for (const [w, c] of [[5, BG], [2, INK]]) { cx.lineWidth = w; cx.strokeStyle = c; cx.beginPath(); cx.arc(x, y, 10, 0, 7); for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { cx.moveTo(x + a * 10, y + b * 10); cx.lineTo(x + a * 17, y + b * 17); } cx.stroke(); }
  cx.restore(); cx.strokeStyle = C; cx.lineWidth = 1; cx.strokeRect(M.l + .5, M.t + .5, g.w - 1, g.h - 1);
}

// ---- prediction for one place: a posterior over z, the site's unknown dustiness ----
function posterior(k) {
  const I = G.intervals, lq = [0, 1, 2].map(s => I.map((_, i) => Math.log(Math.max(val(s * 7 + i, k), 1e-5)))), sl = I.map((_, i) => (lq[2][i] - lq[0][i]) / 2 / Z90), Z = [...Array(161)].map((_, i) => -4 + i / 20);
  const at = (z, n) => { let i = 0; while (i < I.length - 2 && n > I[i + 1]) i++; const t = Math.log(n / I[i]) / Math.log(I[i + 1] / I[i]), v = j => Math.min(.95, Math.exp(lq[1][j] + z * sl[j])); return v(i) + (v(i + 1) - v(i)) * t; };
  const norm = p => { const s = p.reduce((a, b) => a + b); return p.map(v => v / s); }, prior = norm(Z.map(z => Math.exp(-z * z / 2)));
  const L = parseFloat($('ml').value) / 100, D = parseFloat($('md').value), used = L > 0 && L < .95 && D >= 7 && D <= 365;
  // logs shifted before exponentiating, so a reading far outside the prior still updates instead of dividing by zero
  let p = prior; if (used) { const e = Z.map(z => -z * z / 2 - ((Math.log(at(z, D)) - Math.log(L)) / .15) ** 2 / 2), m = Math.max(...e); p = norm(e.map(v => Math.exp(v - m))); }
  const q = (w, u) => { let c = 0; for (let i = 0; i < Z.length; i++) { if (c + w[i] >= u) return Z[i] - .025 + .05 * (u - c) / w[i]; c += w[i]; } return 4; };
  const zq = q(p, .5), far = used && Math.abs(zq) > 3; if (far) p = prior;
  return {Z, prior, p, at, far, q: [.1, .5, .9].map(u => q(p, u)), q0: [.1, .5, .9].map(u => q(prior, u)), used: used && !far, clash: used && Math.abs(zq) > 2, L, D};
}

// ---- export prices: worked out hour by hour from the weather file for the place (engine.js) ----
const val0 = i => { const v = parseFloat($(i).value); return isFinite(v) && v >= 0 ? v : null; };
function tile(la, lo) { const n = Dust.tileName(la, lo); if (!tiles.has(n)) tiles.set(n, fetch('weather/' + n).then(r => { if (r.status === 404) return null; if (!r.ok) throw Error(n); return r.json(); }).catch(e => { tiles.delete(n); throw e; })); return tiles.get(n); }
function tariff(buy) { const share = val0('self'), t = {buy, sell: val0('sell'), limit: val0('lim'), selfUse: share == null ? null : Math.min(share, 100) / 100, useKwh: val0('use'), shape: $('shape').value, netting: $('net').value}; if (t.useKwh != null) t.selfUse = null; const msg = Dust.checkTariff(t); return {t, msg, simple: t.sell === t.buy && t.limit == null}; }
function money(k, kwp, y, pr, typical) {      // returns {f: loss -> money a year} or null while the weather file loads
  const {t, msg, simple} = tariff(pr), flat = {f: v => v * y * kwp * pr}, both = val0('self') != null && val0('use') != null ? 'Using the daily kWh and ignoring the percentage. ' : ''; $('exmsg').textContent = simple ? '' : msg; if (simple || msg) return flat;
  const key = JSON.stringify([pt.la, pt.lo, kwp, y, t]); if (priced?.key === key) { $('exmsg').textContent = both + (priced.fail || (t.limit === 0 ? 'With no export allowed, these figures are rough: about 24% off in tests.' : t.limit != null ? `With an export limit, these figures are rougher: about ${t.useKwh != null ? 14 : 7}% off in tests.` : '')); return priced.fail ? flat : {...priced, t}; }
  $('exmsg').textContent = 'Loading the weather for this place…'; tile(pt.la, pt.lo).then(w => { const m = w && Dust.yearlyMoney(w, pt.la, pt.lo, kwp, y * kwp, t, typical); return m ? {key, f: m.lost, split: m.split, each: m.each} : {key, fail: 'No hourly weather for this place, so every lost kWh is priced the same.'}; }, () => ({key, fail: 'The weather file did not load, so every lost kWh is priced the same. Change any field to try again.'})).then(p => { if (key === JSON.stringify([pt.la, pt.lo, num('kwp', 100), y, tariff(num('price', .15)).t])) { priced = p; show(); if (p.fail?.startsWith('The weather')) priced = null; } }); return flat;
}

function show() {
  if (!G) return; const k = cell(pt.la, pt.lo); $('where').textContent = pt.name; $('coord').textContent = `${Math.abs(pt.la).toFixed(2)}° ${pt.la < 0 ? 'S' : 'N'}, ${Math.abs(pt.lo).toFixed(2)}° ${pt.lo < 0 ? 'W' : 'E'}`;
  if (k < 0) { R = last = null; app.changed?.(); $('lead').textContent = ''; $('big').textContent = 'That spot is open water or off the map.'; $('rng').textContent = 'Pick a point on land between 56°S and 72°N.'; for (const i of ['warn', 'tip', 'nums', 'post', 'ch', 'mon']) $(i).textContent = ''; $('mh').textContent = 'Dirtiest months'; $('copy').hidden = true; draw(); return; }
  $('copy').hidden = false; const kwp = num('kwp', 100), pr = num('price', .15), pw = Math.max(num('pw', 550), 1), wash = num('cc', .3) * kwp * 1000 / pw, now = Math.min(365, Math.max(7, num('now', 365))), cur = $('cur').value.trim() || 'USD', y = raw(33, k) * 10;
  const Q = money(k, kwp, y, pr, Math.min(.8, val(13, k))), V = Q.f, W = V(.3), P = posterior(k), w = n => n >= 365 ? 0 : 365 / n * wash, mean = n => P.Z.reduce((s, z, i) => s + P.p[i] * V(P.at(z, n)), 0);
  let best = {t: 1 / 0}; for (let n = 7; n <= 365; n++) { const t = mean(n) + w(n); if (t < best.t) best = {n, t}; }        // lowest expected cost over the whole posterior
  const loss = P.q.map(z => P.at(z, now)), save = P.q.map(z => V(P.at(z, now)) + w(now) - V(P.at(z, best.n)) - w(best.n)).sort((a, b) => a - b);
  let pays = 0; const NN = [7, 10, 14, 20, 30, 45, 60, 90, 120, 180, 270]; P.Z.forEach((z, i) => { if (NN.some(n => V(P.at(z, n)) + w(n) < V(P.at(z, 365)))) pays += P.p[i]; });
  const every = best.n >= 365 ? 'Leave it to rain' : `Every ${best.n} days`, chance = pays > .985 ? 'Over 98%' : pays < .015 ? 'Under 2%' : Math.round(pays * 100) + '%';
  R = {k, P, W, V, w, now, best, cur, y, kwp};
  $('lead').textContent = now >= 365 ? `Never cleaning this system probably loses` : `Cleaning every ${now} days, this system still probably loses`;
  $('big').textContent = W > 0 ? `${cur} ${sig(V(loss[0]))} to ${sig(V(loss[2]))} a year` : `${pc(loss[0])} to ${pc(loss[2])} of its energy`;
  $('rng').textContent = W <= 0 ? 'Enter a system size and a value per kWh to see the cost.' : `That is ${pc(loss[0])} to ${pc(loss[2])} of its energy. The middle estimate is ${cur} ${sig(V(loss[1]))}, and the range should hold four times in five.`;
  $('nums').innerHTML = [['Cheapest schedule', every, best.n >= 365 ? 'on average, at these prices' : `${cur} ${sig(wash)} for each cleaning`], ['Saved by switching to it', `${esc(cur)} ${sig(save[1])} a year`, now === best.n || best.n >= 365 && now >= 365 ? 'you already do this' : `likely ${sig(save[0])} to ${sig(save[2])}`], ['Chance that cleaning pays', chance, 'compared with never cleaning'], ...(Q.split ? [['A kWh lost to dust is worth', `${cur} ${Q.each.toPrecision(2)}`, Q.t.netting === 'hour' ? `${Math.round(Q.split[0] * 100)}% of it you would have used, ${Math.round(Q.split[1] * 100)}% sold${Q.split[2] > .005 ? `, ${Math.round(Q.split[2] * 100)}% refused by the grid` : ''}` : `not the ${pr} you pay, because of your sales`]] : [])].map(r => `<div><dt>${r[0]}</dt><dd>${esc(r[1]).replace(/&#38;#/g, '&#')}<small>${esc(r[2])}</small></dd></div>`).join('');
  $('nums').className = Q.split ? 'four' : ''; const sup = raw(34, k) / 255;
  $('warn').textContent = P.far ? 'Your reading is too far from anything the model expects here, so it was not used. Check the number and the days between cleanings.' : P.clash ? 'Your reading is far from what the model expected here. Check it with a second one, or your site may have a dust source the map cannot see.' : sup < .25 && !P.used ? 'The model is mostly guessing here. Few field readings come from a climate like this one, so one measurement of your own would count for a lot.' : pays > .2 && pays < .8 ? 'It is not clear that cleaning pays here. Compare one clean row with one dirty row for a month before you decide.' : '';
  last = `${pt.name} (${pt.la.toFixed(2)}, ${pt.lo.toFixed(2)}), ${kwp} kWp solar at ${cur} ${pr}/kWh${Q.split ? `, selling at ${Q.t.sell}` : ''}: ${now >= 365 ? 'never cleaning' : 'cleaning every ' + now + ' days'} probably loses ${cur} ${sig(V(loss[0]))} to ${sig(V(loss[2]))} a year, middle ${sig(V(loss[1]))}. Cheapest schedule: ${every.toLowerCase()}. Chance that cleaning pays: ${chance.toLowerCase()}.${P.used ? ` Includes one site reading (${$('ml').value}% over ${P.D} days).` : ''} Model estimate from dustcost.`;
  charts(); draw(); app.changed?.();
}

// ---- charts ----
const svg = (id, H, body) => { const s = $(id), W = s.clientWidth || 400; s.setAttribute('height', H); s.setAttribute('viewBox', `0 0 ${W} ${H}`); s.innerHTML = body(W, H); };
const T = (x, y, s, a = 'start', c = '', x2 = '') => `<text x="${x}" y="${y}" text-anchor="${a}" class="${c}" ${x2}>${s}</text>`, L = (x1, y1, x2, y2, a = 'class="g"') => `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" ${a}/>`;
const nice = (m, n = 4) => { const r = m / n, p = 10 ** Math.floor(Math.log10(r)), s = [1, 2, 2.5, 5, 10].find(v => v * p >= r) * p; return [...Array(Math.floor(m / s + 1e-9) + 1)].map((_, i) => i * s); };
Object.assign(app, {$, esc, sig, pc, f0, num, val0, tile, tariff, svg, T, L, nice, MONTHS, place: () => pt, curve: (la, lo) => { const k = cell(la, lo); return k < 0 ? null : {low: Math.max(val(6, k), 1e-4), mid: Math.max(val(13, k), 2e-4), high: Math.max(val(20, k), 4e-4)}; }, save: () => save()});
function charts() { if (!R) return; const {k, P, W, V: U, w, now, best, cur} = R, money = v => v >= 1e6 ? +(v / 1e6).toPrecision(3) + 'M' : v >= 1e4 ? +(v / 1e3).toPrecision(3) + 'k' : f0(v);
  if (W <= 0) { for (const i of ['post', 'ch', 'tip']) $(i).textContent = ''; R.tot = null; } else {
  svg('post', 200, (X, H) => { const V = P.Z.map(z => U(P.at(z, now))), hi = U(Math.max(P.at(P.q0[2], now), P.at(P.q[2], now))) * 1.35 || 1, base = H - 42, x = v => 6 + (X - 12) * v / hi;
    const den = p => V.map((v, i) => { const a = Math.max(i - 1, 0), b = Math.min(i + 1, V.length - 1), dv = (V[b] - V[a]) / (b - a); return [v, dv > 1e-9 ? p[i] / dv : 0]; }).filter(d => d[0] <= hi), A = den(P.prior), D = den(P.p), top = Math.max(...A.map(d => d[1]), ...D.map(d => d[1])) * 1.12, yy = v => base - (base - 26) * v / top, path = q => q.map((d, i) => (i ? 'L' : 'M') + x(d[0]).toFixed(1) + ' ' + yy(d[1]).toFixed(1)).join('');
    const a = U(P.at(P.q[0], now)), b = U(P.at(P.q[2], now)), m = U(P.at(P.q[1], now)), col = P.used ? '--real' : '--model', mid = D.filter(d => d[0] >= a && d[0] <= b), ym = yy(Math.max(0, ...D.filter(d => Math.abs(d[0] - m) < hi / 25).map(d => d[1])));
    return (mid.length ? `<path d="${path(mid)}L${x(mid.at(-1)[0])} ${base}L${x(mid[0][0])} ${base}Z" fill="var(${col})" opacity=".22"/>` : '') + (P.used ? `<path d="${path(A)}" fill="none" stroke="var(--model)" stroke-width="1.5" stroke-dasharray="5 4"/>` : '') + `<path d="${path(D)}" fill="none" stroke="var(${col})" stroke-width="2"/>` + L(x(m), base, x(m), ym, `stroke="var(${col})" stroke-width="2"`) + L(6, base, X - 6, base) + nice(hi, X < 500 ? 3 : 5).map((v, i) => T(x(v), base + 18, money(v), i ? 'middle' : 'start', 's')).join('') + T(X / 2, H - 4, `${esc(cur)} lost per year, shaded where four in five outcomes fall`, 'middle', 's') + (P.used ? T(X, 14, 'Solid: with your reading. Dashed: before it.', 'end') : ''); });

  svg('ch', 310, (X, H) => { const l = 46, r = 14, t = 14, b = 44, I = [7, 14, 30, 60, 90, 180, 364], x = n => l + (X - l - r) * Math.log(n / 7) / Math.log(52), ns = [...Array(90)].map((_, i) => 7 * 52 ** (i / 89)), tot = (n, z) => U(P.at(z, n)) + (n >= 364 ? 0 : w(n)), bn = Math.min(best.n, 364);
    const top = Math.max(1e-9, Math.min(Math.max(tot(7, P.q[2]), tot(363, P.q[2])), Math.max(tot(bn, P.q[2]), tot(363, P.q[1])) * 1.7)), y = v => H - b - (H - t - b) * Math.min(v / top, 1.05), path = (f, a = ns) => a.map((n, i) => (i ? 'L' : 'M') + x(n).toFixed(1) + ' ' + y(f(n)).toFixed(1)).join('');
    R.tot = tot; R.x = x; const by = y(tot(bn, P.q[1])), side = x(bn) > X * .6;
    return `<clipPath id="cl"><rect x="${l}" y="${t - 4}" width="${X}" height="${H - t - b + 4}"/></clipPath>` + nice(top).map(v => L(l, y(v), X - r, y(v)) + T(l - 8, y(v) + 5, money(v), 'end', 's')).join('') + `<g clip-path="url(#cl)" fill="none"><path d="${path(n => tot(n, P.q[2]))}${path(n => tot(n, P.q[0]), [...ns].reverse()).replace('M', 'L')}Z" fill="var(--model)" opacity=".16"/><path d="${path(n => U(P.at(P.q[1], n)))}" stroke="var(--model)" stroke-width="2"/><path d="${path(w)}" stroke="var(--soft)" stroke-width="2" stroke-dasharray="6 4"/><path d="${path(n => tot(n, P.q[1]))}" stroke="var(--ink)" stroke-width="2.5"/></g>` + I.map(n => T(x(n), H - b + 20, n === 364 ? 'never' : n, n === 364 ? 'end' : 'middle', 's')).join('') + T((X + l) / 2, H - 3, 'Days between cleanings', 'middle', 's') + `<circle cx="${x(bn)}" cy="${by}" r="6" fill="var(--ink)" stroke="var(--bg)" stroke-width="2"/>` + T(x(bn), Math.max(t + 12, by - 16), 'Cheapest', side ? 'end' : x(bn) < l + 40 ? 'start' : 'middle', '', 'font-weight="600" paint-order="stroke" stroke="var(--bg)" stroke-width="4"') + `<line id="cross" visibility="hidden" x1="0" x2="0" y1="${t}" y2="${H - b}" stroke="var(--soft)"/>`; }); tipAt(best.n); }

  const f = P.at(P.q[1], 365) / Math.max(P.at(0, 365), 1e-6), mo = MONTHS.map((_, i) => Math.min(.95, val(21 + i, k) * f)), mx = Math.max(...mo);
  $('mh').textContent = mx < .005 ? 'Little dust in any month' : `${MONTHS[mo.indexOf(mx)]} is the dirtiest month`;
  svg('mon', 310, (X, H) => { const b = 30, t = 26, s = X / 12, m = Math.max(mx, .02); return mo.map((v, i) => { const h = (H - b - t) * v / m, y = H - b - h, c = Math.min(4, h); return `<path d="M${i * s + 2} ${H - b}V${y + c}q0 ${-c} ${c} ${-c}H${(i + 1) * s - 2 - c}q${c} 0 ${c} ${c}V${H - b}Z" fill="var(--model)" ${v === mx ? '' : 'opacity=".62"'}><title>${MONTHS[i]}: ${pc(v)} lost</title></path>` + T((i + .5) * s, y - 7, X < 480 ? Math.round(v * 100) : Math.round(v * 100) + '%', 'middle') + T((i + .5) * s, H - 9, MONTHS[i].slice(0, X < 480 ? 1 : 3), 'middle', 's'); }).join('') + L(0, H - b, X, H - b); });
}
function tipAt(n) { if (!R || !R.tot) return; const z = R.P.q[1], d = R.V(R.P.at(z, n)), c = n >= 364 ? 0 : R.w(n), e = (v, t, x, dash) => `<span style="white-space:nowrap;margin-right:14px"><i style="display:inline-block;width:18px;border-top:3px ${dash ? 'dashed' : 'solid'} var(${v});vertical-align:middle"></i> ${t} ${sig(x)}</span>`; $('tip').innerHTML = (n >= 364 ? 'Never cleaned' : `Every ${Math.round(n)} days`) + ': ' + e('--model', 'lost energy', d) + e('--soft', 'cleaning', c, 1) + e('--ink', 'total', d + c) + 'Band: 80% range.'; }
$('ch').addEventListener('pointermove', e => { if (!R || !R.tot) return; const b = $('ch').getBoundingClientRect(), n = 7 * 52 ** Math.max(0, Math.min(1, (e.clientX - b.left - 46) / (b.width - 60))), c = $('cross'); if (c) { c.setAttribute('visibility', 'visible'); c.setAttribute('x1', R.x(n)); c.setAttribute('x2', R.x(n)); } tipAt(n); });

function evidence() { if (!E) return;
  svg('hum', 300, (X, H) => { const l = 40, r = 10, t = 12, b = 42, D = E.humidity, x = h => l + (X - l - r) * (h - 25) / 45, hi = 1.5, y = v => H - b - (H - t - b) * Math.min(v, hi) / hi, p = (j, a = D) => a.map((d, i) => (i ? 'L' : 'M') + x(d[0]).toFixed(1) + ' ' + y(d[j]).toFixed(1)).join('');
    return [0, .5, 1, 1.5].map(v => L(l, y(v), X - r, y(v)) + T(l - 8, y(v) + 5, v + 'x', 'end', 's')).join('') + `<path d="${p(3)}${p(1, [...D].reverse()).replace('M', 'L')}Z" fill="var(--model)" opacity=".18"/><path d="${p(2)}" fill="none" stroke="var(--model)" stroke-width="2.5"/>` + [30, 40, 50, 60, 70].map(h => T(x(h), H - b + 20, h + '%', h === 70 ? 'end' : 'middle', 's')).join('') + T((X + l) / 2, H - 3, 'Average relative humidity', 'middle', 's'); });
  svg('bench', 62 + E.bench.length * (innerWidth < 1000 ? 40 : 29), (X, H) => { const two = X < 560, h = two ? 40 : 29, l = two ? 4 : 262, r = 44, t = 28, x = v => l + (X - l - r) * (Math.min(v, 3.2) - 1) / 2.2, bot = t + E.bench.length * h;
    return [1, 1.5, 2, 2.5, 3].map(v => L(x(v), t - 4, x(v), bot) + T(x(v), bot + 20, v + 'x', 'middle', 's')).join('') + `<circle cx="7" cy="8" r="5" fill="var(--model)"/>` + T(18, 13, 'new places') + `<circle cx="117" cy="8" r="4.5" fill="var(--bg)" stroke="var(--model)" stroke-width="2"/>` + T(128, 13, 'new regions') + E.bench.map((d, i) => { const y = t + h * i + (two ? 29 : 16), bold = i ? '' : 'font-weight="600"', far = d[1] > 3.2; return T(two ? l : l - 14, two ? y - 13 : y + 5, d[0], two ? 'start' : 'end', '', bold) + (far ? T(X, y + 5, `${d[1]}x, off the chart`, 'end') : L(x(d[1]), y, x(d[2]), y, 'stroke="var(--model)" stroke-width="2" opacity=".5"') + `<circle cx="${x(d[2])}" cy="${y}" r="4.5" fill="var(--bg)" stroke="var(--model)" stroke-width="2"/><circle cx="${x(d[1])}" cy="${y}" r="5.5" fill="var(--model)"/>` + T(Math.max(x(d[1]), x(d[2])) + 11, y + 5, d[1].toFixed(2), 'start', '', bold)); }).join(''); });
  svg('scat', innerWidth < 600 ? 400 : 500, (X, H) => { const l = 46, r = 12, t = 26, b = 44, a = Math.log(.4), z = Math.log(100), x = v => l + (X - l - r) * (Math.log(v) - a) / (z - a), y = v => H - b - (H - t - b) * (Math.log(Math.max(v, .4)) - a) / (z - a), tk = X < 500 ? [1, 3, 10, 30, 100] : [.5, 1, 2, 5, 10, 20, 50, 100], lab = {Calama: 1, 'Arica coast': 1, Kalkbult: 1, 'Alice Springs': 1, Kuwait: 1, Cairo: 1}, band = (f, s) => s.map((v, i) => (i ? 'L' : 'M') + x(v) + ' ' + y(Math.min(100, v * f))).join('');
    const Q = [...Array(40)].map((_, i) => .4 * 250 ** (i / 39));
    return `<path d="${band(2, Q)}${band(.5, [...Q].reverse()).replace('M', 'L')}Z" fill="var(--field)"/>` + tk.map(v => L(x(v), t, x(v), H - b) + L(l, y(v), X - r, y(v)) + T(x(v), H - b + 20, v + '%', v === 100 ? 'end' : 'middle', 's') + T(l - 8, y(v) + 5, v + '%', 'end', 's')).join('') + L(x(.4), y(.4), x(100), y(100), 'stroke="var(--soft)" stroke-width="1.5"') + T(l, 14, 'Predicted loss', 'start', 's') + T(X - r, H - 3, 'Measured loss', 'end', 's') + T(x(2.2), y(4.4) - 8, 'twice too high', 'end', 's', X < 500 ? 'visibility="hidden"' : '') +
      E.sites.map((s, i) => { const ok = s.obs >= s.lo && s.obs <= s.hi; return `<g data-i="${i}"><line x1="${x(s.obs)}" x2="${x(s.obs)}" y1="${y(s.lo)}" y2="${y(s.hi)}" stroke="var(--model)" stroke-width="1.5" opacity=".45"/><circle cx="${x(s.obs)}" cy="${y(s.pred)}" r="5" fill="${ok ? 'var(--model)' : 'var(--bg)'}" stroke="var(--model)" stroke-width="2"/></g>`; }).join('') + E.sites.filter(s => lab[s.place]).map(s => T(x(s.obs) + (s.obs > 30 ? -10 : 10), y(s.pred) + 5, s.place, s.obs > 30 ? 'end' : 'start', '', 'paint-order="stroke" stroke="var(--bg)" stroke-width="4"')).join(''); });
}
const expo = s => s.kind === 'dry' ? `${s.days} dry days` : s.kind === 'end' ? `after ${s.days} days` : `average over ${s.days} days`;
$('scat').addEventListener('pointermove', e => { if (!E) return; let b, d = 900; $('scat').querySelectorAll('g[data-i] circle').forEach(c => { const r = c.getBoundingClientRect(), q = (r.x + 6 - e.clientX) ** 2 + (r.y + 6 - e.clientY) ** 2; if (q < d) { d = q; b = c.parentNode.dataset.i; } }); const s = E.sites[b]; $('stip').textContent = s ? `${s.place}, ${expo(s)}: measured ${s.obs}%, predicted ${s.pred}% (${s.lo} to ${s.hi}%)` : HINT; });
const HINT = 'Shaded: within a factor of two. Bars: 80% range. Hollow points: the range missed.';

// ---- choosing a place ----
function near(la, lo) { let b, d = 1e9; for (const c of cities) { const q = (c[2] - la) ** 2 + ((c[3] - lo) * Math.cos(la * Math.PI / 180)) ** 2; if (q < d) { d = q; b = c; } } return b && {c: b, km: Math.sqrt(d) * 111}; }
function setPt(la, lo, name, country) {
  const n = near(la, lo), moved = Math.abs(la - pt.la) + Math.abs(lo - pt.lo) > .05; pt = {la, lo, name: name || (n && n.km < 250 ? (n.km < 15 ? '' : Math.round(n.km) + ' km from ') + n.c[0] + ', ' + n.c[1] : 'Remote location')};
  if (moved) $('ml').value = $('md').value = '';          // a reading belongs to one place
  const k = country || (n && n.km < 250 && n.c[1]); if (!priceTouched && $('cur').value.trim() === 'USD') { $('price').value = PRICE[k] || .15; $('pnote').textContent = PRICE[k] ? 'official business tariff' : 'your tariff or diesel cost'; } save(); show();
}
const save = () => { try { localStorage.dustcost = JSON.stringify({pt, f: FIELDS.map(i => $(i).value), t: priceTouched}); } catch {} };
function find() {
  const v = $('q').value.trim(); if (!v) return; const go = (a, b) => { view.la = a; view.lo = b; view.z = Math.max(view.z, 3); };
  const m = v.match(/^(-?\d+(?:\.\d+)?)\s*°?\s*([NS])?\s*[, ]\s*(-?\d+(?:\.\d+)?)\s*°?\s*([EW])?$/i); if (m) { let a = +m[1], b = +m[3]; if (/s/i.test(m[2] || '')) a = -a; if (/w/i.test(m[4] || '')) b = -b; if (Math.abs(a) <= 90 && Math.abs(b) <= 180) { go(a, b); return setPt(a, b); } }
  const s = v.toLowerCase(), full = c => (c[0] + ', ' + c[1]).toLowerCase(), c = cities.find(c => full(c) === s) || cities.find(c => c[0].toLowerCase() === s) || cities.find(c => full(c).startsWith(s));
  if (c) { go(c[2], c[3]); setPt(c[2], c[3], c[0] + ', ' + c[1], c[1]); } else { $('q').setCustomValidity('Not found. Try a bigger city nearby, or paste coordinates.'); $('q').reportValidity(); }
}
$('go').onclick = find; $('q').addEventListener('keydown', e => { if (e.key === 'Enter') find(); });
$('q').addEventListener('input', () => { $('q').setCustomValidity(''); const s = $('q').value.toLowerCase(); if (s.length < 2) return; $('cities').replaceChildren(...cities.filter(c => c[0].toLowerCase().startsWith(s)).slice(0, 12).map(c => { const e = document.createElement('option'); e.value = c[0] + ', ' + c[1]; return e; })); });
$('f').addEventListener('submit', e => e.preventDefault()); $('f').addEventListener('input', e => { if (e.target.id === 'price') { priceTouched = true; $('pnote').textContent = 'your tariff or diesel cost'; } save(); show(); });
[0, 1].forEach(i => $('l' + i).onclick = () => { layer = i; $('l0').setAttribute('aria-pressed', !i); $('l1').setAttribute('aria-pressed', !!i); paint(); draw(); });
$('zi').onclick = () => { if (view.z === 1) { view.la = pt.la; view.lo = pt.lo; } view.z = Math.min(12, view.z * 1.8); draw(); }; $('zo').onclick = () => { view.z = Math.max(1, view.z / 1.8); draw(); };
let dn; const pos = e => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
cv.addEventListener('pointerdown', e => { dn = {x: e.clientX, y: e.clientY, la: view.la, lo: view.lo}; if (e.pointerType === 'mouse') cv.setPointerCapture(e.pointerId); });
cv.addEventListener('pointermove', e => { if (!G) return; const g = geo(), [x, y] = pos(e); if (dn) { const dx = e.clientX - dn.x, dy = e.clientY - dn.y; if (Math.hypot(dx, dy) > 5) dn.mv = 1; if (dn.mv) { view.lo = dn.lo - dx / g.s; view.la = dn.la + dy / g.s; draw(); } return; }
  const s = E && E.uniq.find(s => Math.hypot(g.x(s.lon) - x, g.y(s.lat) - y) < 9), k = x > M.l && y < M.t + g.h ? cell(g.la(y), g.lo(x)) : -1; $('hov').textContent = s ? `Field reading at ${s.place}: ${s.obs}% lost, ${expo(s)}` : k >= 0 ? `Predicted yearly loss here: ${pc(val(13, k))}, range ${pc(val(6, k))} to ${pc(val(20, k))}` : ''; });
cv.addEventListener('pointerleave', () => $('hov').textContent = ''); cv.addEventListener('pointercancel', () => dn = null);
cv.addEventListener('pointerup', e => { if (dn && !dn.mv && G) { const g = geo(), [x, y] = pos(e); if (x > M.l && y < M.t + g.h) setPt(g.la(y), g.lo(x)); } dn = null; });
let ct; $('copy').onclick = async () => { if (!last) return; try { await navigator.clipboard.writeText(last); $('copy').textContent = 'Copied'; } catch { $('copy').textContent = 'Could not copy'; } clearTimeout(ct); ct = setTimeout(() => $('copy').textContent = 'Copy this result', 1500); };

try { const s = JSON.parse(localStorage.dustcost || 'null'); if (s && isFinite(s.pt.la) && isFinite(s.pt.lo)) { pt = s.pt; priceTouched = s.t; FIELDS.forEach((i, k) => { if (s.f[k] != null) $(i).value = s.f[k]; }); $('ex').open = !!($('sell').value || $('lim').value); } } catch {}
const redraw = () => { paint(); draw(); charts(); evidence(); app.redraw?.(); }; let width = 0; const ro = new ResizeObserver(() => { if (width !== innerWidth) { width = innerWidth; draw(); charts(); evidence(); app.redraw?.(); } }); ro.observe($('mapw'));
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', redraw); const th = new MutationObserver(redraw); th.observe(document.documentElement, {attributes: true, attributeFilter: ['data-theme']});
(async () => { try {
  const j = u => fetch(u).then(r => { if (!r.ok) throw Error(u); return r.json(); }), big = fetch('grid.json').then(async r => { if (!r.ok) throw Error('grid'); const rd = r.body.getReader(), a = []; let n = 0; for (;;) { const {done, value} = await rd.read(); if (done) break; a.push(value); n += value.length; $('load').textContent = `Loading the map, ${(n / 1e6).toFixed(1)} MB`; } return JSON.parse(await new Blob(a).text()); });
  [G, cities, lines, E] = await Promise.all([big, j('cities.json'), j('borders.json'), j('evidence.json')]); E.uniq = [...new Map(E.sites.map(s => [s.place, s])).values()]; decode(); app.ready = true; $('load').remove(); paint(); show();
  $('fit').textContent = `${Math.round(E.within2 * 100)}% landed within a factor of two, counting each place equally, and the 80% range held ${Math.round(E.cover80 * 100)}% of the time.`; $('stip').textContent = HINT;
  $('rows').innerHTML = E.sites.map(s => `<tr><td>${esc(s.place)}</td><td>${expo(s)}</td><td>${s.obs}%</td><td>${s.pred}%, ${s.lo} to ${s.hi}%</td><td>${/^10\./.test(s.src) ? `<a href="https://doi.org/${esc(s.src)}">${esc(s.src)}</a>` : esc(s.src)}</td></tr>`).join('');
  $('next').innerHTML = E.next.map(n => `<li>${esc(n[0])}, ${esc(n[1].replace('Democratic Republic of the Congo', 'DR Congo'))}</li>`).join(''); $('nextn').textContent = `Together they would cut the learned part's uncertainty by about ${Math.round(E.next.at(-1)[4] * 100)}%.`; evidence();
} catch (e) { console.error(e); if ($('load')) $('load').textContent = 'The map data did not load. Reload the page to try again.'; } })();
document.fonts?.ready.then(() => { draw(); charts(); evidence(); });
}
