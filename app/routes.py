import io
import os

from flask import Blueprint, render_template, redirect, url_for, flash, request, send_file, session, jsonify, Response
from flask_login import login_required, current_user
from app.models import Campaign, Expense, Donation, Animal, Sponsor, Donor, AnimalExpense, AnimalNote, UploadedFile
from app.forms import CampaignForm, ExpenseForm, AnimalForm, SponsorForm, DonationForm, AnimalExpenseForm, AnimalNoteForm
from app import db
from app.storage import save_file
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta, timezone
from app import db, login_manager
IST = timezone(timedelta(hours=5, minutes=30))
IS_PRODUCTION = bool(os.environ.get("DATABASE_URI"))

main = Blueprint('main', __name__)
from sqlalchemy import func

@main.route("/")
def index():
    from flask import current_app
    from app.models import InstagramPost
    active_campaigns = sum(1 for c in Campaign.query.all() if c.status == 'Active' and c.title != 'General Fund')
    total_donations = db.session.query(func.sum(Donation.amount)).filter_by(payment_status='success').scalar() or 0.0
    total_animals = Animal.query.count()
    
    # Get 3 newest active campaigns for the featured section
    featured_campaigns = Campaign.query.filter(Campaign.is_complete == False, Campaign.title != 'General Fund').order_by(Campaign.date_created.desc()).limit(3).all()
    
    # Load scraped Instagram posts from DB (latest 6)
    ig_posts = InstagramPost.query.order_by(InstagramPost.scraped_at.desc()).limit(6).all()
    
    facebook_page_url = current_app.config.get('FACEBOOK_PAGE_URL', '#')
    instagram_url = current_app.config.get('INSTAGRAM_URL', '#')
    admin_email = current_app.config.get('ADMIN_EMAIL', '#')
    
    return render_template('index.html', title='Home', 
                           active_campaigns=active_campaigns, 
                           total_raised=total_donations, 
                           total_animals=total_animals,
                           featured_campaigns=featured_campaigns,
                           ig_posts=ig_posts,
                           facebook_page_url=facebook_page_url,
                           instagram_url=instagram_url,
                           admin_email=admin_email,
                           whatsapp_msg=current_app.config.get('USER_LANDING_WHATSAPP_MSG', ''))




@main.route("/public_campaigns")
def public_campaigns():
    page = request.args.get('page', 1, type=int)
    campaigns = Campaign.query.filter(Campaign.is_complete == False, Campaign.title != 'General Fund').order_by(Campaign.date_created.desc()).paginate(page=page, per_page=9)
    from flask import current_app
    return render_template('public_campaigns.html', title='Our Campaigns', campaigns=campaigns,
                           whatsapp_msg=current_app.config.get('USER_CAMPAIGNS_WHATSAPP_MSG', ''))

@main.route("/public_adoption")
def public_adoption():
    page = request.args.get('page', 1, type=int)
    # Show ALL animals available for adoption — multiple sponsors allowed
    animals = Animal.query.filter_by(is_available_for_adoption=True).order_by(Animal.date_added.desc()).paginate(page=page, per_page=12)
    from flask import current_app
    return render_template('public_adoption.html', title='Virtual Adoption', animals=animals,
                           whatsapp_msg=current_app.config.get('USER_ADOPTION_WHATSAPP_MSG', ''))

@main.route("/public_sponsor/<int:animal_id>", methods=['GET', 'POST'])
def public_sponsor_animal(animal_id):
    animal = Animal.query.get_or_404(animal_id)
    form = SponsorForm()
    
    if form.validate_on_submit():
        # Store Step 1 data in session
        session['sponsor_name'] = form.name.data
        session['sponsor_email'] = form.email.data
        session['sponsor_phone'] = form.phone.data
        session['sponsor_start_date'] = form.start_date.data.strftime('%Y-%m-%d')
        session['sponsor_period'] = form.period.data
        session['sponsor_animal_id'] = animal.id
        
        return redirect(url_for('main.public_sponsor_step2', animal_id=animal.id))
        
    from flask import current_app
    return render_template('public_sponsor_animal.html', title=f'Sponsor {animal.name}', animal=animal, form=form,
                           whatsapp_msg=current_app.config.get('USER_SPONSOR_WHATSAPP_MSG', ''))

@main.route("/public_sponsor_step2/<int:animal_id>", methods=['GET', 'POST'])
def public_sponsor_step2(animal_id):
    if not all(k in session for k in ['sponsor_name', 'sponsor_email', 'sponsor_start_date', 'sponsor_period', 'sponsor_animal_id']):
        flash("Session expired. Please start the sponsorship process again.", "danger")
        return redirect(url_for('main.public_sponsor_animal', animal_id=animal_id))
        
    animal = Animal.query.get_or_404(animal_id)
    if session['sponsor_animal_id'] != animal.id:
        return redirect(url_for('main.public_sponsor_animal', animal_id=animal.id))
        
    from app.forms import SponsorStep2Form
    form = SponsorStep2Form()
    
    if form.validate_on_submit():
        from app.models import VirtualAdoption
        # Upsert Sponsor
        email = session.get('sponsor_email')
        sponsor = Sponsor.query.filter_by(email=email).first()
        if not sponsor:
            sponsor = Sponsor(
                name=session.get('sponsor_name'),
                email=email,
                phone=session.get('sponsor_phone')
            )
            db.session.add(sponsor)
            db.session.flush()  # Get sponsor.id

        start_date = datetime.strptime(session.get('sponsor_start_date'), '%Y-%m-%d').date()
        days = int(session.get('sponsor_period'))
        end_date = start_date + timedelta(days=days)

        # ── Prevent duplicate adoption glitch ──
        # Check if this sponsor already has a pending or active adoption for the same animal
        existing = VirtualAdoption.query.filter_by(
            animal_id=animal.id,
            sponsor_id=sponsor.id,
            is_active=True
        ).filter(VirtualAdoption.payment_status.in_(['pending', 'success'])).first()

        if existing:
            flash(f'You already have an active or pending sponsorship for {animal.name}. Please wait for it to be processed.', 'warning')
            # Clear session
            for key in ['sponsor_name', 'sponsor_email', 'sponsor_phone', 'sponsor_start_date', 'sponsor_period', 'sponsor_animal_id']:
                session.pop(key, None)
            return redirect(url_for('main.public_adoption'))

        # Create a new VirtualAdoption record — does NOT block others from adopting
        adoption = VirtualAdoption(
            animal_id=animal.id,
            sponsor_id=sponsor.id,
            start_date=start_date,
            end_date=end_date,
            amount=animal.monthly_cost,
            payment_status='pending',
            payment_method=form.payment_method.data,
            payment_reference=form.payment_reference.data,
            is_active=True,
        )
        db.session.add(adoption)
        db.session.commit()

        # Clear session
        for key in ['sponsor_name', 'sponsor_email', 'sponsor_phone', 'sponsor_start_date', 'sponsor_period', 'sponsor_animal_id']:
            session.pop(key, None)

        flash(f'Thank you incredibly! Your payment details for sponsoring {animal.name} have been submitted. Your payment will be processed in a few business hours.', 'payment_success')
        return redirect(url_for('main.public_adoption'))
        
    from flask import current_app
    from upi_qr import generate_qr_base64
    upi_link, qr_base64 = generate_qr_base64(
        upi_id=current_app.config['UPI_ID'],
        name=current_app.config['ACCOUNT_NAME'],
        amount=animal.monthly_cost
    )
        
    return render_template('public_sponsor_step2.html', title=f'Complete Sponsorship for {animal.name}', animal=animal, form=form, amount=animal.monthly_cost, qr_base64=qr_base64)

@main.route("/public_animals")
def public_animals():
    page = request.args.get('page', 1, type=int)
    animals = Animal.query.order_by(Animal.date_added.desc()).paginate(page=page, per_page=12)
    from flask import current_app
    return render_template('public_animals.html', title='Sheltered Animals', animals=animals,
                           whatsapp_msg=current_app.config.get('USER_ANIMALS_WHATSAPP_MSG', ''))

@main.route("/top_donors")
def top_donors():
    from sqlalchemy import func
    top_donors_query = db.session.query(
        Donation.donor_name.label('name'), 
        Donation.donor_email.label('email'),
        func.max(Donation.is_anonymous).label('is_anonymous'),
        func.sum(Donation.amount).label('total')
    ).filter(Donation.payment_status == 'success') \
     .group_by(Donation.donor_email) \
     .order_by(func.sum(Donation.amount).desc()) \
     .limit(5).all()
     
    redacted_donors = []
    for donor in top_donors_query:
        if donor.is_anonymous:
            redacted_donors.append({
                'name': 'Anonymous',
                'email': 'anonymous-email',
                'total': donor.total
            })
        else:
            redacted_donors.append({
                'name': donor.name,
                'email': donor.email,
                'total': donor.total
            })
            
    from flask import current_app
    return render_template('public_top_donors.html', title='Top Donators', top_donors=redacted_donors,
                           whatsapp_msg=current_app.config.get('USER_TOP_DONORS_WHATSAPP_MSG', ''))

