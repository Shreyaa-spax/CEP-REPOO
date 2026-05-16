#!/usr/bin/env python3
"""Script to append blank QR code routes to routes.py"""

NEW_CODE = '''

# ──────────────────────────────────────────────────────────────────────────────
# BLANK QR CODES (Admin — bulk generate & manage)
# ──────────────────────────────────────────────────────────────────────────────

@main.route("/admin/blank-qr", methods=["GET", "POST"])
@login_required
def admin_blank_qr():
    """Admin page to bulk-generate blank QR codes for stray animal registration."""
    from app.models import BlankQRCode
    import secrets

    if request.method == "POST":
        count = request.form.get("count", type=int, default=1)
        batch_label = request.form.get("batch_label", "").strip() or None
        count = max(1, min(count, 200))
        for _ in range(count):
            token = secrets.token_urlsafe(32)
            qr = BlankQRCode(token=token, batch_label=batch_label)
            db.session.add(qr)
        db.session.commit()
        flash(f"Successfully generated {count} blank QR code(s)!", "success")
        return redirect(url_for("main.admin_blank_qr"))

    page = request.args.get("page", 1, type=int)
    filter_status = request.args.get("status", "all")
    query = BlankQRCode.query
    if filter_status == "unclaimed":
        query = query.filter_by(is_claimed=False)
    elif filter_status == "claimed":
        query = query.filter_by(is_claimed=True)
    qr_codes = query.order_by(BlankQRCode.created_at.desc()).paginate(page=page, per_page=20)
    total = BlankQRCode.query.count()
    claimed = BlankQRCode.query.filter_by(is_claimed=True).count()
    from flask import current_app
    base_url = current_app.config.get("BASE_URL", request.host_url.rstrip("/"))
    return render_template("admin_blank_qr.html", title="Blank QR Codes",
                           qr_codes=qr_codes, total=total, claimed=claimed,
                           unclaimed=total - claimed, base_url=base_url,
                           filter_status=filter_status)


@main.route("/admin/blank-qr/<int:qr_id>/image")
@login_required
def generate_blank_qr_image(qr_id):
    """Returns a PNG QR code image for a single blank QR token."""
    from app.models import BlankQRCode
    import qrcode
    import io as _io
    from flask import current_app
    qr_record = BlankQRCode.query.get_or_404(qr_id)
    base_url = current_app.config.get("BASE_URL", request.host_url.rstrip("/"))
    scan_url = base_url + url_for("main.public_qr_register", token=qr_record.token)
    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_H, box_size=10, border=4)
    qr.add_data(scan_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#1a1a2e", back_color="white")
    buf = _io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return Response(buf.getvalue(), mimetype="image/png",
                    headers={"Content-Disposition": f"inline; filename=blank_qr_{qr_record.id}.png",
                             "Cache-Control": "no-cache"})


@main.route("/admin/blank-qr/bulk-download")
@login_required
def bulk_download_blank_qr():
    """Generates a ZIP of PNG QR codes for all unclaimed blank QR codes."""
    from app.models import BlankQRCode
    import qrcode
    import io as _io
    import zipfile
    from flask import current_app
    base_url = current_app.config.get("BASE_URL", request.host_url.rstrip("/"))
    batch_label = request.args.get("batch")
    query = BlankQRCode.query.filter_by(is_claimed=False)
    if batch_label:
        query = query.filter_by(batch_label=batch_label)
    unclaimed = query.order_by(BlankQRCode.id).all()
    if not unclaimed:
        flash("No unclaimed QR codes to download.", "warning")
        return redirect(url_for("main.admin_blank_qr"))
    zip_buf = _io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for qr_record in unclaimed:
            scan_url = base_url + url_for("main.public_qr_register", token=qr_record.token)
            qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_H, box_size=10, border=4)
            qr.add_data(scan_url)
            qr.make(fit=True)
            img = qr.make_image(fill_color="#1a1a2e", back_color="white")
            img_buf = _io.BytesIO()
            img.save(img_buf, format="PNG")
            zf.writestr(f"blank_qr_{qr_record.id}.png", img_buf.getvalue())
    zip_buf.seek(0)
    return Response(zip_buf.getvalue(), mimetype="application/zip",
                    headers={"Content-Disposition": "attachment; filename=blank_qr_codes.zip"})


# ──────────────────────────────────────────────────────────────────────────────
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
        added_by = request.form.get("added_by", "").strip()

        errors = []
        if not name:
            errors.append("Animal name is required.")
        if not description:
            errors.append("A short description is required.")
        if not added_by:
            errors.append("Your phone number is required so the NGO can contact you.")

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
                    uf = UploadedFile(filename=secure_filename(image_file.filename),
                                      data=file_data, mimetype=image_file.mimetype)
                    db.session.add(uf)
                    db.session.flush()
                    image_file_id = uf.id

        animal = Animal(
            name=name,
            description=description,
            medical_history=medical_history,
            location_found=location_found,
            monthly_cost=0.0,
            is_available_for_adoption=False,
            is_physically_adoptable=False,
            image_file=image_file_id,
            added_by=added_by
        )
        db.session.add(animal)
        db.session.flush()
        qr_record.is_claimed = True
        qr_record.claimed_at = datetime.now(IST)
        qr_record.animal_id = animal.id
        db.session.commit()
        return redirect(url_for("main.public_qr_success", animal_id=animal.id))

    return render_template("public_qr_register.html", title="Register Animal via QR",
                           token=token, errors=[], form_data={})


@main.route("/qr/success/<int:animal_id>")
def public_qr_success(animal_id):
    """Thank-you page after a user registers an animal via blank QR."""
    animal = Animal.query.get_or_404(animal_id)
    return render_template("public_qr_success.html", title="Animal Registered!", animal=animal)
'''

with open("app/routes.py", "a", encoding="utf-8") as f:
    f.write(NEW_CODE)

print("Routes appended successfully!")
