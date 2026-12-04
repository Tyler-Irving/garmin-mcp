"""Build Garmin pool-swim workout JSON from the structured input models.

Same approach as ``running_builder``: hand-build the payload that
``upload_workout(dict)`` POSTs to ``/workout-service/workout``. The swim
specifics were checked against Garmin Connect by uploading a workout and
reading it back:

* sport type 4 (``swimming``); the pool is stored on the workout as
  ``poolLength`` (in the pool unit) + ``poolLengthUnit``.
* a distance step stores ``endConditionValue`` in the **pool's unit**, tagged
  with ``preferredEndConditionUnit`` (100 yd is stored as 100, not 91.44).
  Unlike running, which stores metres. This was confirmed from the FIT file
  Garmin sends to the watch (``download_workout``): a stored 200 in a yard
  pool becomes 18288 cm = 200 yd, while 182.88 became 167 m (182⅔ yd).
* each swim step carries a ``strokeType`` and optionally an ``equipmentType``;
  ids come from ``/workout-service/workout/types``.
* a rest step with no time ends on the lap button (condition id 1).
* targets: a custom heart-rate range (``heart.rate.zone`` with bpm values and
  no zone number, as Garmin stores a range set by hand) or an effort
  instruction (``swim.instruction``, value = instruction id).
"""

from __future__ import annotations

from typing import Any

from .models import SwimmingRepeatInput, SwimmingStepInput, SwimmingWorkoutInput
from .running_builder import (
    _END_DISTANCE,
    _END_ITER,
    _END_TIME,
    _STEP_REPEAT,
    _STEP_TYPES,
    _TARGET_NONE,
    _Counter,
    _fmt_seconds,
)

_SPORT_SWIMMING = {"sportTypeId": 4, "sportTypeKey": "swimming", "displayOrder": 3}

_END_LAP_BUTTON = {
    "conditionTypeId": 1,
    "conditionTypeKey": "lap.button",
    "displayOrder": 1,
    "displayable": True,
}

_TARGET_HR = {
    "workoutTargetTypeId": 4,
    "workoutTargetTypeKey": "heart.rate.zone",
    "displayOrder": 4,
}
_TARGET_INSTRUCTION = {
    "workoutTargetTypeId": 18,
    "workoutTargetTypeKey": "swim.instruction",
    "displayOrder": 18,
}

# unit key -> (Garmin unit dict, metres per unit, short label)
_POOL_UNITS: dict[str, tuple[dict[str, Any], float, str]] = {
    "meter": ({"unitId": 1, "unitKey": "meter", "factor": 100.0}, 1.0, "m"),
    "yard": ({"unitId": 230, "unitKey": "yard", "factor": 91.44}, 0.9144, "yd"),
}
_UNIT_ALIASES = {
    "m": "meter",
    "meter": "meter",
    "meters": "meter",
    "metre": "meter",
    "metres": "meter",
    "yd": "yard",
    "yard": "yard",
    "yards": "yard",
}

# From /workout-service/workout/types (workoutStrokeTypes).
_STROKES = {
    "any_stroke": 1,
    "backstroke": 2,
    "breaststroke": 3,
    "drill": 4,
    "fly": 5,
    "free": 6,
    "individual_medley": 7,
    "mixed": 8,
}
_STROKE_ALIASES = {
    "freestyle": "free",
    "back": "backstroke",
    "breast": "breaststroke",
    "butterfly": "fly",
    "im": "individual_medley",
    "any": "any_stroke",
}

# workoutEquipmentTypes
_EQUIPMENT = {"fins": 1, "kickboard": 2, "paddles": 3, "pull_buoy": 4, "snorkel": 5}

# workoutSwimInstructionTypes
_EFFORTS = {
    "recovery": 1,
    "very_easy": 2,
    "easy": 3,
    "moderate": 4,
    "hard": 5,
    "very_hard": 6,
    "all_out": 7,
    "fast": 8,
    "ascend": 9,
    "descend": 10,
}


def _key(value: str) -> str:
    return value.strip().lower().replace(" ", "_").replace("-", "_")


def pool_unit_key(unit: str) -> str:
    """Normalise a pool unit ('m', 'yd', 'yards', ...) to 'meter' or 'yard'."""
    key = _UNIT_ALIASES.get(_key(unit))
    if key is None:
        raise ValueError(f"Unknown pool_unit {unit!r}: use 'meter' or 'yard'.")
    return key


def _stroke(step: SwimmingStepInput) -> dict[str, Any]:
    key = _key(step.stroke)
    key = _STROKE_ALIASES.get(key, key)
    if key not in _STROKES:
        raise ValueError(
            f"Unknown stroke {step.stroke!r}. Valid strokes: {', '.join(sorted(_STROKES))}."
        )
    sid = _STROKES[key]
    return {"strokeTypeId": sid, "strokeTypeKey": key, "displayOrder": sid}


