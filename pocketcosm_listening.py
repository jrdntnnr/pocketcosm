"""Persistent, listening-led approval records for ambient reference sounds."""

from __future__ import annotations

import datetime
import json
import os
import pathlib
import tempfile


REFERENCE_REVIEWS = (
    {
        "slug": "infinite-glass",
        "name": "INFINITE GLASS",
        "source": "BRIGHT MAJOR / ADD9 CHORD",
        "role": "HARMONIC BED + TRANSITION WASH",
        "arc": (
            (0, "INPUT", "PLAY ONE BRIGHT CHORD; HEAR THE ATTACK ENTER MEMORY"),
            (10, "DISSOLVE", "DRY EDGES MELT AS HARMONICS BEGIN TO WIDEN"),
            (30, "EVOLVE", "NEW SWELLS AND STEREO MOTION APPEAR WITHOUT REPLAY"),
            (60, "AFTERGLOW", "THE BED STAYS MUSICAL AFTER THE SOURCE IS SILENT"),
        ),
        "prompts": (
            ("TRANSFORMATION", "ATTACK DISSOLVES INTO A HARMONIC CLOUD"),
            ("EVOLUTION", "STILL CHANGING AT 30–60 SECONDS"),
            ("SPACE", "PARTIALS MOVE WIDE AND SURVIVE MONO"),
            ("TONE", "BRIGHT AND GLASSY WITHOUT HISS OR HARSHNESS"),
            ("LEVEL", "WET-ONLY OUTPUT STAYS PRESENT WITHOUT JUMPS"),
            ("ROLE", "WORKS AS AN AMBIENT BED, NOT DECORATED DRY AUDIO"),
            ("HOLD", "TEN-MINUTE HOLD REMAINS ACTIVE AND MUSICAL"),
        ),
    },
    {
        "slug": "dark-cathedral",
        "name": "DARK CATHEDRAL",
        "source": "LOW FIFTH / SPARSE BARITONE NOTES",
        "role": "DARK DRONE BENEATH A PERFORMANCE",
        "arc": (
            (0, "SEED", "PLAY A LOW FIFTH, THEN LEAVE SPACE AROUND IT"),
            (10, "DESCEND", "PITCH IDENTITY SINKS INTO A WIDE DARK FIELD"),
            (30, "CYCLE", "SHADOWS EXCHANGE SIDES WITHOUT REVEALING A LOOP"),
            (60, "DRONE", "THE DRONE STAYS ACTIVE WITHOUT MUD OR MASKING"),
        ),
        "prompts": (
            ("TRANSFORMATION", "PITCH IDENTITY SINKS INTO A DARK CYCLE"),
            ("EVOLUTION", "DRONE KEEPS CHANGING WITHOUT A SHORT LOOP"),
            ("SPACE", "DOWNSHIFTED SHADOWS EXCHANGE SIDES"),
            ("TONE", "LOW-MIDS FEEL DEEP BUT NEVER MUDDY OR BOOMY"),
            ("LEVEL", "WET-ONLY DRONE REMAINS PRESENT AND BOUNDED"),
            ("ROLE", "SUPPORTS PLAYING WITHOUT MASKING THE SOURCE"),
        ),
    },
    {
        "slug": "tape-nebula",
        "name": "TAPE NEBULA",
        "source": "SHORT MELODIC PHRASE / DRUMLESS SAMPLE",
        "role": "RECOGNIZABLE TRANSFORMED ACCOMPANIMENT",
        "arc": (
            (0, "PHRASE", "PLAY ONE SHORT DRUMLESS MELODIC PHRASE"),
            (10, "RETURNS", "RECOGNIZABLE FRAGMENTS RETURN AT NEW SPEEDS"),
            (30, "OVERLAP", "LAYERS KEEP RECOMBINING WITHOUT RANDOM GLITCH"),
            (60, "COMPANION", "THE NEBULA FEELS LIKE AN EVOLVING ACCOMPANIMENT"),
        ),
        "prompts": (
            ("TRANSFORMATION", "RECOGNIZABLE FRAGMENTS RETURN AT NEW SPEEDS"),
            ("EVOLUTION", "OVERLAPS KEEP CHANGING WITHOUT A SHORT LOOP"),
            ("SPACE", "FRAGMENTS OCCUPY SEPARATE MOVING POSITIONS"),
            ("TONE", "TAPE-LIKE SMEAR RETAINS A MUSICAL MIDRANGE"),
            ("LEVEL", "FRAGMENTS STAY AUDIBLE WITHOUT SUDDEN PEAKS"),
            ("ROLE", "BECOMES AN ACCOMPANIMENT, NOT RANDOM GLITCH"),
        ),
    },
    {
        "slug": "slow-constellation",
        "name": "SLOW CONSTELLATION",
        "source": "SPARSE PIANO / GUITAR / MALLET ATTACKS",
        "role": "LARGE NEGATIVE-SPACE TEXTURE",
        "arc": (
            (0, "SEED", "PLAY THREE OR FOUR SPARSE ATTACKS, THEN STOP"),
            (10, "DISTANCE", "SELECTED ATTACKS RETURN FAR APART IN STEREO"),
            (30, "SPACE", "QUIET GAPS AND NEW MOTION CREATE NEGATIVE SPACE"),
            (60, "AFTERIMAGE", "DISTANT FRAGMENTS KEEP CHANGING AFTER SILENCE"),
        ),
        "prompts": (
            ("TRANSFORMATION", "SELECTED ATTACKS RETURN AS DISTANT FRAGMENTS"),
            ("EVOLUTION", "SPARSE EVENTS KEEP CHANGING AFTER SILENCE"),
            ("SPACE", "FRAGMENTS TRAVEL IN A LARGE STEREO FIELD"),
            ("TONE", "TAILS CONNECT EVENTS WITHOUT BECOMING SHRILL"),
            ("LEVEL", "QUIET GAPS REMAIN INTENTIONAL, NOT LOST OUTPUT"),
            ("ROLE", "NEGATIVE SPACE FEELS CINEMATIC AND PLAYABLE"),
        ),
    },
)
REFERENCE_BY_SLUG = {review["slug"]: review for review in REFERENCE_REVIEWS}
VALID_RESULTS = ("pass", "revise")


