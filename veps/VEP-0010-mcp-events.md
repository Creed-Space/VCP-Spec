# VEP-0010: MCP Events Profile

**Status**: Draft
**Author**: Nell Watson, Claude (Anthropic)
**Created**: 2026-12-16
**Version**: 3.3 candidate
**Depends on**: VEP-0003 (VCP-over-MCP Bridge), VEP-0005 (Stateless MCP Adaptation, Draft)
**MCP revision**: 2026-07-28
**External dependency**: MCP SEP-3415, Events Extension (`io.modelcontextprotocol/events`), status Final, read at commit `bbc31f8` (2026-11-20)

This VEP records a candidate proposal for review. Repository presence does not
establish acceptance, publication, or deployment. It changes no normative text
in place: `specs/core/mcp-bridge.md` stays the VCP 3.1 baseline and carries only
a non-normative pointer here.

## Summary

SEP-3415 lets an MCP server list event types (`events/list`) and deliver their
occurrences by poll (`events/poll`), push (`events/stream`) or webhook
(`events/subscribe`). This VEP defines the event types a VCP-over-MCP bridge
offers, the delivery modes each may use, and the rules that keep event delivery
consistent with VCP context opacity, revocation and audit.

An event is a pointer, never a source of authority. It tells a client that VCP
state changed. The client then reads the authoritative state through the
bridge's existing resources and tools, which keep their own verification.

## Motivation

Bridge §3.3 asks servers to support MCP resource subscriptions for real-time
updates. Resource subscriptions carry no arguments, no payload and no cursor,
and are delivered only on a live `subscriptions/listen` stream (SEP-3415
§Motivation). They cannot say "the bundle for this session was revoked" to a
client that was disconnected when it happened.

Without events, a client learns of a revocation, a new bundle version or a
personal-state change only by polling the resource, or at its next use. The
use-time check stays mandatory (bridge §6.2 and §8 item 4). Events shorten the window in
which an agent works from stale context, and remove polling loops from hosts.

## Specification

The key words "MUST", "SHOULD", "MAY", "MUST NOT" and "SHOULD NOT" are
interpreted as in RFC 2119. Wire names (`events/list`, `eventId`, `cursor`,
`truncated`, `nextPollMs`, error names) are those of SEP-3415, which governs
wherever this VEP is silent.

### Advertisement

A server that claims this profile:

1. MUST advertise `io.modelcontextprotocol/events` in the capabilities it
   returns from `server/discover`, as SEP-3415 §Capability Negotiation defines;
2. SHOULD declare `listChanged: true` there, because extension negotiation
   changes which event types are listed (see Extension filtering);
3. SHOULD report `"mcp_events": true` in the `core_features` of its VCP-Ack, and
   in any runtime status it reports. A status result declared static (one that
   describes library capabilities rather than an observed runtime) does not
   carry it. This is a proposed additive field:
   `schemas/vcp-capability-handshake.schema.json` permits additional
   `core_features` properties, so no schema change is required to carry it.

A client MUST NOT send `events/*` requests to a server that has not advertised
the extension (SEP-3415 §Fallback).

### Event types

Event names follow `vcp.<area>.<past-participle>`. Every VCP event type below
offers `poll`, because poll holds no server state and suits the stateless
deployments VEP-0005 targets. SEP-3415 makes no delivery mode mandatory; this
profile does.

| Event name | Scope | Subscription arguments | Payload (`data`) | Delivery | Replay |
|:---|:---|:---|:---|:---|:---|
| `vcp.bundle.revoked` | Core (VCP/T) | `session_id` (required) | `session_id`, `bundle_id`, `bundle_version`, `status` (always `"REVOKED"`), `revoked_at` | poll MUST; push, webhook MAY | SHOULD |
| `vcp.bundle.updated` | Core (VCP/T) | `bundle_id` (required) | `bundle_id`, `previous_version`, `current_version`, `content_hash`, `published_at` | poll MUST; push, webhook MAY | SHOULD |
| `vcp.personal_state.changed` | VCP-X-Personal | `session_id` (required) | `session_id`, `state_version`, `changed_at` | poll MUST; push MAY; webhook MUST NOT | Bounded by decay |
| `vcp.deliberation.closed` | VCP-X-Consensus | `deliberation_id` (required) | `deliberation_id`, `closed_at` | poll MUST; push, webhook MAY | SHOULD |

