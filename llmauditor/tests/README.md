# Tests

The smoke suite verifies:
- mandatory execution-mode selection;
- all three execution contracts;
- eleven-artifact compatibility;
- Reliability Profile with eight dimensions;
- non-compensatory gating;
- PIM Discovery Mode questions for an underdefined target;
- separation of raw source volume from Authority Quality;
- public sanitization;
- post-target regression semantics.

Run:
```bash
python -m unittest discover -s tests -v
```
