"""Deterministic reading aids keyed by the stable handbook section IDs."""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    label: str
    pattern: str
    suggestion: str
    supplied: str = ""


ARRIVAL = "damaged-items#damage-on-arrival"
EVENT = r"\b(?:arrived|delivered|received|got here|came in)\b"
DATE = (r"\b(?:yesterday|today|this morning|last (?:night|week|month)|"
        r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|twenty) (?:days?|weeks?) ago|"
        r"(?:mon|tues|wednes|thurs|fri|satur|sun)day|"
        r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
        r"aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+\d{1,2}|"
        r"\d{1,4}[-/]\d{1,2}(?:[-/]\d{1,4})?)\b")
DELIVERY = Rule(
    "Delivery date",
    r"(?:^|[.!?;]\s*|\b(?:confirm|ask|know|tell us|tell me|share|remember)\s+)"
    r"(?:when|what (?:day|date)|which (?:day|date))\b[^.?!;\n]{0,65}\b(?:arriv\w*|deliver\w*|receiv\w*|get here)\b|"
    r"\b(?:confirm|provide|share|send|tell|need|supply|include|let us know)\b[^.?!;\n]{0,80}\b(?:delivery|arrival) date\b",
    "When did your order arrive?",
    EVENT + r"(?:\s+(?:on|the|it|my|order|item|package|parcel|headphones|broken|damaged)){0,3}\s+" + DATE
    + "|" + DATE + r"(?:,?\s+(?:my|the|it|order|item|package|parcel|was|i)){0,4}\s+" + EVENT,
)
ORDER = Rule("Order number", r"\border (?:number|id|reference)\b", "Please share your order number.",
             r"\border\s*(?:(?:number|id|reference)\s*[:#]?\s*|#)\s*[a-z-]*\d{3,}\b")
ITEM_PHOTO = Rule("Photo of the damage", r"\b(?:photos?|pictures?|images?)\b[^.!?]{0,65}\b(?:item|damage|headphones|device|product)\b",
                  "Please include a clear photo of the damaged item.")
PACK_PHOTO = Rule("Photo of the packaging", r"\b(?:photos?|pictures?|images?)\b[^.!?]{0,85}\b(?:packaging|box|carton)\b",
                  "Please include a clear photo of the packaging.")
RULES = {
    ARRIVAL: (DELIVERY, ORDER, ITEM_PHOTO, PACK_PHOTO),
    "damaged-items#damage-after-delivery": (
        Rule("Repair options", r"\brepair\b", "Support can check whether repair options are available."),),
    "returns#change-of-mind-returns": (
        Rule("Unused condition", r"\bunused\b", "Is the item unused?"),
        Rule("Original packaging", r"\boriginal (?:box|packaging)\b", "Do you have the original packaging?"),
        Rule("Return window", r"\b(?:30|thirty)[ -](?:calendar )?days?\b", "The return window is 30 calendar days from delivery.")),
    "returns#opened-software": (
        Rule("Seal or redemption status", r"\b(?:opened|unopened|redeemed|sealed)\b",
             "Has the physical package been opened or the product key redeemed?"),),
    "shipping-delays#late-or-stalled-shipment": (
        ORDER, Rule("Carrier trace", r"\b(?:trace|carrier investigation)\b",
                    "Once the policy conditions are met, support can request a carrier trace.")),
    "shipping-delays#delivered-but-missing": (
        Rule("Delivery location checks", r"\b(?:safe places?|delivery photo|neighbou?r|household)\b",
             "Please check the delivery photo, safe places and anyone who may have accepted the parcel."),
        Rule("Wait before reporting", r"\b(?:24|twenty-four)[ -]hours?\b",
             "If it is still missing after 24 hours, send us your order number and tracking status.")),
    "billing-errors#duplicate-charges": (
        ORDER, Rule("Payment status", r"\b(?:posted|settled|pending)\b", "Have both payments posted, or is one pending?"),
        Rule("Charge dates", r"\bdates?\b", "Please share the dates of both charges."),
        Rule("Charge amounts", r"\bamounts?\b", "What were the amounts of the charges?")),
    "billing-errors#incorrect-amount": (
        ORDER, Rule("Confirmed total", r"\b(?:confirmed total|checkout total|confirmation total)\b",
                    "What was the confirmed total at checkout?"),
        Rule("Statement amount", r"\b(?:amount on (?:your |the )?statement|statement amount)\b",
             "What is the amount on your statement?")),
}


def in_ticket(rule: Rule, ticket: str) -> bool:
    return bool(rule.supplied and re.search(rule.supplied, ticket, re.I))


def in_reply(rule: Rule, reply: str) -> bool:
    return bool(re.search(rule.pattern, reply, re.I))


def review_checks(ticket: str, evidence: list[dict]) -> dict:
    return {
        p["id"]: [
            {"label": rule.label, "pattern": rule.pattern, "suggestion": rule.suggestion,
             "supplied": in_ticket(rule, ticket)}
            for rule in RULES[p["id"]]
        ]
        for p in evidence if p["id"] in RULES
    }
