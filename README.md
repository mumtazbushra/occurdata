# occurdata

A small, dependency-free Python package with two tools for **occurrence data**: measured concentrations of toxic elements in food samples, collected so that they can be shared.

1. **`check`** tests a data file against a documented format and lists every problem with its row number.
2. **`summarize`** reports detection rates, means with non-detects handled three ways, percentiles, and the share of samples above an action level.

It was written for lead, cadmium and arsenic in processed fruit products for young children. The analyte codes can be changed on the command line.

> **Status: software only.** occurdata does arithmetic on results that you supply. It is not a validated analytical method, it has not been reviewed or endorsed by the U.S. Food and Drug Administration, AOAC INTERNATIONAL, ISO or any other body, and the example data in this repository are synthetic.

## The format

One row is one analyte measured in one sample. The columns are described in [docs/format.md](docs/format.md).

```
sample_id,category,state,collection_date,analyte,result_ppb,lod_ppb,detected,method,lab_id
S0001,fruit puree,TX,2026-03-14,Pb,4.21,1.0,yes,ICP-MS,LAB1
S0001,fruit puree,TX,2026-03-14,Cd,,0.5,no,ICP-MS,LAB1
```

A result below the limit of detection is entered with `detected` = `no` and an empty `result_ppb`. The limit of detection is always given, so that the non-detect can be used.

## Install

Python 3.9 or later. No other packages are required.

```
pip install .
```

Or run it without installing, from the repository folder:

```
set PYTHONPATH=src        (Windows)
export PYTHONPATH=src     (macOS, Linux)
python -m occurdata --help
```

## Tool 1: check

```
python -m occurdata check data.csv --out check.md
```

It reports the number of rows, usable rows, errors and warnings, and a table of problems. The exit code is 1 when the file has errors, so the command can be used in an automated check.

Errors include: a missing column or value, a result that is not a number, a date not written YYYY-MM-DD, an unknown analyte code, an unknown U.S. state code, a non-detect with a result above its limit of detection, and two rows for the same sample and analyte. A detected result below the limit of detection is a warning.

## Tool 2: summarize

```
python -m occurdata summarize data.csv --levels action_levels.csv --out summary.md
```

For each analyte and food category, and for all categories together:

- the number of samples, the number detected and the detection rate;
- the **lower-, middle- and upper-bound means**: non-detects counted as zero, as half the limit of detection, and as the limit of detection. The distance between the lower and upper bound shows how much the non-detects matter;
- the median and the 90th percentile (middle-bound values) and the highest detected result;
- with `--levels`: the number and share of samples **above the action level**, with a 95% Wilson confidence interval.

The action-level file has the columns `analyte, category, level_ppb`. Use `*` as the category for a level that applies to every category without a level of its own. Take the levels from the current official documents; the file in `examples/` is an illustration.

`summarize` stops when the file has errors. Fix them, or add `--allow-errors` to summarise the usable rows.

## Example

The files in `examples/` are **synthetic**, made with `python -m occurdata synth`. They describe no real product, brand or laboratory. `example_check.md` and `example_summary.md` are the reports produced from them.

## In Python

```python
from occurdata import read_rows, check, summarise

rows, fields = read_rows("data.csv")
records, problems = check(rows, fields)
for s in summarise(records, {("Pb", "*"): 10.0}):
    print(s.analyte, s.category, s.n, s.mean_lb, s.mean_ub, s.above)
```

## Statistics

See [docs/method.md](docs/method.md).

## Limits you should know about

- The summary describes the samples in the file. It says nothing about products that were not sampled, and a convenience sample is not representative of a market.
- Substituting a fixed value for non-detects is simple and transparent, but it is not the best estimator when many results are non-detects. The tool reports all three bounds and notes when more than half the results are non-detects.
- A non-detect whose limit of detection is above the action level cannot show that the sample is below it. The tool counts these.
- The tool does not check that a category name or method name is spelled the same way in every row. Use a fixed list.

## Tests

```
python -m unittest discover -s tests
```

## Citing

See [CITATION.cff](CITATION.cff).

## Licence

MIT. See [LICENSE](LICENSE).

## Acknowledgement

The code was written with the help of an AI coding assistant. The author reviewed it and is responsible for its content.
