# VEP-0011: VCP Claims in Accountable Agent Presentations

**Status**: Draft
**Authors**: Nell Watson, Claude (Anthropic)
**Created**: 2026-12-17
**Candidate version**: 0.1.0
**Depends on**: VCP/T (v1.0 §4, §8, §9.2; v2.0 Section 9), VCP v3.1 §3.3 and §3.4, VCP/M v2.0, VEP-0006 (Draft), VEP-0007 (Draft), VEP-0008 (Draft), VEP-0009 (Draft), docs/THREAT_MODEL.md
**Requirement prefix**: `VCP-AAF-*`

This VEP records a candidate proposal for review. Repository presence does not establish ratification, publication, or deployment. It changes no normative text in place. Each requirement below is either a profile rule for carrying VCP artifacts inside a third-party agent-identity system or a proposed amendment to the cited draft.

## 1. Problem

The Accountable Agents Framework (AAF; Khoja, Wu et al., 2026, <https://www.accountableagents.ai/paper.pdf>) specifies requirements for privacy-preserving AI agent IDs. A directory verifies a principal's identity and registers that principal's agents. Agents send counterparties *presentations*: sets of signed claims that always include an ID. By default an ID reveals nothing and can be unlinkable across presentations (PR-6, PR-7). Directories can recover the principal through a published escrow process (ES-1). Counterparties verify presentations offline, without contacting the directory (PR-9). AAF is protocol-agnostic and names existing work that partly satisfies it (Web Bot Auth, AAuth, KYAPay, AP2, Verifiable Intent, the EMVCo agentic payments framework).

AAF deliberately leaves out what VCP carries. It "does not distinguish an agent using [model and context]" (§2.1) and states that "an ID by itself provides no assurance about an agent's conduct" (§3.5). The two systems therefore compose. AAF answers who answers for an agent. VCP answers what values and constraints the agent declares. Neither verifies conduct.

Composing them naively breaks properties on both sides.

| ID | Gap | Source |
|:---|:---|:---|
| A1 | AAF has three claim-issuer classes: directory-attested, principal-attested and self-asserted. A VCP/T bundle carries an issuer signature *and* an independent safety-auditor attestation. Carried as self-asserted, the counterparty cannot tell an audited bundle from an unaudited one. Relayed by a directory, it gains an attestation from a party that did not verify it. | AAF PR-4; VCP v1.0 §9.2 |
| A2 | A VCP bundle describes a constitution, not an agent. Nothing binds "agent K operates under bundle B" to the key the agent presents with, so one agent can present another's adoption. | AAF PR-2; VCP/T |
| A3 | A bundle reference shared by few agents, such as any `personal.*` namespace, is a stable correlation handle. It defeats AAF unlinkability, which holds only "beyond what the claims disclosed in them reveal". | AAF PR-7; VCP/I namespace tiers |
| A4 | AAF identifies an agent by its key alone. The model or harness behind a key can change after a values claim is issued, so the claim silently goes stale. | AAF §2.1, AG-5 |
| A5 | VCP revocation uses CRLs and OCSP-style stapled proofs. AAF forbids per-presentation contact with the *directory* (an OCSP query violates PR-9) and notes that a stapled status repeated across presentations links them. The same reasoning applies by analogy to a VCP bundle issuer, which would learn where and when the agent presents. | VCP v3.1 §3.4; AAF App. C §5 |
| A6 | VCP/A personal context and derived protection levels describe a person's state. Nothing prevents an implementation from disclosing them as presentation claims. | VCP v3.1 §3.3; VCP-X-Personal |
| A7 | VEP-0007 CON-001 requires `operator_id` and `model_lineage` that are "set by an authorized entity, not self-declared", but names no source for them. | VEP-0007 |
| A8 | Under AAF, an agent speaks only through self-asserted claims. When harm is attributed, the evidence that an agent challenged or refused an instruction may be unavailable to the investigator. AAF itself names principal intent, developer or provider defects, and third-party prompt injection as distinct causes (§3.5). | AAF §3.5; VCP/M standing signals; VEP-0009 RC-002 |

## 2. Design principle

**Values claims ride alongside attribution, never instead of it, and never weaken the privacy properties of the presentation that carries them.** A counterparty can learn what an agent declares without learning more about its principal than the presentation already reveals. It never mistakes a declaration for evidence of conduct.

## 3. Requirements

### VCP-AAF-CLM-001: VCP values claim

An agent MAY include a `vcp_values` claim in an AAF presentation. The claim references a VCP/T bundle by bundle identifier, version and content hash. It carries the bundle issuer's signature and the `safety_attestation` unmodified. A receiver MUST run VCP/T verification (v1.0 §8), including the auditor check, before giving the claim any weight. A failed check is reported with the existing VCP status codes, never silently dropped.

### VCP-AAF-CLM-002: third-party attestation class

A receiver MUST classify a verified `vcp_values` claim as `third_party_attested`: issuer is the VCP bundle issuer, attester is the safety auditor. This is distinct from AAF's directory-attested, principal-attested and self-asserted classes. A directory's relay of the claim MUST NOT count as directory attestation of the auditor's review, unless the directory's published practices (AAF DR-1) state that it verifies VCP attestations and name the trust anchors it accepts.

### VCP-AAF-CLM-003: adoption bound to the presenting key

The statement that a given agent operates under bundle B is a separate *adoption claim*. It names the bundle reference and the agent's presentation key (for example as a `cnf` key thumbprint). It is principal-attested, or directory-attested where the directory records adoption. A self-asserted adoption claim is permitted but MUST be classified as self-asserted. A receiver MUST reject a `vcp_values` claim whose adoption claim names a key other than the one that authenticated the presentation (AAF PR-2).

### VCP-AAF-PRV-001: no per-agent handles in unlinkable presentations

An agent making an unlinkable presentation (AAF PR-7) MUST NOT include a bundle reference from the `personal` namespace tier. It SHOULD treat `org` tier references as identifying the organization. Narrow references MAY appear in pairwise-pseudonymous presentations (AAF PR-8), where linkage to that counterparty is already accepted. The presenting agent's disclosure policy MUST make this choice; a receiver's request does not override it.

### VCP-AAF-PRV-002: no personal context in presentations

A presentation MUST NOT carry VCP/A context, VCP-X-Personal dimensions, or derived protection levels (v3.1 §3.3). These describe a person's state, and an AAF presentation can be retained and correlated by every counterparty that receives it.

### VCP-AAF-PRV-003: selective disclosure of commitments

Where a counterparty needs a specific commitment (for example, data minimization or a spending ceiling under VCP/E), the agent SHOULD disclose that commitment as a selectively disclosed claim rather than the whole bundle. One way is salted-hash disclosure as in SD-JWT VC. Plain signatures over a whole bundle cannot do this.

### VCP-AAF-VER-001: declarations, not conduct, with bounded lifetime

An adoption claim MUST carry `issued_at` and `expires_at`. It SHOULD name the model and harness version where the issuer records them. A principal that changes the model or harness behind an agent SHOULD revoke and reissue adoption claims that name the earlier version. A receiver MUST treat a `vcp_values` claim as evidence of a declaration made when the claim was issued. It MUST NOT treat the claim as evidence of current conduct.

### VCP-AAF-REV-001: revocation without issuer contact

Revocation status for a bundle referenced in a presentation MUST be verifiable without contacting the bundle issuer per presentation, using the published CRL or status list of v3.1 §3.4. An agent making unlinkable presentations MUST NOT reuse one stapled status proof across them. VCP's fail-closed rule is unchanged: if no configured source can establish status, the claim is rejected with `REVOCATION_UNAVAILABLE` (code 17).

### VCP-AAF-REV-002: identity revocation ends authority

Where a VEP-0006 runtime learns that the AAF registration of the agent it hosts has been revoked, it MUST invalidate pending grants and any `WaiverReceipt` (VEP-0009) issued to that agent. It MUST move affected runs to `cancelled` with failure code `identity.revoked` and an audit event. This is a proposed amendment to VEP-0006 and VEP-0008, both Draft.

### VCP-AAF-COL-001: sources for correlation-bloc fields

This is a proposed amendment to VEP-0007 CON-001. An AAF principal is whoever authorizes the agent. That is the operator only when the principal also runs the agent; one provider may host agents for many principals. Where a deployment declares that principal and operator coincide, `operator_id` MAY be satisfied by an AAF principal PPID scoped to the deliberation host, attested by a directory that performs Sybil checks (AAF PV-3). Otherwise `operator_id` MUST come from a directory-attested provider or harness claim, and a principal PPID MAY additionally define a principal bloc. Where several directories serve one deliberation, the host SHOULD accept only directories that deduplicate across the group (PV-4). Otherwise, one principal registered in two directories counts as two blocs. AAF supplies no `model_lineage`. It MUST come from a directory-attested model claim where the directory records one, and otherwise from the host-authorized entity CON-001 already requires.

### VCP-AAF-AUTH-001: principal countersignatures

This is a proposed amendment to VEP-0007 PRP-002 and VEP-0009 RC-003. The human principal key MAY be one that an AAF ID certifies, signing a principal-attested authorization (AAF App. C §4, option 3). As AAF notes, if the agent can reach the principal's authorization secret, this gives no more assurance than self-assertion. A deployment MUST declare where principal signing keys are held. A receiver MUST NOT accept a countersignature from a key the deployment declares to be reachable by the agent's runtime. A `WaiverReceipt` SHOULD identify its issuer by principal PPID rather than by a raw principal identifier.

### VCP-AAF-STD-001: the agent's side of the record

A runtime MUST retain constraint challenges (VEP-0009 RC-002), refusals, escalations and VCP/M standing signals on the tamper-evident audit chain (v3.1 §4.1), for at least the retention period that the hosting agent's AAF directory publishes (DR-1). It MUST make them exportable under the same process the directory publishes for identity escrow (ES-1). The principal alone MUST NOT be able to delete them. Personal content in these records stays subject to existing minimization and keyed-digest rules (VEP-0007 AUD-001).

## 4. Conformance fixtures (negative)

| Fixture | Expected result |
|:---|:---|
| `vcp_values` claim with valid issuer signature and missing or invalid `safety_attestation` | Rejected with `UNTRUSTED_AUDITOR` or `INVALID_ATTESTATION` |
| Directory relays a VCP claim; directory publishes no VCP verification practice | Claim classified `third_party_attested`, not directory-attested |
| Valid bundle; adoption claim bound to a different agent key | Rejected (CLM-003) |
| Unlinkable presentation carrying a `personal.*` bundle reference | Not sent; conformance defect at the presenting agent |
| Presentation carrying a VCP-X-Personal dimension or protection level | Rejected; conformance defect |
| Adoption claim past `expires_at` | Rejected |
| Same stapled bundle status in two unlinkable presentations | Conformance defect at the presenting agent |
| No revocation source reachable | Rejected with `REVOCATION_UNAVAILABLE` (17), not `REVOKED` (15) |
| Agent registration revoked mid-run with a pending `WaiverReceipt` | Waiver invalidated; run `cancelled` with `identity.revoked` |
| One principal registered in two directories that do not deduplicate (no PV-4), with an AI stakeholder through each | Residual: two blocs (documented, not detected) |
| Countersignature by a principal key the deployment declares reachable from the agent runtime | Rejected |
| Principal requests deletion of a recorded constraint challenge | Refused; deletion attempt recorded |

## 5. Threat model change

Propose TM-19 for docs/THREAT_MODEL.md. TM-17 is VEP-0007 and TM-18 is VEP-0010. This draft does not edit the threat model.

| ID | Threat | Required controls | Evidence and residual boundary |
|:---|:---|:---|:---|
| TM-19 | VCP claims inside agent-identity presentations are misattributed, replayed by another agent, used to link unlinkable presentations, leak personal state, or outlive the system they describe; attribution proceeds without the agent's record of challenge or refusal | Third-party attestation class, key-bound adoption, no personal-tier references in unlinkable presentations, no personal context, bounded adoption lifetime, issuer-free revocation checks, retained and exportable challenge records | Proposed controls with no implementation. Values claims remain declarations; a compromised or prompt-injected agent signs with its legitimate key (AAF App. D), and nothing here detects that |

## 6. Residual risk

- **Declarations are not conduct.** A `vcp_values` claim tells a counterparty what an agent declared, and when. Verifying adherence remains the open problem stated in the VCP paper's limitations. Cryptographic adherence proofs are future work there too.
- **Adoption sets are a side channel.** Even core-tier references leak something when few agents in a market adopt a given bundle. PRV-001 removes the worst cases, not the class.
- **Issuer-held audit chains.** STD-001 makes the agent's record exportable, but the chain is held by the operator. Until it is externally witnessed, an operator can withhold it wholesale. Truncation is detectable; non-production is not.

## 7. Compatibility

AAF is a framework, not a wire format, so this VEP defines claim semantics and receiver behaviour, not an encoding. Deployments that do not use agent-identity presentations are unaffected. COL-001, AUTH-001 and REV-002 change other Draft VEPs only where a deployment opts into AAF-sourced identity. AAF's own requirements are not amended: CLM-002 is a receiver-side classification, which AAF's issuer model can absorb as a fourth issuer class if its authors choose.

## 8. References

- Khoja, A.; Wu, L.; Chang, W.; Greenwood, D.; Boger, S.; Kraus, J.; Srinivasan, A.; Eisenberg, I.W.; Turner, C.; et al. *The Accountable Agents Framework (AAF): A Blueprint for AI Agent IDs*. 2026. <https://www.accountableagents.ai/paper.pdf>. Requirement identifiers (PV-, AG-, PR-, RV-, ES-, DR-) refer to its Appendix A.
- Agarwal, A.; Jones, M.B. *KYAPay Token*. IETF Internet-Draft draft-skyfire-oauth-kyapay-token-04, 2026.
- Hardt, D. *AAuth Protocol*. IETF Internet-Draft draft-hardt-oauth-aauth-protocol-11, 2026.
- EMVCo. *EMV Agentic Payments: Framework for Specifications*, v1.0 draft for public comment, 2026.
