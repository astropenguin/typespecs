# standard library
from dataclasses import dataclass
from typing import Annotated as Ann
from typing import Any, assert_type

# dependencies
import pandas as pd
import typespecs as ts
from pandas.testing import assert_frame_equal


@dataclass
class Weather:
    temp: Ann[
        list[Ann[float, ts.Spec(dtype=ts.ITSELF, meta={"a": 2, "b": 2, "c": 2})]],
        ts.Spec(name="Temperature", units="degC", meta={"a": 1, "b": 1}),
        ts.Spec(meta={"a": 0}),
    ]
    wind: Ann[
        list[Ann[float, ts.Spec(dtype=ts.ITSELF, meta={"a": 2, "b": 2, "c": 2})]],
        ts.Spec(name="Wind speed", units="m/s", meta={"a": 1, "b": 1}),
        ts.Spec(meta={"a": 0}),
    ]


ANNOTATION = Ann[
    list[Ann[int, ts.Spec(dtype=ts.ITSELF, meta={"a": 2, "b": 2, "c": 2})]],
    ts.Spec(category="data", meta={"a": 1, "b": 1}),
    ts.Spec(meta={"a": 0}),
]
ANNOTATIONS = {
    "temp": Ann[
        list[Ann[float, ts.Spec(dtype=ts.ITSELF, meta={"a": 2, "b": 2, "c": 2})]],
        ts.Spec(name="Temperature", units="degC", meta={"a": 1, "b": 1}),
        ts.Spec(meta={"a": 0}),
    ],
    "wind": Ann[
        list[Ann[float, ts.Spec(dtype=ts.ITSELF, meta={"a": 2, "b": 2, "c": 2})]],
        ts.Spec(name="Wind speed", units="m/s", meta={"a": 1, "b": 1}),
        ts.Spec(meta={"a": 0}),
    ],
}


def test_spec() -> None:
    for spec in (
        assert_type(ts.Spec(a=1, b=2), ts.Spec),
        assert_type(ts.Spec({"a": 1}, b=2), ts.Spec),
        assert_type(ts.Spec([("a", 1)], b=2), ts.Spec),
        assert_type(ts.Spec(a=1, b=2).copy(), ts.Spec),
        assert_type(ts.Spec(a=1) | {"b": 2}, ts.Spec),
        assert_type({"a": 1} | ts.Spec(b=2), ts.Spec),
        assert_type(ts.Spec(a=1) | ts.Spec(b=2), ts.Spec),
    ):
        assert isinstance(spec, ts.Spec)
        assert spec == {"a": 1, "b": 2}


def test_spec_with_fromkeys() -> None:
    spec = assert_type(ts.Spec.fromkeys(["a", "b"], 1), ts.Spec)
    assert isinstance(spec, ts.Spec)
    assert spec == {"a": 1, "b": 1}


def test_from_annotated() -> None:
    obj = Weather(temp=[20.0, 25.0], wind=[3.0, 5.0])
    specs = pd.DataFrame(
        data={
            "data": [[20.0, 25.0], pd.NA, [3.0, 5.0], pd.NA],
            "dtype": [pd.NA, float, pd.NA, float],
            "meta": [
                {"a": 0},
                {"a": 2, "b": 2, "c": 2},
                {"a": 0},
                {"a": 2, "b": 2, "c": 2},
            ],
            "name": ["Temperature", pd.NA, "Wind speed", pd.NA],
            "type": [list[float], float, list[float], float],
            "units": ["degC", pd.NA, "m/s", pd.NA],
        },
        index=["temp", "temp/0", "wind", "wind/0"],
        dtype=object,
    )

    assert_frame_equal(
        ts.from_annotated(
            obj,
            conflict="override",
            default=pd.NA,
            merge=False,
        ),
        specs,
        check_exact=True,
    )


def test_from_annotated_with_equal_data() -> None:
    @dataclass
    class Data:
        value: Ann[Any, ts.Spec(name="Value")]

    for value in (1, 1.0, True, (1, 2), (1.0, 2.0)):
        assert ts.from_annotated(Data(value)).data["value"] is value


def test_from_annotated_with_equal_specs() -> None:
    for value in (1, 1.0, True, (1, 2), (1.0, 2.0)):

        @dataclass
        class Data:
            a: Ann[Any, ts.Spec(value=value)]
            b: Ann[int, ts.Spec(value=value)] | None
            c: list[Ann[int, ts.Spec(value=value)]]
            d: list[Ann[int, ts.Spec(value=value)]] | None

        specs = ts.from_annotated(Data(0, 0, [0], [0]))
        assert all(spec is value for spec in specs["value"])


