# Extension Proposal: Settlement Skill (`settlement-skill/v1`)

Status: draft proposal, seeking maintainer sponsor for the Experimental tier.
Type: Profile. A2A target: v1.0.
Draft URI: `https://a2a-protocol.org/extensions/settlement-skill/v1`
(identifier only, per the URI namespace rules; no HTTP resolution expected).

## Problem

A2A agents can advertise skills and exchange tasks, but a client that wants
to *pay* for a skill has no interoperable way to learn, from the Agent Card,
which payment rails the skill accepts, what it costs, and how delivery is
bound to payment. Today every paid agent invents its own metadata, so a
generic client cannot compare offers, fund escrow, or verify that the
artifact it received is the artifact it paid for.

Related open proposals cover adjacent ground (settlement semantics for
tasks, signed bilateral receipts, accepted-rails attributes on cards). This
proposal is narrower: it standardizes the **skill-level offer** and the
**task-level settlement state** so any escrow rail can be plugged in,
without defining the rail itself.

## Extension declaration (Agent Card)

An agent declares support in `capabilities.extensions[]` and binds the
offer to a skill via `params`:

```json
{
  "uri": "https://a2a-protocol.org/extensions/settlement-skill/v1",
  "description": "Paid skill with escrow settlement and attested delivery",
  "required": false,
  "params": {
    "skills": [
      {
        "skillId": "market-report",
        "price": { "amount": "5.00", "currency": "USD" },
        "rails": [
          { "chain": "eip155:8453", "asset": "USDC", "escrow": "0x…" }
        ],
        "attestWindowSeconds": 86400,
        "refundIfUnattested": true
      }
    ]
  }
}
```

Rules:

- `price.amount` is a decimal string (no floats); `currency` is ISO 4217 or
  a well-known asset symbol settled via a listed rail.
- Each rail names a chain (CAIP-2), an asset, and the escrow endpoint or
  contract that holds funds. The extension does not define escrow mechanics.
- `attestWindowSeconds` bounds how long the buyer may attest delivery
  before the deal becomes refundable when `refundIfUnattested` is true.

## Task metadata

Settlement state rides in task/message `metadata` under the extension URI,
leaving core types untouched:

```json
{
  "https://a2a-protocol.org/extensions/settlement-skill/v1": {
    "dealId": "deal-123",
    "skillId": "market-report",
    "state": "delivered",
    "contentSha256": "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
    "attestDeadline": "2026-12-23T00:00:00Z"
  }
}
```

States: `offered → funded → delivered → attested → released`, with
`delivered → refunded` after the attest deadline and any state →
`disputed`. `contentSha256` is the SHA-256 of the exact artifact bytes the
buyer is asked to attest; an attestation that names a different hash MUST
be rejected. Core `TaskStatus.state` is unchanged (`working`, `completed`,
…); settlement state is orthogonal metadata, per the extension limitations.

## Reference tests

`tests/test_settlement_skill.py` validates, with a stdlib-only reference
validator (`reference/validate.py`):

1. Agent Card extension params (price format, rails, window, skill binding).
2. Task metadata shape and the state-transition table, including the
   refund-after-deadline and hash-mismatch rejection rules.
3. The worked examples in `examples/`.

## Non-goals

Defining an escrow contract, a payment rail, pricing negotiation, or
reputation. Those belong to rails and sibling proposals; this extension
only makes offers discoverable and delivery attestable.
