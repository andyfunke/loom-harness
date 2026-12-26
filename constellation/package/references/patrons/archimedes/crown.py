from itertools import combinations, product

bits = list(product((0, 1), repeat=3))
worlds = list(product(bits, ("gold", "white", "blue")))
reps = [(x, "gold") for x in bits]
law = {x: int(all(x)) for x in bits}
even = [x for x in bits if sum(x) % 2 == 0]
for i, j in combinations(range(3), 2):
    assert {(x[i], x[j]) for x in even} == set(product((0, 1), repeat=2))
assert all(law[x] == 0 for x in even) and law[1, 1, 1] == 1

def accepts(gate, rows):
    return all(gate(x, color) == law[x] for x, color in rows)

survivors = 0
for outputs in product((0, 1), repeat=8):
    table = dict(zip(bits, outputs))
    def gate(x, color):
        return table[x]
    assert accepts(gate, reps) == accepts(gate, worlds)
    survivors += accepts(gate, reps)
assert survivors == 1

for omitted in bits:
    def mutant(x, color):
        return law[x] ^ int(x == omitted)
    assert accepts(mutant, [r for r in reps if r[0] != omitted])
    assert not accepts(mutant, reps)

def leaking_gate(x, color):
    return law[x] ^ int(x == (1, 1, 1) and color == "blue")

assert accepts(leaking_gate, reps) and not accepts(leaking_gate, worlds)
print(len(worlds), len(reps), 2 ** len(bits), survivors)
