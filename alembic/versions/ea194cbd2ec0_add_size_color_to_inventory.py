"""add size color to inventory

Revision ID: ea194cbd2ec0
Revises: ae37ef19fc1c
Create Date: 2026-03-23 12:30:56.170162

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ea194cbd2ec0'
down_revision: Union[str, Sequence[str], None] = 'ae37ef19fc1c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    pass

def downgrade() -> None:
    pass
