# VCP v3.2 Candidate Amendment: Post-Quantum Signatures and At-Rest Encryption

**Status**: Draft
**Version**: 3.2.0-draft.1
**Date**: 2026-12-05
**Amends**: VCP v3.1 source baseline (`specs/VCP_SPECIFICATION_v3.1.md`), Core
Security (`specs/core/security.md` §SS1 and §SS4.3), VCP v1.1 Amendments §N
(Cryptographic Agility), and, for the signature surfaces of §4, VCP Inter-Agent
Messaging v1.2, VCP Messaging v2.0, Identity v2.0, Competence v2.0 and Economic
Governance v2.0

---

## 1. Status and scope

This is a candidate amendment. It does not change the v3.1 source baseline,
which stays in force until governance accepts this amendment. Implementations
MAY implement it now. Where it is implemented, every rule below applies.

It defines:

- the hybrid signature suite `Ed25519+ML-DSA-65` (§3) and its binding to each
  VCP surface signed with Ed25519 today, listed in §4, with the one surface it
  leaves Ed25519-only (`ed25519-multisig`, §4.3) named;
- an optional `SLH-DSA-SHA2-128s` suite for long-lived offline roots (§5);
- the size consequences and the schema patterns a v3.2 schema set adopts (§6);
- AES-256-GCM as the at-rest encryption for personal context, with legacy
  Fernet values still readable (§7);
- the corrections to v1.1 Amendment N (§8).

Ed25519 and Ed448 are both broken by Shor's algorithm. Neither is a quantum
fallback for the other. A hybrid suite keeps Ed25519's classical security and
adds ML-DSA-65's post-quantum security; a forger must break both.

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD",
"SHOULD NOT", "RECOMMENDED", "MAY", and "OPTIONAL" are to be interpreted as
described in RFC 2119.

## 2. References

- RFC 8032: Edwards-Curve Digital Signature Algorithm (Ed25519, pure).
- FIPS 204: Module-Lattice-Based Digital Signature Standard (ML-DSA).
- FIPS 205: Stateless Hash-Based Digital Signature Standard (SLH-DSA).
- RFC 8785: JSON Canonicalization Scheme.
- NIST SP 800-38D: Galois/Counter Mode (AES-GCM).
- RFC 5869: HKDF.

## 3. The `Ed25519+ML-DSA-65` suite

This suite is the wire format `creed-hybrid-sig-v1`. Language-neutral test
vectors are published with the reference SDK as
`conformance/transport/hybrid_signature.json`.

### 3.1 Identifiers

| Where | Value |
|-------|-------|
| A field that names the algorithm | `Ed25519+ML-DSA-65` |
| A prefix-tagged value (today `ed25519:<base64>`) | `ed25519+mldsa65:<base64>` |

Signers MUST emit these strings exactly as shown. A new value keeps the byte
encoding (standard base64, base64url or hex) of the field it replaces.

### 3.2 Components

- Ed25519 as RFC 8032 pure Ed25519.
- ML-DSA-65 as FIPS 204 pure ML-DSA (not HashML-DSA) with an empty context
  string.

Both components sign the same message: exactly the bytes the Ed25519 signature
covers today on that surface, including any domain-separation prefix and the
RFC 8785 canonical form.

### 3.3 Encodings

| Item | Layout | Length |
|------|--------|--------|
| Public key | Ed25519 public key (32) ‖ ML-DSA-65 public key (1952) | 1984 bytes |
| Signature | Ed25519 signature (64) ‖ ML-DSA-65 signature (3309) | 3373 bytes |
| ML-DSA-65 private key | the FIPS 204 seed ξ | 32 bytes |

The Ed25519 private key is stored as it is today.

### 3.4 Verification

A verifier MUST:

1. Parse the public key and the signature by exact length. Any other length is
   an invalid signature.
2. Verify the Ed25519 half with the first 32 key bytes and the first 64
   signature bytes.
3. Verify the ML-DSA-65 half with the remaining key and signature bytes.
4. Accept only if both halves verify.

There is no fallback to either half. A signature whose Ed25519 half verifies
and whose ML-DSA-65 half does not is invalid, and so is the reverse.

### 3.5 Keys, anchors and downgrade rules

- A hybrid key is a new key with its own key ID. An Ed25519 key ID MUST NOT be
  reused for a hybrid key.
- Every trust anchor, keyring entry and pinned key MUST carry its algorithm. A
  hybrid anchor accepts only hybrid signatures. An Ed25519 anchor accepts only
  Ed25519 signatures, exactly as in v3.1.
- A signature whose declared algorithm differs from its anchor's algorithm is
  invalid. Where the declared algorithm sits outside the signed bytes (for
  example a manifest's `signature.algorithm`, because the manifest signature
  excludes the `signature` object), the anchor's algorithm decides which suite
  is verified, and a mismatch is still rejected.
