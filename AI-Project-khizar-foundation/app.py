from flask import Flask
from flask_login import LoginManager
from pathlib import Path
from models import db, User
from routes.auth import auth_bp
from routes.meal_recommendations import meal_bp
from routes.workout import workout_bp
from routes.tracking import tracking_bp

app = Flask(__name__)
app.config["SECRET_KEY"] = "nutrisync-dev-secret-key"
db_file = Path(app.instance_path) / "nutrisync.db"
db_file.parent.mkdir(parents=True, exist_ok=True)
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_file.as_posix()}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

login_manager = LoginManager()
login_manager.login_view = "auth.login_page"
login_manager.session_protection = "strong"
login_manager.init_app(app)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


app.register_blueprint(auth_bp)
app.register_blueprint(meal_bp)
app.register_blueprint(workout_bp)
app.register_blueprint(tracking_bp)

print("\nREGISTERED ROUTES:", flush=True)
for route in app.url_map.iter_rules():
    print(route, flush=True)

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    print(f"Using SQLite DB: {db_file}")
    app.run(debug=True)