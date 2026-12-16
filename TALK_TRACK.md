# 30-minute presentation guide

| Slide | Time | Speaking point |
|---|---:|---|
| 1. Handoff | 2 min | State the two decisions: Lisa's exception queue and the first vendor call. |
| 2. Approach | 2 min | Open the local browser interface; show why the traceable Excel export is usable tomorrow morning. |
| 3. Lisa's calls | 4 min | Walk through one omitted line, one quantity, one price, and one late promise. Show source PDFs in queue. |
| 4. Traps | 3 min | Show how revision, invoice, split, scan, and vendor part number cases are surfaced. |
| 5. Monthly value | 3 min | Define signed receipt value. Apex dominates value; do not confuse spend with supplier risk. |
| 6. Comparison | 3 min | Define on-time quantity and the due-date cutoff. Compare vendors with process-mix caveat. |
| 7. Continental | 3 min | Lead with 56.6% on-time and 91.2% late promises. Ask for capacity and a recovery plan. |
| 8. Data limits | 3 min | Reversals, ERP qty mismatch, FX, receipt posting lag, and required-date quality. |
| 9. Scope | 2 min | Explain the parser scope and buyer review control. No ERP changes or auto-send. |
| 10. Lisa questions | 2 min | Seek tolerances, definition of confirmation, and master-data owner. |
| 11. Plant manager questions | 3 min | Ask about service priorities and missing physical receipt, FX, quality, criticality, and expedite data. |

## Demo path

1. Launch `start_app.command`. Filter the confirmation queue to HIGH. On PO-4500050001 line 2, the source PDF has only line 1 despite two PO lines.
2. Open PO-4500050016: two Liberty PDFs total the right quantity, but the second batch promises 2026-05-24, seven days after the required date.
3. Expand source documents: QuickShip revision and invoice classification; Apex rogue PO not in open list.
4. Switch to the plant-manager tab, then open the vendor workbook's `Due-line audit`; demonstrate that every percentage can be rebuilt from rows.

## Questions to expect

**Why Continental first rather than Apex?** Apex accounts for most receipt value, but Continental has the worst due-date performance (56.6% quantity on time) and its acknowledgments already signal a systemic promise gap (91.2% late). Escalate based on service risk, while keeping Apex's omitted line in Lisa's immediate queue.

**Why is the supplier score not a definitive ranking?** Required dates, process mix, criticality and receipt-posting practices may differ. The scorecard points to a conversation and validation work, not a sourcing decision.

**Why not use `po_line.qty_received`?** It disagrees with the signed receipt ledger on 169 lines with receipts. Transaction-level evidence supports the monthly time series and reversals.
