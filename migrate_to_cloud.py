"""
migrate_to_cloud.py
===================
One-shot migration script for the SSO NGO project.

What it does
------------
1. Reads every table from the local SQLite `database.db` and inserts the
   rows into the target PostgreSQL database (specified via DATABASE_URI).
2. Reads every binary file from the local `img.db` (UploadedFile table),
   uploads each one to Cloudinary, and then:
     a) In PostgreSQL, stores the returned Cloudinary secure URL in a new
        `cloudinary_url` column that this script will ADD if missing.
     b) Updates every referencing column that currently holds a numeric
        file ID (animal.image_file, campaign.image_file, expense.bill_file,
        animal_expense.bill_file, story.video_file_id) to point to the
        Cloudinary URL string (or public_id, depending on the field).

Usage
-----
  1. Fill in your PostgreSQL DATABASE_URI and Cloudinary credentials in .env
     (or export them as environment variables).
  2. Run:  python migrate_to_cloud.py
  3. Verify the output; no data is deleted from the local files.

Requirements
------------
  pip install cloudinary psycopg2-binary python-dotenv sqlalchemy
"""

import os
import io
import sys
import sqlite3
from pathlib import Path

# ── Load .env ──────────────────────────────────────────────────────────────────
from dotenv import load_dotenv
_base = Path(__file__).resolve().parent
load_dotenv(_base / ".env")

# ── Config ─────────────────────────────────────────────────────────────────────
PG_URI          = os.environ.get("DATABASE_URI", "")
CL_CLOUD_NAME   = os.environ.get("CLOUDINARY_CLOUD_NAME", "")
CL_API_KEY      = os.environ.get("CLOUDINARY_API_KEY", "")
CL_API_SECRET   = os.environ.get("CLOUDINARY_API_SECRET", "")

SQLITE_MAIN = str(_base / "database.db")
SQLITE_IMG  = str(_base / "img.db")

# ── Pre-flight checks ──────────────────────────────────────────────────────────
def check_config():
    errors = []
    if not PG_URI:
        errors.append("DATABASE_URI is not set. Add it to .env (PostgreSQL connection string).")
    if not CL_CLOUD_NAME or CL_CLOUD_NAME == "your-cloud-name":
        errors.append("CLOUDINARY_CLOUD_NAME is not set. Add it to .env.")
    if not CL_API_KEY or CL_API_KEY == "your-api-key":
        errors.append("CLOUDINARY_API_KEY is not set. Add it to .env.")
    if not CL_API_SECRET or CL_API_SECRET == "your-api-secret":
        errors.append("CLOUDINARY_API_SECRET is not set. Add it to .env.")
    if not Path(SQLITE_MAIN).exists():
        errors.append(f"database.db not found at: {SQLITE_MAIN}")
    if not Path(SQLITE_IMG).exists():
        errors.append(f"img.db not found at: {SQLITE_IMG}")
    if errors:
        print("\n[ERROR] Pre-flight checks failed:")
        for e in errors:
            print(f"  * {e}")
        sys.exit(1)
    print("[OK] Pre-flight checks passed.\n")

# ── Cloudinary ─────────────────────────────────────────────────────────────────
def init_cloudinary():
    import cloudinary
    cloudinary.config(
        cloud_name=CL_CLOUD_NAME,
        api_key=CL_API_KEY,
        api_secret=CL_API_SECRET,
        secure=True,
    )
    print("[Cloudinary] Configured.\n")

def upload_to_cloudinary(file_data: bytes, filename: str, mimetype: str, public_id: str) -> dict:
    """Upload raw bytes to Cloudinary and return the API response dict."""
    import cloudinary.uploader

    # Determine resource type
    if mimetype.startswith("video/"):
        resource_type = "video"
    elif mimetype.startswith("image/"):
        resource_type = "image"
    else:
        resource_type = "raw"   # PDFs, docs, etc.

    result = cloudinary.uploader.upload(
        io.BytesIO(file_data),
        public_id=public_id,
        resource_type=resource_type,
        overwrite=True,
        use_filename=False,
    )
    return result

