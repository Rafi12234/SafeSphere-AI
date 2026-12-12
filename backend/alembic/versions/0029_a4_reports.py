"""SS-026 immutable real report versions."""
from pathlib import Path
from alembic import op
revision="0029_a4_reports"
down_revision="0028_policy_chunks"
branch_labels=None
depends_on=None
def upgrade():
    op.execute(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))
def downgrade():
    raise RuntimeError("Preserve report provenance; forward fixes only.")