def test_from_annotated_with_inheritance() -> None:
    @dataclass
    class Child(Weather):
        loc: Ann[str, ts.Spec(name="Location")]

    specs = ts.from_annotated(Child([20.0], [5.0], "Tokyo"))
    assert list(specs.index) == ["temp", "wind", "loc"]
    assert list(specs["data"]) == [[20.0], [5.0], "Tokyo"]
    assert list(specs["name"]) == ["Temperature", "Wind speed", "Location"]


def test_from_annotated_with_default() -> None:
    obj = Weather(temp=[20.0, 25.0], wind=[3.0, 5.0])
    specs = pd.DataFrame(
        data={
            "data": [[20.0, 25.0], None, [3.0, 5.0], None],
            "dtype": [None, float, None, float],
            "meta": [
                {"a": 0},
                {"a": 2, "b": 2, "c": 2},
                {"a": 0},
                {"a": 2, "b": 2, "c": 2},
            ],
            "name": ["Temperature", None, "Wind speed", None],
            "type": [list[float], float, list[float], float],
            "units": ["degC", None, "m/s", None],
        },
        index=["temp", "temp/0", "wind", "wind/0"],
        dtype=object,
    )

    assert_frame_equal(
        ts.from_annotated(
            obj,
            conflict="override",
            default=None,
            merge=False,
        ),
        specs,
        check_exact=True,
    )


def test_from_annotated_with_merge() -> None:
    obj = Weather(temp=[20.0, 25.0], wind=[3.0, 5.0])
    specs = pd.DataFrame(
        data={
            "data": [[20.0, 25.0], [3.0, 5.0]],
            "dtype": [float, float],
            "meta": [{"a": 0}, {"a": 0}],
            "name": ["Temperature", "Wind speed"],
            "type": [list[float], list[float]],
            "units": ["degC", "m/s"],
        },
        index=["temp", "wind"],
        dtype=object,
    )

    assert_frame_equal(
        ts.from_annotated(
            obj,
            conflict="override",
            default=pd.NA,
            merge=True,
        ),
        specs,
        check_exact=True,
    )


def test_from_annotated_with_conflict() -> None:
    obj = Weather(temp=[20.0, 25.0], wind=[3.0, 5.0])
    specs = pd.DataFrame(
        data={
            "data": [[20.0, 25.0], [3.0, 5.0]],
            "dtype": [float, float],
            "meta": [{"a": 0, "b": 1, "c": 2}, {"a": 0, "b": 1, "c": 2}],
            "name": ["Temperature", "Wind speed"],
            "type": [list[float], list[float]],
            "units": ["degC", "m/s"],
        },
        index=["temp", "wind"],
        dtype=object,
    )

    assert_frame_equal(
        ts.from_annotated(
            obj,
            conflict={"meta": "update"},
            default=pd.NA,
            merge=True,
        ),
        specs,
        check_exact=True,
    )


def test_from_annotation() -> None:
    specs = pd.DataFrame(
        data={
            "category": ["data", pd.NA],
            "dtype": [pd.NA, int],
            "meta": [{"a": 0}, {"a": 2, "b": 2, "c": 2}],
            "type": [list[int], int],
        },
        index=["root", "root/0"],
        dtype=object,
    )

    assert_frame_equal(
        ts.from_annotation(
            ANNOTATION,
            conflict="override",
            default=pd.NA,
            merge=False,
        ),
        specs,
        check_exact=True,
    )


def test_from_annotation_with_default() -> None:
    specs = pd.DataFrame(
        data={
            "category": ["data", None],
            "dtype": [None, int],
            "meta": [{"a": 0}, {"a": 2, "b": 2, "c": 2}],
            "type": [list[int], int],
        },
        index=["root", "root/0"],
        dtype=object,
    )

    assert_frame_equal(
        ts.from_annotation(
            ANNOTATION,
            conflict="override",
            default=None,
            merge=False,
        ),
        specs,
        check_exact=True,
    )


def test_from_annotation_with_merge() -> None:
    specs = pd.DataFrame(
        data={
            "category": ["data"],
            "dtype": [int],
            "meta": [{"a": 0}],
            "type": [list[int]],
        },
        index=["root"],
        dtype=object,
    )

    assert_frame_equal(
        ts.from_annotation(
            ANNOTATION,
            conflict="override",
            default=pd.NA,
            merge=True,
        ),
        specs,
        check_exact=True,
    )


