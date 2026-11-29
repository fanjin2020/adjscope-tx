# AdjScope-Tx 快速上手

| 你想做什么 | 用哪个入口 |
| --- | --- |
| 还没有表达数据，想知道加入笼或组固定效应后，目标系数是否还能估计、标准误会增加多少 | `diagnose_design` 或 `run.py design` |
| 已有归一化表达数据，想比较调整前后的同一个系数 | `compare_models` 或 `run.py compare` |
| 想核对论文表格或重画论文图 | [复现论文结果](#复现论文结果) |

## 准备环境

下载或克隆完整源码，然后在仓库根目录运行。Python API 随源码提供，不需要安装一个单独的 AdjScope-Tx 包。下面两个诊断只需 Python，不需要 R 或论文原始数据。推荐用 Python 3.12 和独立环境。

```bash
git clone https://github.com/fanjin2020/adjscope-tx.git
cd adjscope-tx
python -m venv .venv
```

激活环境：Windows PowerShell 用 `./.venv/Scripts/Activate.ps1`，macOS/Linux 用 `source .venv/bin/activate`。如果 PowerShell 阻止激活，可以直接用 `./.venv/Scripts/python.exe` 代替下文的 `python`。

```bash
python -m pip install numpy==2.2.6 pandas==2.2.3 scipy==1.15.3
```

## 跑一个完整的 Python 示例

示例有 24 个样本、6 个笼和 2 个模拟基因。第一步不使用表达数据；第二步在同一批样本上比较加入质量协变量前后的基因型系数。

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

这里 `target=1` 是从 0 开始计数的第二列，即基因型列。两个模型的该列必须在同一位置、取值相同；扩展设计应包含基线设计，两个设计都要满秩。表达矩阵的行是样本、列是基因，必须与两个设计的样本顺序一致。

**怎么看结果**

- `within_estimable` 表示组内对比是否可估；`conditional_ewi` 表示在基线协变量给定时保留的组内信息比例。`homoskedastic_se_multiplier` 在单位权重和共同残差方差下预测「有组固定效应 / 无组固定效应」的标准误比；不可估时不要解释这个比值。它不预测 FDR。
- `delta` 是扩展模型系数减去基线模型系数；`paired_se`、`ci_lower`、`ci_upper` 是差值的配对标准误和区间（默认 95%）。`se_ratio` 是两个模型的标准误比，不是差值的配对标准误。
- `q_value` 是以此次传入的全部基因为一个检验家族得到的 BH 校正值。`status="unavailable"` 表示不能检验；此时只在计算 BH 时用 `p=1` 占位，不能解读为没有变化。
- 省略 `weights` 时使用单位权重；也可传入由同一批样本对应的一维、有限且为正的共享权重。`variance="hc3"` 提供采用近似 *t* 参考分布的 HC3 结果。此接口不做计数归一化、voom 权重估计或经验贝叶斯调节，也不负责重划 BH 家族。

## 用自己的 CSV

每个文件都需要唯一且非空的 `sample_id`。做配对比较时，表达、设计和可选权重文件的 ID 和行顺序必须完全一致。除分组列外，需要用于计算的列均应是有限数值；设计矩阵要显式包含截距，并把分类协变量编码成数值列。

| 文件 | 示例表头 |
| --- | --- |
| `metadata.csv`：设计期诊断 | `sample_id,genotype,cage,age` |
| `expression.csv`：已归一化的表达量 | `sample_id,gene_A,gene_B` |
| `baseline.csv`：基线设计 | `sample_id,intercept,genotype,age` |
| `adjusted.csv`：扩展设计 | `sample_id,intercept,genotype,age,quality` |
| `weights.csv`：可选，每个样本一个共享权重 | `sample_id,weight` |

例如将 CSV 放在仓库旁边的 `my_data` 文件夹。输出路径必须在仓库之外，而且尚不存在。

```bash
python run.py design --metadata ../my_data/metadata.csv --exposure genotype --group cage --covariates age --output ../adjscope-design
python run.py compare --response ../my_data/expression.csv --baseline ../my_data/baseline.csv --adjusted ../my_data/adjusted.csv --target genotype --output ../adjscope-compare
```

需要权重时给第二条命令加上 `--weights ../my_data/weights.csv`。设计诊断的结果在 `summary.json`；比较结果另有逐基因的 `genes.csv`。两个命令的 `inputs.json` 都记录输入文件指纹。用 `python run.py design --help` 或 `python run.py compare --help` 查看参数。

## 复现论文结果

从仓库内的固定证据重导出论文补表和 CSV，无需重新拟合模型或下载研究数据：

```bash
python -m pip install -r requirements.txt
python run.py verify
python run.py report --kind publication --output ../adjscope-paper-tables
```

重画投稿图见 [CMPB 绘图说明](../README.md#reproduce-the-cmpb-figures)。要从原始公开输入重新计算，使用 [完整分析流程](../README.md#compute-from-public-inputs) 的锁定 Linux/Python/R 环境；上面的两条 Python 诊断不替代该流程。
