const { chromium } = require('playwright');
const sqlite3 = require('sqlite3').verbose();
const path = require('path');

// Connect directly to the SQLite database
const dbPath = path.join(__dirname, 'database.db');
const db = new sqlite3.Database(dbPath);

const INSTAGRAM_URL = 'https://www.instagram.com/savespeechlessorg/';

// Helper functions for DB queries
function runDbQuery(query, params = []) {
    return new Promise((resolve, reject) => {
        db.all(query, params, (err, rows) => {
            if (err) reject(err);
            else resolve(rows);
        });
    });
}

function runDbExec(query, params = []) {
    return new Promise((resolve, reject) => {
        db.run(query, params, function(err) {
            if (err) reject(err);
            else resolve(this);
        });
    });
}

async function runInstagramScrape() {
    console.log("Running full Instagram scrape pipeline (JS version)...");
    const posts = [];
    let errorMsg = null;
    let browser;

    try {
        console.log("[1/3] Launching headless Chromium...");
        browser = await chromium.launch({ headless: true });
        const context = await browser.newContext({
            viewport: { width: 1280, height: 900 },
            userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
            locale: 'en-US'
        });
        
        const page = await context.newPage();
        
        // Block images/heavy assets to speed up
        await page.route('**/*.{png,jpg,jpeg,gif,svg,woff,woff2,ttf}', route => route.abort());

        console.log(`[2/3] Navigating to ${INSTAGRAM_URL} ...`);
        await page.goto(INSTAGRAM_URL, { waitUntil: 'domcontentloaded', timeout: 30000 });

        // Dismiss popups
        try { await page.click('button[tabindex="0"]', { timeout: 4000 }); } catch (e) {}
        try { await page.keyboard.press('Escape'); } catch (e) {}

        console.log("[3/3] Looking for post links...");
        await page.waitForSelector('article a[href*="/p/"]', { timeout: 20000 });

        const links = await page.$$eval('article a[href*="/p/"]', els => {
            return [...new Set(els.map(e => e.href))].slice(0, 6);
        });

        console.log(`Found ${links.length} post links`);

        for (const postUrl of links) {
            const shortcodeMatch = postUrl.match(/\/p\/([A-Za-z0-9_-]+)\//);
            const shortcode = shortcodeMatch ? shortcodeMatch[1] : '';

            const postData = {
                post_url: postUrl,
                shortcode: shortcode,
                image_url: null,
                caption: '',
                likes: 0,
                comments: 0,
                post_date: null
            };

            try {
                const postPage = await context.newPage();
                await postPage.route('**/*.{woff,woff2,ttf}', route => route.abort());
                await postPage.goto(postUrl, { waitUntil: 'domcontentloaded', timeout: 20000 });

                try {
                    const sharedDataText = await postPage.$eval('script[type="application/ld+json"]', el => el.textContent).catch(() => null);
                    if (sharedDataText) {
                        let ld = JSON.parse(sharedDataText);
                        if (Array.isArray(ld)) ld = ld[0] || {};
                        
                        postData.image_url = Array.isArray(ld.image) ? ld.image[0] : ld.image;
                        postData.caption = ld.caption || ld.description || '';
                        
                        const interactions = Array.isArray(ld.interactionStatistic) ? ld.interactionStatistic : [ld.interactionStatistic];
                        for (const stat of interactions) {
                            if (!stat) continue;
                            if ((stat.interactionType || '').endsWith('LikeAction')) {
                                postData.likes = parseInt(stat.userInteractionCount || 0);
                            } else if ((stat.interactionType || '').endsWith('CommentAction')) {
                                postData.comments = parseInt(stat.userInteractionCount || 0);
                            }
                        }
                        const dateStr = ld.uploadDate || ld.datePublished;
                        if (dateStr) {
                            postData.post_date = new Date(dateStr).toISOString().replace('T', ' ').substring(0, 19);
                        }
                    }
                } catch (e) {}

                // Fallback: grab meta tags
                if (!postData.caption) {
                    postData.caption = await postPage.getAttribute('meta[property="og:description"]', 'content').catch(() => '') || '';
                    postData.caption = postData.caption.substring(0, 500);
                }
                if (!postData.image_url) {
                    postData.image_url = await postPage.getAttribute('meta[property="og:image"]', 'content').catch(() => null);
                }
                await postPage.close();
            } catch (e) {
                console.log(`Error on ${postUrl}: ${e.message}`);
            }
            posts.push(postData);
        }
        
    } catch (e) {
        errorMsg = e.message;
        console.error("Fatal error during scrape:", e);
    } finally {
        if (browser) await browser.close();
    }

    return { success: !errorMsg, posts, error: errorMsg };
}


async function saveScrapedPosts(posts) {
    const now = new Date().toISOString().replace('T', ' ').substring(0, 19);
    
    for (const p of posts) {
        const existing = await runDbQuery(`SELECT * FROM instagram_posts WHERE post_url = ?`, [p.post_url]);
        if (existing && existing.length > 0) {
            await runDbExec(`
                UPDATE instagram_posts 
                SET image_url = COALESCE(?, image_url),
                    caption = COALESCE(?, caption),
                    likes = COALESCE(?, likes),
                    comments = COALESCE(?, comments),
                    post_date = COALESCE(?, post_date),
                    scraped_at = ?,
                    shortcode = COALESCE(?, shortcode)
                WHERE post_url = ?
            `, [p.image_url, p.caption, p.likes, p.comments, p.post_date, now, p.shortcode, p.post_url]);
        } else {
            await runDbExec(`
                INSERT INTO instagram_posts (post_url, image_url, caption, likes, comments, post_date, scraped_at, shortcode)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            `, [p.post_url, p.image_url, p.caption, p.likes, p.comments, p.post_date, now, p.shortcode]);
        }
    }

    // Keep only latest 6 posts
    const allPosts = await runDbQuery(`SELECT id FROM instagram_posts ORDER BY scraped_at DESC`);
    if (allPosts.length > 6) {
        const idsToDelete = allPosts.slice(6).map(row => row.id);
        await runDbExec(`DELETE FROM instagram_posts WHERE id IN (${idsToDelete.join(',')})`);
    }

    // Update scrape log
    const log = await runDbQuery(`SELECT * FROM scrape_logs WHERE platform = 'instagram'`);
    if (log && log.length > 0) {
        await runDbExec(`UPDATE scrape_logs SET last_scraped_at = ?, status = 'success', post_count = ? WHERE platform = 'instagram'`, [now, posts.length]);
    } else {
        await runDbExec(`INSERT INTO scrape_logs (platform, last_scraped_at, status, post_count) VALUES ('instagram', ?, 'success', ?)`, [now, posts.length]);
    }
}

async function main() {
    const result = await runInstagramScrape();
    
    if (result.success && result.posts.length > 0) {
        await saveScrapedPosts(result.posts);
    } else {
        console.log("Scrape failed or no posts found:", result.error);
        const now = new Date().toISOString().replace('T', ' ').substring(0, 19);
        const log = await runDbQuery(`SELECT * FROM scrape_logs WHERE platform = 'instagram'`);
        if (log && log.length > 0) {
            await runDbExec(`UPDATE scrape_logs SET last_scraped_at = ?, status = 'failed' WHERE platform = 'instagram'`, [now]);
        } else {
            await runDbExec(`INSERT INTO scrape_logs (platform, last_scraped_at, status, post_count) VALUES ('instagram', ?, 'failed', 0)`, [now]);
        }
    }

    // Show results
    const posts = await runDbQuery(`SELECT * FROM instagram_posts ORDER BY scraped_at DESC`);
    const logResult = await runDbQuery(`SELECT * FROM scrape_logs WHERE platform = 'instagram'`);
    const log = logResult[0];

    console.log(`\nScrape log: status=${log ? log.status : 'none'}, posts=${log ? log.post_count : 0}`);
    console.log(`Posts in DB: ${posts.length}`);
    for (const p of posts) {
        console.log(`  [${p.id}] ${p.post_url}`);
        console.log(`       caption: ${(p.caption || '').substring(0, 80)}`);
        console.log(`       likes: ${p.likes}  comments: ${p.comments}`);
        console.log(`       image: ${p.image_url ? 'YES' : 'no'}`);
    }

    db.close();
}

main();
