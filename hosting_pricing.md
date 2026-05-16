# 💰 Hosting Pricing Breakdown — CEP NGO Website

> All prices fetched live from each provider's pricing page (May 2026)

---

## 1. 🚂 Railway — App Hosting

**URL:** https://railway.app/pricing

### All Plans

| Plan         | Price                   | RAM          | CPU              | Storage    | Support               |
| ------------ | ----------------------- | ------------ | ---------------- | ---------- | --------------------- |
| Free (Trial) | $0 (30-day, $5 credits) | 0.5 GB       | 1 vCPU           | 0.5 GB     | Community             |
| **Hobby**    | **$5/month minimum**    | Up to 48 GB  | Up to 48 vCPU    | Up to 5 GB | Community             |
| **Pro**      | **$20/month minimum**   | Up to 1 TB   | Up to 1,000 vCPU | Up to 1 TB | Railway Support       |
| Enterprise   | Custom                  | Up to 2.4 TB | Up to 2,400 vCPU | —          | SLA + Dedicated Slack |

### Usage-Based Pricing (on top of plan minimum)

| Resource       | Rate                     |
| -------------- | ------------------------ |
| Memory         | $0.00000386 per GB/sec   |
| CPU            | $0.00000772 per vCPU/sec |
| Volumes        | $0.00000006 per GB/sec   |
| Egress         | $0.05 per GB             |
| Object Storage | $0.015 per GB-month      |

**What the $5 Hobby credit gets you in practice:**

- A 512 MB RAM / 0.5 vCPU app running 24/7 costs roughly **$3.50–$5/month**
- Your app + Playwright overhead may push closer to $8–$15/month total

### ✅ Recommended for CEP: **Hobby Plan**

- **$5/month minimum**, actual bill likely **$10–20/month** with Playwright + APScheduler
- Supports Playwright/Chromium via Nixpacks build — your Instagram scraper works
- No sleep (unlike Render free)
- 7-day log history
- **Upgrade to Pro ($20/mo)** only if you need Railway's email support or have a team

---

## 2. 🐘 Neon — PostgreSQL Database

**URL:** https://neon.tech/pricing

### All Plans

| Plan       | Monthly Cost                       | Storage            | Compute                  | Max RAM        | Restore Window |
| ---------- | ---------------------------------- | ------------------ | ------------------------ | -------------- | -------------- |
| **Free**   | **$0**                             | 0.5 GB per project | 100 CU-hrs/project/month | 8 GB (2 CU)    | 6 hours        |
| **Launch** | **Usage-based** (~$15/mo typical)  | $0.35/GB-month     | $0.106/CU-hr             | 64 GB (16 CU)  | 7 days         |
| **Scale**  | **Usage-based** (~$70+/mo typical) | $0.35/GB-month     | $0.222/CU-hr             | 224 GB (56 CU) | 30 days        |

### Key Details

- **1 CU = ~1 vCPU + 4 GB RAM**
- **Scale to zero**: DB auto-sleeps when idle — you're not charged
- **History storage**: $0.20/GB-month (billed separately from data storage)
- **Public network egress**: Launch: 100 GB free then $0.10/GB
- **Connection pooling**: Up to 10,000 connections via pgBouncer — included free
- **Multi-AZ storage** by default on all plans (high availability)
- **HIPAA/SOC2**: Scale plan only

### What "typical spend: $15/mo" means for Launch

That's based on **140 CU-hours compute + 1 GB storage** — an intermittently loaded app.
For an NGO site with moderate traffic (not 24/7 heavy), your actual bill would be:

- Compute: ~100–200 CU-hrs × $0.106 = **$10–21**
- Storage: ~1–3 GB × $0.35 = **$0.35–$1**
- **Total: ~$10–22/month**

### ✅ Recommended for CEP: **Launch Plan**

- **~$10–20/month** realistically for your workload
- 7-day point-in-time restore (good for disaster recovery)
- No minimum fee — pay only what you use
- **Start with Free plan** to test, migrate to Launch for production

> [!TIP]
> The **Free plan is actually fine** to start with — 0.5 GB is enough for your initial database. Only upgrade to Launch once you have real users and need guaranteed availability + 7-day restores.

---

## 3. 🌤️ Cloudinary — Image & Video Storage

**URL:** https://cloudinary.com/pricing

