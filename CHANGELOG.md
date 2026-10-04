# Changes

## 0.1.0 — 2026-10-04

First standalone battery release candidate. Includes fixed moral and arithmetic
stimuli, screening and commitment selection, complete and open-only core grids,
moral commitment/order modules, model-independent result envelopes, descriptive
matched-control estimates, optional plotting, and offline examples and tests.

Frozen valid-input wording and trial construction were checked against the
research implementation. The public package adds explicit input/coverage guards;
it does not implement a complete replay of the paper's historical analysis.
Trial data and further paper-specific interventions will be released separately.

The README includes selected real paper aggregates and a standalone headline
figure renderer. Moral screening can continue across validated batches while
preserving the original response bindings and first-21-valid selection rule.
Design checks enforce complete arithmetic replica pools, task-specific answer
grammars and identical questions/commitments across readouts. Summaries expose
tolerant-parser recovery counts while preserving the frozen scoring policy.
