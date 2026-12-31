import unittest

from rollback_analysis import analyze_call_trace

PARTIAL = {
    "type": "CALL", "value": "0x0",
    "calls": [
        {"type": "CALL", "error": "execution reverted",
         "calls": [{"type": "CALL", "value": "0x10"}]},
        {"type": "STATICCALL"}
    ]
}


class TestLabels(unittest.TestCase):
    def test_partial(self):
        result = analyze_call_trace(PARTIAL, 1)
        self.assertEqual(result["committedCalls"], [[], [1]])
        self.assertEqual(result["revertedCalls"], [[0], [0, 0]])
        self.assertEqual(result["rollbackType"], "partial")
        child = result["callTree"]["calls"][0]["calls"][0]
        self.assertTrue(child["revertedAncestor"])
        self.assertFalse(child["directFailure"])
        self.assertEqual(child["value"], "0x10")
        self.assertEqual(child["rollbackAncestorPath"], [0])
        self.assertEqual(child["rollbackReason"], "execution reverted")
        self.assertEqual(result["callTree"]["calls"][0]["rollbackReason"],
                         "execution reverted")
        self.assertEqual(result["directFailureCalls"][0]["traceAddress"], [0])
        self.assertEqual(result["directFailureCallCount"], 1)

    def test_full(self):
        result = analyze_call_trace({"type":"CALL", "error":"revert",
                                     "calls":[{"type":"CREATE"}]}, 0)
        self.assertEqual(result["revertedCalls"], [[], [0]])
        self.assertEqual(result["rollbackType"], "full")

    def test_status(self):
        frame = {"type":"CALL"}
        self.assertEqual(analyze_call_trace(frame)["rollbackType"], "unknown")
        self.assertEqual(analyze_call_trace(frame, 1)["rollbackType"], "none")
        failed = analyze_call_trace(frame, 0)
        self.assertEqual(failed["revertedCalls"], [[]])
        self.assertTrue(failed["callTree"]["failureInferredFromReceipt"])
        self.assertTrue(failed["directFailureCalls"][0]["inferredFromReceipt"])
        with self.assertRaises(ValueError):
            analyze_call_trace({"jsonrpc":"2.0", "error":{"code":-1}})

    def test_receipt_infers_root_revert_without_trace_error(self):
        result = analyze_call_trace({"type":"CALL", "calls":[{"type":"CALL"}]}, 0)
        self.assertEqual(result["revertedCalls"], [[], [0]])
        self.assertTrue(result["callTree"]["failureInferredFromReceipt"])
        self.assertEqual(result["rollbackType"], "full")

    def test_rpc_envelope_and_whitespace_errors(self):
        result = analyze_call_trace(
            {"jsonrpc":"2.0","id":1,"result":{"type":"CALL","calls":[
                {"type":"CALL","error":"   "},
                {"type":"CALL","revertReason":""},
                {"type":"CALL","error":"reverted"}
            ]}}, 1)
        self.assertEqual(result["revertedCalls"], [[2]])
        self.assertEqual(result["committedCalls"], [[], [0], [1]])

    def test_saved_trace_envelope(self):
        result = analyze_call_trace(
            {"txHash":"0xabc","status":1,"trace":{"type":"CALL"}}
        )
        self.assertEqual(result["txHash"], "0xabc")
        self.assertEqual(result["rollbackType"], "none")
        self.assertEqual(result["maxDepth"], 0)
