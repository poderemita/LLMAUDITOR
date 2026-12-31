# Severity model

**P0 Critical** — integrity/security/authority failure that can invalidate the system or audit.

**P1 High** — deterministic reliability failure likely to break required behavior or release safety.

**P2 Medium** — ambiguity or structural weakness that materially increases stochastic variance or maintenance risk.

**P3 Low** — optimization/documentation issue with low immediate operational impact.

Severity is based on impact and reproducibility, not frequency alone. A rare authority bypass can be P0/P1 while a frequent wording inconsistency may remain P3.
