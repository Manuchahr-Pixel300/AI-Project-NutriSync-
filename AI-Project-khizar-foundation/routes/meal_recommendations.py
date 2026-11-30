
from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from pathlib import Path
import pandas as pd
import joblib
import random

meal_bp = Blueprint("meal", __name__)

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = BASE_DIR / "meal_model.joblib"

bundle = joblib.load(MODEL_PATH)

model = bundle["model"]
calorie_lookup = bundle["calorie_lookup"]
meal_type_lookup = bundle["meal_type_lookup"]


@meal_bp.route("/api/recommendations/meals", methods=["POST"])
@login_required
def recommend_user_meals():

    data = request.get_json(silent=True) or {}

    try:
        target_calories = float(data.get("target_calories"))
        if target_calories <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"message": "Enter valid target calories."}), 400

    if current_user.age is None or current_user.weight_kg is None or not current_user.goal:
        return jsonify({"message": "Please complete your profile first."}), 400

    user_data = pd.DataFrame([{
        "age": current_user.age,
        "weight_kg": current_user.weight_kg,
        "goal": current_user.goal,
        "target_calories": target_calories
    }])

    probabilities = model.predict_proba(user_data)[0]
    meal_names = model.named_steps["rf"].classes_

    all_meals = []

    for name, score in zip(meal_names, probabilities):
        meal_type = meal_type_lookup.get(str(name))

        if meal_type not in ["Breakfast", "Lunch", "Dinner"]:
            continue

        all_meals.append({
            "meal_name": str(name),
            "meal_type": meal_type,
            "score": round(float(score) * 100, 2),
            "meal_calories": round(
                float(calorie_lookup.get(name, 0)), 1
            )
        })

    meal_sections = {}

    for category in ["Breakfast", "Lunch", "Dinner"]:

        category_meals = [
            meal for meal in all_meals
            if meal["meal_type"] == category
        ]

        category_meals.sort(
            key=lambda x: x["score"],
            reverse=True
        )

        count = random.randint(3, 4)
        meal_sections[category.lower()] = category_meals[:count]

    return jsonify({
        "status": "success",
        "user": current_user.full_name,
        "goal": current_user.goal,
        "meal_sections": meal_sections
    }), 200
