from main import app, db, User

with app.app_context():
    # create only the User table if it doesn't exist
    User.__table__.create(db.engine, checkfirst=True)
    print("User table created (if it didn't already exist).")
