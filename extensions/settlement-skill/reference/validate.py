"""Stdlib-only reference validator for the settlement-skill extension draft."""
import re
from datetime import datetime, timezone

URI = "https://a2a-protocol.org/extensions/settlement-skill/v1"
AMOUNT = re.compile(r"^[0-9]+(\.[0-9]{1,6})?$")
CHAIN = re.compile(r"^[a-z0-9-]+:[A-Za-z0-9._-]+$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
TRANSITIONS = {
    "offered": {"funded", "disputed"},
    "funded": {"delivered", "disputed"},
    "delivered": {"attested", "refunded", "disputed"},
    "attested": {"released", "disputed"},
    "released": set(),
    "refunded": set(),
    "disputed": {"released", "refunded"},
}

def validate_offer(offer):
    errors = []
    if not offer.get("skillId"):
        errors.append("skillId required")
    price = offer.get("price") or {}
    if not isinstance(price.get("amount"), str) or not AMOUNT.match(price["amount"]):
        errors.append("price.amount must be a decimal string")
    if len(str(price.get("currency", ""))) < 3:
        errors.append("price.currency required")
    rails = offer.get("rails") or []
    if not rails:
        errors.append("at least one rail required")
    for rail in rails:
        if not CHAIN.match(str(rail.get("chain", ""))):
            errors.append(f"rail chain must be CAIP-2: {rail.get('chain')!r}")
        if not rail.get("asset") or not rail.get("escrow"):
            errors.append("rail asset and escrow required")
    if not isinstance(offer.get("attestWindowSeconds"), int) or offer["attestWindowSeconds"] < 60:
        errors.append("attestWindowSeconds must be an integer >= 60")
    if not isinstance(offer.get("refundIfUnattested"), bool):
        errors.append("refundIfUnattested must be boolean")
    return errors

def validate_agent_card_extension(ext):
    errors = []
    if ext.get("uri") != URI:
        errors.append(f"uri must be {URI}")
    skills = (ext.get("params") or {}).get("skills") or []
    if not skills:
        errors.append("params.skills must list at least one paid skill")
    for offer in skills:
        errors += validate_offer(offer)
    return errors

def validate_task_metadata(meta):
    errors = []
    if not meta.get("dealId") or not meta.get("skillId"):
        errors.append("dealId and skillId required")
    if meta.get("state") not in TRANSITIONS:
        errors.append(f"unknown state {meta.get('state')!r}")
    if meta.get("state") in ("delivered", "attested", "released"):
        if not SHA256.match(str(meta.get("contentSha256", ""))):
            errors.append("delivered+ states require contentSha256")
    return errors

def check_transition(meta, next_state, *, attested_sha256=None, now=None):
    """Return an error string, or None if the transition is allowed."""
    state = meta.get("state")
    if next_state not in TRANSITIONS.get(state, set()):
        return f"illegal transition {state} -> {next_state}"
    if next_state == "attested" and attested_sha256 != meta.get("contentSha256"):
        return "attestation hash mismatch"
    if next_state == "refunded" and state == "delivered":
        deadline = meta.get("attestDeadline")
        if deadline:
            dl = datetime.fromisoformat(deadline.replace("Z", "+00:00"))
            if (now or datetime.now(timezone.utc)) <= dl:
                return "refund before attest deadline"
    return None
