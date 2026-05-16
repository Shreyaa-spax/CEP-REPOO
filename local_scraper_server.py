"""
Local Scraper Server (Admin PC Only)
This runs a tiny local server on port 5050. 
It allows the standalone admin_scraper.html to trigger the Playwright scraper securely.
Because it imports from your main `app`, it guarantees 100% database compatibility
(switching seamlessly between SQLite or Cloud DB) based on your .env file!
"""

import os
import sys
from flask import Flask, jsonify, send_file

# Ensure we can import the main app context
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.scraper import run_instagram_scrape
from app.models import InstagramPost, ScrapeLog

local_app = Flask(__name__)

# Add CORS headers manually so we don't need to pip install flask-cors
@local_app.after_request
def add_cors_headers(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
    response.headers.add('Access-Control-Allow-Methods', 'GET,PUT,POST,DELETE,OPTIONS')
    return response

# Initialize the main app context to reuse its database connection
main_app = create_app()

@local_app.route('/', methods=['GET'])
def index():
    # Serve the HTML file directly when the user visits the server address
    return send_file(os.path.join(os.path.dirname(__file__), 'admin_scraper.html'))

@local_app.route('/api/scrape', methods=['GET', 'OPTIONS'])
def do_scrape():
    with main_app.app_context():
        try:
            print("[Local Server] Scrape requested from HTML UI...")
            # Run the actual Playwright scraper from app/scraper.py
            run_instagram_scrape(main_app)
            
            # Fetch the newly updated records
            posts = InstagramPost.query.order_by(InstagramPost.scraped_at.desc()).limit(6).all()
            log = ScrapeLog.query.filter_by(platform='instagram').first()
            
            print("[Local Server] Scrape complete. Returning results to UI.")
            
            return jsonify({
                "success": True,
                "status": log.status if log else "unknown",
                "posts_found": log.post_count if log else 0,
                "recent_posts": [{"id": p.id, "url": p.post_url, "caption": (p.caption or "")[:80]} for p in posts]
            })
        except Exception as e:
            import traceback
            traceback.print_exc()
            return jsonify({"success": False, "error": str(e)}), 500

if __name__ == '__main__':
    print("=================================================================")
    print("🚀 Local Scraper Backend Running on http://127.0.0.1:5050")
    print("1. Keep this terminal window open.")
    print("2. Double-click 'admin_scraper.html' anywhere on your PC to use it.")
    print("=================================================================")
    # Run locally only
    local_app.run(host='127.0.0.1', port=5050, debug=False)
