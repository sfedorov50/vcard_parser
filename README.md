# vcard_parser

Parses vCard 3.0 and 4.0 contact files into structured name, address, phone, and email fields.

```python
from vcard_parser import parse_vcards

text = """\
BEGIN:VCARD
VERSION:4.0
FN:Grace Hopper
N:Hopper;Grace;;;
EMAIL:grace@example.org
TEL:555-0100
ADR:;;1 Navy Yard;Washington;DC;20374;USA
END:VCARD
"""

cards = parse_vcards(text)
card = cards[0]
print(card.formatted_name)  # Grace Hopper
print(card.name_parts)      # ['Hopper', 'Grace', '', '', '']
print(card.emails)          # ['grace@example.org']
print(card.phone_numbers)   # ['555-0100']
print(card.addresses)       # ['1 Navy Yard Washington DC 20374 USA']
```

## Why this exists

Most vCard parsers pull in a dependency to handle the format, which is awkward
for scripts that only need a name, a phone number and an email address. This
library is standard-library only. The trade-off is scope: it does not try to
model every vCard property or the full parameter grammar. It recognises the
properties that contact files actually carry (`FN`, `N`, `NICKNAME`, `TEL`,
`EMAIL`, `ADR`, `ORG`, `TITLE`, `NOTE`, `VERSION`) and stores the rest in a
`raw` dictionary keyed by uppercased property name.

## What to watch out for

A vCard may contain the same property more than once. The parser treats every
repeatable field as a list, even when a given card happens to have only one
value. `formatted_name`, `organization`, `title` and `version` keep the first
value seen and are `None` when absent; the list fields are empty rather than
`None`. Structured names keep their five components in `name_parts` in the
order surname, given name, additional names, prefix, suffix. Addresses are
flattened into a single readable string with empty components dropped, so the
original component boundaries are not recoverable from `addresses` alone.

A file that omits the `BEGIN:VCARD` marker is still parsed as one card, which
matches how several exporters behave in practice.

## API

- `parse_vcards(text: str) -> list[VCard]`
- `VCard` with attributes: `formatted_name`, `name_parts`, `nicknames`,
  `phone_numbers`, `emails`, `addresses`, `organization`, `title`, `notes`,
  `version`, `raw`.
