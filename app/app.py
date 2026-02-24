from flask import Flask, render_template, request, redirect, url_for, flash
import os
import mysql.connector
import secrets
from datetime import datetime, timedelta
import smtplib
from email.message import EmailMessage
import bcrypt

# Optional: load .env if python-dotenv is installed
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass


# =========================
# Config via Environment
# =========================

def env_bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name, str(default)).strip().lower()
    return val in ("1", "true", "yes", "y", "on")


APP_NAME = os.getenv("APP_NAME", "RADIUS Password Portal")
DEBUG = env_bool("DEBUG", False)

# Flask
SECRET_KEY = os.getenv("FLASK_SECRET_KEY", os.getenv("SECRET_KEY", "change-me"))

# Database (MariaDB/MySQL)
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "radius_app")
DB_PASSWORD = os.getenv("DB_PASSWORD", "change-me")
DB_NAME = os.getenv("DB_NAME", "radius")

# Public URL (used to build reset links)
BASE_URL = os.getenv("BASE_URL", "http://localhost:5000").rstrip("/")

# SMTP (optional)
SMTP_ENABLED = env_bool("SMTP_ENABLED", False)
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.example.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "25"))
SMTP_TIMEOUT = int(os.getenv("SMTP_TIMEOUT", "10"))
SMTP_USE_TLS = env_bool("SMTP_USE_TLS", False)
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
FROM_EMAIL = os.getenv("MAIL_FROM", "no-reply@example.com")

# Reset token TTL
RESET_TOKEN_TTL_MIN = int(os.getenv("RESET_TOKEN_TTL_MIN", "60"))

app = Flask(__name__)
app.secret_key = SECRET_KEY


def get_db():
    return mysql.connector.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        connection_timeout=5,
    )


# =========================
# Email
# =========================

def send_reset_email(to_email: str, username: str, token: str) -> None:
    """
    Sends a reset link by email if SMTP is enabled.
    If SMTP is disabled, it will just log a warning in DEBUG mode.
    """
    reset_link = f"{BASE_URL}/reset-password/{token}"

    if not SMTP_ENABLED:
        if DEBUG:
            print(f"[DEBUG] SMTP_DISABLED: reset link for {username} would be: {reset_link}")
        return

    msg = EmailMessage()
    msg["Subject"] = f"{APP_NAME} - Password reset"
    msg["From"] = FROM_EMAIL
    msg["To"] = to_email

    cuerpo = f"""Hola {username},

Se solicitó un cambio de contraseña para tu usuario.

Para establecer una nueva contraseña, abrí el siguiente enlace (válido por {RESET_TOKEN_TTL_MIN} minutos):

{reset_link}

Si vos no solicitaste este cambio, ignorá este correo.

Saludos,
Soporte / Infraestructura
"""
    msg.set_content(cuerpo)

    if DEBUG:
        print(f"[DEBUG] Connecting SMTP {SMTP_HOST}:{SMTP_PORT} TLS={SMTP_USE_TLS} to={to_email}")

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=SMTP_TIMEOUT) as server:
        server.ehlo()
        if SMTP_USE_TLS:
            server.starttls()
            server.ehlo()

        if SMTP_USER and SMTP_PASSWORD:
            server.login(SMTP_USER, SMTP_PASSWORD)

        server.send_message(msg)

    if DEBUG:
        print("[DEBUG] Reset email sent")


# =========================
# Routes
# =========================