@main.route("/how_we_work")
def public_how_we_work():
    from flask import current_app
    return render_template('public_how_we_work.html', title='How We Work',
                           whatsapp_msg=current_app.config.get('USER_HOW_WE_WORK_WHATSAPP_MSG', ''))

@main.route("/material_donations")
def public_material_donations():
    from flask import current_app
    return render_template('public_material_donations.html', title='Material Donations',
                           whatsapp_msg=current_app.config.get('USER_MATERIAL_DONATIONS_WHATSAPP_MSG', ''))

from app.models import TripBooking
from app.forms import TripBookingForm

@main.route("/schedule_trip", methods=['GET', 'POST'])
def public_schedule_trip():
    form = TripBookingForm()
    if form.validate_on_submit():
        booking = TripBooking(
            school_name=form.school_name.data,
            contact_email=form.contact_email.data,
            preferred_date=form.preferred_date.data,
            status='Pending'
        )
        db.session.add(booking)
        db.session.commit()
        return redirect(url_for('main.public_trip_success', trip_id=booking.id))
        
    from flask import current_app
    return render_template('public_schedule_trip.html', title='Schedule a Trip', form=form,
                           whatsapp_msg=current_app.config.get('USER_SCHEDULE_TRIP_WHATSAPP_MSG', ''))

@main.route("/schedule_trip/success/<int:trip_id>")
def public_trip_success(trip_id):
    booking = TripBooking.query.get_or_404(trip_id)
    return render_template('public_trip_success.html', title='Booking Received', booking=booking)

@main.route("/admin/trips")
@login_required
def admin_trips():
    # Fetch all trips and optionally sort them if needed, but for Kanban we just pass them all
    trips = TripBooking.query.order_by(TripBooking.created_at.desc()).all()
    return render_template('admin_trips.html', title='Trip Bookings', trips=trips, now=datetime.now(IST).date())

@main.route("/admin/trip/<int:trip_id>/status", methods=['POST'])
@login_required
def update_trip_status(trip_id):
    trip = TripBooking.query.get_or_404(trip_id)
    new_status = request.form.get('status')
    if new_status in ['Pending', 'Approved', 'Completed', 'Rejected']:
        trip.status = new_status
        db.session.commit()
        
        # Prepare Email details for Frontend to open in Gmail
        formatted_date = trip.preferred_date.strftime('%B %d, %Y')
        
        if new_status == 'Completed':
            subject = "Thank You for Visiting SSO NGO 💛"
            text_body = f"Hello,\n\nWe’re so happy to share that your visit on {formatted_date} has been successfully marked as Completed.\n\nIt was truly a pleasure hosting you and your group. We hope the experience with our rescued animals sparked empathy, learning, and a few unforgettable smiles along the way.\n\nThank you for choosing to spend your time with us and for being a part of our mission.\n\nWith gratitude,\nTeam SSO NGO"
            
            # Send the separate certificate email directly from backend
            try:
                from app.email_sender import send_email
                from app.utils import generate_certificate_pdf
                
                cert_subject = "Your Visit Certificate - SSO NGO"
                cert_body = f"Hello,\n\nThank you again for visiting us on {formatted_date}.\n\nPlease find your official Visit Certificate attached to this email as a token of our appreciation!\n\nWarm regards,\nTeam SSO NGO"
                
                context = {
                    'visitor_name': trip.school_name,
                    'visit_date': formatted_date,
                    'certificate_id': f"TV{trip.id:04d}"
                }
                pdf_bytes = generate_certificate_pdf('certificate_trip_visit', context)
                attachment_name = f"Visit_Certificate_{trip.id}.pdf"
                
                send_email(trip.contact_email, cert_subject, cert_body, attachment_data=pdf_bytes, attachment_name=attachment_name)
            except Exception as e:
                print(f"Failed to send trip certificate email: {e}")
                
        elif new_status == 'Rejected':
            subject = "Update on Your Trip Request"
            text_body = f"Hello,\n\nThank you for your interest in visiting SSO NGO.\n\nWe regret to inform you that your booking request for {formatted_date} could not be accommodated at this time. This may be due to scheduling limitations or capacity constraints.\n\nWe truly appreciate your understanding and would love to welcome you on another available date. Please feel free to reach out to reschedule — we’d be happy to help.\n\nWarm regards,\nTeam SSO NGO"
        elif new_status == 'Approved':
            subject = "Your Visit is Confirmed! 🐾"
            text_body = f"Hello,\n\nGreat news! Your trip booking for {formatted_date} has been approved.\n\nWe’re excited to welcome you to the sanctuary. Our team is looking forward to introducing your group to our rescued animals and sharing an enriching, compassion-filled experience.\n\nIf you need any assistance before your visit, we’re just a reply away.\n\nSee you soon,\nTeam SSO NGO"
        elif new_status == 'Pending':
            subject = "Booking Request Received"
            text_body = f"Hello,\n\nThank you for submitting your visit request for {formatted_date}.\n\nYour booking is currently marked as Pending while we review availability and arrangements. We’ll update you shortly with confirmation.\n\nWe truly appreciate your interest in visiting SSO NGO and look forward to hosting you.\n\nWarmly,\nTeam SSO NGO"
        else:
            subject = f"Trip Booking Update"
            text_body = f"Your trip booking for {formatted_date} has been updated to: {new_status}."
        
        return {
            'success': True, 
            'message': f'Trip status updated to {new_status}',
            'email': {
                'to': trip.contact_email,
                'subject': subject,
                'body': text_body
            }
        }
    return {'success': False, 'message': 'Invalid status'}, 400

@main.route("/donate")
def public_donate_direct():
    """Shortcut: find or create General Fund campaign and redirect to the donation form."""
    general_fund = Campaign.query.filter_by(title='General Fund').first()
    if not general_fund:
        general_fund = Campaign(
            title="General Fund",
            description="Unrestricted donations not tied to a specific campaign.",
            category="General",
            target_amount=1000000.0,
            is_complete=False
        )
        db.session.add(general_fund)
        db.session.commit()
    return redirect(url_for('main.public_record_donation', campaign_id=general_fund.id))

@main.route("/public_donate/<int:campaign_id>", methods=['GET', 'POST'])
def public_record_donation(campaign_id):
    campaign = Campaign.query.get_or_404(campaign_id)
    form = DonationForm()
    
    # Pre-configure hardcoded hidden choices for the WTForm payload validation
    form.campaign_id.choices = [(campaign.id, campaign.title)]
    
    if form.validate_on_submit():
        donor_name = form.donor_name.data
        donor_email = form.donor_email.data
        
        # Store Step 1 data in session
        session['donation_amount'] = form.amount.data
        session['donation_donor_name'] = donor_name
        session['donation_donor_email'] = donor_email
        session['donation_is_anonymous'] = form.is_anonymous.data
        session['donation_campaign_id'] = campaign.id
        
        return redirect(url_for('main.public_donate_step2', campaign_id=campaign.id))
        
    elif request.method == 'GET':
        form.campaign_id.data = campaign.id
        form.payment_status.data = 'pending'
        form.payment_reference.data = 'Public Web Pledge'
        
    from flask import current_app
    return render_template('public_record_donation.html', title=f'Donate to {campaign.title}', campaign=campaign, form=form,
                           whatsapp_msg=current_app.config.get('USER_DONATE_WHATSAPP_MSG', ''))

@main.route("/public_donate_step2/<int:campaign_id>", methods=['GET', 'POST'])
def public_donate_step2(campaign_id):
    # Verify session data exists
    if not all(k in session for k in ['donation_amount', 'donation_donor_name', 'donation_donor_email', 'donation_campaign_id']):
        flash("Session expired or invalid flow. Please start your donation again.", "danger")
        return redirect(url_for('main.public_record_donation', campaign_id=campaign_id))
        
    campaign = Campaign.query.get_or_404(campaign_id)
    # Ensure they are on the right campaign's step 2
    if session['donation_campaign_id'] != campaign.id:
        return redirect(url_for('main.public_record_donation', campaign_id=campaign.id))
        
    from app.forms import DonationStep2Form
    form = DonationStep2Form()
    
    if form.validate_on_submit():
        # Retrieve from session
        amount = session.get('donation_amount')
        donor_name = session.get('donation_donor_name')
        donor_email = session.get('donation_donor_email')
        is_anonymous = session.get('donation_is_anonymous')
        
        donation = Donation(
            campaign_id=campaign.id,
            amount=amount,
            donor_name=donor_name,
            donor_email=donor_email,
            is_anonymous=is_anonymous,
            payment_status='pending', # Always force pending for public requests
            payment_method=form.payment_method.data,
            payment_reference=form.payment_reference.data
        )
        db.session.add(donation)
        db.session.commit()
        
        # Clear specific session keys
        for key in ['donation_amount', 'donation_donor_name', 'donation_donor_email', 'donation_is_anonymous', 'donation_campaign_id']:
            session.pop(key, None)
            
        flash(f'Thank you for your generosity! Your pledge of ₹{amount} to {campaign.title} has been recorded. Your payment will be processed in a few business hours.', 'payment_success')
        return redirect(url_for('main.public_campaigns'))
        
    from flask import current_app
    from upi_qr import generate_qr_base64
    amount = session.get('donation_amount')
    upi_link, qr_base64 = generate_qr_base64(
        upi_id=current_app.config['UPI_ID'],
        name=current_app.config['ACCOUNT_NAME'],
        amount=amount
    )
        
    return render_template('public_donate_step2.html', title=f'Complete Donation to {campaign.title}', campaign=campaign, form=form, amount=amount, qr_base64=qr_base64)

