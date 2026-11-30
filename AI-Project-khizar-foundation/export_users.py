
import pandas as pd
from pathlib import Path
from app import app
from models import User

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_FILE = BASE_DIR / "users_data.xlsx"

with app.app_context():

    users = User.query.all()

    records = []

    for user in users:
        records.append({
            "user_id": user.id,
            "age": user.age,
            "gender": user.gender,
            "height_cm": user.height_cm,
            "weight_kg": user.weight_kg,
            "fitness_goal": user.goal,
            "gym_access": user.gym_access,
            "activity_level": user.activity_level
        })

    df = pd.DataFrame(records)

    df.to_excel(OUTPUT_FILE, index=False)

    print(f"Successfully exported {len(records)} users!")
    print(f"Excel file saved at: {OUTPUT_FILE}")
