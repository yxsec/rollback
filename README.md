# RollGain

This repository accompanies the RollGain paper, *Exploiting Ethereum Rollback Semantics: Profit-Driven Attack Synthesis and Off-Chain Misinterpretation Testing*. It contains the benchmark datasets and a standalone off-chain trace-analysis module. Attack synthesis and PoC-generation components are not included in this release. Their publication will be considered separately after security and misuse review.

- [Dataset](dataset/) — 43 profitable-contract samples and 14 honeypot and trap-behavior samples.
- [Off-chain trace analysis](off-chain/) — labels committed and reverted calls from EVM call traces.

## Citation

```bibtex
@inproceedings{Liu2026EER,
  author = {Liu, Yixuan and Li, Xinlei and Li, Yi},
  booktitle = {Proceedings of the 35th ACM SIGSOFT International Symposium on Software Testing and Analysis (ISSTA)},
  month = oct,
  title = {Exploiting {Ethereum} Rollback Semantics: Profit-Driven Attack Synthesis and Off-Chain Misinterpretation Testing},
  year = {2026}
}
```
