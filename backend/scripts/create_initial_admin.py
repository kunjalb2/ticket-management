"""Bootstrap the first Super Admin (research D5).

Run manually after `alembic upgrade head`:
    set INITIAL_ADMIN_EMAIL=... & set INITIAL_ADMIN_NAME=... &
    set INITIAL_ADMIN_PASSWORD=... &
    python scripts/create_initial_admin.py

Refuses to run if an active super_admin already exists.
"""

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import func, select  # noqa: E402

from app.core.database import get_session_factory  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models.base import UserRole  # noqa: E402
from app.models.user import User  # noqa: E402


async def main() -> None:
    name = os.environ.get("INITIAL_ADMIN_NAME")
    email = (os.environ.get("INITIAL_ADMIN_EMAIL") or "").strip().lower()
    password = os.environ.get("INITIAL_ADMIN_PASSWORD")

    missing = [k for k, v in {
        "INITIAL_ADMIN_NAME": name,
        "INITIAL_ADMIN_EMAIL": email,
        "INITIAL_ADMIN_PASSWORD": password,
    }.items() if not v]
    if missing:
        print(f"Missing environment variables: {', '.join(missing)}")
        sys.exit(2)

    async with get_session_factory()() as db:
        count = (
            await db.execute(
                select(func.count())
                .select_from(User)
                .where(User.role == UserRole.super_admin, User.is_active.is_(True))
            )
        ).scalar_one()
        if count:
            print("An active Super Admin already exists — refusing to create another.")
            sys.exit(1)
        db.add(
            User(
                full_name=name,
                email=email,
                password_hash=hash_password(password),
                role=UserRole.super_admin,
                team_id=None,
                is_active=True,
            )
        )
        await db.commit()
    print("Initial Super Admin created.")


if __name__ == "__main__":
    asyncio.run(main())
