# standard library
from dataclasses import InitVar, dataclass, field, fields
from sys import modules
from typing import Annotated, Any, ClassVar, Literal, TypedDict

# dependencies
from pydantic import BaseModel, Field, ValidationError
from pydantic.dataclasses import dataclass as pydantic_dataclass
from pytest import MonkeyPatch, mark, raises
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
    """Standard dataclass with annotations that are not fields (c and d)."""

    a: Annotated[int, "StandardDataclass"]
    b: Annotated[int, "StandardDataclass"]
    c: ClassVar[Annotated[int, "StandardDataclass"]] = 0
    d: InitVar[Annotated[int, "StandardDataclass"]]
    e: Annotated[int, "StandardDataclass"] = field(init=False)

    def __post_init__(self, d: int) -> None:
        self.e = d


@pydantic_dataclass
class PydanticDataclass:
    """Dataclass of Pydantic with annotations that are not fields (c and d)."""

    a: Annotated[int, "PydanticDataclass"]
    b: Annotated[int, "PydanticDataclass"]
    c: ClassVar[Annotated[int, "PydanticDataclass"]] = 0
    d: InitVar[Annotated[int, "PydanticDataclass"]]
    e: Annotated[int, "PydanticDataclass"] = field(init=False)

    def __post_init__(self, d: int) -> None:
        self.e = d


class PydanticModel(BaseModel):
    """Pydantic model with an annotation that is not a field (c)."""

    a: Annotated[int, "PydanticModel"]
    b: Annotated[int, "PydanticModel"]
    c: ClassVar[Annotated[int, "PydanticModel"]] = 0


def test_del_metadata() -> None:
    assert del_metadata(int) == int
    assert del_metadata(Annotated[int, 0]) == int
    assert del_metadata(Annotated[int, 0], recursive=True) == int
    assert del_metadata(list[Annotated[int, 0]]) == list[Annotated[int, 0]]
    assert del_metadata(list[Annotated[int, 0]], recursive=True) == list[int]


def test_get_annotations() -> None:
    class Child(OrdinaryClass):
        b: Annotated[int, "Child"]

    assert get_annotations(int) == {}
    assert get_annotations(type("Test", (), {})()) == {}
    assert get_annotations(TypedDict("Test", {"_": int})) == {"_": int}

    # inherited annotations must not be included
    assert get_annotations(Child) == {"b": Annotated[int, "Child"]}
    assert get_annotations(Child()) == {"b": Annotated[int, "Child"]}


@mark.parametrize("parent", [StandardDataclass, PydanticDataclass])
@mark.parametrize("decorator", [dataclass, pydantic_dataclass])
def test_get_annotations_with_dataclass(parent: Any, decorator: Any) -> None:
    @decorator
    class Child(parent):
        b: Annotated[int, "Child"]
        f: Annotated[int, "Child"]

    class Undecorated(parent):
        pass

    expected = {
        "a": Annotated[int, parent.__name__],
        "b": Annotated[int, "Child"],
        "e": Annotated[int, parent.__name__],
        "f": Annotated[int, "Child"],
    }
    assert get_annotations(Child) == expected
    assert get_annotations(Child(a=0, b=1, d=2, f=3)) == expected
    assert list(get_annotations(Child)) == list(expected)
    assert get_annotations(Undecorated) == get_annotations(parent)


def test_get_annotations_with_basemodel() -> None:
    class Child(PydanticModel):
        b: Annotated[int, "Child"]
        d: Annotated[int, "Child"]

    class Unchanged(PydanticModel):
        pass

    expected = {
        "a": Annotated[int, "PydanticModel"],
        "b": Annotated[int, "Child"],
        "d": Annotated[int, "Child"],
    }
    assert get_annotations(Child) == expected
    assert get_annotations(Child(a=0, b=1, d=2)) == expected
    assert list(get_annotations(Child)) == list(expected)
    assert get_annotations(Unchanged) == get_annotations(PydanticModel)


@mark.parametrize("decorator", [dataclass, pydantic_dataclass])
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

    # annotations must be the same as those used for the fields
    assert get_annotations(Child) == {f.name: f.type for f in fields(Child)}
    assert get_annotations(Child)["a"] == Annotated[int, "Root"]


def test_get_annotations_with_multiple_basemodels() -> None:
    class Root(BaseModel):
        a: Annotated[int, "Root", Field(ge=0)]

    class Left(Root):
        pass

    class Right(Root):
        a: Annotated[int, "Right", Field(ge=1)]

    class Child(OrdinaryClass, Left, Right):
        b: Annotated[int, "Child"]

    # annotations must be the same as those used for the validation
    assert Child(a=0, b=0).a == 0
    assert get_metadata(get_annotations(Child)["a"], type=str) == ["Root"]

    with raises(ValidationError):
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


def test_is_basemodel_without_pydantic(monkeypatch: MonkeyPatch) -> None:
    # None makes the import of the module fail
    monkeypatch.setitem(modules, "pydantic", None)
    assert not is_basemodel(PydanticModel)
    assert not is_basemodel(StandardDataclass)


def test_is_literal() -> None:
    assert is_literal(Literal[0])
    assert not is_literal(int)
