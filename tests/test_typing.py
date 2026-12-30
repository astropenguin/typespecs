# standard library
import sys
from dataclasses import InitVar, dataclass, field, fields
from typing import Annotated, Any, ClassVar, Literal, TypedDict

# dependencies
import pytest
from pydantic import BaseModel, Field, ValidationError
from pydantic.dataclasses import dataclass as pydantic_dataclass
from typespecs.typing import (
    del_metadata,
    get_annotations,
    get_metadata,
    get_subannotations,
    has_metadata,
    is_basemodel,
    is_literal,
)


class OrdinaryClass:
    """Class that is neither a dataclass nor a Pydantic model."""

    a: Annotated[int, "OrdinaryClass"]


@dataclass
class StandardDataclass:
    """Standard dataclass with an annotation that is not a field."""

    a: Annotated[int, "StandardDataclass"]
    b: Annotated[int, "StandardDataclass"]
    c: ClassVar[Annotated[int, "StandardDataclass"]] = 0


@pydantic_dataclass
class PydanticDataclass:
    """Dataclass of Pydantic with an annotation that is not a field."""

    a: Annotated[int, "PydanticDataclass"]
    b: Annotated[int, "PydanticDataclass"]
    c: ClassVar[Annotated[int, "PydanticDataclass"]] = 0


class PydanticModel(BaseModel):
    """Pydantic model with an annotation that is not a field."""

    a: Annotated[int, "PydanticModel"]
    b: Annotated[int, "PydanticModel"]
    c: ClassVar[Annotated[int, "PydanticModel"]] = 0


def identity(cls: Any, /) -> Any:
    """Return given class as is (i.e., decorator that does nothing)."""
    return cls


def test_del_metadata() -> None:
    assert del_metadata(int) == int
    assert del_metadata(Annotated[int, 0]) == int
    assert del_metadata(Annotated[int, 0], recursive=True) == int
    assert del_metadata(list[Annotated[int, 0]]) == list[Annotated[int, 0]]
    assert del_metadata(list[Annotated[int, 0]], recursive=True) == list[int]


def test_get_annotations() -> None:
    assert get_annotations(int) == {}
    assert get_annotations(type("Test", (), {})()) == {}
    assert get_annotations(TypedDict("Test", {"_": int})) == {"_": int}


def test_get_annotations_with_plain_class() -> None:
    class Child(OrdinaryClass):
        b: Annotated[int, "Child"]

    assert get_annotations(Child) == {"b": Annotated[int, "Child"]}
    assert get_annotations(Child()) == {"b": Annotated[int, "Child"]}


@pytest.mark.parametrize(
    ("parent", "decorator"),
    [
        (StandardDataclass, dataclass),
        (StandardDataclass, pydantic_dataclass),
        (PydanticDataclass, dataclass),
        (PydanticDataclass, pydantic_dataclass),
        (PydanticModel, identity),
    ],
)
def test_get_annotations_with_inheritance(parent: Any, decorator: Any) -> None:
    @decorator
    class Child(parent):
        b: Annotated[int, "Child"]
        d: Annotated[int, "Child"]

    expected = {
        "a": Annotated[int, parent.__name__],
        "b": Annotated[int, "Child"],
        "d": Annotated[int, "Child"],
    }
    assert get_annotations(Child) == expected
    assert get_annotations(Child(a=0, b=1, d=2)) == expected
    assert list(get_annotations(Child)) == list(expected)


@pytest.mark.parametrize(
    "parent", [StandardDataclass, PydanticDataclass, PydanticModel]
)
def test_get_annotations_without_new_field(parent: Any) -> None:
    class Child(parent):
        pass

    assert get_annotations(Child) == get_annotations(parent)


@pytest.mark.parametrize("decorator", [dataclass, pydantic_dataclass])
def test_get_annotations_with_multiple_dataclasses(decorator: Any) -> None:
    @decorator
    class Root:
        a: Annotated[int, "Root"]

    @decorator
    class Left(Root):
        pass

    @decorator
    class Right(Root):
        a: Annotated[int, "Right"]

    @decorator
    class Child(OrdinaryClass, Left, Right):
        b: Annotated[int, "Child"]

    expected = {f.name: f.type for f in fields(Child)}
    assert get_annotations(Child) == expected
    assert get_annotations(Child)["a"] == Annotated[int, "Root"]


def test_get_annotations_with_init_options() -> None:
    @dataclass
    class Child:
        a: InitVar[Annotated[int, "Child"]]
        b: Annotated[int, "Child"] = field(init=False)

        def __post_init__(self, a: int) -> None:
            self.b = a

    @pydantic_dataclass
    class PydanticChild:
        a: InitVar[Annotated[int, "Child"]]
        b: Annotated[int, "Child"] = field(init=False)

        def __post_init__(self, a: int) -> None:
            self.b = a

    # only fields that have data in the instance must be included
    assert get_annotations(Child(0)) == {"b": Annotated[int, "Child"]}
    assert get_annotations(PydanticChild(0)) == {"b": Annotated[int, "Child"]}


def test_get_annotations_with_multiple_models() -> None:
    class Root(BaseModel):
        a: Annotated[int, "Root", Field(ge=0)]

    class Left(Root):
        pass

    class Right(Root):
        a: Annotated[int, "Right", Field(ge=1)]

    class Child(OrdinaryClass, Left, Right):
        b: Annotated[int, "Child"]

    # metadata must come from the annotation used for the validation
    assert Child(a=0, b=0).a == 0
    assert get_metadata(get_annotations(Child)["a"], type=str) == ["Root"]

    with pytest.raises(ValidationError):
        Child(a=-1, b=0)


def test_get_metadata() -> None:
    assert get_metadata(int) == []
    assert get_metadata(Annotated[int, 0]) == [0]


def test_get_subannotations() -> None:
    assert get_subannotations(int) == []
    assert get_subannotations(Literal[0]) == []
    assert get_subannotations(str | int) == [str, int]
    assert get_subannotations(Annotated[str | int, 0]) == [str, int]


def test_has_metadata() -> None:
    assert has_metadata(Annotated[int, 0])
    assert not has_metadata(int)


def test_is_basemodel() -> None:
    assert is_basemodel(BaseModel)
    assert is_basemodel(PydanticModel)
    assert is_basemodel(PydanticModel(a=0, b=0))
    assert not is_basemodel(PydanticDataclass)
    assert not is_basemodel(StandardDataclass)
    assert not is_basemodel(OrdinaryClass)
    assert not is_basemodel(0)


def test_is_basemodel_without_pydantic(monkeypatch: pytest.MonkeyPatch) -> None:
    # None makes the import of the module fail
    monkeypatch.setitem(sys.modules, "pydantic", None)
    assert not is_basemodel(PydanticModel)
    assert not is_basemodel(StandardDataclass)


def test_is_literal() -> None:
    assert is_literal(Literal[0])
    assert not is_literal(int)
