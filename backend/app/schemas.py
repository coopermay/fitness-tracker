"""Request and response bodies for the API.

These are separate from the database tables in app/models.py so the API shape
can differ from storage (e.g. weights are Decimal in the DB but plain JSON
numbers in responses).
"""

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models import ActivityLevel, BodyUnits, Sex, ThemeAccent, ThemeBase, WeightUnit

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Weight = Annotated[Decimal, Field(ge=0, max_digits=7, decimal_places=2)]


class ReadModel(BaseModel):
    """Base for responses built from database objects."""

    model_config = ConfigDict(from_attributes=True)


# --- Logins -----------------------------------------------------------------


class LoginBody(BaseModel):
    # Blank is allowed: the owner's username and password are both empty.
    username: str = Field(max_length=100)
    password: str = Field(max_length=200)


class UserRead(ReadModel):
    id: int
    username: str


class LoginPending(BaseModel):
    """POST /auth/login: the device waits until the owner approves it."""

    username: str
    status: Literal["pending"] = "pending"


class ApprovalStatus(StrEnum):
    pending = "pending"
    approved = "approved"
    denied = "denied"
    expired = "expired"


class ApprovalRead(BaseModel):
    """What the approval link's page shows."""

    username: str
    device: str
    ip_address: str | None
    requested_at: datetime
    status: ApprovalStatus


class ApprovalDecision(BaseModel):
    approve: bool


# --- Metadata ---------------------------------------------------------------


class MetadataRead(ReadModel):
    id: int
    name: str
    archived: bool
    created_at: datetime


class GymRead(MetadataRead):
    pass


class MuscleGroupRead(MetadataRead):
    pass


class MuscleGroupListItem(MuscleGroupRead):
    last_performed_on: date | None = Field(
        description="The latest dated set on any of its lifts (archived ones too), or null."
    )


class LiftRead(MetadataRead):
    muscle_group_id: int
    strength_machine_id: int | None
    also_works_ids: list[int]


class LiftListItem(LiftRead):
    last_performed_on: date | None


class MachineRead(MetadataRead):
    gym_id: int


class GymCreate(BaseModel):
    name: Name


class MuscleGroupCreate(BaseModel):
    name: Name


class LiftCreate(BaseModel):
    name: Name
    muscle_group_id: int


class MachineCreate(BaseModel):
    name: Name
    gym_id: int


class MetadataUpdate(BaseModel):
    """Rename and/or archive. Omitted fields are left unchanged."""

    name: Name | None = None
    archived: bool | None = None


class LiftUpdate(MetadataUpdate):
    """Also moves the lift to another muscle group (its sets go with it), and
    picks the machine used for relative strength (null means automatic)."""

    muscle_group_id: int | None = Field(default=None, description="Move to this muscle group.")
    strength_machine_id: int | None = None
    also_works_ids: list[int] | None = Field(
        default=None,
        description="Replaces the other muscle groups the lift works. Its own group and repeats are dropped.",
    )


# --- Sets -------------------------------------------------------------------


class SetCreate(BaseModel):
    lift_id: int
    machine_id: int | None = None
    weight_value: Weight
    weight_unit: WeightUnit
    reps: int = Field(gt=0)
    approximate: bool = False
    performed_on: date | None = None
    notes: str | None = None


class SetUpdate(BaseModel):
    """Only the fields sent are changed.

    Fields typed without `| None` can be omitted but not sent as null.
    """

    machine_id: int | None = None
    weight_value: Weight = None
    weight_unit: WeightUnit = None
    reps: int = Field(default=None, gt=0)
    approximate: bool = None
    performed_on: date | None = None
    notes: str | None = None


class SetRead(ReadModel):
    id: int
    lift_id: int
    machine_id: int | None
    weight_value: float
    weight_unit: WeightUnit
    reps: int
    approximate: bool
    performed_on: date | None
    notes: str | None
    created_at: datetime
    updated_at: datetime


class SetCreated(SetRead):
    is_new_record: bool = Field(
        description="True if no earlier set on this lift + machine + unit + weight had as many reps."
    )


# --- Records ----------------------------------------------------------------


