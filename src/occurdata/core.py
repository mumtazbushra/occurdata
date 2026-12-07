"""Checks and summaries for an occurrence data set of toxic elements in food.

One row is one analyte measured in one sample. See docs/format.md for the columns
and docs/method.md for the statistics.
"""
from __future__ import annotations

import csv
import datetime as _dt
import math
from dataclasses import asdict, dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

REQUIRED = ("sample_id", "category", "analyte", "result_ppb", "lod_ppb", "detected", "collection_date", "method")
OPTIONAL = ("state", "loq_ppb", "lab_id", "notes")
ANALYTES = ("Pb", "Cd", "As", "iAs", "Hg")
YES, NO = ("yes", "y", "true", "1"), ("no", "n", "false", "0")
STATES = set("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA "
             "PR RI SC SD TN TX UT VT VA WA WV WI WY".split())


@dataclass(frozen=True)
class Problem:
    row: int
    level: str        # "error" or "warning"
    message: str

    def __str__(self) -> str:
        return f"row {self.row}: {self.level}: {self.message}"


@dataclass(frozen=True)
class Record:
    sample_id: str
    category: str
    analyte: str
    result: Optional[float]     # None when not detected and no value was entered
    lod: float
    detected: bool
    date: str
    method: str
    state: str = ""


def _number(text: str) -> Optional[float]:
    try:
        value = float(text)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def read_rows(path: str) -> Tuple[List[dict], List[str]]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(line for line in fh if not line.lstrip().startswith("#"))
        fields = [f.strip() for f in (reader.fieldnames or [])]
        rows = []
        for n, rec in enumerate(reader, start=2):
            rec = {k.strip(): (v or "").strip() for k, v in rec.items() if k}
            if any(rec.values()):
                rec["_row"] = n
                rows.append(rec)
    return rows, fields


def check(rows: Sequence[dict], fields: Sequence[str], analytes: Sequence[str] = ANALYTES) -> Tuple[List[Record], List[Problem]]:
    """Validate the rows. Returns the usable records and the list of problems."""
    problems: List[Problem] = []
    missing = [c for c in REQUIRED if c not in fields]
    if missing:
        return [], [Problem(1, "error", "missing column(s): " + ", ".join(missing))]
    for c in fields:
        if c not in REQUIRED and c not in OPTIONAL:
            problems.append(Problem(1, "warning", f"unknown column ignored: {c}"))
    if not rows:
        return [], problems + [Problem(1, "error", "the file has no data rows")]
    records: List[Record] = []
    seen: Dict[Tuple[str, str], int] = {}
    today = _dt.date.today()
    for rec in rows:
        n = rec["_row"]
        errors: List[str] = []
        for c in ("sample_id", "category", "analyte", "method"):
            if not rec.get(c):
                errors.append(f"{c} is empty")
        analyte = rec.get("analyte", "")
        if analyte and analyte not in analytes:
            errors.append(f"analyte {analyte!r} is not one of {', '.join(analytes)}")
        flag = rec.get("detected", "").lower()
        if flag not in YES + NO:
            errors.append("detected must be yes or no")
        detected = flag in YES
        lod = _number(rec.get("lod_ppb", ""))
        if lod is None or lod <= 0:
            errors.append("lod_ppb must be a positive number")
        text = rec.get("result_ppb", "")
        result = _number(text) if text else None
        if text and result is None:
            errors.append(f"result_ppb is not a number: {text!r}")
        if result is not None and result < 0:
            errors.append("result_ppb is negative")
        if flag in YES and result is None and not (text and result is None):
            errors.append("detected is yes but result_ppb is empty")
        loq_text = rec.get("loq_ppb", "")
        loq = _number(loq_text) if loq_text else None
        if loq_text and loq is None:
            errors.append(f"loq_ppb is not a number: {loq_text!r}")
        try:
            date = _dt.date.fromisoformat(rec.get("collection_date", ""))
            if date > today:
                problems.append(Problem(n, "warning", "collection_date is in the future"))
        except ValueError:
            errors.append("collection_date must be written YYYY-MM-DD")
        state = rec.get("state", "").upper()
        if state and state not in STATES:
            errors.append(f"state {rec.get('state')!r} is not a U.S. state or territory code")
        if not errors and lod is not None:
            if detected and result is not None and result < lod:
                problems.append(Problem(n, "warning", f"detected result {result:g} is below the LOD {lod:g}"))
            if not detected and result is not None and result > lod:
                errors.append(f"detected is no but result_ppb {result:g} is above the LOD {lod:g}")
            if loq is not None and loq < lod:
                errors.append(f"loq_ppb {loq:g} is below lod_ppb {lod:g}")
        key = (rec.get("sample_id", ""), analyte)
        if key[0] and key[1]:
            if key in seen:
                errors.append(f"duplicate of row {seen[key]} (same sample_id and analyte)")
            else:
                seen[key] = n
        if errors:
            problems.extend(Problem(n, "error", e) for e in errors)
        else:
            records.append(Record(rec["sample_id"], rec["category"], analyte, result if detected else None, float(lod), detected,
                                  rec["collection_date"], rec["method"], state))
    return records, sorted(problems, key=lambda p: (p.row, p.level))


