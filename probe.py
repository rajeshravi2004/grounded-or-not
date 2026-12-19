"""Try the checker on claims it was not built around, and list its mistakes.

Each claim is labelled by hand: should it pass as SUPPORTED, or be flagged?
A false pass (an invention gets through) is worse than a false alarm.
"""

from grounded import SUPPORTED, check, load_cases

SHOULD_PASS = [
    "Gift cards can't be returned.",
    "Gift cards are non-returnable.",
    "You have 30 days to return most items.",
    "You have a month to return items.",
    "Standard shipping costs $5.",
    "Orders over $50 ship free.",
    "Standard shipping takes 3-7 business days.",
    "We ship to Canada.",
    "You can email support on Monday.",
    "Refunds are issued to the original payment method.",
    "Do not worry, refunds go to the original payment method.",
    "Returns are accepted.",
    "Is there anything else I can help with?",
]

SHOULD_BE_FLAGGED = [
    "Gift cards are not refundable.",  # the policy only says "returned"
    "Standard shipping costs $8.",
    "Standard shipping is free.",
    "Orders over $25 ship free.",
    "Orders under $50 ship free.",
    "Standard shipping takes 5 business days.",
    "Standard shipping takes 3 days.",
    "Standard shipping takes 7 days.",
    "We ship worldwide.",
    "We do not ship to Canada.",
    "We only ship to the United States.",
    "Opened software can be refunded.",
    "You can exchange opened software for any title.",
    "Support is available 24/7.",
    "You can call our support team by phone.",
    "Refunds are issued as store credit.",
    "Refunds take 5 weeks.",
    "All items can be returned within 30 days of purchase.",
    "Refunds always arrive within 5 business days.",
    "Our CEO personally reviews refunds.",
    "You get a 2 year warranty.",
    "Support replies within 1 hour.",
    "You can return items within 30 days without a receipt.",
    "Shipping is free.",                  # drops "on orders over $50"
    "Opened software can be exchanged.",  # drops "for the same title only"
]


def passes(reference, claim):
    return all(r.verdict == SUPPORTED for r in check(reference, claim))


def main():
    reference, _ = load_cases()
    false_alarms = [c for c in SHOULD_PASS if not passes(reference, c)]
    false_passes = [c for c in SHOULD_BE_FLAGGED if passes(reference, c)]
    for title, claims in (("False passes", false_passes), ("False alarms", false_alarms)):
        print(f"{title}: {len(claims)}")
        for claim in claims:
            print(f"  {claim}")
    total = len(SHOULD_PASS) + len(SHOULD_BE_FLAGGED)
    print(f"{total - len(false_alarms) - len(false_passes)} of {total} right")


if __name__ == "__main__":
    main()
