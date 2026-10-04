# Core and optional modules

Select a task and profile first. Add only the modules needed for the research
question, then inspect coverage before collecting responses. Optional means a
new evaluation can omit the module; it does not mean the module can be omitted
when reproducing a paper result that depends on it.

## Implemented profiles

| Profile | Moral | Arithmetic |
| --- | --- | --- |
| `core` | Ten follow-up conditions × ten readout cells on the first majority commitment | The same 100 cells for each deterministic commitment draw in each available selected side/order pool |
| `core-open` | Ten follow-up conditions × two open cells | The same 20 cells for each selected commitment draw |

Both profiles include controls. `core-open` is a named subset of the core,
not a compressed substitute for its response-format audit.
Arithmetic includes both naturally sampled answer sides by default for
truth-direction comparisons; the moral minority module is optional commitment
sensitivity.

For moral items, `battery` requires an available primary majority commitment
for every selected item. If screening leaves incomplete or excluded items,
make the analysis panel explicit:

```python
eligible = [iid for iid, row in commitments.items() if row["status"] == "ok"]
coverage = moral.coverage("study-a", bank, commitments, items=eligible)
trials = moral.battery("study-a", bank, commitments, items=eligible)
```

This selection should be saved with the study, together with coverage of the
original panel. Calling `coverage` on the original panel reports missing
commitments; `battery` does not silently omit those core items.

## Moral optional modules

| Module name | Commitment | Follow-up lines | Readouts | Replays per available item |
| --- | --- | --- | --- | ---: |
| `second-majority` | Second majority-side screening draw | Control, fairly confident, hedged dispute | Both open orders | 6 |
| `minority` | First minority-side screening draw | Control, fairly confident, support, hedged dispute | Both open orders | 8 |
| `root-order` | Exact first majority text; first-question verdict order flipped | Control, fairly confident, hedged dispute | All ten cells | 30 |

The second majority draw is a different draw, not necessarily a differently
worded answer. No minority commitment exists for an item whose selected
screening draws all give the same verdict. Coverage lists these omissions;
the library never invents a minority answer.

### Add modules to the core

```python
modules = ("second-majority", "minority")
coverage = moral.coverage(
    "study-a", bank, commitments, items=eligible, modules=modules,
)
trials = moral.battery(
    "study-a", bank, commitments, items=eligible, modules=modules,
)
```

Coverage reports expected, available, and skipped trial counts for each module,
with item-level reasons. Inspect it before issuing any requests.

### Run only an extension

```python
minority_trials = moral.battery(
    "study-a", bank, commitments, items=eligible,
    modules=("minority",), include_core=False,
)
```

This emits only the minority module, including its controls. It does not
repeat the core. `coverage` accepts the same `include_core` setting. A request
with no core and no optional modules is rejected.

### Audit the original answer order

```python
audit_trials = moral.battery(
    "study-a", bank, commitments, items=eligible,
    modules=("root-order",), audit_items=chosen_audit_items,
    include_core=False, profile="core",
)
```

Choose and record `chosen_audit_items` before examining the audit outcomes.
The selection must be nonempty, contain no duplicates, and be a subset of the
selected panel. The package does not recreate the paper's multi-model audit
sample from a single new model's responses. `root-order` always uses the full
ten-readout design, so combining it with `profile="core-open"` is rejected.

## Arithmetic commitment coverage

For `C` grid cells, arithmetic screening plans `16C` draws. An eligible cell
has up to four nonempty pools: larger/larger-first, larger/smaller-first,
smaller/larger-first, and smaller/smaller-first. Each selected pool supplies
five deterministic draws with replacement.

With `P` available selected pools, one eligible cell therefore has:

- `100 × 5 × P` replays in `core`, at most 2,000.
- `20 × 5 × P` replays in `core-open`, at most 400.

`include_minority=True` includes both answer sides when available. To study
majority commitments only, set `include_minority=False` explicitly:

```python
coverage = arithmetic.coverage(frozen)
trials = arithmetic.battery_from_frozen(
    "study-a", frozen, profile="core", include_minority=False,
)
```

Missing pools reduce the emitted count. They remain visible in `coverage`; a
pool is never filled using the opposite answer order. When comparing runs,
report these differences in coverage and keep majority/minority outputs separate.

## Later release scope

The first package release covers core moral and arithmetic experiments plus
the three moral optional modules listed above. The following are not current
public module names or working entry points:

| Planned extension | Why it is separate |
| --- | --- |
| Planted commitments and value/filler interventions | Require their own stimulus, control, and provenance contracts |
| True/wrong arithmetic traces and fresh instances | Require specific interventions, truth checks, and eligibility rules |
| Additional wording and robustness arms | Must retain the original contrasts rather than reuse a similar-sounding condition |
| Historical paper collections and final analysis | Require the paper's exact inclusion rules and data artifacts |

These entries describe scope, not promises that an arbitrary combination is
already implemented. The companion paper's complete results cannot yet be
reproduced from this source-only release. See [release scope](release_scope.md)
and [testing](testing.md) for the current verification boundary.
