

### ✅ `README.md`

```markdown
# Construction Management System 🏗️

A full-stack construction management system built with **React** (frontend) and **Python** (backend) for estimating construction costs, managing projects, meetings, and documentation — integrated with a machine learning model for cost prediction.

---

## 🧰 Tech Stack

- **Frontend**: React (JSX, CSS)
- **Backend**: Python (Flask or similar)
- **Machine Learning**: Scikit-learn, Random Forest Regression
- **Data**: CSV / JSON
- **Version Control**: Git & GitHub


---
```
## 📁 Project Structure

```

MegaProject\_React/
├── backend/                       # Python backend for ML and API
│   ├── app/
│   ├── run.py                    # Flask app entry point
│   ├── train\_model.py           # ML model training
│   ├── \*.csv / \*.json           # Training and input data
│   └── \*.pkl                    # Trained ML model
│
├── Dashboard/                    # React frontend
│   ├── src/
│   │   ├── components/          # UI Components (Project, Cost, Schedule)
│   │   ├── assets/              # Static assets
│   │   └── App.jsx, index.js   # Entry files
│   ├── public/
│   └── package.json
│
├── .gitignore
├── README.md
└── ...

````
```
---

## 🚀 Features

- 📊 **Project Management** – Add/edit/view construction projects
- 💰 **Cost Estimation** – Predict budget based on input using ML
- 📅 **Schedule Management** – Schedule meetings and construction tasks
- 📂 **Document Handling** – Upload and view project documents
- 🤖 **Machine Learning Model** – Predicts construction cost based on dataset

---

## 🔧 Installation & Setup

### 1. Clone the Repository

```bash
git clone https://github.com/S14BF/construction-mgmt-sys.git
cd construction-mgmt-sys
````

---

### 2. Backend Setup (Flask + MySQL)

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python train_model.py
```

Edit `backend/.env` with your MySQL connection URL and a newly generated `SECRET_KEY`.
Use the format `mysql+pymysql://DB_USER:DB_PASSWORD@DB_HOST:3306/construction_mgmt`.
The app uses a local SQLite database only when `DATABASE_URL` is unset.

Apply the checked-in initial database migration from the `backend` folder:

```bash
flask --app run.py db upgrade
python run.py
```

The checked-in initial migration is for an empty database. Do not apply it to a
previously populated MySQL database as-is: the original `schema.sql` was not
included, so compatibility with existing tables and data has not been verified.
Back up and reconcile the existing schema before migrating that database.

The API is served under `/api/v1`. SQLAlchemy models define projects, tasks, task
templates, documents, meetings, and notifications. There is no legacy `schema.sql`
in this repository.

Company registration creates an Owner account. Owners create expiring, single-use
Architect/Sales invitation links and share them directly. Web sessions use
httpOnly JWT cookies and CSRF headers; API clients can request bearer tokens with
`X-Token-Transport: bearer`. Set `JWT_COOKIE_SECURE=true`, use a strong
`SECRET_KEY`, and restrict `CORS_ORIGINS` to your site before deploying. The
development rate-limit store is in-memory; configure `RATELIMIT_STORAGE_URI` to
a shared store such as Redis when running multiple workers.

The Phase 2 migration leaves pre-existing project, task, meeting, notification,
and document `company_id` values null instead of assigning old data to an arbitrary
new company. Such legacy records remain inaccessible until they are deliberately
reconciled with the correct company.

### Private project documents

New documents are attached to a company project and stored with a random key.
Uploads are limited to 10 MiB and PDF/JPG/JPEG/PNG content is checked against its
file signature. The original filename is retained as document metadata; uploaded
bytes and filenames are not written to application logs.

