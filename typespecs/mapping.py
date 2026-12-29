"""Operations for multiple mappings."""

__all__ = ["fill", "group", "merge", "pop", "sort"]

# standard library
from collections import defaultdict
from collections.abc import Callable, Hashable, Iterable, Mapping, MutableMapping
from itertools import product
from typing import Any, Literal, Protocol, TypeVar, cast

# dependencies
import pandas as pd

# type hints
TKey = TypeVar("TKey", bound=Hashable)
TValue = TypeVar("TValue")
TMapping = TypeVar("TMapping", bound=Mapping[Hashable, Any])
Multiple = Mapping[Hashable, TValue] | TValue
"""Type alias for either a single value or a mapping of keys to values."""

Resolver = Callable[[Any, Any], Any] | Literal["override", "update"]
"""Type alias for a resolution of conflicts between old and new values.

Either a function that takes old and new values and returns resolved value,
or the name of a built-in resolution (``"override"`` or ``"update"``).
``pandas.NA`` is given as the old value if there is no old value.
"""


class SortKey(Protocol):
    """Protocol for keys for sorting."""

    def __lt__(self, other: Any, /) -> bool: ...


def fill(
    mappings: Iterable[Mapping[TKey, TValue]],
    filler: Multiple[Any],
    /,
) -> list[dict[Hashable, Any]]:
    """Fill missing keys in given mappings.

    Args:
        mappings: Iterable of mappings to fill.
        filler: Value(s) to fill missing keys with. Either a single value
            or a mapping of keys to values is accepted. In the latter case,
            keys not in the mapping are filled with ``pandas.NA``,
            and keys only in the mapping are added.

    Returns:
        List of filled dictionaries.
    """
    mappings = list(mappings)
    fillers: Mapping[Hashable, Any]

    if isinstance(filler, Mapping):
        fillers = dict.fromkeys(keys_of(mappings), pd.NA)
        fillers.update(cast(Mapping[Hashable, Any], filler))
    else:
        fillers = dict.fromkeys(keys_of(mappings), filler)

    filled = cast(
        list[dict[Hashable, Any]],
        [dict(mapping) for mapping in mappings],
    )

    for mapping, key in product(filled, fillers):
        mapping.setdefault(key, fillers[key])

    return filled


def group(
    mappings: Iterable[TMapping],
    key: Hashable | Callable[[TMapping], Hashable],
    /,
) -> list[list[TMapping]]:
    """Group given mappings by given key.

    Args:
        mappings: Iterable of mappings to group.
        key: Key or function to group by.

    Returns:
        List of groups of mappings in the order of their first appearance.
    """

    def key_of(mapping: TMapping, /) -> Hashable:
        return key(mapping) if callable(key) else mapping[key]

    groups: dict[Hashable, list[TMapping]] = defaultdict(list)

    for mapping in mappings:
        groups[key_of(mapping)].append(mapping)

    return list(groups.values())


def merge(
    mappings: Iterable[Mapping[TKey, TValue]],
    resolver: Multiple[Resolver],
    /,
) -> dict[TKey, TValue]:
    """Merge given mappings into a single dictionary.

    Args:
        mappings: Iterable of mappings to merge, from old to new.
        resolver: Resolution(s) of conflicts. Either a single resolution
            or a mapping of keys to resolutions is accepted. In the latter case,
            ``"override"`` is used for keys not in the mapping.

    Returns:
        Merged dictionary.
    """
    mappings = list(mappings)
    resolvers: dict[Hashable, Resolver]

    if isinstance(resolver, Mapping):
        resolvers = dict.fromkeys(keys_of(mappings), override)
        resolvers.update(cast(Mapping[Hashable, Resolver], resolver))
    else:
        resolvers = dict.fromkeys(keys_of(mappings), resolver)

    merged: dict[TKey, TValue] = {}

    for mapping in mappings:
        for key, val in mapping.items():
            if (resolver := resolvers[key]) == "override":
                resolver = override

            if resolver == "update":
                resolver = update

            merged[key] = resolver(merged.get(key, pd.NA), val)

    return merged


def pop(
    mappings: Iterable[MutableMapping[TKey, TValue]],
    key: TKey,
    /,
) -> list[TValue]:
    """Remove a key from given mappings in-place.

    Args:
        mappings: Iterable of mappings to remove the key from.
            Those without the key are ignored.
        key: Key to be removed.

    Returns:
        List of removed values.
    """
    popped: list[TValue] = []

    for mapping in mappings:
        if key in mapping:
            popped.append(mapping.pop(key))

    return popped


def sort(
    mappings: Iterable[TMapping],
    key: Hashable | Callable[[TMapping], SortKey],
    /,
    *,
    reverse: bool = False,
) -> list[TMapping]:
    """Sort given mappings.

    Args:
        mappings: Iterable of mappings to sort.
        key: Key or function to sort by.
        reverse: Whether to sort in reverse order.

    Returns:
        List of sorted mappings.
    """

    def key_of(mapping: TMapping, /) -> SortKey:
        return cast(SortKey, key(mapping) if callable(key) else mapping[key])

    return sorted(mappings, key=key_of, reverse=reverse)


def keys_of(mappings: Iterable[Mapping[TKey, Any]], /) -> set[TKey]:
    """Return all keys in given mappings.

    Args:
        mappings: Iterable of mappings to get keys from.

    Returns:
        Set of the keys.
    """
    return {key for mapping in mappings for key in mapping}


def override(old: Any, new: Any, /) -> Any:
    """Override old value with new value.

    Args:
        old: Old value.
        new: New value.

    Returns:
        New value if it is not ``pandas.NA``. Old value otherwise.
    """
    return old if new is pd.NA else new


def update(old: Any, new: Any, /) -> Any:
    """Update old mapping with new mapping.

    Args:
        old: Old mapping or ``pandas.NA``.
        new: New mapping or ``pandas.NA``.

    Returns:
        Updated dictionary. If either is ``pandas.NA``, the other is returned.
    """
    if old is pd.NA or new is pd.NA:
        return override(old, new)
    else:
        return {**old, **new}
