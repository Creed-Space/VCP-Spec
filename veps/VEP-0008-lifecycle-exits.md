# VEP-0008: Lifecycle Exits and Bounded Waits

**Status**: Draft
**Authors**: Nell Watson, Claude (Anthropic)
**Created**: 2026-12-09
**Candidate version**: 0.1.0
**Depends on**: VCP/A state machine (docs/adaptation/VCP_STATE_MACHINE.md), VEP-0006 (Draft), VCP-X-Consensus (Draft), VCP/C v2.0, VCP v2.0 §13.3 (superseded source), VCP/I v2.0, specs/core/extension-lifecycle.md, governance/PROPOSED_TSC_CHARTER.md
**Requirement prefix**: `VCP-LEX-*`

This VEP records a candidate proposal for review. Repository presence does not establish ratification, publication, or deployment. It changes no normative text in place; each requirement below is a proposed amendment to the cited section.

## 1. Problem

A non-terminal-state audit of the specifications (2026-12-06) found states that have no outgoing transition, or whose only exits wait on a party with no deadline. Implementations either strand records in them or invent incompatible exits (VCP-SDK, for example, already reconciles `indeterminate` runs although the VEP-0006 run table lists no such exit).

| ID | State | Source | Finding |
|:---|:---|:---|:---|
| L1 | run `indeterminate` | VEP-0006 STS-002, ACT-008 | Table lists no exit; ACT-008 says reconciliation closes it |
| L2 | action `indeterminate` | VEP-0006 §10, ACT-008 | Same contradiction |
| L3 | action `awaiting_review` | VEP-0006 §10, ACT-002 | No outgoing row, though ACT-002 requires a fresh decision |
| L4 | run `paused`, `awaiting_review`, `blocked` | VEP-0006 STS-002 | Exits wait on a principal, reviewer or unblocking party with no deadline |
| L5 | creed adoption `SUSPENDED` | VCP v2.0 §13.3.5 (superseded source; not carried into the 3.1 baseline) | "Temporarily suspended" with no outgoing transition |
| L6 | creed adoption `PROPOSED` | VCP v2.0 §13.3.5 (superseded source) | No expiry |
| L7 | consensus `DRAFT`, `DELIBERATION`, `RATIFICATION` | VCP-X-Consensus §2.1-2.3 | No withdraw or lapse; `*_deadline` fields exist but no transition uses them; RATIFICATION can return to DELIBERATION without bound |
| L8 | VCP/A `EMERGENCY` | VCP_STATE_MACHINE.md §3.6 | No timeout by design, and no requirement to surface a long hold |
| L9 | VCP/A table inconsistencies | VCP_STATE_MACHINE.md §3.1, §3.2, §5.1, §5.2 | DEGRADED-to-ACTIVE entry, "explicit clear" to IDLE, and T9 "ANY" versus the EMERGENCY hold invariant disagree |
| L10 | competence issuer `PROVISIONAL` under operator hold | VCP/C v2.0 §8.4 | A hold has no expiry or release |
| L11 | namespace registration `pending` | VCP/I v2.0 §4.5.1 | DNS verification token never lapses |
| L12 | namespace dispute `filed`, `under_review` | VCP/I v2.0 §4.7.2-4.7.3 | 14- and 30-day targets with no transition on lapse |
| L13 | extension `proposed`, `draft` | extension-lifecycle.md "States"; charter §4.1 | Moves only by recorded decision, with no review date; conflicts with the charter's state names |
| L14 | VEP `DRAFT`, `PROPOSED` | PROPOSED_TSC_CHARTER.md §3.2 | Minimum discussion periods, no maximum |

## 2. Design principle

**Every non-terminal state has an exit that does not depend on a party remembering it.** Where the exit is a human decision, the specification gives the wait a deadline whose lapse either moves the record to a conservative terminal state that grants nothing, or surfaces it as overdue to a named operator. A lapse never approves, publishes, promotes or grants authority.

## 3. Requirements

### VCP-LEX-RUN-001: reconciliation exits (L1, L2)

Amend VEP-0006 STS-002 by adding `indeterminate -> verifying | failed`, taken only by reconciliation evidence (ACT-008). Amend the action lifecycle by adding `indeterminate -> observed | failed` under the same condition. `indeterminate` is no longer terminal in either table.

### VCP-LEX-RUN-002: review exit for actions (L3)

Amend the action lifecycle by adding `awaiting_review -> adjudicating` (authenticated review produces a fresh decision, ACT-002) and `awaiting_review -> denied` (review refuses, or the review deadline of RUN-003 lapses). A lapse MUST NOT produce `allowed`.

### VCP-LEX-RUN-003: bounded holds (L4)

