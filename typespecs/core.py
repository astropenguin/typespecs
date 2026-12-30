"""Core features to create specification DataFrames from annotations."""

__all__ = [
    "Config",
    "Consts",
    "Spec",
    "from_annotated",
    "from_annotation",
    "from_annotations",
    "ref",
]

# standard library
from collections.abc import Hashable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from enum import Enum, auto
from operator import is_not
from typing import TYPE_CHECKING, Annotated, Any, NotRequired, Self, TypeVar, overload

# dependencies
import pandas as pd
from readonlydict import Items, ReadonlyDict
from typing_extensions import TypedDict

from .mapping import (
    Multiple,
    Resolver,
    fill,
    pop,
    sort,
)
from .mapping import group as group_
from .mapping import merge as merge_
from .typing import (
    del_metadata,
    get_annotations,
    get_metadata,
    get_subannotations,
)


# constants
class Consts(Enum):
    """Constants for typespecs."""

    INDICES = auto()
    """Key for the indices of a type specification (internal use).

    The indices are a tuple of the root index, the orders of sub-annotations,
    infinity, and the order of the type specification in the annotation (if any).
    The infinity separates the row from the order, and sorts the annotation
    after its sub-annotations.
    """

    ITSELF = auto()
    """Sentinel for specifying metadata-stripped annotation itself.

    If it is used as a value of a type specification,
    it is replaced by the metadata-stripped annotation
    that has the type specification.
    """

    def __repr__(self) -> str:
        """Return ``repr(self)``."""
        return f"<{self.name}>"


# type hints
TKey = TypeVar("TKey", bound=Hashable)


class Config(TypedDict):
    """Configuration for typespecs.

    This dictionary defines the configuration settings that can be provided
    via the ``__typespecs_config__`` attribute of an object to take precedence
    over the default behavior of ``typespecs.from_annotated``.
    """

    conflict: NotRequired[Multiple[Resolver]]
    """Resolution strategy for conflicts between metadata.
    Either a single resolution or a mapping of column names
    to resolutions is accepted. As built-in resolutions,
    ``"override"`` (new value overrides old value; default behavior)
    and ``"update"`` (new mapping updates old mapping) are supported.
    A function that takes old and new values and returns
    resolved value can also be accepted as a custom resolution.
    """

    data: NotRequired[str | None]
    """Name of the column for the actual data of the annotations.
    If it is ``None``, the data column will not be created.
    """

    default: NotRequired[Multiple[Any]]
    """Default value for each column. Either a single value
    or a mapping of column names to values is accepted.
    If the specified columns are not present in the created specification
    DataFrame, each column filled with the specified value will be added.
    """

    depth: NotRequired[int | None]
    """Maximum depth of sub-annotations to search.
    If it is ``None``, all sub-annotations will be searched.
    """

    merge: NotRequired[bool]
    """Whether to merge all sub-annotations into a single row.
    If it is ``False``, each sub-annotation will have its own row.
    """

    separator: NotRequired[str]
    """Separator for concatenating root and sub-indices."""

    type: NotRequired[str | None]
    """Name of the column for the metadata-stripped annotations.
    If it is ``None``, the type column will not be created.
    """


class Spec(ReadonlyDict[Hashable, Any]):
    """Type specification.

    This is a subclass of the read-only dictionary without any runtime modifications.
    It is intended to distinguish a type specification from other type metadata.
    """

    if TYPE_CHECKING:

        @overload
        def __new__(cls, iterable: Items[TKey, Any], /, **kwargs: Any) -> Self: ...
        @overload
        def __new__(cls, mapping: Mapping[TKey, Any], /, **kwargs: Any) -> Self: ...
        @overload
        def __new__(cls, **kwargs: Any) -> Self: ...
        def __new__(cls, *args: Any, **kwargs: Any) -> Any: ...

        @overload
        @classmethod
        def fromkeys(cls, iterable: Iterable[TKey], /) -> Self: ...
        @overload
        @classmethod
        def fromkeys(cls, iterable: Iterable[TKey], value: Any, /) -> Self: ...
        @classmethod
        def fromkeys(cls, *args: Any, **kwargs: Any) -> Any: ...

        def __or__(self, other: Mapping[TKey, Any], /) -> Self: ...


