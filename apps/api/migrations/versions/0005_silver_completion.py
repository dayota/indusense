"""Analyses Silver persistantes, décisions métier et sceau final."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
revision='0005_silver_completion'
down_revision='0004_business_answers'
branch_labels=None
depends_on=None

def upgrade():
    for name in ('exploration','post_analysis','discussion','final_seal'):
        op.add_column('silver_preparations',sa.Column(name,JSONB()),schema='bronze')

def downgrade():
    raise RuntimeError('Les analyses et décisions Silver ne sont pas supprimées automatiquement')
