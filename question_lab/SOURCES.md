# Research sources

The built-in [source cards](qlab/sources.json) identify the origin of a topic. OpenAI entries link to revision-pinned GitHub materials. Anthropic entries are institutional reports. The arXiv dates refer to initial submission. Topic notes are editorial and do not certify mathematical correctness.

## Importing the OpenAI mathematics catalog

```shell
python sync_openai.py --out catalogs/math.json
python -m qlab list sources --catalog catalogs/math.json --subject algebraic_topology
python -m qlab run --config configs/file.json --work runs/paper --strategies literature --catalog catalogs/math.json --refs oa-064-01 --subjects algebraic_geometry algebraic_topology --combine --focus degeneration --profile research
```

The importer reads [CONTENTS.md](https://github.com/openai/math/blob/d8a83e95f2784780115951f4e26343f0de305676/CONTENTS.md) at a fixed commit. It validates the document totals before selecting families through the explicit subject routing table in sync_openai.py. The snapshot has 752 manuscripts across 380 families. The selected subset has 243 manuscripts across 134 families. Date denotes snapshot date. A family Lean index only means the family has a link to Lean documentation. Check proof coverage for the specific manuscript.

To update, inspect the new upstream revision and subject mapping, then pass --commit with a full commit SHA and --date YYYY-MM-DD and choose a fresh output. Import an existing copy with --local PATH. IDs such as oa-064-01 are positional within a snapshot. Preserve the snapshot and pinned URLs with the run. Generated catalogs are excluded from the source bundle. Their contents remain subject to upstream terms.

## Testing an existing result

Use [statement import](docs/benchmark.md) to select one theorem and its definitions by location. This path preserves the original conclusion. The literature path creates a separate question inspired by supplied material.

## Reference handling

Use --catalog for a local array of cards, --refs to select IDs and --source to supply UTF-8 text such as a paper excerpt with its bibliographic details. A file path or URL in a card does not load the paper. By default the designer reads the material. With `--extract`, a separate reader extracts objects, definitions, operations, claims, dependencies and potential questions from supplied text only. In that mode the harness checks for a literal excerpt and stores the selected references with accepted items. The reviewer must check that each claimed dependency is justified. Do not send materials to a service unless permitted.

The source utilities lines.py, graphs.py and hulls.py output evidence.json. These are optional experiments for the author, not answer keys. For example:

```shell
python graphs.py --limit 6 --count 4 --out runs/graphs
python -m qlab run --config configs/file.json --work runs/conjectures --strategies counterexample --subjects graphs --source runs/graphs/evidence.json
```

## Built-in references

- `oa-math` [Mathematics manuscript collection](https://github.com/openai/math/blob/d8a83e95f2784780115951f4e26343f0de305676/CONTENTS.md) · OpenAI · 2026-12-15
- `oa-ten` [Ten Advances in Mathematics and Theoretical Computer Science](https://github.com/openai/ten-proofs/blob/94bc0feb6a9ff12c7d31d6de640a725c9d43d2b6/README.md) · OpenAI · 2026-08-02
- `oa-fluid` [Finite time blowup for Navier–Stokes and Euler equations](https://github.com/openai/NavierStokesAndEuler/blob/f9e8bc5b38b6e212696e8a30e3e91517af887bbd/README.md) · OpenAI · 2026-09-10
- `ant-flt` [Formalizing Fermat's Last Theorem](https://www.anthropic.com/research/formalizing-fermats-last-theorem) · Anthropic · 2026-09-04
- `ant-formal` [Introducing Claude Fable 5.2 and Claude Mythos 5.2](https://www.anthropic.com/claude-fable-and-mythos-5-2) · Anthropic · 2026-11-09
- `ant-spectrum` [Claude solves two open problems in the physics of black holes](https://www.anthropic.com/research/claude-black-hole-physics) · Anthropic · 2026-11-17
- `ax-persistence` [The structure and stability of persistence modules](https://arxiv.org/abs/1207.3674) · arXiv · 2012-07-16
- `ax-real` [Integral Deligne Cohomology for Real Varieties](https://arxiv.org/abs/0810.2058) · arXiv · 2008-10-13
- `ax-wall` [Wall-crossing structures in Donaldson-Thomas invariants, integrable systems and Mirror Symmetry](https://arxiv.org/abs/1303.3253) · arXiv · 2013-03-13
- `ax-bootstrap` [Fast Conformal Bootstrap and Constraints on 3d Gravity](https://arxiv.org/abs/1903.06272) · arXiv · 2019-03-14
- `ax-rep` [Determining a semisimple group from its representation degrees](https://arxiv.org/abs/math/0308033) · arXiv · 2003-08-05

## 研究评测方法

来源索引收录 [HorizonMath](https://github.com/ewang26/HorizonMath)、[MathConstruct](https://github.com/eth-sri/mathconstruct)、[IMO-GradingBench](https://imobench.github.io/)、[Formal Conjectures](https://github.com/google-deepmind/formal-conjectures) 和 [MathBench](https://mathbench.ai/)。这些条目提供方法线索，具体命题应附原始文献与可核对的基准。
