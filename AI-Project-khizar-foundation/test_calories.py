
from calorie_calculator import (
    calculate_bmr,
    calculate_tdee,
    calculate_daily_target,
    calculate_workout_calories,
    calculate_steps_calories,
    calculate_remaining_calories
)

# Sample user
gender = "male"
age = 25
weight = 70
height = 175
activity = "moderately active"
goal = "weight loss"

bmr = calculate_bmr(gender, weight, height, age)
tdee = calculate_tdee(bmr, activity)
target = calculate_daily_target(tdee, goal)

workout = calculate_workout_calories(5, weight, 30)
steps = calculate_steps_calories(5000, weight)

remaining = calculate_remaining_calories(
    target, 1500, workout + steps
)

print("BMR:", round(bmr, 2))
print("TDEE:", round(tdee, 2))
print("Daily Target:", round(target, 2))
print("Workout Calories:", round(workout, 2))
print("Steps Calories:", round(steps, 2))
print("Remaining Calories:", round(remaining, 2))
