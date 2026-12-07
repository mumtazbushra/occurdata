"""Command line interface:  python -m occurdata <command>"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

from . import __version__
from .core import ANALYTES, check, read_levels, read_rows, summarise


def _f(x, digits: int = 3) -> str:
    return "n/a" if x is None or x != x else f"{x:.{digits}g}"


def check_report(path: str, records, problems, rows: int) -> str:
    errors = [p for p in problems if p.level == "error"]
    warnings = [p for p in problems if p.level == "warning"]
    out = [f"# Check of {Path(path).name}", "",
           f"- Data rows: {rows}", f"- Usable rows: {len(records)}", f"- Errors: {len(errors)}", f"- Warnings: {len(warnings)}", ""]
    if problems:
        out += ["| Row | Level | Problem |", "|---|---|---|"] + [f"| {p.row} | {p.level} | {p.message} |" for p in problems] + [""]
    out.append("Result: " + ("the file has errors; rows with errors are left out of any summary." if errors else "no errors."))
    return "\n".join(out) + "\n"


def summary_markdown(summaries, with_levels: bool) -> str:
    out = ["# Occurrence summary", "",
           "Concentrations in ppb (micrograms per kilogram). LB, MB and UB are the lower-, middle- and upper-bound means: "
           "non-detects counted as zero, as half the limit of detection, and as the limit of detection. "
           "The median and the 90th percentile use the middle-bound values.", ""]
    head = "| Analyte | Category | n | Detected | Detected % | Mean LB | Mean MB | Mean UB | Median | P90 | Max |"
    rule = "|---|---|---|---|---|---|---|---|---|---|---|"
    if with_levels:
        head += " Action level | Above | Above % (95% CI) |"
        rule += "---|---|---|"
    out += [head, rule]
    for s in summaries:
        line = (f"| {s.analyte} | {s.category} | {s.n} | {s.detected} | {s.detection_rate:.0f} | {_f(s.mean_lb)} | {_f(s.mean_mb)} | "
                f"{_f(s.mean_ub)} | {_f(s.median_mb)} | {_f(s.p90_mb)} | {_f(s.maximum)} |")
        if with_levels:
            if s.action_level is None:
                line += " | | |"
            else:
                line += f" {s.action_level:g} | {s.above} | {s.above_rate:.1f} ({s.above_ci[0]:.1f} to {s.above_ci[1]:.1f}) |"
        out.append(line)
    notes = [(f"{s.analyte}, {s.category}", n) for s in summaries for n in s.notes]
    if notes:
        out += ["", "## Notes", ""] + [f"- {a}: {n}." for a, n in notes]
    return "\n".join(out) + "\n"


CATEGORIES = (("fruit puree", 3.0), ("fruit pouch", 4.0), ("apple juice", 2.5), ("dry fruit powder", 9.0))


def synth(n: int, seed: int, with_errors: bool = False) -> str:
    """SYNTHETIC occurrence data. Not real measurements, products or brands."""
    rng = random.Random(seed)
    states = ["TX", "CA", "NY", "IA", "OH", "GA", "WA", "IL"]
    lines = ["# SYNTHETIC data made by `occurdata synth`. Not real measurements.",
             "sample_id,category,state,collection_date,analyte,result_ppb,lod_ppb,detected,method,lab_id"]
    for i in range(1, n + 1):
        category, scale = CATEGORIES[rng.randrange(len(CATEGORIES))]
        state = rng.choice(states)
        date = f"2026-{rng.randint(1, 9):02d}-{rng.randint(1, 28):02d}"
        for analyte, factor, lod in (("Pb", 1.0, 1.0), ("Cd", 0.8, 0.5), ("As", 1.6, 2.0)):
            value = rng.lognormvariate(0.0, 0.9) * scale * factor
            if value < lod:
                lines.append(f"S{i:04d},{category},{state},{date},{analyte},,{lod},no,ICP-MS,LAB1")
            else:
                lines.append(f"S{i:04d},{category},{state},{date},{analyte},{value:.2f},{lod},yes,ICP-MS,LAB1")
    if with_errors:
        lines += ["S9001,fruit puree,TX,2026-13-40,Pb,4.2,1.0,yes,ICP-MS,LAB1",
                  "S9002,fruit puree,ZZ,2026-05-02,Pb,abc,1.0,yes,ICP-MS,LAB1",
                  "S9003,fruit puree,TX,2026-05-02,Zn,4.2,1.0,yes,ICP-MS,LAB1",
                  "S9004,fruit puree,TX,2026-05-02,Pb,6.0,1.0,no,ICP-MS,LAB1",
                  "S0001,fruit puree,TX,2026-05-02,Pb,3.0,1.0,yes,ICP-MS,LAB1"]
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="occurdata", description="Check and summarise occurrence data for toxic elements in food.")
    p.add_argument("--version", action="version", version=f"occurdata {__version__}")
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("check", help="check a data file against the format; exit code 1 when it has errors")
    c.add_argument("csv")
    s = sub.add_parser("summarize", help="summary statistics by analyte and food category")
    s.add_argument("csv")
    s.add_argument("--levels", help="CSV of action levels: analyte, category, level_ppb (category * applies to all)")
    s.add_argument("--allow-errors", action="store_true", help="summarise the usable rows even if other rows have errors")
    for x in (c, s):
        x.add_argument("--analytes", default=",".join(ANALYTES), help="accepted analyte codes, comma separated")
        x.add_argument("--out", help="write the Markdown report to this file")
        x.add_argument("--json", dest="json_out", help="write the result as JSON to this file")
    y = sub.add_parser("synth", help="write a SYNTHETIC example file (not real measurements)")
    y.add_argument("out")
    y.add_argument("--n", type=int, default=120, help="number of samples")
    y.add_argument("--seed", type=int, default=1)
    y.add_argument("--with-errors", action="store_true", help="add five faulty rows, to try the check command")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "synth":
            Path(args.out).write_text(synth(args.n, args.seed, args.with_errors), encoding="utf-8")
            print(f"wrote SYNTHETIC occurrence data to {args.out}")
            return 0
        rows, fields = read_rows(args.csv)
        records, problems = check(rows, fields, tuple(a.strip() for a in args.analytes.split(",") if a.strip()))
        errors = [p for p in problems if p.level == "error"]
        code = 0
        if args.command == "check":
            md = check_report(args.csv, records, problems, len(rows))
            payload = {"rows": len(rows), "usable": len(records), "problems": [dict(row=p.row, level=p.level, message=p.message) for p in problems]}
            code = 1 if errors else 0
        else:
            if errors and not args.allow_errors:
                raise ValueError(f"the file has {len(errors)} error(s); run `occurdata check` first, or add --allow-errors")
            if not records:
                raise ValueError("no usable rows")
            levels = read_levels(args.levels) if args.levels else None
            summaries = summarise(records, levels)
            md, payload = summary_markdown(summaries, bool(levels)), [s.as_dict() for s in summaries]
        if args.out:
            Path(args.out).write_text(md, encoding="utf-8")
        else:
            sys.stdout.write(md)
        if args.json_out:
            Path(args.json_out).write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return code
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
