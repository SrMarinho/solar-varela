"""accounts, sessions and durable match results

Revision ID: 8e0a4a7b1c21
Revises: 4475611f826f
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "8e0a4a7b1c21"
down_revision: str | Sequence[str] | None = "4475611f826f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "accounts",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("username", sa.String(24), nullable=False),
        sa.Column("username_key", sa.String(24), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("email_verified_at", sa.Float(), nullable=True),
        sa.Column("disabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("updated_at", sa.Float(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_accounts_email", "accounts", ["email"], unique=True)
    op.create_index("ix_accounts_username_key", "accounts", ["username_key"], unique=True)
    op.create_table(
        "account_sessions",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("account_id", sa.String(32), nullable=False),
        sa.Column("access_token_hash", sa.String(64), nullable=False),
        sa.Column("refresh_token_hash", sa.String(64), nullable=False),
        sa.Column("previous_refresh_token_hash", sa.String(64), nullable=True),
        sa.Column("access_expires_at", sa.Float(), nullable=False),
        sa.Column("refresh_expires_at", sa.Float(), nullable=False),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("last_used_at", sa.Float(), nullable=False),
        sa.Column("revoked_at", sa.Float(), nullable=True),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_account_sessions_account_id", "account_sessions", ["account_id"])
    op.create_index(
        "ix_account_sessions_access_token_hash",
        "account_sessions",
        ["access_token_hash"],
        unique=True,
    )
    op.create_index(
        "ix_account_sessions_refresh_token_hash",
        "account_sessions",
        ["refresh_token_hash"],
        unique=True,
    )
    op.create_index(
        "uq_account_sessions_previous_refresh_token_hash",
        "account_sessions",
        ["previous_refresh_token_hash"],
        unique=True,
    )
    op.create_table(
        "account_tokens",
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("account_id", sa.String(32), nullable=False),
        sa.Column("purpose", sa.String(24), nullable=False),
        sa.Column("expires_at", sa.Float(), nullable=False),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("token_hash"),
        sa.UniqueConstraint("account_id", "purpose", name="uq_account_tokens_purpose"),
    )
    op.create_index("ix_account_tokens_account_id", "account_tokens", ["account_id"])
    op.add_column("players", sa.Column("account_id", sa.String(32), nullable=True))
    op.create_foreign_key(
        "fk_players_account_id", "players", "accounts", ["account_id"], ["id"], ondelete="SET NULL"
    )
    op.create_index("ix_players_account_id", "players", ["account_id"])
    op.create_index(
        "uq_players_match_account",
        "players",
        ["match_id", "account_id"],
        unique=True,
        postgresql_where=sa.text("account_id IS NOT NULL"),
    )
    op.create_table(
        "match_results",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("match_id", sa.String(32), nullable=False),
        sa.Column("round_start_version", sa.Integer(), nullable=False),
        sa.Column("mode", sa.String(24), nullable=False),
        sa.Column("ranked", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("winner_player_id", sa.String(32), nullable=True),
        sa.Column("reason", sa.String(48), nullable=False),
        sa.Column("started_at", sa.Float(), nullable=False),
        sa.Column("finished_at", sa.Float(), nullable=False),
        sa.Column("duration_seconds", sa.Float(), nullable=False),
        sa.Column("summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False, server_default="1"),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("match_id", "round_start_version", name="uq_match_results_round"),
    )
    op.create_index("ix_match_results_match_id", "match_results", ["match_id"])
    op.create_index("ix_match_results_finished", "match_results", ["finished_at"])
    op.create_table(
        "match_participant_results",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("result_id", sa.String(32), nullable=False),
        sa.Column("player_id", sa.String(32), nullable=False),
        sa.Column("account_id", sa.String(32), nullable=True),
        sa.Column("username", sa.String(24), nullable=False),
        sa.Column("suspect_id", sa.String(32), nullable=True),
        sa.Column("winner", sa.Boolean(), nullable=False),
        sa.Column("bot_took_over", sa.Boolean(), nullable=False),
        sa.Column("finished_at", sa.Float(), nullable=False),
        sa.Column("metrics", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["result_id"], ["match_results.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("result_id", "player_id", name="uq_match_participant_result"),
    )
    op.create_index(
        "ix_match_participant_account_finished",
        "match_participant_results",
        ["account_id", "finished_at"],
    )
    op.create_index(
        "ix_match_participant_results_account_id", "match_participant_results", ["account_id"]
    )
    op.create_index(
        "ix_match_participant_results_result_id", "match_participant_results", ["result_id"]
    )
    op.create_table(
        "account_metrics",
        sa.Column("account_id", sa.String(32), nullable=False),
        sa.Column("matches", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("wins", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("turns", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("suggestions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unrefuted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cards_received", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cards_shown", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("squares_walked", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("timeouts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("accusations_right", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("accusations_wrong", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duration_seconds", sa.Float(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("account_id"),
    )


def downgrade() -> None:
    bind = op.get_bind()
    populated = bind.execute(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM accounts LIMIT 1) "
            "OR EXISTS (SELECT 1 FROM match_results LIMIT 1)"
        )
    ).scalar()
    if populated:
        raise RuntimeError("refusing destructive downgrade: export account data first")
    op.drop_table("account_metrics")
    op.drop_index("ix_match_participant_results_result_id", table_name="match_participant_results")
    op.drop_index("ix_match_participant_results_account_id", table_name="match_participant_results")
    op.drop_index("ix_match_participant_account_finished", table_name="match_participant_results")
    op.drop_table("match_participant_results")
    op.drop_index("ix_match_results_finished", table_name="match_results")
    op.drop_index("ix_match_results_match_id", table_name="match_results")
    op.drop_table("match_results")
    op.drop_index("uq_players_match_account", table_name="players")
    op.drop_index("ix_players_account_id", table_name="players")
    op.drop_constraint("fk_players_account_id", "players", type_="foreignkey")
    op.drop_column("players", "account_id")
    op.drop_table("account_tokens")
    op.drop_table("account_sessions")
    op.drop_table("accounts")
