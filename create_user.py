from main import app, db, User

with app.app_context():
    if not User.query.filter_by(username='admin').first():
        u = User(username='admin')
        u.set_password('password123')   # change this
        db.session.add(u)
        db.session.commit()
        print("Created user admin")
    else:
        print("User admin already exists")
