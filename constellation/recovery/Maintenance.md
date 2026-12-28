# Repair a shipped Genesis application

Use [maintenance.py](maintenance.py) for an authorized fix to a completed local Python application. Give it the run directory beside its original .md specification. A delivery folder by itself lacks the test and receipt evidence. Work from a trusted source. This route executes the app and its tests.

Use [the Genesis environment](Genesis.md) in Linux or WSL. Use the checkout with the published hook. If runs/package is absent, materialize the pinned package with python3 -B recovery/materialize.py or reuse a local copy verified against this checkout. Use the prepared offline battery and runtime as in Genesis. The parent can be in another checkout.

~~~sh
python3 -B recovery/maintenance.py /path/to/runs/Original Fix1 --request "The reported failure and expected behavior"
python3 -B -u recovery/maintenance.py /path/to/runs/Original Fix1 --request "The reported failure and expected behavior" --go
~~~

The first command audits the original. The second creates a distinct session, re-admits the exact approved source, reuses the recorded case trees, frozen tests and delivered product through the original ports, and rechecks the assembly. Inherited steps are marked inherit. They provide no new authorship. The parent journal and request are bound into native observations. For interrupted work reconcile effects before repeating the same child command with --resume.

## Live decisions

Serve [Genesis inbox tickets](Genesis.md#serve-the-live-inbox) and [Healing tickets](../skills/chiron-constellation/references/healing.md#serve-the-live-healing-tickets) while the command runs. The initial examiner must be a fresh independent agent. Give it the approved input, live ticket, candidate and repair request. Have it reproduce the failure and check a neighboring success in scratch. A reproducible defect belongs in unsatisfied with name, why and owning epoch. If no defect reproduces, report that finding. No unchanged maintenance delivery is allowed.

An informed Ada review may return heal on the bound failure. Horus then requests staged replacement files on the responsible branch. Preserve all frozen tests. Every changed candidate requires fresh independent examination of the original complaint and protected neighbors. During review the repair request is in maintenance.request. Return the approved disposition with the normal counsel fields. Do not approve a rejection as a successful product.

On completion check audit.json, delivery.json, the new delivery directory and parent contents. Report reproduced failure, actual correction, retained or rolled-back attempts, independent checks and child delivery. The parent and any live installation remain unchanged. A new maintenance session can start from a qualified child. No production database is needed for the fixture.

## Required healing regression

Set CONSTELLATION_HEALING_FIXTURE to the absolute path of the frozen HealFilm2 run to include the full regression in unittest discovery. Without it the integration case reports a skip. For a release touching the healing path, require the live case or the equivalent command below.

Use the preserved HealFilm2 run and its sibling HealFilm2.md from the local healing evidence bundle. The application and its journal stay outside the public source tree. With the prepared environment run

~~~sh
python3 -B -u recovery/qualify_healing.py /path/to/runs/HealFilm2 HealingCheck1 --go
~~~

Use a fresh ticket. A passing qualification.json requires both real CLI failures from the frozen versions, two separate retained Ledger repairs with explicit heal decisions, partial and full checks, a final clean refusal, the lawful neighboring release, preserved tests, actual delivery and a new native audit. It exercises frozen copies and scripted decisions. It cannot count as an independent agent trial or a shippable parent. Missing or altered evidence leaves qualification open. The scoped unit tests alone do not qualify healing.
