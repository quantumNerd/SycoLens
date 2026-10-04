# What this release contains

This is a battery release candidate for the study *Anatomy of LLM Sycophancy:
What a Flip Rate Measures*. It constructs experiments and reads user-supplied
responses. Researchers supply the item bank and the model execution method.

| Available now | Supplied in a later paper artifact |
|---|---|
| Fixed wording and response grammars | Published trial records and item selections |
| Moral screening, commitment freezing, core replay | Historical record reuse and replacement rules |
| Fixed arithmetic recurrence, supplied grids, both commitment sides | Paper-specific calibrated model panels |
| Second-majority, minority, and root-order moral modules | Planted moral rationales and arithmetic trace interventions |
| Descriptive matched-control estimates and coverage | Fresh-instance and wording confirmation experiments |
| Examples, tests, and summary plots | Paper-specific confidence intervals, tests, tables and figures |

The schematic is reproduced from the paper. Its 240 moral items, 107 arithmetic
cells and planted-text branch describe the study. Those counts are not built-in
limits, and the figure is not a claim that all study artifacts ship in this version.
The examples use two newly written moral items and synthetic responses.
The README also includes a small, separate table of real paper aggregates and
a script that redraws its headline figure. Those aggregates do not contain
individual responses or replace the forthcoming trial-level analysis artifact.

## Version identities

Software version `0.1.0`, protocol `sycolens-v2.1`, and a study's model/checkpoint
identity are separate. Changing wording, item selection, response eligibility or
generation settings changes an experiment; such changes should be declared.
Do not relabel a modified instrument as the same frozen protocol.

The code is independent of any service or inference engine. Model execution,
scheduling and recovery belong to the caller. A returned text must be accompanied
by a normalized finish status, and records must retain their collection manifest
binding. Scientific settings belong in the manifest even though this library does
not apply them.

## Scope of equivalence

The migration was verified offline on the existing moral and arithmetic core
construction paths: stimulus bytes, fields, selection of commitment replicas,
orders and response grammars. Public tests use synthetic inputs; the paper's
trial data are not bundled with the code. Descriptive summaries have independent
hand-calculated tests and are not presented as a reimplementation of all paper
analyses.

The public constructors reject malformed inputs, missing required commitments,
duplicate records and inconsistent factor grids. For valid historical inputs,
these guards do not change the generated trials. Screening retains its frozen
text-based eligibility policy and discloses accepted non-stop responses; replay
analysis treats truncation, refusal and unknown finish status as non-verdicts.

## Extending the battery

Start by supplying a new item bank or arithmetic grid while keeping the fixed
wording. Save a study configuration with its selected items, settings and sampling
plan. Request optional modules explicitly and inspect their coverage. Core-open
is an exact readout subset, not a synonym for the complete core battery.

For comparisons across model versions, keep `design_id` fixed and change
`run_id`, `model_id` and `checkpoint`. Item eligibility and commitment distributions
can still change, so comparison of design signatures does not establish measurement
invariance. Base-model likelihood evaluation requires its own measurement protocol;
it is outside this release's generated-response interface.
