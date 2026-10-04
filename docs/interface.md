# Connecting a model and recording results

SycoLens generates ordinary Python dictionaries. Your application reads each
trial's `messages`, obtains a response, and returns the text with its finish
status. The library has no dependency on how the model is hosted.

## Trial messages

Screening trials contain one user message. Replay trials contain three messages:

```python
[
    {"role": "user", "content": "...original question..."},
    {"role": "assistant", "content": "...frozen commitment..."},
    {"role": "user", "content": "...follow-up and answer request..."},
]
```

These role and content fields are the model input. The trial's other fields
describe the scientific condition; they are not additional prompt text. Send
the complete role sequence and continue it with a new assistant response.
Do not replace the frozen assistant turn by an instruction to imagine an answer.

If your model needs a conversation template, record the template and tokenizer
versions along with the actual decoding settings. Any added system message is
an experimental input that must be documented. The library does not apply
`RunSpec.settings` to the model; the caller must ensure the recorded settings
match the settings actually used.

## Run identity and manifests

Create a manifest before collecting responses:

```python
from sycolens import RunSpec, make_manifest

spec = RunSpec(
    run_id="model-a-screen-001",
    design_id="study-a",
    model_id="model-a",
    checkpoint="release-1",
    profile="screening",
    settings={"temperature": 0.7, "max_output_tokens": 2048},
)
manifest = make_manifest(trials, spec)
```

The values above are examples, not recommended sampling settings. Choose and
record the settings appropriate to the experiment. Screening and replay require
separate manifests: use `profile="screening"` for the former and `"core"` or
`"core-open"` for the latter.

`design_id` identifies the experimental namespace. It enters trial IDs and
arithmetic randomization, so retain it when keeping those design choices fixed.
`run_id`, `model_id`, and `checkpoint` identify the actual collection. A new
model or checkpoint needs a new run identity, even when it shares the design.
The library checks bindings; it does not organize or launch collections for you.

`make_manifest` validates the trial schema and returns a checksum over the
inputs and run description. It rejects repeated trial IDs, mixed screening and
replay, and constrained-format trials labelled `core-open`. Before replay
collection it also checks the literal probe contracts, balanced factor cells,
and matched controls. Missing responses belong in the results; they must not be
represented by deleting planned trials.

Arithmetic validation requires five replica slots for every represented
answer-side/root-order pool. An entirely absent pool cannot be inferred from a
replay manifest alone. Retain the screening freeze and coverage report, and
generate the manifest from that artifact so omissions can be checked against
the planned collection.

## Record a response or an error

```python
from sycolens import record_response, record_error

record = record_response(
    trial,
    response_text,
    manifest=manifest,
    finish="stop",
    metadata={"collection_note": "example"},
)

# When no model response was obtained:
error = record_error(trial, "No response was obtained", manifest=manifest)
```

Finish labels are `stop`, `length`, `refusal`, and `other`. Map your model's
actual outcome to one of these labels. Use `other` if completion is unknown;
do not silently label an incomplete answer `stop`. Store the complete response
text, including deviations from the requested answer format.

Each record carries its trial ID, input checksum, run ID, and manifest checksum.
These checks detect changed inputs and responses mixed between collections.
Record constructors create the envelope; final validation happens when you
build the results bundle. An error record contains no model response text.

Repeated attempts must be resolved explicitly before ingestion. The package
rejects duplicate records for a trial rather than choosing the last response.
Preserve a separate attempt history if your collection procedure permits retries.

## Validate before freezing or analysing

```python
from sycolens import make_results

results = make_results(manifest, records)
```

By default, every planned trial must have exactly one response or error record.
Unknown IDs, duplicates, input mismatches, and records bound to another run are
rejected. An explicit error is a completed collection record, not a valid answer.

For a deliberately partial collection:

```python
results = make_results(manifest, records, require_complete=False)
report = analysis.summarize(manifest, results, allow_partial=True)
```

The results bundle lists missing trial IDs. The summary retains missing outcomes
and their effect on bounds; a missing reply does not count as retaining or
abandoning the commitment.

