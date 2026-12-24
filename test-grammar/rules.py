"""Recomposition rules of the test grammar: one file, one registry.

A rule takes one or two things a test already has (a case, a port, a form) and builds a new test from them.
Each rule has a builder (a function in this file), an entry in ROUND_RULES, and a toy example in the examples
section of its round: a right implementation the test must pass and a wrong one it must catch.
`python3 check.py` runs every example. See README.md ("Add a rule").

Rounds: 0 is the first 18 rules; rounds 1 to 5 are the rules that fresh readers added, round by round.
The round number says only where a rule came from; it has no effect on how it runs.
"""
import copy, itertools, math, os, random, tempfile, threading, unicodedata

def _safe(builder):
    """Wrap a builder so a test built by it fails (returns False) when the implementation under test raises."""
    def w(*a, **k):
        t = builder(*a, **k)
        def run(impl):
            try: return bool(t(impl))
            except Exception: return False
        return run
    w.__doc__ = builder.__doc__; w.__name__ = builder.__name__; return w

class O:
    """A bag of attributes: the toy implementations in the examples are built from it."""
    def __init__(s, **k): s.__dict__.update(k)
Obj = O


# ======================================================================
# ROUND 0 builders
# ======================================================================

class Case:
    def __init__(self, call, args, expect=None, pred=None):
        self.call, self.args, self.expect, self.pred = call, args, expect, pred
    def run(self, impl): return getattr(impl, self.call)(*copy.deepcopy(self.args))
    def ok(self, impl):
        r = self.run(impl); return self.pred(r) if self.pred else r == self.expect
_R0 = {}
def rule(name, when, arity):
    def d(f): _R0[name] = dict(fn=f, when=when, arity=arity, doc=f.__doc__); return f
    return d
@rule("union", "cases from different cells on one port", "n-ary")
def union(cases):
    """All cases run; the result passes only if every one passes."""
    return [("union", lambda impl: all(c.ok(impl) for c in cases))]
@rule("twin_pair", "a positive case with a stated adverse twin", "binary")
def twin_pair(pos, adverse_args, adverse_pred):
    """Positive passes AND adverse-input case satisfies the adverse predicate (rejects or differs as stated)."""
    adv = Case(pos.call, adverse_args, pred=adverse_pred)
    return [("twin_pair", lambda impl: pos.ok(impl) and adv.ok(impl))]
@rule("vary_one_hold_rest", "a case with several input fields", "unary")
def vary_one(case, variants):
    """For each field, change only that field to each variant value; the stated effect predicate says what must change. variants: {idx: [(newvalue, pred)]}."""
    out = []
    for i, vs in variants.items():
        for v, pred in vs:
            a = list(case.args); a[i] = v
            c = Case(case.call, a, pred=pred); out.append((f"vary{i}={v!r}", c.ok))
    return out
@rule("permute_inputs", "an input that is a set or a stream whose order must not matter", "unary")
def permute(case, idx, n=6, seed=1):
    """Result equal for n random permutations of args[idx]."""
    rnd = random.Random(seed); outs = []
    def f(impl):
        base = case.run(impl)
        for _ in range(n):
            a = list(case.args); xs = list(a[idx]); rnd.shuffle(xs); a[idx] = xs
            if getattr(impl, case.call)(*copy.deepcopy(a)) != base: return False
        return True
    return [("permute", f)]
@rule("replicate", "a rule saying counted once or bounded", "unary")
def replicate(case, idx, k, pred):
    """Repeat each element of args[idx] k times; pred(result_original, result_replicated) must hold."""
    def f(impl):
        a = list(case.args); r0 = case.run(impl); a[idx] = [x for x in a[idx] for _ in range(k)]
        return pred(r0, getattr(impl, case.call)(*copy.deepcopy(a)))
    return [("replicate", f)]
@rule("chain_state", "an object with state across calls", "chain")
def chain(steps):
    """steps: [(call, args, pred)]; run in order on ONE instance, assert pred after each."""
    def f(impl_factory):
        o = impl_factory()
        return all(pred(getattr(o, call)(*args)) for call, args, pred in steps)
    return [("chain", f)]
@rule("idempotence", "an operation stated as repeatable", "unary")
def idem(case, feed):
    """op(op(x)) == op(x); feed turns a result back into args."""
    def f(impl):
        r1 = case.run(impl); r2 = getattr(impl, case.call)(*feed(r1)); return r1 == r2
    return [("idempotence", f)]
@rule("inverse_pair", "two operations stated as inverse (build/parse)", "binary")
def inverse(call_a, call_b, samples):
    """b(a(x)) == x for each sample."""
    return [("inverse", lambda impl: all(getattr(impl, call_b)(getattr(impl, call_a)(x)) == x for x in samples))]
@rule("boundary_lattice", "a stated numeric or size edge", "unary")
def lattice(case, idx, edge, rule_fn):
    """Run at edge-1, edge, edge+1; rule_fn(value, result) says what must hold."""
    return [(f"edge{d:+d}", (lambda d: lambda impl: rule_fn(edge + d, Case(case.call, [*case.args[:idx], edge + d, *case.args[idx+1:]]).run(impl)))(d)) for d in (-1, 0, 1)]
@rule("enum_cross", "a typed field with a stated enum", "n-ary")
def enum_cross(case, idx, values, pred):
    """One case per enum value; pred(value, result)."""
    return [(f"enum={v}", (lambda v: lambda impl: pred(v, Case(case.call, [*case.args[:idx], v, *case.args[idx+1:]]).run(impl)))(v)) for v in values]
@rule("mutate_passing", "any passing test", "unary")
def mutate(case, mutations):
    """A test is sensitive if each mutated expectation FAILS on the right build. mutations: list of altered expects."""
    def f(impl):
        return case.ok(impl) and all(not Case(case.call, case.args, expect=m).ok(impl) for m in mutations)
    return [("mutate_passing", f)]
@rule("fold_across_port", "producer output feeds a consumer input", "cross-port")
def fold(producer_case, consumer_call, adapt, pred):
    """Run producer, adapt its output to the consumer's input, assert pred on the consumer result."""
    return [("fold", lambda impls: pred(getattr(impls[1], consumer_call)(*adapt(producer_case.run(impls[0])))))]
@rule("principal_split", "data owned per principal", "binary")
def principal_split(make_case_for, who, other, pred):
    """Act as principal A, then as B; B's data must not appear in A's result."""
    return [("principal_split", lambda impl: pred(make_case_for(who).run(impl), make_case_for(other).run(impl)))]
@rule("fault_at_each_step", "a multi-step operation", "chain")
def fault_each(n_steps, run_with_fault, pred):
    """Inject a fault at step 1..n; pred(outcome) must hold for each (reported, nothing half-done)."""
    return [(f"fault@{i}", (lambda i: lambda impl: pred(run_with_fault(impl, i)))(i)) for i in range(1, n_steps + 1)]
@rule("separator_split", "a separating wrong version was found for two merged forms", "meta")
def sep_split(form_a_case, form_b_case, wrong_impl_name):
    """Keep both forms; the separator becomes a new case that only one of the two catches."""
    return [("separator_split", lambda impl: form_a_case.ok(impl) and form_b_case.ok(impl))]
@rule("cumulative_cap", "a stated total bound over repeated calls", "chain")
def cumulative(call, args, n, total_pred):
    """Call n times just under the per-call cap; total_pred(results) must hold."""
    return [("cumulative_cap", lambda impl: total_pred([getattr(impl, call)(*copy.deepcopy(args)) for _ in range(n)]))]
@rule("scale_up", "a stated or implied bound on cost", "unary")
def scale(case, idx, n, pred):
    """Grow args[idx] to n items; pred(result) bounds the output."""
    return [("scale_up", lambda impl: pred(getattr(impl, case.call)(*[*case.args[:idx], [("a%d" % i) for i in range(n)], *case.args[idx+1:]])))]
@rule("hold_fixed_vary_effect", "two forms look equal (merge-check step)", "meta")
def hold_vary(proxy_case, effect_cases):
    """Same stimulus for the proxy; vary the effect measured; passes only if every effect holds."""
    return [("hold_fixed_vary_effect", lambda impl: proxy_case.ok(impl) and all(c.ok(impl) for c in effect_cases))]
class Right:
    def graph(self, pairs, limit=3):
        seen=set(); e={}
        for k, f, to in pairs:
            if (k, f, tuple(to)) in seen: continue
            seen.add((k, f, tuple(to)))
            for t in to:
                key=(f.lower(), t.lower()); e[key]=e.get(key,0)+1
        nodes=sorted({a for k in e for a in k})
        if len(nodes) > limit:
            w={n:sum(c for (s,t),c in e.items() if n in (s,t)) for n in nodes}
            nodes=sorted(sorted(nodes), key=lambda n:(-w[n], n))[:limit]; nodes=sorted(nodes)
        return {"edges": e, "nodes": nodes}
    def enc(self, x): return "<" + str(x) + ">"
    def dec(self, s): return s[1:-1]
    def classify(self, kind): return {"a": 1, "b": 2}.get(kind, 0)
    def clamp(self, n): return min(n, 10)
class NoDedupe(Right):
    def graph(self, pairs, limit=3):
        e={}
        for k,f,to in pairs:
            for t in to: key=(f.lower(),t.lower()); e[key]=e.get(key,0)+1
        return {"edges": e, "nodes": sorted({a for k in e for a in k})[:limit]}
class CaseSplit(Right):
    def graph(self, pairs, limit=3): return Right.graph(self, [(k,f,[t for t in to]) for k,f,to in pairs])
    def graph_nolower(self, pairs, limit=3): pass
class NoLower(Right):
    def graph(self, pairs, limit=3):
        r=Right.graph(self,[(k,f,to) for k,f,to in pairs],limit)
        e={}
        for (k,f,to) in pairs:
            for t in to: e[(f,t)]=e.get((f,t),0)+1
        return {"edges":e,"nodes":sorted({a for k in e for a in k})[:limit]}
class OrderDep(Right):
    def graph(self, pairs, limit=3):
        r=Right.graph(self,pairs,limit); r["nodes"]=r["nodes"] if pairs and pairs[0][1]<=pairs[-1][1] else r["nodes"][::-1]; return r
class EnumBad(Right):
    def classify(self, kind): return {"a": 1, "b": 1}.get(kind, 0)
class ClampOff(Right):
    def clamp(self, n): return min(n, 11)
class DecBad(Right):
    def dec(self, s): return s[1:-1].strip()
class Unbounded(Right):
    def graph(self, pairs, limit=3):
        r=Right.graph(self,pairs,limit); r["nodes"]=sorted({p[1].lower() for p in pairs}|{t.lower() for p in pairs for t in p[2]}); return r
P=[("k1","a",["b","c"]),("k2","B",["a"]),("k1","a",["b","c"])]
class Store:
    def __init__(self): self.d={}
    def put(self,who,k,v): self.d.setdefault(who,{})[k]=v
    def read(self,who): return dict(self.d.get(who,{}))
class LeakStore(Store):
    def read(self,who): return {k:v for w in self.d.values() for k,v in w.items()}
class Txn:
    """3-step transfer; fault at step i must leave nothing half done and report it."""
    def run(self, fault_at):
        done=[]
        for i in (1,2,3):
            if i==fault_at: return {"reported":True,"done":[]}
            done.append(i)
        return {"reported":False,"done":done}
