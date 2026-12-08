# Terracotta on Cloudflare Workers

This folder puts the same Flask app on Cloudflare Workers (free plan) and serves it at helloterra.app. Nothing here changes how the app runs elsewhere: `python app.py`, the `Procfile` and `requirements.txt` still work as before.

## What works on Cloudflare, and what doesn't yet

| Part | On Cloudflare free | Why |
|---|---|---|
| Home page, login, search, JSON search, admin page | Works | Tested on Cloudflare's local runtime |
| PDF reports | Off; the button is hidden | The PDF library pushes the upload to 3.7 MB; the free limit is 3 MB |
| Query log | Not stored; the admin page says so | Workers has no writable disk. Moving it to Cloudflare D1 (free) fixes this |
| Discovery, serendipity and learning engines | Off; `/health` lists each reason | They need `requests`, `h5py`, the 9 MB LINCS files and a writable folder |

## One-time setup in the Cloudflare dashboard

1. **Workers & Pages → Create → Import a repository.** Pick `sank314/terracotta`.
2. Set these build settings:
   - Root directory: `cloudflare`
   - Deploy command: `uv run pywrangler deploy`
3. **Settings → Variables and Secrets.** Add each of these as a secret:
   - `SECRET_KEY`: make one with `python -c "import secrets; print(secrets.token_hex(32))"`
   - `INVITES`: `email:code` pairs, comma-separated
   - `ADMIN_EMAILS`: who can open `/admin/queries`
   - Optional: `CONTACT_EMAIL`, and `ALLOW_INDEXING=1` on launch day
   - Never set `TERRACOTTA_DEV`. It turns login off.
4. **Settings → Domains & Routes → Add → Custom domain** → `helloterra.app`. Cloudflare creates the DNS record itself. Remove any older record for that name first.

After that, every push to the connected branch redeploys the site.

## Run it locally the Cloudflare way

```bash
cd cloudflare
cp .dev.vars.example .dev.vars
uv run pywrangler dev
```

Then open http://localhost:8787. You need `uv` and Node.js installed.

## How it fits together

- `wrangler.jsonc` is Cloudflare's config. Before every run it calls `build_worker.py`.
- `build_worker.py` copies `app.py`, `core/`, `engines/`, `templates/`, `static/` and `data/failures.csv` into `cloudflare/src/` and writes the entry file `src/worker.py`. `src/` is generated, so it is not committed.
- `pyproject.toml` lists the Python packages Cloudflare bundles. Only Flask for now.

Cloudflare limits to keep in mind on the free plan: the upload must stay under 3 MB compressed (it is about 0.75 MB now), and each request gets a small CPU budget. Search over 1,000 cases ran fine locally, but local runs don't enforce that budget, so check the first real deploy.