# ── SQLAlchemy / PostgreSQL helpers ────────────────────────────────────────────
def get_pg_engine():
    from sqlalchemy import create_engine
    engine = create_engine(PG_URI, pool_pre_ping=True)
    return engine

def column_exists(conn, table: str, column: str) -> bool:
    from sqlalchemy import text
    result = conn.execute(text(
        "SELECT COUNT(*) FROM information_schema.columns "
        "WHERE table_name = :t AND column_name = :c"
    ), {"t": table, "c": column})
    return result.scalar() > 0

def add_column_if_missing(conn, table: str, column: str, col_type: str = "TEXT"):
    if not column_exists(conn, table, column):
        from sqlalchemy import text
        conn.execute(text(f'ALTER TABLE "{table}" ADD COLUMN "{column}" {col_type}'))
        conn.commit()
        print(f"  [DB] Added column '{column}' to table '{table}'.")

# -- Step 1: Migrate database.db → PostgreSQL ---------------------------------
def migrate_main_db():
    print("=" * 60)
    print("STEP 1 -- Migrating database.db to PostgreSQL")
    print("=" * 60)

    # Connect to SQLite
    sqlite_conn = sqlite3.connect(SQLITE_MAIN)
    sqlite_conn.row_factory = sqlite3.Row
    cur = sqlite_conn.cursor()

    # Get all table names from SQLite (except internal ones)
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
    tables = [r[0] for r in cur.fetchall()]
    print(f"Tables found in database.db: {tables}\n")

    from sqlalchemy import create_engine, text, inspect as sa_inspect
    pg_engine = create_engine(PG_URI, pool_pre_ping=True)

    inspector = sa_inspect(pg_engine)
    pg_tables = inspector.get_table_names()
    if not pg_tables:
        print("[WARNING] No tables found in PostgreSQL. Create schema first.")

    # Detect boolean columns in PostgreSQL so we can convert 0/1 → True/False
    pg_bool_cols: dict[str, set] = {}
    for tbl in pg_tables:
        pg_bool_cols[tbl] = {
            c['name'] for c in inspector.get_columns(tbl)
            if str(c['type']).upper() in ('BOOLEAN', 'BOOL')
        }

    with pg_engine.connect() as pg_conn:
        for table in tables:
            if table not in pg_tables:
                print(f"  [SKIP] Table '{table}' not in PostgreSQL — skipping.")
                continue

            cur.execute(f'SELECT * FROM "{table}"')
            rows = cur.fetchall()
            if not rows:
                print(f"  [EMPTY] Table '{table}' has no rows.")
                continue

            columns = [d[0] for d in cur.description]
            print(f"  [TABLE] {table} -- {len(rows)} rows")

            pg_cols = {c['name'] for c in inspector.get_columns(table)}
            insert_cols = [c for c in columns if c in pg_cols]

            if not insert_cols:
                print(f"    [SKIP] No matching columns for '{table}'.")
                continue

            bool_cols = pg_bool_cols.get(table, set())

            inserted = 0
            skipped  = 0
            for row in rows:
                row_dict = {c: row[c] for c in insert_cols}

                # Drop binary blob — images go to Cloudinary
                row_dict.pop('data', None)

                # Convert SQLite 0/1 integers to Python booleans for PG BOOLEAN cols
                for col in bool_cols:
                    if col in row_dict and row_dict[col] is not None:
                        row_dict[col] = bool(row_dict[col])

                cols_str = ', '.join(f'"{c}"' for c in row_dict)
                vals_str = ', '.join(f':{c}' for c in row_dict)
                sql = text(
                    f'INSERT INTO "{table}" ({cols_str}) VALUES ({vals_str}) '
                    f'ON CONFLICT DO NOTHING'
                )
                try:
                    # Use per-row savepoints so one failure doesn't abort the batch
                    pg_conn.execute(text("SAVEPOINT sp"))
                    pg_conn.execute(sql, row_dict)
                    pg_conn.execute(text("RELEASE SAVEPOINT sp"))
                    inserted += 1
                except Exception as e:
                    pg_conn.execute(text("ROLLBACK TO SAVEPOINT sp"))
                    short_err = str(e).split('\n')[0][:120]
                    print(f"    [WARN] Row skipped: {short_err}")
                    skipped += 1

            pg_conn.commit()
            print(f"    → Inserted: {inserted}, Skipped/Conflict: {skipped}")

    sqlite_conn.close()
    print("\n[DONE] database.db migration complete.\n")

