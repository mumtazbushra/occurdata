# Check of synthetic_occurrence_with_errors.csv

- Data rows: 65
- Usable rows: 60
- Errors: 6
- Warnings: 0

| Row | Level | Problem |
|---|---|---|
| 62 | error | collection_date must be written YYYY-MM-DD |
| 63 | error | result_ppb is not a number: 'abc' |
| 63 | error | state 'ZZ' is not a U.S. state or territory code |
| 64 | error | analyte 'Zn' is not one of Pb, Cd, As, iAs, Hg |
| 65 | error | detected is no but result_ppb 6 is above the LOD 1 |
| 66 | error | duplicate of row 2 (same sample_id and analyte) |

Result: the file has errors; rows with errors are left out of any summary.
