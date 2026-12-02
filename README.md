# IT Career Compass

**IT Career Compass** is a web-based IT career guidance and analytics system built with Python, Django, and PostgreSQL (Supabase). It helps college IT students explore four IT career specializations—**Coding**, **UI/UX Design**, **Networking**, and **Cybersecurity**—and discover which path aligns best with their interests.

---

## Tech Stack
- **Backend:** Python 3.15, Django 
- **Database:** PostgreSQL (Supabase) 
- **Frontend:** Django Templates, Bootstrap 5
- **Analytics Libraries (installed for upcoming analytics module):** `pandas`, `numpy`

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

## Planned Features (Upcoming)
- Career exploration pages (required skills, job roles, learning resources)
- Skills assessment and skills gap analysis
- Analytics dashboard using Pandas (career preference statistics and charts)
- User feedback survey