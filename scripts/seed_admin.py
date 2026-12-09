import os

from sqlalchemy import select

from src.core.security import hash_password
from src.db.session import SessionLocal
from src.modules.models.users_models import Roles, UserTable


def main() -> None:
    email = os.getenv("ADMIN_EMAIL", "admin@example.com").strip().lower()
    password = os.getenv("ADMIN_PASSWORD")
    name = os.getenv("ADMIN_NAME", "Admin")

    if not password:
        raise SystemExit("ADMIN_PASSWORD must be set to seed the admin user")

    with SessionLocal() as db:
        existing = db.scalar(select(UserTable).where(UserTable.email == email))
        if existing is not None:
            print(f"Admin {email} already exists, nothing to do")
            return

        db.add(
            UserTable(
                name=name,
                email=email,
                password_hash=hash_password(password),
                role=Roles.ADMIN,
            )
        )
        db.commit()
        print(f"Created admin user {email}")


if __name__ == "__main__":
    main()
