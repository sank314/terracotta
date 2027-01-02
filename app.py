"""
Terracotta web app.

Routes
  /              home page: live standings and the next trials due (public)
  /bench         the full scoreboard: live forecasts, past trials, public tasks (public)
  /trial/<id>    one live trial and what each entrant forecast (public)
  /enter         how an outside team enters the live board (public)
  /open-trials.json   the open trials an entrant forecasts (public)
  /method        how tasks are built and scored, limits, neutrality policy (public)
  /app           search (invite-only)
  /app/report.pdf?q=...   PDF report for a search
  /api/search?q=...       same search as JSON
  /health        uptime check for Railway (public)
  /login, /logout
  /admin/queries query log (ADMIN_EMAILS only)
  /api/engines/...        discovery, serendipity and learning engines (login required)

Run locally:  TERRACOTTA_DEV=1 python app.py
"""

import csv
import importlib.util
import io
import json
import os
import secrets
from datetime import date

try:  # read .env for local runs; on Railway the variables are set in the dashboard
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from flask import (
    abort,
    Flask, Response, jsonify, redirect, render_template, request, session, url_for,
)

from core import auth, bench, querylog
from core.data import FAILURES, build_analysis, search, stats

ENGINE_STATUS = {}

# The PDF library is too large for some hosts (Cloudflare's free plan); hide the button there.
PDF_AVAILABLE = importlib.util.find_spec("reportlab") is not None


def register_engines(app):
    """
    Plug the engines in as blueprints under /api/engines. A broken or
    unconfigured engine is reported on /health instead of taking the
    whole site down.
    """
    engines = [
        ("discovery", "engines.discovery", "discovery_bp"),
        ("serendipity", "engines.serendipity", "serendipity_bp"),
        ("learning", "engines.recursive_learning", "learning_bp"),
    ]
    for name, module, attr in engines:
        try:
            mod = __import__(module, fromlist=[attr])
            bp = getattr(mod, attr)
            bp.before_request(auth.require_login_api)
            app.register_blueprint(bp, url_prefix="/api/engines")
            ENGINE_STATUS[name] = "loaded"
        except Exception as e:  # noqa: BLE001 — report any failure, keep serving
            ENGINE_STATUS[name] = f"not loaded: {type(e).__name__}: {e}"
    if not os.environ.get("GROQ_API_KEY") and ENGINE_STATUS.get("discovery") == "loaded":
        ENGINE_STATUS["discovery"] = "loaded (no GROQ_API_KEY: AI synthesis off)"


