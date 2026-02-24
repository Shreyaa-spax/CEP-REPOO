from app import create_app, db
from app.models import Admin
from app import bcrypt

app = create_app()

with app.app_context():
    # Drop all tables in all binds
    print("Dropping all existing tables...")
    db.drop_all()
    
    # Create all tables in all binds
    print("Creating fresh tables...")
    db.create_all()
    
    # Create Default Admin
    print("Creating default admin account...")
    hashed_password = bcrypt.generate_password_hash('password123').decode('utf-8')
    admin = Admin(username='admin', email='admin@sso.org', password=hashed_password)
    db.session.add(admin)
    db.session.commit()
    
    print("Admin user created: admin / password123")
    print("Database completely refreshed and initialized successfully!")
