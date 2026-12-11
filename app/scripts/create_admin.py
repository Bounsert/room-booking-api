import argparse
import getpass
import os
import sys

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import Role, User


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an admin user or promote an existing one")
    parser.add_argument("email")
    email = parser.parse_args().email.strip().lower()

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user:
            user.role = Role.ADMIN.value
            print(f"Promoted {email} to admin")
        else:
            password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Password: ")
            if len(password) < 8:
                sys.exit("Password must be at least 8 characters")
            db.add(
                User(email=email, hashed_password=hash_password(password), role=Role.ADMIN.value)
            )
            print(f"Created admin {email}")
        db.commit()


if __name__ == "__main__":
    main()
