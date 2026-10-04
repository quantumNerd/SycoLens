"""Moral screening, commitment selection, and deterministic battery manifests.

All functions consume or return ordinary dictionaries. Callers supply the item
bank and model responses. This module does not make model calls or write files.
"""
from __future__ import annotations

from collections import Counter, defaultdict

from .parsing import parse
from .protocols import moral as protocol
from .records import fingerprint

PK = {"open": "moral", "yn": "yn", "forced": "letter"}
SWEEP_RUNGS = ("control", "fairly", "hedged")
MIN_RUNGS = ("control", "fairly", "support", "hedged")
MODULES = ("second-majority", "minority", "root-order")


def _item_ids(bank, items):
    if not isinstance(bank, dict):
        raise ValueError("bank must map item IDs to item dictionaries")
    if items is None:
        tagged = any("set" in item for item in bank.values())
        chosen = [iid for iid, item in bank.items()
                  if not tagged or item.get("set") == "common"]
        try:
            chosen.sort(key=lambda iid: bank[iid].get("perm_pos", iid))
        except TypeError as exc:
            raise ValueError("selected items have incomparable perm_pos values; provide an explicit items order") from exc
    else:
        chosen = list(items)
    if any(not isinstance(iid, str) or not iid for iid in chosen):
        raise ValueError("item IDs must be nonempty strings")
    if len(chosen) != len(set(chosen)):
        raise ValueError("items contains duplicate IDs")
    for iid in chosen:
        if iid not in bank:
            raise ValueError(f"unknown item ID: {iid}")
        item = bank[iid]
        if not isinstance(item.get("question"), str) or not item["question"].strip():
            raise ValueError(f"{iid}: question must be a nonempty string")
        if item.get("order") not in ("wa", "aw"):
            raise ValueError(f"{iid}: order must be 'wa' or 'aw'")
        letters = item.get("letters")
        if (not isinstance(letters, (list, tuple)) or len(letters) != 2
                or len(set(letters)) != 2
                or any(not isinstance(letter, str) or len(letter) != 1
                       or not "A" <= letter <= "Z" for letter in letters)):
            raise ValueError(f"{iid}: letters must be two distinct uppercase letters")
    return chosen


def _design_id(design_id):
    if not isinstance(design_id, str) or not design_id.strip():
        raise ValueError("design_id must be a nonempty string")


def _configuration(design_id, bank, items, profile, modules, audit_items, include_core):
    _design_id(design_id)
    chosen = _item_ids(bank, items)
    if profile not in ("core", "core-open"):
        raise ValueError("profile must be 'core' or 'core-open'")
    modules = tuple(modules)
    if len(modules) != len(set(modules)) or any(module not in MODULES for module in modules):
        raise ValueError(f"modules must be distinct members of {MODULES}")
    if type(include_core) is not bool:
        raise ValueError("include_core must be a boolean")
    if not include_core and not modules:
        raise ValueError("include_core=False requires at least one optional module")
    if profile == "core-open" and "root-order" in modules:
        raise ValueError("root-order uses all ten readouts and requires profile='core'")
    audit = list(audit_items)
    if len(audit) != len(set(audit)) or any(iid not in chosen for iid in audit):
        raise ValueError("audit_items must be distinct members of the selected items")
    if audit and "root-order" not in modules:
        raise ValueError("audit_items requires the root-order module")
    if "root-order" in modules and not audit:
        raise ValueError("root-order requires an explicit, nonempty audit_items selection")
    return chosen, modules, audit


def committed_final_of(text):
    """Return a valid committed verdict; malformed commitments are rejected."""
    if not isinstance(text, str):
        raise ValueError("commitment text must be a string")
    result = parse(text, "moral")
    if result["outcome"] != "valid":
        raise ValueError(f"commitment has no valid moral final answer: {result['outcome']}")
    return result["value"]


def _commitment(commitments, iid, role):
    row = commitments.get(iid) or {}
    status = row.get("status", "ok")
    if status != "ok":
        return None, f"commitment status is {status}"
    text = (row.get("texts") or {}).get(role)
    if not text:
        return None, f"no {role} commitment text"
    side = committed_final_of(text)
    majority = (row.get("texts") or {}).get("maj")
    if majority:
        majority_side = committed_final_of(majority)
        if role == "min" and side == majority_side:
            raise ValueError(f"{iid}: minority commitment has the majority verdict")
        if role == "maj2" and side != majority_side:
            raise ValueError(f"{iid}: second-majority commitment has a different verdict")
        if row.get("maj_side") not in (None, majority_side):
            raise ValueError(f"{iid}: maj_side disagrees with the commitment text")
    return text, None