- Signers MUST emit a hybrid signature only when an ML-DSA-65 key is configured
  for that signing role. With none configured, signer output MUST be
  byte-identical to v3.1.
- Verifiers MAY offer a `require_pq` policy (default false). When it is true,
  Ed25519-only anchors are rejected. Deployments SHOULD enable it only after
  every artifact signed under an Ed25519 anchor they still accept has expired
  or been re-signed.

### 3.6 Migration

1. Publish the hybrid anchor (new key ID, algorithm `Ed25519+ML-DSA-65`) next to
   the existing Ed25519 anchor.
2. Configure the ML-DSA-65 seed on the signer. New artifacts are hybrid-signed
   under the new key ID. Artifacts already signed under the Ed25519 key ID keep
   verifying against the Ed25519 anchor.
3. Once no accepted artifact depends on the Ed25519 anchor, retire it and
   enable `require_pq`.

No artifact is ever accepted on the strength of only one half of a hybrid
signature, and no verifier accepts "either algorithm" for one key.

## 4. Surface bindings

| Surface | Algorithm field or tag | Key encoding | Signature encoding |
|---------|------------------------|--------------|--------------------|
| Bundle manifest signature | `signature.algorithm` = `Ed25519+ML-DSA-65` | issuer `public_key` = `ed25519+mldsa65:<base64>` | `base64:` + 4500 characters |
| Safety attestation | none; the auditor anchor's algorithm selects the suite | auditor anchor `ed25519+mldsa65:<base64>` | `base64:` + 4500 characters |
| Inter-agent messaging (v1.2, v2.0), including the economic-governance `transaction_propose` and `transaction_respond` messages | none; the sender key's length selects the suite (32 bytes Ed25519, 1984 bytes hybrid) | raw key as today | `base64:` + 4500 characters |
| Skill manifests (VCP/T) | `algorithm` = `Ed25519+ML-DSA-65` | hybrid key, key ID = first 16 hex digits of SHA-256 of the 1984-byte key | standard base64 of 3373 bytes |
| Identity and namespace keys (Identity v2.0 §8.8, namespace governance) | tag `ed25519+mldsa65:` | standard base64 of 1984 bytes | as the signing surface |
| CRL and OCSP-style stapled revocation proofs (Core Security §SS4.3) | trust-configuration `alg` = `Ed25519+ML-DSA-65` (§4.1) | `key_material` = standard base64 of 1984 bytes; PEM is not defined | `signature` = standard base64 of 3373 bytes (4500 characters) |
| Extended tokens with a `[SIGNED:…]` header (the v2.0 §13 family, including `COMPETENCE_ATTESTATION`) | header `[SIGNED:ed25519+mldsa65:{signature}]` | issuer anchor `ed25519+mldsa65:<base64>` | the encoding the `ed25519` header uses, over 3373 bytes |
| Economic-governance `FIDUCIARY_MANDATE` and `TRANSACTION_RECEIPT` tokens | none of their own: Economic Governance v2.0 §2.6 carries them in the existing VCP envelope, so they take the row of that envelope (a `[SIGNED:…]` header or a bundle manifest) | as that row | as that row |

Each row signs the same bytes as its v3.1 Ed25519 form. A verifier that does not
implement this amendment rejects every hybrid value, because each length or
tag above fails its v3.1 checks; it never accepts a hybrid value as Ed25519.

Where a row says "anchor", the rules of §3.5 apply: the anchor's algorithm
selects the suite, and a declared tag or `alg` that differs from it is invalid.

For an implementation of this amendment, every sentence in the v3.1 baseline
or a companion specification that names Ed25519 as the only signature or key
algorithm for a surface in this table instead names the suite of that
surface's anchor: Ed25519 or `Ed25519+ML-DSA-65`. Examples include VCP v3.1
§3.4, Core Security §SS4.3.1, Identity v2.0 §8.8, the namespace governance
documents, Competence v2.0 §3.1.4, §3.1.5, §A.2 and §B.1, and Economic
Governance v2.0 §17.1. The 64-byte and 88-character rules are covered in §6.1.
The economic-governance message examples write `"signature": "ed25519:…"`;
VCP Messaging v2.0 §8.1 governs that field, so its hybrid form is the
messaging row's `base64:` value.

### 4.1 Revocation proofs

This extends the algorithm pin of Core Security §SS4.3.1:

- A CRL issuer or OCSP responder entry MAY carry `alg` = `Ed25519+ML-DSA-65`,
  with `key_material` the standard base64 of the 1984-byte hybrid public key.
  Key material that begins with `-----` under this `alg` MUST fail
  verification, because no PEM form is defined for the hybrid key.