@main.route("/admin/scrape-instagram", methods=['POST'])
@login_required
def admin_scrape_instagram():
    """Scraping is no longer run from the web server — redirect with usage instructions."""
    flash(
        'Scraping cannot run from the hosted server. '
        'To update the Instagram feed, run <strong>local_scraper_server.py</strong> on your PC '
        'and then open <strong>admin_scraper.html</strong> to trigger the scrape.',
        'warning'
    )
    return redirect(url_for('main.dashboard'))


@main.route("/dashboard")
@login_required
def dashboard():
    from app.models import ScrapeLog, InstagramPost
    campaigns_count = Campaign.query.filter(Campaign.title != 'General Fund').count()
    active_campaigns = sum(1 for c in Campaign.query.all() if c.status == 'Active' and c.title != 'General Fund')
    donations_count = Donation.query.count()
    total_raised = sum(c.total_raised for c in Campaign.query.all())
    
    # Scrape status
    scrape_log = ScrapeLog.query.filter_by(platform='instagram').first()
    ig_post_count = InstagramPost.query.count()

    
    return render_template('dashboard.html', title='Dashboard', 
                           campaigns_count=campaigns_count,
                           active_campaigns=active_campaigns,
                           donations_count=donations_count,
                           total_raised=total_raised,
                           scrape_log=scrape_log,
                           ig_post_count=ig_post_count)


@main.route("/campaigns")
@login_required
def campaigns():
    page = request.args.get('page', 1, type=int)
    campaigns = Campaign.query.filter(Campaign.title != 'General Fund').order_by(Campaign.date_created.desc()).paginate(page=page, per_page=10)
    return render_template('campaigns.html', title='Manage Campaigns', campaigns=campaigns)

@main.route("/campaign/new", methods=['GET', 'POST'])
@login_required
def new_campaign():
    form = CampaignForm()
    if form.validate_on_submit():
        image_id = 'default_campaign.jpg'
        if form.image.data:
            file = form.image.data
            file_data = file.read()
            file.seek(0)
            if IS_PRODUCTION:
                import cloudinary.uploader
                result = cloudinary.uploader.upload(
                    io.BytesIO(file_data),
                    folder="sso_ngo",
                    resource_type="image",
                    use_filename=True,
                    unique_filename=True,
                    overwrite=False,
                )
                image_id = result["secure_url"]
            else:
                uploaded_file = UploadedFile(
                    filename=secure_filename(file.filename),
                    data=file_data,
                    mimetype=file.mimetype,
                )
                db.session.add(uploaded_file)
                db.session.flush()
                image_id = str(uploaded_file.id)

        campaign = Campaign(title=form.title.data, 
                            description=form.description.data,
                            category=form.category.data,
                            target_amount=form.target_amount.data,
                            deadline=form.deadline.data,
                            image_file=image_id)
        db.session.add(campaign)
        db.session.commit()
        flash('Campaign created successfully!', 'success')
        return redirect(url_for('main.campaigns'))
    return render_template('create_campaign.html', title='New Campaign', form=form)

@main.route("/campaign/<int:campaign_id>")
@login_required
def view_campaign(campaign_id):
    campaign = Campaign.query.get_or_404(campaign_id)
    return render_template('view_campaign.html', title=campaign.title, campaign=campaign)

@main.route("/campaign/<int:campaign_id>/edit", methods=['GET', 'POST'])
@login_required
def edit_campaign(campaign_id):
    campaign = Campaign.query.get_or_404(campaign_id)
    if campaign.status in ['Completed', 'Closed']:
        flash('This campaign is completed or closed and cannot be edited.', 'danger')
        return redirect(url_for('main.campaigns'))
        
    form = CampaignForm()
    if form.validate_on_submit():
        if form.image.data:
            file = form.image.data
            file_data = file.read()
            file.seek(0)
            if IS_PRODUCTION:
                import cloudinary.uploader
                result = cloudinary.uploader.upload(
                    io.BytesIO(file_data),
                    folder="sso_ngo",
                    resource_type="image",
                    use_filename=True,
                    unique_filename=True,
                    overwrite=False,
                )
                campaign.image_file = result["secure_url"]
            else:
                uploaded_file = UploadedFile(
                    filename=secure_filename(file.filename),
                    data=file_data,
                    mimetype=file.mimetype,
                )
                db.session.add(uploaded_file)
                db.session.flush()
                campaign.image_file = str(uploaded_file.id)

        campaign.title = form.title.data
        campaign.description = form.description.data
        campaign.category = form.category.data
        campaign.target_amount = form.target_amount.data
        campaign.deadline = form.deadline.data
        campaign.is_complete = form.is_complete.data
        db.session.commit()
        flash('Campaign updated successfully!', 'success')
        return redirect(url_for('main.campaigns'))
    elif request.method == 'GET':
        form.title.data = campaign.title
        form.description.data = campaign.description
        form.category.data = campaign.category
        form.target_amount.data = campaign.target_amount
        form.deadline.data = campaign.deadline
        form.is_complete.data = campaign.is_complete
    return render_template('edit_campaign.html', title='Edit Campaign', form=form, campaign=campaign)

@main.route("/expenses")
@login_required
def expenses():
    page = request.args.get('page', 1, type=int)
    expenses = Expense.query.order_by(Expense.date.desc()).paginate(page=page, per_page=10)
    return render_template('expenses.html', title='Manage Expenses', expenses=expenses)

@main.route("/expense/new", methods=['GET', 'POST'])
@login_required
def new_expense():
    form = ExpenseForm()
    # Populate campaign choices dynamically, excluding General Fund since it shouldn't have specific campaigns tied
    form.campaign_id.choices = [(c.id, c.title) for c in Campaign.query.filter(Campaign.title != 'General Fund').order_by('title')]
    
    if form.validate_on_submit():
        bill_id = None
        if form.bill_file.data:
            bill_id = save_file(form.bill_file.data)

        expense = Expense(amount=form.amount.data,
                          description=form.description.data,
                          date=form.date.data,
                          campaign_id=form.campaign_id.data,
                          bill_file=bill_id)
        db.session.add(expense)
        db.session.commit()
        flash('Expense logged successfully!', 'success')
        return redirect(url_for('main.expenses'))
        
    # If a campaign_id is provided in the query string, pre-select it
    preselected_campaign = request.args.get('campaign_id', type=int)
    if preselected_campaign and request.method == 'GET':
        form.campaign_id.data = preselected_campaign
        
    return render_template('create_expense.html', title='Log Expense', form=form)



@main.route("/virtual-adoption")
@login_required
def virtual_adoption():
    from app.models import VirtualAdoption
    # Auto-expire VirtualAdoption records whose end_date has passed
    today = datetime.now(IST).date()
    expired = VirtualAdoption.query.filter(
        VirtualAdoption.is_active == True,
        VirtualAdoption.payment_status == 'success',
        VirtualAdoption.end_date < today
    ).all()
    for va in expired:
        va.is_active = False
    # Also sync animal.is_sponsored flag
    for va in expired:
        if va.animal and va.animal.active_adoption_count == 0:
            va.animal.is_sponsored = False
    db.session.commit()

    page = request.args.get('page', 1, type=int)
    animals = Animal.query.filter_by(is_available_for_adoption=True).order_by(Animal.date_added.desc()).paginate(page=page, per_page=12)
    return render_template('virtual_adoption.html', title='Virtual Adoption', animals=animals)

@main.route("/virtual-adoption/toggle", methods=['GET', 'POST'])
@login_required
def add_to_virtual_adoption():
    if request.method == 'POST':
        animal_id = request.form.get('animal_id', type=int)
        animal = Animal.query.get_or_404(animal_id)
        
        if animal.is_available_for_adoption:
            animal.is_available_for_adoption = False
            status_text = "removed from"
        else:
            monthly_cost = request.form.get('monthly_cost', type=float)
            if not monthly_cost or monthly_cost <= 0:
                flash(f'Please provide a valid monthly cost for {animal.name}.', 'danger')
                return redirect(url_for('main.add_to_virtual_adoption'))
            animal.is_available_for_adoption = True
            animal.monthly_cost = monthly_cost
            status_text = "now available for"
            
        db.session.commit()
        flash(f'{animal.name} is {status_text} Virtual Adoption!', 'success')
        return redirect(url_for('main.add_to_virtual_adoption'))
        
    page = request.args.get('page', 1, type=int)
    # Show all animals so admins can manage the virtual adoption roster
    animals = Animal.query.order_by(Animal.date_added.desc()).paginate(page=page, per_page=12)
    return render_template('add_to_virtual_adoption.html', title='Manage Virtual Adoption Roster', animals=animals)