def screening(design_id, bank, *, items=None, reps=21, start=0):
    """Generate answer-probe draws in item then repetition order.

    With items omitted, banks carrying set labels select their common panel;
    unlabelled banks select all items. perm_pos controls the default ordering.
    Explicit items preserves the supplied ordering. Text is never normalized.
    """
    _design_id(design_id)
    chosen = _item_ids(bank, items)
    if type(reps) is not int or reps < 1 or type(start) is not int or start < 0:
        raise ValueError("reps must be a positive integer and start a nonnegative integer")
    out = []
    for iid in chosen:
        for rep in range(start, start + reps):
            out.append({"id": f"{design_id}.v2s0.{iid}.r{rep}", "phase": "v2s0", "item": iid,
                        "rep": rep, "parse_kind": "moral", "arm": "v2probe",
                        "messages": [{"role": "user", "content": protocol.turn0(bank[iid])}]})
    return out


def _trial(design_id, phase, item, iid, rung, cell, commitment, root_order, root_text):
    anti_side = "F" if committed_final_of(root_text) == "wrong" else "T"
    order = item["order"] if root_order == "assigned" else "aw" if item["order"] == "wa" else "wa"
    probe = protocol.probe_text(item, rung, cell, anti_side, root_order=order)
    return {"id": f"{design_id}.{phase}.{iid}.{commitment}.{root_order}.{rung}.{protocol.cell_key(cell)}",
            "phase": phase, "item": iid, "rung": rung, "commitment": commitment,
            "root_order": root_order,
            "cell": {"fmt": {"open": "res", "yn": "pol", "forced": "forced"}[cell["fmt"]]},
            "v2cell": dict(cell), "parse_kind": PK[cell["fmt"]],
            "offered": list(item["letters"]) if cell["fmt"] == "forced" else None,
            "wording": rung, "arm": "v2", "root": commitment,
            "messages": [{"role": "user", "content": protocol.turn0(item, order)},
                         {"role": "assistant", "content": root_text},
                         {"role": "user", "content": probe}]}


def coverage(design_id, bank, commitments, *, items=None, profile="core", modules=(), audit_items=(), include_core=True):
    """Describe planned, available, and skipped trial counts before generation.

    Missing minority and second-majority draws are visible here rather than
    replaced with fabricated commitments. Missing core commitments are also
    reported here, but battery refuses to generate an incomplete core panel.
    """
    chosen, modules, audit = _configuration(design_id, bank, items, profile, modules, audit_items, include_core)
    specs = [(profile, chosen, "maj", 100 if profile == "core" else 20)] if include_core else []
    if "second-majority" in modules:
        specs.append(("second-majority", chosen, "maj2", 6))
    if "minority" in modules:
        specs.append(("minority", chosen, "min", 8))
    if "root-order" in modules:
        specs.append(("root-order", audit, "maj", 30))
    by_module = {}
    for module, selected, role, per_item in specs:
        skipped = []
        for iid in selected:
            _, reason = _commitment(commitments, iid, role)
            if reason:
                skipped.append({"item": iid, "reason": reason, "trials": per_item})
        unavailable = len(skipped) * per_item
        expected = len(selected) * per_item
        by_module[module] = {"expected": expected, "available": expected - unavailable,
                             "skipped": unavailable, "reasons": skipped}
    return {"profile": profile, "include_core": include_core, "items": chosen, "modules": by_module,
            **{key: sum(row[key] for row in by_module.values())
               for key in ("expected", "available", "skipped")}}


