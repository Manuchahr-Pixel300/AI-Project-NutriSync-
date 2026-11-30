
import pandas as pd
from pathlib import Path
from datetime import datetime

from app import app
from models import db, User, FoodLog, WeightHistory, WorkoutLog

BASE_DIR = Path(__file__).resolve().parent
EXCEL_FILE = BASE_DIR / "nutrisync_dataset.xlsx"


def to_bool(value):
    if pd.isna(value):
        return False
    return str(value).strip().lower() in ["1", "true", "yes"]


def to_datetime(value):
    if pd.isna(value):
        return None
    return pd.to_datetime(value).to_pydatetime()


with app.app_context():
    try:
        print("Excel file:", EXCEL_FILE)
        if not EXCEL_FILE.exists():
            raise FileNotFoundError("Excel file not found!")

        # --------------------------------
        # 1. IMPORT USERS
        # --------------------------------
        df = pd.read_excel(EXCEL_FILE, sheet_name="users")
        df.columns = df.columns.str.strip().str.lower()

        users_added = 0
        users_updated = 0

        for _, row in df.iterrows():
            email = str(row["email"]).strip().lower()
            name = str(row["full_name"]).strip()

            if not email or email == "nan" or not name or name == "nan":
                continue

            user = User.query.filter_by(email=email).first()

            if user is None:
                user = User(email=email, full_name=name)
                db.session.add(user)
                users_added += 1
            else:
                users_updated += 1

            password = row["password_hash"]
            if pd.isna(password) or not str(password).strip():
                raise ValueError(f"Missing password for {email}")

            user.set_password(str(password))
            user.full_name = name
            user.age = int(row["age"])
            user.gender = str(row["gender"]).strip()
            user.height_cm = float(row["height_cm"])
            user.weight_kg = float(row["weight_kg"])
            user.goal = str(row["goal"]).strip()
            user.gym_access = to_bool(row["gym_access"])
            user.activity_level = float(row["activity_level"])
            user.onboarding_complete = to_bool(row["onboarding_complete"])

        db.session.flush()
        print("Users imported:", users_added + users_updated)

        # --------------------------------
        # 2. IMPORT FOOD LOGS
        # --------------------------------
        food_df = pd.read_excel(EXCEL_FILE, sheet_name="food_logs")
        food_count = 0

        for _, row in food_df.iterrows():
            if pd.isna(row["user_id"]) or pd.isna(row["food_name"]):
                continue

            user = db.session.get(User, int(row["user_id"]))
            if user is None:
                raise ValueError(f"Food log has unknown user_id: {row['user_id']}")

            existing = db.session.get(FoodLog, int(row["id"])) if not pd.isna(row["id"]) else None
            if existing:
                continue

            log = FoodLog(
                id=int(row["id"]) if not pd.isna(row["id"]) else None,
                user_id=user.id,
                food_name=str(row["food_name"]),
                calories=float(row["calories"]),
                portion=None if pd.isna(row["portion"]) else str(row["portion"]),
                logged_at=to_datetime(row["logged_at"])
            )
            db.session.add(log)
            food_count += 1

        # --------------------------------
        # 3. IMPORT WEIGHT HISTORY
        # --------------------------------
        weight_df = pd.read_excel(EXCEL_FILE, sheet_name="weight_history")
        weight_count = 0

        for _, row in weight_df.iterrows():
            if pd.isna(row["user_id"]) or pd.isna(row["weight_kg"]):
                continue

            user = db.session.get(User, int(row["user_id"]))
            if user is None:
                raise ValueError(f"Weight history has unknown user_id: {row['user_id']}")

            existing = db.session.get(WeightHistory, int(row["id"])) if not pd.isna(row["id"]) else None
            if existing:
                continue

            record = WeightHistory(
                id=int(row["id"]) if not pd.isna(row["id"]) else None,
                user_id=user.id,
                weight_kg=float(row["weight_kg"]),
                logged_at=to_datetime(row["logged_at"])
            )
            db.session.add(record)
            weight_count += 1

        # --------------------------------
        # 4. IMPORT WORKOUT LOGS
        # --------------------------------
        workout_df = pd.read_excel(EXCEL_FILE, sheet_name="workout_logs")
        workout_count = 0

        for _, row in workout_df.iterrows():
            if pd.isna(row["user_id"]) or pd.isna(row["exercise_name"]):
                continue

            user = db.session.get(User, int(row["user_id"]))
            if user is None:
                raise ValueError(f"Workout log has unknown user_id: {row['user_id']}")

            existing = db.session.get(WorkoutLog, int(row["id"])) if not pd.isna(row["id"]) else None
            if existing:
                continue

            record = WorkoutLog(
                id=int(row["id"]) if not pd.isna(row["id"]) else None,
                user_id=user.id,
                exercise_name=str(row["exercise_name"]),
                sets=None if pd.isna(row["sets"]) else int(row["sets"]),
                reps=None if pd.isna(row["reps"]) else int(row["reps"]),
                calories_burned=0 if pd.isna(row["calories_burned"]) else float(row["calories_burned"]),
                completed=to_bool(row["completed"])
            )
            db.session.add(record)
            workout_count += 1

        # --------------------------------
        # SAVE ALL DATA
        # --------------------------------
        db.session.commit()

        print("\nIMPORT SUCCESSFUL!")
        print("New users:", users_added)
        print("Updated users:", users_updated)
        print("Food logs added:", food_count)
        print("Weight records added:", weight_count)
        print("Workout logs added:", workout_count)

    except Exception as e:
        db.session.rollback()
        print("\nIMPORT ERROR:", e)
