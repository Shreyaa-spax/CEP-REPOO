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
    data = db.Column(db.LargeBinary, nullable=True)  # nullable: NULL after cloud migration
    cloudinary_url = db.Column(db.String(500), nullable=True)  # set when migrated to Cloudinary
    upload_date = db.Column(db.DateTime, default=lambda: datetime.now(IST))

class Admin(db.Model, UserMixin):
    __tablename__ = 'admins'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(20), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(60), nullable=False)
    # Security: brute-force lockout fields
    failed_login_attempts = db.Column(db.Integer, nullable=False, default=0)
    locked_until = db.Column(db.DateTime, nullable=True)
    
    @property
    def is_locked(self):
        """Returns True if the account is currently locked out."""
        if self.locked_until and self.locked_until > datetime.now(IST):
            return True
        return False

    def record_failed_login(self):
        """Increment failed attempts; lock account after 5 consecutive failures for 15 minutes."""
        self.failed_login_attempts = (self.failed_login_attempts or 0) + 1
        if self.failed_login_attempts >= 5:
            self.locked_until = datetime.now(IST) + timedelta(minutes=15)

    def record_successful_login(self):
        """Reset failed attempts on successful login."""
        self.failed_login_attempts = 0
        self.locked_until = None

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
    image_file = db.Column(db.String(500), nullable=False, default='default_campaign.jpg')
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
    bill_file = db.Column(db.String(500), nullable=True) # Uploaded bill/receipt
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
    image_file = db.Column(db.String(500), nullable=True)  # Cloudinary URL (prod) or numeric ID string (dev)
    location_found = db.Column(db.String(200), nullable=True)
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)
    location_update_time = db.Column(db.DateTime, nullable=True)
    is_available_for_adoption = db.Column(db.Boolean, default=False)
    is_physically_adoptable = db.Column(db.Boolean, default=False)
    # Legacy single-sponsor fields kept for DB compatibility; logic now uses VirtualAdoption
    is_sponsored = db.Column(db.Boolean, default=False)          # True if at least 1 active approved adoption
    sponsorship_payment_status = db.Column(db.String(50), nullable=True)
    sponsorship_payment_method = db.Column(db.String(50), nullable=True)
    sponsorship_payment_reference = db.Column(db.String(100), nullable=True)
    sponsorship_start_date = db.Column(db.Date, nullable=True)
    sponsorship_end_date = db.Column(db.Date, nullable=True)
    date_added = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(IST))
    added_by = db.Column(db.String(20), nullable=True)
    finder_name = db.Column(db.String(100), nullable=True)
    finder_phone = db.Column(db.String(20), nullable=True)
    finder_locality = db.Column(db.String(200), nullable=True)
    # Foreign Key & Relationships
    sponsor_id = db.Column(db.Integer, db.ForeignKey('sponsors.id'), nullable=True)  # legacy; first sponsor
    expenses = db.relationship('AnimalExpense', backref='animal', lazy=True, cascade="all, delete-orphan")
    notes = db.relationship('AnimalNote', backref='animal', lazy=True, cascade="all, delete-orphan")
    virtual_adoptions = db.relationship('VirtualAdoption', backref='animal', lazy='dynamic',
                                        cascade='all, delete-orphan')

    @property
    def qr_reporter_phone(self):
        return self.finder_phone or self.added_by

    @property
    def active_adoption_count(self):
        """Number of currently approved & active virtual adoptions."""
        today = datetime.now(IST).date()
        return self.virtual_adoptions.filter_by(
            payment_status='success', is_active=True
        ).filter(VirtualAdoption.end_date >= today).count()

    @property
    def active_sponsors(self):
        """List of Sponsor objects with an active approved adoption."""
        today = datetime.now(IST).date()
        adoptions = self.virtual_adoptions.filter_by(
            payment_status='success', is_active=True
        ).filter(VirtualAdoption.end_date >= today).all()
        return [a.sponsor for a in adoptions if a.sponsor]

    @property
    def total_expenses(self):
        return sum(e.amount for e in self.expenses)

    def __repr__(self):
        return f"Animal('{self.name}', {self.monthly_cost}, Sponsors: {self.active_adoption_count})"


