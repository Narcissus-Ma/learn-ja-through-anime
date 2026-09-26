"""持久素材及事务引用。"""

import sqlalchemy as sa
from alembic import op

revision = "media"
down_revision = "catalog"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "media",
        sa.Column("id", sa.String(128), primary_key=True),
        sa.Column("storage_key", sa.String(64), nullable=False, unique=True),
        sa.Column("original_name", sa.String(255), nullable=False),
        sa.Column("mime_type", sa.String(64), nullable=False),
        *[
            sa.Column(name, sa.Integer(), nullable=False)
            for name in ("size", "width", "height")
        ],
        sa.Column("checksum", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
    )
    op.create_table(
        "media_references",
        sa.Column(
            "media_id",
            sa.String(128),
            sa.ForeignKey("media.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("owner_type", sa.String(16), primary_key=True),
        sa.Column("owner_id", sa.String(128), primary_key=True),
        sa.Column("field", sa.String(64), primary_key=True),
    )
    op.create_index(
        "ix_media_references_owner", "media_references", ["owner_type", "owner_id"]
    )
    op.create_index("ix_media_references_media_id", "media_references", ["media_id"])


def downgrade():
    op.drop_table("media_references")
    op.drop_table("media")
