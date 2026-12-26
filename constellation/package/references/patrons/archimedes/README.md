# Archimedes · God of TestGen

> Give me two worlds your tests cannot tell apart, and tell me what the law requires in each.

[Read Superlative TestGen](superlative_testgen.md) for the crown of Syracuse, the Panoptic Tunnel, multipropositional coverage, both proofs, the witness card and the six judgments of Megistus.

Archimedes asks which experiments can stand for others without losing a required distinction. [Panoptic](https://github.com/andyfunke/panoptic) observes causal work. [Horus](https://github.com/andyfunke/horus) owns dispatch. This repository provides a standalone finite-model reference implementation.

## Reproduce the assay

Run with Python 3.10 or newer, standard library only.

~~~sh
python3 crown.py
python3 -m unittest -v
~~~

The [executable proof](crown.py) prints **24 8 256 1**. Twenty-four worlds reduce to eight representatives. Of the 256 Boolean gates on three inputs, exactly one satisfies every tested requirement. A gate that secretly reads ribbon color breaks the reduction.

## Use the algorithm

[archimedes.py](archimedes.py) exposes four operations.

1. `decoder` constructs the observation-to-answer map or raises `BlindPair` with the two conflicting histories.
2. `interactions` records joint factor valuations in each feasible experiment.
3. `reduce_cases` returns a representative for every case only after checking obligation equality and every supplied model's verdict within each class.
4. `minimum_suite` searches in increasing cardinality for an exact unit-cost cover of a frozen requirement set. It is exponential. Use it for small finite inventories.
5. `fit` sorts possible answers by what they do and keeps those the evidence allows: one, several or none. When several are left, it names them all. It holds only for the answers and inputs supplied.

~~~python
from itertools import product
from archimedes import interactions, minimum_suite

rows = {x: dict(zip("ABC", x)) for x in product(range(2), repeat=3)}
duties = interactions(rows, ["AB", "AC", "BC"])
required = set().union(*duties.values())
assert len(minimum_suite(required, duties)) == 4
~~~

Four cases cover all pairs. Eight are required to distinguish all possible three-input gates. Keep the promised coverage level explicit. Derive the required universe from the complete specification before restricting candidate experiments. Keep absent witnesses open. A planned cover supplies no execution credit. Finite certificates extend only to the histories and model family supplied.
