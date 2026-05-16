from app import create_app, db
from app.models import Admin, Campaign, Donation, Expense, Animal, Sponsor

app = create_app()

@app.shell_context_processor
def make_shell_context():
    return {'db': db, 'Admin': Admin, 'Campaign': Campaign, 'Donation': Donation, 
            'Expense': Expense, 'Animal': Animal, 'Sponsor': Sponsor}

import time
import os
from sqlalchemy import text

# Auto-create the database and tables if they don't exist yet before starting
with app.app_context():
    print("Checking database health...")
    try:
        db.session.execute(text("SELECT 1"))
        print("✅ Database connection is healthy.")
    except Exception as e:
        print("⚠️ Database health check failed or database does not exist.")
        print(f"Error: {e}")
        print("Attempting to create and initialize database...")
        db.session.rollback()
        time.sleep(1) # Give it a brief moment
    
    # Ensure all tables are created (creates the SQLite file if missing)
    try:
        db.create_all()
        print("✅ Database tables verified/created successfully.")
        
        # Check if an admin exists, if not, create one from .env
        from app import bcrypt
        
        if not Admin.query.first():
            print("⚠️ No admin user found in database. Attempting to create default admin...")
            
            admin_email = os.environ.get('ADMIN_EMAIL')
            admin_pw = os.environ.get('ADMIN_PASSWORD')
            
            if admin_email and admin_pw:
                from app.models import Admin
                hashed_pw = bcrypt.generate_password_hash(admin_pw).decode('utf-8')
                default_admin = Admin(
                    username="Master Admin",
                    email=admin_email,
                    password=hashed_pw
                )
                db.session.add(default_admin)
                db.session.commit()
                print(f"✅ Default admin created successfully: {admin_email}")
            else:
                print("❌ Could not create default admin: ADMIN_EMAIL or ADMIN_PASSWORD not set in .env")
                
    except Exception as create_error:
        print(f"❌ Failed to create database tables: {create_error}")

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    # Never run debug=True in production; gunicorn is used instead
    is_dev = os.environ.get('FLASK_ENV', 'production') == 'development'
    app.run(debug=is_dev, port=port)
