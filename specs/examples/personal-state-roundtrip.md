# Wire Format Example: Personal State Roundtrip

**VCP Version**: 3.1
**Extension**: VCP-X-Personal
**Purpose**: Demonstrates encoding personal state, transmitting it, decoding it, and applying decay over time.

---

## Scenario

A user starts a work session feeling focused and pressured. Over 30 minutes, urgency decays while cognitive state remains fresh due to engagement resets.

---

## Step 1: User Declares Personal State

The user sets their state via the client interface at T=0 (10:00 AM):

```json
{
  "personal": {
    "cognitive_state": {
      "category": "focused",
      "intensity": 4,
      "source": "declared",
      "confidence": 0.95,
      "declared_at": "2026-02-28T10:00:00Z"
    },
    "perceived_urgency": {
      "category": "pressured",
      "intensity": 4,
      "source": "declared",
      "confidence": 0.9,
      "declared_at": "2026-02-28T10:00:00Z"
    },
    "energy_level": {
      "category": "rested",
      "intensity": 3,
      "source": "declared",
      "confidence": 0.8,
      "declared_at": "2026-02-28T10:00:00Z"
    }
  },
  "preset_id": null
}
```

**Annotations**:
- The envelope follows VCP-X-Personal spec §5.4 / `schema.json`: dimensions are keyed directly under `personal` and `category` carries the categorical value (`focused`, not the dimension name)
- Only declared dimensions are sent; undeclared dimensions have no signal (not "neutral")
- `intensity` is 1-5 integer scale: 1=barely present, 5=dominant
- `source: "declared"` means the user explicitly set this value
- `confidence` reflects the source's reliability (declared = high confidence)

---

## Step 2: Encoding for Transport

The personal state is encrypted at rest in the VCP context state manager:

```
# Plaintext (before encryption):
{"cognitive_state": {"category": "focused", "intensity": 4, "source": "declared", ...}}

# Encrypted (in Redis):
enc:gAAAAABnwV...  (Fernet ciphertext with enc: prefix)
```

The VCP bundle transmits only the protection level to the inference model:

```json
{
  "model_safe_context": {
    "protection_level": "STANDARD",
    "formality_level": 3,
    "domain": "professional",
    "session_active": true
  }
}
```

**Required integration property**: Raw personal signals (focused, pressured, rested) do not reach the inference model in a conforming opacity deployment. Only the approved derived `protection_level` is exposed. This example illustrates the boundary; end-to-end tests must prove that prompts, tools, logs, telemetry, errors, and provider metadata do not bypass it.

---

## Step 3: Decay at T+15 Minutes (10:15 AM)

No user engagement has occurred, and every signal's fresh window has ended. A signal cannot fall below its declared intensity until that window ends. After it, the curve applies to the whole time since `declared_at`, and the result is rounded down (VCP-X-Personal §3.2 and §3.4).

### Cognitive State Decay

Default config: `half_life=720s (12min), curve=exponential, fresh_window=60s, stale_threshold=0.3, baseline=1`

```
elapsed = 900s (15 minutes), past the 60s fresh window

decayed = baseline + (declared - baseline) × 0.5^(elapsed / half_life)
        = 1 + (4 - 1) × 0.5^(900 / 720)
        = 1 + 3 × 0.5^1.25
        = 1 + 3 × 0.4204
        = 2.261

effective_intensity = floor(2.261) = 2
stale_level = 1 + (4 - 1) × 0.3 = 1.9

2 > 1.9 → lifecycle_state = DECAYING
```

### Perceived Urgency Decay

Default config: `half_life=900s (15min), curve=exponential, fresh_window=60s, stale_threshold=0.35, baseline=1`

```
elapsed = 900s, past the 60s fresh window

decayed = 1 + (4 - 1) × 0.5^(900 / 900)
        = 1 + 3 × 0.5
        = 2.500

effective_intensity = floor(2.500) = 2
stale_level = 1 + (4 - 1) × 0.35 = 2.05

2 <= 2.05, and 2 is above the baseline → lifecycle_state = STALE
```

Stale signals are still available but clients SHOULD treat them with reduced confidence.

### Current State at T+15min

The internal decayed state (illustrative; the `lifecycle_state` and
`original_intensity` fields are implementation state and are not part of the
`PersonalSignal` wire schema):