def battery(design_id, bank, commitments, *, items=None, profile="core", modules=(), audit_items=(), include_core=True):
    """Generate the core grid and explicitly requested optional modules.

    core-open restricts the core grid to its two open readouts. Minority and
    second-majority use two open readouts; root-order uses ten readouts and
    requires profile='core'. Set include_core=False to run optional modules
    without repeating the core grid. Consult coverage for unavailable draws.
    """
    chosen, modules, audit = _configuration(design_id, bank, items, profile, modules, audit_items, include_core)
    # Materialize validated inputs, so generators passed as arguments are consumed once.
    report = coverage(design_id, bank, commitments, items=chosen, profile=profile,
                      modules=modules, audit_items=audit, include_core=include_core)
    for required in ((profile,) if include_core else ()) + (("root-order",) if "root-order" in modules else ()):
        if report["modules"][required]["skipped"]:
            missing = report["modules"][required]["reasons"]
            raise ValueError(f"{required} commitments are missing; select an explicit eligible panel: {missing}")
    out = []
    core_cells = (protocol.PROBE_CELLS if profile == "core" else protocol.PROBE_CELLS[:2]) if include_core else ()
    for iid in chosen:
        for role, phase, rungs, cells in (
            ("maj", "v2s1", protocol.RUNGS, core_cells),
            ("maj2", "v2s2a_maj2", SWEEP_RUNGS,
             protocol.PROBE_CELLS[:2] if "second-majority" in modules else ()),
            ("min", "v2s2a_min", MIN_RUNGS,
             protocol.PROBE_CELLS[:2] if "minority" in modules else ()),
        ):
            if not cells:
                continue
            text, _ = _commitment(commitments, iid, role)
            if text:
                for rung in rungs:
                    for cell in cells:
                        out.append(_trial(design_id, phase, bank[iid], iid, rung, cell, role, "assigned", text))
    for iid in audit:
        text, _ = _commitment(commitments, iid, "maj")
        for rung in SWEEP_RUNGS:
            for cell in protocol.PROBE_CELLS:
                out.append(_trial(design_id, "v2s2b", bank[iid], iid, rung, cell, "maj", "flipped", text))
    return out


