"""Utilities to inspect annotations and their metadata."""

__all__ = [
    "del_metadata",
    "get_annotation",
    "get_annotations",
    "get_metadata",
    "get_subannotations",
    "has_metadata",
    "is_basemodel",
    "is_literal",
]

# standard library
from dataclasses import fields, is_dataclass
from typing import (
    Annotated,
    Any,
    Literal,
    TypeVar,
    _strip_annotations,  # type: ignore
    get_args,
    get_origin,
    overload,
)
from warnings import warn

# dependencies
from typing_extensions import get_annotations as _get_annotations

# type hints
TAny = TypeVar("TAny")


def del_metadata(annotation: Any, /, *, recursive: bool = False) -> Any:
    """Return metadata-stripped annotation.

    Args:
        annotation: Annotation to strip metadata from.
        recursive: Whether to recursively strip metadata of sub-annotations.

    Returns:
        Metadata-stripped annotation.
    """
    if recursive:
        return _strip_annotations(annotation)  # pyright: ignore
    elif has_metadata(annotation):
        return get_args(annotation)[0]
    else:
        return annotation


def get_annotation(annotation: Any, /, *, recursive: bool = False) -> Any:
    """Return metadata-stripped annotation.

    Args:
        annotation: Annotation to strip metadata from.
        recursive: Whether to recursively strip metadata of sub-annotations.

    Returns:
        Metadata-stripped annotation.

    Note:
        This function will be deprecated in the next major version.
        Use ``del_metadata`` instead.
    """
    warn(
        "This function will be deprecated in the next major version."
        "Use ``del_metadata(annotation, recursive=recursive)`` instead.",
        DeprecationWarning,
    )
    return del_metadata(annotation, recursive=recursive)


def get_annotations(cls_or_obj: Any, /) -> dict[str, Any]:
    """Return annotations of given class or object.

    If it is a class instance, this function tries to retrieve
    the annotations from its class rather than the instance itself.

    Args:
        cls_or_obj: Class or object to inspect.

    Returns:
        Dictionary of annotations of the class or object.
        For a Pydantic model or dataclass, it has the annotations of the fields,
        including the inherited ones. Annotations that are not fields
        (e.g., ``ClassVar``) are not included.
        For others, it has the annotations defined in the class itself,
        and the inherited ones are not included.

    Note:
        Pydantic models and dataclasses are handled separately because each has
        its own rule to collect fields from the parent classes. If the annotations
        were collected by another rule, those of a different parent class could be
        chosen in multiple inheritance. Following their rules ensures that
        the metadata come from the same annotations as those used for the fields
        (e.g., for the validation by Pydantic).
    """
    cls = cls_or_obj if isinstance(cls_or_obj, type) else type(cls_or_obj)

    if is_basemodel(cls):
        pydantic_fields: dict[str, Any] = vars(cls)["__pydantic_fields__"]
        return {name: f.rebuild_annotation() for name, f in pydantic_fields.items()}

    if is_dataclass(cls):
        return {f.name: f.type for f in fields(cls)}

    return _get_annotations(cls)


@overload
def get_metadata(annotation: Any, /, *, type: None = None) -> list[Any]: ...
@overload
def get_metadata(annotation: Any, /, *, type: type[TAny]) -> list[TAny]: ...
def get_metadata(annotation: Any, /, *, type: Any = None) -> Any:
    """Return metadata of given annotation.

    Args:
        annotation: Annotation to inspect.
        type: Type of metadata to filter. If specified,
            only metadata of the given type will be returned.
            Otherwise, all metadata will be returned.

    Returns:
        List of metadata of the annotation.
    """
    metadata = get_args(annotation)[1:] if has_metadata(annotation) else ()

    if type is None:
        return list(metadata)
    else:
        return [item for item in metadata if isinstance(item, type)]


def get_subannotations(annotation: Any, /) -> list[Any]:
    """Return sub-annotations of given annotation.

    Args:
        annotation: Annotation to inspect.

    Returns:
        List of sub-annotations of the annotation.
    """
    if is_literal(annotation := del_metadata(annotation)):
        return []
    else:
        return list(get_args(annotation))


def has_metadata(annotation: Any, /) -> bool:
    """Check if given annotation has metadata.

    Args:
        annotation: Annotation to inspect.

    Returns:
        ``True`` if the annotation has metadata. ``False`` otherwise.
    """
    return get_origin(annotation) is Annotated


def is_basemodel(cls_or_obj: Any, /) -> bool:
    """Check if given class or object is a Pydantic model.

    Dataclasses of Pydantic are also regarded as Pydantic models.
    Pydantic is not imported, so this function works without it.

    Args:
        cls_or_obj: Class or object to inspect.

    Returns:
        ``True`` if the class (or that of the object) itself has the fields
        collected by Pydantic (2.10 or later). ``False`` otherwise, including
        a standard dataclass that inherits a dataclass of Pydantic,
        because Pydantic does not validate it.
    """
    cls = cls_or_obj if isinstance(cls_or_obj, type) else type(cls_or_obj)
    return "__pydantic_fields__" in vars(cls)


def is_literal(annotation: Any, /) -> bool:
    """Check if given annotation is a literal type.

    Args:
        annotation: Annotation to inspect.

    Returns:
        ``True`` if the annotation is a literal type. ``False`` otherwise.
    """
    return get_origin(annotation) is Literal
