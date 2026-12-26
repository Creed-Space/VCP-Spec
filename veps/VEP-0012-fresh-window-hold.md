# VEP-0012: Signals Hold Through the Fresh Window

**Status**: Draft
**Authors**: Nell Watson, Claude (Anthropic)
**Created**: 2026-12-26
**Candidate version**: 0.1.0
**Depends on**: VCP-X-Personal v1.1.0, VCP/A v2.1 §4
**Requirement prefix**: `VCP-FRW-*`

This VEP records a candidate proposal for review. Repository presence does not establish ratification, publication, or deployment. The amendments in §3 and §4 are applied to the source text in the same change, as part of the unreleased 3.2 candidate.

## 1. Problem

Every personal signal has a fresh window, and the specification disagrees with itself about what happens inside it.

| Source | What it says |
|:---|:---|
| VCP-X-Personal §3.2 | "Period after declaration before decay begins" |
| VCP-X-Personal §4.1 | `ACTIVE` means "Within fresh window, no decay" |
| VCP-X-Personal `schema.json` | "the signal remains ACTIVE without decay" |
| VCP-X-Personal §3.4 to §3.6 | The formulas leave the window out, so decay starts at once |
| `specs/examples/personal-state-roundtrip.md` | The curve starts counting when the window ends |

The implementations followed the formulas. The result is rounded down, so on the default curve a signal above its baseline lost a whole point within a second of being declared, while its lifecycle state still read `ACTIVE`.

That can change how a person is treated. An `overloaded` signal declared at 4 maps to the `high` protection level (VCP-X-Personal §6.1). One second later it read 3, which does not.

## 2. Design principle

A signal the user has just declared does not fade until its window ends.

## 3. Requirements

### VCP-FRW-HLD-001: hold

Until `fresh_window_seconds` have passed since `declared_at`, the effective intensity MUST NOT be lower than the declared intensity, whichever curve is set. Inside the window it is the higher of the declared intensity and the curve's value.

### VCP-FRW-CRV-001: the curve counts from the declaration

`elapsed_seconds` is counted from `declared_at`, inside the window and after it. An implementation MUST NOT subtract the window from it.

### VCP-FRW-STP-001: step thresholds inside the window

A step threshold whose `after_seconds` falls inside the window MUST NOT lower the signal below its declared intensity until the window ends.

## 4. What changes

- **Values**: only inside the window, and only values that had fallen below the declared intensity. With the defaults in VCP-X-Personal §3.3, a signal declared at 4 now reads 4 until its window ends and 3 as soon as it ends. Before, it read 3 from the first second. Every later value is the same, including both results in VCP-X-Personal §5.5.
- **Source**: under VCP-X-Personal §4.4, `source` now stays `declared` until the window ends, because nothing has decayed yet. Before, it could change to `decayed` within a second.
- **Text**: VCP-X-Personal §3.2 and §3.4 to §3.6, and VCP/A §4.2. VCP/A §4.3 also gave every dimension a 60 second window and a stale threshold of 0.3, which contradicts VCP-X-Personal §3.3, so it now points there.
- **Worked example**: `personal-state-roundtrip.md` subtracted the window and compared unrounded values. It now follows VCP-X-Personal §3.4 and §4.1, which changes two of its lifecycle states.
- **Shared test cases**: in the VCP-SDK conformance vectors, `lifecycle-active` and `lifecycle-active-custom-fresh-window` expected 4 for a signal declared at 5. With this proposal they expect 5. Three new cases cover the end of the window, where the curve starts counting, and a baseline above the declared intensity. The `extensions/personal_state` fixture moves from version 1.0.0 to 2.0.0.
- **Unchanged**: the wire format, the schema and the default values.

## 5. Compatibility

An implementation that has not adopted this reports the same or a lower intensity inside the window, and the same intensity after it. No stored record or message needs to change.

VCP-X-Personal is marked Stable, which protects its meaning. Its text contradicted itself here, so no reading could keep every sentence. This proposal follows the three places that say a signal does not decay inside the window. It stays part of the 3.2 candidate, with no change of version, until an authorized release.

## 6. Security and privacy

Compared with the formulas alone, this can only raise an intensity inside the window. Every row of the VCP-X-Personal §6.1 table is a minimum intensity, so the change can raise the protection level there and cannot lower it. No new data is collected or sent.

A custom window longer than the half-life holds the full value for all of that time and can then drop several points at once. Deployments should keep the window short beside the half-life.

## 7. Alternatives considered

- **Report exactly the declared intensity inside the window.** This gives the same result with every default. But a higher baseline or a higher step would stop applying until the window ended, so a signal could read lower than it did before.
- **Start the curve when the window ends**, as the worked example did. Every later value would shift, including the published VCP-X-Personal §5.5 result: a signal declared at 4 would read 2 after 20 minutes instead of 1.
- **Keep the formulas and drop "no decay" from the text.** A new declaration would still lose a point in its first second, and `ACTIVE` would no longer mean that the declared value stands.

## 8. Open questions

- Rounding down still takes a whole point the moment the window ends, and a signal declared at 2 expires at that moment. Rounding differently would change most values, so it needs its own proposal.
- VCP/A §4.2.2 sets `full_decay_seconds` to four half-lives when it is missing. VCP-X-Personal §3.5 says a linear signal without it does not decay. This proposal does not settle which is right.
- VCP/A §4.5 says unpinning resumes decay "from the current time", while this proposal counts from `declared_at`. Whether unpinning resets `declared_at` is left open.
