from app import create_app, db
from app.models import Admin
from app import bcrypt

app = create_app()

with app.app_context():
    db.create_all()
    
    # Create Default Admin
    if not Admin.query.filter_by(username='admin').first():
        hashed_password = bcrypt.generate_password_hash('password123').decode('utf-8')
        admin = Admin(username='admin', email='admin@sso.org', password=hashed_password)
        db.session.add(admin)
        print("Admin user created: admin / password123")
    else:
        print("Admin user already exists.")
        
    db.session.commit()
    print("Database initialized successfully.")
