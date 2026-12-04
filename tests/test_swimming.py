"""Tests for the pool swim workout builder and MCP tools (preview / create).

Payload conventions were checked against Garmin Connect by uploading a swim
workout and reading it back: sport type 4, pool length + unit on the workout,
distance end values in the pool unit with ``preferredEndConditionUnit`` (checked
in the FIT file Garmin sends to the watch), stroke and
equipment ids from /workout-service/workout/types, lap-button rests, custom HR
range targets and swim.instruction effort targets.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from garmin_mcp import server
from garmin_mcp.models import SwimmingRepeatInput, SwimmingStepInput, SwimmingWorkoutInput
from garmin_mcp.swimming_builder import (
    build_swimming_workout,
    pool_unit_key,
    summarize,
    swim_warnings,
    total_distance,
)


def _yard_workout() -> SwimmingWorkoutInput:
    return SwimmingWorkoutInput(
        name="8 x 100",
        pool_length=25,
        pool_unit="yd",
        steps=[
            SwimmingStepInput(type="warmup", distance=300, equipment="pull_buoy", effort="easy"),
            SwimmingRepeatInput(
                iterations=8,
                skip_last_rest=True,
                steps=[
                    SwimmingStepInput(
                        type="interval", distance=100, hr_min_bpm=145, hr_max_bpm=155
                    ),
                    SwimmingStepInput(type="rest", duration_seconds=20),
                ],
            ),
            SwimmingStepInput(type="rest"),
            SwimmingStepInput(type="cooldown", distance=200, stroke="any_stroke"),
        ],
    )


def _steps(payload: dict[str, Any]) -> list[dict[str, Any]]:
    return payload["workoutSegments"][0]["workoutSteps"]


# --------------------------------------------------------------------------- #
# Builder
# --------------------------------------------------------------------------- #


def test_payload_sport_and_pool() -> None:
    payload = build_swimming_workout(_yard_workout())
    assert payload["sportType"]["sportTypeId"] == 4
    assert payload["sportType"]["sportTypeKey"] == "swimming"
    assert payload["poolLength"] == 25.0
    assert payload["poolLengthUnit"]["unitKey"] == "yard"
    assert payload["poolLengthUnit"]["unitId"] == 230
    assert payload["workoutSegments"][0]["sportType"]["sportTypeId"] == 4


def test_distance_stored_in_pool_unit_with_preferred_unit() -> None:
    # Garmin reads a swim step's value in the pool unit: 300 yd is 300, NOT
    # 274.32 m (that shows as 274 1/3 yd in Connect and on the watch).
    warmup = _steps(build_swimming_workout(_yard_workout()))[0]
    assert warmup["endCondition"]["conditionTypeKey"] == "distance"
    assert warmup["endConditionValue"] == 300.0
    assert warmup["preferredEndConditionUnit"]["unitKey"] == "yard"


def test_metre_pool_distances_unchanged() -> None:
    workout = SwimmingWorkoutInput(
        name="1500 m",
        pool_length=25,
        pool_unit="meter",
        steps=[SwimmingStepInput(type="active", distance=1500)],
    )
    step = _steps(build_swimming_workout(workout))[0]
    assert step["endConditionValue"] == 1500.0
    assert step["preferredEndConditionUnit"]["unitKey"] == "meter"


def test_stroke_defaults_to_free_and_equipment_is_set() -> None:
    warmup = _steps(build_swimming_workout(_yard_workout()))[0]
    assert warmup["strokeType"] == {"strokeTypeId": 6, "strokeTypeKey": "free", "displayOrder": 6}
    assert warmup["equipmentType"]["equipmentTypeKey"] == "pull_buoy"
    assert warmup["equipmentType"]["equipmentTypeId"] == 4


def test_freestyle_alias() -> None:
    workout = SwimmingWorkoutInput(
        name="x",
        pool_length=25,
        steps=[SwimmingStepInput(type="active", distance=100, stroke="Freestyle")],
    )
    assert _steps(build_swimming_workout(workout))[0]["strokeType"]["strokeTypeKey"] == "free"


def test_effort_target() -> None:
    warmup = _steps(build_swimming_workout(_yard_workout()))[0]
    assert warmup["targetType"]["workoutTargetTypeKey"] == "swim.instruction"
    assert warmup["targetValueOne"] == 3.0  # easy


def test_hr_target_in_repeat_and_timed_rest() -> None:
    group = _steps(build_swimming_workout(_yard_workout()))[1]
    assert group["type"] == "RepeatGroupDTO"
    assert group["numberOfIterations"] == 8
    assert group["skipLastRestStep"] is True
    swim, rest = group["workoutSteps"]
    assert swim["targetType"]["workoutTargetTypeKey"] == "heart.rate.zone"
    assert (swim["targetValueOne"], swim["targetValueTwo"]) == (145.0, 155.0)
    assert "zoneNumber" not in swim
    assert rest["stepType"]["stepTypeKey"] == "rest"
    assert rest["endCondition"]["conditionTypeKey"] == "time"
    assert rest["endConditionValue"] == 20.0
    assert "strokeType" not in rest


def test_rest_without_duration_ends_on_lap_button() -> None:
    rest = _steps(build_swimming_workout(_yard_workout()))[2]
    assert rest["endCondition"]["conditionTypeId"] == 1
    assert rest["endCondition"]["conditionTypeKey"] == "lap.button"
    assert "endConditionValue" not in rest


def test_step_orders_unique_and_group_first() -> None:
    steps = _steps(build_swimming_workout(_yard_workout()))
    group = steps[1]
    assert group["stepOrder"] < min(s["stepOrder"] for s in group["workoutSteps"])
    orders: list[int] = []

    def walk(items: list[dict[str, Any]]) -> None:
        for s in items:
            orders.append(s["stepOrder"])
            if s.get("type") == "RepeatGroupDTO":
                walk(s["workoutSteps"])

    walk(steps)
    assert orders == sorted(orders)
    assert len(orders) == len(set(orders))


def test_total_distance_counts_repeats() -> None:
    assert total_distance(_yard_workout()) == 300 + 8 * 100 + 200


@pytest.mark.parametrize(
    ("step", "match"),
    [
        (SwimmingStepInput(type="active"), "specify distance or duration"),
        (SwimmingStepInput(type="active", distance=100, duration_seconds=60), "not both"),
        (SwimmingStepInput(type="sprint", distance=100), "Unknown step type"),
        (SwimmingStepInput(type="active", distance=100, stroke="doggy"), "Unknown stroke"),
        (SwimmingStepInput(type="active", distance=100, equipment="raft"), "Unknown equipment"),
        (SwimmingStepInput(type="active", distance=100, effort="meh"), "Unknown effort"),
        (SwimmingStepInput(type="active", distance=100, hr_min_bpm=140), "both hr_min_bpm"),
        (
            SwimmingStepInput(type="active", distance=100, hr_min_bpm=150, hr_max_bpm=140),
            "HR range",
        ),
        (
            SwimmingStepInput(
                type="active", distance=100, hr_min_bpm=130, hr_max_bpm=140, effort="easy"
            ),
            "not both",
        ),
        (SwimmingStepInput(type="active", distance=-50), "positive"),
    ],
)
def test_invalid_steps_rejected(step: SwimmingStepInput, match: str) -> None:
    workout = SwimmingWorkoutInput(name="x", pool_length=25, steps=[step])
    with pytest.raises(ValueError, match=match):
        build_swimming_workout(workout)


def test_unknown_pool_unit_rejected() -> None:
    with pytest.raises(ValueError, match="pool_unit"):
        pool_unit_key("furlong")


def test_partial_length_warns_but_builds() -> None:
    workout = SwimmingWorkoutInput(
        name="x",
        pool_length=25,
        pool_unit="yard",
        steps=[SwimmingStepInput(type="active", distance=110)],
    )
    build_swimming_workout(workout)  # no raise
    warnings = swim_warnings(workout)
    assert len(warnings) == 1
    assert "whole number" in warnings[0]


def test_summary_reads_like_a_swim_set() -> None:
    text = summarize(_yard_workout())
    assert text.splitlines()[0] == "Pool: 25 yd"
    assert "warmup 300 yd (12 lengths) free with pull_buoy @ easy" in text
    assert (
        "8x [interval 100 yd (4 lengths) free @ HR 145-155 bpm + rest 0:20] (skip last rest)"
        in text
    )
    assert "rest (until lap button)" in text
    assert text.splitlines()[-1] == "Total: 1300 yd (52 lengths)"


# --------------------------------------------------------------------------- #
# Tools
# --------------------------------------------------------------------------- #


class _FakeClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def call(self, method: str, *args: Any, **kwargs: Any) -> Any:
        self.calls.append((method, args))
        if method == "upload_workout":
            return {"workoutId": 888}
        raise AssertionError(f"unexpected method {method}")


@pytest.fixture()
def fake() -> Any:
    client = _FakeClient()
    server.set_garmin_client_for_testing(client)
    yield client
    server.set_garmin_client_for_testing(None)


def test_preview_is_offline_and_tokenised(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "JWT_SECRET", "testsecret")
    server.set_garmin_client_for_testing(None)
    prev = asyncio.run(server.preview_swimming_workout(_yard_workout()))
    assert prev.confirmation_token
    assert prev.total_distance == 1300
    assert prev.pool_unit == "yard"
    assert prev.warnings == []


def test_create_blocked_when_writes_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "WRITE_ENABLED", False)
    with pytest.raises(ValueError, match="Writes are disabled"):
        asyncio.run(server.create_swimming_workout(_yard_workout(), confirmation_token="x"))


def test_create_rejects_bad_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "WRITE_ENABLED", True)
    monkeypatch.setattr(server, "JWT_SECRET", "testsecret")
    with pytest.raises(ValueError, match="confirmation_token does not match"):
        asyncio.run(server.create_swimming_workout(_yard_workout(), confirmation_token="no"))


def test_token_differs_from_running_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "JWT_SECRET", "testsecret")
    payload = build_swimming_workout(_yard_workout())
    assert server._swimming_token(payload) != server._running_token(payload)


def test_create_happy_path(monkeypatch: pytest.MonkeyPatch, fake: _FakeClient) -> None:
    monkeypatch.setattr(server, "WRITE_ENABLED", True)
    monkeypatch.setattr(server, "JWT_SECRET", "testsecret")
    prev = asyncio.run(server.preview_swimming_workout(_yard_workout()))
    created = asyncio.run(
        server.create_swimming_workout(_yard_workout(), confirmation_token=prev.confirmation_token)
    )
    assert created.workout_id == "888"
    assert "schedule_workout" in created.status
    method, args = fake.calls[0]
    assert method == "upload_workout"
    assert args[0]["sportType"]["sportTypeKey"] == "swimming"


def test_confirm_true_rejected_over_http(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "WRITE_ENABLED", True)
    monkeypatch.setattr(server, "JWT_SECRET", "")
    monkeypatch.setattr(server, "_TRANSPORT", "http")
    with pytest.raises(ValueError, match="Cannot confirm"):
        asyncio.run(server.create_swimming_workout(_yard_workout(), confirm=True))
