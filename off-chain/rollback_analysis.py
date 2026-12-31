"""RollGain §4.2.1. Label nested callTracer frames by their path."""
import argparse
import json
import os
import subprocess
from collections.abc import Mapping
from pathlib import Path


def analyze_call_trace(trace, receipt_status=None):
    """Partition nested callTracer frames, including the transaction root."""
    tx_hash = None
    if isinstance(trace, Mapping) and "trace" in trace and "type" not in trace:
        status = trace.get("receiptStatus", trace.get("status"))
        if status is not None and receipt_status is not None and status != receipt_status:
            raise ValueError("conflicting receipt statuses")
        if receipt_status is None:
            receipt_status = status
        tx_hash = trace.get("txHash")
        trace = trace["trace"]
    if receipt_status is not None and (type(receipt_status) is not int or receipt_status not in (0, 1)):
        raise ValueError("expected receipt status 0, 1 or None")
    if isinstance(trace, Mapping) and ("jsonrpc" in trace or "result" in trace):
        if trace.get("error") is not None:
            raise ValueError(f"JSON-RPC error: {trace['error']}")
        trace = trace.get("result")
    committed, reverted, direct_failures = [], [], []
    tree = {}
    stack = [(trace, tree, [], None)]
    while stack:
        frame, node, path, inherited_source = stack.pop()
        inherited = inherited_source is not None
        if not isinstance(frame, Mapping) or not isinstance(frame.get("type"), str) or not frame["type"].strip():
            raise ValueError(f"missing call frame type at {path}")
        children = frame.get("calls", [])
        if not isinstance(children, list):
            raise ValueError(f"expected calls array at {path}")
        direct = False
        direct_reason = None
        for field in ("error", "revertReason"):
            message = frame.get(field)
            if message is not None and not isinstance(message, str):
                raise ValueError(f"expected string or null for {field} at {path}")
            if message and message.strip():
                direct = True
                if direct_reason is None:
                    direct_reason = message.strip()
        if not path:
            if receipt_status == 1 and direct:
                raise ValueError("root frame disagrees with successful receipt")
            if receipt_status == 0 and not direct:
                node["failureInferredFromReceipt"] = True
                direct = True
                direct_reason = "receipt status=0; root error omitted by trace"
        failed = direct or inherited
        (reverted if failed else committed).append(path)
        if direct:
            direct_failures.append({
                "traceAddress": path,
                "error": frame.get("error"),
                "revertReason": frame.get("revertReason"),
                "reason": direct_reason,
                **({"inferredFromReceipt": True} if node.get("failureInferredFromReceipt") else {}),
            })
        node.update({key: frame[key] for key in
                     ("type", "from", "to", "value", "error", "revertReason")
                     if key in frame})
        node.update(traceAddress=path, directFailure=direct,
                    revertedAncestor=inherited, reverted=failed,
                    calls=[{} for _ in children])
        if direct_reason:
            node["rollbackReason"] = direct_reason
        elif inherited:
            node["rollbackAncestorPath"] = inherited_source[0]
            if inherited_source[1]:
                node["rollbackReason"] = inherited_source[1]
        child_source = (path, direct_reason) if direct else inherited_source
        for i in reversed(range(len(children))):
            stack.append((children[i], node["calls"][i], path + [i], child_source))

    kind = "unknown" if receipt_status is None else (
        "full" if receipt_status == 0 else "partial" if reverted else "none")
    return dict(receiptStatus=receipt_status, rollbackType=kind, callTree=tree,
                maxDepth=max(map(len, committed + reverted)),
                directFailureCalls=direct_failures,
                directFailureCallCount=len(direct_failures),
                committedCalls=committed, revertedCalls=reverted,
                committedCallCount=len(committed), revertedCallCount=len(reverted),
                **({"txHash": tx_hash} if tx_hash else {}))