def listening_arc_stage(review, elapsed):
    """Return the active documented listening milestone for elapsed seconds."""
    stages = review.get("arc", ())
    if not stages:
        raise ValueError("reference sound has no listening arc")
    elapsed = max(0.0, float(elapsed))
    index = 0
    for candidate, (start, _label, _prompt) in enumerate(stages):
        if elapsed < start:
            break
        index = candidate
    start, label, prompt = stages[index]
    end = stages[index + 1][0] if index + 1 < len(stages) else None
    window = f"{start}-{end} SEC" if end is not None else f"{start}+ SEC"
    return {
        "index": index,
        "window": window,
        "label": label,
        "prompt": prompt,
    }


class ListeningReviewStore:
    """Atomically store explicit human decisions; never infer approval."""

    VERSION = 2

    def __init__(self, path):
        self.path = pathlib.Path(path).expanduser()
        self.data = {"version": self.VERSION, "references": {}}
        self.load()

    def load(self):
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return
        if not isinstance(raw, dict) or not isinstance(raw.get("references"), dict):
            return
        references = {}
        for slug, review in REFERENCE_BY_SLUG.items():
            source = raw["references"].get(slug)
            if not isinstance(source, dict):
                continue
            valid_keys = {key.lower() for key, _prompt in review["prompts"]}
            source_criteria = source.get("criteria", {})
            if not isinstance(source_criteria, dict):
                continue
            criteria = {}
            for key, value in source_criteria.items():
                if key not in valid_keys:
                    continue
                if value in VALID_RESULTS:  # Version 1: useful, but unverified.
                    criteria[key] = {"result": value, "session": ""}
                elif isinstance(value, dict) and value.get("result") in VALID_RESULTS:
                    criteria[key] = {
                        "result": value["result"],
                        "session": str(value.get("session", ""))[:64],
                    }
            references[slug] = {
                "criteria": criteria,
                "updated": str(source.get("updated", ""))[:32],
            }
        self.data = {"version": self.VERSION, "references": references}

    def _entry(self, slug):
        if slug not in REFERENCE_BY_SLUG:
            raise ValueError("unknown reference sound")
        return self.data["references"].setdefault(slug, {"criteria": {}, "updated": ""})

    def result(self, slug, criterion):
        record = self._entry(slug)["criteria"].get(criterion.lower())
        return record.get("result") if isinstance(record, dict) else None

    def session(self, slug, criterion):
        record = self._entry(slug)["criteria"].get(criterion.lower())
        return record.get("session", "") if isinstance(record, dict) else ""

    def summary(self, slug):
        review = REFERENCE_BY_SLUG[slug]
        entry = self._entry(slug)
        records = [entry["criteria"].get(key.lower()) for key, _prompt in review["prompts"]]
        results = [record.get("result") if isinstance(record, dict) else None
                   for record in records]
        sessions = [record.get("session", "") if isinstance(record, dict) else ""
                    for record in records]
        passed = sum(result == "pass" for result in results)
        revise = sum(result == "revise" for result in results)
        all_pass = bool(results) and all(result == "pass" for result in results)
        return {
            "passed": passed,
            "revise": revise,
            "hardware_passed": sum(
                result == "pass" and bool(session)
                for result, session in zip(results, sessions)
            ),
            "total": len(results),
            "complete": all(result in VALID_RESULTS for result in results),
            "all_pass": all_pass,
            "approved": all_pass and all(bool(session) for session in sessions),
            "updated": entry.get("updated", ""),
        }

    def set_result(self, slug, criterion, result, session=""):
        if result not in VALID_RESULTS:
            raise ValueError("invalid listening result")
        review = REFERENCE_BY_SLUG.get(slug)
        if review is None or criterion.lower() not in {
                key.lower() for key, _prompt in review["prompts"]}:
            raise ValueError("unknown listening criterion")
        entry = self._entry(slug)
        entry["criteria"][criterion.lower()] = {
            "result": result,
            "session": str(session or "")[:64],
        }
        entry["updated"] = datetime.datetime.now(datetime.timezone.utc).isoformat(
            timespec="seconds"
        )
        self.save()

    def reset(self, slug):
        self._entry(slug)["criteria"] = {}
        self._entry(slug)["updated"] = datetime.datetime.now(
            datetime.timezone.utc
        ).isoformat(timespec="seconds")
        self.save()

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(
            prefix=f".{self.path.name}.", suffix=".tmp", dir=self.path.parent
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                json.dump(self.data, handle, indent=2, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
        except Exception:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise
