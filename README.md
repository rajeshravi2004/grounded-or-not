# Grounded or not

Checks an AI assistant's answer against a reference document, claim by claim, and says which
parts the document supports. Python 3.9+, standard library only, no API calls.

## Run it

```
python grounded.py              # run the example cases
python -m unittest              # run the tests
python probe.py                 # try claims it was not built around, list its mistakes
```

On your own files, optionally with a list of facts the answer must include:

```
python grounded.py examples/policy.txt examples/answer.txt --required examples/required.txt
```

```
  SUPPORTED     You can return items within 30 days of purchase.
                  ref: You can return most items within 30 days of purchase with the original receipt.
  CONTRADICTED  Refunds go to the original payment method within 10 business days.
                  why: answer says 10 day, reference says 5 day
                  ref: Refunds go to the original payment method within 5 business days.
  UNSUPPORTED   We also offer free return pickup from your home.
                  why: the reference does not cover this
  MISSING       Original receipt
```

The exit code is 1 if anything was flagged, so it can gate a script.

## Verdicts

| Verdict | Meaning |
|---|---|
| `SUPPORTED` | One reference sentence contains every content word of the claim |
| `PARTIAL` | Same topic, but the claim adds words the reference does not have (they are listed) |
| `CONTRADICTED` | Same topic, but a number differs, or one says "not" and the other does not |
| `UNSUPPORTED` | No reference sentence shares at least half of the claim's words |

`SUPPORTED` is strict on purpose. A false alarm costs someone a second look; an invented promise
that gets through reaches a customer.

## Files

- `grounded.py`: the checker and the command line. Start reading at `check()`.
- `examples/`: a made-up policy and the example cases. The first three are the supported, not
  supported and in-between cases from the brief.
- `test_grounded.py`: runs the cases, plus tests for bugs found along the way.
- `probe.py`: 38 more claims, labelled by hand as "should pass" or "should be flagged".

## Where it gets it wrong

It compares words, not meaning. The probe gets 29 of 38 right: 3 false passes and 6 false alarms.
Read that as a list of weak spots, not an accuracy score. The claims are few, they use one policy,
and I fixed two bugs that the probe exposed.

False passes, the kind that matters:

- **Dropped conditions.** "Shipping is free" passes, because the policy says "Shipping is free on
  orders over $50". Every word is there, but the condition is gone. `--required` can catch this, but
  only for facts you thought to list.
- **"Only" applied to the wrong thing.** "We only ship to the United States" passes, because the
  policy says "the United States and Canada only".

False alarms:

- **Paraphrase.** "A month" for "30 days", or "refunds are issued" for "refunds go", gives `PARTIAL`.
- **A "not" about something else.** "Do not worry, refunds go to the original payment method" gives
  `CONTRADICTED`.
- **Facts spread over two sentences.** Each claim is compared with one reference sentence at a time.

The false passes and the "do not worry" case are in the tests as expected failures.

## What I would change

Flag dropped conditions. When the matched sentence has a limit ("on orders over", "only", "with the
original receipt") and the claim leaves it out, report `PARTIAL` and quote the limit. It is the most
harmful miss, and the checker already has the matching sentence in hand.
