#!/usr/bin/env python3
"""One command for the whole test grammar:   python3 test-grammar/check.py

It rebuilds the cells from the axes, rebuilds the forms and the rule registry, runs every toy example, and compares all
of it with the committed ledger (data/expected.json and data/cells.json). It prints one summary line and exits 0 only when
everything agrees. Deleting a rule, a cell or a form (or adding one without updating the ledger) turns it red.

   python3 test-grammar/check.py              check everything
   python3 test-grammar/check.py --accept     after a deliberate change: rewrite the ledger from the current state
                                              (refuses while any problem other than "ledger differs" remains)
   python3 test-grammar/check.py --selftest   prove the check can fail: break throwaway copies in six ways, expect red each time

Standard library only. Python 3.8 or newer.
"""
import importlib, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
REQUIRED = ["axes.py", "cells.py", "formmap.py", "templates.py", "rules.py", "README.md", "REMAINING.md",
            "data/forms.json", "data/applicability.json", "data/depth_counts.json", "data/tombstones.json",
            "data/refused-merges.json", "data/expected.json", "data/cells.json"]


def load_json(name):
    with open(os.path.join(DATA, name)) as f:
        return json.load(f)


def run(root, accept=False):
    """Return (problems, summary, ledger_problems). `root` is the folder holding the grammar."""
    global HERE, DATA
    HERE, DATA = root, os.path.join(root, "data")
    problems, ledger = [], []
    for r in REQUIRED:
        if not os.path.exists(os.path.join(root, r)):
            problems.append("missing file: " + r)
    if problems:
        return problems, "cannot check: files missing", ledger
    for m in ("axes", "cells", "formmap", "templates", "rules"):
        sys.modules.pop(m, None)
    sys.path.insert(0, root)
    try:
        axes, cells, formmap, templates, rules = [importlib.import_module(m) for m in ("axes", "cells", "formmap", "templates", "rules")]
    except Exception as e:  # a deleted builder or a syntax slip shows up here
        sys.path.pop(0)
        return ["a module does not load: %s: %s" % (type(e).__name__, e)], "cannot check: a module does not load", ledger
    sys.path.pop(0)
    exp = load_json("expected.json")

    # ---- cells
    C = cells.build()
    n_cells = len(C)
    n_imp = sum(1 for v in C.values() if v["status"] == "impossible")
    n_form = sum(1 for v in C.values() if v["status"] == "form")
    if n_cells != len(axes.OBS) * len(axes.BRK):
        problems.append("cell table is not observables x breaks")
    for k, v in C.items():
        if v["status"] == "impossible" and not v.get("why"):
            problems.append("impossible cell without a reason: " + k)
        if v["status"] == "form" and not (v["existing"] or v["generic"] in ["G2.%s" % b for b in templates.T]):
            problems.append("empty cell (no form): " + k)
        if v["status"] == "form" and not v["rubric"]:
            problems.append("cell with no rubric field: " + k)
    for key, want in (("cells", n_cells), ("impossible", n_imp), ("forms", n_form)):
        if exp[key] != want:
            ledger.append("%s: ledger says %d, built %d" % (key, exp[key], want))
    if load_json("cells.json") != C:
        ledger.append("data/cells.json differs from the cells built from axes.py")

    # ---- forms
    tomb = load_json("tombstones.json")
    removed = {t["removed"] for t in tomb["forms"]}
    forms = {x["id"]: x for x in load_json("forms.json")}
    for t in removed & set(forms):
        problems.append("form is in forms.json but has a tombstone: " + t)
    for t in tomb["forms"]:
        if t["into"] not in forms:
            problems.append("tombstone points at a form that does not exist: " + t["into"])
        if t["removed"] in formmap.M:
            problems.append("tombstoned form still mapped to cells: " + t["removed"])
    for f in forms:
        if f not in formmap.M:
            problems.append("form not on any cell: " + f)
    for f, cs in formmap.M.items():
        if f not in forms:
            problems.append("formmap names a form that is not in forms.json: " + f)
        for c in cs:
            if "%s.%s" % c not in C or C["%s.%s" % c]["status"] != "form":
                problems.append("form on an impossible cell: %s %s" % (f, c))
    for r, bs in cells.RUBRIC_BREAKS.items():
        if r != "Unresolved" and not bs:
            problems.append("rubric field with no cell: " + r)
    for cl, cs in cells.BACKLOG.items():
        for c in cs:
            if "%s.%s" % c not in C or C["%s.%s" % c]["status"] != "form":
                problems.append("backlog group on an impossible cell: %s %s" % (cl, c))
    clades = sorted({x["clade"] for x in forms.values()})
    for k in clades:
        if not any(formmap.M.get(f) for f in forms if forms[f]["clade"] == k):
            problems.append("clade with no cell: " + k)
    if exp["form_records"] != len(forms):
        ledger.append("form_records: ledger says %d, forms.json has %d" % (exp["form_records"], len(forms)))
    if exp["form_ids"] != sorted(forms):
        ledger.append("form ids differ from the ledger: added %s, removed %s" % (sorted(set(forms) - set(exp["form_ids"]))[:8], sorted(set(exp["form_ids"]) - set(forms))[:8]))

    # ---- rules
    ids = list(rules.RULES)
    if len(ids) != len(set(ids)):
        problems.append("a rule id is registered twice")
    listed = [i for r in rules.ROUND_RULES.values() for i in r]
    if sorted(listed) != sorted(ids):
        problems.append("ROUND_RULES and RULES disagree")
    for i, r in rules.RULES.items():
        if not callable(r["fn"]):
            problems.append("rule has no builder: " + i)
    res = rules.run_examples()
    for i in ids:
        if i not in res:
            problems.append("rule has no toy example: " + i)
    for name, (right_ok, wrong_caught) in res.items():
        if not right_ok:
            problems.append("toy example: the right implementation FAILS the test: " + name)
        if not wrong_caught:
            problems.append("toy example: the wrong implementation is NOT caught: " + name)
    extra_ex = [n for n in res if n not in rules.RULES and n.split(" (")[0] not in rules.RULES]
    for n in extra_ex:
        problems.append("toy example belongs to no rule: " + n)
    if sorted(ids) != exp["rule_ids"]:
        ledger.append("rule ids differ from the ledger: added %s, removed %s" % (sorted(set(ids) - set(exp["rule_ids"]))[:8], sorted(set(exp["rule_ids"]) - set(ids))[:8]))
    if exp["rules"] != len(ids):
        ledger.append("rules: ledger says %d, registered %d" % (exp["rules"], len(ids)))
    got = {k: list(v) for k, v in res.items()}
    if got != exp["toy_results"]:
        ledger.append("toy results differ from the ledger")

    # ---- applicability labels (one reader's labels; the check only makes sure each rule has one and the words are known)
    app = load_json("applicability.json")
    for i in ids:
        if i not in app:
            problems.append("rule has no applicability label: " + i)
        else:
            for o in ([app[i]["obs"]] if isinstance(app[i]["obs"], str) else app[i]["obs"]):
                if o != "any" and o not in axes.OBS:
                    problems.append("applicability names an unknown observable: %s %s" % (i, o))
            for b in ([app[i]["brk"]] if isinstance(app[i]["brk"], str) else app[i]["brk"]):
                if b != "any" and b not in axes.BRK:
                    problems.append("applicability names an unknown break: %s %s" % (i, b))
    for k in app:
        if not k.startswith("_") and k not in rules.RULES:
            problems.append("applicability label for a rule that does not exist: " + k)
    for a, b in app["_incompatible"]:
        for x in (a, b):
            if x not in rules.RULES:
                problems.append("incompatible pair names a rule that does not exist: " + x)

    summary = "cells %d, impossible %d, forms %d (%d form records, %d clades), rules %d, toy examples %d: right passes and wrong is caught in %d" % (
        n_cells, n_imp, n_form, len(forms), len(clades), len(ids), len(res), sum(1 for v in res.values() if all(v)))
    if accept and not problems:
        new = dict(cells=n_cells, impossible=n_imp, forms=n_form, form_records=len(forms), form_ids=sorted(forms),
                   rules=len(ids), rule_ids=sorted(ids), toy_results=got)
        with open(os.path.join(DATA, "expected.json"), "w") as f:
            json.dump(new, f, indent=1, sort_keys=True); f.write("\n")
        with open(os.path.join(DATA, "cells.json"), "w") as f:
            json.dump(C, f, indent=1); f.write("\n")
        ledger = []
    return problems, summary, ledger