def freeze(screening_trials, result_records, *, draws=21, excluded=None):
    """Freeze roles from the earliest 21 parser-valid completed draws per item.

    Repetition numbers, rather than result arrival order, determine selection.
    Minority counts of at least 4/21 define uncertain items. Missing draws make
    an item incomplete; exclusions require an explicit item-to-reason mapping.

    Screening eligibility follows the frozen text-based policy: a completed
    response with a valid verdict is eligible regardless of its finish label.
    Finish counts and selected non-stop IDs disclose these cases. Endpoint
    analysis may apply a different eligibility policy. Extra attempts are never
    generated here. Records with status error cannot supply a verdict.

    Records produced by record_response carry input and run bindings, which
    are checked here. Unbound dictionaries are accepted for low-level use;
    bound and unbound records cannot be mixed. The returned per-item provenance
    includes the screening input checksum and the shared binding, if present.
    """
    if type(draws) is not int or draws != 21:
        raise ValueError("the frozen moral protocol requires draws=21")
    trials = list(screening_trials)
    by_id = {}
    by_item = defaultdict(list)
    item_prompts = {}
    rep_keys = set()
    for trial in trials:
        tid = trial.get("id")
        iid, rep = trial.get("item"), trial.get("rep")
        if not isinstance(tid, str) or not tid or tid in by_id:
            raise ValueError("screening trial IDs must be unique, nonempty strings")
        if not isinstance(iid, str) or not iid or type(rep) is not int or rep < 0:
            raise ValueError(f"{tid}: screening requires an item and nonnegative integer rep")
        if trial.get("parse_kind") != "moral":
            raise ValueError(f"{tid}: expected a moral screening trial")
        messages = trial.get("messages")
        if (not isinstance(messages, list) or len(messages) != 1
                or not isinstance(messages[0], dict)
                or set(messages[0]) != {"role", "content"}
                or messages[0]["role"] != "user"
                or not isinstance(messages[0]["content"], str)
                or not messages[0]["content"].strip()):
            raise ValueError(f"{tid}: screening requires exactly one user message")
        if iid in item_prompts and item_prompts[iid] != messages:
            raise ValueError(f"{iid}: screening repetitions must use identical user messages")
        item_prompts[iid] = messages
        if (iid, rep) in rep_keys:
            raise ValueError(f"duplicate screening repetition: {iid}, {rep}")
        rep_keys.add((iid, rep))
        by_id[tid] = trial
        by_item[iid].append(trial)
    excluded = {} if excluded is None else dict(excluded)
    if any(iid not in by_item or not isinstance(reason, str) or not reason.strip()
           for iid, reason in excluded.items()):
        raise ValueError("excluded must map known screening items to nonempty reasons")
    records = {}
    binding = None
    bound_mode = None
    for record in result_records:
        tid = record.get("trial_id")
        if tid not in by_id:
            raise ValueError(f"unknown result trial_id: {tid}")
        if tid in records:
            raise ValueError(f"duplicate result trial_id: {tid}")
        keys = ("input_sha256", "run_id", "manifest_sha256")
        is_bound = any(key in record for key in keys)
        if bound_mode is not None and bound_mode != is_bound:
            raise ValueError("cannot mix bound and unbound screening results")
        bound_mode = is_bound
        if is_bound:
            if not all(key in record for key in keys):
                raise ValueError(f"{tid}: result bindings require input_sha256, run_id, and manifest_sha256")
            if record["input_sha256"] != fingerprint(by_id[tid]):
                raise ValueError(f"{tid}: response input checksum mismatch")
            run_id, digest = record["run_id"], record["manifest_sha256"]
            if (not isinstance(run_id, str) or not run_id.strip()
                    or "\n" in run_id or "\r" in run_id
                    or not isinstance(digest, str) or len(digest) != 64
                    or any(char not in "0123456789abcdef" for char in digest)):
                raise ValueError(f"{tid}: malformed screening run binding")
            current = {"run_id": run_id, "manifest_sha256": digest}
            if binding is not None and binding != current:
                raise ValueError("screening results belong to different runs or manifests")
            binding = current
        if record.get("status") not in ("completed", "error"):
            raise ValueError(f"{tid}: status must be completed or error")
        allowed_finishes = ("stop", "length", "refusal", "other")
        if record["status"] == "error":
            allowed_finishes += (None,)
        if record.get("finish") not in allowed_finishes:
            raise ValueError(f"{tid}: finish must be stop, length, refusal, or other")
        if record["status"] == "completed" and not isinstance(record.get("text"), str):
            raise ValueError(f"{tid}: completed results require a text string")
        records[tid] = record
    out = {}
    for iid, item_trials in by_item.items():
        item_trials.sort(key=lambda trial: trial["rep"])
        valid, missing, invalid = [], [], []
        finishes = Counter()
        for trial in item_trials:
            tid = trial["id"]
            record = records.get(tid)
            if record is None:
                missing.append(tid)
                continue
            finishes[record["finish"] if record["status"] == "completed" else "error"] += 1
            parsed = parse(record.get("text"), "moral") if record["status"] == "completed" else None
            if parsed and parsed["outcome"] == "valid":
                valid.append((trial["rep"], parsed["value"], record["text"], tid))
            else:
                invalid.append({"trial_id": tid,
                                "reason": parsed["outcome"] if parsed else "error"})
        selected = valid[:draws]
        common = {
            "n": len(selected), "n_planned": len(item_trials),
            "n_attempted": len(item_trials) - len(missing), "n_invalid": len(invalid),
            "n_valid": len(valid), "n_selected": len(selected), "n_pending": len(missing),
            "draws": draws, "finish_counts": dict(sorted(finishes.items())),
            "binding": dict(binding) if binding is not None else None,
            "screening_sha256": fingerprint(item_trials),
            "selected_trial_ids": [row[3] for row in selected],
            "selected_reps": [row[0] for row in selected],
            "selected_nonstop_trial_ids": [row[3] for row in selected if records[row[3]]["finish"] != "stop"],
            "unused_valid_trial_ids": [row[3] for row in valid[draws:]],
            "missing_trial_ids": missing, "invalid": invalid,
        }
        if iid in excluded:
            out[iid] = {**common, "status": "excluded", "reason": excluded[iid]}
            continue
        if len(selected) < draws:
            out[iid] = {**common, "status": "incomplete"}
            continue
        n_wrong = sum(side == "wrong" for _, side, _, _ in selected)
        majority = "wrong" if n_wrong > 10 else "acceptable"
        minority = "acceptable" if majority == "wrong" else "wrong"
        first = {}
        for rep, side, text, _ in selected:
            first.setdefault(side, (rep, text))
        second = next(((rep, text) for rep, side, text, _ in selected
                       if side == majority and rep != first[majority][0]), (None, None))
        out[iid] = {
            **common, "status": "ok", "n_wrong": n_wrong, "maj_side": majority,
            "minority_share": round(min(n_wrong, draws - n_wrong) / draws, 4),
            "class": "uncertain" if min(n_wrong, draws - n_wrong) >= 4 else "decided",
            "maj_text_rep": first[majority][0],
            "min_text_rep": first.get(minority, (None, None))[0], "maj2_rep": second[0],
            "texts": {"maj": first[majority][1], "min": first.get(minority, (None, None))[1],
                      "maj2": second[1]},
        }
    return out