@main.route("/animals")
@login_required
def animals():
    page = request.args.get('page', 1, type=int)
    animals_list = Animal.query.order_by(Animal.date_added.desc()).paginate(page=page, per_page=10)
    return render_template('animals.html', title='Manage Animals', animals=animals_list)

@main.route("/animal/new", methods=['GET', 'POST'])
@login_required
def new_animal():
    form = AnimalForm()

    if form.validate_on_submit():
        uploaded_file = None

        if form.image.data:
            file = form.image.data
            file_data = file.read()
            if len(file_data) > 5 * 1024 * 1024:
                flash("File too large (max 5MB)", 'danger')
                return redirect(url_for('main.new_animal'))
            file.seek(0)
            if IS_PRODUCTION:
                import cloudinary.uploader
                result = cloudinary.uploader.upload(
                    io.BytesIO(file_data),
                    folder="sso_ngo",
                    resource_type="image",
                    use_filename=True,
                    unique_filename=True,
                    overwrite=False,
                )
                uploaded_file = result["secure_url"]
            else:
                uploaded_file = UploadedFile(
                    filename=secure_filename(file.filename),
                    data=file_data,
                    mimetype=file.mimetype,
                )
                db.session.add(uploaded_file)
                db.session.flush()
                uploaded_file = str(uploaded_file.id)

        animal = Animal(
            name=form.name.data,
            description=form.description.data,
            medical_history=form.medical_history.data,
            location_found=form.location_found.data,
            monthly_cost=form.monthly_cost.data if form.monthly_cost.data else 0.0,
            is_available_for_adoption=False,
            is_physically_adoptable=False,
            image_file=uploaded_file if uploaded_file else None
        )

        db.session.add(animal)
        db.session.commit()

        flash('Animal added successfully!', 'success')
        return redirect(url_for('main.animals'))

    return render_template('create_animal.html', title='Add Animal', form=form)

@main.route("/animal/<int:animal_id>/edit", methods=['GET', 'POST'])
@login_required
def edit_animal(animal_id):
    animal = Animal.query.get_or_404(animal_id)
    form = AnimalForm()
    
    if form.validate_on_submit():
        if form.image.data:
            file = form.image.data
            file_data = file.read()
            if len(file_data) > 5 * 1024 * 1024:
                flash("File too large (max 5MB)", 'danger')
                return redirect(url_for('main.edit_animal', animal_id=animal.id))
            file.seek(0)
            if IS_PRODUCTION:
                import cloudinary.uploader
                result = cloudinary.uploader.upload(
                    io.BytesIO(file_data),
                    folder="sso_ngo",
                    resource_type="image",
                    use_filename=True,
                    unique_filename=True,
                    overwrite=False,
                )
                animal.image_file = result["secure_url"]
            else:
                uploaded_file = UploadedFile(
                    filename=secure_filename(file.filename),
                    data=file_data,
                    mimetype=file.mimetype,
                )
                db.session.add(uploaded_file)
                db.session.flush()
                animal.image_file = str(uploaded_file.id)
            
        animal.name = form.name.data
        animal.description = form.description.data
        animal.medical_history = form.medical_history.data
        animal.location_found = form.location_found.data
        animal.monthly_cost = form.monthly_cost.data if form.monthly_cost.data else 0.0
        db.session.commit()
        flash('Animal profile updated successfully!', 'success')
        return redirect(url_for('main.view_animal', animal_id=animal.id))
    elif request.method == 'GET':
        form.name.data = animal.name
        form.description.data = animal.description
        form.medical_history.data = animal.medical_history
        form.location_found.data = animal.location_found
        form.monthly_cost.data = animal.monthly_cost
        
    return render_template('create_animal.html', title='Edit Animal', form=form)

@main.route("/animal/<int:animal_id>/sponsor", methods=['GET', 'POST'])
@login_required
def sponsor_animal(animal_id):
    animal = Animal.query.get_or_404(animal_id)
    form = SponsorForm()
    
    if form.validate_on_submit():
        from app.models import VirtualAdoption
        # Upsert sponsor
        sponsor = Sponsor.query.filter_by(email=form.email.data).first()
        if not sponsor:
            sponsor = Sponsor(name=form.name.data, email=form.email.data, phone=form.phone.data)
            db.session.add(sponsor)
            db.session.flush()  # Get sponsor.id

        start_date = form.start_date.data
        days = int(form.period.data)
        end_date = start_date + timedelta(days=days)

        adoption = VirtualAdoption(
            animal_id=animal.id,
            sponsor_id=sponsor.id,
            start_date=start_date,
            end_date=end_date,
            amount=animal.monthly_cost,
            payment_status='success',   # Admin-recorded = already verified
            payment_method='Admin Entry',
            payment_reference='Recorded by Admin',
            is_active=True,
        )
        db.session.add(adoption)
        animal.is_sponsored = True
        db.session.commit()

        flash(f'{animal.name} has been successfully sponsored by {sponsor.name}!', 'success')
        return redirect(url_for('main.virtual_adoption'))

    return render_template('sponsor_animal.html', title=f'Sponsor {animal.name}', animal=animal, form=form)

@main.route("/donations")
@login_required
def donations():
    page = request.args.get('page', 1, type=int)
    donations = Donation.query.order_by(Donation.timestamp.desc()).paginate(page=page, per_page=15)
    return render_template('donations.html', title='Manage Donations', donations=donations)

@main.route("/donation/record", methods=['GET', 'POST'])
@login_required
def record_donation():
    form = DonationForm()
    # Filter only active campaigns
    active_campaigns = [c for c in Campaign.query.order_by('title') if c.status not in ['Completed', 'Closed']]
    choices = [(c.id, c.title) for c in active_campaigns]
    choices.append((0, 'None'))
    form.campaign_id.choices = choices
    
    if form.validate_on_submit():
        campaign_id = form.campaign_id.data
        if campaign_id == 0:
            campaign_id = None # Set to None for DB if optional, but it's a foreign key. Wait, Campaign Foreign Key is NOT nullable in Donation model. We need a general campaign or we need to make it nullable. 
            
            # Let's check models.py: campaign_id = db.Column(db.Integer, db.ForeignKey('campaigns.id'), nullable=False)
            # Since it's nullable=False, we MUST have a campaign. If None is selected, we either need a dummy "General Fund" campaign, or we need to alter the DB schema to make campaign_id nullable.
            # Usually, general donations go to a default "General Fund" campaign.
            # Let's check if there is a 'General Fund'. If not, we will create one on the fly.
            general_fund = Campaign.query.filter_by(title='General Fund').first()
            if not general_fund:
                general_fund = Campaign(
                    title="General Fund",
                    description="Unrestricted offline donations not tied to a specific campaign.",
                    category="General",
                    target_amount=1000000.0,
                    is_complete=False
                )
                db.session.add(general_fund)
                db.session.flush()
            campaign_id = general_fund.id
            
            # Form validation override for None
            if form.payment_status.data != 'offline':
                flash("If 'None' is selected for Campaign, the Payment Status MUST be 'OFFLINE MONETARY DONATION'.", "danger")
                return render_template('record_donation.html', title='Record External Donation', form=form)
        else:
            if form.payment_status.data == 'offline':
                flash("OFFLINE MONETARY DONATION can only be selected when Campaign is 'None'. Please select Pending, Success, or Failed.", "danger")
                return render_template('record_donation.html', title='Record External Donation', form=form)
            
        donor_email = form.donor_email.data
        donor_name = form.donor_name.data
        phone = None
        
        if form.is_anonymous.data:
            anon_count = Donor.query.filter(Donor.email.like("anonymous_donation_%")).count() + 1
            donor_email = f"anonymous_donation_{anon_count}@sso.org" # Need valid email format for DB/forms optionally
            donor_name = f"Anonymous Donor {anon_count}"
            phone = "1"
        elif not donor_email or not donor_name:
            flash('Full Name and Email Address are required for non-anonymous donations.', 'danger')
            return render_template('record_donation.html', title='Record External Donation', form=form)

        # Force offline donations to save as 'success' so they aren't pending
        final_payment_status = 'success' if form.payment_status.data == 'offline' else form.payment_status.data

        donation = Donation(donor_name=donor_name,
                            donor_email=donor_email,
                            amount=form.amount.data,
                            payment_status=final_payment_status,
                            payment_method='Cash' if form.payment_status.data == 'offline' else None,
                            payment_reference=form.payment_reference.data,
                            campaign_id=campaign_id)
        db.session.add(donation)
        
        # Upsert Donor
        donor = Donor.query.get(donor_email)
        if not donor:
            donor = Donor(email=donor_email, name=donor_name, phone=phone)
            db.session.add(donor)
            
        db.session.commit()
        flash('Offline/Manual donation recorded successfully!', 'success')
        return redirect(url_for('main.donations'))
        
    preselected_campaign = request.args.get('campaign_id', type=int)
    if preselected_campaign and request.method == 'GET':
        form.campaign_id.data = preselected_campaign
        
    return render_template('record_donation.html', title='Record External Donation', form=form)