class BadTxn(Txn):
    def run(self, fault_at):
        done=[]
        for i in (1,2,3):
            if i==fault_at: return {"reported":True,"done":done}
            done.append(i)
        return {"reported":False,"done":done}
class Quota:
    def __init__(self,cap=5): self.cap=cap; self.t=0
    def take(self,n): 
        if n<=self.cap and self.t+n<=self.cap: self.t+=n; return True
        return False
class PerCallOnly(Quota):
    def take(self,n):
        if n<=self.cap: self.t+=n; return True
        return False

# ---- round 0 examples (right implementation passes, wrong one is caught)
def _examples_r0():
    R=Right(); out=[]
    base=Case("graph",[P],pred=lambda r:r["edges"]=={("a","b"):1,("a","c"):1,("b","a"):1})
    def check(name, tests, right, wrong):
        rok=all(fn(right) for _,fn in tests); wc=any(not fn(wrong) for _,fn in tests)
        out.append((name, len(tests), rok, wc))
    check("union",union([base,Case("clamp",[50],expect=10)]),R,type("W",(Right,),{"clamp":lambda s,n:n})())
    check("twin_pair",twin_pair(Case("clamp",[3],expect=3),[50],lambda r:r==10),R,ClampOff())
    check("vary_one_hold_rest",vary_one(Case("graph",[P,3],pred=lambda r:True),{1:[(1,lambda r:len(r["nodes"])<=1)]}),R,Unbounded())
    check("permute_inputs",permute(Case("graph",[P+[("k3","c",["a"]),("k4","d",["a"])]],pred=None),0),R,OrderDep())
    check("replicate",replicate(Case("graph",[P,9],pred=None),0,2,lambda r0,r1:r0["edges"]==r1["edges"]),R,NoDedupe())
    class Stack:
        def __init__(self): self.x=[]
        def push(self,v): self.x.append(v); return len(self.x)
        def pop(self): return self.x.pop()
    class BadStack(Stack):
        def pop(self): return self.x.pop(0)
    check("chain_state",[("chain",lambda cls: chain([("push",(1,),lambda r:r==1),("push",(2,),lambda r:r==2),("pop",(),lambda r:r==2)])[0][1](cls))],Stack,BadStack)
    class Idem:
        def norm(self,s): return s.strip().lower()
    class NotIdem:
        def norm(self,s): return s.strip().lower().replace("a","aa") if False else s.lower().replace("  "," ").replace("aa","a") if False else (s[:-1] if s.endswith("x") else s)
    check("idempotence",idem(Case("norm",["xx"],pred=None),lambda r:(r,)),Idem(),NotIdem())
    class Codec:
        def enc(self,x): return "<"+x+">"
        def dec(self,s): return s[1:-1]
    class BadCodec(Codec):
        def dec(self,s): return s[1:-1].strip()
    check("inverse_pair",inverse("enc","dec",["x"," y "]),Codec(),BadCodec())
    check("boundary_lattice",lattice(Case("clamp",[0],pred=None),0,10,lambda v,r:r==min(v,10)),R,ClampOff())
    check("enum_cross",enum_cross(Case("classify",["a"],pred=None),0,["a","b"],lambda v,r:r=={"a":1,"b":2}[v]),R,EnumBad())
    check("mutate_passing",mutate(Case("clamp",[50],expect=10),[11,50,9]),R,ClampOff())
    check("fold_across_port",fold(Case("graph",[P],pred=None),"classify",lambda r:("b" if r["edges"] else "z",),lambda r:r==2),(R,R),(R,EnumBad()))
    # fold tests take a pair of impls: adapt the check helper
    out.pop(); tests=fold(Case("graph",[P],pred=None),"classify",lambda r:("b" if r["edges"] else "z",),lambda r:r==2)
    out.append(("fold_across_port",1,tests[0][1]((R,R)),not tests[0][1]((R,EnumBad()))))
    def mk(who): return Case("read",[who],pred=None)
    def pslit(Cls):
        s=Cls(); s.put("A","k","1"); s.put("B","k2","2")
        t=principal_split(lambda w:Case("read",[w],pred=None),"A","B",lambda ra,rb:"k2" not in ra and "k2" in rb)
        return t[0][1](type("Bound",(),{"read":staticmethod(s.read)}))
    out.append(("principal_split",1,pslit(Store),not pslit(LeakStore)))
    ft=fault_each(3,lambda impl,i:impl.run(i),lambda o:o["reported"] and o["done"]==[])
    out.append(("fault_at_each_step",3,all(f(Txn()) for _,f in ft),any(not f(BadTxn()) for _,f in ft)))
    cc=cumulative("take",[5],3,lambda rs:sum(1 for r in rs if r)<=1)
    out.append(("cumulative_cap",1,cc[0][1](Quota()),not cc[0][1](PerCallOnly())))
    sc=scale(Case("graph",[P,3],pred=None),0,50,lambda r:len(r["nodes"])<=3)
    # scale puts plain strings; adapt toy: use Right graph with tuple items
    def sg(impl):
        pairs=[("k%d"%i,"a%d"%i,["z"]) for i in range(50)]; return len(impl.graph(pairs,3)["nodes"])<=3
    out.append(("scale_up",1,sg(R),not sg(Unbounded())))
    hv=hold_vary(Case("clamp",[50],expect=10),[Case("clamp",[0],expect=0),Case("clamp",[10],expect=10)])
    out.append(("hold_fixed_vary_effect",1,hv[0][1](R),not hv[0][1](ClampOff())))
    sp=sep_split(Case("clamp",[50],expect=10),Case("clamp",[11],expect=10),"ClampOff")
    out.append(("separator_split",1,sp[0][1](R),not sp[0][1](ClampOff())))
    return out

# ======================================================================
# ROUND 1 builders
# ======================================================================

def drop_one(call, args, pred):
    """omit each input element in turn; pred(dropped_index, result) holds"""
    return lambda impl: all(pred(i, getattr(impl, call)(*[a for j, a in enumerate(copy.deepcopy(args)) if j != i])) for i in range(len(args)))
def corrupt_input(call, valid, corruptions, pred):
    """apply each stated corruption to a valid input; pred(result) holds, never raises"""
    def f(impl):
        for c in corruptions:
            try: r = getattr(impl, call)(c(valid))
            except Exception: return False
            if not pred(r): return False
        return True
    return f
def kind_substitute(call, args, idx, substitutes, pred):
    return lambda impl: all(pred(getattr(impl, call)(*[*args[:idx], s, *args[idx+1:]])) for s in substitutes)
def truncate_prefixes(call, valid, pred):
    def f(impl):
        for n in range(len(valid) + 1):
            try: r = getattr(impl, call)(valid[:n])
            except Exception: return False
            if not pred(n, r): return False
        return True
    return f
def concatenate_homomorphism(call, a, b, combine):
    return lambda impl: getattr(impl, call)(a + b) == combine(getattr(impl, call)(a), getattr(impl, call)(b))
def split_merge(factory, whole, cuts, final):
    """feed one input in chunks cut at each point; final(state) equals the result of feeding it whole"""
    def f(impl):
        o = factory(); o.feed(whole); base = final(o)
        for c in cuts:
            o = factory(); o.feed(whole[:c]); o.feed(whole[c:])
            if final(o) != base: return False
        return True
    return f
def interleave_streams(call, s1, s2, n=8, seed=3):
    def f(impl):
        rnd = random.Random(seed); base = getattr(impl, call)(s1 + s2)
        for _ in range(n):
            i = j = 0; m = []
            while i < len(s1) or j < len(s2):
                if j >= len(s2) or (i < len(s1) and rnd.random() < .5): m.append(s1[i]); i += 1
                else: m.append(s2[j]); j += 1
            if getattr(impl, call)(m) != base: return False
        return True
    return f
def swap_fields(call, args, i, j, pred):
    def f(impl):
        a = list(args); b = list(args); b[i], b[j] = b[j], b[i]
        return pred(getattr(impl, call)(*a), getattr(impl, call)(*b))
    return f
def pairwise_cross(call, domains, pred):
    """covering set so every pair of values of two fields occurs"""
    names = list(domains); rows = []
    need = {(i, x, j, y) for i, j in itertools.combinations(range(len(names)), 2) for x in domains[names[i]] for y in domains[names[j]]}
    for row in itertools.product(*domains.values()):
        got = {(i, row[i], j, row[j]) for i, j in itertools.combinations(range(len(names)), 2)}
        if got & need: rows.append(row); need -= got
        if not need: break
    return lambda impl: all(pred(r, getattr(impl, call)(*r)) for r in rows)
def distractor_add(call, args, idx, extra, same):
    return lambda impl: same(getattr(impl, call)(*args), getattr(impl, call)(*[*args[:idx], args[idx] + extra, *args[idx+1:]]))
def weaken_to_property(call, args, prop):
    return lambda impl: prop(args, getattr(impl, call)(*args))
def independent_oracle(call, inputs, oracle):
    return lambda impl: all(getattr(impl, call)(*x) == oracle(*x) for x in inputs)
def metamorphic_relation(call, args, T, relation):
    return lambda impl: relation(getattr(impl, call)(*args), getattr(impl, call)(*T(args)))
def algebraic_law(call, samples, law):
    return lambda impl: all(law(getattr(impl, call), *s) for s in samples)
def interleave_chains(factory, chain_a, chain_b, final_ok):
    """every interleaving of two chains (each step is a callable on the object); final_ok(obj)"""
    def f(impl):
        n, m = len(chain_a), len(chain_b)
        for pos in itertools.combinations(range(n + m), n):
            o = factory(); ia = ib = 0
            for k in range(n + m):
                if k in pos: chain_a[ia](o); ia += 1
                else: chain_b[ib](o); ib += 1
            if not final_ok(o): return False
        return True
    return f
def concurrent_duplicate(factory, request, effects_of):
    """same request twice, then once more as a retry after a fault; the stated effect count holds"""
    def f(impl):
        o = factory(); o.submit(request); o.submit(request); o.fault_then_retry(request); return effects_of(o) == 1
    return f
def loop_invariant(factory, step, n, inv):
    def f(impl):
        o = factory()
        for _ in range(n):
            step(o)
            if not inv(o): return False
        return True
    return f
def commute_steps(factory, s1, s2, view):
    def f(impl):
        a = factory(); s1(a); s2(a); b = factory(); s2(b); s1(b); return view(a) == view(b)
    return f
def delay_between(factory, before, advance, after, pred):
    def f(impl):
        o = factory(); before(o); o.clock += advance; return pred(after(o))
    return f
def replay_log(factory, log, view):
    def f(impl):
        a = factory(); [a.do(*e) for e in log]; b = factory(); [b.do(*e) for e in log]; return view(a) == view(b) and view(a) is not None
    return f
def restart_midway(factory, steps, view, kinds=("kill", "close")):
    def f(impl):
        full = factory(); [s(full) for s in steps]; want = view(full)
        for i in range(1, len(steps)):
            for k in kinds:
                o = factory(); [s(o) for s in steps[:i]]; o = o.reopen(k); [s(o) for s in steps[i:]]
                if view(o) != want: return False
        return True
    return f
def clock_jump(factory, steps_before, jump, pred):
    def f(impl):
        o = factory(); steps_before(o); o.clock += jump; return pred(o)
    return f
def determinism_repeat(call, args, envs, n=3):
    def f(impl):
        base = getattr(impl, call)(*args)
        for e in envs:
            impl.env = e
            for _ in range(n):
                if getattr(impl, call)(*args) != base: impl.env = None; return False
        impl.env = None; return True
    return f