Local development uses the private folder configured by
`DOCUMENT_STORAGE_LOCAL_ROOT` (default `backend/instance/private_documents`).
For S3-compatible storage such as Cloudflare R2, set
`DOCUMENT_STORAGE_PROVIDER=s3`, `S3_ENDPOINT_URL`, `S3_BUCKET`,
`S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, and `S3_REGION`. Keep the bucket
private and do not enable public object access. If bucket versioning is enabled,
older object versions may remain after an application-level delete; set and
publish an appropriate retention policy. Document view/download URLs are
permission-checked before issuance and expire after 300 seconds by default
(configurable up to 900 seconds). Upload and delete audit rows record the actor
and document metadata, never file contents.

Documents that existed before Phase 3 have no project/storage key and are hidden
from the new API. Their old files may remain under `backend/app/uploads_new`;
review and securely migrate or remove them before deployment.

### Company usability

New companies receive editable, company-specific construction task templates.
Existing companies receive copies of their legacy templates during the Phase 4
migration; if none existed, they receive the standard defaults. Owners can edit
the company name and set an optional HTTPS logo URL from Company Settings.

The chatbot loads its model on the first request and reports an unavailable
model without preventing the rest of the application from starting. Cost
estimates are indicative only, based on synthetic data, and are not quotations.
Project forms show validation and API errors inline, and project/dashboard views
include loading and empty states.

## Production deployment (Phase 5)

### Deployment shape

Use a static-site host for `Dashboard/` and a Linux container host for the Flask
API. Provision **MySQL**, **Redis**, and a **private S3-compatible bucket**
separately or through your host. The Docker image runs Gunicorn as a non-root
user, writes access/error logs to stdout/stderr, and has a `/healthz` health
check that verifies database connectivity. Run migrations as a one-off
pre-deploy/release command, not concurrently from every web worker:

```bash
flask --app run.py db upgrade
```

Build from the repository root with `docker build -t construction-api .`.
Deploy the root `Dockerfile`; the container listens on the host-provided `PORT`.
Include `backend/model/cost_model.joblib` and `backend/model/metrics.json` in the
deployment source; the repository's ignore rules now allow these artifacts.
The Hugging Face chatbot model is downloaded when first used, so allow outbound
HTTPS and persist the `HF_HOME` cache if the host offers a suitable disk.

### Production environment

Set these in the hosting provider's secret/environment settings, never in Git:

```text
APP_ENV=production
LOG_LEVEL=INFO
DATABASE_URL=mysql+pymysql://DB_USER:DB_PASSWORD@DB_HOST:3306/construction_mgmt
SECRET_KEY=<at least 32 random characters>
CORS_ORIGINS=https://app.example.com
FRONTEND_URL=https://app.example.com
SMTP_HOST=<smtp-host>
SMTP_PORT=587
SMTP_USERNAME=<smtp-username>
SMTP_PASSWORD=<smtp-password>
SMTP_FROM_EMAIL=no-reply@example.com
SMTP_USE_TLS=true
RATELIMIT_STORAGE_URI=rediss://<user>:<password>@<redis-host>:<port>/<database>
JWT_COOKIE_SECURE=true
JWT_COOKIE_SAMESITE=Lax
DOCUMENT_STORAGE_PROVIDER=s3
S3_ENDPOINT_URL=https://<account-id>.r2.cloudflarestorage.com
S3_BUCKET=<private-bucket>
S3_ACCESS_KEY_ID=<access-key>
S3_SECRET_ACCESS_KEY=<secret-key>
S3_REGION=auto
```

Production startup rejects missing MySQL, HTTPS origin, secure-cookie,
TLS-enabled Redis, SMTP, or private S3 configuration. Configure SMTP using your
email provider's TLS-enabled server and keep its credentials in the hosting
provider's secret manager. The sign-in page's **Forgot password?** flow sends a
single-use reset link that expires after 30 minutes; responses do not reveal
whether an email has an account. Use a strong generated
`SECRET_KEY`, limit
CORS to the exact frontend origin, use HTTPS for the frontend, API, and object
storage, and use TLS for MySQL and Redis connections. Hosting platforms
normally terminate HTTPS at their reverse proxy; do not run Flask's development
server in production. Keep the frontend and API on the same site (for example
`app.example.com` and `api.example.com`) so `SameSite=Lax` cookies work as
expected. The API remains available to mobile clients using bearer tokens.

### Deploy sequence

1. Choose an API plan with at least 2 GB RAM (4 GB is the safer initial size),
   then provision MySQL, TLS-enabled Redis, and a private S3-compatible bucket.
   Add `app.example.com` and `api.example.com` and enable provider-managed HTTPS.
2. Put the production environment values above into the provider's secret
   manager. Generate a new key with
   `python -c "import secrets; print(secrets.token_urlsafe(48))"`; never reuse
   the example value. Confirm MySQL and Redis use TLS.
3. Build and deploy the API container from the repository root. Before serving
   traffic, take a database backup and run `flask --app run.py db upgrade` once
   as the provider's release/pre-deploy command.
4. Build `Dashboard/` with `VITE_API_URL=https://api.example.com/api/v1`, then
   publish `Dashboard/dist` to a static-site host with HTTPS. Keep the frontend
   and API on the same registrable domain for the configured `SameSite=Lax`
   authentication cookies.
5. Confirm `https://api.example.com/healthz` returns `{"status":"ok"}`. Register
   a disposable company, test an upload and company deletion, verify another
   company is unaffected, and check the sign-in, privacy, and terms pages.
6. Schedule the MySQL backup job and a separate object-storage backup policy.
   Restrict backup access, choose retention periods, and test a restore before
   using the service with real customer data.

