"""Check which parts of an AI answer a reference document supports.

Run the example cases:   python grounded.py
Check your own files:    python grounded.py policy.txt answer.txt

How it works, for each sentence ("claim") of the answer:
  1. Reduce it to content words: drop filler, strip endings, map a few synonyms.
  2. Find the single reference sentence that contains most of those words.
  3. Compare numbers and negation with that sentence, then give a verdict.
"""

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

SUPPORTED = "SUPPORTED"          # every content word is in one reference sentence
PARTIAL = "PARTIAL"              # same topic, but the claim adds something
CONTRADICTED = "CONTRADICTED"    # same topic, but a number or a "not" differs
UNSUPPORTED = "UNSUPPORTED"      # no reference sentence is about this

# Below this share of matching words, the claim is not about that sentence.
SAME_TOPIC = 0.5

# Words that carry no fact. "only", "always", "all", "any" and "free" are left
# out of this list on purpose: adding one of them to a policy changes what it promises.
FILLER = set("""
a an the this that these those there here it its they them their we us our you
your i my me he she his her is are was were be been being am do does did has
have had can could may might will would shall should must to of in on at by for
from with within as and or but so if then than also just please get up about
into
""".split())

NEGATIONS = {"not", "no", "never", "cannot", "without", "neither", "nor"}

SYNONYMS = {
    "buy": "purchase", "bought": "purchase", "sent": "ship", "send": "ship",
    "deliver": "ship", "delivery": "ship", "reimburse": "refund",
    "reimbursement": "refund", "email": "mail", "e-mail": "mail",
}

NUMBER_WORDS = {
    word: str(value) for value, word in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve".split())
}
NUMBER_WORDS.update({"fourteen": "14", "fifteen": "15", "twenty": "20",
                     "thirty": "30", "sixty": "60", "ninety": "90"})

UNITS = {"minute", "hour", "day", "week", "month", "year", "$", "%"}

# Pleasantries are not claims. The whole sentence has to match to be skipped.
COURTESY = re.compile(
    r"(hi|hello|hey|thanks|thank you|sure|great question|happy to help"
    r"|thanks for (reaching out|your question|asking))( there)?\W*", re.I)


@dataclass
class Result:
    claim: str
    verdict: str
    evidence: str = ""
    unbacked: list = field(default_factory=list)
    reason: str = ""


# --- text to words ---------------------------------------------------------

def split_sentences(text):
    """Split on sentence ends, semicolons, bullets and blank lines."""
    sentences = []
    for block in re.split(r"\n\s*\n|\n(?=\s*(?:[-*#•]|\d+\.)\s)", text):
        block = re.sub(r"^\s*(?:[-*#•]+|\d+\.)\s+", "", block)
        block = " ".join(block.split())  # re-join hard-wrapped lines
        sentences += [s.strip() for s in re.split(r"(?<=[.!?;])\s+", block) if s.strip()]
    return sentences


def split_claims(answer):
    """Like split_sentences, but also split ", and we ..." into two claims."""
    claims = []
    for sentence in split_sentences(answer):
        claims += re.split(r",\s+(?:and|but|so)\s+(?=(?:we|you|it|they|there|your|our)\b)",
                           sentence, flags=re.I)
    return [c for c in claims if not COURTESY.fullmatch(c)]


def stem(word):
    """Crude stemmer. It only has to treat both texts the same way."""
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    for ending in ("ing", "ed", "es", "s"):
        if word.endswith(ending) and not word.endswith("ss") and len(word) - len(ending) >= 3:
            word = word[:-len(ending)]
            if ending in ("ing", "ed") and word[-1] == word[-2] and word[-1] not in "sl":
                word = word[:-1]  # shipped -> shipp -> ship
            break
    return word[:-1] if word.endswith("e") and len(word) > 3 else word


SYNONYM_STEMS = {stem(a): stem(b) for a, b in SYNONYMS.items()}


def tokenize(text):
    text = text.lower().replace("’", "'")
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)         # 1,000 -> 1000
    text = re.sub(r"\$\s*(\d+(?:\.\d+)?)", r"\1 $ ", text)  # $5 -> 5 $
    text = re.sub(r"\bpercent\b", "%", text)
    text = re.sub(r"(?<=\d)\s*[-–]\s*(?=\d)", " to ", text)  # 3-7 -> 3 to 7
    text = re.sub(r"\bnon-", "not ", text)
    text = re.sub(r"\b(?:can't|won't|\w+n't)(?!\w)", "not", text)
    tokens = re.findall(r"\d+(?:\.\d+)?|[a-z]+(?:-[a-z]+)*|[$%]", text)
    return [NUMBER_WORDS.get(t, t) for t in tokens]


def content_words(text):
    """Ordered {stem: original word}, without filler and negations."""
    words = {}
    for token in tokenize(text):
        if token not in FILLER and token not in NEGATIONS:
            key = stem(token)
            words.setdefault(SYNONYM_STEMS.get(key, key), token)
    return words