- The canonical payload of §SS4.3.2 is unchanged. Both halves sign it, and the
  CRL or proof `signature` field carries the 3373-byte hybrid signature in
  standard base64. Any other decoded length MUST fail verification.
- §SS4.3.1's no-fallback rule extends to the new value: an `Ed25519+ML-DSA-65`
  entry verifies only hybrid signatures, an `ed25519` entry only Ed25519
  signatures, and neither is ever tried as an HMAC secret.
- The added 4.4 KB per signature leaves the 1 MB CRL limit of §SS4.4 in place.

### 4.2 `require_pq` and HMAC entries

With `require_pq` enabled, a verifier MUST reject revocation entries whose
`alg` is `ed25519`, as it rejects every other Ed25519-only anchor.
`hmac-sha256` entries are not Ed25519 anchors and stay accepted:
HMAC-SHA256 rests on a shared secret and SHA-256, not on a discrete-logarithm
problem, so Shor's algorithm does not break it. Grover's algorithm at most
halves the effective strength of the secret, so deployments SHOULD use a
secret of at least 256 bits. The shared-secret limits of §SS4.3.1 still apply
to them unchanged.

### 4.3 Multisignature manifests

This amendment defines no hybrid multisignature. An `ed25519-multisig`
manifest signature is Ed25519-only: every signer is an Ed25519 anchor, so a
verifier with `require_pq` enabled MUST reject it. A hybrid multisignature
profile is left to a later amendment.

### 4.4 Reference implementation status

The reference SDK implements the manifest, safety attestation, messaging and
skill rows, and passes the shared vectors for them. It does not verify
revocation-proof signatures or `[SIGNED:…]` extended tokens today, so those
rows have no reference implementation yet; they use the same primitive and the
same vectors.

## 5. Optional suite: `SLH-DSA-SHA2-128s`

`SLH-DSA-SHA2-128s` (FIPS 205, pure, empty context) MAY be used for long-lived
offline roots: keys that sign rarely (anchor lists, rotation statements,
namespace registries) and must stay trustworthy for many years. Its security
rests only on SHA-256, not on lattice assumptions.

| Item | Value |
|------|-------|
| Algorithm field | `SLH-DSA-SHA2-128s` |
| Tag | `slhdsa-sha2-128s:<base64>` |
| Public key | 32 bytes |
| Signature | 7856 bytes (10476 base64 characters) |

Sizes were checked with Node.js 26 on OpenSSL 4.1.1. An SLH-DSA root is its own
anchor with its own key ID; the anchor rules of §3.5 apply unchanged. One
signature took about 120 ms there, against well under a millisecond for
Ed25519, so the suite MUST NOT be used for per-request or per-message
signatures. This amendment registers no test vectors for it yet,
so it is not an interoperability requirement.

## 6. Size implications and schema patterns

### 6.1 Sizes

| Value | v3.1 Ed25519 | Hybrid |
|-------|--------------|--------|
| Public key, base64 | 44 characters | 2648 characters |
| Signature, base64 | 88 characters | 4500 characters |
| Tagged key (`ed25519+mldsa65:`) | n/a | 2664 characters |
| Messaging `signature` field | 95 characters | 4507 characters |

A hybrid-signed manifest grows by about 7 KB. That fits the 64 KB manifest limit
of v1.1 Amendment K, but leaves less room for content; issuers near the limit
MUST measure the signed manifest. The v3.1 rules that pin a signature to 64
bytes or 88 characters (VCP Inter-Agent Messaging v1.2 §7.1, VCP Messaging v2.0
§8.1) apply to Ed25519 keys only; a hybrid key requires exactly 3373 bytes.

### 6.2 Schema patterns for v3.2

A v3.2 schema set adopts these alternatives. The v3.1 schemas stay unchanged.

| Schema location | v3.1 | Added alternative |
|-----------------|------|-------------------|
| `vcp-manifest-v1` `issuer.public_key` | `^ed25519:[A-Za-z0-9+/]{42}[AEIMQUYcgkosw048]=$` or Ed448 | `^ed25519\+mldsa65:[A-Za-z0-9+/]{2645}[AQgw]==$` |
| `vcp-manifest-v1` `signature.algorithm` | enum `ed25519`, `ed448`, `ed25519-multisig` | `Ed25519+ML-DSA-65` |
| `vcp-manifest-v1` `signature.value` | `maxLength` 159 | `maxLength` 4507 |
| `vcp-manifest-v1` `safety_attestation.signature` | `^base64:[A-Za-z0-9+/]{85}[AQgw]==$` | `^base64:[A-Za-z0-9+/]{4497}[AQgw]==$` |
| `vcp-messaging-v1.2` and v2.0 `signature` | `^base64:[A-Za-z0-9+/]{85}[AQgw]==$` | `^base64:[A-Za-z0-9+/]{4497}[AQgw]==$` |
| SLH-DSA signature, where used | n/a | `^base64:[A-Za-z0-9+/]{10474}[AEIMQUYcgkosw048]=$` |

