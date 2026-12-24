# Test grammar

A finite map of what a test can check, and a list of ways to build a new test out of tests you already have.
It is plain Python (standard library only) and plain JSON. Nothing here runs inside the app yet.

Run everything with one command (from the repository root; elsewhere, give the path of `check.py`):

    python3 test-grammar/check.py

It prints one line and ends with `OK`. Today that line is:

    cells 252, impossible 12, forms 240 (105 form records, 27 clades), rules 116, toy examples 117: right passes and wrong is caught in 117

If anything is off it prints `PROBLEM:` or `LEDGER:` lines and `RED`, and exits with a non-zero code.

## The words

**Observable.** A channel through which a program tells a test anything: the returned value, an error signal, durable
state, the order of outputs, time, files, messages on a wire, how many times a dependency was called, absence (something
that must never appear), logs, resource use, a rendered view, physical output, static structure. There are 14 (`axes.py`, `OBS`).

**Break mode.** A way the program can differ from what is stated: missing, extra, wrong, reordered, duplicated, stale,
partial, leaking across a boundary, racy, silent, nondeterministic, unbounded, merged or split identity, lossy,
non-idempotent, wrong at an edge, leaving something held after its owner ended, acting beyond its rights.
There are 18 (`axes.py`, `BRK`).

**Cell.** One observable together with one break mode, for example `state.stale`: "an old value survives on the durable state after a
newer one exists". 14 x 18 = 252 cells. Twelve of them are marked **impossible**, each with a written reason (for example a
floor that is not met is a wrong value on `limit`, so `limit.missing` cannot occur). The other 240 are the cells a test can aim at.
`data/cells.json` is the built table.

**Form.** A recipe for one kind of test aimed at one or more cells, for example "provoke the lawful case, assert the
channel equals the stated value, type and shape". Each form has the blanks a test needs filled, a description of a wrong
version it must catch, and whether code can fill it (`mech`), code can if the spec has a worked example (`mech-if-example`), or a
model must (`fill`). Forms live in `data/forms.json`; `formmap.py` says which cells each covers. Every possible cell also has a
generic form per break mode (`templates.py`), so no possible cell is empty. A **clade** is a group of forms that share a theme
(the id prefix, such as `K4`); the grouping is only for reading.

**Rule** (also called a recomposition rule). A way to build a new test from tests, cases or forms you already have, for example
"run the same case under every permutation of its input", "inject a fault at each step of a chain in turn", "restart between each step".
Each rule is one function in `rules.py` that returns a test. A test is a function `test(impl)` that returns `True` when the implementation
under test passes. There are 116 rules.

**Toy example.** Every rule carries a tiny right implementation that its test must pass and a tiny wrong one that its test must
catch. That is the only proof each rule has: it can tell one right and one wrong toy apart. It does not show the rule finds real bugs.

**Depth.** Rules can be stacked: a rule applied to a form (depth 1), two rules in a row (depth 2), three (depth 3).
`data/depth_counts.json` holds the counts of compatible stacks. The counts come from `data/applicability.json`, which says
for each rule which observables and break modes it fits; those labels were written by one reader and nobody has checked them.

## What is in the folder

| File | What it is |
|---|---|
| `check.py` | The one command. Rebuilds everything, runs every toy example, compares with the ledger. |
| `axes.py` | The 14 observables, the 18 break modes, the 12 impossible cells and their reasons. |
| `cells.py` | Builds the cell table; the 16 backlog groups; which rubric fields each break mode can drive. |
| `formmap.py` | Which cells each form covers. |
| `templates.py` | The one generic form per break mode. |
| `rules.py` | **All 116 rules, their toy examples, and the one registry** (`ROUND_RULES`, `RULES`). |
| `data/forms.json` | The 105 form records. |
| `data/applicability.json` | Per rule: which observables, breaks and form features it fits; 30 pairs of rules that cannot stack. Unchecked labels. |
| `data/depth_counts.json` | Counts at depth 1, 2 and 3. |
| `data/tombstones.json` | What was taken out or folded into another, and why. Kept on purpose: do not delete entries. |
| `data/refused-merges.json` | Merges that were proposed and refused because an observation tells the two apart. Do not redo them. |
| `data/expected.json`, `data/cells.json` | The ledger: the counts, the ids of all forms and rules, and the toy results the check compares against. |
| `REMAINING.md` | What is not finished and what is not known. Read it before relying on any count. |

## Add a rule

You need only this folder. Work in a copy first if you like.

1. **Write the builder** in `rules.py`, in the section `ROUND 6: NEW RULES GO HERE`. It takes what it needs and returns a function
   `test(impl)` that returns `True` when `impl` passes. Give it a docstring of one line: what it builds and when it applies. Look at any
   short rule above it (`drop_one`, `truncate_prefixes`) for the shape. Any error raised by the implementation under test counts as a
   failure; the builder is wrapped for that automatically.
2. **Register it.** Add its name (a string) to the tuple `_NEW_RULES`; the first rule makes it `('my_rule',)`, with the comma. The name of the function is the id of the rule.
3. **Write its toy example** in `_examples_r6()`: one line `pair("your_rule", <test on a right toy>, <test on a wrong toy>)`.
   A toy is `O(method=lambda ...)`, an object with those methods. The right toy must pass, the wrong toy must fail.
4. **Label it** in `data/applicability.json`: add an entry for your rule above the keys that start with an underscore (copy the entry of a similar rule) and change `obs` (observables it fits, or `"any"`), `brk`
   (break modes, or `"any"`) and `needs`.
5. **Check, then update the ledger.** Run `python3 test-grammar/check.py`. It will say `LEDGER:` that the rule count and ids differ; that is
   expected. The counts quoted in this README are not checked; update them by hand. Run `python3 test-grammar/check.py --accept` once the only differences are the ones you meant. It refuses while any `PROBLEM:` remains.
6. Before adding, read `data/refused-merges.json` and `data/tombstones.json`. If your idea reduces to an existing rule with a different parameter,
   it is not a new rule; add the parameter to that rule instead.

A rule is new only if its stated operation, applied as stated, does not build the test from any existing rule, **and** you can name a concrete bug
that none of the existing rules would catch.

## Add or remove a cell or a form

- A cell exists for every observable and break pair that is not in `IMPOSSIBLE` in `axes.py`. To make one impossible, add it with a reason; to
  add an observable or break mode, add it to `OBS` or `BRK`, then give every new cell a form (the generic one covers it) and run `--accept`.
- A form is a record in `data/forms.json` and a line in `formmap.py` naming the cells it covers. Removing a form means adding a record to
  `data/tombstones.json` first.

## Check that the check can fail

    python3 test-grammar/check.py --selftest

copies the folder to a temporary place six times: once unchanged (must pass), then five copies each broken in one way (a rule
removed from the registry, a builder deleted, a cell turned impossible, a form removed from the map, a wrong toy made correct), and requires
the check to go red on each broken copy. The real folder is never touched.

## What is not proven

Read `REMAINING.md`. In short: the cell table is closed under two rounds of fresh readers, but the rule list is not (the last five rounds found
40, 27, 16, 9 and 6 new rules); nobody has measured whether stacking rules finds bugs that single forms miss; the applicability labels are one reader's
opinion; and the tests cannot yet express file or byte inputs.