def _equipment(step: SwimmingStepInput) -> dict[str, Any] | None:
    if step.equipment is None:
        return None
    key = _key(step.equipment)
    if key not in _EQUIPMENT:
        raise ValueError(
            f"Unknown equipment {step.equipment!r}. Valid: {', '.join(sorted(_EQUIPMENT))}."
        )
    eid = _EQUIPMENT[key]
    return {"equipmentTypeId": eid, "equipmentTypeKey": key, "displayOrder": eid}


def _hr_bounds(step: SwimmingStepInput) -> tuple[int, int] | None:
    if step.hr_min_bpm is None and step.hr_max_bpm is None:
        return None
    if step.hr_min_bpm is None or step.hr_max_bpm is None:
        raise ValueError(f"Step '{step.type}': provide both hr_min_bpm and hr_max_bpm, or neither.")
    if not 40 <= step.hr_min_bpm < step.hr_max_bpm <= 230:
        raise ValueError(
            f"Step '{step.type}': HR range must satisfy 40 <= hr_min_bpm < hr_max_bpm <= 230."
        )
    return step.hr_min_bpm, step.hr_max_bpm


def _effort_id(step: SwimmingStepInput) -> int | None:
    if step.effort is None:
        return None
    key = _key(step.effort)
    if key not in _EFFORTS:
        raise ValueError(f"Unknown effort {step.effort!r}. Valid: {', '.join(sorted(_EFFORTS))}.")
    return _EFFORTS[key]


def _is_rest(step: SwimmingStepInput) -> bool:
    return _key(step.type) == "rest"


def _executable_step(step: SwimmingStepInput, order: int, unit: str) -> dict[str, Any]:
    type_key = _key(step.type)
    step_type = _STEP_TYPES.get(type_key)
    if step_type is None:
        raise ValueError(
            f"Unknown step type {step.type!r}. Valid types: {', '.join(sorted(_STEP_TYPES))}."
        )
    if step.distance is not None and step.duration_seconds is not None:
        raise ValueError(
            f"Step '{step.type}': specify either distance or duration_seconds, not both."
        )
    if step.distance is not None and step.distance <= 0:
        raise ValueError(f"Step '{step.type}': distance must be positive.")
    if step.duration_seconds is not None and step.duration_seconds <= 0:
        raise ValueError(f"Step '{step.type}': duration_seconds must be positive.")

    unit_dict = _POOL_UNITS[unit][0]
    out: dict[str, Any] = {"type": "ExecutableStepDTO", "stepOrder": order, "stepType": step_type}
    if step.distance is not None:
        out["endCondition"] = _END_DISTANCE
        out["endConditionValue"] = float(step.distance)  # pool unit, not metres
        out["preferredEndConditionUnit"] = unit_dict
    elif step.duration_seconds is not None:
        out["endCondition"] = _END_TIME
        out["endConditionValue"] = float(step.duration_seconds)
    elif _is_rest(step):
        out["endCondition"] = _END_LAP_BUTTON
    else:
        raise ValueError(
            f"Step '{step.type}': specify distance or duration_seconds "
            "(only a 'rest' step may end on the lap button)."
        )

    hr = _hr_bounds(step)
    effort = _effort_id(step)
    if hr is not None and effort is not None:
        raise ValueError(f"Step '{step.type}': use an HR target or an effort, not both.")
    out["targetType"] = _TARGET_NONE
    if hr is not None:
        out["targetType"] = _TARGET_HR
        out["targetValueOne"] = float(hr[0])
        out["targetValueTwo"] = float(hr[1])
    elif effort is not None:
        out["targetType"] = _TARGET_INSTRUCTION
        out["targetValueOne"] = float(effort)

    if not _is_rest(step):
        out["strokeType"] = _stroke(step)
        equipment = _equipment(step)
        if equipment is not None:
            out["equipmentType"] = equipment
    if step.note:
        out["description"] = step.note
    return out


