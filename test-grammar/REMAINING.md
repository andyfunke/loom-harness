# What is not finished, and what is not known

Read this before relying on any number in `README.md` or the output of `check.py`.

## Is it enumerated?

**The cell table: yes, as far as two rounds of fresh readers could tell.** 14 observables x 18 break modes = 252 cells, 12 impossible
with reasons, 240 forms, no empty cell. Two rounds of fresh readers, each given the table and asked for a failure that fits no cell, added
nothing that needed a new axis. Blind placement of an unseen batch of real regression tests found one new cell and no new axis element.
That is evidence, not a proof. A reader who cannot name a missing cell has not shown that none is missing.

**The rule list: no.** Rounds of fresh readers, each given the rules so far and asked for rules that reduce to none of them and that catch a
concrete bug nothing else catches:

| Round | New rules kept | Total |
|---|---|---|
| 0 (the first list) | 18 | 18 |
| 1 | 40 | 58 |
| 2 | 27 | 85 |
| 3 | 16 | 101 |
| 4 | 9 | 110 |
| 5 | 6 | 116 |

The count of new rules per round falls (40, 27, 16, 9, 6) but has not reached zero. Five reader rounds were run. **No sixth round has been run.**
(Older working notes talk about a "round 6" reader file. That file holds the output of the fifth reader round: eight rules proposed, six kept after
two were folded into existing rules as parameters. The true count is 116 rules after five reader rounds.)
Until a round finds nothing new, treat the list as incomplete.

## Not measured

- **What stacking rules adds.** There are 240 forms; 3,672 form-and-rule pairs at depth 1; 57,868 stacks of two rules at depth 2; 1,140,924 stacks of three at
  depth 3 (`data/depth_counts.json`). Nobody has measured how many of those catch a bug that no single form catches. Do not read the large counts as coverage.
- **Whether generating tests from the grammar beats one plain call per feature.** In one experiment on a small program with 60 seeded wrong versions, a plain model call
  per feature caught about 49 to 50 of 60. A loop of expanding, exhausting and reducing the tests with a merge-check at each reduction caught 50 to 51 at about two and a half
  times the calls. On a second, smaller program (18 wrong versions) it did not beat the plain call. The expand-and-exhaust loop never stopped finding new cases within
  four rounds. These are small samples; they are not a result about the grammar itself.
- **The applicability labels.** `data/applicability.json` says which observables and break modes each rule fits. One reader wrote the labels from the docstrings and
  the code. Nobody checked them. The depth counts depend on them.
- **Real tests.** Real regression tests from public projects were placed onto cells to see whether the cells cover real bugs: 186 of a target of 300 (117 earlier plus
  69 gathered locally). Blind readers agreed on the cell 75 percent of the time and on the observable 87 percent. Those 186 touch 72 of the 240 cells. The curve of
  new cells per batch was not flat, so more tests would very likely touch more cells. The test code itself is not in this repository; only the idea of the cell labels is.
- **Toy examples are weak evidence.** Each rule passes one right toy and catches one wrong toy. That shows the rule is not broken, not that it finds bugs in real code.

## A known gap: file and byte inputs

In the same experiment, 8 of the 60 wrong versions were missed by every method tried. Almost all of them needed an input a test in this format cannot express:
an unreadable file, bytes that are not valid UTF-8, CRLF and lone CR line endings, form-feed lines, a cap of 100 lines, a counter that saturates at 1000, a key truncated at
a hyphen, and a sort key of only three characters. The cells for `file` and `val.boundary` exist, but the forms and rules have no way to hand a test raw bytes or a path to a file
that is built to be wrong. Until they do, expect this class of bug to get through.

## Left as it was

- **Python, not JavaScript.** The grammar runs on its own. It is not wired into the app and is not ported. The app's own code and tests are untouched.
- **Examples are grouped by the round they came from** (`_examples_r0` to `_examples_r5` in `rules.py`), not placed next to each builder. The registry (`ROUND_RULES`) is one list.
- **Two small edits when merging six scripts into one.** The two rules `separator_split` and `hold_fixed_vary_effect` had a `when` note that named an internal step; it was reworded. The
  toy example for `reading_consistency` used a random wrong implementation that was only caught about two times in three; it now cycles through values, so it is caught every time.
  Every other rule, builder and toy example is the original text.
- **Tombstones and refused merges** are in `data/`. The form `K2.wrong_credential` was folded into `K2.each_refusal_reason`; `K12.cumulative_cap` was added. 13 proposed rule merges
  were accepted as parameters (they never became separate rules) and 3 were refused; 48 of 49 proposed form merges were refused because an observation tells the pair apart.
- **Not kept here:** the runs of the experiments, the wrong versions that were built for them, the prompts and raw replies, and the lists of candidate real tests. They are large, they
  belong to the experiments rather than to the grammar, and some contain code from public projects.