@dataclass(frozen=True)
class Ref:
    """Reference to an attribute of an object (see ``ref`` for details)."""

    name: str
    """Name of the attribute."""


def from_annotated(
    obj: Any,
    /,
    conflict: Multiple[Resolver] = "override",
    data: str | None = "data",
    default: Multiple[Any] = pd.NA,
    depth: int | None = None,
    merge: bool = True,
    separator: str = "/",
    type: str | None = "type",
) -> pd.DataFrame:
    """Create a specification DataFrame from given object with annotations.

    Args:
        obj: Object to convert.
        conflict: Resolution strategy for conflicts between metadata.
            Either a single resolution or a mapping of column names
            to resolutions is accepted. As built-in resolutions,
            ``"override"`` (new value overrides old value; default behavior)
            and ``"update"`` (new mapping updates old mapping) are supported.
            A function that takes old and new values and returns
            resolved value can also be accepted as a custom resolution.
        data: Name of the column for the actual data of the annotations.
            If it is ``None``, the data column will not be created.
        default: Default value for each column. Either a single value
            or a mapping of column names to values is accepted.
            If the specified columns are not present in the created specification
            DataFrame, each column filled with the specified value will be added.
        depth: Maximum depth of sub-annotations to search.
            If it is ``None``, all sub-annotations will be searched.
        merge: Whether to merge all sub-annotations into a single row.
            If it is ``False``, each sub-annotation will have its own row.
        separator: Separator for concatenating root and sub-indices.
        type: Name of the column for the metadata-stripped annotations.
            If it is ``None``, the type column will not be created.

    Returns:
        Created specification DataFrame.

    Raises:
        AttributeError: Raised if the object does not have an attribute
            referred to by ``ref``.

    Note:
        If the given object has a ``__typespecs_config__`` attribute,
        the configuration settings defined in it will take precedence
        over the arguments passed to this function.
    """
    config = getattr(obj, "__typespecs_config__", {})
    conflict = config.get("conflict", conflict)
    data = config.get("data", data)
    default = config.get("default", default)
    depth = config.get("depth", depth)
    merge = config.get("merge", merge)
    separator = config.get("separator", separator)
    type = config.get("type", type)

    if data is None:
        annotations = get_annotations(obj)
    else:
        annotations: dict[str, Any] = {}

        for index, annotation in get_annotations(obj).items():
            # refer to the data so that references in them are not replaced
            spec = Spec({data: Ref(index) if hasattr(obj, index) else pd.NA})
            annotations[index] = Annotated[annotation, spec]

    annotations.pop("__typespecs_config__", None)
    specs: list[dict[Hashable, Any]] = []

    for index, annotation in annotations.items():
        specs.extend(
            pre(
                annotation,
                conflict=conflict,
                depth=depth,
                index=index,
                merge=merge,
                owner=obj,
                type=type,
            )
        )

    return post(specs, default=default, separator=separator)


def from_annotation(
    obj: Any,
    /,
    *,
    conflict: Multiple[Resolver] = "override",
    default: Multiple[Any] = pd.NA,
    depth: int | None = None,
    index: str = "root",
    merge: bool = True,
    separator: str = "/",
    type: str | None = "type",
) -> pd.DataFrame:
    """Create a specification DataFrame from given annotation.

    Args:
        obj: Annotation to convert.
        conflict: Resolution strategy for conflicts between metadata.
            Either a single resolution or a mapping of column names
            to resolutions is accepted. As built-in resolutions,
            ``"override"`` (new value overrides old value; default behavior)
            and ``"update"`` (new mapping updates old mapping) are supported.
            A function that takes old and new values and returns
            resolved value can also be accepted as a custom resolution.
        default: Default value for each column. Either a single value
            or a mapping of column names to values is accepted.
            If the specified columns are not present in the created specification
            DataFrame, each column filled with the specified value will be added.
        depth: Maximum depth of sub-annotations to search.
            If it is ``None``, all sub-annotations will be searched.
        index: Root index of the created specification DataFrame.
        merge: Whether to merge all sub-annotations into a single row.
            If it is ``False``, each sub-annotation will have its own row.
        separator: Separator for concatenating root and sub-indices.
        type: Name of the column for the metadata-stripped annotations.
            If it is ``None``, the type column will not be created.

    Returns:
        Created specification DataFrame.
    """
    specs = pre(
        obj,
        conflict=conflict,
        depth=depth,
        index=index,
        merge=merge,
        type=type,
    )
    return post(specs, default=default, separator=separator)