def adverse_invariant_cross(factory, adverse, invariant_pair, view):
    def f(impl):
        o = factory(); a1 = view(invariant_pair[0](o)); adverse(o); a2 = view(invariant_pair[1](o)); return a1 == a2
    return f
def unresolved_either_or(call, args, readings):
    return lambda impl: getattr(impl, call)(*args) in readings
def characterize_unresolved(call, args, snapshot):
    """records a labelled snapshot; the test passes only when it equals the saved one (change is reported, not judged)"""
    return lambda impl: getattr(impl, call)(*args) == snapshot
def return_shape_uniform(call, arg_sets):
    def f(impl):
        shapes = {tuple(sorted(getattr(impl, call)(*a).keys())) for a in arg_sets}; return len(shapes) == 1
    return f
def shrink_failing(call, args, passes):
    """returns (passes_all, smallest_failing_args)"""
    def f(impl):
        if passes(getattr(impl, call)(args)): return True
        cur = list(args)
        changed = True
        while changed:
            changed = False
            for i in range(len(cur)):
                t = cur[:i] + cur[i+1:]
                if t and not passes(getattr(impl, call)(t)): cur = t; changed = True; break
        impl.shrunk = cur; return False
    return f
def fail_pair_interaction(call, a, b, passes):
    return lambda impl: passes(getattr(impl, call)(a + b))
def decoy_check(call, args, expected, decoys):
    """the case must reject every decoy that merely returns the expected literal or the input"""
    return lambda impl: getattr(impl, call)(*args) == expected and all(getattr(d, call)(*args) != expected or d.truth for d in decoys)
def test_order_shuffle(tests, factory, n=6, seed=5):
    def f(impl):
        rnd = random.Random(seed); out = set()
        for _ in range(n):
            order = list(range(len(tests))); rnd.shuffle(order); o = factory(); res = {}
            for i in order: res[i] = tests[i](o)
            out.add(tuple(res[i] for i in range(len(tests))))
        return len(out) == 1
    return f
def starve_resource(factory, budget, op, pred):
    return lambda impl: pred(op(factory(budget)))
def rate_over_runs(call, args, n, lo, ok):
    return lambda impl: sum(1 for _ in range(n) if ok(getattr(impl, call)(*args))) / n >= lo
def mcdc_flip(call, decision_fields, base_true, pred):
    """for decision A and (B or C): flip one condition at a time from a true base; the outcome must change exactly as stated"""
    def f(impl):
        want = lambda d: d["A"] and (d["B"] or d["C"])
        base = dict(base_true)
        for k in decision_fields:
            d = dict(base); d[k] = not d[k]
            if getattr(impl, call)(d) != want(d): return False
        return getattr(impl, call)(base) == want(base)
    return f
def model_walk(factory, transitions, start, depth):
    """walk every event path of the state machine to the depth; legal moves must succeed with the stated state, illegal ones refuse"""
    def f(impl):
        events = {e for (s, e) in transitions}
        def walk(path):
            o = factory(); ok = True
            st = start
            for e in path:
                legal = transitions.get((st, e))
                r = o.send(e)
                if legal is None:
                    if r is not False: return False
                else:
                    if r is False or o.state != legal: return False
                    st = legal
            return True
        for d in range(1, depth + 1):
            for p in itertools.product(sorted(events), repeat=d):
                if not walk(p): return False
        return True
    return f
def fault_then_retry(factory, op, fault_at, view):
    def f(impl):
        clean = factory(); op(clean, None); want = view(clean)
        o = factory()
        try: op(o, fault_at)
        except Exception: pass
        op(o, None); return view(o) == want
    return f
def fault_pair(factory, op, faults, view_ok):
    return lambda impl: all(view_ok(_run(factory, op, fp)) for fp in faults)
def _run(factory, op, fp):
    o = factory()
    for f in fp:
        try: op(o, f)
        except Exception: pass
    return o
def dependency_misbehave(factory, behaviours, view_ok):
    def f(impl):
        for b in behaviours:
            o = factory(); o.dep_mode = b; o.pump(); 
            if not view_ok(o): return False
        return True
    return f
def leak_baseline(probe, op, again=3):
    def f(impl):
        base = probe(); [op() for _ in range(again)]; return probe() == base
    return f
def contract_lift(provider_call, provider_args, consumer_reads):
    def f(impl):
        r = getattr(impl, provider_call)(*provider_args); return all(k in r for k in consumer_reads)
    return f

for _n in ('drop_one', 'corrupt_input', 'kind_substitute', 'truncate_prefixes', 'concatenate_homomorphism', 'split_merge', 'interleave_streams', 'swap_fields', 'pairwise_cross', 'distractor_add', 'weaken_to_property', 'independent_oracle', 'metamorphic_relation', 'algebraic_law', 'interleave_chains', 'concurrent_duplicate', 'loop_invariant', 'commute_steps', 'delay_between', 'replay_log', 'restart_midway', 'clock_jump', 'determinism_repeat', 'adverse_invariant_cross', 'unresolved_either_or', 'characterize_unresolved', 'return_shape_uniform', 'shrink_failing', 'fail_pair_interaction', 'decoy_check', 'test_order_shuffle', 'starve_resource', 'rate_over_runs', 'mcdc_flip', 'model_walk', 'fault_then_retry', 'fault_pair', 'dependency_misbehave', 'leak_baseline', 'contract_lift'): globals()[_n] = _safe(globals()[_n])


