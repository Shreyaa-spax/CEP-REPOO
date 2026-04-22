from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, BooleanField, FloatField, DateField, SelectField
from wtforms.validators import DataRequired, Email, Optional, NumberRange, ValidationError, InputRequired, Length, EqualTo
from flask_wtf.file import FileField, FileAllowed
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))
class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember = BooleanField('Remember Me')
    submit = SubmitField('Login')

class CampaignForm(FlaskForm):
    title = StringField('Title', validators=[DataRequired()])
    description = StringField('Description', validators=[DataRequired()])
    category = StringField('Category (Water, Food, Medicine, etc.)', validators=[DataRequired()])
    target_amount = FloatField('Target Amount (₹)', validators=[DataRequired(), NumberRange(min=1, message="Target amount must be greater than 0")])
    deadline = DateField('Deadline (YYYY-MM-DD)', format='%Y-%m-%d', validators=[Optional()])
    image = FileField('Campaign Image', validators=[FileAllowed(['jpg', 'png', 'jpeg'])])
    is_complete = BooleanField('Mark as Completed (Inactive)')
    submit = SubmitField('Create Campaign')

    def validate_deadline(self, deadline):
        if deadline.data and deadline.data < datetime.now(IST).date():
            raise ValidationError('Deadline cannot be in the past.')

class ExpenseForm(FlaskForm):
    campaign_id = SelectField('Linked Campaign', coerce=int, validators=[DataRequired()])
    amount = FloatField('Amount (₹)', validators=[DataRequired(), NumberRange(min=1, message="Amount must be greater than 0")])
    description = StringField('Description', validators=[DataRequired()])
    date = DateField('Date (YYYY-MM-DD)', format='%Y-%m-%d', validators=[DataRequired()])
    bill_file = FileField('Bill Upload', validators=[FileAllowed(['jpg', 'png', 'jpeg', 'pdf'])])
    submit = SubmitField('Log Expense')

class AnimalForm(FlaskForm):
    name = StringField('Name', validators=[DataRequired()])
    description = StringField('Description', validators=[DataRequired()])
    medical_history = StringField('Medical History', validators=[Optional()])
    location_found = StringField('Location Found', validators=[Optional()])
    monthly_cost = FloatField('Monthly Cost (₹)', validators=[Optional(), NumberRange(min=1, message="Monthly cost must be greater than 0")])
    image = FileField('Animal Image', validators=[FileAllowed(['jpg', 'png', 'jpeg'])])
    submit = SubmitField('Add Animal')

class AnimalNoteForm(FlaskForm):
    content = StringField('Note Content', validators=[DataRequired()])
    submit = SubmitField('Add Note')

class SponsorForm(FlaskForm):
    name = StringField('Full Name', validators=[DataRequired()])
    email = StringField('Email Address', validators=[DataRequired(), Email()])
    phone = StringField('Phone Number', validators=[Optional()])
    start_date = DateField('Start Date (YYYY-MM-DD)', default=lambda: datetime.now(IST), validators=[DataRequired()])
    period = SelectField('Sponsorship Period', choices=[('1', '1 Day'), ('7', '1 Week'), ('30', '1 Month'), ('365', '1 Year')], default='30', validators=[DataRequired()])
    submit = SubmitField('Sponsor')
    
    def validate_start_date(self, start_date):
        if start_date.data < datetime.now(IST).date():
            raise ValidationError('Start date cannot be in the past.')

class AnimalExpenseForm(FlaskForm):
    amount = FloatField('Amount (₹)', validators=[DataRequired(), NumberRange(min=1, message="Amount must be greater than 0")])
    description = StringField('Description', validators=[DataRequired()])
    date = DateField('Date (YYYY-MM-DD)', format='%Y-%m-%d', default=lambda: datetime.now(IST), validators=[DataRequired()])
    bill_file = FileField('Bill Upload', validators=[FileAllowed(['jpg', 'png', 'jpeg', 'pdf'])])
    submit = SubmitField('Log Expense')

class DonationForm(FlaskForm):
    campaign_id = SelectField('Support a Campaign', coerce=int, validators=[InputRequired()])
    custom_campaign_name = StringField('Custom Campaign Name', validators=[Optional()])
    is_anonymous = BooleanField('Anonymous Donation')
    donor_name = StringField('Full Name', validators=[DataRequired()])
    donor_email = StringField('Email Address', validators=[DataRequired(), Email()])
    amount = FloatField('Donation Amount (₹)', validators=[DataRequired(), NumberRange(min=1, message="Donation amount must be greater than 0")])
    payment_status = SelectField('Payment Status', choices=[('pending', 'Pending (Webhook/Transfer)'), ('success', 'Success (Manual Verification)'), ('failed', 'Failed'), ('offline', 'OFFLINE MONETARY DONATION')], default='pending')
    payment_reference = StringField('Payment Reference/Txn ID', validators=[Optional()])
    submit = SubmitField('Record Donation')