class VirtualAdoption(db.Model):
    """Tracks each individual virtual adoption. Multiple per animal are allowed."""
    __tablename__ = 'virtual_adoptions'

    id = db.Column(db.Integer, primary_key=True)
    animal_id = db.Column(db.Integer, db.ForeignKey('animals.id'), nullable=False)
    sponsor_id = db.Column(db.Integer, db.ForeignKey('sponsors.id'), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    amount = db.Column(db.Float, nullable=False)          # amount paid for this period
    payment_status = db.Column(db.String(50), nullable=False, default='pending')  # pending / success / failed
    payment_method = db.Column(db.String(50), nullable=True)
    payment_reference = db.Column(db.String(100), nullable=True)
    is_active = db.Column(db.Boolean, default=True)       # set False when admin rejects or period expires
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(IST))

    sponsor = db.relationship('Sponsor', backref=db.backref('virtual_adoptions', lazy='dynamic'))

    def __repr__(self):
        return f"VirtualAdoption(animal={self.animal_id}, sponsor={self.sponsor_id}, status={self.payment_status})"

class AnimalExpense(db.Model):
    __tablename__ = 'animal_expenses'
    
    id = db.Column(db.Integer, primary_key=True)
    amount = db.Column(db.Float, nullable=False)
    description = db.Column(db.Text, nullable=False)
    bill_file = db.Column(db.String(500), nullable=True)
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
    post_url = db.Column(db.String(1000), nullable=False, unique=True)
    image_url = db.Column(db.String(1000), nullable=True)   # thumbnail / display image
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

    @property
    def is_upcoming(self):
        return self.event_date >= datetime.now(IST).replace(tzinfo=None)

    def __repr__(self):
        return f"Event('{self.title}', '{self.event_date}')"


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
    video_file_id = db.Column(db.Integer, nullable=False)  # local UploadedFile ID (0 = stored in video_url)
    video_url = db.Column(db.String(500), nullable=True)   # Cloudinary URL in production
    uploaded_at = db.Column(db.DateTime, default=lambda: datetime.now(IST))
    expires_at = db.Column(db.DateTime, nullable=False)
    is_active = db.Column(db.Boolean, default=True)

    def __repr__(self):
        return f"Story('{self.title}', active={self.is_active})"



class QRBatch(db.Model):
    """A named batch/drive of blank QR codes generated together.
    Each batch can be distributed to a specific person or locality.
    """
    __tablename__ = 'qr_batches'

    id = db.Column(db.Integer, primary_key=True)
    label = db.Column(db.String(150), nullable=False)              # e.g. "Pune Drive May 2026"
    sold_to = db.Column(db.String(150), nullable=True)             # e.g. name / organisation
    notes = db.Column(db.Text, nullable=True)                      # any extra context
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(IST))
    # Relationship
    qr_codes = db.relationship('BlankQRCode', backref='batch', lazy='dynamic',
                               cascade='all, delete-orphan')

    @property
    def total(self):
        return self.qr_codes.count()

    @property
    def claimed(self):
        return self.qr_codes.filter_by(is_claimed=True).count()

    @property
    def unclaimed(self):
        return self.qr_codes.filter_by(is_claimed=False).count()

    def __repr__(self):
        return f"QRBatch('{self.label}', total={self.total})"


class BlankQRCode(db.Model):
    """Represents a pre-generated blank QR code that can be sold/distributed.
    When scanned for the first time, the public user can register an animal.
    Once claimed, the QR permanently points to the registered animal's profile.
    """
    __tablename__ = 'blank_qr_codes'

    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(64), unique=True, nullable=False)  # Unique URL-safe token
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(IST))
    is_claimed = db.Column(db.Boolean, default=False, nullable=False)
    claimed_at = db.Column(db.DateTime, nullable=True)
    # The animal registered through this QR code
    animal_id = db.Column(db.Integer, db.ForeignKey('animals.id'), nullable=True)
    animal = db.relationship('Animal', backref='qr_code', uselist=False)
    # Batch this QR code belongs to
    batch_id = db.Column(db.Integer, db.ForeignKey('qr_batches.id'), nullable=True)

    def __repr__(self):
        return f"BlankQRCode(token='{self.token}', claimed={self.is_claimed})"
