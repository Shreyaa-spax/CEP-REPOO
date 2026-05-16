#!/usr/bin/env python3
"""
Rewrites the admin blank-QR routes in routes.py:
  - admin_blank_qr        (GET+POST) — batch-centric
  - generate_blank_qr_image (GET)
  - bulk_download_blank_qr  (GET, now per batch_id)
"""

NEW_ROUTES = '''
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
        flash(f"Batch \\"{label}\\" created with {count} QR codes!", "success")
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

'''

# ── Read, splice, write ───────────────────────────────────────────────────────
SENTINEL_START = "# BLANK QR CODES"
SENTINEL_END   = "# PUBLIC QR REGISTRATION"

with open("app/routes.py", encoding="utf-8") as f:
    content = f.read()

start_idx = content.find("# BLANK QR CODES")
end_idx   = content.find("# PUBLIC QR REGISTRATION")

if start_idx == -1 or end_idx == -1:
    print("ERROR: Could not find sentinel comments in routes.py")
    print(f"  BLANK QR CODES found: {start_idx != -1}")
    print(f"  PUBLIC QR REGISTRATION found: {end_idx != -1}")
    exit(1)

new_content = content[:start_idx] + NEW_ROUTES + content[end_idx:]

with open("app/routes.py", "w", encoding="utf-8") as f:
    f.write(new_content)

print("Routes rewritten successfully!")
print(f"  Old block: chars {start_idx}–{end_idx}")
print(f"  New block inserted, file length: {len(new_content)} chars")
