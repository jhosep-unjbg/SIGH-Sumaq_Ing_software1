import os
import sys

import pytest
from alembic import command
from alembic.config import Config

API_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if API_ROOT not in sys.path:
    sys.path.insert(0, API_ROOT)

# Configuración aislada para importar la aplicación durante las pruebas.
# Si existe TEST_DATABASE_URL, se utiliza exclusivamente esa base de datos.
# Si no existe, se usa una URL ficticia que no debe recibir conexiones.
os.environ["DATABASE_URL"] = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://test:test@127.0.0.1:1/test_database",
)

@pytest.fixture(scope="session")
def test_database_url():
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set TEST_DATABASE_URL to a dedicated PostgreSQL test database")

    config = Config(os.path.join(API_ROOT, "alembic.ini"))
    config.set_main_option("script_location", os.path.join(API_ROOT, "alembic"))
    config.set_main_option("prepend_sys_path", API_ROOT)
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    current_database_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = database_url
    try:
        command.upgrade(config, "head")
    finally:
        if current_database_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = current_database_url
    return database_url
