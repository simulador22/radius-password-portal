# RADIUS Password Reset Portal (Sanitized Demo)

Self-service password reset portal for FreeRADIUS environments.

This project is a Flask-based web application that allows users to securely reset their passwords stored in a FreeRADIUS-compatible MariaDB/MySQL database.

This repository is a **sanitized portfolio version** of a real internal production tool.  
All organization-specific references (domains, IPs, emails, credentials) were removed and replaced with environment-based configuration.

---

## Features

- Username-based password reset request
- One-time token generation with expiration
- Optional SMTP email delivery
- Bcrypt hashing for portal-side password storage
- Automatic update of FreeRADIUS `radcheck` table
- Environment-based configuration (no hardcoded secrets)
- Clean, modern UI (dark theme)

---

## Project Structure

```
radius-portal-demo/
├── app/
│   └── app.py
├── templates/
│   ├── solicitar_reset.html
│   └── reset_password.html
├── docs/
│   └── schema.sql
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Database

This demo includes **schema only** (no data):

```
docs/schema.sql
```

Main tables used by the portal:

- `usuarios_radius`
  - Stores portal users
  - Fields include username, email, active flag, bcrypt hash

- `password_reset_tokens`
  - Stores reset tokens with expiration timestamp

- `radcheck` (FreeRADIUS table)
  - Updated with `Cleartext-Password` after password reset

Other FreeRADIUS tables may exist depending on deployment.

---

## Configuration

Create a `.env` file based on the example:

```bash
cp .env.example .env
```

### Required Variables

```
FLASK_SECRET_KEY
DB_HOST
DB_PORT
DB_NAME
DB_USER
DB_PASSWORD
BASE_URL
```

### Optional (SMTP Configuration)

Enable email sending:

```
SMTP_ENABLED=1
SMTP_HOST
SMTP_PORT
SMTP_USE_TLS=1
SMTP_USER
SMTP_PASSWORD
MAIL_FROM
```

If `SMTP_ENABLED=0`, the app runs normally for local demo/testing and will not send emails.

---

## Local Development

Create virtual environment and install dependencies:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Run the application:

```bash
python3 app/app.py
```

Open in browser:

```
http://localhost:5000
```

---

## Security Notes

- Never commit real secrets (`.env` is ignored via `.gitignore`)
- Enforce HTTPS in production
- Consider rate limiting / CAPTCHA to reduce abuse
- Keep token TTL short (default: 60 minutes)
- Invalidate tokens after use
- Review how credentials are stored/updated according to your FreeRADIUS policy

---

## Disclaimer

This is a sanitized demo of a real internal tool.  
Any organization-specific references were removed.

---

## Author

Rodrigo Esquivel  
Backend / DevOps / Network Automation  
San Carlos de Bariloche, Argentina