def numbers(text):
    """{(number, unit)}: "30 days" and "30 business days" both give ("30", "day").

    A range is one value, "3 to 7 days" -> ("3 to 7", "day"), so that an answer
    promising "3 days" does not match it.
    """
    number = r"\d+(?:\.\d+)?"
    tokens = " ".join(stem(t) for t in tokenize(text))
    found = set()
    for match in re.finditer(rf"({number}(?: to {number})?)(?=((?: \S+){{0,2}}))", tokens):
        # The unit is one of the next two words: "7 days" or "7 business days".
        unit = next((w for w in match[2].split() if w in UNITS), "")
        found.add((match[1], unit))
    return found


def is_negative(text):
    return any(t in NEGATIONS for t in tokenize(text))


# --- verdicts --------------------------------------------------------------

def find_conflict(claim, evidence):
    """Say how a claim disagrees with a sentence on the same topic, or return ""."""
    theirs = numbers(evidence)
    for number, unit in sorted(numbers(claim) - theirs):
        same_unit = sorted(n for n, u in theirs if u == unit and unit)
        if same_unit:
            return f"answer says {number} {unit}, reference says {' / '.join(same_unit)} {unit}"
    if is_negative(claim) != is_negative(evidence):
        return "one says it is so, the other says it is not"
    return ""


def check_claim(claim, reference_sentences):
    words = content_words(claim)
    if not words:
        return Result(claim, UNSUPPORTED, reason="nothing checkable in this sentence")

    # Best match: most shared words. On a tie, prefer a sentence that agrees, then
    # one that also shares filler words, so "we ship to" beats the heading "Shipping".
    best = None
    best_score = None
    for sentence in reference_sentences:
        theirs = content_words(sentence)
        coverage = sum(w in theirs for w in words) / len(words)
        conflict = find_conflict(claim, sentence)
        shared = len(set(tokenize(claim)) & set(tokenize(sentence)))
        score = (coverage, not conflict, shared)
        if best is None or score > best_score:
            best, best_score = (coverage, conflict, sentence, theirs), score

    if best is None or best[0] < SAME_TOPIC:
        return Result(claim, UNSUPPORTED, reason="the reference does not cover this")

    _, conflict, sentence, theirs = best
    unbacked = [original for key, original in words.items() if key not in theirs]
    if conflict:
        return Result(claim, CONTRADICTED, sentence, unbacked, conflict)
    if unbacked:
        return Result(claim, PARTIAL, sentence, unbacked,
                      "not in the reference: " + ", ".join(unbacked))
    return Result(claim, SUPPORTED, sentence)


def check(reference, answer):
    """The main entry point: one Result for each claim in the answer."""
    sentences = split_sentences(reference)
    return [check_claim(claim, sentences) for claim in split_claims(answer)]


def missing_facts(required, answer):
    """Required facts the answer leaves out: the same check, the other way round."""
    sentences = split_sentences(answer)
    return [f for f in required if check_claim(f, sentences).verdict != SUPPORTED]


# --- command line ----------------------------------------------------------

def print_report(results, missing=()):
    for r in results:
        print(f"  {r.verdict:<13} {r.claim}")
        if r.reason:
            print(f"  {'':<13}   why: {r.reason}")
        if r.evidence:
            print(f"  {'':<13}   ref: {r.evidence}")
    for fact in missing:
        print(f"  {'MISSING':<13} {fact}")


def load_cases():
    folder = Path(__file__).parent / "examples"
    reference = (folder / "policy.txt").read_text(encoding="utf-8")
    return reference, json.loads((folder / "cases.json").read_text(encoding="utf-8"))


def run_examples():
    reference, cases = load_cases()
    failed = 0
    for case in cases:
        results = check(reference, case["answer"])
        missing = missing_facts(case.get("required", []), case["answer"])
        ok = ([r.verdict for r in results] == case["expected"]
              and missing == case.get("missing", []))
        failed += not ok
        print(f"\n[{'ok' if ok else 'FAIL'}] {case['name']}")
        print_report(results, missing)
    print(f"\n{len(cases) - failed} of {len(cases)} cases gave the expected verdicts")
    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(description="Check an AI answer against a reference text.")
    parser.add_argument("reference", nargs="?", help="file with the reference text")
    parser.add_argument("answer", nargs="?", help="file with the AI answer")
    parser.add_argument("--required", metavar="FILE",
                        help="file with one required fact per line")
    args = parser.parse_args()
    if not args.reference:
        return run_examples()
    if not args.answer:
        parser.error("give both a reference file and an answer file")

    reference = Path(args.reference).read_text(encoding="utf-8")
    answer = Path(args.answer).read_text(encoding="utf-8")
    required = Path(args.required).read_text(encoding="utf-8") if args.required else ""
    required = [line.strip() for line in required.splitlines() if line.strip()]

    results = check(reference, answer)
    missing = missing_facts(required, answer)
    print_report(results, missing)
    return 1 if missing or any(r.verdict != SUPPORTED for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
