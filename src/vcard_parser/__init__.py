"""Parse vCard 3.0 and 4.0 contact files into structured fields.

This package exposes a small, dependency-free parser. The public API is
deliberately narrow: :func:`parse_vcards` turns the text of a ``.vcf`` file
into a list of :class:`VCard` objects, and each object exposes the common
contact fields as plain attributes.
"""

from .core import VCard, parse_vcards

__all__ = ["VCard", "parse_vcards"]
