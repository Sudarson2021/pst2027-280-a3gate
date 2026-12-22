"""Check the 22 December laptop receipt and draw the one changed offline decision."""
import argparse
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
E = ROOT / "evidence"
RECEIPT = E / "wp3_guard_decisions_laptop_20261222.json"
BINS = E / "r1_d5_guard_20261222/bins.csv"
FIGURE = ROOT / "docs/wp3-guard-decisions.svg"
FILES = ("environment.txt", "tests.txt", "decisions.json", "summary.txt")
PIN = "4edad5f27c4daaaa33e9147ba5569960521d92d40dbacf96615117be442ce423"


def require(ok, label):
    if not ok:
        raise ValueError(label)


def digest(data):
    return sha256(data).hexdigest()


def receipt(info, archive=None):
    entries = info["reconstructed_entries"]
    listing = "".join(f"{entries[n]}  {n}\n" for n in FILES).encode()
    require(set(entries) == set(FILES) and digest(listing) == info["reported_manifest_sha256"] == PIN,
            "Laptop manifest")
    env = (f"{info['commit']}\n{info['utc']}\nPython {info['python']} SQLite {info['sqlite']} "
           f"cryptography {info['cryptography']}\n")
    require(digest(env.encode()) == entries["environment.txt"], "Environment")
    require(info["reference"] == "wp3_guard_decisions_20261222.json", "Report name")
    data = (E / info["reference"]).read_bytes()
    require(digest(data) == entries["decisions.json"] and info["reference_byte_match"] is True,
            "Reference report")
    require(info["tests_passed"] == info["tests_total"] == info["original_files_matched"] == 9
            and info["refresh_rows_matched"] == 98 and info["new_radio_trials"] == 0
            and info["G2"] == "OPEN", "Scope")
    d5 = json.loads((E / "r1_d5_review_laptop_20261222.json").read_bytes())
    wp3 = json.loads((E / "wp3_readback_laptop_20261219.json").read_bytes())
    require(info["d5_manifest_sha256"] == d5["guard_manifest_sha256"]
            and info["readback_manifest_sha256"] == wp3["readback_manifest_sha256"], "Prior receipts")
    if archive is not None:
        require((archive / "decisions.sha256").read_bytes() == listing, "Original listing")
        for name in FILES:
            require(digest((archive / name).read_bytes()) == entries[name], name)
    return json.loads(data)


def slices():
    raw = BINS.read_bytes()
    require(digest(raw) == "3627cc9a72fac0fb1ff6c9ecf159ecc6e1f725d1b413b25ce486b0efd53e1bd3",
            "D5 export")
    rows = csv.reader(StringIO(raw.decode()))
    next(rows)
    return [list(map(int, row)) for row in rows]


def compare(info, report, data):
    """Check the observed decision table for this fixture. All other admission checks passed."""
    require(len(data) == 100 and report["pair_count"] == len(report["rows"]) == 98
            and report["database_count"] == info["local_decisions"] == 196, "Counts")
    blocked = [[], []]
    changed = []
    for k, row in enumerate(report["rows"]):
        run, i = k // 49 + 1, k % 49 + 1
        pos = (run - 1) * 50 + i - 1
        before, after = data[pos:pos+2]
        require(before[:2] == [run, i] and after[:3] == [run, i+1, before[3]]
                and row[:4] == [run, i, before[3], after[3]], "Schedule")
        require(row[6] == ("UNKNOWN" if (run, i) == (2, 31) else "VERIFIED"), "Refresh")
        for j in (0, 1):
            # On this frozen grid, all demand, delivery and peak checks passed.
            bins = slot_counts(before[4::4], j)
            initial = "VERIFIED" if min(bins) >= 50 else "UNKNOWN"
            require(row[4+j] == initial, "Coverage")
            reserved = initial == row[6] == "VERIFIED"
            require(row[7+j] == ("RESERVED" if reserved else "STATE_BLOCKED"), "Decision")
            if not reserved:
                blocked[j].append([run, i, i+1])
        if row[7] != row[8]:
            changed.append([run, i, i+1])
    for key, cases in zip(("at_ack", "frozen"), blocked):
        require(info[key] == dict(reserved=98-len(cases), blocked=cases), key)
    require(changed == report["changed"] == info["changed"] == [[2, 16, 17]], "Changed pair")
    require(data[65][:4] == [2, 16, 100, 75] and data[66][3] == 100
            and data[65][5::4] == [39]*5, "Illustrated commands")
    return data[65][4::4]


