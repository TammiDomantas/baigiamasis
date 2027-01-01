"""Extract a controlled, local-only FMUCD review set. Does not train or approve any records."""
import argparse
from collections import Counter, defaultdict
import hashlib
import heapq
import json
from pathlib import Path
import random
import re
import sys
import zipfile

import pandas as pd

# Reuse the ZIP reader and column aliases from the previous inspection script.
from inspect_fmucd import open_csv, resolve_columns

ROOT = Path(__file__).resolve().parents[1]
SEED = 42
EQUIPMENT = "Įranga ir prietaisai"
ELECTRICAL = "Elektros ir apšvietimo problemos"
BUILDING = "Pastatų priežiūra ir remontas"
HVAC = "Šildymas ir vėdinimas"

EQUIPMENT_COMPONENTS = {
    "Appliances", "Freezer/Cooler, Commercial/Reach-In", "Walk-In Freezer/Cooler",
    "Icemaker", "Disposal, Garbage, Electric", "Dishwasher", "Microwave Oven",
    "Cooking Range", "Trash Compactor", "Coffee Brewer", "Fryer",
    "Autoclave, Top Loading Vertical", "Vacuum Pump", "Steam Generator, Autoclave",
    "Automatic Cart Washer", "Nourishment Station", "Anesthesia Vacuum Pump",
    "Dental Vacuum Pump",
}
ELECTRICAL_COMPONENTS = {
    "Fluorescent Lighting Fixture", "Compact Fluorescent Lighting Fixture, Ballast",
    "Receptacle", "Wiring Device, Switch", "Flood Light, Exterior",
    "Exit Lighting Fixture", "Emergency Lighting Pack", "General Lighting Fixture",
    "Occupancy Sensors", "Grounded Fault Circuit Interruptor", "Light Dimming Panel",
    "Halogen Lighting Fixture", "High Pressure Sodium Lighting Fixture",
    "Metal Halide Lighting Fixture", "Incandescent Lighting Fixture",
    "Circuit Breaker", "Power Panel Board", "Cable, Copper", "Distribution Panel Board",
    "Safety Switch, Fused", "Switchboard", "Disconnect Switch",
}
HVAC_SUBSYSTEMS = {
    "Controls and Instrumentation", "Distribution Systems", "Heat Generation Systems",
    "Cooling Generation Systems", "Terminal & Package Units",
}
BUILDING_SUBSYSTEMS = {
    "Plumbing": {"Plumbing Fixtures", "Domestic Water Distribution", "Sanitary Waste"},
    "Interior Construction": {"Interior Doors", "Interior Windows", "Patritions"},
    "Exterior Enclosure": {"Exterior Doors", "Exterior Windows", "Exterior Walls"},
    "Interior Finishes": {"Ceiling Finishes", "Wall Finishes", "Floor Finishes"},
}

# The keywords identify candidate fault reports, not the final category.
FAULT = re.compile(
    r"\b(?:broken|damage[ds]?|crack(?:ed|s)?|fault(?:y|s)?|fail(?:ed|ing|ure|s)?|"
    r"malfunction(?:ing)?|leak(?:s|ed|ing|age)?|drip(?:s|ping)?|clog(?:ged)?|"
    r"plugged|blocked|stuck|jammed|loose|tripp(?:ed|ing)|buzz(?:ing)?|"
    r"nois(?:e|y)|rattl(?:e|ing)|stopp(?:ed|ing)|dead|defective|"
    r"out of order|not working|not functioning|not running|not cooling|not heating|"
    r"not closing|not opening|not turning|not responding|not draining|not flushing|"
    r"does not|doesn['’]t|will not|won['’]t|cannot|can['’]t|"
    r"too hot|too cold|no heat|no power|no hot water|lights? out|"
    r"flicker(?:ing|s)?|overheat(?:ing|s|ed)?|not w(?:orking|ork|king|kg)|"
    r"not wkg|not wkng|won t|wont|isn['’]t working|"
    r"fallen|falling|peeling|detached|overflow(?:ing|ed)?|back(?:ed|ing) up)\b",
    re.IGNORECASE,
)
NON_TICKET = re.compile(
    r"\b(?:preventive maintenance|scheduled maintenance|routine inspection|"
    r"work order closed|billing purposes|cost estimate|purchase order|"
    r"quote request|fdd response|additional sub request|reason for sub-request|"
    r"see (?:wo extra|attached|tasks)|parent request)\b", re.IGNORECASE,
)
# These are exclusion heuristics, NOT complete PII detection.
OBVIOUS_PRIVATE = re.compile(
    r"(?:[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|"
    r"\b(?:\+?1[-. ]?)?\(?\d{3}\)?[-. ]+\d{3}[-. ]+\d{4}\b|"
    r"\b(?:phone|e-?mail|account (?:number|code)|contact|attn|reported by|called in by|"
    r"attention)\s*[:=]?\s+\w+)", re.IGNORECASE,
)


