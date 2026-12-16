from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys

tool = Path(__file__).resolve().with_name("summarise_wp1.py")
with TemporaryDirectory() as tmp:
    root = Path(tmp)
    schedule = root / "schedule.csv"
    obs = root / "observations.csv"
    header = tool.with_name("wp1_observations.csv").read_text()
    schedule.write_text("run_id,attempt_id,variant_id\n" + "".join(
        f"lab,{i},variant-a\n" for i in range(1, 7)
    ))
    rows = [
        "lab,1,clock-a,ack,100,2000100,1000100,du_grants,p#1,p#2,du#10",
        "lab,2,clock-a,ack,100,2000100,3000100,kpm,p#3,p#4,k#22",
        "lab,3,clock-a,failure,100,2000100,,,p#5,p#6,",
        "lab,4,clock-a,timeout,100,,,,p#7,,",
        "lab,5,,not_sent,,,,,,,",
        "lab,6,clock-a,ack,100,2000100,5000100,ue_throughput,p#8,p#9,ue#8",
    ]

    def command():
        return subprocess.run(
            [sys.executable, str(tool), str(schedule), str(obs)], capture_output=True, text=True
        )

    obs.write_text(header + "\n".join(rows) + "\n")
    result = command()
    assert result.returncode == 0, result.stderr
    parsed = json.loads(result.stdout)
    counts = parsed["counts"]
    assert counts == {
        "planned": 6, "ack": 3, "failure": 1, "timeout": 1, "not_sent": 1,
        "independent_effect": 2, "kpm_only_effect": 1,
        "ack_with_independent_effect": 2, "ack_without_independent_effect": 1,
    }, counts
    assert parsed["ack_to_independent_effect"] == {
        "effects_before_ack": 1,
        "nearest_rank_ms": {"p50_ms": "-1", "p95_ms": "3", "p99_ms": "3"},
        "paired_samples": 2,
    }
    obs.write_text(header + "\n".join(rows[:-1]) + "\n")
    result = command()
    assert result.returncode == 1 and json.loads(result.stdout)["counts"]["missing_observation_row"] == 1
    for added, error in [
        (rows[0], "duplicate attempt key"),
        (rows[0].replace("lab,1,", "lab,7,"), "outside the frozen attempt schedule"),
    ]:
        obs.write_text(header + "\n".join(rows + [added]) + "\n")
        result = command()
        assert result.returncode == 2 and error in result.stderr, result.stderr
    obs.write_text(header + rows[0].replace("2000100", "99") + "\n")
    result = command()
    assert result.returncode == 2 and "at or after request" in result.stderr
print("WP1 offline synthetic checks passed: six outcomes, signed offsets, KPM-only handling, missing and invalid joins.")
