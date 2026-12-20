# Question Lab 数学命题工作流

[English guide](README.md) · [项目首页](../README.md#中文说明)

按数学领域选择题材，按策略决定如何出题。先修知识、难度和是否有参考解彼此独立。命题系统只输出候选题，不启动解题。

## 从一个对象出发

在源码目录运行以下命令。Python 3.10 及以上版本可直接运行。

```shell
python examples/replay.py runs/grid
python -m qlab run --work runs/new --config configs/file.json --workflow object --subjects convex_geometry --strategies random_geometry --axes configs/axes.json
python -m qlab resume --work runs/new --config configs/file.json
```

第一条用存档演示，不调用模型。第二条建立新任务。每次暂停时让对应 Agent 读取屏幕提示的 request.json 文件，将返回的 JSON 数组写入同名 reply.json，再执行第三条继续。不同轮次使用独立文件。自动化接入见 [协议](docs/protocol.md)。

在 object 流程中，设计员选择对象、作用方式、观测量和求解目标，检查定义与退化，再提出可选深化。可通过 [axes.json](configs/axes.json) 只锁定部分字段，删掉 --axes 则全部由 Agent 决定。独立设计复核员检查对象是否存在、观测是否平凡、目标是否明确且有数学价值。可通过、退回重设或要求深化。仅退回有问题的方案，重设时仍要遵守锁定条件。通过后由命题员撰写自含题面，另一位审题员核对设计与可验收性。设计和题面各有一次额外修订机会，可用 --revisions 调整。允许未知答案，不能将数值拟合写成定理。

## 可选流程

- `object`　组合数学对象、作用或约束、一个或多个观测量和求值目标，可自由扩展。随机问题写明分布、依赖性和例外。明确目标的定义域、极限存在性以及无闭式时可接受的输出。只给设计，不猜答案。
- `transform`　从给定母题抽出核心结构，只更改一个实质条件。比较原结论适用范围，排除换符号和只换数字的重复题。
- `experiment`　从给定实验中找候选规律。区分数据与推断，提出未参与拟合的检验和可反驳的数学命题。
- `construction`　设计满足约束的对象与可机械检查的提交协议。把可达性和全局最优分开验收。
- `counterexample`　选一个可能失败的全称断言。若没有可验证的反例则允许证明或反驳。区分发现、最小性和分类完备性。
- `literature`　从有引文依据的材料提取一个定义或结论，明确适用假设。独立衍生新目标，确保无需原始资料即可读题。
- `open`　命题真值未知。明确量词、正向证明任务和反例证书。不能以排中律本身作为答案。
- `cross`　使每个选定的学科都贡献不可省略的数学步骤。写清接口和 A 到 B 的联系，不能只替换术语。
- `benchmark`　用已有论文的原结论做先验题，可直接证明、判断真伪或遮住结果求值。[导入与审核](docs/benchmark.md) · [两道直测题](examples/benchmark/public/questions.md)
- `direct`　直接按策略命题，不单设设计轮。

在 transform 和 experiment 中用 --source 提供母题或实验数据。cross 配合 --combine 使用。设计、命题、审题和文献阅读均可选择不同的服务、外部命令或文件交接。没有指定服务时用文件模式。不同服务的密钥通过环境变量注入。配置中的命令在本机执行，请只用可信配置。

## 命题实例

- [代数拓扑高难题](examples/topology/public/questions.md)　用杯积环与系数变换辨认射影丛。
- [代数拓扑与线性代数交叉题](examples/persistence/public/questions.md)　从参数化关系矩阵计算持续条形码，直接证明交错距离。
- [组合数学与博弈题](examples/elementary/public/questions.md)　拨灯博弈、滑动窗口逆向计数与排班构造。
- [研究题](examples/research/public/questions.md)　平面曲线奇点、三正则图与合并随机过程。

上述题目为 Agent 候选稿，未进行完整证明、文献查重或难度实测。仅将 public 目录交给解题员。


## 选择主题和难度

```shell
python -m qlab list workflows
python -m qlab list strategies --subject algebraic_topology
python -m qlab run --work runs/top --config configs/file.json --workflow cross --subjects algebraic_topology linear --combine --strategies cup_product --profile graduate-hard
python -m qlab run --work runs/play --config configs/file.json --subjects combinatorics --strategies elementary_count lower_bound --level "初等组合数学" --profile hard
python -m qlab --pack configs/extension.json run --config configs/file.json --work runs/custom --subjects tomography --strategies ambiguity --workflow inverse
```

多个领域与策略默认两两组合，--combine 表示同题交叉。--count 控制每个组合的重复数。--profile 可用 hard、graduate-hard、research，也可用 --difficulty 自行描述要求。--language 控制输出语言。[外部扩展示例](configs/extension.json) 展示如何增加新的数学领域、方法和设计字段。资源包只含数据，不执行脚本。

## 发布与复核

每轮只重写 REVISE 项，默认最多追加一轮。ACCEPT 项进入 batch/public，REJECT 项及未通过的修订留在工作目录。审题通过不代表已经证明。公开部分只有题号、题名与题面。工作记录及 batch/private 含来源、设计和核验说明，盲测时应隔离整个工作区。请按题族划分数据，避免同一母题的变式泄漏。

[来源库与 GitHub 同步](SOURCES.md) · [策略索引](STRATEGIES.md)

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
