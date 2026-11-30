"""Contrats relationnels et exécutions Silver v2 ; le socle initial reste immuable."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = '0002_silver'
down_revision = '0001_initial'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('silver_preparations',
        sa.Column('model_version_id',sa.Uuid(),sa.ForeignKey('bronze.model_versions.id'),primary_key=True),
        sa.Column('revision',sa.Integer(),nullable=False,server_default='0'),
        sa.Column('config',JSONB()),sa.Column('config_hash',sa.String(64)),sa.Column('manifest',JSONB()),
        sa.Column('analysis',JSONB()),sa.Column('analysis_hash',sa.String(64)),
        sa.Column('migration',JSONB()),sa.Column('approved_hash',sa.String(64)),sa.Column('current_run',sa.Uuid()),
        sa.Column('state',sa.String(16),nullable=False,server_default='draft'),
        sa.Column('created_at',sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
        sa.CheckConstraint("state IN ('draft','prepared','complete')",name='ck_silver_preparation_state'),schema='bronze')
    op.create_table('silver_executions',
        sa.Column('id',sa.Uuid(),primary_key=True),sa.Column('model_version_id',sa.Uuid(),sa.ForeignKey('bronze.model_versions.id'),nullable=False),
        sa.Column('status',sa.String(16),nullable=False),sa.Column('phase',sa.Text(),nullable=False),
        sa.Column('body',JSONB(),nullable=False),sa.Column('report',JSONB()),sa.Column('error',sa.Text()),
        sa.Column('created_at',sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
        sa.Column('completed_at',sa.DateTime(timezone=True)),
        sa.CheckConstraint("status IN ('QUEUED','RUNNING','REVIEW','SUCCESS','FAILED')",name='ck_silver_v2_execution_status'),schema='bronze')
    op.create_index('uq_silver_active_execution','silver_executions',['model_version_id'],unique=True,schema='bronze',
        postgresql_where=sa.text("status IN ('QUEUED','RUNNING')"))


def downgrade():
    raise RuntimeError('Les contrats et historiques Silver ne sont pas supprimés automatiquement')
