"""Pydantic response models for each tool.

Every tool returns one of these models. Fields are optional because Garmin
sometimes has partial data (e.g. no sleep recorded, no HRV reading taken).
Tools should return the model with whatever they could populate; absent data
is signalled by ``None`` rather than missing keys.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .strength_builder import normalize_weight_unit


class _StrictBase(BaseModel):
    model_config = ConfigDict(extra="ignore")


class SleepSummary(_StrictBase):
    """One night of sleep, summarised."""

    date: str = Field(description="Calendar date for the sleep period, YYYY-MM-DD.")
    sleep_score: int | None = Field(default=None, description="Garmin sleep score, 0 to 100.")
    sleep_quality: str | None = Field(
        default=None, description="Qualitative label such as GOOD or POOR."
    )
    total_sleep_seconds: int | None = None
    deep_sleep_seconds: int | None = None
    light_sleep_seconds: int | None = None
    rem_sleep_seconds: int | None = None
    awake_seconds: int | None = None
    avg_overnight_hrv_ms: float | None = Field(
        default=None, description="Average overnight HRV in milliseconds."
    )
    avg_respiration: float | None = None
    avg_spo2: float | None = None
    note: str | None = Field(
        default=None, description="Set when no sleep data was found for the date."
    )


class Activity(_StrictBase):
    activity_id: str
    name: str | None = None
    activity_type: str | None = None
    start_time: str | None = Field(default=None, description="Local start time as ISO-8601.")
    duration_seconds: float | None = None
    distance_meters: float | None = None
    avg_heart_rate: float | None = None
    max_heart_rate: float | None = None
    calories: float | None = None


class ActivityList(_StrictBase):
    activities: list[Activity]
    count: int


class ActivitySplit(_StrictBase):
    split_index: int | None = None
    distance_meters: float | None = None
    duration_seconds: float | None = None
    avg_heart_rate: float | None = None
    avg_speed_mps: float | None = None
    elevation_gain_meters: float | None = None


class HRZone(_StrictBase):
    zone_number: int | None = None
    seconds_in_zone: float | None = None
    zone_low_boundary: int | None = None


class ActivityDetail(_StrictBase):
    activity_id: str
    name: str | None = None
    activity_type: str | None = None
    start_time: str | None = None
    duration_seconds: float | None = None
    distance_meters: float | None = None
    avg_heart_rate: float | None = None
    max_heart_rate: float | None = None
    avg_power: float | None = None
    max_power: float | None = None
    normalised_power: float | None = None
    calories: float | None = None
    elevation_gain_meters: float | None = None
    elevation_loss_meters: float | None = None
    avg_speed_mps: float | None = None
    max_speed_mps: float | None = None
    training_effect_aerobic: float | None = None
    training_effect_anaerobic: float | None = None
    splits: list[ActivitySplit] = Field(default_factory=list)
    hr_zones: list[HRZone] = Field(default_factory=list)


class TrainingLoadDay(_StrictBase):
    date: str
    daily_training_load: float | None = Field(
        default=None, description="Training load contribution from this day's activities."
    )
    acute_training_load: float | None = Field(
        default=None, description="Acute training load (ATL), 7-day weighted average."
    )
    chronic_training_load: float | None = Field(
        default=None, description="Chronic training load (CTL), 28-day weighted average."
    )
    training_status: str | None = Field(
        default=None,
        description="Garmin training status such as PRODUCTIVE, MAINTAINING, OVERREACHING.",
    )


class TrainingLoadSummary(_StrictBase):
    days: list[TrainingLoadDay]
    current_status: str | None = None
    current_atl: float | None = None
    current_ctl: float | None = None
    acwr_percent: float | None = Field(
        default=None,
        description="Acute:chronic workload ratio as a percentage (Garmin's load ratio).",
    )
    acwr_status: str | None = Field(
        default=None, description="Garmin's qualitative ACWR band, e.g. OPTIMAL, LOW, HIGH."
    )


class HRVDayReading(_StrictBase):
    date: str
    last_night_avg_ms: float | None = None
    last_night_5min_high_ms: float | None = None
    status: str | None = None


class HRVStatus(_StrictBase):
    status: str | None = Field(
        default=None, description="Overall HRV status, such as BALANCED or LOW."
    )
    last_night_avg_ms: float | None = None
    weekly_avg_ms: float | None = None
    baseline_low_ms: float | None = None
    baseline_high_ms: float | None = None
    feedback: str | None = None
    last_7_days: list[HRVDayReading] = Field(default_factory=list)


class BodyBatteryReading(_StrictBase):
    timestamp: str
    value: int | None = None
    status: str | None = None


class BodyBatterySummary(_StrictBase):
    date: str
    max_value: int | None = None
    min_value: int | None = None
    charged: int | None = None
    drained: int | None = None
    current_value: int | None = None
    timeline: list[BodyBatteryReading] = Field(default_factory=list)


class StepsAndCalories(_StrictBase):
    date: str
    total_steps: int | None = None
    step_goal: int | None = None
    total_distance_meters: float | None = None
    total_calories: int | None = None
    active_calories: int | None = None
    bmr_calories: int | None = None
    floors_climbed: int | None = None
    moderate_intensity_minutes: int | None = None
    vigorous_intensity_minutes: int | None = None


class RHRDay(_StrictBase):
    date: str
    rhr_bpm: int | None = None


class RestingHeartRateTrend(_StrictBase):
    days: list[RHRDay]
    avg_rhr_bpm: float | None = None


class StressBucket(_StrictBase):
    timestamp: str
    stress_level: int | None = Field(
        default=None, description="0-100 stress level, or -1 for not measured, -2 for resting."
    )


class StressSummary(_StrictBase):
    date: str
    avg_stress: int | None = None
    max_stress: int | None = None
    rest_minutes: int | None = None
    low_minutes: int | None = None
    medium_minutes: int | None = None
    high_minutes: int | None = None
    timeline: list[StressBucket] = Field(default_factory=list)


class TrainingReadinessFactor(_StrictBase):
    name: str
    feedback: str | None = None
    level: str | None = None


class TrainingReadiness(_StrictBase):
    date: str
    score: int | None = Field(default=None, description="0-100 training readiness score.")
    level: str | None = Field(
        default=None, description="Garmin readiness level, e.g. LOW, MODERATE, HIGH, PRIME."
    )
    feedback_short: str | None = None
    feedback_long: str | None = None
    sleep_score: int | None = None
    sleep_history_score: int | None = None
    recovery_time_hours: int | None = None
    acute_load: float | None = None
    hrv_status: str | None = None
    stress_history: int | None = None
    factors: list[TrainingReadinessFactor] = Field(default_factory=list)
    note: str | None = None


class RacePrediction(_StrictBase):
    distance: str = Field(description="5k, 10k, halfMarathon, or marathon.")
    seconds: int | None = None


class FitnessMetrics(_StrictBase):
    date: str
    vo2_max_running: float | None = Field(default=None, description="ml/kg/min for running.")
    vo2_max_cycling: float | None = Field(default=None, description="ml/kg/min for cycling.")
    fitness_age: float | None = None
    race_predictions: list[RacePrediction] = Field(default_factory=list)
    note: str | None = None


class PersonalRecord(_StrictBase):
    record_type: str = Field(
        description="Human-readable label like 'fastest_5k', 'longest_run', 'most_steps_in_a_day'."
    )
    unit: str | None = Field(
        default=None,
        description="What `raw_value` represents: 'seconds', 'meters', 'count', or 'days'.",
    )
    raw_value: float | None = Field(default=None, description="Raw value Garmin reported.")
    value_seconds: float | None = Field(
        default=None, description="Same as raw_value when unit='seconds', else null."
    )
    value_meters: float | None = Field(
        default=None, description="Same as raw_value when unit='meters', else null."
    )
    type_id: int | None = Field(default=None, description="Garmin's internal record type id.")
    activity_type: str | None = None
    record_date: str | None = None
    activity_id: str | None = None


class PersonalRecords(_StrictBase):
    records: list[PersonalRecord] = Field(default_factory=list)
    count: int


class BodyCompositionDay(_StrictBase):
    date: str
    weight_kg: float | None = None
    body_fat_percent: float | None = None
    body_water_percent: float | None = None
    muscle_mass_kg: float | None = None
    bone_mass_kg: float | None = None
    bmi: float | None = None


class BodyCompositionTrend(_StrictBase):
    days: list[BodyCompositionDay] = Field(default_factory=list)
    latest_weight_kg: float | None = None
    avg_weight_kg: float | None = None
    note: str | None = None


class RespirationSummary(_StrictBase):
    date: str
    avg_breaths_per_min: float | None = None
    lowest_breaths_per_min: float | None = None
    highest_breaths_per_min: float | None = None
    avg_sleep_breaths_per_min: float | None = None
    avg_waking_breaths_per_min: float | None = None
    note: str | None = None


class WeeklyBucket(_StrictBase):
    week_start: str
    value: float | None = None


class WeeklySummary(_StrictBase):
    metric: str = Field(description="steps, stress, or intensity_minutes.")
    weeks: list[WeeklyBucket] = Field(default_factory=list)
    avg_value: float | None = None
    note: str | None = None


class DailyBriefing(_StrictBase):
    """A one-call morning snapshot fusing the key recovery and load signals.

    Each section mirrors the standalone tool's model and is ``None`` when that
    data could not be fetched (its name then appears in ``sections_unavailable``).
    The server returns facts only — it computes no training advice; any
    interpretation is left to the caller.
    """

    date: str = Field(description="Calendar date the briefing is anchored to, YYYY-MM-DD.")
    sleep: SleepSummary | None = None
    hrv: HRVStatus | None = None
    body_battery: BodyBatterySummary | None = None
    training_readiness: TrainingReadiness | None = None
    training_load: TrainingLoadSummary | None = None
    resting_heart_rate: RestingHeartRateTrend | None = None
    rhr_vs_baseline_bpm: float | None = Field(
        default=None,
        description=(
            "Most recent resting HR minus the trailing average of the prior days "
            "in the window. Positive means elevated vs baseline (often a recovery "
            "or illness signal). Null when fewer than two days of data exist."
        ),
    )
    sections_unavailable: list[str] = Field(
        default_factory=list,
        description="Names of sections that could not be fetched for this briefing.",
    )


class StrengthSet(_StrictBase):
    """One recorded set from a logged strength session."""

    set_index: int | None = None
    set_type: str | None = Field(default=None, description="ACTIVE (a working set) or REST.")
    exercise_name: str | None = Field(
        default=None, description="Garmin's recognised exercise, e.g. LEG_PRESS; null if unknown."
    )
    category: str | None = None
    reps: int | None = None
    weight_kg: float | None = None
    weight_lb: float | None = None
    duration_seconds: float | None = None
    start_time: str | None = None


class StrengthExerciseSummary(_StrictBase):
    """Per-exercise rollup across the working sets of a session."""

    exercise_name: str | None = None
    category: str | None = None
    sets: int = 0
    total_reps: int = 0
    max_weight_kg: float | None = None
    max_weight_lb: float | None = None


class StrengthSession(_StrictBase):
    """Set-by-set breakdown of a logged strength_training activity."""

    activity_id: str
    total_active_sets: int = 0
    total_reps: int = 0
    total_volume_kg: float | None = Field(
        default=None, description="Sum of reps x weight across working sets, in kg."
    )
    exercises: list[StrengthExerciseSummary] = Field(default_factory=list)
    sets: list[StrengthSet] = Field(default_factory=list)
    note: str | None = None


class EnduranceContributor(_StrictBase):
    activity_type_id: int | None = None
    group: int | None = None
    contribution_percent: float | None = None


class EnduranceScore(_StrictBase):
    date: str
    overall_score: int | None = Field(default=None, description="Garmin endurance score.")
    classification: int | None = Field(
        default=None, description="Garmin classification band id (higher is more trained)."
    )
    feedback_phrase_id: int | None = None
    gauge_lower_limit: int | None = None
    gauge_upper_limit: int | None = None
    contributors: list[EnduranceContributor] = Field(default_factory=list)
    note: str | None = None


class HillScore(_StrictBase):
    date: str
    overall_score: int | None = None
    strength_score: int | None = None
    endurance_score: int | None = None
    classification_id: int | None = None
    feedback_phrase_id: int | None = None
    vo2_max: float | None = None
    note: str | None = None


class ActivityWeather(_StrictBase):
    """Weather observed during an activity.

    Units follow your Garmin account's measurement system (US accounts report
    temperature in degrees Fahrenheit and wind speed in mph).
    """

    activity_id: str
    description: str | None = Field(default=None, description="e.g. Fair, Cloudy, Rain.")
    temp: float | None = None
    apparent_temp: float | None = None
    dew_point: float | None = None
    relative_humidity: float | None = None
    wind_speed: float | None = None
    wind_gust: float | None = None
    wind_direction_compass: str | None = None
    wind_direction_degrees: float | None = None
    station_name: str | None = None
    observed_at: str | None = None
    note: str | None = None


# ---------------------------------------------------------------------------
# Strength workout creation (write) — inputs
# ---------------------------------------------------------------------------


class StrengthExerciseInput(BaseModel):
    """One exercise in a block. ``name`` is free text resolved to Garmin's
    catalog; pass ``exercise_name``+``category`` to override the resolver."""

    name: str = Field(description="Exercise name, free text, e.g. 'Incline DB Press'.")
    reps: int | None = Field(default=None, description="Target reps; omit if time-based.")
    seconds: int | None = Field(default=None, description="Hold/work seconds (planks, carries).")
    weight: float | None = Field(
        default=None, description="Optional load; omit to log on the watch."
    )
    weight_unit: str = Field(
        default="pound", description="Weight unit: 'pound'/'lb' or 'kilogram'/'kg'."
    )
    note: str | None = Field(
        default=None, description="Step note shown on the watch (e.g. rep range, RPE)."
    )
    exercise_name: str | None = Field(
        default=None, description="Explicit Garmin exerciseName enum, bypasses the resolver."
    )
    category: str | None = Field(default=None, description="Explicit Garmin category enum.")

    @field_validator("weight_unit")
    @classmethod
    def _check_weight_unit(cls, v: str) -> str:
        return normalize_weight_unit(v)


class StrengthBlockInput(BaseModel):
    """A repeat group: ``sets`` rounds of ``exercises`` (>1 exercise = superset)."""

    sets: int = Field(description="Number of sets (repeat-group iterations).")
    exercises: list[StrengthExerciseInput]


class StrengthWorkoutInput(BaseModel):
    name: str = Field(description="Workout name shown in Garmin Connect.")
    blocks: list[StrengthBlockInput]
    include_warmup: bool = Field(default=True, description="Prepend a lap-button warmup step.")


# ---------------------------------------------------------------------------
# Strength workout creation (write) — outputs
# ---------------------------------------------------------------------------


class ResolvedExerciseInfo(_StrictBase):
    query: str
    category: str | None = None
    exercise_name: str | None = None
    confidence: str
    matched_label: str | None = None


class StrengthWorkoutPreview(_StrictBase):
    name: str
    summary: str = Field(description="Human-readable block-by-block summary.")
    exercises: list[ResolvedExerciseInfo]
    warnings: list[str] = Field(
        default_factory=list, description="Exercises that did not resolve cleanly."
    )
    confirmation_token: str = Field(description="Pass to create_strength_workout to confirm.")


class StrengthWorkoutCreated(_StrictBase):
    workout_id: str | None = None
    name: str
    status: str
    verified: bool = Field(description="True if the upload round-tripped with no blank exercises.")
    blank_steps: list[int] = Field(
        default_factory=list, description="Step orders Garmin blanked (should be empty)."
    )


class WorkoutSummary(_StrictBase):
    workout_id: str
    name: str | None = None
    sport: str | None = None
    updated: str | None = Field(default=None, description="Last-updated timestamp from Garmin.")


class WorkoutList(_StrictBase):
    workouts: list[WorkoutSummary]
    count: int


class WorkoutDeleted(_StrictBase):
    workout_id: str
    name: str | None = None
    deleted: bool = Field(description="False on the preview call; True once actually deleted.")
    status: str
    confirmation_token: str = Field(
        default="",
        description="On a preview call: pass this back to delete_workout to confirm.",
    )


# ---------------------------------------------------------------------------
# Running workout creation + scheduling (write) — input model design adapted
# from PR #10 by David Reina Garcia.
# ---------------------------------------------------------------------------


class RunningStepInput(BaseModel):
    """One step in a running workout.

    Specify either ``duration_seconds`` (time-based) or ``distance_meters``
    (distance-based) as the end condition — not both. Pace targets are
    optional; omit them to let the athlete self-regulate.
    """

    type: str = Field(
        description=(
            "Step type: 'warmup', 'cooldown', 'interval', 'recovery', 'rest', or "
            "'active' (generic main-set step)."
        )
    )
    duration_seconds: int | None = Field(
        default=None,
        description="End condition: run for this many seconds. Exclusive with distance_meters.",
    )
    distance_meters: float | None = Field(
        default=None,
        description="End condition: run this distance in metres. Exclusive with duration_seconds.",
    )
    pace_min_per_km: str | None = Field(
        default=None,
        description="Faster (smaller) pace bound as 'M:SS' per km, e.g. '4:30'.",
    )
    pace_max_per_km: str | None = Field(
        default=None,
        description="Slower (larger) pace bound as 'M:SS' per km, e.g. '4:45'.",
    )
    note: str | None = Field(default=None, description="Optional note shown on the watch.")


class RunningRepeatInput(BaseModel):
    """Repeat group: ``iterations`` rounds of ``steps`` (e.g. 5 x interval + recovery)."""

    iterations: int = Field(description="Number of times to repeat the enclosed steps.", ge=1)
    steps: list[RunningStepInput] = Field(description="Steps to repeat (interval + recovery).")


class RunningWorkoutInput(BaseModel):
    name: str = Field(description="Workout name shown in Garmin Connect and on the watch.")
    description: str | None = Field(default=None, description="Optional description.")
    steps: list[RunningRepeatInput | RunningStepInput] = Field(
        description=(
            "Ordered steps and/or repeat groups. Typical: [warmup, repeat group, cooldown]."
        )
    )


class RunningWorkoutPreview(_StrictBase):
    name: str
    summary: str = Field(description="Human-readable step-by-step summary.")
    estimated_duration_seconds: int
    warnings: list[str] = Field(default_factory=list)
    confirmation_token: str = Field(description="Pass to create_running_workout to confirm.")


class RunningWorkoutCreated(_StrictBase):
    workout_id: str | None = None
    name: str
    status: str


# ---------------------------------------------------------------------------
# Pool swim workout creation (write)
# ---------------------------------------------------------------------------


class SwimmingStepInput(BaseModel):
    """One step in a pool swim workout.

    A swim step ends on ``distance`` (in the workout's pool unit, e.g. 100 for
    100 yd in a yard pool) or ``duration_seconds``. A ``rest`` step may give
    neither: it then ends when the swimmer presses the lap button.
    """

    type: str = Field(
        description=(
            "Step type: 'warmup', 'cooldown', 'interval', 'recovery', 'rest', or "
            "'active' (generic main-set step)."
        )
    )
    distance: float | None = Field(
        default=None,
        description=(
            "End condition: swim this distance, in the workout's pool_unit (yards or "
            "metres). Exclusive with duration_seconds."
        ),
    )
    duration_seconds: int | None = Field(
        default=None,
        description=(
            "End condition: this many seconds (typically a rest). Exclusive with "
            "distance. Omit both on a 'rest' step to rest until the lap button."
        ),
    )
    stroke: str = Field(
        default="free",
        description=(
            "Stroke: 'free', 'backstroke', 'breaststroke', 'fly', 'individual_medley', "
            "'mixed', 'drill' or 'any_stroke'. Ignored on rest steps."
        ),
    )
    equipment: str | None = Field(
        default=None,
        description="Optional equipment: 'pull_buoy', 'kickboard', 'fins', 'paddles' or 'snorkel'.",
    )
    effort: str | None = Field(
        default=None,
        description=(
            "Optional effort instruction shown on the watch: 'recovery', 'very_easy', "
            "'easy', 'moderate', 'hard', 'very_hard', 'all_out', 'fast', 'ascend' or "
            "'descend'. Exclusive with the HR target."
        ),
    )
    hr_min_bpm: int | None = Field(
        default=None,
        description="Lower heart-rate bound in bpm (custom HR target). Pair with hr_max_bpm.",
    )
    hr_max_bpm: int | None = Field(
        default=None,
        description="Upper heart-rate bound in bpm (custom HR target). Pair with hr_min_bpm.",
    )
    note: str | None = Field(default=None, description="Optional note shown on the watch.")


class SwimmingRepeatInput(BaseModel):
    """Repeat group: ``iterations`` rounds of ``steps`` (e.g. 8 x [100 swim + 20 s rest])."""

    iterations: int = Field(description="Number of times to repeat the enclosed steps.", ge=1)
    steps: list[SwimmingStepInput] = Field(description="Steps to repeat (swim + rest).")
    skip_last_rest: bool = Field(
        default=False,
        description="Skip the rest step after the final round, as Garmin's editor offers.",
    )


class SwimmingWorkoutInput(BaseModel):
    name: str = Field(description="Workout name shown in Garmin Connect and on the watch.")
    description: str | None = Field(default=None, description="Optional description.")
    pool_length: float = Field(description="Pool length in pool_unit, e.g. 25.", gt=0)
    pool_unit: str = Field(
        default="meter", description="Pool length unit: 'meter'/'m' or 'yard'/'yd'."
    )
    steps: list[SwimmingRepeatInput | SwimmingStepInput] = Field(
        description="Ordered steps and/or repeat groups. Typical: [warmup, repeat group, cooldown]."
    )


class SwimmingWorkoutPreview(_StrictBase):
    name: str
    summary: str = Field(description="Human-readable step-by-step summary.")
    total_distance: float = Field(description="Total swim distance, in the pool unit.")
    pool_unit: str
    warnings: list[str] = Field(default_factory=list)
    confirmation_token: str = Field(description="Pass to create_swimming_workout to confirm.")


class SwimmingWorkoutCreated(_StrictBase):
    workout_id: str | None = None
    name: str
    status: str


class WorkoutScheduled(_StrictBase):
    schedule_id: str | None = None
    workout_id: str
    workout_name: str | None = None
    calendar_date: str
    status: str


class WorkoutUnscheduled(_StrictBase):
    schedule_id: str
    status: str


def _opt_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _opt_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _opt_str(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)