def build_swimming_workout(workout: SwimmingWorkoutInput) -> dict[str, Any]:
    """Build the full ``upload_workout`` payload; raises ValueError on bad input."""
    if not workout.steps:
        raise ValueError("workout has no steps")
    unit = pool_unit_key(workout.pool_unit)

    counter = _Counter()
    steps: list[dict[str, Any]] = []
    for item in workout.steps:
        if isinstance(item, SwimmingRepeatInput):
            if not item.steps:
                raise ValueError("a repeat group needs at least 1 step")
            group_order = counter.next()
            children = [_executable_step(s, counter.next(), unit) for s in item.steps]
            steps.append(
                {
                    "type": "RepeatGroupDTO",
                    "stepOrder": group_order,
                    "stepType": _STEP_REPEAT,
                    "numberOfIterations": item.iterations,
                    "endCondition": _END_ITER,
                    "endConditionValue": float(item.iterations),
                    "smartRepeat": False,
                    "skipLastRestStep": item.skip_last_rest,
                    "workoutSteps": children,
                }
            )
        else:
            steps.append(_executable_step(item, counter.next(), unit))

    unit_dict = _POOL_UNITS[unit][0]
    payload: dict[str, Any] = {
        "workoutName": workout.name,
        "sportType": _SPORT_SWIMMING,
        "poolLength": float(workout.pool_length),
        "poolLengthUnit": unit_dict,
        "estimatedDurationInSecs": 0,
        "workoutSegments": [
            {
                "segmentOrder": 1,
                "sportType": _SPORT_SWIMMING,
                "poolLength": float(workout.pool_length),
                "poolLengthUnit": unit_dict,
                "workoutSteps": steps,
            }
        ],
    }
    if workout.description:
        payload["description"] = workout.description
    return payload


def _iter_items(workout: SwimmingWorkoutInput) -> list[tuple[SwimmingStepInput, int]]:
    """(step, how many times it is swum) for every step."""
    flat: list[tuple[SwimmingStepInput, int]] = []
    for item in workout.steps:
        if isinstance(item, SwimmingRepeatInput):
            flat.extend((s, item.iterations) for s in item.steps)
        else:
            flat.append((item, 1))
    return flat


def total_distance(workout: SwimmingWorkoutInput) -> float:
    """Total swim distance in the pool unit."""
    return sum((s.distance or 0) * n for s, n in _iter_items(workout))


def swim_warnings(workout: SwimmingWorkoutInput) -> list[str]:
    """Non-fatal sanity warnings for the preview."""
    warnings: list[str] = []
    unit = pool_unit_key(workout.pool_unit)
    label = _POOL_UNITS[unit][2]
    for step, _ in _iter_items(workout):
        if step.distance is not None:
            lengths = step.distance / workout.pool_length
            if abs(lengths - round(lengths)) > 1e-6:
                warnings.append(
                    f"{step.distance:g} {label} on a '{step.type}' step is not a whole number "
                    f"of {workout.pool_length:g} {label} lengths; the watch counts lengths."
                )
        if _is_rest(step) and step.distance is not None:
            warnings.append("A 'rest' step has a distance; did you mean a 'recovery' swim?")
    total = total_distance(workout)
    if total * _POOL_UNITS[unit][1] > 10000:
        warnings.append(f"Total distance {total:g} {label} is over 10 km — check for a typo.")
    return warnings


def _fmt_step(step: SwimmingStepInput, label: str, pool_length: float) -> str:
    text = _key(step.type)
    if step.distance is not None:
        text += f" {step.distance:g} {label}"
        lengths = step.distance / pool_length
        if abs(lengths - round(lengths)) < 1e-6:
            n = round(lengths)
            text += f" ({n} length{'s' if n != 1 else ''})"
    elif step.duration_seconds is not None:
        text += f" {_fmt_seconds(step.duration_seconds)}"
    elif _is_rest(step):
        text += " (until lap button)"
    if not _is_rest(step):
        stroke = _key(step.stroke)
        text += f" {_STROKE_ALIASES.get(stroke, stroke)}"
        if step.equipment:
            text += f" with {_key(step.equipment)}"
    if step.hr_min_bpm is not None and step.hr_max_bpm is not None:
        text += f" @ HR {step.hr_min_bpm}-{step.hr_max_bpm} bpm"
    elif step.effort:
        text += f" @ {_key(step.effort)}"
    return text


def summarize(workout: SwimmingWorkoutInput) -> str:
    """Human-readable step-by-step summary for the preview."""
    unit = pool_unit_key(workout.pool_unit)
    label = _POOL_UNITS[unit][2]
    lines = [f"Pool: {workout.pool_length:g} {label}"]
    for i, item in enumerate(workout.steps, start=1):
        if isinstance(item, SwimmingRepeatInput):
            inner = " + ".join(_fmt_step(s, label, workout.pool_length) for s in item.steps)
            skip = " (skip last rest)" if item.skip_last_rest else ""
            lines.append(f"{i}. {item.iterations}x [{inner}]{skip}")
        else:
            lines.append(f"{i}. {_fmt_step(item, label, workout.pool_length)}")
    total = total_distance(workout)
    lengths = total / workout.pool_length
    suffix = f" ({round(lengths)} lengths)" if abs(lengths - round(lengths)) < 1e-6 else ""
    lines.append(f"Total: {total:g} {label}{suffix}")
    return "\n".join(lines)


__all__ = [
    "build_swimming_workout",
    "pool_unit_key",
    "summarize",
    "swim_warnings",
    "total_distance",
]
