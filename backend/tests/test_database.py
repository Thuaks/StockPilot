
from sqlalchemy import inspect, text

from app.db.session import Base


def test_database_connection(db_session):
    database_name = db_session.execute(
        text("SELECT current_database()")
    ).scalar_one()

    assert database_name == "stockpilot_test_db"


def test_all_model_tables_are_created(db_session):
    inspector = inspect(db_session.bind)

    database_tables = set(inspector.get_table_names())
    model_tables = set(Base.metadata.tables.keys())

    missing_tables = model_tables - database_tables

    assert not missing_tables, (
        f"Missing database tables: {missing_tables}"
    )