# --------------------------------------------------------------------------- summary
def percentile(values: Sequence[float], q: float) -> float:
    """Percentile by linear interpolation between order statistics (q from 0 to 100)."""
    if not values:
        raise ValueError("no values")
    xs = sorted(values)
    pos = (len(xs) - 1) * q / 100.0
    lo = math.floor(pos)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def wilson(k: int, n: int, z: float = 1.959963984540054) -> Tuple[float, float]:
    """Wilson score interval for a proportion (95% by default)."""
    if n <= 0 or not 0 <= k <= n:
        raise ValueError("need 0 <= k <= n and n > 0")
    p = k / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


@dataclass
class Summary:
    analyte: str
    category: str
    n: int
    detected: int
    detection_rate: float       # percent
    mean_lb: float              # non-detects counted as zero
    mean_mb: float              # non-detects counted as half the LOD
    mean_ub: float              # non-detects counted as the LOD
    median_mb: float
    p90_mb: float
    maximum: Optional[float]    # highest detected result
    action_level: Optional[float] = None
    above: Optional[int] = None
    above_rate: Optional[float] = None       # percent
    above_ci: Optional[Tuple[float, float]] = None
    lod_above_level: int = 0                 # non-detects whose LOD exceeds the action level
    notes: List[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)


def summarise(records: Iterable[Record], levels: Optional[Dict[Tuple[str, str], float]] = None) -> List[Summary]:
    """Summaries by analyte and category, plus one line for all categories of each analyte.

    ``levels`` maps (analyte, category) to an action level in ppb; (analyte, "*") applies to
    every category that has no level of its own.
    """
    levels = levels or {}
    groups: Dict[Tuple[str, str], List[Record]] = {}
    for r in records:
        groups.setdefault((r.analyte, r.category), []).append(r)
        groups.setdefault((r.analyte, "(all categories)"), []).append(r)
    out: List[Summary] = []
    for (analyte, category), rs in sorted(groups.items()):
        n = len(rs)
        det = [r for r in rs if r.detected]
        lb = [r.result if r.detected else 0.0 for r in rs]
        mb = [r.result if r.detected else r.lod / 2.0 for r in rs]
        ub = [r.result if r.detected else r.lod for r in rs]
        s = Summary(analyte, category, n, len(det), 100.0 * len(det) / n, sum(lb) / n, sum(mb) / n, sum(ub) / n,
                    percentile(mb, 50), percentile(mb, 90), max((r.result for r in det), default=None))
        level = levels.get((analyte, category), levels.get((analyte, "*")) if category != "(all categories)" else None)
        if level is not None:
            s.action_level = level
            s.above = sum(1 for r in det if r.result > level)
            s.above_rate = 100.0 * s.above / n
            lo, hi = wilson(s.above, n)
            s.above_ci = (100.0 * lo, 100.0 * hi)
            s.lod_above_level = sum(1 for r in rs if not r.detected and r.lod > level)
            if s.lod_above_level:
                s.notes.append(f"{s.lod_above_level} non-detect(s) have an LOD above the action level and cannot show compliance")
        if n < 10:
            s.notes.append(f"{n} samples; percentiles are unstable")
        if len(det) < n / 2:
            s.notes.append("more than half the results are non-detects; the median depends on the substitution")
        out.append(s)
    return out


def read_levels(path: str) -> Dict[Tuple[str, str], float]:
    """CSV with columns analyte, category, level_ppb. Use * as the category for a level that applies to all."""
    out: Dict[Tuple[str, str], float] = {}
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(line for line in fh if not line.lstrip().startswith("#"))
        if not {"analyte", "category", "level_ppb"} <= {f.strip() for f in (reader.fieldnames or [])}:
            raise ValueError("the action-level file needs the columns: analyte, category, level_ppb")
        for n, rec in enumerate(reader, start=2):
            rec = {k.strip(): (v or "").strip() for k, v in rec.items() if k}
            if not any(rec.values()):
                continue
            value = _number(rec["level_ppb"])
            if value is None or value <= 0:
                raise ValueError(f"action-level file, row {n}: level_ppb must be a positive number")
            out[(rec["analyte"], rec["category"])] = value
    return out
