"""Inspect FMUCD CSV or ZIP in chunks; no model training or label mapping."""
import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
import io
import json
from pathlib import Path
import random
import re
import sys
import zipfile

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ALIASES = {
    "text": ["WODescription", "WorkOrderDescription", "WorkDescription"],
    "system": ["SystemDescription", "System"],
    "subsystem": ["SubsystemDescription", "Subsystem"],
    "component": ["ComponentDescription", "Component"],
    "maintenance_type": ["PPM/UPM", "PPM_UPM", "PPMUPM", "MaintenanceType", "WorkOrderType"],
}


def column_key(value):
    return re.sub(r"[^a-z0-9]", "", str(value).strip().lower())


@contextmanager
def open_csv(path, member=None):
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as archive:
            csvs = [
                name for name in archive.namelist()
                if name.lower().endswith(".csv") and not Path(name).name.startswith("._")
            ]
            if member is None and len(csvs) != 1:
                raise ValueError(f"Expected one CSV in ZIP; found {csvs}. Use --member with the desired name.")
            chosen = member or csvs[0]
            if chosen not in csvs:
                raise ValueError(f"CSV member not found: {chosen}")
            print(f"Reading ZIP member: {chosen}", flush=True)
            with archive.open(chosen) as stream:
                yield stream
    else:
        if path.suffix.lower() != ".csv":
            raise ValueError("Provide the original ZIP or extracted CSV.")
        with path.open("rb") as stream:
            yield stream