def trace_transaction(rpc_url, tx_hash):
    from web3 import Web3
    if rpc_url.startswith(("wss://", "ws://")):
        provider = Web3.LegacyWebSocketProvider(
            rpc_url, websocket_timeout=45, websocket_kwargs={"max_size": 32 * 1024 * 1024})
    else:
        provider = Web3.HTTPProvider(rpc_url, request_kwargs={"timeout": 45})
    client = Web3(provider)
    receipt = client.eth.get_transaction_receipt(tx_hash)
    options = dict(tracer="callTracer", tracerConfig=dict(onlyTopCall=False, withLog=False))
    frame = client.manager.request_blocking("debug_traceTransaction", [tx_hash, options])
    return dict(txHash=tx_hash, **analyze_call_trace(frame, receipt.get("status")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", type=Path)
    source.add_argument("--tx", help="Transaction hash to trace")
    parser.add_argument("--status", choices=[0, 1], type=int)
    parser.add_argument("--rpc-url", help="RPC endpoint for --tx. Falls back to the ROLLGAIN_RPC_URL environment variable.")
    parser.add_argument("--svg", type=Path, help="Write the annotated call tree as SVG")
    parser.add_argument("--png", type=Path, help="Write the annotated call tree as PNG")
    args = parser.parse_args()
    if args.file and any(path and path.resolve() == args.file.resolve()
                         for path in (args.svg, args.png)):
        parser.error("use a separate output path for image files")
    if args.file:
        raw = json.loads(args.file.read_text(encoding="utf-8"))
        result = analyze_call_trace(raw, args.status)
    else:
        rpc_url = args.rpc_url or os.getenv("ROLLGAIN_RPC_URL")
        if args.status is not None or not rpc_url:
            parser.error("--tx requires --rpc-url or the ROLLGain RPC environment variable")
        result = trace_transaction(rpc_url, args.tx)
    if args.svg or args.png:
        status_label = "unknown" if result["receiptStatus"] is None else str(result["receiptStatus"])
        lines = ["digraph calltree {", "graph [rankdir=TB, bgcolor=white, nodesep=0.12, ranksep=0.28, pad=0.18, size=\"24,16\", ratio=compress, labelloc=t, labeljust=l, fontsize=12, label=\"Receipt status {} | {} rollback | {} committed / {} reverted\"];".format(
            status_label, result["rollbackType"], result["committedCallCount"], result["revertedCallCount"]),
            "node [shape=box, style=\"rounded,filled\", fontname=\"Helvetica\", fontsize=7, margin=\"0.05,0.03\"];",
            "edge [color=\"#7b8490\", arrowsize=0.55];"]
        counter = 0
        pending = [(result["callTree"], "n0")]
        while pending:
            node, name = pending.pop()
            path = node["traceAddress"]
            call_type = str(node["type"])
            target = str(node.get("to", "")) or "(no target)"
            path_label = "root" if not path else ".".join(map(str, path if node["directFailure"] else path[-4:]))
            reason = node.get("rollbackReason")
            if reason:
                reason = reason.replace("\\", "/").replace('"', "'").replace("\n", " ")
                if len(reason) > 54:
                    reason = reason[:51] + "..."
            if node.get("rollbackAncestorPath") is not None:
                ancestor = ("root" if not node["rollbackAncestorPath"]
                            else ".".join(map(str, node["rollbackAncestorPath"][-4:])))
                reason = "via {}: {}".format(ancestor, reason or "reverted")
            label = "{} {}".format(path_label, call_type)
            if reason:
                label += "\\n" + reason
            if node["directFailure"]:
                fill, stroke, penwidth = "#f5a3a3", "#a51f1f", 3
            elif node["reverted"]:
                fill, stroke, penwidth = "#ffe9cf", "#b56b18", 1.5
            else:
                fill, stroke, penwidth = "#dff3e4", "#287d3c", 1.5
            label = label.replace('"', "'")
            lines.append('{} [label="{}", tooltip="{} | {} | {}", fillcolor="{}", color="{}", penwidth={}];'.format(
                name, label, str(path), target, reason or ("committed" if not node["reverted"] else "reverted"),
                fill, stroke, penwidth))
            for child in node.get("calls", []):
                counter += 1
                child_name = "n{}".format(counter)
                lines.append("{} -> {};".format(name, child_name))
                pending.append((child, child_name))
        lines.append("}")
        dot = "\n".join(lines)
        for path, fmt in ((args.svg, "svg"), (args.png, "png")):
            if path:
                completed = subprocess.run(["dot", "-T" + fmt], input=dot.encode("utf-8"),
                                           capture_output=True, check=True)
                path.write_bytes(completed.stdout)
    print(json.dumps(result, indent=2))
