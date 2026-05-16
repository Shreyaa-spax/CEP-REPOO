from app import create_app
app = create_app()

class FakePage:
    items = []
    pages = 1
    has_prev = has_next = False
    prev_num = next_num = 1
    page = 1
    def iter_pages(self, **kw): return [1]

templates = [
    ('animals.html',                 {'animals': FakePage()}),
    ('virtual_adoption.html',        {'animals': FakePage()}),
    ('add_to_virtual_adoption.html', {'animals': FakePage()}),
    ('add_to_physical_adoption.html',{'animals': FakePage()}),
    ('admin_animal_locations.html',  {'animals': []}),
    ('view_animal.html',             {'animal': None}),  # will fail but just for structure check
]

with app.app_context():
    with app.test_request_context('/'):
        from flask import render_template
        from app.models import Animal, AnimalExpense, AnimalNote
        from app.forms import AnimalExpenseForm, AnimalNoteForm

        # For view_animal we need a real or mock animal
        class MockAnimal:
            id = 1; name = 'Test'; description = 'desc'; medical_history = None
            location_found = 'Test St'; monthly_cost = 0.0; image_file = None
            is_sponsored = False; sponsor = None; added_by = '+91-9876543210'
            date_added = __import__('datetime').datetime.now()
            expenses = []; notes = []
            total_expenses = 0.0

        templates[-1] = ('view_animal.html', {
            'animal': MockAnimal(),
            'expense_form': AnimalExpenseForm(),
            'note_form': AnimalNoteForm()
        })

        for name, ctx in templates:
            try:
                html = render_template(name, title='Test', **ctx)
                has_added_by = 'added_by' in html or 'Added By' in html
                status = 'OK  ' if has_added_by else 'MISS'
                print(f'  {status} {name}  ({len(html)} chars)')
            except Exception as e:
                print(f'  ERR  {name}: {e}')