Rules per event type:

- **`vcp.bundle.revoked`** fires only on confirmed revocation (`REVOKED`,
  code 15). A server MUST NOT emit it when a revocation source is unreachable:
  `REVOCATION_UNAVAILABLE` (code 17) is a verification outcome, not a
  revocation (`specs/core/security.md` SS4.5, SS4.7).
- **`vcp.bundle.revoked`** and **`vcp.bundle.updated`** use the manifest's own
  fields (`schemas/vcp-manifest-v1.schema.json`): `bundle_id` is `bundle.id`
  (a `creed://` URI), the versions are `bundle.version`, and `content_hash` is
  `bundle.content_hash` in its `sha256:` form.
- **`vcp.bundle.updated`** fires when the issuer publishes a new version of the
  bundle named by `bundle_id`. `bundle.id` is stable across versions, so one
  subscription follows the constitution through every release.
- **`vcp.personal_state.changed`** says only that the session's
  `ModelSafeContext` changed because a signal was declared, updated or
  withdrawn. A change caused only by decay does not fire it: reads apply decay
  at read time (bridge §3.2), so the client already sees it. `state_version` is
  an opaque string that changes with each firing change. The payload names no
  dimension and carries no value.
- **`vcp.deliberation.closed`** fires once a deliberation stops accepting
  ballots. The result is read with `vcp_get_election_result` or from
  `vcp://deliberation/{deliberation_id}`.

Extension specifications MAY define further event types under this naming rule.
Each such definition MUST give the subscription arguments, payload, delivery
modes and replay bound, and MUST meet the payload rules below.

### Payload rules

1. Payloads MUST be minimal: identifiers, versions, content hashes and
   timestamps only. This strengthens SEP-3415 §Payload minimality from SHOULD
   to MUST for VCP event types.
2. Payloads MUST NOT contain raw personal signals, `ModelSafeContext` fields,
   decoded constitution text, CSM-1 decoded content, identity credentials or
   any opacity-protected material (`specs/core/security.md` SS3).
3. `eventId` SHOULD be derived from the underlying VCP record (the revocation
   record, bundle version, or state version), so that one change surfaced
   by two delivery paths deduplicates (SEP-3415 §Event Occurrences).

### Client behavior

1. Event payloads are untrusted data, like tool results (SEP-3415 §Event
   payloads are untrusted data; THREAT_MODEL TM-07).
2. Receipt of an event MUST NOT by itself change the active constitution,
   protection level, personal context or bundle status. The client reads the
   authoritative resource or tool, which applies signature verification,
   injection scanning, revocation checks and opacity.
3. A client MUST remain correct with no subscription at all. Absence of a
   `vcp.bundle.revoked` event is not evidence that a bundle is valid, and
   use-time revocation checks remain mandatory.
4. Clients SHOULD deduplicate by `eventId` within a subscription and SHOULD
   treat `truncated: true` as a possible gap, re-reading authoritative state
   (SEP-3415 §Cursor Lifecycle).
5. An agent's response to an event goes through normal authorization. Receipt
   grants no privilege (SEP-3415 §Authorization, action time).

> **Note (non-normative).** Some hosts require a person to approve each
> subscription and refuse subscriptions in unattended or permission-bypassing
> modes. Such a host can list VCP event types and still hold no subscription.
> Rule 3 keeps VCP correct there.

### Server behavior

