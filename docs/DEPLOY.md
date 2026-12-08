# Deploying Terracotta

> Deploying on Cloudflare Workers instead? See `cloudflare/README.md`. The steps below are for Railway.

The app runs on Railway and is served at helloterra.app. You need a Railway account and access to wherever helloterra.app's DNS is managed.

## 1. Run it locally first

```bash
pip install -r requirements.txt
TERRACOTTA_DEV=1 python app.py      # login is skipped in dev mode
# open http://localhost:5000
```

To test the real login locally, copy `.env.example` to `.env`, fill it in, and run `python app.py` without `TERRACOTTA_DEV`. The app reads `.env` automatically.

## 2. Create the Railway service

1. On railway.com: **New Project** → **Deploy from GitHub repo** → pick `sank314/terracotta`, branch `main`.
2. Railway detects Python from `requirements.txt` and starts the app with the `Procfile` (gunicorn). It redeploys on every push to `main`.

## 3. Add a volume (so logs survive deploys)

Railway's disk is wiped on every deploy. The query log and the learning engine's memory need a volume:

1. In the project canvas, add a **Volume** and attach it to the Terracotta service.
2. Set the mount path to `/data`.

## 4. Set the environment variables

Service → **Variables**. Use `.env.example` as the checklist:

| Variable | What to put |
|---|---|
| `SECRET_KEY` | Output of `python -c "import secrets; print(secrets.token_hex(32))"` |
| `INVITES` | `email:code` pairs, comma-separated. One per person. |
| `ADMIN_EMAILS` | Your two emails (they also need to be in `INVITES`) |
| `CONTACT_EMAIL` | Address for "Request access" (optional) |
| `LOG_DIR` | `/data/logs` |
| `MEMORY_DIR` | `/data/memory` |
| `GROQ_API_KEY` | Optional, used only by the discovery engine |

Never set `TERRACOTTA_DEV` on Railway, because it turns login off.

**Staying quiet before launch:** by default the site tells search engines not to list it (a `noindex` tag, an `X-Robots-Tag` header, and a `robots.txt` that blocks crawlers). People with the link can still open it. When you're ready to go public, add `ALLOW_INDEXING=1`.

To invite someone, add `their@email.com:theircode` to `INVITES`. Railway redeploys, and they can sign in. To remove someone, delete their pair. Their session stops working on their next click.

## 5. Point helloterra.app at it

1. Service → **Settings** → **Public Networking** → **+ Custom Domain** → enter `helloterra.app`. Railway shows a **CNAME** record and a **TXT** record.
2. Add **both** records at your DNS provider exactly as shown. The domain won't verify with only the CNAME.
3. `helloterra.app` is a root domain, so the provider must support CNAME flattening or ALIAS records (Cloudflare and Namecheap do; GoDaddy and Route 53 don't). If yours doesn't, move the domain's nameservers to Cloudflare (free) and add the records there.
4. On Cloudflare with the orange cloud (proxy) on, set SSL/TLS to **Full**, not Full (Strict).
5. Wait for the green check. Railway issues the HTTPS certificate automatically, usually within an hour.
6. Optionally add `www.helloterra.app` the same way.

## 6. Check it's live

- `https://helloterra.app/health` should return `"status": "ok"`, `"entries": 100`, and `"auth_configured": true`.
- `https://helloterra.app/app` should redirect to the sign-in page.
- Sign in, run a search, download the PDF, then check `/admin/queries` to confirm the search was logged.

`/health` also lists each engine as `loaded` or `not loaded` with the reason, so a broken engine doesn't take down the site.
