
from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from datetime import date, datetime, timedelta
from pathlib import Path
import pandas as pd

from models import db, WorkoutPlan
from calorie_calculator import calculate_workout_calories

workout_bp = Blueprint("workout", __name__)

BASE_DIR = Path(__file__).resolve().parent.parent
EXERCISE_FILE = BASE_DIR / "datasets" / "exercises.xlsx"


# ==========================================
# LOAD EXERCISES
# ==========================================

def load_exercises():
    if not EXERCISE_FILE.exists():
        raise FileNotFoundError("datasets/exercises.xlsx not found.")

    df = pd.read_excel(EXERCISE_FILE)
    df.columns = df.columns.str.strip().str.lower()

    required = [
        "exercise_id", "exercise_name", "intensity",
        "gym_required", "target_muscle", "duration_minutes",
        "met_value", "difficulty"
    ]

    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(f"Missing exercise columns: {missing}")

    for col in ["exercise_id", "intensity", "duration_minutes", "met_value"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=[
        "exercise_id", "intensity", "exercise_name",
        "target_muscle", "duration_minutes", "met_value"
    ]).copy()

    df["exercise_id"] = df["exercise_id"].astype(int)
    df["intensity"] = df["intensity"].astype(int)
    df["duration_minutes"] = df["duration_minutes"].astype(int)

    return df


# ==========================================
# INTENSITY
# ==========================================

def get_intensity(activity_level):
    activity_level = float(activity_level or 1.2)

    if activity_level <= 1.375:
        return 3
    elif activity_level <= 1.55:
        return 4
    return 5


# ==========================================
# GYM ACCESS FILTER
# ==========================================

def filter_gym_access(exercises, gym_access):
    if gym_access:
        return exercises.copy()

    gym_values = (
        exercises["gym_required"]
        .astype(str)
        .str.strip()
        .str.lower()
    )

    home_values = ["0", "0.0", "no", "false", "home", "none"]

    return exercises[gym_values.isin(home_values)].copy()


# ==========================================
# EXERCISE VARIATIONS
# ==========================================

def get_base_exercise_name(name):
    """
    Variation 2 ko original exercise ke saath group karta hai.
    Example: Squats Variation 2 -> Squats
    """
    name = str(name).strip()
    return name.replace(" Variation 2", "").strip()


# ==========================================
# SELECT UNIQUE EXERCISES
# ==========================================

def select_exercises(
    day_exercises,
    selected_ids,
    selected_base_names,
    limit=2
):
    """
    Different exercises select karta hai.
    Same exercise ki Variation 2 dobara select nahi hoti.
    """

    if day_exercises.empty:
        return []

    candidates = day_exercises.copy()

    candidates["base_name"] = candidates["exercise_name"].apply(
        get_base_exercise_name
    )

    candidates = candidates[
        ~candidates["exercise_id"].isin(selected_ids)
        & ~candidates["base_name"].isin(selected_base_names)
    ]

    candidates = candidates.drop_duplicates(subset=["base_name"])

    # Pehle original exercise, phir variation
    candidates["is_variation"] = (
        candidates["exercise_name"].astype(str).str.contains(
            "Variation", case=False, na=False
        )
    )

    candidates = candidates.sort_values(
        by=["is_variation", "intensity"],
        ascending=[True, True]
    )

    return candidates.head(limit).to_dict("records")


# ==========================================
# GENERATE WEEKLY SCHEDULE
# ==========================================