def test_from_annotation_with_conflict() -> None:
    specs = pd.DataFrame(
        data={
            "category": ["data"],
            "dtype": [int],
            "meta": [{"a": 0, "b": 1, "c": 2}],
            "type": [list[int]],
        },
        index=["root"],
        dtype=object,
    )

    assert_frame_equal(
        ts.from_annotation(
            ANNOTATION,
            conflict={"meta": "update"},
            default=pd.NA,
            merge=True,
        ),
        specs,
        check_exact=True,
    )


def test_from_annotations() -> None:
    specs = pd.DataFrame(
        data={
            "dtype": [pd.NA, float, pd.NA, float],
            "meta": [
                {"a": 0},
                {"a": 2, "b": 2, "c": 2},
                {"a": 0},
                {"a": 2, "b": 2, "c": 2},
            ],
            "name": ["Temperature", pd.NA, "Wind speed", pd.NA],
            "type": [list[float], float, list[float], float],
            "units": ["degC", pd.NA, "m/s", pd.NA],
        },
        index=["temp", "temp/0", "wind", "wind/0"],
        dtype=object,
    )

    assert_frame_equal(
        ts.from_annotations(
            ANNOTATIONS,
            conflict="override",
            default=pd.NA,
            merge=False,
        ),
        specs,
        check_exact=True,
    )


def test_from_annotations_with_default() -> None:
    specs = pd.DataFrame(
        data={
            "dtype": [None, float, None, float],
            "meta": [
                {"a": 0},
                {"a": 2, "b": 2, "c": 2},
                {"a": 0},
                {"a": 2, "b": 2, "c": 2},
            ],
            "name": ["Temperature", None, "Wind speed", None],
            "type": [list[float], float, list[float], float],
            "units": ["degC", None, "m/s", None],
        },
        index=["temp", "temp/0", "wind", "wind/0"],
        dtype=object,
    )

    assert_frame_equal(
        ts.from_annotations(
            ANNOTATIONS,
            conflict="override",
            default=None,
            merge=False,
        ),
        specs,
        check_exact=True,
    )


def test_from_annotations_with_merge() -> None:
    specs = pd.DataFrame(
        data={
            "dtype": [float, float],
            "meta": [{"a": 0}, {"a": 0}],
            "name": ["Temperature", "Wind speed"],
            "type": [list[float], list[float]],
            "units": ["degC", "m/s"],
        },
        index=["temp", "wind"],
        dtype=object,
    )

    assert_frame_equal(
        ts.from_annotations(
            ANNOTATIONS,
            conflict="override",
            default=pd.NA,
            merge=True,
        ),
        specs,
        check_exact=True,
    )


def test_from_annotations_with_conflict() -> None:
    specs = pd.DataFrame(
        data={
            "dtype": [float, float],
            "meta": [{"a": 0, "b": 1, "c": 2}, {"a": 0, "b": 1, "c": 2}],
            "name": ["Temperature", "Wind speed"],
            "type": [list[float], list[float]],
            "units": ["degC", "m/s"],
        },
        index=["temp", "wind"],
        dtype=object,
    )

    assert_frame_equal(
        ts.from_annotations(
            ANNOTATIONS,
            conflict={"meta": "update"},
            default=pd.NA,
            merge=True,
        ),
        specs,
        check_exact=True,
    )


def test_from_annotations_with_order() -> None:
    annotations = {
        "a": dict[str, int],
        "c": dict[str, list[int]],
        "b": dict[str, int],
    }

    # rows: definition order, and a parent before its sub-annotations
    specs = ts.from_annotations(annotations, merge=False)
    assert list(specs.index) == [
        *("a", "a/0", "a/1"),
        *("c", "c/0", "c/1", "c/1/0"),
        *("b", "b/0", "b/1"),
    ]

    specs = ts.from_annotations(annotations, merge=True)
    assert list(specs.index) == ["a", "c", "b"]


def test_from_annotations_with_priority() -> None:
    first = Ann[str, ts.Spec(x="first", y="first", z="first")]
    second = Ann[int, ts.Spec(x="second", y="second")]
    parent = Ann[dict[first, second], ts.Spec(x="parent")]

    # merge: first sub-annotation < second sub-annotation < parent
    specs = ts.from_annotations({"a": parent}, merge=True)
    assert specs.loc["a", "x"] == "parent"
    assert specs.loc["a", "y"] == "second"
    assert specs.loc["a", "z"] == "first"


def test_from_annotations_without_type() -> None:
    for merge in (True, False):
        specs = ts.from_annotations(ANNOTATIONS, merge=merge, type=None)
        assert "type" not in specs.columns