def selftest():
    """Break throwaway copies and require a non-zero exit each time. The real folder is never touched."""
    def edit(path, old, new):
        with open(path) as f:
            s = f.read()
        assert old in s, "selftest edit target not found: " + old
        with open(path, "w") as f:
            f.write(s.replace(old, new, 1))

    def first_rule_id():
        sys.path.insert(0, HERE)
        try:
            import rules
            return next(iter(rules.RULES))
        finally:
            sys.path.pop(0)

    rid = first_rule_id()
    tests = [
        ("clean copy passes", lambda d: None, 0),
        ("delete one rule from the registry", lambda d: edit(d + "/rules.py", repr(rid) + ", ", "", ), 1),
        ("delete one rule's builder", lambda d: edit(d + "/rules.py", "def union(", "def union_gone("), 1),
        ("delete one cell (declare it impossible)", lambda d: edit(d + "/axes.py", "# every (obs, brk) pair not impossible is a cell",
                                                                   '_imp(["val"], ["race"], "selftest")\n# every (obs, brk) pair not impossible is a cell'), 1),
        ("delete one form from the map", lambda d: edit(d + "/formmap.py", '"K1.type_shape":[("val","wrong")], ', ""), 1),
        ("make one wrong toy implementation correct", lambda d: edit(d + "/rules.py", 'twin_pair(Case("clamp",[3],expect=3),[50],lambda r:r==10),R,ClampOff())', 'twin_pair(Case("clamp",[3],expect=3),[50],lambda r:r==10),R,R)'), 1),
    ]
    ok = True
    for label, mutate, want in tests:
        tmp = tempfile.mkdtemp(prefix="tg-selftest-")
        dst = os.path.join(tmp, "tg")
        shutil.copytree(HERE, dst, ignore=shutil.ignore_patterns("__pycache__"))
        try:
            mutate(dst)
        except AssertionError as e:
            print("SELFTEST BROKEN (%s): %s" % (label, e)); ok = False; shutil.rmtree(tmp); continue
        p = subprocess.run([sys.executable, "-B", os.path.join(dst, "check.py")], capture_output=True, text=True)
        got = 0 if p.returncode == 0 else 1
        good = got == want
        ok &= good
        print("%s  %-45s exit %d (wanted %s)" % ("ok " if good else "BAD", label, p.returncode, "0" if want == 0 else "non-zero"))
        shutil.rmtree(tmp)
    return 0 if ok else 1


def main(argv):
    if "--selftest" in argv:
        return selftest()
    problems, summary, ledger = run(HERE, accept="--accept" in argv)
    print(summary)
    for p in problems:
        print("PROBLEM:", p)
    for p in ledger:
        print("LEDGER:", p)
    if problems or ledger:
        print("RED: %d problems, %d ledger differences" % (len(problems), len(ledger)))
        if ledger and not problems:
            print("If the change is deliberate, run: python3 test-grammar/check.py --accept")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
