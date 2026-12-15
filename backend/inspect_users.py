from sqlalchemy import text
from app.database.connection import engine

with engine.connect() as connection:
    result = connection.execute(
        text('SELECT id, username, email, role, is_active FROM "user"')
    )
    for row in result:
        print(row)