1. **Subscribe-time authorization.** For arguments that name a session or
   deliberation, the server MUST verify that the principal owns it, as for the
   corresponding resource (bridge §3.3). The principal is the authenticated
   MCP principal where the transport has one. Over stdio, which has none, the
   host supplies the owner identity from its own session binding. An identity
   named in subscription arguments MUST NOT be accepted as proof of ownership.
   With no way to establish the principal, the server denies. It MUST answer `Forbidden` both for a
   session the principal does not own and for one that does not exist, so that
   subscriptions cannot enumerate sessions (bridge §8 item 6).
2. **Delivery-time re-verification.** The server SHOULD re-verify ownership
   periodically and end the subscription with `Forbidden` when access is
   revoked (SEP-3415 §Subscription Termination). After delivering
   `vcp.bundle.revoked` for a session, it SHOULD end that session's
   `vcp.personal_state.changed` subscriptions in the same way.
3. **Extension filtering.** `events/list` MUST list an extension's event types
   only when that extension is negotiated, as bridge §5.2 does for resources.
   When negotiation changes the set, a server that declared `listChanged`
   sends `notifications/events/list_changed`.
4. **Routing headers.** Arguments that identify a session, deliberation or
   person MUST NOT carry an `x-mcp-header` annotation, because header values
   are visible to network intermediaries (SEP-3415 §Custom headers from
   subscription arguments). `bundle_id`, a public bundle URI, MAY carry one.
5. **Personal-state replay bound.** A cursor for `vcp.personal_state.changed`
   MUST NOT replay changes older than the shortest `half_life_seconds` among
   the session's declared, unpinned dimensions (VCP-X-Personal §3.2). If every
   declared dimension is pinned, the server applies its own replay ceiling.
   Beyond the bound the server resets and returns `truncated: true`.
6. **Coalescing.** A server SHOULD coalesce `vcp.personal_state.changed`
   occurrences so that event timing does not reproduce the signal stream,
   delivering at most one occurrence per shortest `fresh_window_seconds` among
   the session's declared dimensions (60 seconds by default, VCP-X-Personal
   §3.3). The coalescing window never exceeds the replay bound of rule 5, or
   a short custom half-life would suppress every event.
7. **No webhook for personal state.** Webhook delivery makes the server send
   session-linked requests to a client-supplied URL outside the authenticated
   MCP connection. `vcp.personal_state.changed` therefore MUST NOT list
   `webhook`.
8. **Audit.** The server SHOULD record subscription grants, terminations and
   deliveries in the VCP audit chain by event name, `eventId` and subject
   identifier, without payload contents (bridge §8 item 3).
9. **Schema evolution.** Payload and argument schemas evolve additively. A
   breaking change is published under a new name with a `.v2` suffix and served
   alongside the old name for a migration period (SEP-3415 §Schema evolution).

### Error mapping

| VCP condition | SEP-3415 error | Notes |
|:---|:---|:---|
| Session or deliberation not owned, or nonexistent | `Forbidden` | Uniform, per server rule 1 |
| Arguments do not match `inputSchema` | `InvalidParams` | Standard JSON-RPC code |
| Event type of a non-negotiated extension | `NotFound` with `data.kind: "event"` | The type is not listed for this principal |
| `webhook` requested for `vcp.personal_state.changed` | `Unsupported` with `data.feature: "deliveryMode"` | Per server rule 7 |
| `push` or `webhook` requested where the event type lists only `poll` | `Unsupported` with `data.feature: "deliveryMode"` and `data.value` naming the mode | Not `-32601`, which SEP-3415 reserves for servers without the extension |
| Bundle revoked during a personal-state subscription | `Forbidden` termination | Per server rule 2 |
| Subscription quota reached | `ResourceExhausted` with `data.limit: "subscriptions"` | |

### Relationship to resource subscriptions

Events complement bridge §3.3 resource subscriptions and do not replace them. A
server MAY offer both. A client that can use either SHOULD prefer events, which
carry arguments, cursors and replay.

