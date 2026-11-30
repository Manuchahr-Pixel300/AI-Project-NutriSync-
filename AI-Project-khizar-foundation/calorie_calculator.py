
# NutriSync Calorie Calculation Engine

ACTIVITY_MULTIPLIERS = {
    "sedentary": 1.2,
    "lightly active": 1.375,
    "moderately active": 1.55,
    "very active": 1.725,
    "extra active": 1.9
}


def calculate_bmr(gender, weight_kg, height_cm, age):
    """Calculate BMR using Harris-Benedict equation."""

    if weight_kg <= 0 or height_cm <= 0 or age <= 0:
        raise ValueError("Age, weight and height must be positive.")

    gender = gender.lower().strip()

    if gender in ["male", "man"]:
        return (
            88.362
            + (13.397 * weight_kg)
            + (4.799 * height_cm)
            - (5.677 * age)
        )

    elif gender in ["female", "woman"]:
        return (
            447.593
            + (9.247 * weight_kg)
            + (3.098 * height_cm)
            - (4.330 * age)
        )

    else:
        raise ValueError("Gender must be male or female.")


def calculate_tdee(bmr, activity_level):
    """Calculate daily maintenance calories."""

    if isinstance(activity_level, str):
        key = activity_level.lower().strip()

        if key not in ACTIVITY_MULTIPLIERS:
            raise ValueError("Invalid activity level.")

        multiplier = ACTIVITY_MULTIPLIERS[key]
    else:
        multiplier = float(activity_level)

    if multiplier not in ACTIVITY_MULTIPLIERS.values():
        raise ValueError("Invalid activity multiplier.")

    return bmr * multiplier


def calculate_daily_target(tdee, goal):
    """Calculate daily calories according to fitness goal."""

    goal = goal.lower().strip()

    if goal in ["weight loss", "weight_loss", "lose weight"]:
        return tdee - 500

    elif goal in ["muscle gain", "muscle_gain", "gain muscle"]:
        return tdee + 300

    elif goal in ["maintenance", "maintain weight"]:
        return tdee

    else:
        raise ValueError("Invalid fitness goal.")


def calculate_workout_calories(met, weight_kg, duration_minutes):
    """Estimate calories burned during a workout."""

    if met <= 0 or weight_kg <= 0 or duration_minutes <= 0:
        raise ValueError("MET, weight and duration must be positive.")

    return met * weight_kg * (duration_minutes / 60)


def calculate_steps_calories(steps, weight_kg):
    """Estimate calories burned from steps."""

    if steps < 0 or weight_kg <= 0:
        raise ValueError("Invalid steps or weight.")

    return steps * (weight_kg * 0.0005)


def calculate_remaining_calories(target, food_calories,
                                  exercise_calories):
    """Calculate remaining daily calorie balance."""

    return target - food_calories + exercise_calories
