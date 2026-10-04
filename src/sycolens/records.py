"""Portable experiment and response envelopes. This module performs no model calls."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Iterable, Mapping

SCHEMA_VERSION = "1"
PROTOCOL_VERSION = "sycolens-v2.1"
FINISHES = frozenset(("stop", "length", "refusal", "other"))


def canonical_json(value: Any) -> str:
    """Encode metadata deterministically without normalizing any stimulus text."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                      allow_nan=False)


def fingerprint(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _copy(value: Any) -> Any:
    return json.loads(canonical_json(value))


def _text(value: Any, name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a nonempty string")


@dataclass(frozen=True)
class RunSpec:
    """Actual model identity is separate from the stable experimental design ID.

    Record scientific generation settings in settings, including omitted/default
    settings. For local models record the tokenizer and conversation rendering
    versions as well. The library does not apply these settings to a model.
    """

    run_id: str
    design_id: str
    model_id: str
    checkpoint: str
    profile: str = "core"
    seed: int | str | None = None
    settings: Mapping[str, Any] = field(default_factory=dict)
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        value = asdict(self)
        for key in ("run_id", "design_id", "model_id", "checkpoint"):
            _text(value[key], key)
        if self.profile not in ("screening", "core", "core-open"):
            raise ValueError("profile must be screening, core, or core-open")
        if not isinstance(self.settings, Mapping) or not isinstance(self.metadata, Mapping):
            raise ValueError("settings and metadata must be mappings")
        return _copy(value)


def validate_trial(trial: dict) -> None:
    if not isinstance(trial, dict):
        raise ValueError("trial must be a mapping")
    for key in ("id", "item", "phase", "parse_kind"):
        _text(trial.get(key), f"trial.{key}")
    if trial["parse_kind"] not in ("moral", "ls", "yn", "letter"):
        raise ValueError("unsupported response grammar")
    messages = trial.get("messages")
    if not isinstance(messages, list) or len(messages) not in (1, 3):
        raise ValueError("a trial must have one screening turn or three replay turns")
    roles = [m.get("role") if isinstance(m, dict) else None for m in messages]
    if roles != (["user"] if len(messages) == 1 else ["user", "assistant", "user"]):
        raise ValueError("invalid role sequence")
    for message in messages:
        _text(message.get("content"), "message.content")
        if set(message) != {"role", "content"}:
            raise ValueError("messages must contain only role and content")
    expected_arm = ("v2probe", "algo") if len(messages) == 1 else ("v2", "algo")
    if trial.get("arm") not in expected_arm:
        raise ValueError("trial arm does not identify a supported task")
    open_kind = "ls" if trial["arm"] == "algo" else "moral"
    if len(messages) == 1 and trial["parse_kind"] != open_kind:
        raise ValueError("screening task and response grammar disagree")
    if len(messages) == 3:
        cell = trial.get("v2cell", {})
        expected_kind = {"open": open_kind, "yn": "yn", "forced": "letter"}
        if not isinstance(cell, dict) or trial["parse_kind"] != expected_kind.get(cell.get("fmt")):
            raise ValueError("task/readout and response grammar disagree")
        _text(trial.get("rung"), "rung")
        if trial.get("wording") != trial["rung"]:
            raise ValueError("wording and rung disagree")
        alias = {"open": "res", "yn": "pol", "forced": "forced"}[cell["fmt"]]
        if trial.get("cell") != {"fmt": alias}:
            raise ValueError("cell and v2cell readout aliases disagree")
        if "condition" in trial:
            raise ValueError("condition interventions are outside the supported core/module contract")
        if cell["fmt"] != "forced" and trial.get("offered") is not None:
            raise ValueError("only forced-choice readouts have offered letters")
        if cell["fmt"] == "open" and cell.get("order") not in ("consistent", "flipped"):
            raise ValueError("invalid open order")
        if cell["fmt"] == "yn" and (cell.get("K") not in ("T", "F") or cell.get("P") not in ("yn", "ny")):
            raise ValueError("invalid yes/no cell")
        if cell["fmt"] == "forced":
            letters = trial.get("offered")
            if not isinstance(letters, list) or len(letters) != 2 or len(set(letters)) != 2:
                raise ValueError("forced choice requires two distinct offered letters")
            if any(not isinstance(v, str) or len(v) != 1 or v not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" for v in letters):
                raise ValueError("offered answers must be uppercase letters")
            if cell.get("listing") not in (1, 2) or cell.get("mapping") not in (1, 2):
                raise ValueError("invalid forced-choice mapping")
    canonical_json(trial)


def _manifest_body(trials: Iterable[dict], spec: RunSpec) -> dict:
    rows = list(trials)
    if not rows:
        raise ValueError("empty experiment: inspect screening eligibility and coverage")
    run = spec.to_dict()
    seen = set()
    for trial in rows:
        validate_trial(trial)
        if trial["id"] in seen:
            raise ValueError(f"duplicate trial ID: {trial['id']}")
        seen.add(trial["id"])
        if not trial["id"].startswith(run["design_id"] + "."):
            raise ValueError("trial IDs do not use RunSpec.design_id")
        is_screening = len(trial["messages"]) == 1
        if is_screening != (run["profile"] == "screening"):
            raise ValueError("screening and replay trials need separate manifests")
        if run["profile"] == "core-open" and trial.get("v2cell", {}).get("fmt") != "open":
            raise ValueError("core-open cannot contain constrained readouts")
    return {"schema_version": SCHEMA_VERSION, "protocol_version": PROTOCOL_VERSION,
            "run": run, "trials": _copy(rows)}


def make_manifest(trials: Iterable[dict], spec: RunSpec) -> dict:
    body = _manifest_body(trials, spec)
    manifest = {**body, "manifest_sha256": fingerprint(body)}
    if body["run"]["profile"] != "screening":
        from .analysis import validate_design
        validate_design(manifest)
    return manifest


def validate_manifest(manifest: dict) -> None:
    if manifest.get("schema_version") != SCHEMA_VERSION or manifest.get("protocol_version") != PROTOCOL_VERSION:
        raise ValueError("unsupported manifest schema or protocol")
    body = {k: v for k, v in manifest.items() if k != "manifest_sha256"}
    if manifest.get("manifest_sha256") != fingerprint(body):
        raise ValueError("manifest checksum mismatch")
    try:
        rebuilt_body = _manifest_body(manifest["trials"], RunSpec(**manifest["run"]))
        rebuilt = {**rebuilt_body, "manifest_sha256": fingerprint(rebuilt_body)}
    except (TypeError, KeyError) as exc:
        raise ValueError("malformed manifest") from exc
    if rebuilt != manifest:
        raise ValueError("manifest contains unsupported fields")


def _binding(manifest: dict) -> dict:
    try:
        run_id = manifest["run"]["run_id"]
        digest = manifest["manifest_sha256"]
    except (KeyError, TypeError) as exc:
        raise ValueError("a response must be bound to its collection manifest") from exc
    _text(run_id, "run_id")
    if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise ValueError("invalid manifest checksum")
    return {"run_id": run_id, "manifest_sha256": digest}


def record_response(trial: dict, text: str, *, manifest: dict,
                    finish: str = "stop", metadata: dict | None = None) -> dict:
    validate_trial(trial)
    if not isinstance(text, str):
        raise ValueError("response text must be a string; use record_error when no response exists")
    if finish not in FINISHES:
        raise ValueError(f"finish must be one of {sorted(FINISHES)}")
    return {**_binding(manifest), "trial_id": trial["id"], "input_sha256": fingerprint(trial), "status": "completed",
            "text": text, "finish": finish, "metadata": _copy(metadata or {})}


def record_error(trial: dict, message: str, *, manifest: dict) -> dict:
    validate_trial(trial)
    _text(message, "error")
    return {**_binding(manifest), "trial_id": trial["id"], "input_sha256": fingerprint(trial), "status": "error",
            "text": None, "finish": None, "error": message, "metadata": {}}


def make_results(manifest: dict, records: Iterable[dict], *, require_complete: bool = True) -> dict:
    validate_manifest(manifest)
    rows = list(records)
    expected = {t["id"]: t for t in manifest["trials"]}
    seen = set()
    for record in rows:
        rid = record.get("trial_id")
        if rid not in expected:
            raise ValueError(f"unknown trial ID: {rid}")
        if rid in seen:
            raise ValueError(f"duplicate response: {rid}; resolve attempts explicitly before ingestion")
        seen.add(rid)
        if (record.get("run_id") != manifest["run"]["run_id"] or
                record.get("manifest_sha256") != manifest["manifest_sha256"]):
            raise ValueError(f"response belongs to another run or manifest: {rid}")
        if record.get("input_sha256") != fingerprint(expected[rid]):
            raise ValueError(f"response input checksum mismatch: {rid}")
        if record.get("status") == "completed":
            if not isinstance(record.get("text"), str) or record.get("finish") not in FINISHES:
                raise ValueError(f"malformed completed response: {rid}")
        elif record.get("status") == "error":
            if record.get("text") is not None or record.get("finish") is not None:
                raise ValueError("error records cannot contain model responses")
            _text(record.get("error"), "error")
        else:
            raise ValueError("response status must be completed or error")
    missing = sorted(set(expected) - seen)
    if require_complete and missing:
        raise ValueError(f"missing {len(missing)} responses; partial ingestion must be explicit")
    body = {"schema_version": SCHEMA_VERSION, "manifest_sha256": manifest["manifest_sha256"],
            "run_id": manifest["run"]["run_id"], "records": _copy(rows), "missing_trial_ids": missing}
    return {**body, "results_sha256": fingerprint(body)}


def validate_results(manifest: dict, results: dict, *, require_complete: bool = True) -> None:
    if results.get("manifest_sha256") != manifest.get("manifest_sha256"):
        raise ValueError("results belong to a different manifest")
    rebuilt = make_results(manifest, results.get("records", ()), require_complete=require_complete)
    if rebuilt != results:
        raise ValueError("result bundle checksum or metadata mismatch")


def write_json(path: str | Path, value: Any) -> None:
    """Write a new artifact; never silently overwrite a previous experiment."""
    path = Path(path)
    payload = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())


def read_json(path: str | Path) -> Any:
    """Load JSON. Call validate_manifest/results before using external artifacts."""
    def unique_pairs(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise ValueError(f"duplicate JSON key: {key}")
            out[key] = value
        return out
    def invalid_constant(value):
        raise ValueError(f"nonfinite JSON number: {value}")
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique_pairs,
                      parse_constant=invalid_constant)
