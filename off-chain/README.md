# RollGain Trace

Labels EVM call frames as committed or reverted using a transaction trace and receipt.

Install the RPC dependency, set `ROLLGAIN_RPC_URL` to an endpoint that supports `debug_traceTransaction`, then run:

```sh
python3 -m pip install -r requirements-rpc.txt
export ROLLGAIN_RPC_URL="https://YOUR_RPC_ENDPOINT"
python3 rollback_analysis.py --tx 0xTRANSACTION_HASH
```

`examples/` contains success and failure traces with call tree images. `examples/dune/example.sql` is a DuneSQL example.
