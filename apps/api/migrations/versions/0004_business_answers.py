"""Réponses aux questions métier Bronze, conservées entre analyses."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision='0004_business_answers'
down_revision='0003_bronze_assessment'
branch_labels=None
depends_on=None


def upgrade():
    op.add_column('bronze_assessments',sa.Column('question_answers',JSONB(),nullable=False,server_default='{}'),schema='bronze')


def downgrade():
    raise RuntimeError('Les réponses métier ne sont pas supprimées automatiquement')