def from_annotations(
    obj: Mapping[str, Any],
    /,
    *,
    conflict: Multiple[Resolver] = "override",
    default: Multiple[Any] = pd.NA,
    depth: int | None = None,
    merge: bool = True,
    separator: str = "/",
    type: str | None = "type",
) -> pd.DataFrame:
    """Create a specification DataFrame from given annotations.

    Args:
        obj: Mapping of indices to annotations to convert.
        conflict: Resolution strategy for conflicts between metadata.
            Either a single resolution or a mapping of column names
            to resolutions is accepted. As built-in resolutions,
            ``"override"`` (new value overrides old value; default behavior)
            and ``"update"`` (new mapping updates old mapping) are supported.
            A function that takes old and new values and returns
            resolved value can also be accepted as a custom resolution.
        default: Default value for each column. Either a single value
            or a mapping of column names to values is accepted.
            If the specified columns are not present in the created specification
            DataFrame, each column filled with the specified value will be added.
        depth: Maximum depth of sub-annotations to search.
            If it is ``None``, all sub-annotations will be searched.
        merge: Whether to merge all sub-annotations into a single row.
            If it is ``False``, each sub-annotation will have its own row.
        separator: Separator for concatenating root and sub-indices.
        type: Name of the column for the metadata-stripped annotations.
            If it is ``None``, the type column will not be created.

    Returns:
        Created specification DataFrame.
    """
    specs: list[dict[Hashable, Any]] = []

    for index, annotation in obj.items():
        specs.extend(
            pre(
                annotation,
                conflict=conflict,
                depth=depth,
                index=index,
                merge=merge,
                type=type,
            )
        )

    return post(specs, default=default, separator=separator)


def ref(name: str, /) -> Any:
    """Return a reference to an attribute of an object with annotations.

    If it is used as a value of a type specification, it is replaced
    by the attribute (e.g., a field) of the object given to ``from_annotated``.
    That in a dictionary, list, or tuple (including nested ones) is also replaced.

    Args:
        name: Name of the attribute.

    Returns:
        Reference to the attribute.

    Note:
        References are replaced before conflicts between metadata are resolved.
        They are left as they are in ``from_annotation`` and ``from_annotations``,
        because there are no objects to refer to.
    """
    return Ref(name)


def find(
    annotation: Any,
    /,
    *,
    depth: int | None = None,
    indices: tuple[Hashable, ...] = ("root",),
    owner: Any = None,
    type: str | None = "type",
) -> Iterator[dict[Hashable, Any]]:
    """Find all type specifications (with indices) in given annotation.

    Args:
        annotation: Annotation to search.
        depth: Maximum depth of sub-annotations to search.
            If it is ``None``, all sub-annotations will be searched.
        indices: Indices of the annotation.
        owner: Object that references in the type specifications refer to.
            If it is ``None``, they are left as they are.
        type: Key for the metadata-stripped annotations.
            If it is ``None``, they will not be included.

    Yields:
        Dictionary of each type specification with its indices
        (``Consts.INDICES``). For each annotation, a dictionary without
        any type specification comes first, so that annotations
        without type specifications are also found.
    """
    itself = del_metadata(annotation, recursive=True)

    if type is None:
        yield {Consts.INDICES: (*indices, float("inf"))}
    else:
        yield {Consts.INDICES: (*indices, float("inf")), type: itself}

    for order, spec in enumerate(get_metadata(annotation, type=Spec)):
        yield {
            Consts.INDICES: (*indices, float("inf"), order),
            **{
                key: itself if val is Consts.ITSELF else resolve(val, owner)
                for key, val in spec.items()
            },
        }

    if depth != 0:
        for order, subann in enumerate(get_subannotations(annotation)):
            yield from find(
                subann,
                depth=None if depth is None else depth - 1,
                indices=(*indices, order),
                owner=owner,
                type=type,
            )


