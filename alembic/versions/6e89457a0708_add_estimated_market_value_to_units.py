"""Add estimated_market_value to units

Revision ID: 6e89457a0708
Revises: 38d524d37532
Create Date: 2025-08-07 23:48:54.168149

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6e89457a0708'
down_revision: Union[str, Sequence[str], None] = '38d524d37532'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("units", sa.Column("estimated_market_value", sa.Float(), nullable=True))

def downgrade() -> None:
    op.drop_column("units", "estimated_market_value")
