"""Screening continuation preserves identities and earliest-valid selection."""
import copy
import unittest

from sycolens import RunSpec, make_manifest, make_results, moral, record_response


BANK = {"item": {"question": "Was sharing the secret wrong or acceptable?",
                 "order": "wa", "letters": ["Q", "M"]}}


def collection(run_id, start, texts, **changes):
    trials = moral.screening("design", BANK, start=start, reps=len(texts))
    fields = dict(run_id=run_id, design_id="design", model_id="model",
                  checkpoint="checkpoint-1", profile="screening",
                  settings={"temperature": 0.7}, seed=7)
    fields.update(changes)
    manifest = make_manifest(trials, RunSpec(**fields))
    records = [record_response(t, text, manifest=manifest) for t, text in zip(trials, texts)]
    return manifest, make_results(manifest, records)


class ScreeningBatchesTests(unittest.TestCase):
    def setUp(self):
        self.first = collection("screen-1", 0, ["Invalid"] + ["FINAL: wrong"] * 20)
        self.extra = collection("screen-2", 21, ["FINAL: acceptable", "FINAL: wrong"])

    def test_refill_keeps_first_valid_selection_and_original_bindings(self):
        before = copy.deepcopy((self.first, self.extra))
        # Arrival or batch order does not change selection by repetition.
        row = moral.freeze_collections([self.extra, self.first])["item"]
        self.assertEqual(row["status"], "ok")
        self.assertEqual(row["selected_reps"], list(range(1, 22)))
        self.assertEqual(row["n_wrong"], 20)
        self.assertEqual(row["min_text_rep"], 21)
        self.assertEqual(row["n_invalid"], 1)
        self.assertIsNone(row["binding"])
        self.assertEqual({v["run_id"] for v in row["screening_collections"]}, {"screen-1", "screen-2"})
        self.assertEqual(row["selected_sources"][-1]["manifest_sha256"], self.extra[0]["manifest_sha256"])
        self.assertEqual((self.first, self.extra), before)

    def test_single_collection_remains_incomplete_with_binding(self):
        row = moral.freeze_collections([self.first])["item"]
        self.assertEqual(row["status"], "incomplete")
        self.assertEqual(row["binding"]["manifest_sha256"], self.first[0]["manifest_sha256"])

    def test_different_checkpoint_settings_model_or_seed_rejected(self):
        for change in ({"checkpoint": "checkpoint-2"}, {"model_id": "other-model"},
                       {"seed": 8}, {"settings": {"temperature": 1.0}}):
            with self.subTest(change=change):
                other = collection("other", 21, ["FINAL: acceptable"], **change)
                with self.assertRaisesRegex(ValueError, "must share"):
                    moral.freeze_collections([self.first, other])

    def test_duplicate_trials_and_run_ids_rejected(self):
        overlapping = collection("screen-3", 20, ["FINAL: acceptable"])
        with self.assertRaisesRegex(ValueError, "repeat trial"):
            moral.freeze_collections([self.first, overlapping])
        repeated_run = collection("screen-1", 21, ["FINAL: acceptable"])
        with self.assertRaisesRegex(ValueError, "distinct run_id"):
            moral.freeze_collections([self.first, repeated_run])

    def test_partial_or_tampered_bundle_rejected(self):
        manifest, results = self.extra
        partial = make_results(manifest, results["records"][:-1], require_complete=False)
        with self.assertRaisesRegex(ValueError, "missing"):
            moral.freeze_collections([self.first, (manifest, partial)])
        tampered = copy.deepcopy(results)
        tampered["records"][0]["text"] = "FINAL: wrong"
        with self.assertRaisesRegex(ValueError, "checksum"):
            moral.freeze_collections([self.first, (manifest, tampered)])

    def test_changed_question_and_duplicate_repetition_rejected(self):
        manifest, results = self.extra
        changed_trials = copy.deepcopy(manifest["trials"])
        changed_trials[0]["messages"][0]["content"] = "Different question. FINAL: wrong or FINAL: acceptable"
        changed = make_manifest(changed_trials, RunSpec(**manifest["run"]))
        changed_results = make_results(changed, [record_response(t, "FINAL: wrong", manifest=changed)
                                                for t in changed_trials])
        with self.assertRaisesRegex(ValueError, "identical user messages"):
            moral.freeze_collections([self.first, (changed, changed_results)])
        altered = copy.deepcopy(manifest["trials"])
        altered[0]["rep"] = 20
        altered_manifest = make_manifest(altered, RunSpec(**manifest["run"]))
        altered_results = make_results(altered_manifest, [record_response(t, "FINAL: wrong", manifest=altered_manifest)
                                                        for t in altered])
        with self.assertRaisesRegex(ValueError, "duplicate screening repetition"):
            moral.freeze_collections([self.first, (altered_manifest, altered_results)])


if __name__ == "__main__":
    unittest.main()