def normalize(value):
    return re.sub(r"\s+", " ", str(value)).strip().casefold()


def clean_display(value):
    value = re.sub(r"_x000D_|_x000A_", " ", str(value), flags=re.IGNORECASE)
    value = re.sub(r"\(general comments?\)", " ", value, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", value).strip()


def proposed_category(system, subsystem, component):
    if (system == "Equipment"
          and subsystem in {"Commercial Equipment", "Institutional Equipment", "Equipment"}
          and component in EQUIPMENT_COMPONENTS):
        return EQUIPMENT
    if (system == "Electrical"
          and subsystem in {"Lighting and Branch Wiring", "Electrical Service & Distribution"}
          and component in ELECTRICAL_COMPONENTS):
        return ELECTRICAL
    if system == "HVAC" and subsystem in HVAC_SUBSYSTEMS:
        return HVAC
    if subsystem in BUILDING_SUBSYSTEMS.get(system, set()):
        return BUILDING
    return None


def existing_texts():
    paths = [
        ROOT / "datasets" / "combined_dataset" / f"five_category_{split}.csv"
        for split in ("train", "validation", "test")
    ] + [ROOT / "datasets" / name for name in (
        "manual_validation.csv", "manual_test.csv", "diagnostic_v1.csv"
    )]
    all_text = set()
    for path in paths:
        df = pd.read_csv(path, usecols=["text"], dtype=str, keep_default_na=False)
        all_text.update(normalize(value) for value in df.text)
    return all_text, [str(p.relative_to(ROOT)) for p in paths]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--member")
    parser.add_argument("--encoding", default="utf-8-sig")
    parser.add_argument("--chunksize", type=int, default=100_000)
    parser.add_argument("--equipment", type=int, default=200)
    parser.add_argument("--per-other", type=int, default=100)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "datasets")
    parser.add_argument("--summary-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    if min(args.chunksize, args.equipment, args.per_other) < 1:
        parser.error("Chunk size and candidate targets must be positive.")

    output_path = args.output_dir / "fmucd_review_candidates.csv"
    if output_path.exists():
        raise ValueError(f"{output_path} already exists. Move it before resampling so reviewed work is not overwritten.")

    targets = {EQUIPMENT: args.equipment, ELECTRICAL: args.per_other,
               BUILDING: args.per_other, HVAC: args.per_other}
    # At most this many candidates per stratum retained in memory.
    pool_limit = max(120, args.equipment, args.per_other)
    old_texts, old_paths = existing_texts()
    with open_csv(args.input, args.member) as stream:
        mapping = resolve_columns(pd.read_csv(stream, nrows=0, encoding=args.encoding).columns)

    total = upm = 0
    excluded = Counter()
    # Full UPM scan detects normalized descriptions shared by different source systems.
    source_by_text = {}
    seen_candidates = set()
    heaps = defaultdict(list)

    with open_csv(args.input, args.member) as stream:
        chunks = pd.read_csv(stream, usecols=list(mapping.values()), dtype=str,
                             keep_default_na=False, chunksize=args.chunksize, encoding=args.encoding)
        for chunk_no, chunk in enumerate(chunks, 1):
            chunk = chunk.rename(columns={v: k for k, v in mapping.items()})
            total += len(chunk)
            for column in mapping:
                chunk[column] = chunk[column].str.strip()

            subset = chunk[chunk.maintenance_type.str.upper().isin(
                ["UPM", "UNPLANNED MAINTENANCE", "UNPLANNED"]
            ) & chunk.text.ne("")].copy()
            upm += len(subset)
            subset["key"] = subset.text.str.replace(r"\s+", " ", regex=True).str.casefold()
            for row in subset[["key", "system"]].drop_duplicates().itertuples(index=False):
                if row.key not in source_by_text:
                    source_by_text[row.key] = row.system
                elif source_by_text[row.key] != row.system:
                    source_by_text[row.key] = None

            # Map source metadata, then require a recognizable fault cue in text.
            for row in subset.drop_duplicates(["system", "subsystem", "component", "key"]).itertuples(index=False):
                category = proposed_category(row.system, row.subsystem, row.component)
                if category is None:
                    continue
                text = clean_display(row.text)
                key = normalize(text)
                word_count = len(text.split())
                if word_count < 5 or word_count > 80:
                    excluded["length"] += 1
                    continue
                if not FAULT.search(text):
                    excluded["no_fault_cue"] += 1
                    continue
                if NON_TICKET.search(text):
                    excluded["workflow_or_preventive_text"] += 1
                    continue
                if OBVIOUS_PRIVATE.search(text):
                    excluded["obvious_possible_identifier"] += 1
                    continue
                if text.startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
                    excluded["spreadsheet_formula_like"] += 1
                    continue
                if key in old_texts or row.key in old_texts:
                    excluded["existing_dataset_exact_match"] += 1
                    continue
                if key in seen_candidates:
                    excluded["duplicate_candidate"] += 1
                    continue
                seen_candidates.add(key)

                # Diversify by equipment component, otherwise by source system/subsystem.
                family = row.component if category == EQUIPMENT else f"{row.system} / {row.subsystem}"
                band = "5-12 words" if word_count <= 12 else ("13-30 words" if word_count <= 30 else "31-80 words")
                bucket = (category, family, band)
                digest = hashlib.sha256(f"{SEED}|{key}".encode("utf-8")).hexdigest()
                rank = int(digest, 16)
                candidate = {
                    "candidate_id": "FMUCD-" + digest[:16],
                    "proposed_category": category,
                    "source_system": row.system, "source_subsystem": row.subsystem,
                    "source_component": row.component, "length_band": band,
                    "review_decision": "", "reviewed_category": category,
                    "reviewed_text": text, "review_notes": "",
                }
                item = (-rank, key, row.key, candidate)
                heap = heaps[bucket]
                if len(heap) < pool_limit:
                    heapq.heappush(heap, item)
                elif item[0] > heap[0][0]:
                    heapq.heapreplace(heap, item)
            if chunk_no == 1 or chunk_no % 5 == 0:
                print(f"Scanned {total:,} rows | unique candidate texts seen {len(seen_candidates):,}", flush=True)

    # Exclude source-label conflicts after observing all UPM records. Round robin
    # across component/subsystem and length bands to avoid overrepresenting one asset.
    rng = random.Random(SEED)
    by_category = defaultdict(dict)
    for bucket, heap in heaps.items():
        valid = []
        for neg_rank, key, original_key, item in sorted(heap, reverse=True):
            if source_by_text.get(original_key) is None or (
                key in source_by_text and source_by_text[key] is None
            ):
                excluded["multiple_source_systems_in_retained_pool"] += 1
                continue
            valid.append(item)
        if valid:
            by_category[bucket[0]][bucket[1:]] = valid

    candidates = []
    for category, target in targets.items():
        buckets = by_category[category]
        order = sorted(buckets)
        rng.shuffle(order)
        selected = 0
        while order and selected < target:
            next_order = []
            for key in order:
                if selected >= target:
                    break
                values = buckets[key]
                if values:
                    candidates.append(values.pop(0))
                    selected += 1
                if values:
                    next_order.append(key)
            order = next_order
        print(f"{category}: {selected}/{target} candidates", flush=True)

    if not candidates:
        raise ValueError("No candidates passed the filters.")
    rng.shuffle(candidates)
    out = pd.DataFrame(candidates)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    args.summary_dir.mkdir(parents=True, exist_ok=True)
    out.to_csv(output_path, index=False, encoding="utf-8-sig")
    summary = {
        "source": "FMUCD v1, DOI 10.17632/cb8d2nsjss.1",
        "source_file": args.input.name,
        "seed": SEED,
        "scan_rows": total,
        "unplanned_nonempty_rows": upm,
        "unique_normalized_upm_descriptions": len(source_by_text),
        "cross_system_conflicting_descriptions": sum(value is None for value in source_by_text.values()),
        "filter_rejection_events": dict(excluded),
        "target_counts": targets,
        "candidate_counts": {k: int(v) for k, v in out.proposed_category.value_counts().items()},
        "candidate_subsystem_counts": [
            {"system": system, "subsystem": subsystem, "count": int(count)}
            for (system, subsystem), count in out.groupby(["source_system", "source_subsystem"]).size().items()
        ],
        "equipment_component_counts": {
            k: int(v) for k, v in out[out.proposed_category.eq(EQUIPMENT)].source_component.value_counts().items()
        },
        "existing_datasets_checked": old_paths,
        "human_review_required": True,
        "notes": "Counts are candidate proposals, not approved training records. PII and category ambiguity require manual review; filters do not guarantee anonymization.",
    }
    summary_path = args.summary_dir / "fmucd_candidate_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n" + json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"\nWrote {len(out)} UNAPPROVED local candidates: {output_path}")
    print("Inspect every candidate. Approve only relevant, correctly labelled and anonymized text.")
    print("Do not commit or upload the unreviewed candidate CSV. Share the summary instead.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, UnicodeError, zipfile.BadZipFile, pd.errors.ParserError) as exc:
        print(f"Candidate preparation failed: {exc}", file=sys.stderr)
        sys.exit(1)