class RecordRow(BaseModel):
    set_id: int
    weight_value: float
    weight_unit: WeightUnit
    reps: int
    approximate: bool
    performed_on: date | None
    notes: str | None
    estimated_1rm: float | None = Field(description="Epley, rounded to 0.5. Null for plates.")


class ProgressPoint(BaseModel):
    date: date
    value: float = Field(description="Best est. 1RM that day; for plates, the heaviest weight.")
    weight_value: float  # the set that produced `value`
    reps: int
    approximate: bool


class UnitRecords(BaseModel):
    weight_unit: WeightUnit
    records: list[RecordRow]
    progress: list[ProgressPoint] = Field(description="One point per dated session, oldest first.")


class MachineRecords(BaseModel):
    machine: MachineRead | None = Field(description="Null groups sets with no machine recorded.")
    last_performed_on: date | None
    units: list[UnitRecords]
    history: list[SetRead]


class LiftRecords(BaseModel):
    lift: LiftRead
    machine_groups: list[MachineRecords]


# --- Calendar ---------------------------------------------------------------


class CalendarSet(BaseModel):
    id: int
    machine_name: str | None
    weight_value: float
    weight_unit: WeightUnit
    reps: int
    approximate: bool
    is_pr: bool = Field(
        description="First set at this lift + machine + unit + weight, or more reps there than "
        "any earlier set (replayed in date order)."
    )


class CalendarLift(BaseModel):
    lift_id: int
    lift_name: str
    sets: list[CalendarSet]  # in the order they were entered


class CalendarDay(BaseModel):
    date: date
    set_count: int
    pr_count: int
    lifts: list[CalendarLift]  # in the order they were first trained that day


# --- Weekly split -----------------------------------------------------------


class SplitDayBody(BaseModel):
    weekday: int = Field(ge=0, le=6, description="0 = Monday ... 6 = Sunday")
    muscle_group_ids: list[int] = Field(description="Empty = rest day")


class SplitBody(BaseModel):
    """The whole week. Responses always list all 7 days, Monday first."""

    days: list[SplitDayBody]


# --- Insights ---------------------------------------------------------------


class MuscleGroupSets(BaseModel):
    """A set counts 1 for its lift's own group and 0.5 for each group the lift also works."""

    muscle_group_id: int
    last_7_days: float = Field(description="Sets dated in the 7 days up to and including today.")
    previous_7_days: float = Field(description="Sets dated in the 7 days before those.")


class Insights(BaseModel):
    plateaued_lift_ids: list[int] = Field(
        description="Lifts done in the last 3 weeks with no PR in that time."
    )
    muscle_group_sets: list[MuscleGroupSets] = Field(
        description="Sets per muscle group, for groups with a set in the last 14 days."
    )


# --- Settings ---------------------------------------------------------------


class SettingsRead(ReadModel):
    default_unit: WeightUnit
    theme_base: ThemeBase
    theme_accent: ThemeAccent
    rep_range_min: int
    rep_range_max: int
    sex: Sex | None
    birth_date: date | None
    height_cm: float | None
    weight_kg: float | None
    activity_level: ActivityLevel
    body_units: BodyUnits


class SettingsUpdate(BaseModel):
    """Only the fields sent are changed.

    The body stats (sex, birth_date, height_cm, weight_kg) can be sent as null
    to clear them; the other fields can't be null.
    """

    default_unit: WeightUnit = None
    theme_base: ThemeBase = None
    theme_accent: ThemeAccent = None
    rep_range_min: int = Field(default=None, ge=1, le=50)
    rep_range_max: int = Field(default=None, ge=1, le=50)
    sex: Sex | None = None
    birth_date: date | None = None
    height_cm: Decimal | None = Field(default=None, ge=50, le=275, decimal_places=1)
    weight_kg: Decimal | None = Field(default=None, ge=20, le=400, decimal_places=2)
    activity_level: ActivityLevel = None
    body_units: BodyUnits = None


# --- Today ------------------------------------------------------------------


class TodaySet(BaseModel):
    id: int
    weight_value: float
    weight_unit: WeightUnit
    reps: int
    approximate: bool
    is_pr: bool = Field(description="Same rule as the calendar: first at a weight, or more reps.")


