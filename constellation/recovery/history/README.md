# Reading historical sessions

Use the reader matching the originating checkout. Run from the repository root with Python 3.11 or newer.

* For the original pre-Ada format and new sessions use python -B skills/chiron-constellation/scripts/audit_session.py SESSION.
* For the later standalone Ada host at 790dfba use python -B recovery/history/early.py SESSION.
* For the shared Governer at 0bfa654 use python -B recovery/history/governed.py SESSION. Add --suspended for a recorded hold.
* For the transitional rollback at 03cf0a6 use python -B recovery/history/transition.py SESSION. Add --suspended for a recorded Polaris hold.

Keep the source revision with the result. Never select a different reader to turn a failure into a pass. Preserve original journals. These readers do not resume or authorize execution.