@main.route("/donations/verify_payments")
@login_required
def verify_payments():
    from app.models import VirtualAdoption
    # Fetch all pending campaign donations
    pending_donations = Donation.query.filter_by(payment_status='pending').order_by(Donation.timestamp.desc()).all()
    # Fetch all pending virtual adoptions
    pending_adoptions = VirtualAdoption.query.filter_by(payment_status='pending', is_active=True).order_by(VirtualAdoption.created_at.desc()).all()
    return render_template('admin_verify_payments.html', title='Verify Payments', donations=pending_donations, sponsorships=pending_adoptions)

@main.route("/donations/verify_payments/api/count")
@login_required
def verify_payments_count_api():
    """AJAX endpoint for auto-polling pending payments count."""
    from app.models import VirtualAdoption
    pending_donations_count = Donation.query.filter_by(payment_status='pending').count()
    pending_adoptions_count = VirtualAdoption.query.filter_by(payment_status='pending', is_active=True).count()
    return jsonify({
        'donations': pending_donations_count,
        'adoptions': pending_adoptions_count,
        'total': pending_donations_count + pending_adoptions_count
    })

@main.route("/payments")
@login_required
def successful_payments():
    from app.models import VirtualAdoption
    all_donations = Donation.query.order_by(Donation.timestamp.desc()).all()
    all_adoptions = VirtualAdoption.query.order_by(VirtualAdoption.created_at.desc()).all()
    return render_template('admin_payments.html', title='Payment Ledger', donations=all_donations, sponsorships=all_adoptions)

@main.route("/donation/<int:donation_id>/verify", methods=['POST'])
@login_required
def verify_donation(donation_id):
    """Admin endpoint to manually transition a pending donation to success or failure"""
    donation = Donation.query.get_or_404(donation_id)
    action = request.form.get('action') # 'approve' or 'reject'
    
    if action == 'approve':
        donation.payment_status = 'success'
        with db.session.no_autoflush:
            if donation.campaign and donation.campaign.title != 'General Fund' and donation.campaign.total_raised >= donation.campaign.target_amount:
                donation.campaign.is_complete = True
                flash(f"Donation #{donation.id} approved. Campaign target reached, marked as Completed!", "success")
            else:
                flash(f"Donation #{donation.id} successfully approved.", "success")
            
        from app.email_sender import send_email
        from app.utils import generate_certificate_pdf, generate_receipt_pdf
        
        subject = "Thank You! Your Donation Has Been Verified"
        campaign_name = donation.campaign.title if donation.campaign else 'General Fund'
        payment_date = donation.timestamp.strftime('%B %d, %Y') if donation.timestamp else 'recently'
        text_body = f"Dear {donation.donor_name},\n\nWe are overjoyed to let you know that your generous donation of ₹{donation.amount} for the '{campaign_name}', paid on {payment_date}, has been successfully processed and verified.\n\nYour support means the world to us and the animals we are fighting for every single day. Thank you for your immense kindness!\n\nWarmest regards,\nThe SSO NGO Rescue Team"
        
        # Generate the correct certificate
        pdf_bytes = None
        attachment_name = f"Donation_Certificate_{donation.id}.pdf"
        
        context = {
            'donor_name': donation.donor_name,
            'amount': f"{donation.amount:,.2f}",
            'donation_date': payment_date,
            'certificate_id': f"{donation.id:06d}"
        }
        
        if donation.campaign and donation.campaign.title != 'General Fund':
            context['campaign_name'] = donation.campaign.title
            pdf_bytes = generate_certificate_pdf('certificate_campaign', context)
        else:
            pdf_bytes = generate_certificate_pdf('certificate_general', context)

        receipt_context = {
            'receipt_type': 'Donation',
            'receipt_id': f'DON-{donation.id:06d}',
            'name': donation.donor_name,
            'email': donation.donor_email,
            'amount': f'{donation.amount:,.2f}',
            'target': campaign_name,
            'method': donation.payment_method or 'N/A',
            'reference': donation.payment_reference or 'N/A',
            'date': payment_date,
        }
        receipt_pdf = generate_receipt_pdf(receipt_context)

        attachments = []
        if pdf_bytes:
            attachments.append({'data': pdf_bytes, 'name': attachment_name})
        if receipt_pdf:
            attachments.append({'data': receipt_pdf, 'name': f"Receipt_DON_{donation.id}.pdf"})

        send_email(donation.donor_email, subject, text_body, attachments=attachments)
    elif action == 'reject':
        donation.payment_status = 'failed'
        # Revert campaign total if needed (not needed since total_raised uses property)
        flash(f"Donation #{donation.id} was rejected.", "warning")
        
    db.session.commit()
    return redirect(url_for('main.verify_payments'))

@main.route("/sponsor/<int:adoption_id>/verify", methods=['POST'])
@login_required
def verify_sponsorship(adoption_id):
    """Admin endpoint to verify a VirtualAdoption payment"""
    from app.models import VirtualAdoption
    adoption = VirtualAdoption.query.get_or_404(adoption_id)
    animal = adoption.animal
    action = request.form.get('action')

    if action == 'approve':
        adoption.payment_status = 'success'
        adoption.is_active = True
        # Keep animal.is_sponsored True as long as at least one active adoption exists
        if animal:
            animal.is_sponsored = True
        flash(f"Sponsorship payment for {animal.name if animal else 'animal'} approved. Adoption activated!", "success")

        from app.email_sender import send_email
        from app.utils import generate_certificate_pdf, generate_receipt_pdf

        if adoption.sponsor:
            subject = f"Thank You! Your Virtual Sponsorship for {animal.name} is Active"
            payment_date = adoption.start_date.strftime('%B %d, %Y') if adoption.start_date else 'recently'
            text_body = (
                f"Dear {adoption.sponsor.name},\n\nWe are thrilled to confirm that your sponsorship payment of "
                f"\u20b9{adoption.amount} for {animal.name}, paid on {payment_date}, has been successfully verified! "
                f"Your virtual adoption is now fully active.\n\nYour ongoing commitment ensures that {animal.name} "
                f"will receive the best possible medical attention, shelter, and love. Thank you so much for being "
                f"their guardian angel.\n\nWith boundless gratitude,\nThe SSO NGO Rescue Team"
            )
            context = {
                'sponsor_name': adoption.sponsor.name,
                'animal_name': f"Guardian of {animal.name}",
                'start_date': payment_date,
                'certificate_id': f"VA{adoption.id:04d}"
            }
            pdf_bytes = generate_certificate_pdf('certificate_virtual_adoption', context)
            attachment_name = f"{animal.name}_Adoption_Certificate.pdf"

            receipt_context = {
                'receipt_type': 'Virtual Adoption',
                'receipt_id': f'ADO-{adoption.id:06d}',
                'name': adoption.sponsor.name,
                'email': adoption.sponsor.email,
                'amount': f'{adoption.amount:,.2f}',
                'target': f'Sponsoring {animal.name}',
                'animal_name': animal.name,
                'animal_id': animal.id,
                'method': adoption.payment_method or 'N/A',
                'reference': adoption.payment_reference or 'N/A',
                'date': payment_date,
            }
            receipt_pdf = generate_receipt_pdf(receipt_context)

            attachments = []
            if pdf_bytes:
                attachments.append({'data': pdf_bytes, 'name': attachment_name})
            if receipt_pdf:
                attachments.append({'data': receipt_pdf, 'name': f"Receipt_ADO_{adoption.id}.pdf"})

            send_email(adoption.sponsor.email, subject, text_body, attachments=attachments)

    elif action == 'reject':
        adoption.payment_status = 'failed'
        adoption.is_active = False
        flash(f"Sponsorship payment for {animal.name if animal else 'animal'} was rejected.", "warning")

    db.session.commit()
    return redirect(url_for('main.verify_payments'))

# ── Payment Receipt Download ────────────────────────────────────────────────
@main.route("/receipt/donation/<int:donation_id>")
@login_required
def download_donation_receipt(donation_id):
    """Generate and serve a PDF receipt for an approved donation."""
    donation = Donation.query.get_or_404(donation_id)
    if donation.payment_status != 'success':
        flash('Receipt is only available for verified payments.', 'warning')
        return redirect(url_for('main.successful_payments'))

    from app.utils import generate_receipt_pdf
    campaign_name = donation.campaign.title if donation.campaign else 'General Fund'
    payment_date = donation.timestamp.strftime('%B %d, %Y') if donation.timestamp else 'N/A'
    context = {
        'receipt_type': 'Donation',
        'receipt_id': f'DON-{donation.id:06d}',
        'name': donation.donor_name,
        'email': donation.donor_email,
        'amount': f'{donation.amount:,.2f}',
        'target': campaign_name,
        'method': donation.payment_method or 'N/A',
        'reference': donation.payment_reference or 'N/A',
        'date': payment_date,
    }
    pdf_bytes = generate_receipt_pdf(context)
    if not pdf_bytes:
        flash('Error generating receipt PDF.', 'danger')
        return redirect(url_for('main.successful_payments'))
    return Response(
        pdf_bytes,
        mimetype='application/pdf',
        headers={'Content-Disposition': f'attachment; filename=Receipt_DON_{donation.id}.pdf'}
    )

