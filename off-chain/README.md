# RollGain Trace

Standalone call tree labels for RollGain's rollback rule. A frame reverts when it reports a nonblank error or has a reverted ancestor. A failed receipt also marks the root reverted when the trace omits its error. Results include receipt status, the call tree, committed/reverted paths, and direct failure locations with reasons.

Each scenario has its own folder under `examples/fail/` or `examples/success/`, with its trace, SVG, and PNG. Full rollback cases include root errors. Partial cases have child failures while the transaction root succeeds. Examples cover revert, require, assert, invalid opcode, out of gas, caught calls, value transfers, two deep mainnet traces, and a mainnet status=0 trace with root error and nested calls. `examples/dune/` contains the SQL example.

Run `python3 rollback_analysis.py --file examples/fail/mainnet-depth15/mainnet-depth15.json --svg examples/fail/mainnet-depth15/mainnet-depth15.svg --png examples/fail/mainnet-depth15/mainnet-depth15.png`. Graphviz `dot` is needed to render images. For RPC mode, install `requirements-rpc.txt`, set `ROLLGAIN_RPC_URL`, then use `--tx HASH`. Run tests with `python3 -B -m unittest -v`.