# ── Step 2: Migrate img.db → Cloudinary ───────────────────────────────────────
def migrate_images():
    print("=" * 60)
    print("STEP 2 — Migrating img.db → Cloudinary")
    print("=" * 60)

    # Connect to img.db
    img_conn = sqlite3.connect(SQLITE_IMG)
    img_conn.row_factory = sqlite3.Row
    cur = img_conn.cursor()

    cur.execute("SELECT id, filename, mimetype, data FROM uploaded_files ORDER BY id")
    files = cur.fetchall()
    print(f"Files found in img.db: {len(files)}\n")

    if not files:
        print("[SKIP] No files in img.db. Nothing to upload.")
        img_conn.close()
        return {}

    from sqlalchemy import create_engine, text, inspect as sa_inspect
    pg_engine = create_engine(PG_URI, pool_pre_ping=True)
    inspector = sa_inspect(pg_engine)
    pg_tables = inspector.get_table_names()

    # Map: old numeric id → cloudinary secure_url
    id_to_url: dict[int, str] = {}
    id_to_public_id: dict[int, str] = {}

    with pg_engine.begin() as pg_conn:
        # Ensure uploaded_files table has a cloudinary_url column in PG
        if "uploaded_files" in pg_tables:
            add_column_if_missing(pg_conn, "uploaded_files", "cloudinary_url", "TEXT")
        
        for f in files:
            file_id   = f["id"]
            filename  = f["filename"]
            mimetype  = f["mimetype"]
            data      = f["data"]

            if not data:
                print(f"  [SKIP] File id={file_id} ({filename}) has no data.")
                continue

            # Build a stable public_id so re-running is idempotent
            stem = Path(filename).stem[:50]  # truncate long names
            public_id = f"sso_ngo/{file_id}_{stem}"

            print(f"  [UPLOAD] id={file_id} | {filename} | {mimetype} | {len(data):,} bytes → ", end="", flush=True)
            try:
                result = upload_to_cloudinary(data, filename, mimetype, public_id)
                url = result["secure_url"]
                id_to_url[file_id]       = url
                id_to_public_id[file_id] = result["public_id"]
                print(f"OK → {url}")

                # Update the uploaded_files row in PostgreSQL if it exists
                if "uploaded_files" in pg_tables:
                    pg_conn.execute(
                        text('UPDATE "uploaded_files" SET "cloudinary_url" = :url WHERE "id" = :id'),
                        {"url": url, "id": file_id}
                    )
            except Exception as e:
                print(f"FAILED — {e}")

    img_conn.close()

    if not id_to_url:
        print("\n[WARN] No files were successfully uploaded to Cloudinary.")
        return {}

    print(f"\n[OK] Uploaded {len(id_to_url)} file(s) to Cloudinary.\n")
    return id_to_url

