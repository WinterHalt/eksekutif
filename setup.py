import getpass
import os

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL


DB_HOST = os.getenv("DB_HOST", "172.16.96.21")
DB_USERNAME = os.getenv("DB_USERNAME", "kevin")
DB_DATABASE = os.getenv("DB_DATABASE", "db_simrs")
DB_PASSWORD = 'k3v1n$imr526#'


def get_engine(password=None, prompt=True):
    password = password or DB_PASSWORD or os.getenv("DB_PASSWORD")
    if not password and prompt:
        password = getpass.getpass("Database password: ")
    if not password:
        raise RuntimeError("Database password is not configured.")

    url = URL.create(
        "mysql+pymysql",
        username=DB_USERNAME,
        password=password,
        host=DB_HOST,
        database=DB_DATABASE,
        query={"charset": "utf8mb4"},
    )
    return create_engine(url, pool_pre_ping=True)


def test_connection(engine):
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))


if __name__ == "__main__":
    engine = get_engine()
    test_connection(engine)
    print("Database connection successful.")