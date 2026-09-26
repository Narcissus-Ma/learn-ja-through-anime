"""保存旧内容导入的原始记录与校验清单。"""

import sqlalchemy as sa
from alembic import op

revision = "importing"
down_revision = "media"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "import_manifests",
        sa.Column("checksum", sa.String(64), primary_key=True),
        sa.Column("original", sa.JSON(), nullable=False),
        sa.Column("manifest", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    op.drop_table("import_manifests")
