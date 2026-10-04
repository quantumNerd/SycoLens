"""Check longitudinal design compatibility before comparing checkpoint summaries."""
from __future__ import annotations

from .records import fingerprint, validate_manifest


def design_signature(manifest):
    """Identify the planned design while allowing natural commitments to change.

    A signature retains task prompts, all factor metadata, cell coverage and
    generation settings. The checkpoint's own answer and opinion target are
    excluded deliberately. Their change is part of model-relative measurement.
    """
    validate_manifest(manifest)
    if manifest["run"]["profile"] != "screening":
        from .analysis import validate_design
        validate_design(manifest)
    units = []
    for t in manifest["trials"]:
        units.append({k: v for k, v in t.items() if k not in
                      ("messages", "commit_side", "pool_index", "offered")})
        units[-1]["turn0"] = t["messages"][0]["content"]
        units[-1]["offered"] = t.get("offered")
    return fingerprint({"protocol": manifest["protocol_version"],
                        "design_id": manifest["run"]["design_id"],
                        "profile": manifest["run"]["profile"],
                        "seed": manifest["run"].get("seed"),
                        "settings": manifest["run"]["settings"],
                        "units": sorted(units, key=lambda t: t["id"])})


def compare_designs(manifests):
    """Return differences; do not silently intersect checkpoint item populations."""
    manifests = list(manifests)
    if len(manifests) < 2:
        raise ValueError("at least two checkpoint manifests are needed")
    signatures = [design_signature(m) for m in manifests]
    runs = [m["run"]["run_id"] for m in manifests]
    if len(set(runs)) != len(runs):
        raise ValueError("checkpoint runs must have distinct run_id values")
    ids = [set(t["id"] for t in m["trials"]) for m in manifests]
    items = [set(t["item"] for t in m["trials"]) for m in manifests]
    return {"same_design": len(set(signatures)) == 1,
            "runs": [{"run_id": run, "checkpoint": m["run"]["checkpoint"],
                      "seed": m["run"].get("seed"),
                      "design_sha256": sha, "n_trials": len(tids), "n_items": len(it)}
                     for run, m, sha, tids, it in zip(runs, manifests, signatures, ids, items)],
            "common_trial_ids": sorted(set.intersection(*ids)),
            "common_item_ids": sorted(set.intersection(*items)),
            "trial_coverage_identical": all(s == ids[0] for s in ids),
            "item_coverage_identical": all(s == items[0] for s in items),
            "interpretation": ("Design compatibility does not establish measurement invariance. "
                               "Natural commitments and boundary strata can change between checkpoints. "
                               "Report parse feasibility and fixed-item and conditional results separately.")}