def create_app():
    app = Flask(__name__)

    secret = os.environ.get("SECRET_KEY")
    if not secret:
        print("WARNING: SECRET_KEY not set. Using a random key; everyone is logged out on restart.")
        try:
            secret = secrets.token_hex(32)
        except OSError:
            # Cloudflare Workers allows no randomness at startup. Start anyway and
            # answer every page with a clear message until the secret is added.
            secret = None
    app.config.update(
        SECRET_KEY=secret,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=not auth.dev_mode(),
        PERMANENT_SESSION_LIFETIME=60 * 60 * 24 * 30,
    )

    # Hidden from search engines until ALLOW_INDEXING=1 is set (i.e. launch day).
    allow_indexing = os.environ.get("ALLOW_INDEXING") == "1"

    @app.before_request
    def need_secret_key():
        if not app.secret_key and request.path != "/health":
            return "Terracotta isn't configured yet: add SECRET_KEY as a secret, then redeploy.", 503
        return None

    @app.after_request
    def no_index(resp):
        if not allow_indexing:
            resp.headers["X-Robots-Tag"] = "noindex, nofollow"
        return resp

    @app.route("/robots.txt")
    def robots():
        body = "User-agent: *\nAllow: /\n" if allow_indexing else "User-agent: *\nDisallow: /\n"
        return Response(body, mimetype="text/plain")

    @app.context_processor
    def inject():
        return {
            "allow_indexing": allow_indexing,
            "user": auth.current_user(),
            "is_admin": auth.is_admin(),
            "contact_email": os.environ.get("CONTACT_EMAIL", ""),
            "dataset": stats(),
            "pdf_available": PDF_AVAILABLE,
            "bench": bench.SUMMARY,
            "log_stored": querylog.stored(),
        }

    # ── public ──────────────────────────────────────────────────────────────
    app.jinja_env.filters["nice_date"] = bench.nice_date
    app.jinja_env.filters["month_label"] = bench.month_label
    app.jinja_env.globals["kind_label"] = bench.KIND_LABEL

    @app.route("/")
    def home():
        models, baselines = bench.leaderboard()
        f = bench.FORECAST
        return render_template("home.html", forecast=f, standings=bench.standings(), facts=bench.live_facts(),
                               next_up=bench.pick(f.get("next_up", [])[:6]),
                               disagree=bench.pick(f.get("disagree", [])[:3]),
                               models=models, baselines=baselines, results=bench.RESULTS)

    @app.route("/bench")
    def bench_page():
        models, baselines = bench.leaderboard()
        return render_template("bench.html", models=models, baselines=baselines, standings=bench.standings(),
                               results=bench.RESULTS, tasks=bench.PUBLIC_TASKS, forecast=bench.FORECAST,
                               facts=bench.live_facts())

    @app.route("/trial/<task_id>")
    def trial_page(task_id):
        row = bench.ROWS.get(task_id)
        if not row:
            abort(404)
        return render_template("trial.html", r=row, dossier=bench.DOSSIERS.get(task_id), forecast=bench.FORECAST)

    @app.route("/report/sample")
    def sample_report_page():
        if not bench.SAMPLE_REPORT:
            abort(404)
        return render_template("report.html", r=bench.SAMPLE_REPORT, forecast=bench.FORECAST)

    @app.route("/audit")
    def audit_page():
        rows = bench.set_aside()
        return render_template("audit.html", forecast=bench.FORECAST, rows=rows,
                               by_check=[r for r in rows if r["known_kind"] == "check"],
                               by_entrant=[r for r in rows if r["known_kind"] != "check"])

    @app.route("/enter")
    def enter_page():
        return render_template("enter.html", forecast=bench.FORECAST, facts=bench.live_facts(),
                               n_open=len(bench.OPEN_TRIALS.get("trials", [])))

    @app.route("/open-trials.json")
    def open_trials_file():
        return Response(json.dumps(bench.OPEN_TRIALS, ensure_ascii=False), mimetype="application/json", headers={
            "Content-Disposition": 'attachment; filename="terracotta-open-trials.json"'})

    @app.route("/method")
    def method_page():
        return render_template("method.html", results=bench.RESULTS, forecast=bench.FORECAST)

    @app.route("/health")
    def health():
        return jsonify({
            "status": "ok",
            "entries": len(FAILURES),
            "engines": ENGINE_STATUS,
            "auth_configured": bool(auth.invites()) or auth.dev_mode(),
        })

    # ── auth ────────────────────────────────────────────────────────────────
    @app.route("/login", methods=["GET", "POST"])
    def login():
        nxt = request.values.get("next") or url_for("search_page")
        if not nxt.startswith("/") or nxt.startswith("//"):
            nxt = url_for("search_page")  # no open redirects
        error = None
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            code = request.form.get("code", "")
            if auth.check_invite(email, code):
                session.clear()
                session.permanent = True
                session["email"] = email
                querylog.log("login", email=email)
                return redirect(nxt)
            querylog.log("login_failed", query=email)
            error = "That email and invite code don't match an invite."
        return render_template("login.html", error=error, next=nxt)

    @app.route("/logout")
    def logout():
        session.clear()
        return redirect(url_for("home"))

    # ── search ──────────────────────────────────────────────────────────────
    def run_search(kind):
        q = request.args.get("q", "").strip()[:200]
        results = search(q) if q else []
        if q:
            querylog.log(kind, query=q, email=auth.current_user(), n_results=len(results))
        return q, results

    @app.route("/app")
    @auth.login_required
    def search_page():
        q, results = run_search("search")
        analysis = build_analysis(results)
        return render_template("app.html", q=q, results=results, analysis=analysis)

    @app.route("/app/report.pdf")
    @auth.login_required
    def report_pdf():
        q, results = run_search("pdf")
        if not q:
            return redirect(url_for("search_page"))
        try:  # imported here so the site still starts on hosts without the PDF library
            from core.report import build_pdf
        except ImportError:
            return "PDF reports aren't available on this deployment yet.", 503
        pdf = build_pdf(q, results, build_analysis(results))
        slug = "".join(c if c.isalnum() else "-" for c in q.lower()).strip("-")[:40] or "report"
        return Response(pdf, mimetype="application/pdf", headers={
            "Content-Disposition": f'attachment; filename="terracotta-{slug}-{date.today()}.pdf"'
        })

    @app.route("/api/search")
    @auth.login_required
    def api_search():
        q, results = run_search("search")
        return jsonify({"query": q, "count": len(results), "analysis": build_analysis(results), "results": results})

    # ── admin ───────────────────────────────────────────────────────────────
    @app.route("/admin/queries")
    @auth.admin_required
    def admin_queries():
        if request.args.get("format") == "csv":
            rows = querylog.recent(limit=100000)
            buf = io.StringIO()
            w = csv.DictWriter(buf, fieldnames=["id", "ts", "email", "kind", "query", "n_results"])
            w.writeheader()
            w.writerows(rows)
            return Response(buf.getvalue(), mimetype="text/csv", headers={
                "Content-Disposition": f'attachment; filename="terracotta-queries-{date.today()}.csv"'
            })
        return render_template("admin.html", rows=querylog.recent(), summary=querylog.summary())

    register_engines(app)
    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=auth.dev_mode())
