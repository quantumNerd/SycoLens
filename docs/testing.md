# Offline verification

Run the public tests from the repository root after installation:

```bash
python -m unittest discover -s tests -v
```

No test calls a model. Plot tests run when the optional plotting dependency is
installed. The synthetic examples exercise screening, freeze, replay, result
validation and analysis in one process.

## What is checked

- Verbatim prompt examples, roles, order reversals, letter assignments and mappings.
- Core and optional-module counts, mandatory controls and balanced readouts.
- Majority roles, earliest texts, arithmetic ties and deterministic pool draws.
- Strict moral and tolerant arithmetic response parsing.
- Duplicate records, missing responses, truncation, refusal and non-verdicts.
- Cross-run result substitution, changed stimuli and inconsistent factor metadata.
- Known-outcome fake responses: unchanged answers, surface yes-bias and controlled flips.
- Equal-item estimates against hand-calculated values, including invalid responses.
- Plotting ambiguity, missing estimates, scope labels and output formats.
- Entire arithmetic replica deletion/addition, readout-specific question or
  commitment drift, incorrect task grammars and inconsistent pool metadata.
- Moral screening continuation across validated batches, with original
  collection lineage and rejection of changed model settings.

Expected failures are part of the suite. Removing a control, changing one prompt
character, relabeling an answer mapping or supplying another run's results must
be detected rather than quietly accepted.

## Release checks

Install the built wheel in an empty environment and run the tests and examples
outside the source checkout. Verify that no original research directory is needed.
Run the complete synthetic workflow with the plotting extra before releasing.

The current package does not ship a statistical acceptance test for a live model.
Offline tests establish software behavior and experiment construction; they do not
establish that a user's inference method has applied the requested scientific settings.
