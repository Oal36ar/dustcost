// "What did dust cost your own system?": open a file, run the fit in a worker, show the result.
{
const {$, esc, sig, pc, f0, num, val0, tile, tariff, svg, T, L, nice, MONTHS} = app, OWN = ['tilt', 'az', 'mount', 'inv'];
const EXAMPLE = {name: 'Example: a made-up 50 kWp system in Dakar, Senegal', la: 14.69, lo: -17.44, kwp: 50, cur: 'USD', tilt: 15, tariff: {buy: .15}, wash: 30};
let file = null, result = null, worker = null, run = 0, timer = 0, seen = '', words = '';
const kwh = v => sig(v) + ' kWh', day = d => { const t = new Date(d * 864e5); return `${t.getUTCDate()} ${MONTHS[t.getUTCMonth()]} ${t.getUTCFullYear()}`; };

function setup() {       // the system described in the forms above
  const p = app.place(), kwp = Math.max(num('kwp', 100), .01), inv = val0('inv'), m = $('mount').value, {t, msg} = tariff(num('price', .15));
  return {name: '', la: p.la, lo: p.lo, place: p.name, kwp, cur: $('cur').value.trim() || 'USD', tilt: val0('tilt') == null ? undefined : Math.min(val0('tilt'), 90), azimuth: $('az').value === '' ? undefined : +$('az').value, roof: m === 'roof', tracking: m === 'track', dcac: inv ? Math.min(Math.max(kwp / inv, .5), 4) : undefined, tariff: msg ? {buy: t.buy} : t, wash: num('cc', .3) * kwp * 1000 / Math.max(num('pw', 550), 1)};
}
const describe = () => { const s = setup(); $('ouse').innerHTML = `Uses the settings above: <b>${esc(s.place)}</b>, <b>${s.kwp} kWp</b>, your price and cleaning cost. <a href="#where">Change them</a>`; };
function say(lead, big = '', rng = '') { $('olead').textContent = lead; $('obig').textContent = big; $('orng').textContent = rng; }
function fail(m) { result = null; $('obar').hidden = $('ores').hidden = true; say(file?.label || 'Your file', 'I could not use this file.', m); }

async function go() {
  if (!file) return; const me = ++run, s = file.example ? EXAMPLE : setup(); seen = JSON.stringify(s); worker?.terminate(); worker = null; say(`Reading ${file.label}…`); $('ores').hidden = true; $('obar').hidden = false; $('obar').firstChild.style.width = '4%';
  const curve = app.curve(s.la, s.lo); if (!curve) return fail('The place above is open water or off the map. Pick a point on land first.');
  let w; try { w = await tile(s.la, s.lo); } catch { if (me === run) fail('The weather for this place did not load. Check your connection and choose the file again.'); return; }
  if (me !== run) return; if (!w) return fail('This page has no daily weather for that place. The command-line tool below covers the whole world.');
  const job = {text: file.text, tile: w, lat: s.la, lon: s.lo, kwp: s.kwp, curve, tariff: {...s.tariff}, washCost: s.wash, tilt: s.tilt, azimuth: s.azimuth, roof: s.roof, tracking: s.tracking, dcac: s.dcac, cap: .4909};
  const done = m => { if (me !== run) return; if (m.step) { $('obar').firstChild.style.width = 4 + 96 * m.step + '%'; return; } if (m.detail) console.error(m.detail); worker?.terminate(); worker = null; if (m.error) fail(m.error); else { result = {a: m.done, s, label: file.label}; show(); } };
  const here = () => setTimeout(() => { try { done({done: Dust.analyse(job)}); } catch (x) { done({error: x instanceof Dust.BadFile ? x.message : 'Something went wrong while reading this file.', detail: x instanceof Dust.BadFile ? '' : x.stack}); } }, 30);       // no worker allowed: same work, on the page
  try { worker = new Worker('own-worker.js'); worker.onmessage = e => done(e.data); worker.onerror = e => { e.preventDefault(); if (me === run) { worker?.terminate(); worker = null; here(); } }; worker.postMessage(job); } catch { here(); }
}

function show() {
  const {a, s} = result, c = s.cur, m = v => `${c} ${sig(v)}`, D = [], N = []; $('obar').hidden = true; $('ores').hidden = false; const paid = a.cash && a.cash[1] > 0;
  say(`${s.name || result.label}. Over ${f0(a.days)} usable days, dust probably cost`, paid ? `${m(a.cash[0])} to ${sig(a.cash[2])}` : `${kwh(a.kwh[0])} to ${kwh(a.kwh[2])}`, `The middle estimate is ${paid ? m(a.cash[1]) + ', from ' : ''}${kwh(a.kwh[1])} of lost energy. That is ${pc(a.share[1])} of clean output, and probably between ${pc(a.share[0])} and ${pc(a.share[2])}.`);
  D.push(['Lost on the last day', pc(a.today[1]), `likely ${pc(a.today[0])} to ${pc(a.today[2])}, ${day(a.first + a.T - 1)}`]);
  if (a.plan && paid) { D.push(['Washing once now', `Saves ${m(a.now[1])}`, `over the next year, and costs ${m(a.washCost)}. Chance it pays: ${a.pays > .95 ? 'over 95%' : a.pays < .05 ? 'under 5%' : Math.round(a.pays * 100) + '%'}`]); D.push(['Cheapest routine', a.best >= 365 ? 'Leave it to rain' : `Every ${a.best} days`, a.best >= 365 ? 'no regular schedule we tried beats that' : `saves about ${m(a.saves)} a year against never washing`]); }
  if (a.worth.length) { const n = a.worth.length, k = a.worth.reduce((t, w) => t + w.kwh, 0) / n, v = a.worth.reduce((t, w) => t + (w.cash || 0), 0) / n; D.push([n > 1 ? `Each of your ${n} washes` : 'Your marked wash', `Won back ${kwh(k)}`, paid ? `worth ${m(v)} within this record` : 'within this record']); }
  if (paid && a.tariff && a.each < .98 * a.tariff.buy) { const z = Math.max(a.split.reduce((x, y) => x + y), 1e-9), p = i => Math.round(a.split[i] / z * 100) + '%'; D.push(['A kWh lost to dust is worth', `${c} ${a.each.toPrecision(2)}`, a.tariff.netting === 'hour' ? `${p(0)} of it you would have used, ${p(1)} sold${a.split[2] / z > .005 ? `, ${p(2)} refused` : ''}` : 'after netting your sales']); }
  $('onums').className = D.length % 3 === 1 || D.length === 2 ? 'four' : ''; $('onums').innerHTML = D.map(r => `<div><dt>${esc(r[0])}</dt><dd>${esc(r[1])}<small>${esc(r[2])}</small></dd></div>`).join('');
  const o = a.size - 1; N.push(`Not dust: with dust removed, this system makes ${Math.abs(o * 100).toFixed(0)}% ${o < 0 ? 'less' : 'more'} than the standard estimate. ${o < -.08 ? 'Shade, wiring, tilt, faults or a wrong size can cause this.' : o < .15 ? 'That is a normal spread.' : 'Check the system size you entered.'}`);
  if (a.faultDays) N.push(`${a.faultDays} days looked like faults or outages, about ${kwh(a.faultKwh)}. They are not counted as dust.`);
  if (a.learned < .25) N.push('Your file narrowed the map’s estimate only a little. A record with rain or a marked wash day would tell us more.');
  if (a.hides > .002) N.push('Your inverter runs full in some hours. Dust in those hours costs nothing, and that is taken into account.');
  if (a.tariff?.limit != null) N.push(`With an export limit, money figures are rougher: about ${a.tariff.limit === 0 ? 24 : a.tariff.useKwh != null ? 14 : 7}% off in tests.`);
  N.push(...a.notes, 'Dusty air also dims the sun, and satellites partly miss it, so some haze may be counted as dust. To be sure, wash one row and compare it with the next for a week.'); $('onote').innerHTML = N.map(t => `<li>${esc(t)}</li>`).join('');
  words = `${s.name || `${s.place}, ${s.kwp} kWp`}: over ${a.days} days, dust probably cost ${$('obig').textContent} (${pc(a.share[0])} to ${pc(a.share[2])} of clean output). ${D.map(r => `${r[0]}: ${r[1]}, ${r[2]}`).join('. ')}. Model estimate from dustcost.`; charts();
}

function axis(a, X, H, top, ticks, fmt) {
  const l = 44, r = 8, b = 28, t = 14, x = i => l + (X - l - r) * i / Math.max(a.T - 1, 1), y = v => H - b - (H - b - t) * Math.min(Math.max(v / top, 0), 1), M = []; for (let i = 0; i < a.T; i++) { const d = new Date((a.first + i) * 864e5); if (d.getUTCDate() === 1) M.push([i, d]); }
  const k = Math.ceil(M.length / Math.max(2, Math.floor((X - l) / 74))) || 1; return {x, y, base: H - b, g: ticks.map(v => L(l, y(v), X - r, y(v)) + T(l - 8, y(v) + 5, fmt(v), 'end', 's')).join('') + M.filter((_, i) => i % k === 0 && x(_[0]) < X - 58).map(([i, d]) => L(x(i), H - b, x(i), H - b + 5) + T(x(i), H - 6, `${MONTHS[d.getUTCMonth()].slice(0, 3)} ${d.getUTCFullYear()}`, 'start', 's')).join('')};
}
let geo = null;        // where the last loss chart was drawn
function charts() {
  if (!result || $('ores').hidden) return; const {a} = result, per = v => +(v * 100).toFixed(1) + '%', n = [...Array(a.T).keys()];
  svg('oloss', 280, (X, H) => { const top = Math.max(.02, ...a.daily.map(d => d[2])) * 1.08, A = axis(a, X, H, top, nice(top), per), p = (j, q) => q.map(i => `${A.x(i).toFixed(1)} ${A.y(a.daily[i][j]).toFixed(1)}`).join('L'); geo = {A, X};
    return A.g + `<path d="M${p(2, n)}L${p(0, [...n].reverse())}Z" fill="var(--model)" opacity=".2"/>` + n.filter(i => a.rain[i] >= 1).map(i => L(A.x(i).toFixed(1), A.base, A.x(i).toFixed(1), (A.base - 4 - Math.min(a.rain[i], 40) / 2).toFixed(1), 'stroke="var(--real)" stroke-width="2"')).join('') + `<path d="M${p(1, n)}" fill="none" stroke="var(--model)" stroke-width="2" stroke-linejoin="round"/>` + n.filter(i => a.cleaned[i]).map(i => `<path d="M${A.x(i) - 6} 2h12l-6 10z" fill="var(--ink)"/>`).join('') + `<line id="ocross" visibility="hidden" y1="14" y2="${A.base}" stroke="var(--soft)"/>`; });
  svg('odots', 280, (X, H) => { const v = a.ratio.filter(isFinite).sort((p, q) => p - q), top = Math.min(1.6, Math.max(1.2, v[Math.floor(v.length * .99)] || 1.2)), A = axis(a, X, H, top, [0, .25, .5, .75, 1], per), R = a.T > 700 ? 1.8 : 2.6;
    return A.g + n.filter(i => isFinite(a.ratio[i])).map(i => `<circle cx="${A.x(i).toFixed(1)}" cy="${A.y(a.ratio[i]).toFixed(1)}" r="${R}" ${a.ok[i] ? 'fill="var(--real)" opacity=".62"' : 'fill="var(--bg)" stroke="var(--real)" stroke-width="1.5"'}/>`).join('') + `<path d="M${n.map(i => `${A.x(i).toFixed(1)} ${A.y(1 - a.daily[i][1]).toFixed(1)}`).join('L')}" fill="none" stroke="var(--bg)" stroke-width="5"/><path d="M${n.map(i => `${A.x(i).toFixed(1)} ${A.y(1 - a.daily[i][1]).toFixed(1)}`).join('L')}" fill="none" stroke="var(--model)" stroke-width="2.5"/>`; }); at = a.T - 1; tip(at);
}
function tip(i) { const {a} = result, d = a.daily[i]; $('otip').textContent = `${day(a.first + i)}: ${pc(d[1])} lost, likely ${pc(d[0])} to ${pc(d[2])}${a.rain[i] >= .2 ? `. Rain: about ${a.rain[i]} mm` : ''}${a.cleaned[i] ? '. Cleaned' : ''}.`; }
let at = 0; function mark(i) { at = i; const c = $('ocross'), x = geo.A.x(i); if (c) { c.setAttribute('visibility', 'visible'); c.setAttribute('x1', x); c.setAttribute('x2', x); } tip(i); }
$('oloss').addEventListener('pointermove', e => { if (!result || !geo) return; mark(Math.round(Math.min(Math.max((e.clientX - $('oloss').getBoundingClientRect().left - 44) / (geo.X - 52), 0), 1) * (result.a.T - 1))); });
$('oloss').addEventListener('keydown', e => { const s = {ArrowLeft: -1, ArrowRight: 1, PageUp: -30, PageDown: 30, Home: -1e6, End: 1e6}[e.key]; if (!s || !result || !geo) return; e.preventDefault(); mark(Math.min(Math.max(at + s, 0), result.a.T - 1)); });

async function open(f) { if (!f) return; if (f.size > 40e6) { file = {label: f.name}; run++; return fail('The file is over 40 MB. Export daily totals instead.'); } if (/\.(xlsx?|ods|numbers|pdf|zip)$/i.test(f.name)) { file = {label: f.name}; run++; return fail('This is not a CSV file. Open it in your spreadsheet program and save it as CSV first.'); } file = {label: f.name, text: await f.text()}; $('own').scrollIntoView({block: 'nearest'}); go(); }
$('file').onchange = e => { open(e.target.files[0]); e.target.value = ''; };
$('demo').onclick = async () => { try { const r = await fetch('example.csv'); if (!r.ok) throw 0; file = {label: 'the example', example: true, text: await r.text()}; go(); } catch { file = {label: 'The example'}; fail('It did not load. Check your connection and try again.'); } };
for (const t of ['dragenter', 'dragover']) $('drop').addEventListener(t, e => { e.preventDefault(); $('drop').classList.add('over'); });
$('drop').addEventListener('dragleave', e => { if (!$('drop').contains(e.relatedTarget)) $('drop').classList.remove('over'); }); $('drop').addEventListener('drop', e => { e.preventDefault(); $('drop').classList.remove('over'); open(e.dataTransfer.files[0]); });
let ct; $('ocopy').onclick = async () => { try { await navigator.clipboard.writeText(words); $('ocopy').textContent = 'Copied'; } catch { $('ocopy').textContent = 'Could not copy'; } clearTimeout(ct); ct = setTimeout(() => $('ocopy').textContent = 'Copy this result', 1500); };
app.changed = () => { describe(); if (!file?.text || file.example || JSON.stringify(setup()) === seen) return; clearTimeout(timer); timer = setTimeout(go, 700); };       // the place, size or prices changed: run the file again
for (const i of OWN) $(i).addEventListener('input', () => { app.save(); app.changed(); });
app.redraw = charts; describe();
}
