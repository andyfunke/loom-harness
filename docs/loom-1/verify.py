"""Check the published specification, without executing product operations."""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(name):
    return (ROOT / name).read_text(encoding="utf8")


def verify():
    rows = list(csv.reader(read("coverage.csv").splitlines()))[1:]
    expected = [f"L{i:02}.{j:02}" for i, size in
                enumerate([12, 12, 15, 14, 15, 15, 15, 15], 1)
                for j in range(1, size + 1)]
    assert [r[0] for r in rows] == expected
    assert len({(r[0][:3], r[1]) for r in rows}) == 113
    for key, duty, action, tests, status in rows:
        assert duty and action and tests and status == "open"
        assert f"{key} · {duty}** — {action}." in read(f"LOOM-{key[1:3]}.md")
    for prefix, name in [("LA", "Acceptance"), ("IS", "Allocation"), ("S", "Integration")]:
        assert re.findall(r"^\| (" + prefix + r"\d+) \|", read(name + ".md"), re.M) == [
            f"{prefix}{i:02}" for i in range(1, 21)]
    interactions = list(csv.reader(read("interactions.csv").splitlines()))[1:]
    assert [int(r[0]) for r in interactions] == list(range(1, 512))
    edges = []
    for mask, programs, forward, back, family, status in interactions:
        members = [f"{i:02}" for i in range(1, 10) if int(mask) & (1 << (i - 1))]
        assert programs.split() == members and status == "open"
        assert bool(forward) == bool(back) == (len(members) == 2)
        if forward:
            edges.extend([forward, back])
        for test in family.split():
            assert test == "unassigned" or f"| {test} | {programs} |" in read("Acceptance.md")
    assert len(set(edges)) == len(edges) == 72
    data = json.loads(read("workshops.json"))
    assert sorted(data["programs"]) == [f"{i:02}" for i in range(10)]
    ids = set()
    for code, s in data["programs"].items():
        body = read(f"LOOM-{code}.md")
        assert s["draft"] in body and s["pairs"] == 12
        assert s["contracts"]["HOLD"] == sum(s["holds"].values()) == 29
        assert len(s["host"]) + sum(t["accepted"] for t in s["turns"]) == 7
        assert set(s["rules"]) == set(s["cases"]) == set(
            sum(s["comparison"]["coverage"].values(), []))
        for key, cases in s["cases"].items():
            assert len(cases) == 3 and len(set(cases)) == 3
            assert key in body and all(c and c in body for c in cases)
        for turn in s["turns"]:
            assert turn["response"] not in ids
            ids.add(turn["response"])
    assert len(ids) == 63
    print("10 drafts, 113 duties, 511 combinations, 72 directions, 20 LA, 20 IS, 20 shared rules")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without optimization to enable checks.")
    verify()