```jsonc
{
  "personal": {
    "cognitive_state": {
      "category": "focused",
      "intensity": 2,
      "source": "decayed",
      "lifecycle_state": "DECAYING",
      "original_intensity": 4,
      "declared_at": "2026-02-28T10:00:00Z"
    },
    "perceived_urgency": {
      "category": "pressured",
      "intensity": 2,
      "source": "decayed",
      "lifecycle_state": "STALE",
      "original_intensity": 4,
      "declared_at": "2026-02-28T10:00:00Z"
    },
    "energy_level": {
      "category": "rested",
      "intensity": 2,
      "source": "decayed",
      "lifecycle_state": "DECAYING",
      "original_intensity": 3,
      "declared_at": "2026-02-28T10:00:00Z"
    }
  }
}
```

---

## Step 4: Engagement Reset at T+16 Minutes

The user sends a message, triggering an engagement event. Cognitive state resets because `reset_on_engagement: true`, and its fresh window starts again:

```json
{
  "cognitive_state": {
    "category": "focused",
    "intensity": 4,
    "source": "declared",
    "lifecycle_state": "ACTIVE",
    "declared_at": "2026-02-28T10:16:00Z"
  }
}
```

Perceived urgency does NOT reset — it continues decaying. The `reset_on_engagement` flag is per-dimension.

---

## Step 5: Expired by T+45 Minutes (10:45 AM)

After 45 minutes with no further updates, perceived urgency has reached its baseline:

```
elapsed = 2700s (45 minutes)

decayed = 1 + (4 - 1) × 0.5^(2700 / 900)
        = 1 + 3 × 0.5^3
        = 1 + 3 × 0.125
        = 1.375

effective_intensity = floor(1.375) = 1

1 is the baseline → lifecycle_state = EXPIRED
```

```json
{
  "perceived_urgency": {
    "category": "pressured",
    "intensity": 1,
    "source": "decayed",
    "lifecycle_state": "EXPIRED",
    "original_intensity": 4,
    "declared_at": "2026-02-28T10:00:00Z"
  }
}
```

An expired signal is effectively cleared.

---

## Lifecycle State Diagram

```
 ┌─────────┐   time passes    ┌────────┐   fresh window   ┌──────────┐
 │   SET   │ ───────────────> │ ACTIVE │ ───────────────> │ DECAYING │
 └─────────┘                  └────────┘       ends       └──────────┘
                                  ^                            │
                                  │     engagement reset       │
                                  └────────────────────────────┤
                                                               │
                                             below threshold   │
                                                               v
                                                          ┌─────────┐
                                                          │  STALE  │
                                                          └─────────┘
                                                               │
                                              at baseline      │
                                                               v
                                                          ┌─────────┐
                                                          │ EXPIRED │
                                                          └─────────┘
```

---

## Decay Curve Comparison

For an initial intensity of 4 (baseline=1), 12-minute half-life. These are the curves before rounding; the effective intensity is the value rounded down, and it stays at 4 through the fresh window.

| Minutes | Exponential | Linear (full_decay=60min) | Step (thresholds: 5m→3, 15m→2, 30m→1) |
|---------|-------------|---------------------------|----------------------------------------|
| 0       | 4.000       | 4.000                     | 4                                      |
| 5       | 3.247       | 3.750                     | 3                                      |
| 10      | 2.684       | 3.500                     | 3                                      |
| 15      | 2.261       | 3.250                     | 2                                      |
| 20      | 1.945       | 3.000                     | 2                                      |
| 30      | 1.530       | 2.500                     | 1                                      |
| 60      | 1.094       | 1.000                     | 1                                      |

---

## Key Invariants

1. Decayed intensity NEVER drops below `baseline` (floor of 1)
2. `source` changes from `"declared"` to `"decayed"` once decay starts
3. The categorical `category` value does NOT change during decay — only intensity changes
4. Engagement resets only apply to dimensions with `reset_on_engagement: true`
5. Pinned signals (`pinned: true`) never decay regardless of elapsed time
6. The decay formula is pure: given (initial, elapsed, config), the result is deterministic
7. Until its fresh window ends, a signal cannot fall below its declared intensity, whichever curve is set
