"""Analyse approfondie Bronze et enrichissement descriptif des contrats."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision='0003_bronze_assessment'
down_revision='0002_silver'
branch_labels=None
depends_on=None


def upgrade():
    op.create_table('bronze_assessments',
        sa.Column('model_version_id',sa.Uuid(),sa.ForeignKey('bronze.model_versions.id'),primary_key=True),
        sa.Column('revision',sa.Integer(),nullable=False,server_default='0'),sa.Column('enrichment',JSONB()),
        sa.Column('analysis',JSONB()),sa.Column('analysis_signature',sa.String(64)),sa.Column('content_hash',sa.String(64)),
        sa.Column('created_at',sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),schema='bronze')


def downgrade():
    raise RuntimeError('Les analyses et enrichissements historiques ne sont pas supprimés automatiquement')
