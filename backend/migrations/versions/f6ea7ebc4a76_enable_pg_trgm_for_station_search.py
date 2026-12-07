"""enable pg_trgm for station search

Revision ID: f6ea7ebc4a76
Revises: a29ade7ff59a
Create Date: 2026-12-07 15:37:51.090901

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f6ea7ebc4a76'
down_revision: Union[str, Sequence[str], None] = 'a29ade7ff59a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION pg_trgm")


def downgrade() -> None:
    op.execute("DROP EXTENSION pg_trgm")
