from app import create_app, db
from sqlalchemy import text

app = create_app()

with app.app_context():
    print("Starting database data wipe...")
    
    try:
        # Disable foreign key checks for SQLite to prevent constraint errors when deleting
        if db.engine.dialect.name == 'sqlite':
            with db.engine.connect() as con:
                con.execute(text("PRAGMA foreign_keys = OFF;"))
                
        # Iterate over all tables in reverse order of creation (child tables first)
        for table in reversed(db.metadata.sorted_tables):
            print(f"Clearing table: {table.name}")
            db.session.execute(table.delete())
            
        db.session.commit()
        
        # Re-enable foreign key checks for SQLite
        if db.engine.dialect.name == 'sqlite':
            with db.engine.connect() as con:
                con.execute(text("PRAGMA foreign_keys = ON;"))
                
        print("✅ All data deleted successfully. The schema has been completely preserved.")
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ An error occurred: {e}")
