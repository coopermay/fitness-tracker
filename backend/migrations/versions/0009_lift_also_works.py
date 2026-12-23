"""other muscle groups a lift works, per lift

Revision ID: 0009_lift_also_works
Revises: 0008_login_approval
Create Date: 2026-12-22

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '0009_lift_also_works'
down_revision: Union[str, Sequence[str], None] = '0008_login_approval'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Muscle group ids, besides the lift's own group. Every existing lift starts empty.
    op.add_column(
        'lifts',
        sa.Column(
            'also_works_ids',
            postgresql.ARRAY(sa.Integer()),
            nullable=False,
            server_default='{}',
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('lifts', 'also_works_ids')