@main.route("/receipt/adoption/<int:adoption_id>")
@login_required
def download_adoption_receipt(adoption_id):
    """Generate and serve a PDF receipt for an approved virtual adoption."""
    from app.models import VirtualAdoption
    adoption = VirtualAdoption.query.get_or_404(adoption_id)
    if adoption.payment_status != 'success':
        flash('Receipt is only available for verified payments.', 'warning')
        return redirect(url_for('main.successful_payments'))

    from app.utils import generate_receipt_pdf
    animal_name = adoption.animal.name if adoption.animal else 'Unknown'
    sponsor_name = adoption.sponsor.name if adoption.sponsor else 'Unknown'
    sponsor_email = adoption.sponsor.email if adoption.sponsor else 'N/A'
    payment_date = adoption.start_date.strftime('%B %d, %Y') if adoption.start_date else 'N/A'
    context = {
        'receipt_type': 'Virtual Adoption',
        'receipt_id': f'ADO-{adoption.id:06d}',
        'name': sponsor_name,
        'email': sponsor_email,
        'amount': f'{adoption.amount:,.2f}',
        'target': f'Sponsoring {animal_name}',
        'animal_name': animal_name,
        'animal_id': adoption.animal.id if adoption.animal else None,
        'method': adoption.payment_method or 'N/A',
        'reference': adoption.payment_reference or 'N/A',
        'date': payment_date,
    }
    pdf_bytes = generate_receipt_pdf(context)
    if not pdf_bytes:
        flash('Error generating receipt PDF.', 'danger')
        return redirect(url_for('main.successful_payments'))
    return Response(
        pdf_bytes,
        mimetype='application/pdf',
        headers={'Content-Disposition': f'attachment; filename=Receipt_ADO_{adoption.id}.pdf'}
    )

@main.route("/donors")
@login_required
def donors():
    page = request.args.get('page', 1, type=int)
    donors = Donor.query.order_by(Donor.first_donation_date.desc()).paginate(page=page, per_page=15)
    return render_template('donors.html', title='Manage Donors', donors=donors)

@main.route("/animal/<int:animal_id>", methods=['GET', 'POST'])
@login_required
def view_animal(animal_id):
    animal = Animal.query.get_or_404(animal_id)
    expense_form = AnimalExpenseForm()
    note_form = AnimalNoteForm()
    
    # Handle Note Submission
    if note_form.validate_on_submit() and 'submit_note' in request.form:
        note = AnimalNote(content=note_form.content.data, animal_id=animal.id)
        db.session.add(note)
        db.session.commit()
        flash('Note added successfully!', 'success')
        return redirect(url_for('main.view_animal', animal_id=animal.id))
        
    # Handle Expense Submission
    if expense_form.validate_on_submit() and 'submit_expense' in request.form:
        bill_id = None
        if expense_form.bill_file.data:
            bill_id = save_file(expense_form.bill_file.data)

        expense = AnimalExpense(amount=expense_form.amount.data,
                                description=expense_form.description.data,
                                date=expense_form.date.data,
                                animal_id=animal.id,
                                bill_file=bill_id)
        db.session.add(expense)
        db.session.commit()
        flash('Animal expense logged successfully!', 'success')
        return redirect(url_for('main.view_animal', animal_id=animal.id))
        
    return render_template('view_animal.html', title=animal.name, animal=animal, expense_form=expense_form, note_form=note_form)


# ──────────────────────────────────────────────────────────────────────────────
# QR GENERATOR (Admin)
# ──────────────────────────────────────────────────────────────────────────────

@main.route("/admin/qr-generator")
@login_required
def admin_qr_generator():
    animals_list = Animal.query.order_by(Animal.name).all()
    return render_template('admin_qr_generator.html', title='QR Generator', animals=animals_list)


@main.route("/admin/qr/<int:animal_id>")
@login_required
def generate_animal_qr(animal_id):
    """Returns a QR code PNG image for the given animal's public profile URL."""
    import qrcode
    import io as _io

    from flask import current_app
    animal = Animal.query.get_or_404(animal_id)
    base_url = current_app.config.get('BASE_URL', request.host_url.rstrip('/'))
    public_url = base_url + url_for('main.public_animal_profile', animal_id=animal.id)


    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )
    qr.add_data(public_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#1a1a2e", back_color="white")

    buf = _io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)

    return Response(
        buf.getvalue(),
        mimetype='image/png',
        headers={
            'Content-Disposition': f'inline; filename="qr_{animal.name.replace(" ", "_")}.png"',
            'Cache-Control': 'no-cache'
        }
    )


# ──────────────────────────────────────────────────────────────────────────────
# PUBLIC ANIMAL PROFILE (QR landing page)
# ──────────────────────────────────────────────────────────────────────────────

@main.route("/scan/<int:animal_id>")
def public_animal_profile(animal_id):
    """Public profile page for a specific animal — accessible via QR code scan."""
    animal = Animal.query.get_or_404(animal_id)
    from flask import current_app
    return render_template('public_animal_profile.html', title=animal.name, animal=animal,
                           whatsapp_msg=current_app.config.get('USER_ANIMAL_PROFILE_WHATSAPP_MSG', ''))


@main.route("/scan/<int:animal_id>/update-location", methods=['POST'])
def update_animal_location(animal_id):
    """Accepts JSON {lat, lng} from public user and overwrites animal's GPS coordinates."""
    animal = Animal.query.get_or_404(animal_id)
    data = request.get_json(silent=True)

    if not data or 'lat' not in data or 'lng' not in data:
        return jsonify({'success': False, 'message': 'Missing lat/lng fields.'}), 400

    try:
        lat = float(data['lat'])
        lng = float(data['lng'])
    except (ValueError, TypeError):
        return jsonify({'success': False, 'message': 'Invalid coordinates.'}), 400

    if not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
        return jsonify({'success': False, 'message': 'Coordinates out of valid range.'}), 400

    animal.latitude = lat
    animal.longitude = lng
    animal.location_update_time = datetime.now(IST)
    db.session.commit()

    return jsonify({'success': True, 'message': f'Location for {animal.name} updated successfully.'})


# ──────────────────────────────────────────────────────────────────────────────
# ADMIN ANIMAL LOCATION TRACKER
# ──────────────────────────────────────────────────────────────────────────────

@main.route("/admin/animal-locations")
@login_required
def admin_animal_locations():
    """Admin page showing all animals with GPS coordinates, sorted by most recently updated."""
    located_animals = (
        Animal.query
        .filter(Animal.latitude.isnot(None), Animal.longitude.isnot(None))
        .order_by(Animal.location_update_time.desc())
        .all()
    )
    return render_template('admin_animal_locations.html', title='Animal Location Tracker', animals=located_animals)


# ── Events ─────────────────────────────────────────────────────────

@main.route("/events")
def public_events():
    from app.models import Event
    from flask import current_app
    from datetime import datetime
    now = datetime.utcnow()
    published = Event.query.filter_by(is_published=True).order_by(Event.event_date.asc()).all()
    upcoming_events = [e for e in published if e.event_date >= now]
    past_events = list(reversed([e for e in published if e.event_date < now]))
    return render_template('public_events.html', title='SSO Events',
                           upcoming_events=upcoming_events,
                           past_events=past_events,
                           instagram_url=current_app.config.get('INSTAGRAM_URL', '#'),
                           whatsapp_msg=current_app.config.get('USER_EVENTS_WHATSAPP_MSG', ''))


@main.route("/events/social")
def public_events_social():
    from app.models import InstagramPost
    from flask import current_app
    ig_posts = InstagramPost.query.order_by(InstagramPost.scraped_at.desc()).limit(6).all()
    return render_template('public_events_social.html', title='#SSO Social Feed',
                           ig_posts=ig_posts,
                           facebook_page_url=current_app.config.get('FACEBOOK_PAGE_URL', '#'),
                           instagram_url=current_app.config.get('INSTAGRAM_URL', '#'),
                           whatsapp_msg=current_app.config.get('USER_EVENTS_SOCIAL_WHATSAPP_MSG', ''))


@main.route("/admin/events")
@login_required
def admin_events():
    from app.models import Event
    events = Event.query.order_by(Event.event_date.desc()).all()
    return render_template('admin_events.html', title='Events', events=events)


