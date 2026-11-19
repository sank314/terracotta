# Terracotta

Private repo for Terracotta. Start with docs/BRIEF.md for what we're building.

## Run locally

```bash
pip install -r requirements.txt
TERRACOTTA_DEV=1 python app.py   # dev mode skips login
```

Open http://localhost:5000. Deployment, environment variables and the domain setup are in [docs/DEPLOY.md](docs/DEPLOY.md).

## Layout

- `app.py`: Flask app (home, `/app` search, PDF report, `/health`, login, `/admin/queries`)
- `core/`: dataset loading and search, login, query log, PDF report
- `templates/`, `static/`: frontend
- `engines/`: discovery, serendipity and learning engines, mounted under `/api/engines` (login required)
- `data/failures.csv`: the dataset, with `verified`, `checked_by` and `checked_date` columns
- `docs/BUYERS.md`: buyer target list (draft)
