// Runs the fit away from the page, so the page stays responsive. Only messages from our own page arrive here; nothing is sent anywhere.
importScripts('engine.js');
onmessage = e => { let last = 0; try { const a = Dust.analyse(e.data, p => { if (p - last > .04) { last = p; postMessage({step: p}); } }); postMessage({done: a}); } catch (x) { postMessage({error: x instanceof Dust.BadFile ? x.message : 'Something went wrong while reading this file.', detail: x instanceof Dust.BadFile ? '' : String(x && x.stack)}); } };
