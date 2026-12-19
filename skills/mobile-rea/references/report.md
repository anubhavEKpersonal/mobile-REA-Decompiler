# Evidence and one report

Keep the case folder private. `REPORT.md` is regenerated from records. Edit drafts and use `record` instead of editing the rendered file. The report is readable on its own. Keep the adjacent evidence directory when following links.

## Workflow

1. Read `checks CASE`. The copied `checks.tsv` contains three tab-separated fields per line. Add application-specific rows such as `both`, `order-cancel`, and a question about eligibility and refund reversal. Scope is `both`, `android` or `ios`. IDs use lowercase letters, numbers and hyphens. Use distinct IDs for business variants, even after solving a shared mechanism. Do not remove difficult questions.
2. Save a sanitized snapshot in `CASE/evidence/`. Keep a private link to the original and record build, cohort, date, source tool, parameters, sample size and missing portions. Include small source excerpts only where permitted. Keep the reasoning in the report so a reader can follow the decision without copying whole files.
3. Copy the [draft format](../assets/finding.json) to `CASE/drafts/`. Use `android.ID` or `ios.ID`. Use the optional JSON field `"priority": true` on a finding to put the answer first. With no priorities the report highlights up to five verified or partial answers. Each claim needs a kind, a plain-language description and one or more references. Use relative paths starting at `evidence/`. An `at` value can be `L12-L19`, a JSON path, disassembly address and architecture, event ordinal, screenshot region or exact trace ID alias. Use one label per claim. Do not mix proposals or guesses into direct observations.
4. Run `python3 mobile.py record "$C" "$C/drafts/answer.json"`. It stores the question and SHA-256 of each reference. To extend an answer merge earlier claims into the draft and recheck all citations before adding `--replace`. Missing, empty, out-of-case, changed and invalid line references fail validation. The check cannot verify whether a locator other than a line interval is meaningful. Review the underlying assertion manually.
5. Run `report CASE` and `report CASE --strict`. Exit 1 in strict mode means open, partial or blocked questions remain. Exit 2 indicates input, provider or validation errors. A previously generated report is stale after any validation failure. Provider counts are independent of checklist status. A strict pass does not certify full reverse engineering.

| Status | Meaning |
|---|---|
| open | No answer yet. Created automatically. |
| verified | Scoped answer with direct evidence. Built-in device and backend checks require those evidence kinds. |
| partial | Some direct evidence, with a mandatory next test. |
| blocked | State why the evidence cannot be acquired and exactly what access would resolve it. |
| na | Explain why this question does not apply. Missing access belongs under blocked. |

Kinds are `static`, `device`, `server`, `document`, `inference` and `proposal`. A document can verify what a publication says. It cannot certify deployed behavior by itself. Inferences and proposals alone cannot close a check. The validator checks structure, file presence and digests. It cannot judge truth, authorization or privacy.

## Expected depth

Write a short answer first. Include a decision table or pseudocode in the claim text when it explains branches. For each feature include:

- Event and exact entry point → eligibility expression and order → alternate paths → state transition → visible output → durable effect → client operation → reconciliation → failure handling.
- Trace anchors for each decision. Android needs package and DEX, class, method descriptor, line or instruction. iOS and ELF need image hash or UUID, CPU, address convention, function and callsite. Device evidence needs OS, build, precondition, step and screenshot. Backend evidence needs deployment, handler or config and trace alias.
- A case where the feature does not fire, a boundary case, a negative control and whether measured behavior conflicts with static interpretation.
- A separate proposal for the owner's app when requested. Include schema, local transaction, service contract, concurrency, idempotency, accessibility, migration, feature flag, observability, rollback and acceptance tests. Explain which figures are chosen defaults and which ones were observed.

End review by reconciling package members, DEX definitions, native images, functions, unresolved calls, triggers, covered screens, traced operations, device runs and backend gaps. Count generated, read, behaviorally traced and executed work separately. State unexamined units, time windows and access needed, even if every checklist question has a response.