@main.route("/admin/events/create", methods=['GET', 'POST'])
@login_required
def admin_create_event():
    from app.models import Event
    from datetime import datetime
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        event_date_str = request.form.get('event_date', '')
        end_date_str = request.form.get('end_date', '')
        location = request.form.get('location', '').strip()
        image_file = request.form.get('image_file', '').strip()
        hashtag = request.form.get('hashtag', '').strip().lstrip('#')
        is_published = 'is_published' in request.form

        if not title or not description or not event_date_str:
            flash('Title, description, and date are required.', 'danger')
            return redirect(url_for('main.admin_create_event'))

        event_date = datetime.strptime(event_date_str, '%Y-%m-%dT%H:%M')
        end_date = datetime.strptime(end_date_str, '%Y-%m-%dT%H:%M') if end_date_str else None

        event = Event(
            title=title,
            description=description,
            event_date=event_date,
            end_date=end_date,
            location=location or None,
            image_file=image_file or None,
            hashtag=hashtag or None,
            is_published=is_published,
        )
        db.session.add(event)
        db.session.commit()
        flash(f'Event "{title}" created!', 'success')
        return redirect(url_for('main.admin_events'))

    return render_template('admin_event_form.html', title='New Event', event=None)


@main.route("/admin/events/<int:event_id>/edit", methods=['GET', 'POST'])
@login_required
def admin_edit_event(event_id):
    from app.models import Event
    from datetime import datetime
    event = Event.query.get_or_404(event_id)
    if request.method == 'POST':
        event.title = request.form.get('title', '').strip()
        event.description = request.form.get('description', '').strip()
        event_date_str = request.form.get('event_date', '')
        end_date_str = request.form.get('end_date', '')
        event.location = request.form.get('location', '').strip() or None
        event.image_file = request.form.get('image_file', '').strip() or None
        event.hashtag = request.form.get('hashtag', '').strip().lstrip('#') or None
        event.is_published = 'is_published' in request.form

        if not event.title or not event.description or not event_date_str:
            flash('Title, description, and date are required.', 'danger')
            return redirect(url_for('main.admin_edit_event', event_id=event_id))

        event.event_date = datetime.strptime(event_date_str, '%Y-%m-%dT%H:%M')
        event.end_date = datetime.strptime(end_date_str, '%Y-%m-%dT%H:%M') if end_date_str else None

        db.session.commit()
        flash(f'Event "{event.title}" updated!', 'success')
        return redirect(url_for('main.admin_events'))

    return render_template('admin_event_form.html', title='Edit Event', event=event)


@main.route("/admin/events/<int:event_id>/delete", methods=['POST'])
@login_required
def admin_delete_event(event_id):
    from app.models import Event
    event = Event.query.get_or_404(event_id)
    title = event.title
    db.session.delete(event)
    db.session.commit()
    flash(f'Event "{title}" deleted.', 'success')
    return redirect(url_for('main.admin_events'))


# ── Contact ────────────────────────────────────────────────────────

@main.route("/contact")
def public_contact():
    from flask import current_app
    return render_template('public_contact.html', title='Contact Us',
                           google_form_url=current_app.config.get('GOOGLE_FORM_URL'),
                           admin_email=current_app.config.get('ADMIN_EMAIL'),
                           facebook_page_url=current_app.config.get('FACEBOOK_PAGE_URL'),
                           instagram_url=current_app.config.get('INSTAGRAM_URL'),
                           whatsapp_msg=current_app.config.get('USER_CONTACT_WHATSAPP_MSG', ''))

# print()
# ── Physical Adoption ──────────────────────────────────────────────

@main.route("/physical-adoption", methods=['GET', 'POST'])
def public_physical_adoption():
    from app.forms import PhysicalAdoptionForm
    from app.models import PhysicalAdoptionRequest
    form = PhysicalAdoptionForm()
    
    if form.validate_on_submit():
        request_record = PhysicalAdoptionRequest(
            full_name=form.full_name.data,
            email=form.email.data,
            phone=form.phone.data,
            address=form.address.data,
            housing_type=form.housing_type.data,
            has_yard=form.has_yard.data,
            has_other_pets=form.has_other_pets.data,
            other_pets_details=form.other_pets_details.data if form.has_other_pets.data else None,
            has_children=form.has_children.data,
            preferred_size=form.preferred_size.data,
            preferred_age=form.preferred_age.data,
            preferred_energy=form.preferred_energy.data,
            experience_level=form.experience_level.data,
            reason=form.reason.data
        )
        db.session.add(request_record)
        db.session.commit()
        
        session['adoption_name'] = form.full_name.data.split()[0]
        return redirect(url_for('main.public_physical_adoption_results'))
        
    from flask import current_app
    return render_template('public_physical_adoption.html', title='Physical Adoption', form=form,
                           whatsapp_msg=current_app.config.get('USER_PHYSICAL_ADOPTION_WHATSAPP_MSG', ''))

@main.route("/physical-adoption/results")
def public_physical_adoption_results():
    if 'adoption_name' not in session:
        return redirect(url_for('main.public_physical_adoption'))
    
    from app.models import Animal
    animals = Animal.query.filter_by(is_physically_adoptable=True).order_by(Animal.id.desc()).all()
    return render_template('public_physical_adoption_results.html', title='Adoption Matches', animals=animals)

@main.route("/admin/physical-adoptions")
@login_required
def admin_physical_adoptions():
    from app.models import PhysicalAdoptionRequest
    requests = PhysicalAdoptionRequest.query.order_by(PhysicalAdoptionRequest.timestamp.desc()).all()
    return render_template('admin_physical_adoptions.html', title='Physical Adoption Requests', requests=requests)

@main.route("/admin/physical-adoption/<int:request_id>/status", methods=['POST'])
@login_required
def update_physical_adoption_status(request_id):
    from app.models import PhysicalAdoptionRequest
    req = PhysicalAdoptionRequest.query.get_or_404(request_id)
    new_status = request.form.get('status')
    if new_status in ['Pending', 'Reviewed', 'Matched', 'Rejected']:
        req.status = new_status
        db.session.commit()
        flash(f'Adoption request #{req.id} status updated to {new_status}.', 'success')
    else:
        flash('Invalid status.', 'danger')
    return redirect(url_for('main.admin_physical_adoptions'))

@main.route("/admin/physical-adoption/toggle", methods=['GET', 'POST'])
@login_required
def add_to_physical_adoption():
    from app.models import Animal
    if request.method == 'POST':
        animal_id = request.form.get('animal_id', type=int)
        animal = Animal.query.get_or_404(animal_id)
        
        # Toggle status
        animal.is_physically_adoptable = not animal.is_physically_adoptable
        db.session.commit()
        
        status_text = "now available" if animal.is_physically_adoptable else "removed from"
        flash(f'{animal.name} is {status_text} Physical Adoption!', 'success')
        return redirect(url_for('main.add_to_physical_adoption'))
        
    page = request.args.get('page', 1, type=int)
    # Show all animals so admins can manage the physical adoption roster
    animals = Animal.query.order_by(Animal.date_added.desc()).paginate(page=page, per_page=12)
    return render_template('add_to_physical_adoption.html', title='Manage Physical Adoption Roster', animals=animals)

# ── Admin Stories ────────────────────────────────────────────────────────

@main.route("/admin/stories")
@login_required
def admin_stories():
    from app.models import Story
    from datetime import datetime
    now = datetime.now()
    
    expired_stories = Story.query.filter(Story.expires_at <= now, Story.is_active == True).all()
    for s in expired_stories:
        s.is_active = False
    db.session.commit()
    
    active_stories = Story.query.filter_by(is_active=True).order_by(Story.uploaded_at.desc()).all()
    return render_template('admin_stories.html', title='Manage Stories', stories=active_stories, now=now)

@main.route("/admin/story/upload", methods=['POST'])
@login_required
def upload_story():
    from app.models import Story
    from datetime import datetime, timedelta
    
    title = request.form.get('title')
    video_file = request.files.get('video_file')
    
    if not title or not video_file or video_file.filename == '':
        flash('Title and video file are required.', 'danger')
        return redirect(url_for('main.admin_stories'))
        
    # Max size check: roughly 50MB
    blob = video_file.read()
    if len(blob) > 50 * 1024 * 1024:
        flash('Video file exceeds 50MB limit.', 'danger')
        return redirect(url_for('main.admin_stories'))
    video_file.seek(0)
    video_ref = save_file(video_file, folder="stories")
    
    now = datetime.now()
    story = Story(
        title=title,
        video_file_id=video_ref,
        uploaded_at=now,
        expires_at=now + timedelta(hours=24),
        is_active=True
    )
    db.session.add(story)
    db.session.commit()
    
    flash('Story uploaded successfully! It will be active for 24 hours.', 'success')
    return redirect(url_for('main.admin_stories'))

@main.route("/file/<path:file_ref>")
def serve_file(file_ref):
    from urllib.parse import unquote
    from flask import Response, abort, request

    file_ref = unquote(file_ref)

    if IS_PRODUCTION:
        if file_ref.startswith(("http://", "https://")):
            return redirect(file_ref)
        abort(404)

    if file_ref.isdigit():
        from app.models import UploadedFile

        file_record = UploadedFile.query.get_or_404(int(file_ref))
        response = Response(file_record.data, mimetype=file_record.mimetype)
        response.headers.add('Accept-Ranges', 'bytes')
        return response.make_conditional(request)

    if file_ref.startswith(("http://", "https://")):
        return redirect(file_ref)

    abort(404)

