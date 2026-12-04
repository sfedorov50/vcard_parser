import unittest

from vcard_parser import VCard, parse_vcards


SIMPLE = """\
BEGIN:VCARD
VERSION:3.0
FN:Ada Lovelace
N:Lovelace;Ada;;;
EMAIL:ada@example.org
TEL:+44 20 7946 0958
END:VCARD
"""

MULTI = """\
BEGIN:VCARD
VERSION:4.0
FN:Grace Hopper
N:Hopper;Grace;Brewster;Murray;
EMAIL:grace@example.org
EMAIL:ghopper@example.net
TEL:555-0100
TEL:555-0101
END:VCARD
BEGIN:VCARD
VERSION:3.0
FN:Alan Turing
N:Turing;Alan;;;
EMAIL:alan@example.org
END:VCARD
"""


class ParseBasicTests(unittest.TestCase):
    def test_single_card_fields(self):
        cards = parse_vcards(SIMPLE)
        self.assertEqual(len(cards), 1)
        card = cards[0]
        self.assertEqual(card.formatted_name, "Ada Lovelace")
        self.assertEqual(card.version, "3.0")
        self.assertEqual(card.emails, ["ada@example.org"])
        self.assertEqual(card.phone_numbers, ["+44 20 7946 0958"])

    def test_structured_name_parts(self):
        card = parse_vcards(SIMPLE)[0]
        self.assertEqual(card.name_parts, ["Lovelace", "Ada", "", "", ""])

    def test_multiple_cards(self):
        cards = parse_vcards(MULTI)
        self.assertEqual(len(cards), 2)
        self.assertEqual(cards[0].formatted_name, "Grace Hopper")
        self.assertEqual(cards[1].formatted_name, "Alan Turing")

    def test_repeated_properties_become_lists(self):
        card = parse_vcards(MULTI)[0]
        self.assertEqual(card.emails, ["grace@example.org", "ghopper@example.net"])
        self.assertEqual(card.phone_numbers, ["555-0100", "555-0101"])

    def test_missing_fields_are_none_or_empty(self):
        card = parse_vcards(SIMPLE)[0]
        self.assertIsNone(card.organization)
        self.assertIsNone(card.title)
        self.assertEqual(card.addresses, [])
        self.assertEqual(card.notes, [])

    def test_empty_input(self):
        self.assertEqual(parse_vcards(""), [])

    def test_returns_vcard_instances(self):
        card = parse_vcards(SIMPLE)[0]
        self.assertIsInstance(card, VCard)


class ParseEdgeCaseTests(unittest.TestCase):
    def test_folded_line_is_joined(self):
        text = (
            "BEGIN:VCARD\n"
            "VERSION:4.0\n"
            "FN:Someone With A Very Long Name That Was Folded\n"
            "NOTE:This note is folded\n"
            "  across two physical lines\n"
            "END:VCARD\n"
        )
        card = parse_vcards(text)[0]
        self.assertEqual(card.notes, ["This note is folded across two physical lines"])

    def test_escaped_characters_are_unescaped(self):
        text = (
            "BEGIN:VCARD\n"
            "VERSION:4.0\n"
            "FN:Doe\\, John\n"
            "NOTE:Line one\\nLine two\n"
            "END:VCARD\n"
        )
        card = parse_vcards(text)[0]
        self.assertEqual(card.formatted_name, "Doe, John")
        self.assertEqual(card.notes, ["Line one\nLine two"])

    def test_quoted_parameter_with_colon(self):
        text = (
            "BEGIN:VCARD\n"
            "VERSION:4.0\n"
            "FN:Example\n"
            'TEL;TYPE="voice:home":+1-555-0100\n'
            "END:VCARD\n"
        )
        card = parse_vcards(text)[0]
        self.assertEqual(card.phone_numbers, ["+1-555-0100"])

    def test_address_components_are_combined(self):
        text = (
            "BEGIN:VCARD\n"
            "VERSION:3.0\n"
            "FN:Example\n"
            "ADR;TYPE=HOME:;;123 Main St;Springfield;IL;62704;USA\n"
            "END:VCARD\n"
        )
        card = parse_vcards(text)[0]
        self.assertEqual(card.addresses, ["123 Main St Springfield IL 62704 USA"])

    def test_address_with_empty_components(self):
        text = (
            "BEGIN:VCARD\n"
            "VERSION:3.0\n"
            "FN:Example\n"
            "ADR:;;;OnlyCity;;;\n"
            "END:VCARD\n"
        )
        card = parse_vcards(text)[0]
        self.assertEqual(card.addresses, ["OnlyCity"])

    def test_missing_begin_marker_still_parses(self):
        text = "VERSION:3.0\nFN:Loose Card\nEMAIL:loose@example.org\n"
        cards = parse_vcards(text)
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0].formatted_name, "Loose Card")
        self.assertEqual(cards[0].emails, ["loose@example.org"])

    def test_organization_and_title(self):
        text = (
            "BEGIN:VCARD\n"
            "VERSION:4.0\n"
            "FN:Example\n"
            "ORG:Acme;Research\n"
            "TITLE:Engineer\n"
            "END:VCARD\n"
        )
        card = parse_vcards(text)[0]
        self.assertEqual(card.organization, "Acme Research")
        self.assertEqual(card.title, "Engineer")

    def test_raw_properties_are_retained(self):
        card = parse_vcards(SIMPLE)[0]
        self.assertIn("EMAIL", card.raw)
        self.assertEqual(card.raw["EMAIL"], ["ada@example.org"])


if __name__ == "__main__":
    unittest.main()
