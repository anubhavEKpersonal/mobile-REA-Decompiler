# Client contracts, owner backend and webhook evidence

Classify each operation with the strongest evidence actually available. Use only supplied local interfaces, ordinary authorized app behavior and owner-approved development or staging observability. Do not enumerate or probe private deployments, replay requests, bypass traffic protections or collect secrets.

## Operation ledger

One row per business operation and version. Record the trigger, OS, foreground or worker, code location and transport. Follow the serializer or generated client, request type, field names and optionality, defaults, response variants, validation, errors, retry/backoff, concurrency, pagination, cache, invalidation, persistence and screen effects. Use route templates without real identifiers. Include GraphQL operations and fragments, RPC definitions, streams, pagination cursors, uploads, asset manifests, downloads, redirects, inbound links, sockets, push, SDK events and telemetry batches as applicable. Separate app-owned, store, CDN, vendor and unknown.

| Evidence | Defensible conclusion | Still needed |
|---|---|---|
| Literal, permission or SDK | A candidate exists in this build | A reachable caller and actual role |
| Client type and caller | Client code can construct or consume the operation under a given condition | Observation on the matching build |
| Authorized client trace | A request or response occurred in this session | Handler, commit or external delivery |
| Server source and config | A specific revision has a rule or handler | Deployment binding and observation |
| Trace, store and worker | Those records show the observed outcome for a correlated case | Replay or rollback cases and a representative sample |
| Receiver trace | This delivery reached that receiver and returned a result | General delivery guarantees and side-effect reconciliation |

For a supplied OpenAPI JSON file use `rea inspect-api-contract PATH --contract-format openapi-json --json`. For local GraphQL SDL use `--contract-format graphql-sdl` and a supplied operations document when available. For sanctioned sanitized recordings use REA `inspect_web_network_capture` offline with the actual format and original record numbers. No network acquisition is required. Match on method, normalized path, operation ID, trace alias and version. Exclude authorization, cookies, tokens, personal bodies, device IDs and payment data. A URL-shaped string, APNs/FCM callback and deep link do not establish a server-to-server webhook.

## Owner-provided backend material

Trace source route or queue consumer → input schema → identity and authorization decision → feature/config evaluation → business validation → transaction boundaries → unique mutation key and scope → state write → outbox → worker attempts → provider → receiver → acknowledgement → reconciliation. Record deployed commit, effective config revision, cohort and trace alias. Compare with client fallback and documentation. Mark missing links directly in the chain.

For a webhook include event schema/version, producer, trigger, delivery ID alias, tenant scope, subscription configuration, retry schedule, timeout, receipt validation outcome, duplicate handling, acknowledgement timing, dead letter and reconciliation. Distinguish a provider accepting an event from the recipient applying it. Check real reactivation schedules against the deployed scheduler, timezone rule, caps, exclusions and send history. A remote config default is insufficient.

For owned staging tests use synthetic entities and a controlled fault harness. Compare a good case, transaction rollback, retry before commit, response loss after commit, duplicate delivery, out-of-order dependency, offline backlog, partial rejection, worker restart, stale snapshot and multi-device conflict. Reconcile accepted business IDs with committed effects in storage. Multiple log lines can describe the same transaction. One successful test does not prove a universal invariant.

## Offline timeline helper

Copy only normalized, anonymous rows similar to [the synthetic input](../assets/events.jsonl). One JSON object per line. All four fields are mandatory. Use ISO-8601 timestamps with explicit timezone, a local alias `t1` through `t99999999` for a single business mutation, a source and an event. Map different request attempts for that mutation to the same alias. Keep the alias map private. Use separate aliases for dependent mutations and describe the dependency in the finding. See [the exact allowlists](../scripts/ledger.py).

```sh
python3 mobile.py timeline "$C" "$C/evidence/events.jsonl" --name reconnect
```

Read `evidence/timeline-reconnect.json`. It groups and orders by UTC and preserves source line numbers. It flags multiple sends or commit records and selected missing downstream observations. The tool rejects extra fields. It cannot remove personal data already present in arbitrary input files, reconcile clock skew, verify attribution or infer causal order. Pair each claim with the sanitized original and the exact trace key. Report device-only, owner-only and unresolved questions independently.
