"""Finite test-grammar space. A CELL is (observable, break). Rubric field and value kind qualify a cell.
Closure argument is in STAGE1.md. Everything here is data; coverage.py checks it."""
RUBRIC = ["Positive", "Adverse twin", "Invariant twin", "Witness", "Unresolved", "Return"]
# what a test can observe (the channels through which a program tells a test anything)
OBS = {
 "val":   "returned value or result record",
 "sig":   "error, refusal or exception signal",
 "state": "durable or in-memory state read back later",
 "order": "order or sequence of outputs or events",
 "time":  "time, duration, expiry or ordering in time",
 "file":  "file, directory or OS artifact",
 "msg":   "message, wire or protocol output",
 "count": "number of effects or calls made on a dependency",
 "abs":   "absence: something that must never appear in any output",
 "log":   "log, report or telemetry record",
 "limit": "size, rate or resource consumed",
 "view":  "rendered or interactive view state",

 "signal": "physical or sensory output: audio, haptic, actuator, print, display pixels",
 "struct": "static structure read without running: API surface, dependency graph, schema, manifest",
}
# how it can break (relation between what was observed and what is stated)
BRK = {
 "missing":   "stated thing absent",
 "extra":     "unstated thing present",
 "wrong":     "stated thing present with a wrong value, type or shape",
 "reorder":   "right things in the wrong order",
 "dup":       "counted or emitted more than once",
 "stale":     "an old value survives after a newer one exists",
 "partial":   "only part of the thing done, rest silently dropped",
 "leak":      "crosses a boundary it must not cross",
 "race":      "result depends on interleaving or arrival order",
 "silent":    "failure happens and is not reported",
 "nondet":    "same input, different output",
 "unbound":   "no bound where a bound is stated",
 "identity":  "two things merged or one thing split",
 "lossy":     "information lost in a conversion",
 "nonidem":   "repeating the operation changes the result",
 "boundary":  "behaviour wrong exactly at an edge value",
 "orphan":    "something the operation started or took is still held after its owner ended (process, handle, memory, listener)",
 "overreach": "acts with more authority or permission than stated",
}
# value kinds in typed ports (qualifier, not a cell axis; each kind has its own boundary values)
KINDS = ["number", "text", "bytes", "enum", "sequence", "record", "optional", "timestamp", "identifier", "graph", "handle", "address_path"]
ORACLE = ["pointwise (one input, one expected)", "relational (two runs or two inputs related)", "statistical (a rate over many runs)"]
GATES = {  # checks on the test or the spec, not on a program channel; they run before cells are used
 "provenance": "the stimulus was actually delivered (injected fault fired, mock replaced the real dependency, evidence not copied from the claimant)",
 "spec_consistent": "the stated rules do not contradict each other (never drop an event versus bounded queue); a contradiction becomes Unresolved, not a test",
 "spec_incomplete": "a rule the spec never wrote (an Unresolved item, not a test)",
 "not_a_program": "history, owner decision or process scope; no live behaviour to test",
 "perceptual_out_of_scope": "an oracle that is only a human impression is out of scope",
}
CROSS = "a failure that relates two channels (invoice total differs from the sum of its lines) is two cells joined by the recomposition rule 'fold across a port', not a new cell"
NONDET_NOTE = "nondet varies the stimulus: same input and same environment, then the same input under changed hidden environment (CI flag, locale, clock)"
LIVENESS_NOTE = "deadlock and starvation are time x missing inside a stated time window"
STIMULUS = ["plain input", "injected fault", "hidden environment input (clock, locale, frame rate, version skew)", "schedule or concurrency", "duration or scale"]
# pairs that cannot occur, with the reason (grouped). (obs, brk) not listed here is possible.
IMPOSSIBLE = {}
def _imp(obs, brks, why):
    for o in obs:
        for b in brks: IMPOSSIBLE[(o, b)] = why
# Only the pairs that two fresh readers could not give any realistic failure for stay impossible. Every other pair is a cell; a cell whose mechanism
# also fits a neighbour carries a PREFER note (cells.PREFER) so the neighbour's form is used first.
_imp(["abs"], ["missing", "reorder", "dup", "wrong", "lossy", "unbound"], "absence is checked over the whole output; it fails only by the forbidden thing being present (extra, leak)")
_imp(["order"], ["wrong"], "order is a relation between items; a wrong item is observed on val or msg")
_imp(["limit"], ["missing"], "a floor that is not met is a wrong value on limit; a missing resource is observed on state or sig")
_imp(["count"], ["wrong", "reorder", "lossy", "silent"], "an effect count is an integer on a spy; payload faults are observed on the effect payload (msg or val), a swallowed failure on sig or log")
# every (obs, brk) pair not impossible is a cell
CELLS = [(o, b) for o in OBS for b in BRK if (o, b) not in IMPOSSIBLE]
