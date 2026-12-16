#!/usr/bin/env python3
"""Summarise a frozen WP1 schedule and manually normalised E2 observations."""
import argparse
from collections import Counter
import csv
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

KEY = ("run_id", "attempt_id")
SCHEDULE = (*KEY, "variant_id")
OBSERVATIONS = (
    *KEY, "clock_id", "response", "request_ns", "response_ns", "effect_ns",
    "effect_observer", "request_ref", "response_ref", "effect_ref",
)
RESPONSES = {"ack", "failure", "timeout", "not_sent"}
OBSERVERS = {"du_grants", "ue_grants", "ue_throughput", "kpm"}


def read_table(path, columns):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != list(columns):
            raise ValueError(f"{path.name}: expected columns {', '.join(columns)}")
        rows = {}
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"{path.name}:{reader.line_num}: wrong number of fields")
            row = {name: value.strip() for name, value in row.items()}
            key = tuple(row[column] for column in KEY)
            if "" in key or key in rows:
                raise ValueError(f"{path.name}:{reader.line_num}: blank or duplicate attempt key")
            rows[key] = row
    return rows


def timestamp(raw):
    if raw == "":
        return None
    if not re.fullmatch(r"[0-9]+", raw):
        raise ValueError("timestamps must be non-negative integer nanoseconds")
    return int(raw)


def decode(row):
    status = row["response"]
    request, response, effect = (
        timestamp(row[field]) for field in ("request_ns", "response_ns", "effect_ns")
    )

    if status == "not_sent":
        if any(row[field] for field in OBSERVATIONS[2:] if field != "response"):
            raise ValueError("not_sent cannot contain packet or observer data")
        return status, False, None

    if status not in RESPONSES or request is None or not row["request_ref"] or not row["clock_id"]:
        raise ValueError("sent attempts need a known response, request evidence and a clock ID")
    if status in {"ack", "failure"}:
        if response is None or response < request or not row["response_ref"]:
            raise ValueError("ACK/failure needs a response reference and time at or after request")
    elif response is not None or row["response_ref"]:
        raise ValueError("timeout cannot contain response evidence")

    if effect is None:
        if row["effect_observer"] or row["effect_ref"]:
            raise ValueError("effect metadata requires effect_ns")
        return status, False, None

    if effect < request or row["effect_observer"] not in OBSERVERS or not row["effect_ref"]:
        raise ValueError("effect needs an observer, reference, and time at or after request")

    independent = row["effect_observer"] != "kpm"
    return status, independent, effect - response if status == "ack" and independent else None


def quantiles_ns(samples):
    if not samples:
        return None
    values = sorted(samples)
    return {
        f"p{percentile}_ms": str(Decimal(values[(percentile * len(values) + 99) // 100 - 1]) / 1_000_000)
        for percentile in (50, 95, 99)
    }


def summarise(schedule_path, observations_path):
    schedule = read_table(schedule_path, SCHEDULE)
    observations = read_table(observations_path, OBSERVATIONS)
    extras = observations.keys() - schedule.keys()
    if extras:
        raise ValueError(f"{len(extras)} observation rows are outside the frozen attempt schedule")
    if not schedule:
        raise ValueError("the schedule requires at least one planned attempt")

    counts = Counter()
    variants = {}
    samples = []
    for key, planned in schedule.items():
        variant = planned["variant_id"]
        if not variant:
            raise ValueError(f"{key}: missing variant_id")
        by_variant = variants.setdefault(variant, Counter())
        counts["planned"] += 1
        by_variant["planned"] += 1
        if key not in observations:
            counts["missing_observation_row"] += 1
            by_variant["missing_observation_row"] += 1
            continue
        try:
            status, independent, delay = decode(observations[key])
        except ValueError as error:
            raise ValueError(f"{key}: {error}") from error
        for counter in (counts, by_variant):
            counter[status] += 1
            if observations[key]["effect_ns"]:
                counter["independent_effect" if independent else "kpm_only_effect"] += 1
            if status == "ack":
                counter["ack_with_independent_effect" if independent else "ack_without_independent_effect"] += 1
        if delay is not None:
            samples.append(delay)

    return {
        "counts": dict(counts),
        "variants": {variant: dict(count) for variant, count in variants.items()},
        "ack_to_independent_effect": {
            "paired_samples": len(samples),
            "effects_before_ack": sum(value < 0 for value in samples),
            "nearest_rank_ms": quantiles_ns(samples),
        },
        "inputs_sha256": {
            "schedule": sha256(schedule_path.read_bytes()).hexdigest(),
            "observations": sha256(observations_path.read_bytes()).hexdigest(),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("schedule", type=Path)
    parser.add_argument("observations", type=Path)
    args = parser.parse_args()
    try:
        result = summarise(args.schedule, args.observations)
    except (OSError, ValueError, csv.Error) as error:
        print(f"Input error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 1 if result["counts"].get("missing_observation_row") else 0


if __name__ == "__main__":
    sys.exit(main())
