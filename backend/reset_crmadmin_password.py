from getpass import getpass
from sqlmodel import Session, select

from app.database.connection import engine
from app.models.user import User
from app.core.auth_security import hash_password

username = "crmadmin"

password = getpass("Enter new password (hidden): ")
confirm = getpass("Confirm new password: ")

if len(password) < 12 or len(password) > 128:
    raise SystemExit("Password must be between 12 and 128 characters.")

if password != confirm:
    raise SystemExit("Passwords do not match. No changes made.")

with Session(engine) as session:
    user = session.exec(
        select(User).where(User.username == username)
    ).first()

    if user is None:
        raise SystemExit("crmadmin account not found. No changes made.")

    user.hashed_password = hash_password(password)
    session.add(user)
    session.commit()

print("Password updated successfully for existing crmadmin account.")
