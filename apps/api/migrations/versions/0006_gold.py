"""Recette, décisions et exécutions Gold durables."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
revision='0006_gold'
down_revision='0005_silver_completion'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('gold_preparations',sa.Column('model_version_id',sa.Uuid(),sa.ForeignKey('bronze.model_versions.id'),primary_key=True),
        sa.Column('revision',sa.Integer(),nullable=False,server_default='0'),sa.Column('config',JSONB()),sa.Column('config_hash',sa.String(64)),
        sa.Column('analysis',JSONB()),sa.Column('analysis_hash',sa.String(64)),sa.Column('migration',JSONB()),sa.Column('approved_hash',sa.String(64)),
        sa.Column('decisions',JSONB(),nullable=False,server_default='{}'),sa.Column('state',sa.String(16),nullable=False,server_default='draft'),
        sa.Column('current_run',sa.Uuid()),sa.Column('publication',JSONB()),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),
        sa.CheckConstraint("state IN ('draft','prepared','complete')",name='ck_gold_preparation_state'),schema='bronze')
    op.create_table('gold_executions',sa.Column('id',sa.Uuid(),primary_key=True),sa.Column('model_version_id',sa.Uuid(),sa.ForeignKey('bronze.model_versions.id'),nullable=False),
        sa.Column('status',sa.String(16),nullable=False),sa.Column('phase',sa.Text(),nullable=False),sa.Column('body',JSONB(),nullable=False),sa.Column('report',JSONB()),sa.Column('error',sa.Text()),
        sa.Column('created_at',sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),sa.Column('completed_at',sa.DateTime(timezone=True)),
        sa.CheckConstraint("status IN ('QUEUED','RUNNING','REVIEW','SUCCESS','FAILED')",name='ck_gold_execution_status'),schema='bronze')
    op.create_index('uq_gold_active_execution','gold_executions',['model_version_id'],unique=True,schema='bronze',postgresql_where=sa.text("status IN ('QUEUED','RUNNING')"))

def downgrade():raise RuntimeError('Les recettes Gold ne sont pas supprimées automatiquement')