def generate_weekly_schedule(user, force_regenerate=False):

    exercises = load_exercises()
    exercises = filter_gym_access(exercises, user.gym_access)

    intensity = get_intensity(user.activity_level)

    suitable = exercises[
        exercises["intensity"] <= intensity
    ].copy()

    weekly_structure = [
        ("Monday", ["Chest", "Arms"]),
        ("Tuesday", ["Legs", "Glutes"]),
        ("Wednesday", ["Rest"]),
        ("Thursday", ["Core"]),
        ("Friday", ["Back", "Shoulders"]),
        ("Saturday", ["Full Body"]),
        ("Sunday", ["Rest"])
    ]

    today = date.today()
    week_start = today - timedelta(days=today.weekday())

    existing_plans = WorkoutPlan.query.filter_by(
        user_id=user.id,
        week_start=week_start
    ).order_by(WorkoutPlan.schedule_date).all()

    expected_days = {
        "Monday", "Tuesday", "Wednesday",
        "Thursday", "Friday", "Saturday", "Sunday"
    }

    existing_days = {plan.day_name for plan in existing_plans}

    exercise_ids = [
        plan.exercise_id for plan in existing_plans
        if plan.exercise_id is not None
    ]

    duplicate_schedule = len(exercise_ids) != len(set(exercise_ids))

    schedule_complete = (
        existing_days == expected_days
        and len(existing_plans) >= 7
    )

    # Existing valid schedule reuse karein
    if (
        existing_plans
        and schedule_complete
        and not duplicate_schedule
        and not force_regenerate
    ):
        for plan in existing_plans:
            if plan.duration_minutes and plan.met_value:
                plan.estimated_calories = calculate_workout_calories(
                    plan.met_value,
                    user.weight_kg,
                    plan.duration_minutes
                )

        db.session.commit()
        return existing_plans

    # Old schedule remove karein
    if existing_plans:
        for plan in existing_plans:
            db.session.delete(plan)

        db.session.flush()

    plans = []
    selected_ids = set()
    selected_base_names = set()

    for day_index, (day_name, muscle_groups) in enumerate(weekly_structure):

        schedule_date = week_start + timedelta(days=day_index)

        # Rest days
        if muscle_groups == ["Rest"]:
            plans.append(
                WorkoutPlan(
                    user_id=user.id,
                    week_start=week_start,
                    schedule_date=schedule_date,
                    day_name=day_name,
                    exercise_name="Rest and Recovery",
                    target_muscle="Recovery",
                    duration_minutes=0,
                    met_value=0,
                    estimated_calories=0,
                    completed=False
                )
            )
            continue

        # Full body
        if muscle_groups == ["Full Body"]:

            priority_groups = [
                "Chest", "Legs", "Core", "Arms",
                "Glutes", "Back", "Shoulders"
            ]

            selected_records = []

            for group in priority_groups:

                group_exercises = suitable[
                    suitable["target_muscle"].astype(str).str.strip().str.lower()
                    == group.lower()
                ]

                chosen = select_exercises(
                    group_exercises,
                    selected_ids,
                    selected_base_names,
                    limit=1
                )

                if chosen:
                    selected_records.extend(chosen)

                if len(selected_records) >= 2:
                    break

        else:

            target_values = [x.lower() for x in muscle_groups]

            day_exercises = suitable[
                suitable["target_muscle"].astype(str).str.strip().str.lower()
                .isin(target_values)
            ].copy()

            selected_records = select_exercises(
                day_exercises,
                selected_ids,
                selected_base_names,
                limit=2
            )

            # Alternative exercises
            if not selected_records:

                selected_records = select_exercises(
                    suitable,
                    selected_ids,
                    selected_base_names,
                    limit=2
                )

        # Save selected exercises
        for exercise in selected_records:

            exercise_id = int(exercise["exercise_id"])
            exercise_name = str(exercise["exercise_name"])
            base_name = get_base_exercise_name(exercise_name)

            selected_ids.add(exercise_id)
            selected_base_names.add(base_name)

            duration = int(exercise["duration_minutes"])
            met = float(exercise["met_value"])

            calories = calculate_workout_calories(
                met,
                user.weight_kg,
                duration
            )

            plans.append(
                WorkoutPlan(
                    user_id=user.id,
                    week_start=week_start,
                    schedule_date=schedule_date,
                    day_name=day_name,
                    exercise_id=exercise_id,
                    exercise_name=exercise_name,
                    target_muscle=str(exercise["target_muscle"]),
                    sets=3,
                    reps=12,
                    duration_minutes=duration,
                    met_value=met,
                    estimated_calories=calories,
                    completed=False
                )
            )

    db.session.add_all(plans)
    db.session.commit()

    return plans


# ==========================================
# WEEKLY WORKOUT API
# ==========================================

@workout_bp.route("/api/workout/weekly", methods=["GET"])
@login_required
def weekly_workout():
    try:
        today = date.today()
        week_start = today - timedelta(days=today.weekday())

        # Ensure current week's schedule exists
        generate_weekly_schedule(current_user)

        # Fetch ALL workouts of the current week
        plans = WorkoutPlan.query.filter_by(
            user_id=current_user.id,
            week_start=week_start
        ).all()

        # Reset every workout of this week
        reset_count = 0

        for plan in plans:
            if plan.completed:
                plan.completed = False
                reset_count += 1

        db.session.commit()

        # Fetch updated plans
        plans = WorkoutPlan.query.filter_by(
            user_id=current_user.id,
            week_start=week_start
        ).order_by(WorkoutPlan.schedule_date).all()

        return jsonify({
            "status": "ok",
            "reset_count": reset_count,
            "workouts": [plan.to_dict() for plan in plans]
        }), 200

    except Exception as error:
        db.session.rollback()
        return jsonify({
            "status": "error",
            "message": str(error)
        }), 500


# ==========================================
# REGENERATE WORKOUT
# ==========================================

@workout_bp.route("/api/workout/regenerate", methods=["POST"])
@login_required
def regenerate_workout():

    try:
        plans = generate_weekly_schedule(
            current_user,
            force_regenerate=True
        )

        return jsonify({
            "status": "ok",
            "message": "Weekly workout schedule regenerated.",
            "workouts": [plan.to_dict() for plan in plans]
        }), 200

    except Exception as error:

        db.session.rollback()

        return jsonify({
            "status": "error",
            "message": str(error)
        }), 500


# ==========================================
# COMPLETE / UNCOMPLETE WORKOUT
# ==========================================

@workout_bp.route("/api/workout/complete", methods=["POST"])
@login_required
def complete_workout():

    try:
        data = request.get_json(silent=True) or {}

        workout_id = data.get("workout_id")
        completed = data.get("completed")

        if workout_id is None:
            return jsonify({
                "status": "error",
                "message": "Workout ID is required."
            }), 400

        if completed is None:
            return jsonify({
                "status": "error",
                "message": "Completed status is required."
            }), 400

        workout = WorkoutPlan.query.filter_by(
            id=workout_id,
            user_id=current_user.id
        ).first()

        if not workout:
            return jsonify({
                "status": "error",
                "message": "Workout not found."
            }), 404

        workout.completed = bool(completed)

        db.session.commit()

        return jsonify({
            "status": "ok",
            "message": "Workout status updated successfully.",
            "workout": workout.to_dict()
        }), 200

    except Exception as error:

        db.session.rollback()

        return jsonify({
            "status": "error",
            "message": str(error)
        }), 500
