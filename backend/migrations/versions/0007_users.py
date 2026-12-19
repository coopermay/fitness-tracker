"""users and logins; every table's rows belong to a user

Revision ID: 0007_users
Revises: 0006_lift_strength_machine
Create Date: 2026-12-19

Creates the owner (user 1, blank username and password) and gives them all
existing data. More users come from scripts/create_user.py.
"""
import hashlib
import secrets
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0007_users'
down_revision: Union[str, Sequence[str], None] = '0006_lift_strength_machine'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OWNER_ID = 1
# Children before parents, so the downgrade can delete other users' rows in order.
OWNED_TABLES = ['split_days', 'sets', 'lifts', 'machines', 'muscle_groups', 'gyms']


def hash_password(password: str) -> str:
    """A frozen copy of app.auth.hash_password (same format), so this migration never changes."""
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${salt.hex()}${digest.hex()}"


def upgrade() -> None:
    """Upgrade schema."""
    users = op.create_table(
        'users',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('username', sa.String(length=100), nullable=False),
        sa.Column('password_hash', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('uq_users_username', 'users', [sa.literal_column('lower(trim(username))')], unique=True)
    # The owner's choice: blank username and password.
    op.bulk_insert(users, [{'id': OWNER_ID, 'username': '', 'password_hash': hash_password('')}])
    op.execute("SELECT setval('users_id_seq', (SELECT max(id) FROM users))")

    op.create_table(
        'login_sessions',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=False, unique=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_login_sessions_user_id', 'login_sessions', ['user_id'])

    for table in OWNED_TABLES:
        # The server default fills existing rows with the owner, then goes away.
        op.add_column(table, sa.Column('user_id', sa.Integer(), nullable=False, server_default=str(OWNER_ID)))
        op.alter_column(table, 'user_id', server_default=None)
        op.create_foreign_key(f'{table}_user_id_fkey', table, 'users', ['user_id'], ['id'])
        op.create_index(f'ix_{table}_user_id', table, ['user_id'])

    # Names are unique per user now, not globally.
    for table in ['gyms', 'muscle_groups']:
        op.drop_index(f'uq_{table}_name', table_name=table)
        op.create_index(
            f'uq_{table}_user_name', table, ['user_id', sa.literal_column('lower(trim(name))')], unique=True
        )

    # Settings: from one row (id = 1) to one row per user.
    op.drop_constraint('ck_settings_single_row', 'settings', type_='check')
    op.add_column('settings', sa.Column('user_id', sa.Integer(), nullable=False, server_default=str(OWNER_ID)))
    op.alter_column('settings', 'user_id', server_default=None)
    op.drop_constraint('settings_pkey', 'settings', type_='primary')
    op.drop_column('settings', 'id')
    op.create_primary_key('settings_pkey', 'settings', ['user_id'])
    op.create_foreign_key('settings_user_id_fkey', 'settings', 'users', ['user_id'], ['id'])


def downgrade() -> None:
    """Downgrade schema. Keeps only the owner's data; everyone else's is deleted."""
    for table in [*OWNED_TABLES, 'settings']:
        op.execute(f"DELETE FROM {table} WHERE user_id <> {OWNER_ID}")

    op.drop_constraint('settings_user_id_fkey', 'settings', type_='foreignkey')
    op.drop_constraint('settings_pkey', 'settings', type_='primary')
    op.add_column('settings', sa.Column('id', sa.Integer(), nullable=False, server_default='1'))
    op.alter_column('settings', 'id', server_default=None)
    op.create_primary_key('settings_pkey', 'settings', ['id'])
    op.drop_column('settings', 'user_id')
    op.create_check_constraint('ck_settings_single_row', 'settings', 'id = 1')

    for table in ['gyms', 'muscle_groups']:
        op.drop_index(f'uq_{table}_user_name', table_name=table)
        op.create_index(f'uq_{table}_name', table, [sa.literal_column('lower(trim(name))')], unique=True)

    for table in OWNED_TABLES:
        op.drop_index(f'ix_{table}_user_id', table_name=table)
        op.drop_constraint(f'{table}_user_id_fkey', table, type_='foreignkey')
        op.drop_column(table, 'user_id')

    op.drop_index('ix_login_sessions_user_id', table_name='login_sessions')
    op.drop_table('login_sessions')
    op.drop_index('uq_users_username', table_name='users')
    op.drop_table('users')
