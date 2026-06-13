"""
app/storage.py
==============
Unified file-storage abstraction.

* In **development** (no DATABASE_URI set): files are stored as binary blobs
  in the local `img.db` SQLite database via the `UploadedFile` model, and
  served at the `/file/<id>` endpoint.

* In **production** (DATABASE_URI set): files are uploaded to Cloudinary and
  only the resulting secure URL is stored in the database. The `UploadedFile`
  model is NOT used in production; `img.db` is not required.

Public API
----------
    save_file(file_storage) -> str
        Accepts a Werkzeug `FileStorage` object.
        Returns either a numeric string ID (dev) or a Cloudinary URL (prod).

    get_file_url(reference: str) -> str
        Accepts the stored reference (numeric ID or URL).
        Returns a URL string suitable for use in <img src="..."> or <video src="...">.

    delete_file(reference: str) -> None
        Deletes the file from Cloudinary (prod) or marks the DB record for
        deletion (dev, best-effort).
"""

import os
import io
from flask import current_app, url_for

# ── Helpers ────────────────────────────────────────────────────────────────────

def _is_production() -> bool:
    return bool(os.environ.get("DATABASE_URI"))


def _cloudinary_configured() -> bool:
    return bool(
        current_app.config.get("CLOUDINARY_CLOUD_NAME")
        and current_app.config.get("CLOUDINARY_API_KEY")
        and current_app.config.get("CLOUDINARY_API_SECRET")
    )


# ── Core API ───────────────────────────────────────────────────────────────────

def save_file(file_storage, folder: str = "sso_ngo") -> str:
    """
    Save a Werkzeug FileStorage object.

    Parameters
    ----------
    file_storage : werkzeug.datastructures.FileStorage
    folder       : Cloudinary folder name (ignored in dev mode).

    Returns
    -------
    str
        Production : Cloudinary secure URL (e.g. "https://res.cloudinary.com/…")
        Development: Numeric string ID   (e.g. "42")
    """
    if _is_production() and _cloudinary_configured():
        return _save_to_cloudinary(file_storage, folder)
    else:
        return _save_to_db(file_storage)


def get_file_url(reference: str | None) -> str:
    """
    Convert a stored file reference to a displayable URL.

    Parameters
    ----------
    reference : str | None
        Either a Cloudinary URL, a numeric ID string, or None / legacy filename.

    Returns
    -------
    str  URL string, or '' if reference is falsy.
    """
    if not reference:
        return ""

    reference = str(reference)

    # Already a full URL (Cloudinary or external)
    if reference.startswith("http://") or reference.startswith("https://"):
        return reference

    # Legacy filename (e.g. 'default_campaign.jpg') — serve from static
    if not reference.isdigit():
        return url_for("static", filename=f"img/{reference}", _external=False)

    # Numeric ID → serve from local DB endpoint
    return url_for("main.serve_file", file_ref=int(reference), _external=False)


def delete_file(reference: str | None) -> None:
    """
    Best-effort deletion of a stored file.

    In production: calls the Cloudinary delete API.
    In development: no-op (SQLite blob management is manual).
    """
    if not reference:
        return

    reference = str(reference)

    if _is_production() and _cloudinary_configured():
        if reference.startswith("http"):
            # Extract public_id from Cloudinary URL
            try:
                import cloudinary
                import cloudinary.uploader
                # URL format: https://res.cloudinary.com/<cloud>/image/upload/v123/<public_id>.<ext>
                parts = reference.split("/upload/")
                if len(parts) == 2:
                    public_id_with_ext = parts[1]
                    # Remove version segment if present (v123456/)
                    if public_id_with_ext.startswith("v") and "/" in public_id_with_ext:
                        public_id_with_ext = public_id_with_ext.split("/", 1)[1]
                    public_id = public_id_with_ext.rsplit(".", 1)[0]
                    cloudinary.uploader.destroy(public_id)
            except Exception as e:
                current_app.logger.warning(f"[Storage] Cloudinary delete failed: {e}")


# ── Backend implementations ────────────────────────────────────────────────────

def _save_to_cloudinary(file_storage, folder: str) -> str:
    """Upload to Cloudinary; return the secure URL."""
    import cloudinary.uploader
    from werkzeug.utils import secure_filename

    mimetype = file_storage.mimetype or ""
    if mimetype.startswith("video/"):
        resource_type = "video"
    elif mimetype.startswith("image/"):
        resource_type = "image"
    else:
        resource_type = "raw"

    data = file_storage.read()
    file_storage.seek(0)

    result = cloudinary.uploader.upload(
        io.BytesIO(data),
        folder=folder,
        resource_type=resource_type,
        use_filename=True,
        unique_filename=True,
        overwrite=False,
    )
    return result["secure_url"]


def _save_to_db(file_storage) -> str:
    """Save binary blob to img.db via UploadedFile model; return numeric ID string."""
    from app.models import UploadedFile
    from app import db
    from werkzeug.utils import secure_filename

    filename = secure_filename(file_storage.filename)
    mimetype = file_storage.mimetype
    data = file_storage.read()
    file_storage.seek(0)

    uploaded_file = UploadedFile(filename=filename, data=data, mimetype=mimetype)
    db.session.add(uploaded_file)
    db.session.flush()   # Populate .id without full commit
    return str(uploaded_file.id)
