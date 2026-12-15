from sqlalchemy import inspect, text
from app.database.connection import engine

inspector = inspect(engine)

print("TABLES:", inspector.get_table_names())

for table in ["company", "user", "lead"]:
    print(f"\n{table.upper()} COLUMNS:")
    print([column["name"] for column in inspector.get_columns(table)])

with engine.connect() as connection:
    print("\nLEAD COUNT:")
    print(connection.execute(text("SELECT COUNT(*) FROM lead")).scalar())

    print("\nCOMPANIES:")
    print(connection.execute(
        text("SELECT id, name FROM company")
    ).fetchall())

    print("\nUSERS:")
    print(connection.execute(
        text('SELECT id, company_id, role, is_active FROM "user"')
    ).fetchall())