def pre(
    annotation: Any,
    /,
    conflict: Multiple[Resolver] = "override",
    depth: int | None = None,
    index: str = "root",
    merge: bool = True,
    owner: Any = None,
    type: str | None = "type",
) -> list[dict[Hashable, Any]]:
    """Create a list of type specifications (with indices) from given annotation.

    Args:
        annotation: Annotation to convert.
        conflict: Resolution strategy for conflicts between metadata.
            See ``from_annotation`` for details.
        depth: Maximum depth of sub-annotations to search.
            If it is ``None``, all sub-annotations will be searched.
        index: Root index of the annotation.
        merge: Whether to merge all sub-annotations into a single dictionary.
            If it is ``False``, each sub-annotation will have its own dictionary.
        owner: Object that references in the type specifications refer to.
            If it is ``None``, they are left as they are.
        type: Key for the metadata-stripped annotations.
            If it is ``None``, they will not be included.

    Returns:
        List of dictionaries, each of which corresponds to a row
        of the specification DataFrame. An annotation comes before
        its sub-annotations, while its metadata have priority over theirs.
    """

    def to_key(spec: dict[Hashable, Any], /) -> tuple[Hashable, ...]:
        return key_of(spec[Consts.INDICES])

    # merge order: sub-annotations (in definition order), then their parent
    specs = sort(
        find(annotation, depth=depth, indices=(index,), owner=owner, type=type),
        Consts.INDICES,
    )

    if merge:
        return [merge_(specs, conflict)]
    else:
        # row order: parent, then its sub-annotations (in definition order)
        return sort(
            [merge_(group, conflict) for group in group_(specs, to_key)],
            to_key,
        )


def post(
    specs: list[dict[Hashable, Any]],
    /,
    default: Multiple[Any] = pd.NA,
    separator: str = "/",
) -> pd.DataFrame:
    """Create a specification DataFrame from given type specifications.

    Args:
        specs: List of type specifications (with indices) created by ``pre``.
            The indices are removed from them in-place.
        default: Default value for each column.
            See ``from_annotation`` for details.
        separator: Separator for concatenating root and sub-indices.

    Returns:
        Created specification DataFrame, whose columns are sorted by name.
    """

    def to_index(indices: tuple[Hashable, ...], /) -> str:
        return separator.join(map(str, key_of(indices)))

    index = list(map(to_index, pop(specs, Consts.INDICES)))

    return pd.DataFrame(
        data=fill(specs, default),
        index=index,
        dtype=object,
    ).sort_index(axis=1)


def key_of(indices: tuple[Hashable, ...], /) -> tuple[Hashable, ...]:
    """Return the part of given indices that identifies an annotation.

    Args:
        indices: Indices of a type specification (see ``Consts.INDICES``).

    Returns:
        Indices before the infinity.
    """
    return indices[: indices.index(float("inf"))]


def resolve(value: Any, owner: Any, /) -> Any:
    """Replace references in given value by the attributes of given object.

    Args:
        value: Value of a type specification.
        owner: Object that the references refer to.
            If it is ``None``, the references are left as they are.

    Returns:
        Attribute of the object if the value is a reference.
        If the value is a dictionary, list, or tuple that has references,
        a new one of the same type with the references replaced.
        Otherwise, the value as is.

    Raises:
        AttributeError: Raised if the object does not have the attribute.
    """
    if owner is None:
        return value

    if isinstance(value, Ref):
        return getattr(owner, value.name)

    # subclasses are not supported because they may not be created in the same way
    if type(value) in (dict, ReadonlyDict):
        new = {key: resolve(val, owner) for key, val in value.items()}
        changed = any(new[key] is not val for key, val in value.items())
        return type(value)(new) if changed else value

    if type(value) in (list, tuple):
        new = [resolve(val, owner) for val in value]
        changed = any(map(is_not, new, value))
        return type(value)(new) if changed else value

    return value
