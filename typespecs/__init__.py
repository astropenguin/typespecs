"""Data specifications via type hints."""

__all__ = [
    "ITSELF",
    "Config",
    "Consts",
    "Spec",
    "core",
    "from_annotated",
    "from_annotation",
    "from_annotations",
    "mapping",
    "ref",
    "typing",
]
__version__ = "13.0.0"


# dependencies
from . import core, mapping, typing
from .core import *

# constants
ITSELF = Consts.ITSELF
"""Sentinel for specifying metadata-stripped annotation itself.

Alias of ``Consts.ITSELF``.
"""
