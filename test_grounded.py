import unittest

from grounded import (CONTRADICTED, PARTIAL, SUPPORTED, UNSUPPORTED, check,
                      load_cases, missing_facts, numbers)

REFERENCE, CASES = load_cases()


def verdicts(answer, reference=REFERENCE):
    return [r.verdict for r in check(reference, answer)]


class ExampleCases(unittest.TestCase):
    def test_every_case_gives_the_expected_verdicts(self):
        for case in CASES:
            with self.subTest(case["name"]):
                self.assertEqual(verdicts(case["answer"]), case["expected"])
                self.assertEqual(missing_facts(case.get("required", []), case["answer"]),
                                 case.get("missing", []))


class Details(unittest.TestCase):
    def test_partial_names_the_invented_words(self):
        [result] = check(REFERENCE, "Gift cards cannot be returned in stores.")
        self.assertEqual((result.verdict, result.unbacked), (PARTIAL, ["stores"]))

    def test_widening_word_is_not_ignored(self):
        # Found by probe.py: "any" used to be a filler word, so this passed.
        self.assertEqual(verdicts("You can exchange opened software for any title."), [PARTIAL])

    def test_a_range_is_one_value(self):
        self.assertEqual(verdicts("Standard shipping takes 3-7 business days."), [SUPPORTED])
        for days in (3, 5, 7):
            self.assertEqual(verdicts(f"Standard shipping takes {days} days."), [CONTRADICTED])

    def test_numbers_next_to_each_other_are_all_read(self):
        self.assertEqual(numbers("30 days 60 days"), {("30", "day"), ("60", "day")})
        self.assertEqual(numbers("15%, 3 to 7 business days, $1,000"),
                         {("15", "%"), ("3 to 7", "day"), ("1000", "$")})

    def test_empty_inputs(self):
        self.assertEqual(verdicts(""), [])
        self.assertEqual(verdicts("Shipping is free.", reference=""), [UNSUPPORTED])


class KnownMisses(unittest.TestCase):
    """Wrong today. If one starts passing, unittest reports it so we can move it."""

    @unittest.expectedFailure
    def test_dropped_condition(self):
        self.assertNotEqual(verdicts("Shipping is free."), [SUPPORTED])

    @unittest.expectedFailure
    def test_only_applied_to_the_wrong_thing(self):
        self.assertNotEqual(verdicts("We only ship to the United States."), [SUPPORTED])

    @unittest.expectedFailure
    def test_negation_about_something_else(self):
        self.assertEqual(
            verdicts("Do not worry, refunds go to the original payment method."), [PARTIAL])


if __name__ == "__main__":
    unittest.main()