class DonationStep2Form(FlaskForm):
    payment_method = SelectField('Payment Method', choices=[('UPI', 'UPI Payment'), ('Bank Transfer', 'Bank/Wire Transfer'), ('Cash', 'Cash Drop-off')], validators=[DataRequired()])
    payment_reference = StringField('Transaction ID / Reference Number', validators=[DataRequired()])
    submit = SubmitField('Confirm Payment')

class SponsorStep2Form(FlaskForm):
    payment_method = SelectField('Payment Method', choices=[('UPI', 'UPI Payment'), ('Bank Transfer', 'Bank/Wire Transfer'), ('Cash', 'Cash Drop-off')], validators=[DataRequired()])
    payment_reference = StringField('Transaction ID / Reference Number', validators=[DataRequired()])
    submit = SubmitField('Confirm Sponsorship Payment')

class TripBookingForm(FlaskForm):
    school_name = StringField('School/Organization Name', validators=[DataRequired(), Length(max=150)])
    contact_email = StringField('Contact Email', validators=[DataRequired(), Email()])
    preferred_date = DateField('Preferred Date', validators=[DataRequired()])
    submit = SubmitField('Request Booking')

class UpdatePasswordForm(FlaskForm):
    old_password = PasswordField('Current Password', validators=[DataRequired()])
    new_password = PasswordField('New Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm New Password', validators=[DataRequired(), EqualTo('new_password', message='Passwords must match')])
    submit = SubmitField('Update Password')

class RequestResetForm(FlaskForm):
    email = StringField('Account Email', validators=[DataRequired(), Email()])
    submit = SubmitField('Request Password Reset')

    def validate_email(self, email):
        from app.models import Admin
        admin = Admin.query.filter_by(email=email.data).first()
        if admin is None:
            raise ValidationError('There is no account with that email. You must contact the system architect.')

class ResetPasswordForm(FlaskForm):
    password = PasswordField('New Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password', message='Passwords must match')])
    submit = SubmitField('Reset Password')


class PhysicalAdoptionForm(FlaskForm):
    full_name = StringField('Full Name', validators=[DataRequired(), Length(max=100)])
    email = StringField('Email Address', validators=[DataRequired(), Email(), Length(max=120)])
    phone = StringField('Phone Number', validators=[DataRequired(), Length(max=20)])
    address = StringField('Full Address', validators=[DataRequired()])
    
    housing_type = SelectField('Housing Type', 
                               choices=[('Apartment', 'Apartment'), ('Independent House', 'Independent House'), ('Farm/Villa', 'Farm/Villa')], 
                               validators=[DataRequired()])
    has_yard = BooleanField('Do you have a fenced yard?', default=False)
    
    has_other_pets = BooleanField('Do you currently have other pets?', default=False)
    other_pets_details = StringField('If yes, please describe (breed, age)', validators=[Optional()])
    
    has_children = BooleanField('Are there children (under 12) in the house?', default=False)
    
    preferred_size = SelectField('Preferred Dog Size', 
                                 choices=[('Any', 'Any Size'), ('Small', 'Small'), ('Medium', 'Medium'), ('Large', 'Large')], 
                                 default='Any')
    preferred_age = SelectField('Preferred Dog Age', 
                                choices=[('Any', 'Any Age'), ('Puppy', 'Puppy (< 1 yr)'), ('Adult', 'Adult (1-7 yrs)'), ('Senior', 'Senior (7+ yrs)')], 
                                default='Any')
    preferred_energy = SelectField('Preferred Energy Level', 
                                   choices=[('Any', 'Any'), ('Low', 'Low (Couch Potato)'), ('Medium', 'Medium (Daily Walks)'), ('High', 'High (Active/Running)')], 
                                   default='Any')
    
    experience_level = SelectField('Your Dog Experience Level', 
                                   choices=[('First-time', 'First-time Owner'), ('Experienced', 'Experienced Owner')], 
                                   validators=[DataRequired()])
    
    reason = StringField('Why do you want to adopt a dog?', validators=[DataRequired(), Length(min=10)])
    submit = SubmitField('Submit Adoption Request')
