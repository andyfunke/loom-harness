// The test step as one position. Code reads the spec, lists obligations, runs two reference functions, closes what it can
// and asks the model only for blanks. When the spec cannot be read by code, or no reference function reproduces the spec
// examples, it says so in the report and falls back to the model writing the tests, which then carry no computed answers.
const fs = require('fs');
const path = require('path');
const files = require('./files');
const tg = require('../testgen');
const { fitCases } = require('../testgen/maker');

const reports = new Map();

function oldPosition(f) { return f.scope === 'ROOT' ? files.rootTestgen : files.testgen; }

async function fallback(f, ctx, why) {
  const old = oldPosition(f);
  const value = await ctx.askModel(old.request(f, ctx), old.parse, 'testgen');
  const out = old.fill(value, f, ctx);
  return { ...out, actor: 'worker:' + ctx.lastCall, evidence: 'worker:' + ctx.lastCall, testgen_note: why };
}

const hybrid = {
  kind: 'hybrid',
  run: async (f, ctx) => {
    const rootWriter = f.operator === 'megistus.root_integration_testgen';
    const rootScope = f.scope === 'ROOT';
    const cacheKey = ctx.specText;
    // one run of the test step per spec: a second position that arrives while it runs waits for the same run, and keeps itself alive meanwhile
    let pending = reports.get(cacheKey + '|' + ctx.work);
    if (!pending) { pending = tg.runTestgen(f, ctx); reports.set(cacheKey + '|' + ctx.work, pending); pending.catch(() => reports.delete(cacheKey + '|' + ctx.work)); }
    const tick = setInterval(() => { if (ctx.alive) { try { ctx.alive(); } catch { /* the position may be over */ } } }, 4000);
    let res; try { res = await pending; } finally { clearInterval(tick); }
    if (res.fallback) { fs.writeFileSync(path.join(ctx.work, 'testgen', 'report.json'), JSON.stringify(res.report, null, 1)); return fallback(f, ctx, res.report.fallback); }
    const cases = tg.casesOf(f, ctx);
    const d = files.buildDir(ctx, rootScope || rootWriter ? 'ROOT' : (f.scope && /^card:/.test(f.scope) ? f.scope.split(':')[1] : ctx.cards[0]));
    const per = tg.assignCases(cases.length ? cases : [{ id: res.module, title: 'all', spec: '' }], res.tests, res.ob);
    const written = [];
    let first = true;
    const params = res.spec.fn.params.map((p) => p.name);
    const defaults = Object.fromEntries(res.spec.fn.params.filter((p) => 'default' in p).map((p) => [p.name, p.default]));
    for (const [caseId, all] of per) {
      // the root writer needs one test per case (a second writer's evidence); the card writer writes every test of the case
      const ts = rootWriter ? all.slice(0, 1) : all;
      if (!ts.length) continue;
      const stem = `test_${res.spec.fn.name}${rootWriter ? '_root' : ''}_${require('crypto').createHash('sha256').update(String(caseId)).digest('hex').slice(0, 8)}`;
      const fl = fitCases({ fn: res.spec.fn.name, params, defaults, cases: tg.toCases(ts), module: res.module, stem, caseId: String(caseId), first });
      first = false;
      written.push(...files.writeAll(d, fl, ctx, f));
    }
    if (rootWriter || rootScope) ctx.rootWritten = true;
    const body = { ...res.report, written: written.length, perCase: [...per].map(([id, ts]) => ({ case: id, tests: ts.length })) };
    fs.writeFileSync(path.join(ctx.work, 'testgen', 'report.json'), JSON.stringify(body, null, 1));
    return { value: ctx.store('testgen', body), files: written.map(ctx.to || ((p) => p)), evidence: 'testgen: ' + res.report.counts.tests + ' tests close ' + res.report.counts.closed + ' of ' + res.report.counts.obligations + ' obligations' };
  },
};
module.exports = { hybrid };
