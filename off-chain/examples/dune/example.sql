-- DuneSQL example. Change the single block filter for another sample.
WITH frames AS (
    SELECT tx_hash, trace_address, type, call_type, value, error, success, tx_success,
           (coalesce(trim(error), '') <> ''
            OR coalesce(success = false, false)
            OR (cardinality(trace_address) = 0 AND coalesce(tx_success = false, false))
           ) AS direct_failure
    FROM ethereum.traces
    WHERE block_number = 23749999 AND tx_hash IS NOT NULL
      AND trace_address IS NOT NULL
), failures AS (
    SELECT tx_hash, trace_address FROM frames WHERE direct_failure
), affected AS (
    SELECT DISTINCT f.tx_hash, f.trace_address
    FROM frames f JOIN failures a ON f.tx_hash = a.tx_hash
      AND cardinality(a.trace_address) < cardinality(f.trace_address)
      AND slice(f.trace_address, 1, cardinality(a.trace_address)) = a.trace_address
), labelled AS (
    SELECT f.*,
           (a.tx_hash IS NOT NULL
            OR (cardinality(f.trace_address) > 0 AND coalesce(f.tx_success = false, false))
           ) AS reverted_ancestor
    FROM frames f LEFT JOIN affected a
      ON f.tx_hash = a.tx_hash AND f.trace_address = a.trace_address
)
SELECT labelled.*,
       CASE WHEN direct_failure OR reverted_ancestor
            THEN 'reverted' ELSE 'committed' END AS label
FROM labelled
ORDER BY tx_hash, trace_address