class Target(BaseModel):
    weight_value: float
    weight_unit: WeightUnit
    reps: int = Field(description="One more than your best, or the bottom of the range after moving up.")
    move_up: bool = Field(description="True when this is a new, heavier weight.")


class TodayLift(BaseModel):
    id: int
    name: str
    plateaued: bool
    machine_id: int | None = Field(description="The machine used most recently, counting today.")
    machine_name: str | None
    best: TodaySet | None = Field(
        description="Best est. 1RM among sets of 5+ reps before today, on that machine + unit."
    )
    best_date: date | None
    target: Target | None = Field(description="The goal, worked out from `best`.")
    sets_today: list[TodaySet]


class TodayGroup(BaseModel):
    id: int
    name: str
    lifts: list[TodayLift] = Field(
        description="Your usual lifts for this group, plus any others done today."
    )
    other_lifts: list[TodayLift] = Field(description="The rest of the group, for \"Show all\".")


class NextTraining(BaseModel):
    date: date
    muscle_groups: list[str]


class TodayResponse(BaseModel):
    date: date
    groups: list[TodayGroup] = Field(description="Today's split groups; empty on a rest day.")
    next_training: NextTraining | None = Field(
        description="On a rest day, the next day with groups in the split."
    )
    lifts_done: int
    set_count: int
    pr_count: int
    rep_range_min: int
    rep_range_max: int


# --- Body stats ---------------------------------------------------------------


class CalorieTargets(BaseModel):
    bmr: int = Field(description="Resting calories (Mifflin-St Jeor).")
    maintenance: int = Field(description="BMR x activity multiplier (TDEE).")
    cut: int = Field(description="Maintenance - 500, about 1 lb (0.45 kg) a week.")
    lean_bulk: int = Field(description="Maintenance + 300.")


class ProteinRange(BaseModel):
    min_g: int = Field(description="1.6 g per kg of bodyweight (about 0.7 g/lb).")
    max_g: int = Field(description="2.2 g per kg (about 1 g/lb).")


class WaterTarget(BaseModel):
    daily_ml: int = Field(description="About 35 ml per kg of bodyweight, rounded to 100 ml.")
    training_day_ml: int = Field(description="daily_ml + 500 ml on days you train.")


class RelativeStrength(BaseModel):
    lift_id: int
    lift_name: str
    machine_id: int | None
    machine_name: str | None
    automatic: bool = Field(description="True when the machine was picked automatically (most-used).")
    weight_value: float = Field(description="The best set (see records.best_set) on that machine.")
    reps: int
    one_rep_max: float = Field(description="That set's est. 1RM, in its own unit.")
    weight_unit: WeightUnit
    ratio: float = Field(description="one_rep_max / bodyweight, rounded to 0.01.")
    level: str | None = Field(description="Beginner ... Elite, for lifts with a standard (needs sex).")
    score: float | None = Field(description="0-100 on the Beginner -> Elite scale.")


class StrengthScore(BaseModel):
    score: int = Field(description="Average score of the graded lifts, 0-100.")
    level: str
    graded_lifts: int


class BodyStats(BaseModel):
    age: int | None
    calories: CalorieTargets | None = Field(description="Needs weight, height, birth date and sex.")
    protein: ProteinRange | None = Field(description="Needs weight.")
    water: WaterTarget | None = Field(description="Needs weight.")
    strength_score: StrengthScore | None = Field(description="Needs weight, sex and a graded lift.")
    relative_strength: list[RelativeStrength] = Field(
        description="Strongest first. Empty without a weight. Plates are left out."
    )
    missing: list[str] = Field(description="Body fields still needed for every calculation.")


class StandardGuide(BaseModel):
    """One graded lift, for the "Which lifts get a grade?" guide on Insights."""

    key: str
    equipment: str = Field(description='"Barbell" or "Dumbbell": the machine name must contain it.')
    label: str
    name_words: list[str] = Field(description="The lift name must contain one of these.")
    excluded_words: list[str] = Field(description="...and none of these (other variations).")
    levels: list[str] = Field(description="The levels the thresholds are for: Novice ... Elite.")
    male: list[float] = Field(description="1RM / bodyweight needed for each level.")
    female: list[float]
