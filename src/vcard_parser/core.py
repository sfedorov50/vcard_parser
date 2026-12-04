"""Core vCard parsing logic.

Only the standard library is used. The parser targets the subset of vCard
3.0 and 4.0 that covers the fields most contact files actually carry:
formatted name, structured name parts, phone numbers, email addresses and
postal addresses.

Design decision: a vCard property can appear more than once (a person may
have several phone numbers), so every repeatable field is exposed as a
list. Scalar fields such as ``formatted_name`` keep the first value seen.
This is one interpretation, chosen so that callers never have to guess
whether a field is a list or a scalar.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple


class VCard:
    """A single parsed contact.

    All list attributes are always present (possibly empty). Scalar
    attributes are ``None`` when the corresponding property was absent.
    """

    def __init__(self) -> None:
        self.formatted_name: Optional[str] = None
        self.name_parts: List[str] = []
        self.nicknames: List[str] = []
        self.phone_numbers: List[str] = []
        self.emails: List[str] = []
        self.addresses: List[str] = []
        self.organization: Optional[str] = None
        self.title: Optional[str] = None
        self.notes: List[str] = []
        self.version: Optional[str] = None
        self.raw: Dict[str, List[str]] = {}

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return "VCard(formatted_name={!r}, emails={!r}, phone_numbers={!r})".format(
            self.formatted_name, self.emails, self.phone_numbers
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, VCard):
            return NotImplemented
        return self.__dict__ == other.__dict__


# Lines in a vCard are folded when they exceed a transport limit. RFC 6350
# says a continuation line begins with a single space or tab. We unfold by
# joining the continuation to the previous line and dropping the leading
# whitespace character.
def _unfold_lines(text: str) -> List[str]:
    """Split *text* into logical lines, joining folded continuations."""
    raw_lines = text.splitlines()
    logical: List[str] = []
    for line in raw_lines:
        if line[:1] in (" ", "\t") and logical:
            logical[-1] += line[1:]
        else:
            logical.append(line)
    return logical


def _split_property(line: str) -> Optional[Tuple[str, Dict[str, List[str]], str]]:
    """Split a property line into (name, parameters, value).

    Returns ``None`` for lines that are not properties (blank lines, the
    BEGIN/END markers are filtered by the caller).

    The parameter section can contain quoted strings with colons or
    semicolons inside them, so a naive ``split(";")`` is wrong. We walk
    the line tracking whether we are inside double quotes.
    """
    if not line:
        return None
    # Find the colon that separates the property name/params from the value.
    in_quotes = False
    colon_index = -1
    for i, ch in enumerate(line):
        if ch == '"':
            in_quotes = not in_quotes
        elif ch == ":" and not in_quotes:
            colon_index = i
            break
    if colon_index == -1:
        return None
    head = line[:colon_index]
    value = line[colon_index + 1:]
    # The head is name;param=value;param=value...
    parts = _split_semicolons(head)
    name = parts[0].strip().upper()
    params: Dict[str, List[str]] = {}
    for part in parts[1:]:
        if "=" in part:
            pname, pval = part.split("=", 1)
        else:
            pname, pval = part, ""
        pname = pname.strip().upper()
        # Parameter values may themselves be comma separated lists.
        values = [v.strip().strip('"') for v in _split_commas(pval)]
        params.setdefault(pname, []).extend(values)
    return name, params, value


def _split_semicolons(text: str) -> List[str]:
    """Split on semicolons that are not inside double quotes."""
    return _split_quoted(text, ";")


def _split_commas(text: str) -> List[str]:
    """Split on commas that are not inside double quotes."""
    return _split_quoted(text, ",")


def _split_quoted(text: str, sep: str) -> List[str]:
    out: List[str] = []
    buf: List[str] = []
    in_quotes = False
    for ch in text:
        if ch == '"':
            in_quotes = not in_quotes
            buf.append(ch)
        elif ch == sep and not in_quotes:
            out.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    out.append("".join(buf))
    return out


def _unescape(value: str) -> str:
    """Undo vCard text escaping.

    RFC 6350 section 3.4 defines backslash escapes for comma, semicolon,
    backslash and newline. We also handle the legacy ``\\n`` form used by
    some 3.0 writers.
    """
    out: List[str] = []
    i = 0
    while i < len(value):
        ch = value[i]
        if ch == "\\" and i + 1 < len(value):
            nxt = value[i + 1]
            if nxt in (",", ";", "\\"):
                out.append(nxt)
                i += 2
                continue
            if nxt in ("n", "N"):
                out.append("\n")
                i += 2
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def _split_components(value: str) -> List[str]:
    """Split a structured value on unescaped semicolons, then unescape."""
    parts: List[str] = []
    buf: List[str] = []
    i = 0
    while i < len(value):
        ch = value[i]
        if ch == "\\" and i + 1 < len(value):
            buf.append(ch)
            buf.append(value[i + 1])
            i += 2
            continue
        if ch == ";":
            parts.append("".join(buf))
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    parts.append("".join(buf))
    return [_unescape(p) for p in parts]


def _join_nonempty(parts: List[str]) -> str:
    return " ".join(p for p in parts if p)


def parse_vcards(text: str) -> List[VCard]:
    """Parse the contents of a vCard file into a list of :class:`VCard`.

    ``text`` is the full file contents. Multiple cards in one file are
    supported; each ``BEGIN:VCARD`` / ``END:VCARD`` pair yields one object.
    A file with no ``BEGIN:VCARD`` marker is treated as a single card, which
    matches how many exporters actually behave.
    """
    logical_lines = _unfold_lines(text)
    cards: List[VCard] = []
    current: Optional[VCard] = None
    saw_begin = False

    for line in logical_lines:
        stripped = line.strip()
        if not stripped:
            continue
        upper = stripped.upper()
        if upper == "BEGIN:VCARD":
            saw_begin = True
            current = VCard()
            continue
        if upper == "END:VCARD":
            if current is not None:
                cards.append(current)
                current = None
            continue
        if current is None:
            # Tolerate files that omit BEGIN:VCARD.
            current = VCard()
        parsed = _split_property(line)
        if parsed is None:
            continue
        name, params, value = parsed
        current.raw.setdefault(name, []).append(value)
        _apply_property(current, name, params, value)

    if current is not None:
        cards.append(current)

    if not saw_begin and not cards:
        return []
    return cards


def _apply_property(
    card: VCard, name: str, params: Dict[str, List[str]], value: str
) -> None:
    """Assign a single property onto *card*."""
    if name == "FN":
        if card.formatted_name is None:
            card.formatted_name = _unescape(value)
    elif name == "N":
        card.name_parts = _split_components(value)
    elif name == "NICKNAME":
        for nick in _split_commas(value):
            card.nicknames.append(_unescape(nick))
    elif name == "TEL":
        card.phone_numbers.append(_unescape(value))
    elif name == "EMAIL":
        card.emails.append(_unescape(value))
    elif name == "ADR":
        card.addresses.append(_format_address(value))
    elif name == "ORG":
        if card.organization is None:
            card.organization = _join_nonempty(_split_components(value))
    elif name == "TITLE":
        if card.title is None:
            card.title = _unescape(value)
    elif name == "NOTE":
        card.notes.append(_unescape(value))
    elif name == "VERSION":
        if card.version is None:
            card.version = _unescape(value)


def _format_address(value: str) -> str:
    """Turn the 7-component ADR value into a single readable line.

    The components are post office box, extended address, street, locality,
    region, postal code and country. Empty components are dropped so that
    the result does not contain stray commas.
    """
    parts = _split_components(value)
    while len(parts) < 7:
        parts.append("")
    street = _join_nonempty([parts[0], parts[1], parts[2]])
    city_line = _join_nonempty([parts[3], parts[4], parts[5]])
    return _join_nonempty([street, city_line, parts[6]])
