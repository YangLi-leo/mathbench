# Question Lab 数学命题

[English guide](README.md) · [项目首页](../README.md#中文说明) · [策略索引](STRATEGIES.md) · [来源库](SOURCES.md)

**学科 × 策略 → 设计员 → 命题员 → 独立审题员 → 候选题库**

设计员阅读材料，选定结构、目标和验收办法，无需事先知道答案。命题员依此写成自含题面。审题员检查定义、退化情形、数学价值和验收办法。退修时只重写有问题的题目。

## 快速上手

在本目录用 Python 3.10+ 运行 `python examples/replay.py runs/demo` 即可离线回放。新任务使用新目录。每次执行 resume 前，把 Agent 的 JSON 回复保存到命令行指定的文件。审题用独立会话。

```shell
python -m qlab list subjects
python -m qlab list strategies
python -m qlab run --work runs/shape --subjects convex_geometry --strategies object --config configs/file.json
python -m qlab resume --work runs/shape --config configs/file.json
```

## 选择策略

- `object` 由设计员组合对象、作用或约束、一个或多个观测量与求解目标，审题员检查是否平凡或退化。
- `literature` 配合 `--source paper.txt`，由设计员阅读材料，标明原结论与新增问题，审题员核对依据。
- `transfer` 和 `experimental` 分别从母题和实验数据出发。未知真假的命题可用 `open_proof`。
- 闭式发现、纪录改进、未知构造、数学证书、精确求值与证明也沿用这三步。

多个策略分别出题。跨学科合出一道题可选多个学科并加 `--combine`，用 `--focus` 补充具体要求。

仅将 `batch/public/` 交给解题员。审题通过表示题面入选，正确性、原创性和实际难度仍需另行验证。

[接入 Agent](docs/protocol.md) 支持文件、命令和 API。需要时可用 `--extract` 单独摘录文献、`--axes` 锁定并复核设计参数、`--verifier` 启用[提交验收](docs/research.md)。已有定理可用于[盲测](docs/benchmark.md)。

## 数学领域索引




|方向|命令中的 ID|选题范围|推荐策略|
|---|---|---|---|
|初等代数与算术|arithmetic|整除、同余、进位、比例、方程、整式不等式|elementary_arithmetic、hidden_structure、counterexample|
|数论|number_theory|丢番图方程、数列、加性数论、解析数论、代数数论|specialize、conditional、open_proof|
|组合数学|combinatorics|逆向计数、极值、设计、生成函数、Ramsey 理论|elementary_count、elementary_extreme、construction|
|组合博弈与决策|games|轮流操作、必胜策略、信息不对称、查询复杂度|elementary_game、elementary_logic、optimization|
|图论|graphs|匹配、连通性、着色、随机图、极值图论|counterexample、overlap_moments、construction|
|欧氏与离散几何|euclidean|尺规作图、拼接、棋盘、距离与构型|elementary_grid、elementary_extreme、construction|
|概率论|probability|条件抽样、停止时间、耦合、极限定理|elementary_probability、stochastic_process、composition|
|统计与信息论|statistics|充分统计量、估计、熵、最优决策|identifiability、optimization、lower_bound|
|抽象代数|algebra|群、环、域、表示论、模与同调代数|structure_invariant、counterexample、classification|
|线性代数与矩阵论|linear|矩阵谱、正定性、张量、秩与分解|specialize、classification、degeneration|
|代数几何|algebraic_geometry|射影簇、奇点、相交理论、模空间、实枚举几何|singularity、lines、moduli、real_schubert、degeneration|
|代数拓扑|algebraic_topology|基本群与覆盖空间、胞腔同调、上同调环、纤维化、谱序列、示性类、稳定同伦|cell_complex、cup_product、covering、spectral_sequence、characteristic_class、homotopy|
|几何与低维拓扑|geometric_topology|纽结与链环、曲面分类、三维流形、手术|surgery、covering、structure_invariant|
|微分与黎曼几何|differential_geometry|曲率、测地线、联络、辛结构、谱几何|differential、characteristic_class、rigidity|
|凸几何与积分几何|convex_geometry|混合体积、随机截面、凸包、赋值|shape_variation、random_geometry、optimization|
|实分析与测度论|real_analysis|函数空间、测度收敛、积分变换、逼近|analysis、counterexample、classic|
|复分析|complex_analysis|共形映射、解析延拓、多复变、留数|analysis、rigidity、degeneration|
|泛函分析与调和分析|functional|算子、Banach 空间、傅里叶分析、群表示|harmonic、analysis、lower_bound|
|微分方程|equations|偏微分方程、常微分方程、正则性、爆破与能量估计|conditional、scaling、stability|
|动力系统与遍历论|dynamics|不变测度、分岔、混沌、混合性|dynamics、stability、open_proof|
|最优化与运筹学|optimization|线性规划、离散优化、对偶、变分问题|optimization、lower_bound、construction|
|数理逻辑与基础|logic|可判定性、模型论、集合论、类型论、证明论|elementary_logic、lean、counterexample|
|理论计算机科学|computing|算法、数据结构、自动机、图算法、通信复杂度|lower_bound、construction、hidden_structure|
|数值分析与科学计算|numerics|收敛阶、区间计算、条件数、误差传播|stability、experimental、analysis|
|数学物理|math_physics|谱曲线、统计力学、随机矩阵、场论中的数学模型|physics、scaling、harmonic|
|范畴论与表示论|category|函子、伴随、导出范畴、表示的分类|classification、structure_invariant、conditional|
