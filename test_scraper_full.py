"""
Full scraper pipeline test — scrapes Instagram and saves results to DB.
Run with: python test_scraper_full.py
"""
from app import create_app, db
from app.scraper import run_instagram_scrape
from app.models import InstagramPost, ScrapeLog

app = create_app()

with app.app_context():
    print("Running full Instagram scrape pipeline...")
    run_instagram_scrape(app)

    # Show results
    posts = InstagramPost.query.order_by(InstagramPost.scraped_at.desc()).all()
    log = ScrapeLog.query.filter_by(platform='instagram').first()

    print(f"\nScrape log: status={log.status if log else 'none'}, posts={log.post_count if log else 0}")
    print(f"Posts in DB: {len(posts)}")
    for p in posts:
        print(f"  [{p.id}] {p.post_url}")
        print(f"       caption: {(p.caption or '')[:80]}")
        print(f"       likes: {p.likes}  comments: {p.comments}")
        print(f"       image: {'YES' if p.image_url else 'no'}")