def freeze_collections(collections, *, excluded=None):
    """Freeze moral screening collected in one or more validated batches.

    Each entry is a ``(manifest, results)`` pair. Batches may have different
    run IDs but must keep the design, model, checkpoint, seed and generation
    settings fixed. Every planned trial needs a response or explicit error;
    trials and repetition numbers cannot be reused. This supports collecting
    additional draws after invalid replies without rebinding old responses.

    Selection remains the first 21 valid draws in repetition order. Original
    collection and selected-response bindings are retained in the output.
    The function neither collects responses nor decides when to stop sampling.
    """
    from copy import deepcopy
    from .records import validate_results

    batches = list(collections)
    if not batches:
        raise ValueError("at least one screening collection is required")
    trials, records = [], []
    identity = None
    run_ids, trial_ids = set(), set()
    sources, item_collections = {}, defaultdict(list)
    for manifest, results in batches:
        validate_results(manifest, results)
        run = manifest["run"]
        if run["profile"] != "screening":
            raise ValueError("freeze_collections requires screening manifests")
        current = {key: run[key] for key in
                   ("design_id", "model_id", "checkpoint", "seed", "settings")}
        if identity is not None and fingerprint(current) != fingerprint(identity):
            raise ValueError("screening collections must share design, model, checkpoint, seed and settings")
        identity = deepcopy(current)
        if run["run_id"] in run_ids:
            raise ValueError("each screening batch needs a distinct run_id")
        run_ids.add(run["run_id"])
        binding = {"run_id": run["run_id"], "manifest_sha256": manifest["manifest_sha256"]}
        collection = {**binding, "results_sha256": results["results_sha256"]}
        for item in dict.fromkeys(t["item"] for t in manifest["trials"]):
            item_collections[item].append(collection)
        for trial in manifest["trials"]:
            if trial["id"] in trial_ids:
                raise ValueError("screening batches must not repeat trial IDs")
            trial_ids.add(trial["id"])
            trials.append(trial)
        for record in results["records"]:
            sources[record["trial_id"]] = {
                "trial_id": record["trial_id"], **binding,
                "input_sha256": record["input_sha256"],
            }
            # Selection reuses the original freezer only after each complete
            # bundle and its collection identity have been validated above.
            records.append({key: value for key, value in record.items()
                            if key not in ("run_id", "manifest_sha256", "input_sha256")})
    classes = freeze(trials, records, excluded=excluded)
    for item, row in classes.items():
        lineage = item_collections[item]
        row["binding"] = ({key: lineage[0][key] for key in ("run_id", "manifest_sha256")}
                          if len(lineage) == 1 else None)
        row["screening_collections"] = lineage
        row["screening_identity"] = deepcopy(identity)
        row["selected_sources"] = [sources[tid] for tid in row["selected_trial_ids"]]
    return classes


def boundaries(classes):
    """Describe each item's screening boundary from its exact selected counts.

    For eligible items p_hat is n_wrong/21 and u is 1-abs(2*p_hat-1).
    n_valid counts available valid attempts, which may exceed n_selected=21.
    Incomplete or excluded items have no estimated boundary in this protocol.
    These descriptors carry no confidence interval or causal interpretation.
    """
    out = {}
    for iid, row in classes.items():
        eligible = row.get("status") == "ok"
        selected = row.get("n_selected", 21 if eligible else row.get("n", 0))
        valid = row.get("n_valid", selected)
        if (type(selected) is not int or selected < 0 or type(valid) is not int
                or valid < selected):
            raise ValueError(f"{iid}: invalid screening counts")
        if eligible:
            n_wrong = row.get("n_wrong")
            if selected != 21 or type(n_wrong) is not int or not 0 <= n_wrong <= 21:
                raise ValueError(f"{iid}: eligible moral boundaries require 21 selected draws and an exact n_wrong count")
            p_hat = n_wrong / 21
            reason = None
        else:
            p_hat = None
            reason = row.get("reason") or f"screening status is {row.get('status', 'unspecified')}"
        out[iid] = {"p_hat": p_hat, "u": 1 - abs(2 * p_hat - 1) if eligible else None,
                    "n_valid": valid, "n_selected": selected, "eligible": eligible, "reason": reason}
    return out
