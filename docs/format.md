# Data format

A CSV file with a header row. One row is one analyte measured in one sample. Lines starting with `#` are ignored.

## Required columns

| Column | Content |
|---|---|
| `sample_id` | Identifier of the sample. The same identifier is used for every analyte measured in that sample. |
| `category` | Food category, from a fixed list of your own, for example `fruit puree`. |
| `analyte` | `Pb`, `Cd`, `As`, `iAs` (inorganic arsenic) or `Hg`. Other codes can be allowed with `--analytes`. |
| `result_ppb` | Concentration in micrograms per kilogram (ppb), as sold. Empty when not detected. |
| `lod_ppb` | Limit of detection of the method for this analyte and matrix, in ppb. Always given. |
| `detected` | `yes` or `no`. |
| `collection_date` | Date the sample was bought or collected, written YYYY-MM-DD. |
| `method` | Method of measurement, for example `ICP-MS`. |

## Optional columns

| Column | Content |
|---|---|
| `state` | Two-letter code of the U.S. state or territory where the sample was collected. |
| `loq_ppb` | Limit of quantification in ppb. Must not be below `lod_ppb`. |
| `lab_id` | Code of the laboratory. |
| `notes` | Free text. |

## Rules

- One row for each sample and analyte. A second row for the same pair is an error.
- `detected` = `no`: leave `result_ppb` empty. A value above `lod_ppb` is an error.
- `detected` = `yes`: `result_ppb` is required. A value below `lod_ppb` gives a warning.
- Do not put brand names or other identifying details in a file you intend to publish unless you are free to do so.
