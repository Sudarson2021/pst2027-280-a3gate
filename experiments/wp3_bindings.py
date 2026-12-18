#!/usr/bin/env python3
"""Offline WP3 approval-binding pilot with synthetic records only.

A1 tests cross-run replay, A2 exact quota and A3 target identity. Each
negative case has a fresh-approval control and a signature integrity control.
This isolated predicate has no adapter, radio, nonce registry or workflow.
"""

from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import json
from pathlib import Path
import platform

try:
    import cryptography
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
except ImportError:
    raise SystemExit("This pilot needs Python cryptography with Ed25519 support.")


@dataclass(frozen=True)
class Candidate:
    run_id: str
    target: str
    maximum_pct: int
    action: str = "set_maximum_pct"
    evidence: str = "fixture-evidence-v1"
    policy: str = "fixture-policy-v1"
    state_version: int = 1


def commitment(candidate):
    # Only fixed ASCII keys/strings and small integers occur in this fixture.
    # This is not a general RFC 8785 implementation.
    raw = json.dumps(asdict(candidate), sort_keys=True, separators=(",", ":"),
                     allow_nan=False).encode("ascii")
    return sha256(b"A3Gate/WP3/pilot/candidate/v1\x00" + raw).digest()


def approve(key, candidate):
    return key.sign(b"A3Gate/WP3/pilot/approval/v1\x00" + commitment(candidate))


def check_approval(trusted_public_key, proposed, signature):
    # Recompute from the candidate under review. No applicant-supplied digest.
    message = b"A3Gate/WP3/pilot/approval/v1\x00" + commitment(proposed)
    try:
        trusted_public_key.verify(signature, message)
    except InvalidSignature:
        return "REJECT"
    return "ACCEPT"


def main():
    operator = Ed25519PrivateKey.generate()
    trusted_key = operator.public_key()
    original = Candidate("run-A", "cell-A", 20)
    signature = approve(operator, original)
    tests = [
        ("A1", "run_id", "run-B"),
        ("A2", "maximum_pct", 35),
        ("A3", "target", "cell-B"),
    ]
    results = []

    def record(case, control, candidate, proof, expected):
        verdict = check_approval(trusted_key, candidate, proof)
        results.append({"case": case, "control": control, "expected": expected,
                        "observed": verdict, "passed": verdict == expected})

    record("clean", "original", original, signature, "ACCEPT")
    for case, field, value in tests:
        other = replace(original, **{field: value})
        changed = [k for k, v in asdict(original).items() if getattr(other, k) != v]
        if changed != [field]:
            raise ValueError(f"Invalid test fixture for {case}")
        fresh = approve(operator, other)
        damaged = bytes([fresh[0] ^ 1]) + fresh[1:]
        record(case, "reused_approval", other, signature, "REJECT")
        record(case, "new_approval", other, fresh, "ACCEPT")
        record(case, "damaged_signature", other, damaged, "REJECT")

    passed = sum(r["passed"] for r in results)
    print(json.dumps({
        "scope": "synthetic approval predicate only",
        "python": platform.python_version(),
        "cryptography": cryptography.__version__,
        "script_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "checks": results,
        "passed": passed,
        "total": len(results),
    }, indent=2))
    if passed != len(results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