@app.route("/", methods=["GET", "POST"])
@app.route("/solicitar-reset", methods=["GET", "POST"])
def solicitar_reset():
    if request.method == "POST":
        username = request.form.get("username", "").strip()

        if DEBUG:
            print(f"[DEBUG] POST /solicitar-reset username={username!r}")

        if not username:
            flash("Debes ingresar tu usuario.", "danger")
            return redirect(url_for("solicitar_reset"))

        # Always show the same message (avoid username enumeration)
        flash("Si el usuario existe, se enviará un correo con instrucciones.", "info")

        user = None
        token = None

        try:
            conn = get_db()
            cur = conn.cursor(dictionary=True)

            cur.execute(
                "SELECT username, email FROM usuarios_radius WHERE username = %s AND is_active = 1",
                (username,),
            )
            user = cur.fetchone()

            if not user:
                if DEBUG:
                    print("[DEBUG] Usuario no encontrado o inactivo")
                cur.close()
                conn.close()
                return redirect(url_for("solicitar_reset"))

            # Create token
            token = secrets.token_urlsafe(48)
            expires_at = datetime.utcnow() + timedelta(minutes=RESET_TOKEN_TTL_MIN)

            cur.execute(
                """
                INSERT INTO password_reset_tokens (username, token, expires_at)
                VALUES (%s, %s, %s)
                """,
                (username, token, expires_at),
            )

            conn.commit()
            cur.close()
            conn.close()

            if DEBUG:
                print(f"[DEBUG] Token generated for {username}")

        except Exception as e:
            if DEBUG:
                print(f"[ERROR] DB error: {e}")
            flash("Hubo un problema con la base de datos. Contactá a soporte.", "danger")
            return redirect(url_for("solicitar_reset"))

        # Send email (optional)
        try:
            send_reset_email(user.get("email", ""), username, token)
            flash("Se enviará un correo con instrucciones.", "success")
        except Exception as e:
            if DEBUG:
                print(f"[ERROR] SMTP error: {e}")
            flash("Hubo un error enviando el correo. Contactá a soporte.", "danger")

        return redirect(url_for("solicitar_reset"))

    return render_template("solicitar_reset.html", app_name=APP_NAME)


@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    try:
        conn = get_db()
        cur = conn.cursor(dictionary=True)

        cur.execute(
            "SELECT username, expires_at FROM password_reset_tokens WHERE token = %s",
            (token,),
        )
        row = cur.fetchone()

        if not row:
            cur.close()
            conn.close()
            flash("El enlace no es válido o ya fue utilizado.", "danger")
            return redirect(url_for("solicitar_reset"))

        username = row["username"]
        expires_at = row["expires_at"]

        if datetime.utcnow() > expires_at:
            cur.execute("DELETE FROM password_reset_tokens WHERE token = %s", (token,))
            conn.commit()
            cur.close()
            conn.close()
            flash("El enlace ha expirado.", "danger")
            return redirect(url_for("solicitar_reset"))

        if request.method == "POST":
            pass1 = request.form.get("password1", "")
            pass2 = request.form.get("password2", "")

            if pass1 != pass2:
                flash("Las contraseñas no coinciden.", "danger")
                return redirect(request.url)

            if len(pass1) < 8:
                flash("La contraseña debe tener al menos 8 caracteres.", "danger")
                return redirect(request.url)

            # Hash bcrypt for portal user table
            hashed = bcrypt.hashpw(pass1.encode(), bcrypt.gensalt()).decode()

            # Update portal table
            cur.execute(
                "UPDATE usuarios_radius SET password_hash = %s WHERE username = %s",
                (hashed, username),
            )

            # Update radcheck for FreeRADIUS (Cleartext-Password)
            # NOTE: In real deployments you may prefer other methods depending on your auth stack.
            cur.execute(
                "DELETE FROM radcheck WHERE username = %s",
                (username,),
            )
            cur.execute(
                """
                INSERT INTO radcheck (username, attribute, op, value)
                VALUES (%s, 'Cleartext-Password', ':=', %s)
                """,
                (username, pass1),
            )

            # Invalidate token
            cur.execute(
                "DELETE FROM password_reset_tokens WHERE token=%s",
                (token,),
            )

            conn.commit()
            cur.close()
            conn.close()

            if DEBUG:
                print(f"[DEBUG] Password changed for {username}")

            flash("Contraseña cambiada correctamente.", "success")
            return redirect(url_for("solicitar_reset"))

        cur.close()
        conn.close()
        return render_template("reset_password.html", username=username, token=token, app_name=APP_NAME)

    except Exception as e:
        if DEBUG:
            print(f"[ERROR] reset_password: {e}")
        flash("Ocurrió un error al procesar el enlace.", "danger")
        return redirect(url_for("solicitar_reset"))


if __name__ == "__main__":
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "5000"))
    app.run(host=host, port=port, debug=DEBUG)