> [!NOTE]
> Cloudinary uses **"credits"** as a unit. 1 credit = 1 GB storage OR 1 GB bandwidth OR some number of transformations. Exact credit ratios are on their [compare plans](https://cloudinary.com/pricing/compare-plans) page.

### All Plans (Image & Video API)

| Plan                    | Price                      | Credits/Month   | Users  | Accounts |
| ----------------------- | -------------------------- | --------------- | ------ | -------- |
| **Free**                | **$0**                     | **25 credits**  | 3      | 1        |
| **Plus** (Most Popular) | **Paid** (contact/sign up) | **225 credits** | 3      | 2        |
| **Advanced**            | **Paid** (contact/sign up) | **600 credits** | 5      | 3        |
| Enterprise              | Custom                     | Custom          | Custom | Custom   |

**Free Plan Includes:**

- Upload widget, API, search
- Image & video transformations
- Video transcoding & adaptive streaming
- High-performance CDN delivery
- 25 GB storage (via credits)
- Community/ticket/email support

**Plus Plan adds:**

- Backup to your own S3 bucket
- Auto-tagging search
- Expedited support
- Video Bandwidth Boost 2:1
- Role-based multi-user admin

**Advanced Plan adds:**

- Custom domain (CNAME)
- HTTPS SSL certificate
- Authentication options

> [!CAUTION]
> Cloudinary **does not publish exact monthly prices** for Plus/Advanced publicly — you sign up and get a quote or go through the self-serve portal. Based on public data, Plus is typically **~$89–99/month** and Advanced **~$224/month**.

### ✅ Recommended for CEP: **Free Plan to Start**

- 25 credits = enough for an NGO site with moderate image/video uploads
- Your existing `img.db` is 80 MB — this fits comfortably in free tier
- **Upgrade to Plus (~$89/mo)** only when you exceed 25 GB storage or need expedited support

> The Free plan is genuinely production-ready for a small NGO. Most NGO websites with hundreds of animal photos + a few video stories will stay under 25 GB for years.

---

## 4. 🌐 Cloudflare — DNS, CDN & DDoS Protection

**URL:** https://cloudflare.com/plans

### Plans for Application Services (Websites)

| Plan         | Price          | WAF             | DDoS                 | Page Rules | Support      |
| ------------ | -------------- | --------------- | -------------------- | ---------- | ------------ |
| **Free**     | **$0**         | Basic           | Unlimited unmetered  | 3          | Community    |
| **Pro**      | **$20/month**  | Enhanced WAF    | Unlimited unmetered  | 20         | Chat support |
| **Business** | **$200/month** | Advanced WAF    | Unlimited unmetered  | 50         | 24/7 support |
| Enterprise   | Custom         | Full custom WAF | Dedicated protection | Custom     | SLA          |

**Free Plan Includes:**

- Global CDN (300+ cities)
- Unlimited unmetered DDoS protection
- Universal SSL/HTTPS (automatic)
- Basic WAF (Web Application Firewall)
- DNS hosting (fastest in the world)
- 3 Page Rules

### ✅ Recommended for CEP: **Free Plan**

- Everything you need is on the Free plan for an NGO website
- Unmetered DDoS protection — protects your Flask app from attacks
- Automatic HTTPS certificate — your domain gets SSL in minutes
- The global CDN will cache your static assets (CSS, JS, images) worldwide
- **You do NOT need Pro** unless you want custom WAF rules or chat support

---

## 💵 Total Monthly Cost Summary

| Service              | Plan   | Cost/month (USD)       | Cost/month (INR ~₹84/$ rate) |
| -------------------- | ------ | ---------------------- | ---------------------------- |
| Railway              | Hobby  | ~$10–20                | ~₹840–₹1,680                 |
| Neon                 | Launch | ~$10–20                | ~₹840–₹1,680                 |
| Cloudinary           | Free   | $0                     | ₹0                           |
| Cloudflare           | Free   | $0                     | ₹0                           |
| Domain (.in or .org) | Annual | ~₹1,000/year (~₹83/mo) | ₹83/month                    |
| **Total**            |        | **~$20–40/month**      | **~₹1,760–₹3,443/month**     |

---

## 🛒 Exact Sign-Up Links

| Service        | What to do                                                                                                               |
| -------------- | ------------------------------------------------------------------------------------------------------------------------ |
| **Railway**    | → [railway.app](https://railway.app) → Sign Up → Select **Hobby** plan                                                   |
| **Neon**       | → [console.neon.tech/signup](https://console.neon.tech/signup) → Start **Free**, upgrade to **Launch** when ready        |
| **Cloudinary** | → [cloudinary.com/users/register_free](https://cloudinary.com/users/register_free) → **Free plan**                       |
| **Cloudflare** | → [dash.cloudflare.com/sign-up](https://dash.cloudflare.com/sign-up) → **Free plan**, add your domain                    |
| **Domain**     | → [namecheap.com](https://namecheap.com) or [godaddy.com](https://godaddy.com) → search `savespeechlessorg.in` or `.org` |

---

## 📋 Order of Operations (Do These in This Order)

1. **Sign up on Neon (Free)** → Create project → Copy connection string
2. **Sign up on Cloudinary (Free)** → Copy cloud name, API key, API secret
3. **Sign up on Railway (Hobby)** → Connect GitHub → Set all env vars → Deploy
4. **Sign up on Cloudflare (Free)** → Add your domain → Point DNS to Railway
5. **Buy domain** → Change nameservers to Cloudflare → Wait 24h for propagation
6. **Update `BASE_URL`** env var on Railway to your final domain
