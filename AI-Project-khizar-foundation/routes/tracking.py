
from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from datetime import date
from models import db, FoodLog, WorkoutPlan, StepsLog, WeightHistory

from models import db, FoodLog, WorkoutPlan, StepsLog

from calorie_calculator import (
    calculate_bmr,
    calculate_tdee,
    calculate_daily_target,
    calculate_steps_calories
)

tracking_bp = Blueprint("tracking", __name__)


# ==========================================
# DASHBOARD CALORIE SUMMARY
# ==========================================

@tracking_bp.route("/api/dashboard", methods=["GET"])
@login_required
def dashboard_summary():
    try:
        today = date.today()

        # Calculate daily calorie target
        bmr = calculate_bmr(
            current_user.gender,
            current_user.weight_kg,
            current_user.height_cm,
            current_user.age
        )

        tdee = calculate_tdee(
            bmr,
            current_user.activity_level or 1.2
        )

        target = calculate_daily_target(
            tdee,
            current_user.goal
        )

        # Calculate today's food calories
        food_logs = FoodLog.query.filter(
            FoodLog.user_id == current_user.id,
            db.func.date(FoodLog.logged_at) == today.isoformat()
        ).all()

        eaten = sum(
            float(food.calories or 0)
            for food in food_logs
        )

        # Get today's completed workouts
        completed_workouts = WorkoutPlan.query.filter_by(
            user_id=current_user.id,
            schedule_date=today,
            completed=True
        ).all()

        workout_burned = sum(
            float(workout.estimated_calories or 0)
            for workout in completed_workouts
        )

        # Get today's steps
        steps_log = StepsLog.query.filter_by(
            user_id=current_user.id,
            logged_date=today
        ).first()

        steps = steps_log.steps if steps_log else 0

        steps_burned = (
            float(steps_log.calories_burned or 0)
            if steps_log else 0
        )

        # Total burned calories
        burned = workout_burned + steps_burned

        # Calculate remaining calories
        remaining = target - eaten + burned

        return jsonify({
            "status": "ok",
            "target": round(target, 2),
            "eaten": round(eaten, 2),
            "burned": round(burned, 2),
            "workout_calories": round(workout_burned, 2),
            "steps": steps,
            "steps_calories": round(steps_burned, 2),
            "remaining": round(remaining, 2)
        }), 200

    except Exception as error:
        return jsonify({
            "status": "error",
            "message": str(error)
        }), 500


# ==========================================
# SAVE DAILY STEPS
# ==========================================

@tracking_bp.route("/api/steps", methods=["POST"])
@login_required
def log_steps():
    data = request.get_json(silent=True) or {}

    try:
        steps = int(data.get("steps"))

        if steps < 0:
            raise ValueError

        if current_user.weight_kg is None or current_user.weight_kg <= 0:
            return jsonify({
                "status": "error",
                "message": "Please update your weight first."
            }), 400

        # Calculate calories burned from steps
        calories = calculate_steps_calories(
            steps,
            current_user.weight_kg
        )

        today = date.today()

        # Check whether today's steps already exist
        existing_log = StepsLog.query.filter_by(
            user_id=current_user.id,
            logged_date=today
        ).first()

        if existing_log:
            existing_log.steps = steps
            existing_log.calories_burned = calories

        else:
            new_log = StepsLog(
                user_id=current_user.id,
                steps=steps,
                calories_burned=calories,
                logged_date=today
            )

            db.session.add(new_log)

        db.session.commit()

        return jsonify({
            "status": "ok",
            "message": "Steps saved successfully!",
            "steps": steps,
            "calories_burned": round(calories, 2)
        }), 200

    except (TypeError, ValueError):
        db.session.rollback()

        return jsonify({
            "status": "error",
            "message": "Please enter a valid steps number."
        }), 400

    except Exception as error:
        db.session.rollback()

        return jsonify({
            "status": "error",
            "message": str(error)
        }), 500

@tracking_bp.route("/api/predict/timeline", methods=["GET"])
@login_required
def predict_timeline():
    try:
        weights = WeightHistory.query.filter_by(
            user_id=current_user.id
        ).order_by(WeightHistory.logged_at.asc()).all()

        if len(weights) < 2:
            return jsonify({
                "status": "ok",
                "message": "Please log at least two weight entries to estimate your weight progress."
            }), 200

        first_entry = weights[0]
        latest_entry = weights[-1]

        first_weight = float(first_entry.weight_kg)
        latest_weight = float(latest_entry.weight_kg)

        days = (
            latest_entry.logged_at.date() -
            first_entry.logged_at.date()
        ).days

        if days <= 0:
            return jsonify({
                "status": "ok",
                "message": "Log your weight on different dates to calculate your timeline."
            }), 200

        daily_change = (latest_weight - first_weight) / days

        if current_user.goal == "weight_loss":
            if daily_change >= 0:
                message = "Your weight is not decreasing yet. Keep tracking your progress."
            else:
                message = "Your weight is decreasing based on your logged entries."

        elif current_user.goal == "muscle_gain":
            if daily_change <= 0:
                message = "Your weight is not increasing yet. Keep tracking your progress."
            else:
                message = "Your weight is increasing based on your logged entries."

        else:
            message = "Your weight progress is being tracked."

        return jsonify({
            "status": "ok",
            "message": message,
            "starting_weight": round(first_weight, 2),
            "current_weight": round(latest_weight, 2),
            "daily_change": round(daily_change, 3),
            "days_tracked": days
        }), 200

    except Exception as error:
        return jsonify({
            "status": "error",
            "message": str(error)
        }), 500