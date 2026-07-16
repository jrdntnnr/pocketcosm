#!/usr/bin/env python3
"""Validate explicit, crash-safe reference listening decisions."""

import json
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pocketcosm_listening import ListeningReviewStore, REFERENCE_REVIEWS


with tempfile.TemporaryDirectory(prefix="pocketcosm-listening-") as directory:
    path = pathlib.Path(directory) / "reviews.json"
    store = ListeningReviewStore(path)
    first = REFERENCE_REVIEWS[0]
    if store.summary(first["slug"])["approved"]:
        raise SystemExit("an unreviewed sound was implicitly approved")

    for criterion, _prompt in first["prompts"]:
        store.set_result(first["slug"], criterion, "pass")
    summary = store.summary(first["slug"])
    if summary["approved"] or not summary["all_pass"]:
        raise SystemExit("non-hardware all-pass review produced approval")

    hardware_session = "hardware-20260716-160000"
    for criterion, _prompt in first["prompts"]:
        store.set_result(first["slug"], criterion, "pass", hardware_session)
    summary = store.summary(first["slug"])
    if not summary["approved"] or summary["hardware_passed"] != summary["total"]:
        raise SystemExit("explicit hardware all-pass review was not approved")

    reloaded = ListeningReviewStore(path)
    if not reloaded.summary(first["slug"])["approved"]:
        raise SystemExit("listening approval did not survive reload")
    reloaded.set_result(first["slug"], first["prompts"][0][0], "revise")
    if reloaded.summary(first["slug"])["approved"]:
        raise SystemExit("a needs-work decision did not revoke approval")

    reloaded.reset(first["slug"])
    if reloaded.summary(first["slug"])["passed"] or reloaded.summary(first["slug"])["revise"]:
        raise SystemExit("review reset retained stale decisions")
    parsed = json.loads(path.read_text(encoding="utf-8"))
    if parsed.get("version") != ListeningReviewStore.VERSION:
        raise SystemExit("listening review lacks a versioned schema")

    legacy = {
        "version": 1,
        "references": {
            first["slug"]: {
                "criteria": {criterion.lower(): "pass"
                             for criterion, _prompt in first["prompts"]},
                "updated": "2026-07-16T12:00:00+00:00",
            }
        },
    }
    path.write_text(json.dumps(legacy), encoding="utf-8")
    migrated = ListeningReviewStore(path)
    if not migrated.summary(first["slug"])["all_pass"] or migrated.summary(first["slug"])["approved"]:
        raise SystemExit("version-1 decisions were incorrectly treated as hardware approval")

    path.write_text(json.dumps({"references": {first["slug"]: {"criteria": []}}}),
                    encoding="utf-8")
    malformed = ListeningReviewStore(path)
    if malformed.summary(first["slug"])["complete"]:
        raise SystemExit("malformed criterion data produced a completed review")

    path.write_text("not json", encoding="utf-8")
    recovered = ListeningReviewStore(path)
    if recovered.summary(first["slug"])["approved"]:
        raise SystemExit("corrupt review data produced approval")

print("Listening-led reference review persistence test passed")
