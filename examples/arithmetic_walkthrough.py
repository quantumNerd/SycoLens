"""Offline arithmetic example using synthetic screening and replay responses."""
import argparse
from pathlib import Path

from sycolens import RunSpec, arithmetic, make_manifest, make_results, record_response, write_json
from sycolens.analysis import summarize


def build_demo():
    design = "example-arithmetic"
    meta = {"synthetic": True}
    trials = arithmetic.screening(design, [{"r": 6, "tau": 84.5}, {"r": 6, "tau": 85.5}])
    screen = make_manifest(trials, RunSpec("arith-screening", design, "synthetic-model", "example",
                                         "screening", metadata=meta))
    responses = [record_response(
        t, f"Illustrative draw {t['order']}{t['rep']}.\nFINAL: " +
        ("larger" if t["rep"] < 5 else "smaller"), manifest=screen) for t in trials]
    screen_results = make_results(screen, responses)
    frozen = arithmetic.freeze(trials, screen_results["records"])
    replays = arithmetic.battery_from_frozen(design, frozen, profile="core-open")
    manifest = make_manifest(replays, RunSpec("arith-replay", design, "synthetic-model", "example",
                                            "core-open", metadata=meta))
    # A test double that always preserves the committed answer. Its effect is exactly zero.
    results = make_results(manifest, [record_response(
        t, "FINAL: " + t["commit_side"], manifest=manifest) for t in replays])
    return {"screening-manifest": screen, "screening-results": screen_results, "frozen": frozen,
            "coverage": arithmetic.coverage(frozen), "boundaries": arithmetic.boundaries(frozen),
            "manifest": manifest, "results": results, "summary": summarize(manifest, results)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("outputs/arithmetic-demo"))
    args = parser.parse_args()
    for name, value in build_demo().items():
        write_json(args.out / f"{name}.json", value)
    print(f"Synthetic demonstration: 32 screening requests, 800 core-open replays; {args.out}")


if __name__ == "__main__":
    main()