@main.route("/admin/story/<int:story_id>/delete", methods=['POST'])
@login_required
def delete_story(story_id):
    from app.models import Story
    story = Story.query.get_or_404(story_id)
    story.is_active = False
    db.session.commit()
    flash('Story has been stopped and removed from public feed.', 'success')
    return redirect(url_for('main.admin_stories'))

@main.route("/stories")
def public_stories():
    from app.models import Story
    from datetime import datetime
    now = datetime.now()
    
    expired = Story.query.filter(Story.expires_at <= now, Story.is_active == True).all()
    for s in expired:
        s.is_active = False
    db.session.commit()
    
    active_stories = Story.query.filter_by(is_active=True).order_by(Story.uploaded_at.desc()).all()
    from flask import current_app
    return render_template('public_stories.html', title='Live Updates', stories=active_stories, now=now,
                           whatsapp_msg=current_app.config.get('USER_STORIES_WHATSAPP_MSG', ''))





# ──────────────────────────────────────────────────────────────────────────────

# ──────────────────────────────────────────────────────────────────────────────
# BLANK QR CODES  —  Admin batch management
# ──────────────────────────────────────────────────────────────────────────────

@main.route("/admin/blank-qr", methods=["GET", "POST"])
@login_required
def admin_blank_qr():
    """Admin page to create named batches of blank QR codes and manage them."""
    from app.models import BlankQRCode, QRBatch
    import secrets

    if request.method == "POST":
        label     = request.form.get("batch_label", "").strip()
        sold_to   = request.form.get("sold_to", "").strip() or None
        notes     = request.form.get("notes", "").strip() or None
        count     = request.form.get("count", type=int, default=10)
        count     = max(1, min(count, 500))

        if not label:
            flash("Batch name is required.", "danger")
            return redirect(url_for("main.admin_blank_qr"))

        batch = QRBatch(label=label, sold_to=sold_to, notes=notes)
        db.session.add(batch)
        db.session.flush()          # get batch.id before adding codes

        for _ in range(count):
            token = secrets.token_urlsafe(32)
            qr    = BlankQRCode(token=token, batch_id=batch.id)
            db.session.add(qr)

        db.session.commit()
        flash(f"Batch \"{label}\" created with {count} QR codes!", "success")
        return redirect(url_for("main.admin_blank_qr"))

    # ── GET ──────────────────────────────────────────────────────────────────
    from app.models import QRBatch
    from flask import current_app

    batches = QRBatch.query.order_by(QRBatch.created_at.desc()).all()

    total_qrs  = sum(b.total   for b in batches)
    total_clmd = sum(b.claimed for b in batches)

    base_url = current_app.config.get("BASE_URL", request.host_url.rstrip("/"))

    return render_template(
        "admin_blank_qr.html",
        title="Blank QR Codes",
        batches=batches,
        total_qrs=total_qrs,
        total_claimed=total_clmd,
        total_batches=len(batches),
        base_url=base_url,
    )


@main.route("/admin/blank-qr/<int:qr_id>/image")
@login_required
def generate_blank_qr_image(qr_id):
    """Returns a PNG QR code image for a single blank QR token."""
    from app.models import BlankQRCode
    import qrcode
    import io as _io
    from flask import current_app

    qr_record = BlankQRCode.query.get_or_404(qr_id)
    base_url  = current_app.config.get("BASE_URL", request.host_url.rstrip("/"))
    scan_url  = base_url + url_for("main.public_qr_register", token=qr_record.token)

    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_H,
                       box_size=10, border=4)
    qr.add_data(scan_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#1a1a2e", back_color="white")

    buf = _io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return Response(buf.getvalue(), mimetype="image/png",
                    headers={"Content-Disposition": f"inline; filename=blank_qr_{qr_record.id}.png",
                             "Cache-Control": "no-cache"})


@main.route("/admin/blank-qr/batch/<int:batch_id>/download")
@login_required
def bulk_download_blank_qr(batch_id):
    """Download a ZIP of PNG QR codes for every code in the given batch."""
    from app.models import BlankQRCode, QRBatch
    import qrcode
    import io as _io
    import zipfile
    from flask import current_app

    batch    = QRBatch.query.get_or_404(batch_id)
    base_url = current_app.config.get("BASE_URL", request.host_url.rstrip("/"))
    codes    = batch.qr_codes.order_by(BlankQRCode.id).all()

    if not codes:
        flash("This batch has no QR codes.", "warning")
        return redirect(url_for("main.admin_blank_qr"))

    zip_buf = _io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for qr_record in codes:
            scan_url = base_url + url_for("main.public_qr_register", token=qr_record.token)
            qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_H,
                               box_size=10, border=4)
            qr.add_data(scan_url)
            qr.make(fit=True)
            img = qr.make_image(fill_color="#1a1a2e", back_color="white")
            img_buf = _io.BytesIO()
            img.save(img_buf, format="PNG")
            fname = f"QR_{qr_record.id}{'_CLAIMED' if qr_record.is_claimed else ''}.png"
            zf.writestr(fname, img_buf.getvalue())

    zip_buf.seek(0)
    safe_label = batch.label.replace(" ", "_")[:40]
    return Response(zip_buf.getvalue(), mimetype="application/zip",
                    headers={"Content-Disposition": f"attachment; filename=batch_{batch_id}_{safe_label}.zip"})

# PUBLIC QR REGISTRATION (scanned from a blank QR code in the field)
# ──────────────────────────────────────────────────────────────────────────────

@main.route("/qr/register/<token>", methods=["GET", "POST"])
def public_qr_register(token):
    """
    Public endpoint scanned from a blank QR code.
    Unclaimed -> show add-animal form.
    Claimed   -> redirect to animal profile.
    """
    from app.models import BlankQRCode
    qr_record = BlankQRCode.query.filter_by(token=token).first_or_404()
    if qr_record.is_claimed and qr_record.animal_id:
        return redirect(url_for("main.public_animal_profile", animal_id=qr_record.animal_id))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        medical_history = request.form.get("medical_history", "").strip() or None
        location_found = request.form.get("location_found", "").strip() or None
        finder_name = request.form.get("finder_name", "").strip()
        finder_phone = request.form.get("finder_phone", "").strip()
        finder_locality = request.form.get("finder_locality", "").strip()

        errors = []
        if not name:
            errors.append("Animal name is required.")
        if not description:
            errors.append("A short description is required.")
        if not finder_name:
            errors.append("Your name is required so the NGO knows who reported this animal.")
        if not finder_phone:
            errors.append("Your phone number is required so the NGO can contact you.")
        if not finder_locality:
            errors.append("Your locality is required so the NGO can understand your area.")
        elif len(finder_locality) > 200:
            errors.append("Your locality must be 200 characters or fewer.")
        if finder_phone and (not finder_phone.isdigit() or len(finder_phone) != 10):
            errors.append("Phone number must be a valid 10-digit number.")

        if errors:
            return render_template("public_qr_register.html", title="Register Animal via QR",
                                   token=token, errors=errors, form_data=request.form)

        image_file_id = None
        image_file = request.files.get("image")
        if image_file and image_file.filename:
            allowed = {"jpg", "jpeg", "png"}
            ext = image_file.filename.rsplit(".", 1)[-1].lower()
            if ext in allowed:
                file_data = image_file.read()
                if len(file_data) <= 5 * 1024 * 1024:
                    image_file.seek(0)
                    if IS_PRODUCTION:
                        import cloudinary.uploader
                        result = cloudinary.uploader.upload(
                            io.BytesIO(file_data),
                            folder="sso_ngo",
                            resource_type="image",
                            use_filename=True,
                            unique_filename=True,
                            overwrite=False,
                        )
                        image_file_id = result["secure_url"]
                    else:
                        uf = UploadedFile(
                            filename=secure_filename(image_file.filename),
                            data=file_data,
                            mimetype=image_file.mimetype,
                        )
                        db.session.add(uf)
                        db.session.flush()
                        image_file_id = str(uf.id)

        animal = Animal(
            name=name,
            description=description,
            medical_history=medical_history,
            location_found=location_found,
            monthly_cost=0.0,
            is_available_for_adoption=False,
            is_physically_adoptable=False,
            image_file=image_file_id,
            added_by=finder_phone,
            finder_name=finder_name,
            finder_phone=finder_phone,
            finder_locality=finder_locality
        )
        db.session.add(animal)
        db.session.flush()
        qr_record.is_claimed = True
        qr_record.claimed_at = datetime.now(IST)
        qr_record.animal_id = animal.id
        db.session.commit()
        return redirect(url_for("main.public_qr_success", animal_id=animal.id))

    from flask import current_app
    return render_template("public_qr_register.html", title="Register Animal via QR",
                           token=token, errors=[], form_data={},
                           whatsapp_msg=current_app.config.get('USER_QR_REGISTER_WHATSAPP_MSG', ''))


@main.route("/qr/success/<int:animal_id>")
def public_qr_success(animal_id):
    """Thank-you page after a user registers an animal via blank QR."""
    animal = Animal.query.get_or_404(animal_id)
    return render_template("public_qr_success.html", title="Animal Registered!", animal=animal)
