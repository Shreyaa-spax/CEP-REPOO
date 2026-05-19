"""
Instagram scraper using Playwright.
Scrapes the latest 6 posts from the configured Instagram profile.
Called daily by APScheduler or manually via /admin/scrape-instagram.
"""
import re
import json
import traceback
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))


def scrape_instagram_posts(app, instagram_url: str, max_posts: int = 6) -> dict:
    """
    Scrapes the latest `max_posts` posts from a public Instagram profile.
    Uses Playwright in headless mode.
    
    Returns: {'success': bool, 'posts': list[dict], 'error': str|None}
    """
    print("Scraping Instagram posts . . .")
    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

    posts = []
    error_msg = None

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                viewport={'width': 1280, 'height': 900},
                user_agent=(
                    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                    'AppleWebKit/537.36 (KHTML, like Gecko) '
                    'Chrome/122.0.0.0 Safari/537.36'
                ),
                locale='en-US',
            )
            page = context.new_page()

            # Block images/heavy assets to speed up
            page.route('**/*.{png,jpg,jpeg,gif,svg,woff,woff2,ttf}', lambda route: route.abort())

            profile_url = instagram_url.rstrip('/') + '/'
            app.logger.info(f'[Scraper] Navigating to {profile_url}')
            page.goto(profile_url, wait_until='domcontentloaded', timeout=30000)

            # Dismiss login popup / cookie banner if present
            try:
                page.click('button[tabindex="0"]', timeout=4000)  # "Not Now" cookie
            except Exception:
                pass
            try:
                page.keyboard.press('Escape')
            except Exception:
                pass

            # Wait for post links to appear
            page.wait_for_selector('article a[href*="/p/"]', timeout=20000)

            # Collect post links from the grid
            links = page.eval_on_selector_all(
                'article a[href*="/p/"]',
                'els => [...new Set(els.map(e => e.href))].slice(0, 6)'
            )
            app.logger.info(f'[Scraper] Found {len(links)} post links')

            for post_url in links[:max_posts]:
                shortcode_match = re.search(r'/p/([A-Za-z0-9_-]+)/', post_url)
                shortcode = shortcode_match.group(1) if shortcode_match else ''

                post_data = {
                    'post_url': post_url,
                    'shortcode': shortcode,
                    'image_url': None,
                    'caption': '',
                    'likes': 0,
                    'comments': 0,
                    'post_date': None,
                }

                try:
                    post_page = context.new_page()
                    post_page.route('**/*.{woff,woff2,ttf}', lambda route: route.abort())
                    post_page.goto(post_url, wait_until='domcontentloaded', timeout=20000)

                    # Try to get the shared_data JSON embedded in page
                    try:
                        shared_data_text = post_page.eval_on_selector(
                            'script[type="application/ld+json"]',
                            'el => el.textContent'
                        )
                        if shared_data_text:
                            ld = json.loads(shared_data_text)
                            # Handle list or single object
                            if isinstance(ld, list):
                                ld = ld[0] if ld else {}
                            post_data['image_url'] = ld.get('image', [None])[0] if isinstance(ld.get('image'), list) else ld.get('image')
                            post_data['caption'] = ld.get('caption', '') or ld.get('description', '')
                            likes_val = ld.get('interactionStatistic', [])
                            for stat in (likes_val if isinstance(likes_val, list) else [likes_val]):
                                if stat.get('interactionType', '').endswith('LikeAction'):
                                    post_data['likes'] = int(stat.get('userInteractionCount', 0))
                                elif stat.get('interactionType', '').endswith('CommentAction'):
                                    post_data['comments'] = int(stat.get('userInteractionCount', 0))
                            date_str = ld.get('uploadDate') or ld.get('datePublished')
                            if date_str:
                                try:
                                    post_data['post_date'] = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                                except Exception:
                                    pass
                    except Exception:
                        pass

                    # Fallback: grab meta tags
                    if not post_data['caption']:
                        try:
                            meta_desc = post_page.get_attribute('meta[property="og:description"]', 'content') or ''
                            post_data['caption'] = meta_desc[:500]
                        except Exception:
                            pass

                    if not post_data['image_url']:
                        try:
                            post_data['image_url'] = post_page.get_attribute('meta[property="og:image"]', 'content')
                        except Exception:
                            pass

                except PWTimeout:
                    app.logger.warning(f'[Scraper] Timeout loading {post_url}')
                except Exception as e:
                    app.logger.warning(f'[Scraper] Error on {post_url}: {e}')
                finally:
                    try:
                        post_page.close()
                    except Exception:
                        pass

                posts.append(post_data)

            browser.close()

    except Exception as e:
        error_msg = str(e)
        app.logger.error(f'[Scraper] Fatal error: {traceback.format_exc()}')

    return {'success': error_msg is None, 'posts': posts, 'error': error_msg}


