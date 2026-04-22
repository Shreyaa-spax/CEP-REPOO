from datetime import datetime, timezone, timedelta
from app import db, login_manager

IST = timezone(timedelta(hours=5, minutes=30))
from flask_login import UserMixin
from itsdangerous import URLSafeTimedSerializer as Serializer
from flask import current_app

@login_manager.user_loader
def load_user(user_id):
    return Admin.query.get(int(user_id))


class UploadedFile(db.Model):
    __bind_key__ = 'images'
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(150), nullable=False)
    mimetype = db.Column(db.String(100), nullable=False)
    data = db.Column(db.LargeBinary, nullable=False)
    upload_date = db.Column(db.DateTime, default=lambda: datetime.now(IST))

class Admin(db.Model, UserMixin):
    __tablename__ = 'admins'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(20), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(60), nullable=False)
    
    def get_reset_token(self):
        s = Serializer(current_app.config['SECRET_KEY'])
        return s.dumps({'user_id': self.id})

    @staticmethod
    def verify_reset_token(token, expires_sec=1800):
        s = Serializer(current_app.config['SECRET_KEY'])
        try:
            user_id = s.loads(token, max_age=expires_sec)['user_id']
        except:
            return None
        return Admin.query.get(user_id)

    def __repr__(self):
        return f"Admin('{self.username}', '{self.email}')"


class Campaign(db.Model):
    __tablename__ = 'campaigns'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), nullable=False) # Water, Food, Medicine, etc.
    target_amount = db.Column(db.Float, nullable=False)
    deadline = db.Column(db.DateTime, nullable=True)
    image_file = db.Column(db.String(20), nullable=False, default='default_campaign.jpg')
    is_complete = db.Column(db.Boolean, default=False)
    date_created = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(IST))
    # Relationships
    donations = db.relationship('Donation', backref='campaign', lazy=True, cascade="all, delete-orphan")
    expenses = db.relationship('Expense', backref='campaign', lazy=True, cascade="all, delete-orphan")
    
    @property
    def total_raised(self):
        return sum(d.amount for d in self.donations if d.payment_status == 'success')
        
    @property
    def total_expenses(self):
        return sum(e.amount for e in self.expenses)
        
    @property
    def remaining_balance(self):
        return self.total_raised - self.total_expenses

    @property
    def status(self):
        if self.title == 'General Fund':
            return 'Active'
        if self.is_complete:
            return 'Completed'
        if self.total_raised >= self.target_amount:
            return 'Completed'
        if self.deadline and self.deadline.date() < datetime.now(IST).date():
            return 'Closed'
        return 'Active'

    def __repr__(self):
        return f"Campaign('{self.title}', '{self.category}', {self.target_amount})"


class Donation(db.Model):
    __tablename__ = 'donations'
    
    id = db.Column(db.Integer, primary_key=True)
    donor_name = db.Column(db.String(100), nullable=False)
    donor_email = db.Column(db.String(120), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    payment_method = db.Column(db.String(50), nullable=True) # UPI, Bank Transfer, etc
    payment_status = db.Column(db.String(50), nullable=False, default='pending') # pending, success, failed
    payment_reference = db.Column(db.String(100), nullable=True)
    is_anonymous = db.Column(db.Boolean, nullable=False, default=False)
    timestamp = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(IST))
    # Foreign Key
    campaign_id = db.Column(db.Integer, db.ForeignKey('campaigns.id'), nullable=False)

    def __repr__(self):
        return f"Donation('{self.donor_name}', {self.amount}, '{self.payment_status}')"


class Donor(db.Model):
    __tablename__ = 'donors'
    
    email = db.Column(db.String(120), primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=True)
    first_donation_date = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(IST))
    # Relationship to Donations mapping by email
    donations = db.relationship('Donation', primaryjoin='Donor.email == foreign(Donation.donor_email)', backref='donor_profile', lazy='dynamic')

    @property
    def total_donated(self):
        return sum(d.amount for d in self.donations if d.payment_status == 'success')

    def __repr__(self):
        return f"Donor('{self.name}', '{self.email}')"


class Expense(db.Model):
    __tablename__ = 'expenses'
    
    id = db.Column(db.Integer, primary_key=True)
    amount = db.Column(db.Float, nullable=False)
    description = db.Column(db.Text, nullable=False)
    bill_file = db.Column(db.String(20), nullable=True) # Uploaded bill/receipt
    date = db.Column(db.Date, nullable=False)
    
    # Foreign Key
    campaign_id = db.Column(db.Integer, db.ForeignKey('campaigns.id'), nullable=False)

    def __repr__(self):
        return f"Expense({self.amount}, '{self.date}')"

class TripBooking(db.Model):
    __tablename__ = 'trip_bookings'
    id = db.Column(db.Integer, primary_key=True)
    school_name = db.Column(db.String(150), nullable=False)
    contact_email = db.Column(db.String(120), nullable=False)
    preferred_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False, default='Pending') # Pending, Approved, Completed, Rejected
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(IST))

    def __repr__(self):
        return f"TripBooking('{self.school_name}', '{self.preferred_date}', '{self.status}')"


class Sponsor(db.Model):
    __tablename__ = 'sponsors'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20), nullable=True)
    date_joined = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(IST))
    # Relationships
    adoptions = db.relationship('Animal', backref='sponsor', lazy=True)

    def __repr__(self):
        return f"Sponsor('{self.name}', '{self.email}')"


