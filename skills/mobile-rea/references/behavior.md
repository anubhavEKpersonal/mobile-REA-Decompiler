# Feature discovery and behavioral tests

Start with the app's actual jobs. Examples include editing a note, finishing a workout, watching downloaded media, following a trip, placing a sandbox order or completing a lesson. Select only relevant examples. Add separate checks for every discovered job and materially different variant. Include a question about every user example, even when the app calls it something else.

## Build the screen graph

- Inventory entry points from navigation declarations, runtime registrations, deep links, notifications, widgets, background callbacks, menus, long-press actions, empty/error states and account roles. Reconcile with observed screens. Track unreachable routes and the precondition needed to reach them.
- Give every screen and overlay a stable ID. Log each incoming path, visible affordance, exit, back action, swipe, link target, keyboard behavior, accessibility label, focus and restoration state. Use screenshots of every distinct state. Track dynamic IDs privately.
- Treat a flow as a state machine. Capture start state, event, eligibility, exclusion, priority, transition, durable write, asynchronous task, response, next state and reversal. Check a branch that should fire and one that should be suppressed. Include race cases and restart after a transition.
- Compare an identical user task between builds and platforms. Do not generalize a result from one OS, locale, experiment, entitlement or account to another. Preserve conflicting results with separate scopes.

## Trigger register

Use a row per trigger, variant and platform. Include an ordered boolean expression with exact inequalities, units, clock source and fallbacks. For every timer test one unit before, exactly at and one unit after. Use owner-approved fixtures or a test clock. Identify scheduled tests that genuinely require elapsed days.

| Question | Evidence to connect |
|---|---|
| What starts evaluation? | Cold/warm launch, foreground, screen focus, content completion, server refresh, account switch, app update, scheduled work, push receive or tap. |
| Who qualifies? | First use, last qualifying action vs last open, subscription, role, age, country, permission, remote variant, thresholds, timezone and local date. |
| Who wins? | Queue or stack, precedence, duplicate key, competing modal, screen eligibility, current activity, quiet hours, rate budget, snooze and stale cancellation. |
| What is shown? | Resource key or remote field, fallback, variant selection, artwork, buttons, system vs in-app surface, deep link and accessibility. Use a short description if copying content is outside scope. |
| When does the cooldown start? | Eligible, enqueued, displayed, impression callback, button, dismissal, app background or server acknowledgement. Identify the persisted key, scope, reset and restore. |
| What ends or revives it? | Primary/secondary action, outside tap, back, crash, new activity, new account, day change, expiry, policy change and re-entry. |
| What remains unproven? | Which value is remote, who chose the cohort or cadence, whether a delivery occurred, and which negative control would falsify the conclusion. |

### Notifications and reactivation

Separate consent UI, permission response, registration, client schedule request, OS acceptance, backend enqueue, provider receipt, device receipt, service extension, suppression, visible display, interaction, navigation and cancellation. These are independent events. Compare fresh, granted, denied, muted, foreground, background, terminated, rebooted and offline states. Record device timezone, server time, local daily cutoff, channel/category, grouping, replacement identifier, TTL, action handlers and tap behavior with expired session. On return measure the in-app prompt separately. Absence of a push on one phone cannot establish the campaign stop day.

### Downloads and offline work

1. Select two items never opened on the test account. Record when content became eligible and which object version is expected. Use a third item already opened as control. Distinguish bundled content from predictive, manual and demand downloads.
2. Vary launch, home focus, completion, course/project switch, idle and background. Record prediction inputs, number selected, concurrency, job constraints, retries and cancellation. Capture device network and actual app policy separately. Wi-Fi, metered Wi-Fi, mobile data, constrained data, roaming, no service and connected-without-internet are different conditions.
3. Trace temp file, integrity check, atomic publication, index update and read-time existence check. Verify failed download, partial file, missing file with ready record, orphaned file, version mismatch, low storage and eviction using owned fixtures. Never damage live user data.
4. After confirming prefetch eligibility, disconnect on an approved test device **before** the first open. Record the network evidence and timestamps. Start item A, check every media and assessment dependency, finish, close and reopen. Start B after process restart. Test an uncached item. Measure time to usable content and visible fallback. A thumbnail or an already opened item is insufficient.
5. Verify optimistic UI, permanent write, local day, queued mutation ID alias and dependent actions. Kill the test build after each controlled commit boundary. Confirm relaunch state. Reconnect, observe drain order, conflicts and refresh. Compare the second device and server ledger. Use a controlled staging fault for a lost response. A single UI value cannot prove exactly-once effects.

### Time, rewards and paid state

Distinguish total vs daily counters, eligible vs non-qualifying actions, active vs longest run, grace, paused days, freeze inventory, repair offers, calendar badges and local vs server day. Test before/at/after midnight, DST, travel, multiple completions, domain-specific rollover, upgrade, account switch, offline activity on two devices and stale push cancellation. For paid apps test sandbox purchase, pending, cancellation, restore, expiry and refund. Separate store result, server verification, entitlement grant and UI refresh.

### Completion and implementation handoff

For each flow include copy-independent pseudocode, state schema, trigger priority, exact evidence refs, recovery rules, constraints, metrics, rollout gates and acceptance tests. Label design decisions separately. Include unanswered questions, negative observations with observation duration, and a prioritized next experiment. When the user owns the implementation, use original code, content, assets and visual design.
