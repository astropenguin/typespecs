# standard library
from dataclasses import dataclass
from typing import Annotated as Ann
from typing import Any

# dependencies
import pandas as pd
import typespecs as ts
from pandas.testing import assert_frame_equal
from pydantic import BaseModel
from pytest import raises
from readonlydict import ReadonlyDict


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


def test_from_annotated_with_ref() -> None:
    @dataclass
    class WeatherRef:
        temp: Ann[
            list[Ann[float, ts.Spec(dtype=ts.ref("dtype"))]],
            ts.Spec(units=ts.ref("units"), meta={"a": 0, "b": 0}),
            ts.Spec(meta=ts.ref("meta")),
        ]
        units: str = "K"
        dtype: Any = float
        meta: Any = None

    # references in the object, not in the class, are used
    obj = WeatherRef([20.0, 25.0], units="degC", meta={"a": 1})
    specs = ts.from_annotated(obj, conflict={"meta": "update"})
    assert specs.loc["temp", "data"] is obj.temp
    assert specs.loc["temp", "dtype"] is float
    assert specs.loc["temp", "meta"] == {"a": 1, "b": 0}
    assert specs.loc["temp", "units"] == "degC"

    specs = ts.from_annotated(obj, data=None, merge=False)
    assert specs.loc["temp/0", "dtype"] is float
    assert specs.loc["temp", "units"] == "degC"

    # defaults are used if the class itself is given
    specs = ts.from_annotated(WeatherRef)
    assert specs.loc["temp", "data"] is pd.NA
    assert specs.loc["temp", "units"] == "K"


def test_from_annotated_with_ref_in_basemodel() -> None:
    class WeatherRef(BaseModel):
        temp: Ann[list[float], ts.Spec(units=ts.ref("units"))]
        units: str = "K"

    specs = ts.from_annotated(WeatherRef(temp=[20.0], units="degC"))
    assert specs.loc["temp", "units"] == "degC"


def test_from_annotated_with_ref_in_containers() -> None:
    fixed = {"units": ["K"]}

    @dataclass
    class WeatherRef:
        temp: Ann[
            Any,
            ts.Spec(
                fixed=fixed,
                dict={"units": ts.ref("units")},
                nested=ReadonlyDict(units=("K", [ts.ref("units")])),
            ),
        ]
        units: str = "K"

    # references in the data are not replaced
    data = {"units": ts.ref("units")}
    specs = ts.from_annotated(WeatherRef(data, units="degC"))
    assert specs.loc["temp", "data"] is data
    assert data == {"units": ts.ref("units")}

    assert specs.loc["temp", "fixed"] is fixed
    assert specs.loc["temp", "dict"] == {"units": "degC"}
    assert specs.loc["temp", "nested"] == ReadonlyDict(units=("K", ["degC"]))
    assert isinstance(specs.loc["temp", "nested"], ReadonlyDict)


def test_from_annotated_with_ref_to_missing_attribute() -> None:
    @dataclass
    class WeatherRef:
        temp: Ann[list[float], ts.Spec(units=ts.ref("unit"))]
        units: str = "K"

    with raises(AttributeError, match="unit"):
        ts.from_annotated(WeatherRef([20.0]))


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


def test_from_annotation_with_ref() -> None:
    specs = ts.from_annotation(Ann[float, ts.Spec(units=ts.ref("units"))])
    assert specs.loc["root", "units"] == ts.ref("units")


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
