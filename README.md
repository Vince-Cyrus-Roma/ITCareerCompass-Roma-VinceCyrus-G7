# IT Career Compass

**IT Career Compass** is a web-based IT career guidance and analytics system built with Python, Django, and PostgreSQL (Supabase). It helps college IT students explore four IT career specializations—**Coding**, **UI/UX Design**, **Networking**, and **Cybersecurity**—and discover which path aligns best with their interests.

---

## Tech Stack
- **Backend:** Python 3.15, Django
- **Database:** PostgreSQL (Supabase)
- **Frontend:** Django Templates, Bootstrap 5, Chart.js
- **Analytics:** `pandas`, `numpy`
- **Production Server & Static Files:** `gunicorn`, `whitenoise`

---

## Implemented Features

### Standard Features (Project Development 1)
- **Account Registration & Authentication:** Sign up (`Student` role by default), log in, and CSRF-protected log out.
- **User Profile:** Logged-in users can view and update their first name, last name, and email.
- **Role-Based Dashboards:** Separate views and navigation for `Student` and `Administrator` (`ADMIN`) roles.

### Core Feature Vertical Slice (Project Development 2 — Career Interest Quiz)
- **Admin Career & Question Management (`/admin-panel/`):**
  - Full CRUD for **Career Paths** (with case-insensitive duplicate validation and `PROTECT` deletion guard when choices reference a career).
  - Full CRUD for **Quiz Questions** and inline **Quiz Choices** (enforcing at least 2 active choices per question).
  - View recent student quiz attempts and inspect individual results.
- **Student Career Interest Quiz (`/quiz/`):**
  - Dynamic multiple-choice quiz rendered from active database questions (all questions required).
  - Rule-based scoring calculates `top_career` and a percentage breakdown across all career paths.
  - Saves `QuizAttempt` and `QuizAnswer` records to PostgreSQL/Supabase linked to the logged-in user.
  - **Quiz History & Attempt Management:** Students can view past results (`/quiz/results/<id>/`), retake the quiz, and delete their own attempts (`/quiz/results/<id>/delete/`).
- **Access Control & Ownership:** Students cannot access `/admin-panel/` (`403`), admins cannot submit student quiz attempts, and students receive `404` if they try to view or delete another student's attempt.

### Hardening (Project Development 3)
- **Account Validation:** Required, whitespace-stripped, case-insensitive unique email enforcement on signup and profile updates.
- **Quiz Integrity & PD2 Fixes:** `on_delete=PROTECT` prevents deleting or removing questions/choices with existing student answers; duplicate choice text per question is rejected; results display all tied top careers; quiz page includes a live progress indicator.
- **Error Handling:** Custom `403`, `404`, and `500` error templates (active when `DJANGO_DEBUG=False` in `.env`).

### Final Increment Features (Career Exploration, Skills Gap Analysis, Feedback & Analytics)
- **Career Exploration Module (`/explore/`, `/explore/<id>/`):** Detailed pages for each IT career specialization (**Coding**, **UI/UX Design**, **Networking**, **Cybersecurity**) with descriptions, sample job roles, required skills with target proficiency levels, and free learning resources.
- **Skills Assessment & Gap Analysis (`/skills/assess/`, `/skills/results/<id>/`):** Students rate their proficiency (1–5) on each required skill for a chosen career, and the system calculates readiness percentage, per-skill gaps against target levels, and recommended free learning resources.
- **User Feedback Survey (`/feedback/`):** Students submit satisfaction ratings (overall, quiz helpfulness, ease of use) and comments.
- **Pandas Analytics Dashboard (`/analytics/`):** Admin-only dashboard powered by `pandas` that cleans, groups, and summarizes quiz career preferences, common skill gaps, and feedback survey ratings with interactive Chart.js visualizations.

---

## Setup & Installation

### 1. Clone the repository
```bash
git clone https://github.com/Vince-Cyrus-Roma/ITCareerCompass-Roma-VinceCyrus-G7.git
cd ITCareerCompass-Roma-VinceCyrus-G7
```

### 2. Create and activate a virtual environment
```bash
python -m venv venv
# Windows (cmd / PowerShell)
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure environment variables
Create a `.env` file in the project root (never commit `.env`):
```env
DJANGO_SECRET_KEY=your-secret-key
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DB_NAME=postgres
DB_USER=your-supabase-user
DB_PASSWORD=your-supabase-password
DB_HOST=your-supabase-host
DB_PORT=5432
```

### 5. Apply migrations and seed starter quiz data
```bash
python manage.py migrate
python manage.py seed_quiz
```

### 6. Create an admin account (optional)
```bash
python manage.py createsuperuser
```
*(Superusers are automatically assigned the `ADMIN` role.)*

### 7. Run the development server
```bash
python manage.py runserver
```
Open `http://127.0.0.1:8000/` in your browser.

---

## Running Automated Tests
```bash
python manage.py test
# or with verbose output:
python manage.py test -v 2
```
*(Test runs automatically use an in-memory SQLite database unless `TEST_USE_POSTGRES=True` is set.)*

---

## Test Accounts
| Role | Username | Password |
|------|----------|----------|
| Administrator | `admin_test` | `Compass@Admin26` |
| Student | `student_test` | `Compass@Student26` |

*(These accounts exist in the project's Supabase database. If you use your own database, create them with `python manage.py shell` or register a new student account.)*

---

## Deployment

**Live site:** https://itcareercompass-g7.onrender.com

> The site runs on a free Render instance, which sleeps when unused. The first load after a quiet period can take about 50 seconds.

- **Hosting platform:** Render (Web Service, Free instance, Singapore region), deployed from the `main` branch over HTTPS
- **Database:** Supabase (managed PostgreSQL), using the Session pooler connection
- **Python version on Render:** 3.14.10 (local development used 3.15)

### Deployment Steps Followed

1. Configured `career_compass/settings.py` for production: `DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` and the database credentials are read from environment variables; `WhiteNoiseMiddleware` and `STATIC_ROOT` serve static files; secure cookies and the HTTPS redirect turn on when `DEBUG` is off.
2. Added `gunicorn` and `whitenoise` to `requirements.txt`.
3. Created a Render Web Service connected to the `main` branch with:
   - **Build command:** `pip install -r requirements.txt && python manage.py collectstatic --no-input && python manage.py migrate`
   - **Start command:** `gunicorn career_compass.wsgi:application`
4. Set the environment variables on Render (never committed to the repository): `PYTHON_VERSION`, `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`.
5. Migrations are applied to the hosted Supabase database on every deploy by the build command. Starter data was added once with `python manage.py seed_quiz`, which is safe to re-run.
6. Render redeploys automatically whenever `main` changes. Work is done on branches, merged into `develop` by pull request, then into `main`.
7. Verified the live site over HTTPS: login, quiz, career exploration, skills assessment, feedback, analytics, and the custom 404 page.