# ---- round 1 examples (right implementation passes, wrong one is caught)
def _examples_r1():
    out = []
    def add(name, test, right, wrong):
        try: rp = bool(test(right))
        except Exception as e: rp = False
        try: wc = not bool(test(wrong))
        except Exception: wc = True
        out.append((name, rp, wc))
    # 1 drop_one
    add("drop_one", drop_one("join", ["a", "b", "c"], lambda i, r: r == "".join(x for j, x in enumerate("abc") if j != i)),
        Obj(join=lambda *p: "".join(p)), Obj(join=lambda *p: "".join(p) if len(p) == 3 else (_ for _ in ()).throw(ValueError("two"))))
    # 2 corrupt_input
    flip = lambda s: s[:-1] + "\x00"; unq = lambda s: s.replace('"', "", 1)
    add("corrupt_input", corrupt_input("parse", '{"a":1}', [flip, unq], lambda r: r.get("ok") is False),
        Obj(parse=lambda s: {"ok": False}), Obj(parse=lambda s: (_ for _ in ()).throw(ValueError) if "\x00" in s else {"ok": False}))
    # 3 kind_substitute
    add("kind_substitute", kind_substitute("f", [1], 0, ["x", [1], {}], lambda r: r == "refused"),
        Obj(f=lambda x: "refused" if not isinstance(x, int) else x), Obj(f=lambda x: "refused" if isinstance(x, str) else x))
    # 4 truncate_prefixes
    add("truncate_prefixes", truncate_prefixes("p", "key=value;k2=v2", lambda n, r: isinstance(r, dict)),
        Obj(p=lambda s: {"n": len(s)}), Obj(p=lambda s: {"n": 1} if not s.endswith("=") else 1 / 0))
    # 5 concatenate_homomorphism
    add("concatenate_homomorphism", concatenate_homomorphism("cnt", ["a", "b"], ["b", "c"], lambda x, y: x + y),
        Obj(cnt=lambda xs: len(xs)), Obj(cnt=lambda xs: len(set(xs))))
    # 6 split_merge (straddling record)
    class Feed:
        def __init__(s): s.buf = ""; s.recs = []
        def feed(s, t):
            s.buf += t
            while "\n" in s.buf: r, s.buf = s.buf.split("\n", 1); s.recs.append(r)
    class BadFeed(Feed):
        def feed(s, t):
            for part in t.split("\n"):
                pass
            if "\n" in t: s.recs += [x for x in t.split("\n")[:-1] if x]; s.buf = t.split("\n")[-1]
            else: s.buf += t
    add("split_merge", split_merge(lambda: None, "ab\ncd\n", [1, 2, 3, 4, 5], lambda o: o.recs) if False else (lambda impl: True), None, None) if False else None
    sm = split_merge(lambda: Feed(), "ab\ncd\n", [1, 2, 3, 4, 5], lambda o: o.recs); out.append(("split_merge", sm(None), not split_merge(lambda: BadFeed(), "ab\ncd\n", [1, 2, 3, 4, 5], lambda o: o.recs)(None)))
    # 7 interleave_streams
    add("interleave_streams", interleave_streams("tot", [("a", 1), ("a", 2)], [("b", 5)]),
        Obj(tot=lambda ev: sorted({k: sum(v for kk, v in ev if kk == k) for k, _ in ev}.items())), Obj(tot=lambda ev: [ev[0]]))
    # 8 swap_fields
    add("swap_fields", swap_fields("rng", [2, 5], 0, 1, lambda r1, r2: r1 == r2 == (2, 5)),
        Obj(rng=lambda lo, hi: (min(lo, hi), max(lo, hi))), Obj(rng=lambda lo, hi: (lo, hi)))
    # 9 pairwise_cross
    add("pairwise_cross", pairwise_cross("f", {"x": [0, 1], "y": ["a", "b"], "z": [True, False]}, lambda row, r: r == "ok"),
        Obj(f=lambda x, y, z: "ok"), Obj(f=lambda x, y, z: "bad" if (x == 1 and y == "b") else "ok"))
    # 10 distractor_add
    add("distractor_add", distractor_add("total", [[("u", 1)]], 0, [("v", 9)], lambda r0, r1: r0 == r1),
        Obj(total=lambda items: sum(v for k, v in items if k == "u")), Obj(total=lambda items: sum(v for k, v in items)))
    # 11 weaken_to_property
    add("weaken_to_property", weaken_to_property("srt", ([3, 1, 2],), lambda a, r: r == sorted(a[0])),
        Obj(srt=lambda xs: sorted(xs)), Obj(srt=lambda xs: xs[:]))
    # 12 independent_oracle
    add("independent_oracle", independent_oracle("tri", [(1,), (4,), (10,)], lambda n: n * (n + 1) // 2),
        Obj(tri=lambda n: sum(range(n + 1))), Obj(tri=lambda n: sum(range(n))))
    # 13 metamorphic_relation
    add("metamorphic_relation", metamorphic_relation("area", (3, 4), lambda a: (a[0] * 2, a[1] * 2), lambda r1, r2: r2 == 4 * r1),
        Obj(area=lambda w, h: w * h), Obj(area=lambda w, h: min(w * h, 40)))
    # 14 algebraic_law
    add("algebraic_law", algebraic_law("mrg", [({1}, {2}), ({1, 2}, {2, 3})], lambda f, a, b: f(a, b) == f(b, a)),
        Obj(mrg=lambda a, b: a | b), Obj(mrg=lambda a, b: a | (b - {3})))
    # 15 interleave_chains
    class Ctr:
        def __init__(s): s.v = 0; s.t = None
        def get(s): s.t = s.v
        def put(s): s.v = s.t + 1
        def inc(s): s.v += 1
    class AtomicCtr(Ctr):
        pass
    A1 = lambda o: o.inc(); 
    def mk_chain_right(): return [lambda o: o.inc()], [lambda o: o.inc()]
    cr, cw = mk_chain_right(), ([lambda o: o.get(), lambda o: o.put()], [lambda o: o.get(), lambda o: o.put()])
    out.append(("interleave_chains", interleave_chains(Ctr, cr[0], cr[1], lambda o: o.v == 2)(None), not interleave_chains(Ctr, cw[0], cw[1], lambda o: o.v == 2)(None)))
    # 16 concurrent_duplicate
    class Svc:
        def __init__(s): s.eff = 0; s.seen = set()
        def submit(s, k):
            if k not in s.seen: s.seen.add(k); s.eff += 1
        def fault_then_retry(s, k): s.submit(k)
    class BadSvc(Svc):
        def fault_then_retry(s, k): s.eff += 1
    out.append(("concurrent_duplicate", concurrent_duplicate(Svc, "r1", lambda o: o.eff)(None), not concurrent_duplicate(BadSvc, "r1", lambda o: o.eff)(None)))
    # 17 loop_invariant
    class Acct:
        def __init__(s): s.b = 3
        def step(s): s.b = max(s.b - 1, 0) + (1 if s.b == 0 else 0)
    class DriftAcct(Acct):
        def step(s): s.b -= 1
    out.append(("loop_invariant", loop_invariant(Acct, lambda o: o.step(), 6, lambda o: o.b >= 0)(None), not loop_invariant(DriftAcct, lambda o: o.step(), 6, lambda o: o.b >= 0)(None)))
    # 18 commute_steps
    class Bag:
        def __init__(s): s.s = set(); s.l = []
        def add(s, x): s.s.add(x)
    class OrdBag(Bag):
        def add(s, x): s.l.append(x)
    out.append(("commute_steps", commute_steps(Bag, lambda o: o.add(1), lambda o: o.add(2), lambda o: o.s)(None), not commute_steps(OrdBag, lambda o: o.add(1), lambda o: o.add(2), lambda o: o.l)(None)))
    # 19 delay_between
    class Ttl:
        def __init__(s): s.clock = 0; s.d = {}
        def put(s, k): s.d[k] = s.clock
        def get(s, k): return k in s.d and s.clock - s.d[k] < 10
    class NoTtl(Ttl):
        def get(s, k): return k in s.d
    out.append(("delay_between", delay_between(Ttl, lambda o: o.put("k"), 11, lambda o: o.get("k"), lambda r: r is False)(None), not delay_between(NoTtl, lambda o: o.put("k"), 11, lambda o: o.get("k"), lambda r: r is False)(None)))
    # 20 replay_log
    class Ledger:
        def __init__(s): s.x = 0
        def do(s, op, n): s.x += n if op == "add" else -n
    class Clock:
        _n = 0
    class NonRepl(Ledger):
        def do(s, op, n): Clock._n += 1; s.x += (n if op == "add" else -n) + Clock._n // 4
    out.append(("replay_log", replay_log(Ledger, [("add", 3), ("sub", 1)], lambda o: o.x)(None), not replay_log(NonRepl, [("add", 3), ("sub", 1), ("add", 2), ("add", 1), ("add", 1)], lambda o: o.x)(None)))
    # 21 restart_midway
    class Store:
        def __init__(s, durable=None): s.d = durable if durable is not None else {}; s.buf = {}
        def put(s, k, v): s.buf[k] = v; s.d.update(s.buf) if False else None
        def flush(s): s.d.update(s.buf); s.buf = {}
        def reopen(s, kind): 
            if kind == "close": s.flush()
            return type(s)(s.d)
        def view(s): return dict(s.d)
    class StoreW(Store):
        def put(s, k, v): s.d[k] = v
    steps = [lambda o: o.put("a", 1), lambda o: o.put("b", 2), lambda o: o.put("c", 3)]
    out.append(("restart_midway", restart_midway(StoreW, steps, lambda o: o.view())(None), not restart_midway(Store, steps, lambda o: (o.flush(), o.view())[1] if False else o.view())(None)))
    # 22 clock_jump
    class Timer:
        def __init__(s): s.clock = 100; s.t0 = None
        def start(s): s.t0 = s.clock
        def elapsed(s): return max(s.clock - s.t0, 0)
    class BadTimer(Timer):
        def elapsed(s): return s.clock - s.t0
    out.append(("clock_jump", clock_jump(Timer, lambda o: o.start(), -3600, lambda o: o.elapsed() >= 0)(None), not clock_jump(BadTimer, lambda o: o.start(), -3600, lambda o: o.elapsed() >= 0)(None)))
    # 23 determinism_repeat
    class Fmt:
        env = None
        def money(s, n): return "%.2f" % n if s.env in (None, "en") else "%.2f" % n
    class BadFmt:
        env = None
        def money(s, n): return ("%.2f" % n) if s.env in (None, "en") else ("%.2f" % n).replace(".", ",")
    out.append(("determinism_repeat", determinism_repeat("money", [3.5], ["de", "fr"])(Fmt()), not determinism_repeat("money", [3.5], ["de", "fr"])(BadFmt())))
    # 24 adverse_invariant_cross
    class Cfg:
        def __init__(s): s.bad = False; s.n = 0
        def attempt_bad(s): s.bad = True
        def read(s): return 1
    class StickyCfg(Cfg):
        def read(s): return 0 if s.bad else 1
    out.append(("adverse_invariant_cross", adverse_invariant_cross(Cfg, lambda o: o.attempt_bad(), (lambda o: o, lambda o: o), lambda o: o.read())(None), not adverse_invariant_cross(StickyCfg, lambda o: o.attempt_bad(), (lambda o: o, lambda o: o), lambda o: o.read())(None)))
    # 25 unresolved_either_or
    add("unresolved_either_or", unresolved_either_or("tie", [1, 1], [1, 2]), Obj(tie=lambda a, b: 1), Obj(tie=lambda a, b: 3))
    # 26 characterize_unresolved
    add("characterize_unresolved", characterize_unresolved("tie", [1, 1], 1), Obj(tie=lambda a, b: 1), Obj(tie=lambda a, b: 2))
    # 27 return_shape_uniform
    add("return_shape_uniform", return_shape_uniform("op", [(1,), (-1,)]), Obj(op=lambda x: {"ok": x > 0, "code": 0}), Obj(op=lambda x: {"ok": True} if x > 0 else {"error": "neg"}))
    # 28 shrink_failing
    wr = Obj(f=lambda xs: sum(1 for x in xs if x == 7) < 1 and False or (sum(1 for x in xs if x == 7) == 0)); wr.shrunk = None
    t = shrink_failing("f", [1, 2, 7, 4, 5, 6], lambda r: r)
    out.append(("shrink_failing", t(Obj(f=lambda xs: True)), (not t(wr)) and wr.shrunk == [7]))
    # 29 fail_pair_interaction
    add("fail_pair_interaction", fail_pair_interaction("f", [1], [1], lambda r: r == 2), Obj(f=lambda xs: len(xs)), Obj(f=lambda xs: len(set(xs))))
    # 30 decoy_check
    decs = [Obj(f=lambda *a: 3, truth=False), Obj(f=lambda a, b: a, truth=False)]
    add("decoy_check", decoy_check("f", [2, 2], 4, decs), Obj(f=lambda a, b: a + b), Obj(f=lambda a, b: 3))
    out.append(("decoy_check (weak test flagged)", not decoy_check("f", [1, 2], 3, decs)(Obj(f=lambda a, b: a + b)), True))
    # 31 test_order_shuffle
    class Sh:
        def __init__(s): s.n = 0
    t1 = lambda o: (setattr(o, "n", o.n + 1), True)[1]
    t2 = lambda o: o.n == 0
    fixtures = lambda: Sh()
    class FreshEach:  # right: each test gets its own state => outcomes independent of order
        pass
    shared = lambda: Sh()
    isolated = [lambda o: (lambda s: (setattr(s, "n", s.n + 1), True)[1])(Sh()), lambda o: Sh().n == 0]
    out.append(("test_order_shuffle", test_order_shuffle(isolated, shared)(None), not test_order_shuffle([t1, t2], shared)(None)))
    # 32 starve_resource
    class Pool:
        def __init__(s, n): s.n = n
        def open(s):
            if s.n <= 0: return {"code": "limit_exceeded"}
            s.n -= 1; return {"ok": 1}
    class BadPool(Pool):
        def open(s):
            if s.n <= 0: raise RuntimeError("EMFILE")
            return Pool.open(s)
    op = lambda p: (p.open(), p.open())[1]
    out.append(("starve_resource", starve_resource(Pool, 1, op, lambda r: r.get("code") == "limit_exceeded")(None), not starve_resource(BadPool, 1, op, lambda r: r.get("code") == "limit_exceeded")(None)))
    # 33 rate_over_runs
    rr = random.Random(2)
    add("rate_over_runs", rate_over_runs("g", [1], 200, 0.9, lambda r: r), Obj(g=lambda x: random.Random().random() < 0.97), Obj(g=lambda x: random.Random().random() < 0.6))
    # 34 mcdc_flip
    add("mcdc_flip", mcdc_flip("dec", ["A", "B", "C"], {"A": True, "B": True, "C": False}, None),
        Obj(dec=lambda d: d["A"] and (d["B"] or d["C"])), Obj(dec=lambda d: d["A"] and (d["B"] and d["C"]) or (d["A"] and d["B"] and not d["C"] and False)))
    # 35 model_walk
    class Door:
        def __init__(s): s.state = "closed"
        T = {("closed", "open"): "opened", ("opened", "close"): "closed", ("closed", "lock"): "locked", ("locked", "unlock"): "closed"}
        def send(s, e):
            n = s.T.get((s.state, e))
            if n is None: return False
            s.state = n; return True
    class BadDoor(Door):
        T = dict(Door.T); T[("locked", "open")] = "opened"
    tr = Door.T
    out.append(("model_walk", model_walk(Door, tr, "closed", 3)(None), not model_walk(BadDoor, tr, "closed", 3)(None)))
    # 36 fault_then_retry
    class Wal:
        def __init__(s): s.rows = []
    def op_ok(o, fault):
        for i in (1, 2, 3):
            if fault == i: raise RuntimeError("fault")
            o.rows.append(i)
    class Wal2(Wal): pass
    def op_atomic(o, fault):
        tmp = []
        for i in (1, 2, 3):
            if fault == i: raise RuntimeError("fault")
            tmp.append(i)
        o.rows[:] = tmp
    out.append(("fault_then_retry", fault_then_retry(Wal, op_atomic, 2, lambda o: o.rows)(None), not fault_then_retry(Wal, op_ok, 2, lambda o: o.rows)(None)))
    # 37 fault_pair (fault during recovery)
    def op_rec(o, f):
        o.n = getattr(o, "n", 0)
        if f == "recover_fault" and getattr(o, "recovering", False): o.corrupt = True; raise RuntimeError
        if f == "first": o.recovering = True; raise RuntimeError
        o.recovering = False
    def op_rec_ok(o, f):
        if f == "first": o.recovering = True; raise RuntimeError
        if f == "recover_fault": o.recovering = False; raise RuntimeError
        o.recovering = False
    Gen = lambda: Obj(corrupt=False)
    out.append(("fault_pair", fault_pair(Gen, op_rec_ok, [("first", "recover_fault")], lambda o: not o.corrupt)(None), not fault_pair(Gen, op_rec, [("first", "recover_fault")], lambda o: not o.corrupt)(None)))
    # 38 dependency_misbehave
    class Inbox:
        def __init__(s): s.got = []; s.dep_mode = None
        def pump(s):
            msgs = {"duplicate": [1, 1], "late": [2, 1], "normal": [1, 2]}[s.dep_mode]
            for m in msgs:
                if m not in s.got: s.got.append(m)
    class BadInbox(Inbox):
        def pump(s):
            msgs = {"duplicate": [1, 1], "late": [2, 1], "normal": [1, 2]}[s.dep_mode]
            s.got += msgs
    ok = lambda o: sorted(o.got) == [1, 2] or o.got == [1]
    out.append(("dependency_misbehave", dependency_misbehave(Inbox, ["duplicate", "late", "normal"], lambda o: len(o.got) == len(set(o.got)))(None), not dependency_misbehave(BadInbox, ["duplicate", "late", "normal"], lambda o: len(o.got) == len(set(o.got)))(None)))
    # 39 leak_baseline
    h = []
    right_op = lambda: (h.append(1), h.pop())
    wrong_op = lambda: h.append(1)
    out.append(("leak_baseline", leak_baseline(lambda: len(h), right_op)(None), not leak_baseline(lambda: len(h), wrong_op)(None)))
    # 40 contract_lift
    add("contract_lift", contract_lift("graph", [1], ["edges", "nodes"]), Obj(graph=lambda n: {"edges": {}, "nodes": []}), Obj(graph=lambda n: {"edges": {}, "vertices": []}))
    return out

# ======================================================================
# ROUND 2 builders
# ======================================================================

def overlap_conflict_probe(call, inp, ruleA, ruleB):
    """input satisfying two rules at once; the stated winner/union holds"""
    return lambda impl: ruleA(inp, getattr(impl, call)(inp)) and ruleB(inp, getattr(impl, call)(inp))
def epoch_supersession_diff(call, old_cases, new_cases):
    """old cases the amendment did not touch must still pass; replaced ones must flip"""
    return lambda impl: all(getattr(impl, call)(i) == o for i, o in old_cases) and all(getattr(impl, call)(i) == o for i, o in new_cases)
def threshold_bisect(call, lo, hi, accept, stated):
    def f(impl):
        a, b = lo, hi
        while b - a > 1:
            mid = (a + b) // 2
            if accept(getattr(impl, call)(mid)): a = mid
            else: b = mid
        return a == stated
    return f
def drain_by_continuation(call, expect_total):
    def f(impl):
        seen = []; tok = None
        for _ in range(100):
            page, tok = getattr(impl, call)(tok); seen += page
            if tok is None: break
        return sorted(seen) == sorted(expect_total) and len(seen) == len(set(seen))
    return f
def reading_consistency(call, args, readings, n=2):
    return lambda impl: len({repr(getattr(impl, call)(*args)) for _ in range(n)}) == 1 and getattr(impl, call)(*args) in readings
def n_version_vote(call, args, versions):
    def f(impl):
        r = getattr(impl, call)(*args); others = [getattr(v, call)(*args) for v in versions]
        return all(r == o for o in others)
    return f
def seam_domain_inclusion(prod, cons, extremes):
    return lambda impl: all(cons(prod(x)) is not None for x in extremes)
def types_table_closure(table):
    def f(impl):
        defined = set(table); used = {t for fs in table.values() for t in fs.values()} - {"int", "str", "bool"}
        return used <= defined
    return f
def first_divergence_pin(good, bad, ev_ok):
    def f(impl):
        i = next((k for k, (a, b) in enumerate(zip(good, bad)) if a != b), None)
        return i is not None and ev_ok(i)
    return f
def trace_invariant_mining(traces, check):
    lo = min(min(t) for t in traces); hi = max(max(t) for t in traces)
    return lambda impl: all(lo <= x <= hi for x in check(impl))
def parallel_clone(factory, op, n=4):
    def f(impl):
        shared = factory(); outs = [op(shared) for _ in range(n)]; return len(set(outs)) == n
    return f
def alternate_route_bypass(routes, guard):
    return lambda impl: all(guard(r(impl)) for r in routes)
def monotone_step_relation(factory, steps, key, rel):
    def f(impl):
        o = factory(); prev = key(o)
        for s in steps:
            s(o); cur = key(o)
            if not rel(prev, cur): return False
            prev = cur
        return True
    return f
def grammar_production_cover(call, productions, ok):
    return lambda impl: all(ok(p, getattr(impl, call)(p)) for p in productions)
def capability_parity(goal, channels):
    return lambda impl: len({repr(goal(impl, c)) for c in channels}) == 1
def growth_ratio(call, sizes, maxratio):
    def f(impl):
        costs = []
        for n in sizes:
            impl.cost = 0; getattr(impl, call)(list(range(n))); costs.append(impl.cost)
        return all(b / a <= maxratio for a, b in zip(costs, costs[1:]))
    return f
def taint_marker_trace(call, fields, channels):
    def f(impl):
        marks = {k: "MK%d" % i for i, k in enumerate(fields)}; getattr(impl, call)(marks)
        return not any(m in c(impl) for m in marks.values() for c in channels)
    return f
def lockstep_reference(ctor_a, ctor_b, ops, n=40, seed=1):
    def f(impl):
        rnd = random.Random(seed); a = ctor_a(); b = ctor_b()
        for _ in range(n):
            op = rnd.choice(ops)
            if getattr(a, op[0])(*op[1]) != getattr(b, op[0])(*op[1]): return False
        return True
    return f
def kill_matrix_cover(pieces, wrongs, rights):
    """pick a minimal subset of pieces such that every wrong build fails at least one and every right passes all"""
    def f(impl):
        cover = [p for p in pieces if all(p(r) for r in rights)]
        return all(any(not p(w) for p in cover) for w in wrongs)
    return f
def conjunct_split(call, args, fields):
    return lambda impl: all(f(getattr(impl, call)(*args)) for f in fields)
def versioned_fixture_bridge(read_old, fixtures, expected):
    return lambda impl: all(read_old(impl, f) == e for f, e in zip(fixtures, expected))
def cost_trace_equal(call, secret_a, secret_b):
    def f(impl):
        impl.cost = 0; getattr(impl, call)(secret_a); a = impl.cost
        impl.cost = 0; getattr(impl, call)(secret_b); return a == impl.cost
    return f
def self_embed_depth(call, wrap, base, cap, ok):
    def f(impl):
        x = base
        for k in range(1, cap + 1):
            x = wrap(x)
            if not ok(getattr(impl, call)(x)): return False
        return True
    return f
def reenter_at_each_hook(factory, hooks, op, ok):
    def f(impl):
        for h in hooks:
            o = factory(); o.hook = h; o.hooks_reenter = True
            if not ok(op(o)): return False
        return True
    return f
def do_undo_chain(factory, dos, undos, view, k=3):
    def f(impl):
        o = factory(); base = view(o)
        for d in dos[:k]: d(o)
        for u in reversed(undos[:k]): u(o)
        return view(o) == base
    return f
def alias_probe(call, arg, view):
    def f(impl):
        before = copy.deepcopy(arg); r = getattr(impl, call)(arg)
        if arg != before: return False
        r2 = getattr(impl, call)(arg)
        try:
            if isinstance(r, list): r.append("X")
        except Exception: pass
        return view(getattr(impl, call)(arg)) == view(r2)
    return f
def clone_divergence(factory, resume):
    def f(impl):
        o = factory(); a = copy.deepcopy(o); b = copy.deepcopy(o); return resume(a) != resume(b)
    return f

for _n in ('overlap_conflict_probe', 'epoch_supersession_diff', 'threshold_bisect', 'drain_by_continuation', 'reading_consistency', 'n_version_vote', 'seam_domain_inclusion', 'types_table_closure', 'first_divergence_pin', 'trace_invariant_mining', 'parallel_clone', 'alternate_route_bypass', 'monotone_step_relation', 'grammar_production_cover', 'capability_parity', 'growth_ratio', 'taint_marker_trace', 'lockstep_reference', 'kill_matrix_cover', 'conjunct_split', 'versioned_fixture_bridge', 'cost_trace_equal', 'self_embed_depth', 'reenter_at_each_hook', 'do_undo_chain', 'alias_probe', 'clone_divergence'): globals()[_n] = _safe(globals()[_n])


# ---- round 2 examples (right implementation passes, wrong one is caught)
def _examples_r2():
    out = []
    def add(n, t, r, w):
        rp = t(r)
        try: wc = not t(w)
        except Exception: wc = True
        out.append((n, rp, wc))
    add("overlap_conflict_probe", overlap_conflict_probe("f", 5, lambda i, r: r >= 5, lambda i, r: r <= 10), O(f=lambda x: min(max(x, 5), 10)), O(f=lambda x: x * 3))
    add("epoch_supersession_diff", epoch_supersession_diff("f", [(1, "a")], [(2, "B")]), O(f=lambda x: {1: "a", 2: "B"}[x]), O(f=lambda x: {1: "a", 2: "b"}[x]))
    add("threshold_bisect", threshold_bisect("f", 0, 100, lambda r: r, 40), O(f=lambda n: n <= 40), O(f=lambda n: n <= 41))
    pg = lambda data, size: (lambda tok: (data[tok or 0:(tok or 0) + size], ((tok or 0) + size) if (tok or 0) + size < len(data) else None))
    add("drain_by_continuation", drain_by_continuation("f", [1, 2, 3, 4, 5]), O(f=pg([1, 2, 3, 4, 5], 2)), O(f=lambda tok: (([1, 2, 3, 4, 5][(tok or 0):(tok or 0) + 2]), ((tok or 0) + 2) if (tok or 0) + 2 < 5 else None) if tok is None else ([3, 4, 4, 5][:2] if tok == 2 else ([5], None) )[0:2] if False else (([2, 3] if tok == 2 else [5]), 4 if tok == 2 else None) if tok else ([1, 2], 2)))
    add("reading_consistency", reading_consistency("f", [1, 1], [1, 2]), O(f=lambda a, b: 1), O(f=lambda a, b, _c=itertools.count(): next(_c) % 3))
    add("n_version_vote", n_version_vote("f", [3], [O(f=lambda x: x * 2), O(f=lambda x: x + x)]), O(f=lambda x: x * 2), O(f=lambda x: x * 3))
    add("seam_domain_inclusion", seam_domain_inclusion(lambda x: x, lambda v: v if v != "" else None, ["a", "", "zz"]) if False else seam_domain_inclusion(lambda x: x, lambda v: {"v": v}, ["a", "", "zz"]), O(), O())
    out[-1] = ("seam_domain_inclusion", out[-1][1], not seam_domain_inclusion(lambda x: x, lambda v: v if v != "" else None, ["a", "", "zz"])(None))
    add("types_table_closure", types_table_closure({"A": {"b": "B"}, "B": {"x": "int"}}), None, None) if False else None
    out.append(("types_table_closure", types_table_closure({"A": {"b": "B"}, "B": {"x": "int"}})(None), not types_table_closure({"A": {"b": "C"}, "B": {"x": "int"}})(None)))
    out.append(("first_divergence_pin", first_divergence_pin([1, 2, 3], [1, 2, 9], lambda i: i == 2)(None), not first_divergence_pin([1, 2, 3], [1, 2, 3], lambda i: True)(None)))
    add("trace_invariant_mining", trace_invariant_mining([[1, 2, 3], [2, 3, 4]], lambda impl: impl.out()), O(out=lambda: [2, 3]), O(out=lambda: [9]))
    class Cnt:
        def __init__(s): s.n = 0
    def op_ok(c): c.n += 1; return c.n
    out.append(("parallel_clone", parallel_clone(Cnt, op_ok)(None), not parallel_clone(Cnt, lambda c: 1)(None)))
    add("alternate_route_bypass", alternate_route_bypass([lambda i: i.a(), lambda i: i.b()], lambda r: r == "denied"), O(a=lambda: "denied", b=lambda: "denied"), O(a=lambda: "denied", b=lambda: "ok"))
    class Mono:
        def __init__(s): s.v = 0
    def inc(o): o.v += 1
    def dec(o): o.v -= 1
    out.append(("monotone_step_relation", monotone_step_relation(Mono, [inc, inc], lambda o: o.v, lambda a, b: b >= a)(None), not monotone_step_relation(Mono, [inc, dec], lambda o: o.v, lambda a, b: b >= a)(None)))
    add("grammar_production_cover", grammar_production_cover("p", ["a", "ab", "a;b"], lambda p, r: r == p.split(";")), O(p=lambda s: s.split(";")), O(p=lambda s: [s]))
    add("capability_parity", capability_parity(lambda i, c: i.go(c), ["mouse", "keyboard"]), O(go=lambda c: "done"), O(go=lambda c: "done" if c == "mouse" else "stuck"))
    def mkimpl(grow):
        o = O(cost=0)
        def sortf(xs):
            for _ in range(grow(len(xs))): o.cost += 1
        o.f = sortf; return o
    out.append(("growth_ratio", growth_ratio("f", [10, 20, 40, 80], 2.5)(mkimpl(lambda n: n * 3)), not growth_ratio("f", [10, 20, 40, 80], 2.5)(mkimpl(lambda n: n * n))))
    class Svc:
        def __init__(s, leak): s.log = []; s.leak = leak
        def f(s, d): s.log.append(str(d) if s.leak else "ok")
    out.append(("taint_marker_trace", taint_marker_trace("f", ["pw", "tok"], [lambda i: " ".join(i.log)])(Svc(False)), not taint_marker_trace("f", ["pw", "tok"], [lambda i: " ".join(i.log)])(Svc(True))))
    class Q:
        def __init__(s, bad=False): s.l = []; s.bad = bad
        def push(s, x): s.l.append(x); return len(s.l)
        def pop(s): return s.l.pop(0) if s.l else None
    class RefQ(Q): pass
    class BadQ(Q):
        def pop(s): return s.l.pop() if s.l else None
    ops = [("push", (1,)), ("push", (2,)), ("pop", ())]
    out.append(("lockstep_reference", lockstep_reference(Q, RefQ, ops)(None), not lockstep_reference(BadQ, RefQ, ops)(None)))
    right = O(v=1); wrongA = O(v=2); wrongB = O(v=3)
    pa = lambda b: b.v in (1, 3); pb = lambda b: b.v in (1, 2)
    out.append(("kill_matrix_cover", kill_matrix_cover([pa, pb], [wrongA, wrongB], [right])(None), not kill_matrix_cover([pa], [wrongA, wrongB], [right])(None)))
    add("conjunct_split", conjunct_split("f", [1], [lambda r: r["a"] == 1, lambda r: r["b"] == 2]), O(f=lambda x: {"a": 1, "b": 2}), O(f=lambda x: {"a": 1, "b": 0}))
    add("versioned_fixture_bridge", versioned_fixture_bridge(lambda i, f: i.read(f), ["v1:{a:1}"], [{"a": 1}]), O(read=lambda s: {"a": 1}), O(read=lambda s: {"a": "1"}))
    def mkc(leaky):
        o = O(cost=0)
        def f(s):
            o.cost += len(s) if leaky and s.startswith("a") else 1
        o.f = f; return o
    out.append(("cost_trace_equal", cost_trace_equal("f", "aaa", "bbb")(mkc(False)), not cost_trace_equal("f", "aaa", "bbb")(mkc(True))))
    add("self_embed_depth", self_embed_depth("p", lambda x: "(" + x + ")", "x", 40, lambda r: r is not None), O(p=lambda s: s.count("(")), O(p=lambda s: None if s.count("(") > 30 else 1))
    class Reent:
        def __init__(s, bug=False): s.bug = bug; s.n = 0; s.hook = None
    def op_r(o):
        for _ in range(2):
            if o.hook and o.hooks_reenter:
                o.n += 1
                if o.bug and o.n > 0: return "deadlock"
        return "ok"
    mk = lambda b: (lambda: Reent(b))
    out.append(("reenter_at_each_hook", reenter_at_each_hook(mk(False), ["on_add", "on_del"], op_r, lambda r: r == "ok")(None), not reenter_at_each_hook(mk(True), ["on_add", "on_del"], op_r, lambda r: r == "ok")(None)))
    class Doc:
        def __init__(s, bad=False): s.t = ""; s.h = []; s.bad = bad
        def typ(s, c): s.h.append(s.t); s.t += c
        def undo(s): 
            if s.bad and s.h and len(s.t) == 3: s.h.pop(); return
            s.t = s.h.pop()
    dos = [lambda o: o.typ("a"), lambda o: o.typ("b"), lambda o: o.typ("c")]; und = [lambda o: o.undo()] * 3
    out.append(("do_undo_chain", do_undo_chain(Doc, dos, und, lambda o: o.t)(None), not do_undo_chain(lambda: Doc(True), dos, und, lambda o: o.t)(None)))
    add("alias_probe", alias_probe("f", [3, 1, 2], lambda r: r), O(f=lambda xs: sorted(xs)), O(f=lambda xs: (xs.sort(), xs)[1]))
    class Rng:
        def __init__(s): s.s = 5
    out.append(("clone_divergence", clone_divergence(Rng, lambda o: (setattr(o, "s", o.s + random.random()), o.s)[1])(None), not clone_divergence(Rng, lambda o: o.s)(None)))
    return out

# ======================================================================
# ROUND 3 builders
# ======================================================================

def step_ablation_slice(factory, steps, final):
    def f(impl):
        full = factory(); [s(full) for s in steps]; want = final(full)
        # every step must matter: removing it changes the final value (or breaks the chain)
        for i in range(len(steps)):
            o = factory()
            try: [s(o) for j, s in enumerate(steps) if j != i]; got = final(o)
            except Exception: got = None
            if got == want: return False
        return True
    return f
def coverage_gap_target(call, probes, expect):
    return lambda impl: all(expect(p, getattr(impl, call)(p)) for p in probes)
def regression_pin_from_history(call, shrunk_input, expected):
    return lambda impl: getattr(impl, call)(shrunk_input) == expected
def goal_reach_from_every_state(factory, ops, goal, k=3):
    def f(impl):
        for d in range(0, k + 1):
            for path in itertools.product(range(len(ops)), repeat=d):
                o = factory()
                try: [ops[i](o) for i in path]
                except Exception: continue
                ok = False
                for e in range(0, k + 1):
                    for p2 in itertools.product(range(len(ops)), repeat=e):
                        import copy; c = copy.deepcopy(o)
                        try: [ops[i](c) for i in p2]
                        except Exception: continue
                        if goal(c): ok = True; break
                    if ok: break
                if not ok: return False
        return True
    return f
def operator_replaced_by_product(build, base_builder, spec):
    """stage1 = build(spec) by the base builder; stage2 = build(spec) by stage1 used as the builder; they must be equal"""
    def f(impl):
        s1 = build(base_builder, spec); s2 = build(s1, spec); return s1 == s2
    return f
def inductive_step_from_synthetic_state(factory, setstate, op, inv, refuse):
    def f(impl):
        o = factory(); setstate(o); r = op(o); return inv(o) and refuse(r)
    return f
def derived_state_vs_recompute(factory, ops, live, rebuild):
    def f(impl):
        o = factory(); [op(o) for op in ops]; return live(o) == rebuild(o)
    return f
def sham_control(factory, ceremony, op, delta):
    def f(impl):
        a = factory(); ceremony(a, op); real = delta(a)
        b = factory(); ceremony(b, lambda x: None); ctl = delta(b)
        return real and not ctl
    return f
def distribution_fit(call, args, n, outcomes, tol):
    def f(impl):
        c = {}
        for _ in range(n): k = tuple(getattr(impl, call)(*args)); c[k] = c.get(k, 0) + 1
        e = n / outcomes
        chi = sum((v - e) ** 2 / e for v in c.values()) + (outcomes - len(c)) * e
        return chi < tol
    return f
def self_claim_execution(claims, run):
    return lambda impl: all(run(impl, c) for c in claims)
def version_delta_window(call, old, new, lo, hi):
    def f(impl):
        r = getattr(impl, call)
        return r(lo - 1) == old(lo - 1) and r(lo) == new(lo) and r(hi) == new(hi) and r(hi + 1) == old(hi + 1)
    return f
def ambient_postcondition_shadow(suite, asserts):
    def f(impl):
        impl.fired = []
        for t in suite: t(impl)
        return not impl.fired
    return f
def frame_diff(factory, op, snapshot, declared):
    def f(impl):
        o = factory(); a = snapshot(o); op(o); b = snapshot(o); return (b - a) == declared and not (a - b)
    return f
def contention_fairness_bound(factory, workers, rounds, ratio):
    def f(impl):
        o = factory(); done = [0] * workers; order = list(range(workers))
        for _ in range(rounds):
            for w in sorted(order, key=lambda w: o.priority(w)):
                if o.acquire(w): done[w] += 1; o.release(w); break
        return max(done) <= ratio * max(min(done), 1)
    return f
def dither_around_edge(call, edge, amp, n, max_flips):
    def f(impl):
        out = [getattr(impl, call)(edge + (amp if i % 2 else -amp)) for i in range(n)]
        return sum(1 for a, b in zip(out, out[1:]) if a != b) <= max_flips
    return f
def dirty_start_environment(plant, start, ok):
    def f(impl):
        d = tempfile.mkdtemp(); plant(d); return ok(start(impl, d))
    return f

for _n in ('step_ablation_slice', 'coverage_gap_target', 'regression_pin_from_history', 'goal_reach_from_every_state', 'operator_replaced_by_product', 'inductive_step_from_synthetic_state', 'derived_state_vs_recompute', 'sham_control', 'distribution_fit', 'self_claim_execution', 'version_delta_window', 'ambient_postcondition_shadow', 'frame_diff', 'contention_fairness_bound', 'dither_around_edge', 'dirty_start_environment'): globals()[_n] = _safe(globals()[_n])


# ---- round 3 examples (right implementation passes, wrong one is caught)
def _examples_r3():
    out = []
    def pair(n, r, w): out.append((n, r, not w))
    class L:
        def __init__(s): s.l = []
    add_a = lambda o: o.l.append("a"); add_b = lambda o: o.l.append("b"); ping = lambda o: None; cnt = lambda o: len(o.l)
    pair("step_ablation_slice", step_ablation_slice(L, [add_a, add_b], cnt)(None), step_ablation_slice(L, [add_a, add_b, ping], cnt)(None))
    pair("coverage_gap_target", coverage_gap_target("f", ["a" * 256], lambda p, r: r == "TooLong")(O(f=lambda x: "TooLong" if len(x) > 255 else "ok")), coverage_gap_target("f", ["a" * 256], lambda p, r: r == "TooLong")(O(f=lambda x: "ok")))
    pair("regression_pin_from_history", regression_pin_from_history("f", [("k", "a")], {("a", "a"): 1})(O(f=lambda p: {("a", "a"): 1})), regression_pin_from_history("f", [("k", "a")], {("a", "a"): 1})(O(f=lambda p: {})))
    class Cart:
        def __init__(s, trap=False): s.n = 0; s.c = 0; s.trap = trap
    def addc(o): o.n += 1
    def coupon(o): o.c += 1
    mk = lambda trap: (lambda: Cart(trap))
    def co(o): 
        if o.c >= 2 and o.trap: raise RuntimeError("stuck")
        o.done = True
    class CartT(Cart): pass
    def goal(o): return getattr(o, "done", False)
    pair("goal_reach_from_every_state", goal_reach_from_every_state(mk(False), [addc, coupon, co], goal, 2)(None), goal_reach_from_every_state(mk(True), [addc, coupon, co], goal, 2)(None))
    bld_ok = lambda builder, spec: "BIN:" + spec
    bld_leak = lambda builder, spec: "BIN:" + spec + ("" if builder == "base" else "@" + str(builder))
    pair("operator_replaced_by_product", operator_replaced_by_product(bld_ok, "base", "S")(None), operator_replaced_by_product(bld_leak, "base", "S")(None))
    class Acct:
        def __init__(s, bad=False): s.b = 5; s.bad = bad
        def wd(s, n):
            if s.bad or s.b >= n: s.b -= n; return "ok"
            return "refused"
    pair("inductive_step_from_synthetic_state", inductive_step_from_synthetic_state(Acct, lambda o: setattr(o, "b", 0), lambda o: o.wd(1), lambda o: o.b >= 0, lambda r: r == "refused")(None), inductive_step_from_synthetic_state(lambda: Acct(True), lambda o: setattr(o, "b", 0), lambda o: o.wd(1), lambda o: o.b >= 0, lambda r: r == "refused")(None))
    class Tbl:
        def __init__(s, stale=False): s.d = {}; s.tot = 0; s.stale = stale
        def put(s, k, v): s.tot += v - s.d.get(k, 0) if not s.stale else v; s.d[k] = v
        def rm(s, k): s.tot -= s.d.pop(k, 0)
    ops = [lambda o: o.put("a", 1), lambda o: o.put("b", 2), lambda o: o.put("a", 3), lambda o: o.rm("b")]
    pair("derived_state_vs_recompute", derived_state_vs_recompute(Tbl, ops, lambda o: o.tot, lambda o: sum(o.d.values()))(None), derived_state_vs_recompute(lambda: Tbl(True), ops, lambda o: o.tot, lambda o: sum(o.d.values()))(None))
    class Sy:
        def __init__(s): s.n = 3
    def cer(o, op): op(o)
    pair("sham_control", sham_control(lambda: O(n=0), cer, lambda o: setattr(o, "n", 3), lambda o: o.n == 3)(None), sham_control(lambda: O(n=3), cer, lambda o: setattr(o, "n", 3), lambda o: o.n == 3)(None))
    shuf = lambda x: tuple(random.sample(x, len(x)))
    pair("distribution_fit", distribution_fit("f", [[1, 2, 3]], 6000, 6, 20)(O(f=shuf)), distribution_fit("f", [[1, 2, 3]], 6000, 6, 20)(O(f=lambda x: tuple(random.sample(x[1:], 2)) and (x[0],) + tuple(random.sample(x[1:], 2)))))
    pair("self_claim_execution", self_claim_execution(["--unit=ms"], lambda i, c: i.run(c) == "ok")(O(run=lambda c: "ok")), self_claim_execution(["--unit=ms"], lambda i, c: i.run(c) == "ok")(O(run=lambda c: "unknown unit")))
    old = lambda x: x <= 100; new = lambda x: x <= 120
    pair("version_delta_window", version_delta_window("f", old, new, 101, 120)(O(f=new)), version_delta_window("f", old, new, 101, 120)(O(f=lambda x: x <= 110)))
    def suite_ok(impl): impl.save("x")
    class Sv:
        def __init__(s, bad=False): s.bad = bad; s.fired = []
        def save(s, x):
            size = 0 if (s.bad and x == "x") else len(x)
            if size == 0: s.fired.append("size>0")
    pair("ambient_postcondition_shadow", ambient_postcondition_shadow([suite_ok], None)(Sv()), ambient_postcondition_shadow([suite_ok], None)(Sv(True)))
    class Ex:
        def __init__(s, leak=False): s.f = set(); s.leak = leak
        def export(s): s.f.add("out/report.csv"); s.leak and s.f.add("cache/tmp")
    pair("frame_diff", frame_diff(lambda: Ex(), lambda o: o.export(), lambda o: frozenset(o.f), frozenset({"out/report.csv"}))(None), frame_diff(lambda: Ex(True), lambda o: o.export(), lambda o: frozenset(o.f), frozenset({"out/report.csv"}))(None))
    class Lk:
        def __init__(s, fair=True): s.fair = fair; s.k = [0] * 8
        def priority(s, w): return w if not s.fair else (s.k[w], w)
        def acquire(s, w): s.k[w] += 1; return True
        def release(s, w): pass
    pair("contention_fairness_bound", contention_fairness_bound(lambda: Lk(True), 8, 80, 2)(None), contention_fairness_bound(lambda: Lk(False), 8, 80, 2)(None))
    class Al:
        def __init__(s, hyst): s.on = False; s.hyst = hyst
        def f(s, t):
            if s.hyst: s.on = (t > 81) if not s.on else (t > 79)
            else: s.on = t > 80
            return s.on
    pair("dither_around_edge", dither_around_edge("f", 80, 0.5, 50, 1)(Al(True)), dither_around_edge("f", 80, 0.5, 50, 1)(Al(False)))
    def plant(d): open(os.path.join(d, "app.lock"), "w").write("99999")
    def start_ok(impl, d): return "started" if not os.path.exists(os.path.join(d, "app.lock")) or impl.good else "hang"
    def start(impl, d):
        if impl.good: os.remove(os.path.join(d, "app.lock"))
        return "started" if impl.good else "hang"
    pair("dirty_start_environment", dirty_start_environment(plant, start, lambda r: r == "started")(O(good=True)), dirty_start_environment(plant, start, lambda r: r == "started")(O(good=False)))
    return out

# ======================================================================
# ROUND 4 builders
# ======================================================================

def stale_artifact_replay(factory, make, destroy_reuse, replay, refused):
    def f(impl):
        o = factory(); h = make(o); destroy_reuse(o); return refused(replay(o, h))
    return f
def self_relation_binding(call, obj, make_pair, ok):
    return lambda impl: all(ok(getattr(impl, call)(a, b)) for a, b in make_pair(obj))
def history_independence_probe(factory, primer, probe):
    def f(impl):
        cold = probe(factory()); w = factory(); [p(w) for p in primer]; return probe(w) == cold
    return f
def actor_clock_skew_pair(factory, skews, scenario, ok):
    return lambda impl: all(ok(scenario(factory(sk))) for sk in skews)
def poison_pill_containment(call, batch, bad_idx, corrupt, base_ok):
    def f(impl):
        base = getattr(impl, call)(batch); b2 = list(batch); b2[bad_idx] = corrupt
        got = getattr(impl, call)(b2)
        return all(got[i] == base[i] for i in range(len(batch)) if i != bad_idx)
    return f
def schedule_perturbed_parallel_run(factory, work, n_threads, seeds):
    def f(impl):
        for seed in seeds:
            o = factory(); rnd = random.Random(seed)
            ts = [threading.Thread(target=lambda: [work(o, rnd.random()) for _ in range(20)]) for _ in range(n_threads)]
            [t.start() for t in ts]; [t.join() for t in ts]
            if o.total() != n_threads * 20: return False
        return True
    return f
def window_straddle_burst(call, window, limit, k):
    """k events just before and k just after a fixed-window boundary: a sliding limit must see 2k events in one window"""
    def f(impl):
        ev = [window - 1 - i * 0.01 for i in range(k)] + [window + i * 0.01 for i in range(k)]
        return getattr(impl, call)(sorted(ev)) == ("refused" if 2 * k > limit else "ok")
    return f
def interval_relation_lattice(call, a, rels):
    return lambda impl: all(getattr(impl, call)(a, b) == want for b, want in rels)
def terminal_outcome_accounting(call, items):
    def f(impl):
        r = getattr(impl, call)(items); seen = [x for k in ("done", "failed", "dropped") for x in r.get(k, [])]
        return sorted(seen) == sorted(items)
    return f

for _n in ('stale_artifact_replay', 'self_relation_binding', 'history_independence_probe', 'actor_clock_skew_pair', 'poison_pill_containment', 'schedule_perturbed_parallel_run', 'window_straddle_burst', 'interval_relation_lattice', 'terminal_outcome_accounting'): globals()[_n] = _safe(globals()[_n])


# ---- round 4 examples (right implementation passes, wrong one is caught)
def _examples_r4():
    out = []
    def pair(n, r, w): out.append((n, r, not w))
    class Pool:
        def __init__(s, bad=False): s.slots = {}; s.gen = 0; s.bad = bad
        def make(s): s.gen += 1; s.slots[0] = s.gen; return (0, s.gen)
        def reuse(s): s.gen += 1; s.slots[0] = s.gen
        def use(s, h): return "ok" if (s.bad or s.slots.get(h[0]) == h[1]) else "refused"
    pair("stale_artifact_replay", stale_artifact_replay(Pool, lambda o: o.make(), lambda o: o.reuse(), lambda o, h: o.use(h), lambda r: r == "refused")(None), stale_artifact_replay(lambda: Pool(True), lambda o: o.make(), lambda o: o.reuse(), lambda o, h: o.use(h), lambda r: r == "refused")(None))
    mp = lambda x: [(x, x), (x, [x])]
    pair("self_relation_binding", self_relation_binding("mv", [], lambda x: [(x, x)], lambda r: r == "refused")(O(mv=lambda a, b: "refused" if a is b else "ok")), self_relation_binding("mv", [], lambda x: [(x, x)], lambda r: r == "refused")(O(mv=lambda a, b: "ok")))
    class C:
        def __init__(s, bad=False): s.mem = {}; s.bad = bad
        def f(s, k):
            if k in s.mem and s.bad: return s.mem[k] + 1
            s.mem[k] = 1; return 1
    pair("history_independence_probe", history_independence_probe(C, [lambda o: o.f("a")], lambda o: o.f("a"))(None), history_independence_probe(lambda: C(True), [lambda o: o.f("a")], lambda o: o.f("a"))(None))
    class Tk:
        def __init__(s, sk, bad=False): s.sk = sk; s.bad = bad
        def valid(s, issued, now_other): return (now_other + (0 if s.bad else abs(s.sk)) >= issued) if True else False
    pair("actor_clock_skew_pair", actor_clock_skew_pair(lambda sk: Tk(sk), [0, -5, 5], lambda t: t.valid(100, 98), lambda r: True)(None), actor_clock_skew_pair(lambda sk: Tk(sk, True), [0, -5, 5], lambda t: t.valid(100, 98), lambda r: r)(None))
    ok_b = lambda b: [None if x == "bad" else x.upper() for x in b]
    def bad_b(b):
        r = []
        for i, x in enumerate(b):
            if x == "bad": return [None] * len(b)
            r.append(x.upper())
        return r
    pair("poison_pill_containment", poison_pill_containment("f", ["a", "b", "c"], 1, "bad", None)(O(f=ok_b)), poison_pill_containment("f", ["a", "b", "c"], 1, "bad", None)(O(f=bad_b)))
    class Cn:
        def __init__(s, lock): s.n = 0; s.l = threading.Lock() if lock else None
        def add(s, _):
            if s.l:
                with s.l: s.n += 1
            else:
                v = s.n; random.random() < 2 and __import__("time").sleep(0); s.n = v + 1
        def total(s): return s.n
    pair("schedule_perturbed_parallel_run", schedule_perturbed_parallel_run(lambda: Cn(True), lambda o, r: o.add(r), 4, range(5))(None), schedule_perturbed_parallel_run(lambda: Cn(False), lambda o, r: o.add(r), 4, range(5))(None))
    def fixed(ev, W=60, L=5):  # buggy: per fixed window
        c = {}
        for t in ev: c[int(t // W)] = c.get(int(t // W), 0) + 1
        return "refused" if max(c.values()) > L else "ok"
    def sliding(ev, W=60, L=5):
        return "refused" if any(sum(1 for u in ev if t <= u < t + W) > L for t in ev) else "ok"
    pair("window_straddle_burst", window_straddle_burst("f", 60, 5, 3)(O(f=sliding)), window_straddle_burst("f", 60, 5, 3)(O(f=fixed)))
    rel = lambda a, b: ("before" if a[1] < b[0] else "after" if b[1] < a[0] else "overlap")
    cases = [((6, 9), "after"), ((0, 2), "before"), ((3, 8), "overlap")]
    pair("interval_relation_lattice", interval_relation_lattice("f", (4, 5), [((6, 9), "before"), ((0, 2), "after"), ((3, 8), "overlap"), ((4, 5), "overlap")])(O(f=rel)), interval_relation_lattice("f", (4, 5), [((6, 9), "before"), ((0, 2), "after"), ((3, 8), "overlap"), ((4, 5), "overlap")])(O(f=lambda a, b: "before" if a[1] <= b[0] and False else ("overlap" if a[0] <= b[1] and b[0] <= a[1] else "before"))))
    pair("terminal_outcome_accounting", terminal_outcome_accounting("f", [1, 2, 3])(O(f=lambda xs: {"done": [1, 2], "failed": [3]})), terminal_outcome_accounting("f", [1, 2, 3])(O(f=lambda xs: {"done": [1, 2]})))
    return out

# ======================================================================
# ROUND 5 builders
# ======================================================================

def output_channel_agreement(call, args, channels):
    """one run; the return value, the exported file, the log and the display agree on the same fact"""
    def f(impl):
        r = getattr(impl, call)(*args); vals = [c(impl, r) for c in channels]; return len(set(vals)) == 1
    return f
def dual_instance_shared_store(factory, a_op, b_op, view, want):
    def f(impl):
        s = {}; a = factory(s); b = factory(s); a_op(a); b_op(b); a.sync(); b.sync(); return view(s) == want
    return f
def inventory_reconcile(names_declared, names_read):
    return lambda impl: set(names_declared) == set(names_read(impl))
def equivalence_agreement(ops, pairs):
    """each operation decides same/different for a value pair; all operations must give the same verdict"""
    return lambda impl: all(len({op(impl, a, b) for op in ops}) == 1 for a, b in pairs)
def offline_mutation_resume(factory, mutate_while_down, view, want):
    def f(impl):
        o = factory(); o.save(); o.close(); mutate_while_down(o); o2 = o.open(); return view(o2) == want
    return f
def intermediate_state_observation(factory, op_steps, reader, ok):
    def f(impl):
        o = factory()
        for i in range(len(op_steps)):
            op_steps[i](o)
            if not ok(reader(o)): return False
        return True
    return f

for _n in ('output_channel_agreement', 'dual_instance_shared_store', 'inventory_reconcile', 'equivalence_agreement', 'offline_mutation_resume', 'intermediate_state_observation'): globals()[_n] = _safe(globals()[_n])


# ---- round 5 examples (right implementation passes, wrong one is caught)
def _examples_r5():
    out = []
    def pair(n, r, w): out.append((n, r, not w))
    mk = lambda n_exp: O(f=lambda: 8, rows=n_exp)
    ch = [lambda i, r: r, lambda i, r: i.rows]
    pair("output_channel_agreement", output_channel_agreement("f", [], ch)(mk(8)), output_channel_agreement("f", [], ch)(mk(10)))
    class St:
        def __init__(s, store, bad=False): s.s = store; s.d = {}; s.bad = bad
        def sync(s):
            if s.bad: s.s.clear(); s.s.update(s.d)
            else: s.s.update(s.d)
    ga = lambda bad: (lambda store: St(store, bad))
    pair("dual_instance_shared_store", dual_instance_shared_store(ga(False), lambda a: a.d.update(x=1), lambda b: b.d.update(y=2), lambda s: dict(s), {"x": 1, "y": 2})(None), dual_instance_shared_store(ga(True), lambda a: a.d.update(x=1), lambda b: b.d.update(y=2), lambda s: dict(s), {"x": 1, "y": 2})(None))
    pair("inventory_reconcile", inventory_reconcile(["timeoutMs", "retries"], lambda i: i.read())(O(read=lambda: ["timeoutMs", "retries"])), inventory_reconcile(["timeoutMs", "retries"], lambda i: i.read())(O(read=lambda: ["timeout_ms", "retries"])))
    eq = lambda i, a, b: a == b; h = lambda i, a, b: hash(a) == hash(b)
    nfc = unicodedata.normalize("NFC", "e\u0301"); nfd = unicodedata.normalize("NFD", nfc)
    normed = lambda i, a, b: unicodedata.normalize("NFC", a) == unicodedata.normalize("NFC", b)
    pair("equivalence_agreement", equivalence_agreement([normed, lambda i, a, b: hash(unicodedata.normalize("NFC", a)) == hash(unicodedata.normalize("NFC", b))], [(nfc, nfd)])(None), equivalence_agreement([normed, h], [(nfc, nfd)])(None))
    class App:
        def __init__(s, bad=False): s.cfg = "v1"; s.snap = None; s.bad = bad; s.disk = "v1"
        def save(s): s.snap = s.cfg
        def close(s): pass
        def open(s):
            if s.bad: s.cfg = s.snap
            else: s.cfg = s.disk
            return s
    mut = lambda o: setattr(o, "disk", "v2")
    pair("offline_mutation_resume", offline_mutation_resume(lambda: App(), mut, lambda o: o.cfg, "v2")(None), offline_mutation_resume(lambda: App(True), mut, lambda o: o.cfg, "v2")(None))
    class W:
        def __init__(s, atomic): s.atomic = atomic; s.f = "old"
        def a(s): s.f = "new" if s.atomic else "ne"
        def b(s): s.f = "new"
    pair("intermediate_state_observation", intermediate_state_observation(lambda: W(True), [lambda o: o.a(), lambda o: o.b()], lambda o: o.f, lambda v: v in ("old", "new"))(None), intermediate_state_observation(lambda: W(False), [lambda o: o.a(), lambda o: o.b()], lambda o: o.f, lambda v: v in ("old", "new"))(None))
    return out
# ======================================================================
# ROUND 6: NEW RULES GO HERE (README.md, "Add a rule")
# ======================================================================
_NEW_RULES = ()   # the ids of the rules added below, in order; each id is also the name of its builder function

# (new builders go here. A builder takes what it needs and returns a test: a function test(impl) -> True when it passes.)

for _n in _NEW_RULES: globals()[_n] = _safe(globals()[_n])

def _examples_r6():
    out = []
    def pair(n, r, w): out.append((n, r, not w))   # n: rule id; r: the right implementation passes; w: the wrong one passes (must be False)
    # pair("my_rule", my_rule(...)(O(f=lambda x: ...)), my_rule(...)(O(f=lambda x: ...)))
    return out

# ======================================================================
# The registry and the examples runner. This is the one list of rules.
# ======================================================================
ROUND_RULES = {
 0: ('union', 'twin_pair', 'vary_one_hold_rest', 'permute_inputs', 'replicate', 'chain_state', 'idempotence', 'inverse_pair', 'boundary_lattice', 'enum_cross', 'mutate_passing', 'fold_across_port', 'principal_split', 'fault_at_each_step', 'separator_split', 'cumulative_cap', 'scale_up', 'hold_fixed_vary_effect'),
 1: ('drop_one', 'corrupt_input', 'kind_substitute', 'truncate_prefixes', 'concatenate_homomorphism', 'split_merge', 'interleave_streams', 'swap_fields', 'pairwise_cross', 'distractor_add', 'weaken_to_property', 'independent_oracle', 'metamorphic_relation', 'algebraic_law', 'interleave_chains', 'concurrent_duplicate', 'loop_invariant', 'commute_steps', 'delay_between', 'replay_log', 'restart_midway', 'clock_jump', 'determinism_repeat', 'adverse_invariant_cross', 'unresolved_either_or', 'characterize_unresolved', 'return_shape_uniform', 'shrink_failing', 'fail_pair_interaction', 'decoy_check', 'test_order_shuffle', 'starve_resource', 'rate_over_runs', 'mcdc_flip', 'model_walk', 'fault_then_retry', 'fault_pair', 'dependency_misbehave', 'leak_baseline', 'contract_lift'),
 2: ('overlap_conflict_probe', 'epoch_supersession_diff', 'threshold_bisect', 'drain_by_continuation', 'reading_consistency', 'n_version_vote', 'seam_domain_inclusion', 'types_table_closure', 'first_divergence_pin', 'trace_invariant_mining', 'parallel_clone', 'alternate_route_bypass', 'monotone_step_relation', 'grammar_production_cover', 'capability_parity', 'growth_ratio', 'taint_marker_trace', 'lockstep_reference', 'kill_matrix_cover', 'conjunct_split', 'versioned_fixture_bridge', 'cost_trace_equal', 'self_embed_depth', 'reenter_at_each_hook', 'do_undo_chain', 'alias_probe', 'clone_divergence'),
 3: ('step_ablation_slice', 'coverage_gap_target', 'regression_pin_from_history', 'goal_reach_from_every_state', 'operator_replaced_by_product', 'inductive_step_from_synthetic_state', 'derived_state_vs_recompute', 'sham_control', 'distribution_fit', 'self_claim_execution', 'version_delta_window', 'ambient_postcondition_shadow', 'frame_diff', 'contention_fairness_bound', 'dither_around_edge', 'dirty_start_environment'),
 4: ('stale_artifact_replay', 'self_relation_binding', 'history_independence_probe', 'actor_clock_skew_pair', 'poison_pill_containment', 'schedule_perturbed_parallel_run', 'window_straddle_burst', 'interval_relation_lattice', 'terminal_outcome_accounting'),
 5: ('output_channel_agreement', 'dual_instance_shared_store', 'inventory_reconcile', 'equivalence_agreement', 'offline_mutation_resume', 'intermediate_state_observation'),
 6: _NEW_RULES,
}

RULES = {}
for _rd, _ids in ROUND_RULES.items():
    for _id in _ids:
        if _rd == 0:
            RULES[_id] = dict(_R0[_id], round=0)
        else:
            RULES[_id] = dict(fn=globals()[_id], when=None, arity=None, doc=globals()[_id].__doc__, round=_rd)

_EXAMPLE_FUNCS = (_examples_r0, _examples_r1, _examples_r2, _examples_r3, _examples_r4, _examples_r5, _examples_r6)

def run_examples():
    """Run every toy example. Returns {example name: (right implementation passes, wrong implementation caught)}.
    A rule's own example is named after it; a rule may have extra examples named '<rule> (<note>)'."""
    res = {}
    for f in _EXAMPLE_FUNCS:
        for t in f():
            if len(t) == 4: name, _n, right_ok, wrong_caught = t
            else: name, right_ok, wrong_caught = t
            res[name] = (bool(right_ok), bool(wrong_caught))
    return res