def save_scraped_posts(app, posts: list):
    """Persist scraped post data into the InstagramPost table (upsert by post_url)."""
    from app.models import InstagramPost, ScrapeLog
    from app import db

    with app.app_context():
        try:
            now = datetime.now(IST)
            for p in posts:
                existing = InstagramPost.query.filter_by(post_url=p['post_url']).first()
                if existing:
                    # Update
                    existing.image_url = p.get('image_url') or existing.image_url
                    existing.caption = p.get('caption') or existing.caption
                    existing.likes = p.get('likes') or existing.likes
                    existing.comments = p.get('comments') or existing.comments
                    existing.post_date = p.get('post_date') or existing.post_date
                    existing.scraped_at = now
                    existing.shortcode = p.get('shortcode') or existing.shortcode
                else:
                    new_post = InstagramPost(
                        post_url=p['post_url'],
                        image_url=p.get('image_url'),
                        caption=p.get('caption', ''),
                        likes=p.get('likes', 0),
                        comments=p.get('comments', 0),
                        post_date=p.get('post_date'),
                        scraped_at=now,
                        shortcode=p.get('shortcode', ''),
                    )
                    db.session.add(new_post)

            # Keep only the latest 6 posts
            all_posts = InstagramPost.query.order_by(InstagramPost.scraped_at.desc()).all()
            if len(all_posts) > 6:
                for old in all_posts[6:]:
                    db.session.delete(old)

            # Update scrape log
            log = ScrapeLog.query.filter_by(platform='instagram').first()
            if not log:
                log = ScrapeLog(platform='instagram')
                db.session.add(log)
            log.last_scraped_at = now
            log.status = 'success'
            log.post_count = len(posts)

            db.session.commit()
            app.logger.info(f'[Scraper] Saved {len(posts)} posts to DB.')
        except Exception as e:
            db.session.rollback()
            app.logger.error(f'[Scraper] DB save error: {e}')
            # Log failure
            try:
                log = ScrapeLog.query.filter_by(platform='instagram').first()
                if not log:
                    log = ScrapeLog(platform='instagram')
                    db.session.add(log)
                log.last_scraped_at = datetime.now(IST)
                log.status = 'failed'
                db.session.commit()
            except Exception:
                pass


def run_instagram_scrape(app):
    """
    Full pipeline: scrape → save to DB.
    Called by APScheduler and by the manual admin trigger route.
    """
    instagram_url = app.config.get('INSTAGRAM_URL', '')
    if not instagram_url or instagram_url == '#':
        app.logger.warning('[Scraper] INSTAGRAM_URL not set. Skipping.')
        return

    app.logger.info('[Scraper] Starting daily Instagram scrape...')
    result = scrape_instagram_posts(app, instagram_url, max_posts=6)
    if result['success'] and result['posts']:
        save_scraped_posts(app, result['posts'])
        app.logger.info(f'[Scraper] Done. {len(result["posts"])} posts saved.')
    else:
        app.logger.error(f'[Scraper] Scrape failed: {result["error"]}')
        # Still update the failure log
        from app import db
        from app.models import ScrapeLog
        with app.app_context():
            try:
                log = ScrapeLog.query.filter_by(platform='instagram').first()
                if not log:
                    log = ScrapeLog(platform='instagram')
                    db.session.add(log)
                log.last_scraped_at = datetime.now(IST)
                log.status = 'failed'
                log.post_count = 0
                db.session.commit()
            except Exception:
                pass