def slot_counts(slots, start):
    return [slots[i] + slots[i+1] for i in (start, start+2)]


def figure(slots):
    ink, muted, teal, amber = "#142e47", "#425b73", "#006455", "#8a4200"
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="462" viewBox="0 0 1080 462" role="img" aria-labelledby="title desc">',
           '<title id="title">Run 2, command 17 in the offline WP3 replay</title>',
           '<desc id="desc">Only the immediate start produced a bin below 50 slots. The replay blocked restoration in that case. The bench writer sent the restoration.</desc>',
           '<rect width="1080" height="462" rx="12" fill="#f7fafc"/>',
           '<g font-family="DejaVu Sans, sans-serif">']

    def text(x, y, label, size=16, colour=ink, anchor="start", weight=400):
        svg.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{colour}" font-weight="{weight}" font-size="{size}">{label}</text>')

    def box(x, y, width, value, fill, colour):
        svg.append(f'<rect x="{x+2}" y="{y}" width="{width-4}" height="48" rx="6" fill="{fill}"/>')
        text(x+width//2, y+32, value, 22, colour, "middle", 700)

    text(30, 42, "Why one restoration reservation changed", 28, ink, "start", 700)
    text(30, 75, "Run 2  ·  Command 16 reduced the maximum from 100% to 75%. Command 17 requested 100%.", 17, muted)
    text(30, 122, "Time from ACK", 15, muted)
    for i in range(6):
        text(200+100*i, 122, f"{50*i} ms", 14, muted, "middle")
    text(30, 163, "Populated slots", 17, ink, "start", 700)
    for i, count in enumerate(slots):
        box(200+100*i, 133, 100, count, "#dfeaf5", ink)
    text(805, 163, "Initial verdict", 16, muted, "middle")
    text(977, 163, "Offline #17", 16, muted, "middle")
    for j, label in enumerate(("At ACK", "ACK + 50 ms")):
        y = 208 + j*67
        text(30, y+31, label, 18, ink, "start", 700)
        counts = slot_counts(slots, j)
        for i, count in enumerate(counts):
            box(200+100*j+200*i, y, 200, count, "#d3f3e9" if count >= 50 else "#ffe2b9",
                teal if count >= 50 else amber)
        ok = min(counts) >= 50
        text(805, y+31, "VERIFIED" if ok else "UNKNOWN", 17, teal if ok else amber, "middle", 700)
        text(977, y+31, "RESERVED" if ok else "BLOCKED", 17, teal if ok else amber, "middle", 700)
    text(30, 365, "Each 100 ms bin needs at least 50 populated slots. The peak stayed at 39 PRBs in every bin.", 16, muted)
    text(30, 399, "The later check passed in both cases. Only explicit recovery can clear an earlier UNKNOWN.", 16, muted)
    text(30, 434, "The direct writer sent command 17 on the bench. The replay issued no commands.", 16, ink, "start", 700)
    return "\n".join(svg + ["</g>", "</svg>", ""]).encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Optional original laptop output directory")
    parser.add_argument("--write-figure", action="store_true", help="Regenerate the tracked SVG")
    args = parser.parse_args()
    info = json.loads(RECEIPT.read_bytes())
    slots = compare(info, receipt(info, args.archive), slices())
    sync = json.loads((E / "wp3_guard_review_laptop_20261222.json").read_bytes())
    require(sync["receipt"] == RECEIPT.name and sync["original_manifest_sha256"] == PIN
            and sync["original_files_matched"] == len(FILES)
            and sync["figure_matched"] is True and sync["report_matched"] is True
            and (sync["pairs"], sync["both_reserved"], sync["both_blocked"]) == (98, 95, 2)
            and sync["changed"] == [dict(run=2, previous=16, next=17,
                                         at_ack=slot_counts(slots, 0), frozen=slot_counts(slots, 1))]
            and sync["new_radio_trials"] == 0 and sync["G2"] == "OPEN", "Laptop comparison")
    image = figure(slots)
    if args.write_figure:
        FIGURE.write_bytes(image)
    require(FIGURE.read_bytes() == image, "Figure")
    print("Reconstructed manifest, public decision report and figure matched.")
    if args.archive:
        print("Original laptop manifest and four files matched.")
    print("98 pairs | 95 reserved under both starts | 2 blocked under both | 1 changed")
    print("Run 2, 16 to 17 | at ACK", slot_counts(slots, 0), "BLOCKED | +50 ms",
          slot_counts(slots, 1), "RESERVED")
    print("Offline only. No new radio trial. G2 OPEN.")
