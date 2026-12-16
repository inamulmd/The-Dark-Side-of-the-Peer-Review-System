"""Grant the first admin role to an already verified local account."""

import argparse

from sqlalchemy import create_engine, text

from app.config import settings
from app.db import audit


def bootstrap(email: str) -> None:
    engine = create_engine(settings().url(migration=True), hide_parameters=True)
    with engine.begin() as conn:
        conn.execute(text("LOCK TABLE user_roles IN EXCLUSIVE MODE"))
        if conn.scalar(text("SELECT 1 FROM user_roles WHERE role='admin'")):
            raise SystemExit("An administrator already exists. Use the account directory.")
        uid = conn.scalar(
            text("SELECT id FROM users WHERE email=:email AND status='active' FOR UPDATE"),
            {"email": email.strip().lower()},
        )
        if not uid:
            raise SystemExit("Verify this account before granting access.")
        conn.execute(text("INSERT INTO user_roles(account,role) VALUES (:id,'admin')"), {"id": uid})
        conn.execute(text("DELETE FROM credentials WHERE account=:id"), {"id": uid})
        audit(conn, None, "admin_bootstrapped", uid)
    print("Administrator granted. Sign in again and switch workspace.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("email")
    bootstrap(parser.parse_args().email)
