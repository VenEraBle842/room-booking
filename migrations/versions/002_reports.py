"""Снимки загрузки переговорок"""

from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.execute("""
    CREATE TABLE usage_reports (
        id bigserial PRIMARY KEY,
        created_by bigint NOT NULL REFERENCES users,
        period_start timestamptz NOT NULL,
        period_end timestamptz NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        CHECK (period_start < period_end)
    )""")
    op.execute("""
    CREATE TABLE usage_report_items (
        report_id bigint REFERENCES usage_reports,
        resource_id bigint REFERENCES resources,
        resource_name varchar(120) NOT NULL,
        occupied_seconds numeric(20,6) NOT NULL CHECK (occupied_seconds >= 0),
        PRIMARY KEY (report_id, resource_id)
    )""")


def downgrade():
    op.drop_table("usage_report_items")
    op.drop_table("usage_reports")
