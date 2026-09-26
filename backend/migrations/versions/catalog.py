"""动漫与场景目录。"""

import sqlalchemy as sa
from alembic import op

revision = "catalog"
down_revision = "initial"
branch_labels = None
depends_on = None


def common():
    return [
        sa.Column("id", sa.String(128), primary_key=True),
        sa.Column("title", sa.JSON(), nullable=True),
        sa.Column("tags", sa.JSON(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    ]


def upgrade():
    op.create_table(
        "animes",
        *common(),
        sa.Column("summary", sa.JSON(), nullable=True),
        sa.Column("cover_media_id", sa.String(128)),
        sa.Column("cover_url", sa.String(2048)),
    )
    op.create_table(
        "scenes",
        *common(),
        sa.Column(
            "anime_id",
            sa.String(128),
            sa.ForeignKey("animes.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        *[
            sa.Column(name, sa.JSON(), nullable=True)
            for name in ("image_alt", "episode", "description")
        ],
        *[
            sa.Column(name, sa.String(128))
            for name in ("image_media_id", "thumb_media_id")
        ],
        *[sa.Column(name, sa.String(2048)) for name in ("image_url", "thumb_url")],
        sa.Column("order", sa.Integer()),
    )
    op.create_index("ix_scenes_anime_order_id", "scenes", ["anime_id", "order", "id"])


def downgrade():
    op.drop_index("ix_scenes_anime_order_id", table_name="scenes")
    op.drop_table("scenes")
    op.drop_table("animes")
