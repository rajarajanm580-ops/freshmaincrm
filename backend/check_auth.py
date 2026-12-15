from getpass import getpass
from sqlmodel import Session, select
from app.database.connection import engine
from app.models.user import User
from app.core.auth_security import verify_password

username = input("Username: ").strip().lower()
password = getpass("Password (hidden): ")

with Session(engine) as session:
    user = session.exec(
        select(User).where(User.username == username)
    ).first()

    print("\n--- Authentication diagnostic ---")
    print("User exists:", user is not None)

    if user:
        print("Account active:", user.is_active)
        print("Password matches:", verify_password(
            password, user.hashed_password
        ))
