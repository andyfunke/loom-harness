'use strict';
// Broken calculators. One per spec line and way of breaking it. They are written from the spec alone, by a model that
// never sees the build, the tests, the mutants or any sealed set. An obligation on a spec line is closed only by an input
// whose answer differs on a broken calculator of that line from the answer the two agreeing reference functions give.
const { runSolve, calcParse, canon } = require('./calculator');

const MODES = {
  ignore: 'Behave exactly as the specification says everywhere, except that the ONE named line is missing from the specification: act as if it had never been written.',
  edge: 'Behave exactly as the specification says everywhere, except for the ONE named line: obey it, but get its edge wrong by one step, or do the opposite on its boundary case (a limit one too far or one short, a tie broken the other way, a comparison that is strict where it should not be, or the other way round).'
};

const lineIds = (spec) => spec.rules.map((r) => r.id);

function breakRequest(spec, line, mode) {
  const params = spec.fn.params.map((p) => p.name).join(', ');
  const rule = spec.rules.find((r) => r.id === line);
  const user = `Write a JavaScript function solve(args) that computes ${spec.fn.name}(${params}) following the specification below, but broken on purpose on one line.\n` +
    `The broken line is ${line}: "${rule ? rule.text : ''}".\n${MODES[mode]}\n` +
    `A Python float arrives as an object {"float": value}; a whole number arrives as a plain number. args is an array holding the parameters in order. ` +
    `Return the answer as plain JSON data. To raise an exception, write: throw new Error("ExceptionName"). Where the specification does not settle the answer, write: throw new Error("OPEN: what is not settled"). ` +
    `Write plain code with no module.exports and no imports. Reply with one file block only:\n=== FILE calc.js ===\n...\n=== END ===\n\nSPEC:\n${spec.text}`;
  return { system: 'You write a deliberately broken reference function from one line of a specification. Reply with one file block only.', user, maxTokens: 4000, thinking: 'on' };
}

// -> [{ line, mode, src|null, status }]
async function buildBreaks({ spec, ask }) {
  const jobs = []; for (const line of lineIds(spec)) for (const mode of Object.keys(MODES)) jobs.push({ line, mode });
  const out = [];
  for (let i = 0; i < jobs.length; i += 6) {
    const batch = jobs.slice(i, i + 6);
    const got = await Promise.all(batch.map(async (j) => { try { return { ...j, src: await ask(breakRequest(spec, j.line, j.mode), calcParse, 'break ' + j.line + ' ' + j.mode), status: 'written' }; } catch (e) { return { ...j, src: null, status: 'discarded: no usable reply (' + String(e.message).slice(0, 80) + ')' }; } }));
    out.push(...got);
  }
  return out;
}

// Keep a broken calculator only if it agrees with the reference answers on most inputs (a line breaks few inputs),
// otherwise it is broken in other ways.
function vet(list, inputs, answers) {
  const pairs = inputs.map((args, i) => ({ args, a: answers[i] })).filter((x) => x.a && x.a.answer && ('ok' in x.a.answer || 'raises' in x.a.answer));
  for (const b of list) {
    if (!b.src) continue;
    let agree = 0, differ = 0, crash = 0;
    for (const p of pairs) { const r = runSolve(b.src, p.args); if (r.crash || r.open) { crash++; continue; } if (canon(r) === canon(p.a.answer)) agree++; else differ++; }
    b.agree = agree; b.differ = differ; b.crash = crash; b.of = pairs.length;
    if (!pairs.length) { b.status = 'discarded: nothing to compare with'; b.src = null; }
    else if (crash > 0.2 * pairs.length) { b.status = `discarded: broken in other ways (fails on ${crash} of ${pairs.length} inputs)`; b.src = null; }
    else if (agree < 0.5 * pairs.length) { b.status = `discarded: broken in other ways (agrees on only ${agree} of ${pairs.length} inputs)`; b.src = null; }
    else b.status = 'used';
  }
  return list;
}

// Lines separated by an input: some usable broken calculator of that line answers differently.
function separates(list, args, answer) {
  const lines = new Set();
  for (const b of list) { if (!b.src || b.status !== 'used') continue; const r = runSolve(b.src, args); if ((('ok' in r) || ('raises' in r)) && canon(r) !== canon(answer)) lines.add(b.line); }
  return lines;
}
const usableLines = (list) => new Set(list.filter((b) => b.src && b.status === 'used').map((b) => b.line));

module.exports = { breakRequest, buildBreaks, vet, separates, usableLines, MODES };