class Animal(db.Model):
    __tablename__ = 'animals'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    medical_history = db.Column(db.Text, nullable=True)
    monthly_cost = db.Column(db.Float, nullable=False)
    image_file = db.Column(db.Integer, nullable=True)
    location_found = db.Column(db.String(200), nullable=True)
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)
    location_update_time = db.Column(db.DateTime, nullable=True)
    is_available_for_adoption = db.Column(db.Boolean, default=False)
    is_physically_adoptable = db.Column(db.Boolean, default=False)
    is_sponsored = db.Column(db.Boolean, default=False)
    sponsorship_payment_status = db.Column(db.String(50), nullable=True) # pending, success
    sponsorship_payment_method = db.Column(db.String(50), nullable=True)
    sponsorship_payment_reference = db.Column(db.String(100), nullable=True)
    sponsorship_start_date = db.Column(db.Date, nullable=True)
    sponsorship_end_date = db.Column(db.Date, nullable=True)
    date_added = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(IST))
    # Foreign Key & Relationships
    sponsor_id = db.Column(db.Integer, db.ForeignKey('sponsors.id'), nullable=True)
    expenses = db.relationship('AnimalExpense', backref='animal', lazy=True, cascade="all, delete-orphan")
    notes = db.relationship('AnimalNote', backref='animal', lazy=True, cascade="all, delete-orphan")

    @property
    def total_expenses(self):
        return sum(e.amount for e in self.expenses)

    def __repr__(self):
        return f"Animal('{self.name}', {self.monthly_cost}, Sponsored: {self.is_sponsored})"

class AnimalExpense(db.Model):
    __tablename__ = 'animal_expenses'
    
    id = db.Column(db.Integer, primary_key=True)
    amount = db.Column(db.Float, nullable=False)
    description = db.Column(db.Text, nullable=False)
    bill_file = db.Column(db.String(20), nullable=True)
    date = db.Column(db.Date, nullable=False)
    
    # Foreign Key
    animal_id = db.Column(db.Integer, db.ForeignKey('animals.id'), nullable=False)

    def __repr__(self):
        return f"AnimalExpense({self.amount}, '{self.date}')"

class AnimalNote(db.Model):
    __tablename__ = 'animal_notes'
    
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    date_added = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(IST))
    # Foreign Key
    animal_id = db.Column(db.Integer, db.ForeignKey('animals.id'), nullable=False)

    def __repr__(self):
        return f"AnimalNote('{self.id}', '{self.date_added}')"


class InstagramPost(db.Model):
    """Stores scraped Instagram posts for the social media feed. Refreshed daily."""
    __tablename__ = 'instagram_posts'

    id = db.Column(db.Integer, primary_key=True)
    post_url = db.Column(db.String(300), nullable=False, unique=True)
    image_url = db.Column(db.String(500), nullable=True)   # thumbnail / display image
    caption = db.Column(db.Text, nullable=True)
    likes = db.Column(db.Integer, nullable=True, default=0)
    comments = db.Column(db.Integer, nullable=True, default=0)
    post_date = db.Column(db.DateTime, nullable=True)      # original post timestamp
    scraped_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(IST))
    shortcode = db.Column(db.String(50), nullable=True)    # IG post shortcode for embed

    def __repr__(self):
        return f"InstagramPost('{self.shortcode}', likes={self.likes})"


class ScrapeLog(db.Model):
    """Tracks the last successful scrape time for each social platform."""
    __tablename__ = 'scrape_logs'

    id = db.Column(db.Integer, primary_key=True)
    platform = db.Column(db.String(50), nullable=False, unique=True)  # 'instagram'
    last_scraped_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(IST))
    status = db.Column(db.String(50), nullable=False, default='pending')  # 'success', 'failed'
    post_count = db.Column(db.Integer, nullable=True, default=0)

    def __repr__(self):
        return f"ScrapeLog('{self.platform}', '{self.last_scraped_at}', '{self.status}')"



class Event(db.Model):
    """Admin-created SSO events shown on the public Events page."""
    __tablename__ = 'events'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    event_date = db.Column(db.DateTime, nullable=False)       # primary date shown
    end_date = db.Column(db.DateTime, nullable=True)          # optional end date
    location = db.Column(db.String(200), nullable=True)
    image_file = db.Column(db.String(300), nullable=True)     # stored filename or URL
    hashtag = db.Column(db.String(100), nullable=True)        # e.g. "adoptionDrive2026" (no #)
    date_created = db.Column(db.DateTime, default=lambda: datetime.now(IST))
    is_published = db.Column(db.Boolean, default=True)


class PhysicalAdoptionRequest(db.Model):
    __tablename__ = 'physical_adoption_requests'
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    address = db.Column(db.Text, nullable=False)
    housing_type = db.Column(db.String(50))       
    has_yard = db.Column(db.Boolean, default=False)
    has_other_pets = db.Column(db.Boolean, default=False)
    other_pets_details = db.Column(db.Text, nullable=True)
    has_children = db.Column(db.Boolean, default=False)
    preferred_size = db.Column(db.String(50))     
    preferred_age = db.Column(db.String(50))      
    preferred_energy = db.Column(db.String(50))   
    experience_level = db.Column(db.String(50))   
    reason = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=lambda: datetime.now(IST))
    status = db.Column(db.String(20), default='Pending')  # Pending, Reviewed, Matched

class Story(db.Model):
    __tablename__ = 'stories'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    video_file_id = db.Column(db.Integer, nullable=False)
    uploaded_at = db.Column(db.DateTime, default=lambda: datetime.now(IST))
    expires_at = db.Column(db.DateTime, nullable=False)
    is_active = db.Column(db.Boolean, default=True)


    @property
    def is_upcoming(self):
        return self.event_date >= datetime.now(IST).replace(tzinfo=None)

    def __repr__(self):
        return f"Event('{self.title}', '{self.event_date}')"


