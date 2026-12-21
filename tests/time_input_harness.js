// Extract the pure time helpers from index.html and check the exact typing flows.
const fs=require('fs'),assert=require('assert');
const html=fs.readFileSync(__dirname+'/../static/index.html','utf8');
for(const name of ['parseT','fmt','digitsToTime','normalizePasted','durText','parseFull']){
  const line=html.split('\n').find(l=>l.startsWith('const '+name+'='));
  assert(line,name+' missing'); eval(line.replace('const '+name+'=',name+'='));
}
// Typing numbers only: 002500 -> 00:25:00 (25th minute), colons automatic.
assert.strictEqual(digitsToTime('002500'),'00:25:00');
assert.strictEqual(digitsToTime('00'),'00');
assert.strictEqual(digitsToTime('0025'),'00:25');
assert.strictEqual(parseT('00:25:00'),1500);
// Quick buttons: fmt is always hh:mm:ss, repeated +1min keeps adding to End.
let end=fmt(parseT('00:25:00')+60); assert.strictEqual(end,'00:26:00');
end=fmt(parseT(end)+60); assert.strictEqual(end,'00:27:00');
end=fmt(parseT(end)+60); assert.strictEqual(end,'00:28:00');
// Editing a quick-filled End must not shift digits (hour is two digits now).
assert.strictEqual(digitsToTime(end.replace(/\D/g,'')),'00:28:00');
// Pasting common forms normalizes instead of shifting.
assert.strictEqual(normalizePasted('1:02:03'),'01:02:03');
assert.strictEqual(normalizePasted('25:00'),'00:25:00');
// Invalid minutes/seconds rejected, not silently converted.
assert.strictEqual(parseT('00:99:00'),null);
assert.strictEqual(parseT('00:25:99'),null);
assert.strictEqual(durText(90),'1 min 30s');
assert.strictEqual(parseFull('00:25'),null); // half-typed, not 25 seconds
assert.strictEqual(parseFull('00:25:00'),1500);
console.log('time input harness: all checks pass');
