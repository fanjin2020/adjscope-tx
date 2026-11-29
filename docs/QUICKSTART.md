# AdjScope-Tx Quickstart

[Chinese edition](QUICKSTART_CN.md)

| What you want to do | Where to start |
| --- | --- |
| Before measuring expression, check whether a within-group contrast is estimable and how much group fixed effects may increase its standard error | `diagnose_design` or `run.py design` |
| With normalized expression, compare the same coefficient before and after adding covariates | `compare_models` or `run.py compare` |
| Re-create the paper's tables or figures | [Reproduce the paper's results](#reproduce-the-papers-results) |

## Set up

Run the commands from the repository root. The Python API is included in the
source tree; there is no separate package to install. The two diagnostics below
run in Python without R or the original study data. Use Python 3.12 and an
isolated environment.

```bash
git clone https://github.com/fanjin2020/adjscope-tx.git
cd adjscope-tx
python -m venv .venv
```

Activate the environment with `./.venv/Scripts/Activate.ps1` in Windows
PowerShell, or `source .venv/bin/activate` on macOS and Linux. If PowerShell
blocks activation, use `./.venv/Scripts/python.exe` in place of `python`
in the remaining commands.

```bash
python -m pip install numpy==2.2.6 pandas==2.2.3 scipy==1.15.3
```

## Run a complete Python example

This example uses 24 samples in six cages and two simulated genes. It first
checks the design without expression data, then compares the genotype
coefficient with and without a quality covariate on the same samples.

```python
import numpy as np
from adjscope_tx import compare_models, diagnose_design

rng = np.random.default_rng(42)
n = 24
cage = np.repeat(np.arange(1, 7), 4)
genotype = np.array([0] * 4 + [1] * 4 + [0, 0, 1, 1] * 4)
age = rng.normal(size=n)

# Design-stage check, with no expression data.
design = diagnose_design(genotype, cage, covariates=age[:, None])
print("Within-cage contrast estimable:", design["within_estimable"])
print("Conditional EWI:", design["conditional_ewi"])
print("SE multiplier:", design["homoskedastic_se_multiplier"])

# Paired comparison using simulated normalized expression.
quality = 0.8 * genotype + rng.normal(size=n)
baseline = np.column_stack((np.ones(n), genotype, age))
adjusted = np.column_stack((baseline, quality))
expression = 0.4 * genotype[:, None] + quality[:, None] * [1.2, 0.0]
expression += rng.normal(scale=0.5, size=(n, 2))

comparison = compare_models(
    expression, baseline, adjusted, target=1,
    variance="model", gene_ids=["gene_A", "gene_B"],
)
for gene in comparison["genes"]:
    print(gene["gene_id"], gene["delta"],
          (gene["ci_lower"], gene["ci_upper"]), gene["q_value"])
```

`target=1` selects the second column (genotype) using zero-based indexing.
The target column must have the same position and values in both designs.
Use nested, full-rank designs: the adjusted design adds columns to the baseline
design in this example. Expression rows are samples and columns are genes.
Use the same samples in the same order in the expression matrix and both designs.

## Read the results

- **Design:** `within_estimable` indicates whether the within-group contrast
  is estimable. `conditional_ewi` is the fraction of exposure information
  retained after adding group fixed effects to the baseline design.
  `homoskedastic_se_multiplier` predicts the ratio of standard errors
  with versus without those effects under unit weights and a common residual
  variance. These diagnostics do not estimate the false discovery rate (FDR).
- **Coefficient change:** `delta` is the adjusted coefficient minus the baseline
  coefficient. `paired_se` and `ci_lower`/`ci_upper` describe the uncertainty
  of that difference (95% interval by default). `se_ratio` compares the two
  models' standard errors; it is not the standard error of the difference.
- **Multiple testing:** `q_value` is the Benjamini-Hochberg (BH) adjusted value
  for the paired test in a single family containing all supplied genes.
  When `status="unavailable"`, the test could not be computed. Its planned
  position contributes `p=1` to BH, but this does not imply no change.
- **Weights and variance:** Omit `weights` for unit weights, or supply one
  finite, positive weight per sample, shared across genes and both models.
  `variance="hc3"` uses HC3 variance with an approximate *t* reference.
  The API does not normalize counts, estimate voom weights, moderate
  variances, or reapply BH across alternative testing families.

## Use your own CSV files

Every CSV needs a unique, nonempty `sample_id` for each row. For paired
comparisons, the expression, design and optional weight files must have
identical sample IDs in the same order. Encode predictors as finite numbers
and include an intercept column in each design. Group labels such as cage IDs
can be strings.

| File | Example header |
| --- | --- |
| `metadata.csv`, for design diagnostics | `sample_id,genotype,cage,age` |
| `expression.csv`, normalized expression | `sample_id,gene_A,gene_B` |
| `baseline.csv`, baseline design | `sample_id,intercept,genotype,age` |
| `adjusted.csv`, adjusted design | `sample_id,intercept,genotype,age,quality` |
| `weights.csv` (optional), one shared weight per sample | `sample_id,weight` |

For these commands, put the CSVs in a `my_data` directory next to the repository.
Choose output directories outside the repository that do not yet exist.

```bash
python run.py design --metadata ../my_data/metadata.csv --exposure genotype --group cage --covariates age --output ../adjscope-design
python run.py compare --response ../my_data/expression.csv --baseline ../my_data/baseline.csv --adjusted ../my_data/adjusted.csv --target genotype --output ../adjscope-compare
```

To use the optional weights, append `--weights ../my_data/weights.csv` to
the comparison command. Both commands write `summary.json` and an
`inputs.json` file with input fingerprints. The comparison also writes one
row per gene to `genes.csv`. Run `python run.py design --help` or
`python run.py compare --help` to see all options.

## Reproduce the paper's results

Export the supplementary workbook and CSVs from the recorded evidence bundled
with the repository. This does not download study data or refit models.

```bash
python -m pip install -r requirements.txt
python run.py verify
python run.py report --kind publication --output ../adjscope-paper-tables
```

To redraw the figures, follow the [CMPB figure instructions](../README.md#reproduce-the-cmpb-figures).
To recalculate results from the original public inputs, follow the
[full analysis workflow](../README.md#compute-from-public-inputs)
in the pinned Linux, Python and R environment.