# ── Step 3: Rewrite FK references to use Cloudinary URLs ──────────────────────
def rewrite_references(id_to_url: dict):
    """
    In the PostgreSQL database, find every column that stored a numeric
    UploadedFile ID and replace it with the Cloudinary URL string.

    Affected columns:
      animals.image_file          (Integer → String URL)
      campaigns.image_file        (String  — was either 'default_campaign.jpg'
                                             or str(uploaded_file.id))
      expenses.bill_file          (String  — str(uploaded_file.id) or NULL)
      animal_expenses.bill_file   (String  — str(uploaded_file.id) or NULL)
      stories.video_file_id       (Integer → will store URL in a new column)
    """
    print("=" * 60)
    print("STEP 3 — Rewriting DB references to Cloudinary URLs")
    print("=" * 60)

    if not id_to_url:
        print("[SKIP] No Cloudinary URL map — nothing to rewrite.")
        return

    from sqlalchemy import create_engine, text, inspect as sa_inspect
    pg_engine = create_engine(PG_URI, pool_pre_ping=True)
    inspector = sa_inspect(pg_engine)
    pg_tables = inspector.get_table_names()

    with pg_engine.connect() as pg_conn:

        # -- animals.image_file (INTEGER) → image_url (TEXT) -------------------
        if "animals" in pg_tables:
            add_column_if_missing(pg_conn, "animals", "image_url", "TEXT")
            for file_id, url in id_to_url.items():
                pg_conn.execute(
                    text('UPDATE "animals" SET "image_url" = :url WHERE "image_file" = :fid'),
                    {"url": url, "fid": file_id}
                )
            pg_conn.commit()
            print("  [OK] animals.image_url updated.")

        # -- campaigns.image_file (STRING: numeric id or default filename) -----
        if "campaigns" in pg_tables:
            for file_id, url in id_to_url.items():
                pg_conn.execute(
                    text('UPDATE "campaigns" SET "image_file" = :url WHERE "image_file" = :fid'),
                    {"url": url, "fid": str(file_id)}
                )
            pg_conn.commit()
            print("  [OK] campaigns.image_file updated.")

        # -- expenses.bill_file (STRING) ----------------------------------------
        if "expenses" in pg_tables:
            for file_id, url in id_to_url.items():
                pg_conn.execute(
                    text('UPDATE "expenses" SET "bill_file" = :url WHERE "bill_file" = :fid'),
                    {"url": url, "fid": str(file_id)}
                )
            pg_conn.commit()
            print("  [OK] expenses.bill_file updated.")

        # -- animal_expenses.bill_file (STRING) --------------------------------
        if "animal_expenses" in pg_tables:
            for file_id, url in id_to_url.items():
                pg_conn.execute(
                    text('UPDATE "animal_expenses" SET "bill_file" = :url WHERE "bill_file" = :fid'),
                    {"url": url, "fid": str(file_id)}
                )
            pg_conn.commit()
            print("  [OK] animal_expenses.bill_file updated.")

        # -- stories.video_url (TEXT, new column) ------------------------------
        if "stories" in pg_tables:
            add_column_if_missing(pg_conn, "stories", "video_url", "TEXT")
            for file_id, url in id_to_url.items():
                pg_conn.execute(
                    text('UPDATE "stories" SET "video_url" = :url WHERE "video_file_id" = :fid'),
                    {"url": url, "fid": file_id}
                )
            pg_conn.commit()
            print("  [OK] stories.video_url updated.")

    print("\n[DONE] Reference rewrite complete.\n")

# -- Main ----------------------------------------------------------------------
if __name__ == "__main__":
    print("\n" + "=" * 54)
    print("  SSO NGO --- Cloud Migration Script")
    print("=" * 54 + "\n")

    check_config()
    init_cloudinary()

    migrate_main_db()
    id_to_url = migrate_images()
    rewrite_references(id_to_url)

    print("╔══════════════════════════════════════════════════════╗")
    print("║  Migration complete!                                 ║")
    print("║                                                      ║")
    print("║  Next steps:                                         ║")
    print("║  1. Set DATABASE_URI in .env (production)            ║")
    print("║  2. Set CLOUDINARY_* vars in .env                    ║")
    print("║  3. Deploy the app — new uploads will go to          ║")
    print("║     Cloudinary automatically.                        ║")
    print("║  4. Verify images render correctly in the browser.   ║")
    print("╚══════════════════════════════════════════════════════╝\n")
