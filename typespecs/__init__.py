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
    "typing",
]
__version__ = "12.0.0"


# dependencies
from . import core, mapping, typing
from .core import *

# constants
ITSELF = Consts.ITSELF
"""Sentinel for specifying metadata-stripped annotation itself."""
