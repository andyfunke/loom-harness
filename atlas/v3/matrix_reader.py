"""Read-only adaptation of andyfunke/canary 7a5ff87, skills/canary/scripts/canary.py.
Uses the original placement and judgment rules on an open read transaction.
"""
import json
from contextlib import nullcontext

class MatrixReader:
    def __init__(self, connection):
        self.connection = connection

    def transaction(self):
        return nullcontext(self.connection)

    @staticmethod
    def _active(db):
        return [(key, revision, json.loads(raw)) for key, revision, raw in db.execute(
            "SELECT p.key,p.revision,p.payload FROM placements p "
            "JOIN current_placements c ON c.key=p.key AND c.revision=p.revision")]

    def matrix(self, states=None, attempts=None):
        """Reconcile current expected and actual populations in both directions."""
        states, attempts = states or {}, attempts or {}
        with self.transaction() as db:
            active = self._active(db)
            selected_attempts = dict(db.execute("SELECT consumer,MAX(attempt) FROM attempts GROUP BY consumer"))
            selected_attempts.update(attempts)
            reads = [{**json.loads(raw), "capture_sequence": sequence}
                     for sequence, raw in db.execute("SELECT rowid,payload FROM reads ORDER BY rowid")]
            conflicts = {key for (key,) in db.execute("SELECT DISTINCT key FROM conflicts")}
            judgments = {}
            for key, raw in db.execute("SELECT key,payload FROM qualifications"):
                judgments.setdefault(key, []).append(json.loads(raw))
            pinned = {}
            for consumer, attempt, key, raw in db.execute("SELECT consumer,attempt,key,payload FROM expected"):
                pinned[(consumer, attempt, key)] = json.loads(raw)
            rows = []
            covered = set()
            for key, revision, current in sorted(active, key=lambda row: (row[2]["consumer"],row[2]["producer"],row[2]["site"])):
                consumer, producer, site = (current[k] for k in ("consumer", "producer", "site"))
                attempt = selected_attempts.get(consumer)
                expected = pinned.get((consumer, attempt, key))
                if (expected and expected["placement_revision"] != revision
                        and current["guard"] in ("excluded", "outside")):
                    attempt = None
                    expected = None
                placement = expected or {**current, "placement_key": key,
                                         "placement_revision": revision, "occurrence_key": None,
                                         "expected_digest": None, "attempt": attempt}
                current_reads = [read for read in reads if read["placement_key"] == key
                                 and read["attempt"] == attempt]
                covered.update(read["receipt"] for read in current_reads)
                stale = [read["receipt"] for read in reads if read["placement_key"] == key
                         and read["attempt"] != attempt]
                rows.append(self._row(placement, current_reads, judgments, conflicts, states,
                                      stale, current_revision=revision))
            for read in reads:
                if read["receipt"] in covered or any(read["receipt"] in row["historical_receipts"] for row in rows):
                    continue
                unexpected = {"consumer": read["consumer"], "producer": read["producer"], "site": read["site"],
                              "placement_key": read["placement_key"], "placement_revision": None,
                              "occurrence_key": None, "attempt": read["attempt"], "expected_digest": None,
                              "guard": "unexpected", "multiplicity": 0, "predecessors": []}
                rows.append(self._row(unexpected, [read], judgments, conflicts, states, [], None))
            return rows

    def _row(self, expected, reads, judgments, conflicts, states, stale, current_revision):
        consumer, producer, site = (expected[k] for k in ("consumer", "producer", "site"))
        actual = [r for r in reads if r["kind_of_observation"] in ("actual", "independent")]
        transports = [r for r in reads if r["kind_of_observation"] == "transport"]
        unknown = [r for r in reads if r["kind_of_observation"] == "unknown"]
        valid = [r for r in actual if not r["reasons"] and r["receipt"] not in conflicts
                 and r["placement_revision"] == current_revision]
        matched = {r["ordinal"] for r in valid}
        def adverse(judgment):
            return judgment.get("effect_pass") is False or judgment.get("forbidden_absence") is False
        accepted = {r["ordinal"] for r in valid
                    if any(j["qualified"] for j in judgments.get(r["receipt"], []))
                    and not any(adverse(j) for j in judgments.get(r["receipt"], []))}
        count = expected["multiplicity"]
        guard = expected["guard"]
        wrong = len(actual) - len(valid)
        extra = max(0, len(matched) - count) if count is not None else 0
        missing = max(0, count - len(matched)) if count is not None else None
        failed = sum(1 for r in valid if any(adverse(j) for j in judgments.get(r["receipt"], [])))
        state = states.get(consumer, "due")
        qualified = (guard == "applicable" and count is not None and len(matched) == count
                     and len(accepted) == count and not wrong and not extra and not unknown
                     and expected["placement_revision"] == current_revision)
        if qualified:
            disposition = "matched"
        elif guard == "unexpected" or (guard in ("excluded", "outside") and reads):
            disposition = "unexpected"
        elif guard in ("excluded", "outside"):
            disposition = guard
        elif expected["placement_revision"] != current_revision:
            disposition = "stale"
        elif wrong or extra or failed or state == "failed" and actual:
            disposition = "failed"
        elif guard == "blocked" or state in ("blocked", "denied", "held") or (
                not actual and any(states.get(node) in ("failed", "blocked", "denied", "held")
                                   for node in [producer, *expected.get("predecessors", [])])):
            disposition = "blocked"
        elif unknown or guard == "unknown" or count is None or state in ("unknown", "observer-gap"):
            disposition = "unknown"
        elif actual:
            disposition = "unqualified" if not missing else "missing"
        else:
            disposition = "missing"
        return {"consumer": consumer, "producer": producer, "site": site,
                "attempt": expected["attempt"], "expected_digest": expected["expected_digest"],
                "observed": bool(actual), "transport_only": bool(transports) and not actual,
                "qualified": bool(qualified), "observations": reads, "state": state,
                "disposition": disposition, "expected_count": count, "actual_count": len(actual),
                "matched_count": len(matched), "qualified_count": len(accepted),
                "missing_count": missing, "extra_count": extra, "invalid_count": wrong,
                "failed_count": failed, "transport_count": len(transports), "guard": guard,
                "placement_key": expected["placement_key"], "placement_revision": expected["placement_revision"],
                "occurrence_key": expected.get("occurrence_key"), "source_revision": expected.get("source_revision"),
                "metadata": expected.get("metadata", {}), "predecessors": expected.get("predecessors", []),
                "historical_receipts": stale, "effect_judgments": [j for r in reads for j in judgments.get(r["receipt"], [])]}

