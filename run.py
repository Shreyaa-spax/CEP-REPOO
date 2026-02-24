from app import create_app, db
from app.models import Admin, Campaign, Donation, Expense, Animal, Sponsor

app = create_app()

@app.shell_context_processor
def make_shell_context():
    return {'db': db, 'Admin': Admin, 'Campaign': Campaign, 'Donation': Donation, 
            'Expense': Expense, 'Animal': Animal, 'Sponsor': Sponsor}

if __name__ == '__main__':
    app.run(debug=True)
