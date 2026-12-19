"""new logins wait for the owner's approval by email

Revision ID: 0008_login_approval
Revises: 0007_users
Create Date: 2026-12-19

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0008_login_approval'
down_revision: Union[str, Sequence[str], None] = '0007_users'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('login_sessions', sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('login_sessions', sa.Column('approval_token_hash', sa.String(length=64), nullable=True))
    op.add_column('login_sessions', sa.Column('approval_expires_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('login_sessions', sa.Column('user_agent', sa.String(length=500), nullable=True))
    op.add_column('login_sessions', sa.Column('ip_address', sa.String(length=64), nullable=True))
    op.create_unique_constraint(
        'login_sessions_approval_token_hash_key', 'login_sessions', ['approval_token_hash']
    )
    # Devices that logged in before approvals existed stay logged in.
    op.execute("UPDATE login_sessions SET approved_at = created_at")


def downgrade() -> None:
    """Downgrade schema. Pending logins are dropped (they'd become logged in otherwise)."""
    op.execute("DELETE FROM login_sessions WHERE approved_at IS NULL")
    op.drop_constraint('login_sessions_approval_token_hash_key', 'login_sessions', type_='unique')
    for column in ['ip_address', 'user_agent', 'approval_expires_at', 'approval_token_hash', 'approved_at']:
        op.drop_column('login_sessions', column)