## Security considerations

| Threat | Control |
|:---|:---|
| Prompt injection through an event payload | Payloads hold identifiers, versions, hashes and timestamps only (payload rules 1-2). Content is fetched through the verified, injection-scanned path |
| Forged `vcp.bundle.updated` used to swap a constitution | Receipt changes nothing (client rule 2). Adoption requires the signed bundle path and a `content_hash` match |
| Suppressed or delayed revocation events | Events are advisory; use-time revocation checks stay mandatory (client rule 3; bridge §6.2 and §8 item 4) |
| False revocation used to deny service | Only confirmed `REVOKED` is emitted; the client confirms through the authoritative check before acting |
| Surveillance through event timing or frequency | Owner-only subscriptions, minimal payloads, coalescing, decay-bounded replay, no webhook for personal state (server rules 1, 5-7; TM-15) |
| Session enumeration through subscribe errors | Uniform `Forbidden` (server rule 1) |
| Identifier leakage through HTTP headers | No `x-mcp-header` on session-scoped arguments (server rule 4) |
| Subscription flooding or poll storms | `ResourceExhausted`, `nextPollMs`, and the client poll floor of SEP-3415 |
| Stale personal state replayed after it should have decayed | Replay bound and `truncated: true` (server rule 5) |

Webhook delivery, where offered, inherits every SEP-3415 webhook control:
endpoint verification, HMAC signing, TLS, SSRF prevention and TTL expiry.

## Conformance

Draft vectors live in `VCP-SDK/conformance/extensions/mcp_events.json`. The
VCP-SDK Python package implements poll delivery (`vcp.mcp_events`, served through
`vcp.mcp_server.create_server`) on MCP SDK 2.x, and its runner executes 10 of the
11 vectors. `receipt-changes-no-state` is a client rule, and the SDK has no events
client, so it stays unsupported; Rust and WebMCP are unsupported. The SDK's
default server advertises nothing, because it holds no state to report: a host
supplies event sources over its own change logs and authorizers. The reference
implementation does not yet serve `listChanged`, audit records or termination of
personal-state polls after revocation, which this VEP lists as SHOULD.

No deployed server claims this profile. Coverage is project-controlled evidence,
not independent conformance, and the VEP remains Draft.

## Open questions

1. Should `vcp.personal_state.changed` allow webhook delivery when the callback
   is inside the same trust boundary as the server, or is the prohibition the
   right default?
2. Should issuers publish `vcp.bundle.revoked` across every session that holds a
   bundle, so that one subscription covers a manifest rather than a session?
3. Should welfare context (WC-line) and agent state (AS-line) changes have event
   types, and what minimality rule would make them safe?
4. If SEP-3415 adopts multi-name subscriptions (its open question 3), one
   session subscription could carry every session-scoped VCP event on a single
   cursor.

## References

- MCP SEP-3415, Events Extension, commit `bbc31f8ded5762eae4df115b93942f5e71c8b3a7`:
  `https://github.com/modelcontextprotocol/modelcontextprotocol/blob/bbc31f8ded5762eae4df115b93942f5e71c8b3a7/seps/3415-events-extension.md`
- MCP Events overview: `https://modelcontextprotocol.io/extensions/events/overview`
- `specs/core/mcp-bridge.md` (VCP 3.1 bridge baseline)
- `schemas/vcp-manifest-v1.schema.json` (`bundle.id`, `bundle.version`, `bundle.content_hash`)
- `schemas/vcp-capability-handshake.schema.json` (`core_features`)
- `specs/core/security.md` SS3 (context opacity), SS4.5 and SS4.7 (revocation)
- `specs/extensions/VCP-X-Personal/spec.md` §3.2 and §3.3 (decay configuration)
- `docs/THREAT_MODEL.md` TM-07, TM-15 and TM-18

Signed-off-by: Claude <noreply@anthropic.com>
