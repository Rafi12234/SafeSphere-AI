"""Private synthetic trial workflow, isolated from real evidence."""
from pathlib import Path
from alembic import op
revision="0038_hackathon_trial"
down_revision="0037_local_provider"
branch_labels=None
depends_on=None
def upgrade():
    op.execute(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))
def downgrade():
    # Never drop retained report/review/delivery history.
    op.execute("DO $$ BEGIN IF EXISTS(SELECT 1 FROM hackathon_trials) THEN RAISE EXCEPTION 'Trial history must be retained'; END IF; END $$")
    op.drop_table("hackathon_trials")