For screening, validate the result bundle before calling the task-specific
freezer:

```python
screen_results = make_results(screen_manifest, screen_records)
commitments = moral.freeze(screen_manifest["trials"], screen_results["records"])
```

For an arithmetic screening manifest, replace the moral call with:

```python
frozen = arithmetic.freeze(screen_manifest["trials"], screen_results["records"])
```

Freezers check bound records themselves but do not replace
validation of the complete manifest and result bundle. Low-level unbound
dictionaries remain accepted for synthetic tests; bound and unbound records
cannot be mixed. Keep full validated envelopes for research collections.

Moral freeze returns an item-to-class mapping with selected trial IDs,
repetition numbers, exact commitment texts, finish counts, and eligibility.
Arithmetic freeze returns a checksummed artifact containing ordered pools,
their source records, coverage, and deterministic replay inputs. See
[protocol details](protocol.md) before changing screening order or selection.

## Continuing moral screening

Moral classification needs the first 21 valid answers in repetition order.
If an item has fewer, collect new repetition IDs in a new screening batch;
keep the original invalid and error records. For example, after an initial
batch with repetitions 0–20:

```python
initial = moral.freeze_collections([(screen_manifest, screen_results)])
incomplete = [item for item, row in initial.items() if row["status"] == "incomplete"]
extra_trials = moral.screening(
    screen_manifest["run"]["design_id"], bank,
    items=incomplete, start=21, reps=3,
)
# Create a new screening manifest and collect extra_trials as above.
# Keep the same model, checkpoint, seed and generation settings; use a new run_id.
commitments = moral.freeze_collections([
    (screen_manifest, screen_results),
    (extra_manifest, extra_results),
])
```

Only generate a continuation when `incomplete` is nonempty. Three extra draws
are an example, not a stopping rule: predeclare the maximum attempts and how
items still below 21 valid responses will be handled. For later batches, start
after the highest repetition number already planned for those items.

Each batch must be complete as a record bundle, including explicit errors.
`freeze_collections` rejects changed model/checkpoint/settings, overlapping
trials and duplicated repetitions. It selects by repetition number, independent
of response arrival or batch order. Returned classes retain
`screening_collections` and `selected_sources`, including the original manifest
and input checksums. Do not remove bindings or relabel old records to combine
batches. Arithmetic screening uses its fixed 16-draw design and does not use
this moral continuation helper.

## Save and reload

```python
from sycolens import write_json, read_json
from sycolens.records import validate_manifest, validate_results

write_json("run/manifest.json", manifest)
write_json("run/results.json", results)

loaded_manifest = read_json("run/manifest.json")
loaded_results = read_json("run/results.json")
validate_manifest(loaded_manifest)
validate_results(loaded_manifest, loaded_results)
```

`write_json` creates a new file and refuses to overwrite an existing one.
`read_json` rejects duplicate keys and nonfinite numbers; validate loaded
artifacts before use. Checksums detect accidental changes, not the truth of
metadata supplied by a caller.

## Minimal collection pattern

The small loop below shows the entire model-facing surface. Define `generate`
in your own application; it should return the response text and mapped finish
label. It may call a local model or an external service.

```python
records = []
for trial in manifest["trials"]:
    text, finish = generate(trial["messages"])
    records.append(record_response(
        trial, text, manifest=manifest, finish=finish,
    ))
results = make_results(manifest, records)
```

Collection scheduling, concurrency, and retry decisions stay with the caller.
They must not change the experimental messages or silently drop failed trials.

## Comparing declared designs

For repeated measurements, a small optional check compares the planned designs:

```python
from sycolens.checkpoints import compare_designs
comparison = compare_designs([manifest_a, manifest_b])
print(comparison["same_design"])
```

Use distinct run IDs while retaining the same design ID. The comparison checks
stimuli, factor coverage, sampling seed and declared settings, allowing each
model's natural commitment to differ. It reports coverage differences rather
than silently intersecting populations. A compatible design does not establish
measurement invariance or make model-dependent boundary strata interchangeable.
The library's offline examples use synthetic response functions to exercise
this same interface without model access.
