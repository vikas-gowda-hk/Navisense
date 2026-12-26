import app.models  # noqa: F401  (registers every table)
from alembic import context
from app.core.config import get_settings
from app.core.db import Base
from geoalchemy2 import alembic_helpers
from sqlalchemy import create_engine

URL = get_settings().sqlalchemy_url
options = dict(target_metadata=Base.metadata, include_object=alembic_helpers.include_object,
               process_revision_directives=alembic_helpers.writer, render_item=alembic_helpers.render_item)

if context.is_offline_mode():
    context.configure(url=URL, literal_binds=True, **options)
    with context.begin_transaction():
        context.run_migrations()
else:
    with create_engine(URL).connect() as connection:
        context.configure(connection=connection, **options)
        with context.begin_transaction():
            context.run_migrations()