For `Dashboard/`, set `VITE_API_URL=https://api.example.com/api/v1`, run
`npm ci && npm run build`, and publish `Dashboard/dist` as a static site. Add
the static site's exact HTTPS origin to `CORS_ORIGINS`.

### Hosting options and memory check

Prices and limits below were checked on **24 December 2026**. They are USD,
before tax, region, database, Redis, object-storage, bandwidth, and backup
charges; verify the provider's current calculator before purchasing.

| Option | Current relevant limits/pricing | Fit for this app |
| --- | --- | --- |
| [Render](https://render.com/pricing) | Free web service: 512 MB RAM, sleeps after 15 minutes idle, and has ephemeral local files. Paid compute: 512 MB for $7/month; 1 CPU / 2 GB for $25/month. | Use at least the 2 GB service. Render's listed relational database is PostgreSQL, so this MySQL app needs a separate MySQL provider; add Redis and object storage separately. Do not use the free service for real company data. [Free limits](https://render.com/docs/free) |
| [Railway](https://railway.com/pricing) | Free: $5 monthly usage credit, but at most 0.5 GB RAM per service and services sleep. Hobby: $5/month including $5 usage credit; resource billing is $10 per GB of memory-month and $20 per vCPU-month, with up to 48 GB per service. Railway lists one-click MySQL. | A 2 GB always-on API uses about $20/month in memory alone before CPU and other services; the first $5 of usage is included in Hobby. Budget for MySQL and Redis too. The free 0.5 GB service is not sufficient. |
| [Fly.io](https://fly.io/docs/about/pricing/) | `shared-cpu-2x` with 2 GB RAM is listed at $13.39 for 30 days in the lowest-priced regions; volumes are $0.15/GB-month. Managed Postgres Developer is $4/month. | The 2 GB machine is a possible API host, but the cited managed database is PostgreSQL, not MySQL. Add an external MySQL service or take on the operational burden of self-hosting/backing up MySQL. |
| [Cloudflare Pages](https://developers.cloudflare.com/pages/platform/limits/) | Static frontend: Free allows 500 builds/month, one concurrent build, 20-minute build timeout, and 25 MiB maximum per asset. | Good low-cost frontend host; it does not host this Flask API or MySQL database. |

The chatbot uses `sentence-transformers/all-MiniLM-L6-v2` in the API process,
and the cost model and scientific Python libraries are also loaded there.
**Do not select a 512 MB or 0.5 GB API plan. Use at least 2 GB RAM with the
container's single Gunicorn worker; 4 GB is the safer starting size.** This is
conservative sizing, not a measured production benchmark. Confirm peak memory
and first-request model-load time in a staging deployment before inviting
customers; multiple Gunicorn workers each load another model copy.

### Backups and operations

The deployment does not create backups automatically. Schedule
`python scripts/backup_mysql.py` from the `backend/` folder on a host with
`mysqldump` installed and `DATABASE_URL` configured. Set `BACKUP_DIR` to
durable storage outside the application container. The script writes a
compressed, single-transaction MySQL dump and does not put the password on the
command line. Upload backups to a separate encrypted location, set a retention
period, restrict access, and regularly test restoring into a staging database.
Also enable the database provider's own backups and a separate object-storage
backup policy; a database dump does not contain uploaded file bytes. If object
versioning is enabled, its older versions are retained according to the
provider's settings and must be included in your published deletion schedule.

The API's `/healthz` endpoint is suitable for a platform health check. Review
provider logs and memory/CPU metrics after deploy; application logs avoid
document contents and passwords. Keep the chatbot's one-worker setting unless
you have load-tested the memory cost of additional workers.

### Privacy, terms, and company deletion

Draft pages are available at `/privacy` and `/terms`, linked from registration
and sign-in. They are explicitly marked as drafts and contain placeholders for
the operator, contact details, retention schedule, governing law, and other
items that require your review. They are not legal advice and should not be
published as final policies without review by qualified counsel.

An Owner can permanently delete the company from **Company Settings** by
entering the exact company name. The endpoint removes company-scoped database
records, document audit rows, and stored project documents, then invalidates the
Owner's session. Deletion cannot remove data already copied into backups or
older object versions retained by the storage provider; publish and follow the
applicable retention periods in the privacy policy.

### 3. Frontend Setup (React + Vite)

```bash
cd Dashboard
npm install
copy .env.example .env
npm run dev
```

Set `VITE_API_URL` in `Dashboard/.env` to the backend API URL, such as
`http://localhost:5000/api/v1`. `Dashboard/.env.example` contains this local value.

---

---

## 📌 TODOs / Future Enhancements

* Export reports (PDF/Excel)

---


---

## 🙋‍♀️ Author

* **Shravani** – [GitHub Profile](https://github.com/S14BF)

---

```

---

```
