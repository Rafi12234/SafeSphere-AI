"""SS-048 transactional bounded progress counters."""
from pathlib import Path
from alembic import op
revision = "0015_progress_counters"
down_revision = "0014_analysis_runs"
branch_labels = None
depends_on = None

def upgrade():
    sql = Path(__file__).with_suffix(".sql").read_text(encoding="utf-8")
    for statement in sql.split("\n-- statement\n"):
        if statement.strip():
            op.execute(statement.strip())

def downgrade():
    raise RuntimeError("Use a reviewed forward fix; preserve progress and source data.")