def resolve_columns(headers):
    normalized = {column_key(name): name for name in headers}
    mapping = {}
    for standard, aliases in ALIASES.items():
        name = next((normalized[column_key(alias)] for alias in aliases
                     if column_key(alias) in normalized), None)
        if name is None:
            raise ValueError(f"Cannot identify {standard} column. Actual headers: {list(headers)}")
        mapping[standard] = name
    return mapping


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Downloaded ZIP or extracted CSV path")
    parser.add_argument("--member", help="CSV file name inside a ZIP, if there are several")
    parser.add_argument("--encoding", default="utf-8-sig")
    parser.add_argument("--chunksize", type=int, default=100_000)
    parser.add_argument("--samples-per-subsystem", type=int, default=6)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    if args.chunksize < 1 or args.samples_per_subsystem < 1:
        parser.error("Chunk and sample sizes must be positive.")

    with open_csv(args.input, args.member) as stream:
        header = pd.read_csv(stream, nrows=0, encoding=args.encoding).columns.tolist()
    print("Headers:", header)
    mapping = resolve_columns(header)
    print("Selected columns:", mapping, flush=True)

    total = upm = blank_upm = 0
    maintenance_counts = Counter()
    grouped_counts = Counter()
    unique_by_system = defaultdict(set)
    unique_by_subsystem = defaultdict(set)
    systems_by_text = defaultdict(set)
    # Store only unique descriptions per system/subsystem, not all millions of rows.
    sample_candidates = defaultdict(dict)

    with open_csv(args.input, args.member) as stream:
        chunks = pd.read_csv(
            stream, usecols=list(mapping.values()), dtype=str, keep_default_na=False,
            chunksize=args.chunksize, encoding=args.encoding,
        )
        for chunk_no, chunk in enumerate(chunks, 1):
            chunk = chunk.rename(columns={v: k for k, v in mapping.items()})
            total += len(chunk)
            for column in mapping:
                chunk[column] = chunk[column].str.strip()

            type_values = chunk.maintenance_type.str.upper()
            maintenance_counts.update(type_values.value_counts().to_dict())
            # Work type from the source is used for selection only.
            subset = chunk.loc[type_values.isin(["UPM", "UNPLANNED MAINTENANCE", "UNPLANNED"])].copy()
            upm += len(subset)
            blank_upm += int(subset.text.eq("").sum())
            subset = subset[subset.text.ne("")].copy()
            for field in ("system", "subsystem", "component"):
                subset[field] = subset[field].replace("", "(missing)")
            # Normalize spaces and case for duplicate detection. Preserve original
            # work-order text separately; no metadata is concatenated into it.
            subset["normalized_text"] = subset.text.str.replace(r"\s+", " ", regex=True).str.casefold()
            grouped_counts.update(subset.groupby(
                ["system", "subsystem", "component"], sort=False
            ).size().to_dict())

            distinct = subset.drop_duplicates(["system", "subsystem", "component", "normalized_text"])
            for row in distinct.itertuples(index=False):
                system, subsystem, component, key = row.system, row.subsystem, row.component, row.normalized_text
                unique_by_system[system].add(key)
                unique_by_subsystem[(system, subsystem)].add(key)
                systems_by_text[key].add(system)
                sample_candidates[(system, subsystem)].setdefault(key, {
                    "system": system, "subsystem": subsystem, "component": component,
                    "work_order_description": row.text,
                })
            if chunk_no == 1 or chunk_no % 5 == 0:
                print(f"Scanned {total:,} rows | UPM {upm:,} | "
                      f"unique nonempty UPM descriptions {len(systems_by_text):,}", flush=True)

    print("\nMaintenance-type counts:", dict(maintenance_counts))
    if not upm:
        raise ValueError("No UPM rows recognized; check the printed maintenance-type values.")
    if not systems_by_text:
        raise ValueError("No nonempty UPM descriptions found.")

    sys_counts = Counter()
    sub_counts = Counter()
    for (system, subsystem, component), count in grouped_counts.items():
        sys_counts[system] += count
        sub_counts[(system, subsystem)] += count

    system_rows = [
        {"system": system, "upm_nonempty_rows": count,
         "unique_normalized_descriptions": len(unique_by_system[system])}
        for system, count in sys_counts.items()
    ]
    system_summary = pd.DataFrame(system_rows).sort_values("upm_nonempty_rows", ascending=False)
    subsystem_summary = pd.DataFrame([
        {"system": system, "subsystem": subsystem,
         "upm_nonempty_rows": count,
         "unique_normalized_descriptions": len(unique_by_subsystem[(system, subsystem)])}
        for (system, subsystem), count in sub_counts.items()
    ]).sort_values(["system", "upm_nonempty_rows"], ascending=[True, False])
    component_summary = pd.DataFrame([
        {"system": system, "subsystem": subsystem, "component": component,
         "upm_nonempty_rows": count}
        for (system, subsystem, component), count in grouped_counts.items()
    ]).sort_values(["system", "subsystem", "upm_nonempty_rows"], ascending=[True, True, False])

    # Fixed-seed sample of distinct descriptions within each subsystem.
    # This is an inspection sample, not automatically labelled training data.
    rng = random.Random(42)
    samples = []
    for group in sorted(sample_candidates):
        candidates = sample_candidates[group]
        keys = sorted(candidates)
        for key in rng.sample(keys, min(args.samples_per_subsystem, len(keys))):
            samples.append({**candidates[key],
                            "appears_in_multiple_source_systems": len(systems_by_text[key]) > 1})

    stats = {
        "input_file": args.input.name,
        "source": "FMUCD, version 1 (doi:10.17632/cb8d2nsjss.1)",
        "columns": mapping,
        "total_rows": total,
        "maintenance_type_counts": dict(maintenance_counts),
        "unplanned_maintenance_rows": upm,
        "unplanned_blank_descriptions": blank_upm,
        "unplanned_nonempty_rows": upm - blank_upm,
        "unique_normalized_unplanned_descriptions": len(systems_by_text),
        "descriptions_appearing_in_multiple_source_systems": sum(
            len(systems) > 1 for systems in systems_by_text.values()
        ),
        "unique_systems": len(sys_counts),
        "unique_system_subsystem_pairs": len(sub_counts),
        "sample_rows": len(samples),
        "sample_seed": 42,
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    system_summary.to_csv(args.output_dir / "fmucd_system_summary.csv", index=False, encoding="utf-8-sig")
    subsystem_summary.to_csv(args.output_dir / "fmucd_subsystem_summary.csv", index=False, encoding="utf-8-sig")
    component_summary.to_csv(args.output_dir / "fmucd_component_summary.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(samples).to_csv(args.output_dir / "fmucd_description_samples.csv", index=False, encoding="utf-8-sig")
    (args.output_dir / "fmucd_inspection_summary.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("\nSystem summary:\n" + system_summary.to_string(index=False))
    print("\nInspection summary:\n" + json.dumps(stats, ensure_ascii=False, indent=2))
    print(f"\nSaved five inspection files under {args.output_dir}.")
    print("Review sample descriptions for personal or sensitive information before sharing them.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, UnicodeError, zipfile.BadZipFile, pd.errors.ParserError) as exc:
        print(f"Inspection failed: {exc}", file=sys.stderr)
        sys.exit(1)