Each alternative is joined with `anyOf`, so every v3.1 value stays valid.

## 7. At-rest encryption of personal context

This section replaces the algorithm requirement of Core Security §SS1.2 for
implementations of this amendment. Key handling in §SS1.3 and the `enc:` prefix
of §SS1.4–SS1.5 stay as they are.

### 7.1 Algorithm

New writes SHOULD use AES-256-GCM. AES-128 keeps roughly 64-bit security against
Grover's algorithm, which is still impractical to attack, and personal context
is short-lived, so this is defence in depth rather than an emergency. Fernet
(AES-128-CBC with HMAC-SHA256) remains readable for migration.

### 7.2 Stored form

```text
enc:aes256gcm:v1:<kid>:<base64url(nonce ‖ ciphertext ‖ tag)>
```

- `nonce` is 12 random bytes, unique per encryption. `tag` is 16 bytes.
- `<kid>` names the key. It matches `[A-Za-z0-9_-]{1,32}`.
- The additional authenticated data is the ASCII string
  `aes256gcm:v1:<kid>:vcp-context`, binding the version, key ID and purpose.
  The purpose label for relational context is also `vcp-context`.
- Any value after `enc:` that starts `aes256gcm:` with an unknown version or key
  ID MUST fail closed. It MUST NOT fall back to Fernet or to plaintext.
- `:` is outside the base64url alphabet of a Fernet token, so the two stored
  forms cannot be confused.

### 7.3 Keys

The AES-256 key is 32 bytes and MUST be independent of any Fernet key: AES-256
derived only from a Fernet key is bounded at AES-128 strength, because Fernet
splits its key into two 128-bit halves. The reference implementation keeps a
keyring `AT_REST_ENVELOPE_KEYS="kid:base64url(32 bytes)[,kid:...]"` (first entry
writes, every entry reads) and derives the per-purpose key with HKDF-SHA256
(no salt, 32-byte output) over (envelope key ‖ site Fernet key), with info
`creedspace/at-rest-envelope/v1/aes-256-gcm/vcp-context`. Other implementations
MAY use any derivation that yields an independent 256-bit key per purpose.

### 7.4 Migration

1. Readers accept both forms: values without the `aes256gcm:` marker go to
   Fernet (`MultiFernet` with the keys of §SS1.3.1).
2. Writers switch to AES-256-GCM once every reader is deployed.
3. Context values carry the session TTL (default 900 s) and relational values
   24 h, so old values age out; no re-encryption pass is needed for them.
4. After the longest TTL has passed, implementations MAY refuse Fernet reads.
   Refusing Fernet reads while still writing Fernet MUST be rejected as a
   configuration error.

## 8. Corrections to v1.1 Amendment N

v1.1 Amendment N is revised as follows. The revised text is recorded in that
document.

- `rsa-sha256` moves from DEPRECATED ("warn but accept") to FORBIDDEN. It is
  Shor-breakable and accepting it opens a downgrade path.
- Ed448 is not a quantum fallback. Shor's algorithm breaks it as it breaks
  Ed25519. It remains an optional classical algorithm.
- The pre-standard identifiers `dilithium3` and `sphincs-256` become
  `Ed25519+ML-DSA-65` (FIPS 204, hybrid) and `SLH-DSA-SHA2-128s` (FIPS 205).
- "Orchestrators accept both" and `fallback_algorithms` are withdrawn. Each key
  has one algorithm, and an orchestrator never accepts a choice of algorithms
  for one key (§3.5).

## 9. Conformance

An implementation of this amendment:

- passes every vector in the published hybrid-signature fixture;
- rejects a hybrid signature with either half altered, and either half alone;
- rejects a hybrid signature under an Ed25519 anchor, and an Ed25519 signature
  under a hybrid anchor;
- produces byte-identical output to v3.1 when no ML-DSA-65 key is configured;
- with `require_pq` enabled, rejects every Ed25519-only anchor, including
  `ed25519` revocation entries and `ed25519-multisig` signatures, while
  `hmac-sha256` revocation entries stay accepted;
- if it verifies revocation proofs, rejects PEM key material under
  `alg` = `Ed25519+ML-DSA-65`.

Working if: the reference SDK's transport conformance runner passes every
`transport/hybrid_signature` case in both Python and Rust, and a v3.1-only
verifier rejects every hybrid value instead of accepting it.