A run entering `paused`, `awaiting_review` or `blocked` MUST record a `hold_deadline`. The host chooses the value and declares it in its profile. This draft suggests 30 days as a starting cap (the accretion-candidate expiry used by the VCP-SDK reference runtime); VEP-0006 itself states no figure. When it lapses the run moves to `cancelled` with failure code `hold.expired` and an audit event. A cancelled run never dispatches; a pending grant is invalidated. Resuming before the deadline is unchanged.

### VCP-LEX-RUN-004: terminal run statuses accept no control

`completed`, `cancelled` and `failed` accept no further control command. A runtime MUST reject one with a scoped failure rather than move the run.

### VCP-LEX-ACC-001: quarantine and review exits

Amend ACC-004 and ACC-008: an authenticated host review moves a quarantined or review-required candidate to `released` (promotion still requires PromotionRecord) or `rejected` (terminal). Candidate expiry continues to apply.

### VCP-LEX-CRD-001: suspension exit (L5)

Amend the adoption lifecycle (VCP v2.0 §13.3.5; maintainers to decide whether it belongs in the 3.1 baseline or a Creed extension) to `PROPOSED -> ADOPTED -> (SUSPENDED | REVOKED)`, `SUSPENDED -> ADOPTED | REVOKED`. A suspension MUST record `review_by`. On lapse the adoption moves to `REVOKED` with reason `suspension_lapsed`; a new adoption starts from `PROPOSED`.

### VCP-LEX-CRD-002: proposal expiry (L6)

`PROPOSED` MUST carry `expires_at`. On lapse it moves to `REVOKED` with reason `proposal_expired`. Nothing is adopted by lapse.

### VCP-LEX-CON-001: consensus withdraw and lapse (L7)

Add terminal states `WITHDRAWN` (author, from `DRAFT`, `DELIBERATION` or `RATIFICATION`) and `LAPSED`. When `deliberation_deadline` or `ratification_deadline` passes without the transition it guards, the proposal moves to `LAPSED`. A proposal MAY return from `RATIFICATION` to `DELIBERATION` at most a declared `max_rounds` times (RECOMMENDED 3); the next failed ratification moves it to `LAPSED`. A lapsed proposal is resubmitted as a new `DRAFT`.

### VCP-LEX-ADA-001: surfaced emergency (L8)

EMERGENCY keeps its no-automatic-timeout invariant. When it has been held longer than the session lifetime, or a declared `emergency_review_after`, the runtime MUST emit an `emergency_review_due` audit event and notify the operator, and repeat it at that interval until cleared. The state does not change.

### VCP-LEX-ADA-002: table consistency (L9)

1. Replace the §3.2 entry "from DEGRADED when signals restored" with "via TRANSITIONING (T10)".
2. Add T16: ANY except EMERGENCY to IDLE on an explicit, authenticated context clear, and amend §5.2 so the ACTIVE-to-IDLE prohibition reads "except by explicit clear (T16)".
3. Amend T9 to "ANY except EMERGENCY", matching the §3.6 hold invariant and the reference `tick()`.

### VCP-LEX-CMP-001: bounded issuer hold (L10)

An operator hold on graduation MUST record `hold_expires_at` and a reason. On lapse the hold ends and the time-based graduation rule applies again. Renewal is a new recorded hold.

### VCP-LEX-IDN-001: verification lapse (L11)

A DNS verification token MUST carry an expiry. When it lapses the registration moves to `rejected` with reason `verification_expired`; the requestor may claim again.

### VCP-LEX-IDN-002: overdue disputes (L12)

Add the terminal status `withdrawn` (filer). When the 14-day review target or the 30-day decision target of §4.7.2 passes, the registry MUST mark the dispute `overdue: true`, notify both parties and the registry operator, and publish it in its transparency report. The decision itself remains with the reviewers.

### VCP-LEX-GOV-001: proposal review dates (L13, L14)

An extension in `proposed` or `draft`, and a VEP in `DRAFT` or `PROPOSED`, MUST record a `review_by` date no more than 12 months ahead (the longest minimum dwell in charter §4.1). At that date the maintainers record a decision, an extension of `review_by` with a reason, or `withdrawn` / `WITHDRAWN`. This VEP also asks the maintainers to reconcile the two extension lifecycles (state names `retired` / `REMOVED`).

## 4. Compatibility

Every new transition leaves a state that previously had none, or ends a wait; no existing transition changes. Records already in a waiting state acquire a deadline counted from adoption of the amendment, not from their entry time.

## 5. Open questions

- Whether `hold.expired` for runs should be `cancelled` or `failed` (this draft chooses `cancelled`: nothing was attempted).
- Default `emergency_review_after` where no session lifetime exists.
