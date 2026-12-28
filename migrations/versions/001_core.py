"""Пользователи, переговорки и бронирование"""

from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute("""
    CREATE TABLE users (
        id bigserial PRIMARY KEY,
        username varchar(64) UNIQUE NOT NULL,
        password_hash text NOT NULL,
        role text NOT NULL CHECK (role IN ('employee','admin'))
    )""")
    op.execute("""
    CREATE TABLE resources (
        id bigserial PRIMARY KEY,
        name varchar(120) NOT NULL,
        capacity bigint NOT NULL CHECK (capacity BETWEEN 1 AND 500),
        is_active boolean NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE INDEX resources_active ON resources (is_active, id)")
    op.execute("""
    CREATE TABLE bookings (
        id bigserial PRIMARY KEY,
        resource_id bigint NOT NULL REFERENCES resources,
        user_id bigint NOT NULL REFERENCES users,
        starts_at timestamptz NOT NULL,
        ends_at timestamptz NOT NULL,
        status text NOT NULL CHECK (status IN ('pending','confirmed','cancelled')),
        comment varchar(500),
        calendar_data_stale boolean NOT NULL,
        created_at timestamptz NOT NULL,
        CHECK (ends_at - starts_at BETWEEN interval '15 minutes' AND interval '8 hours'),
        CONSTRAINT bookings_no_overlap EXCLUDE USING gist
            (resource_id WITH =, tstzrange(starts_at, ends_at, '[)') WITH &&)
            WHERE (status IN ('pending', 'confirmed'))
    )""")
    op.execute("CREATE INDEX bookings_start ON bookings (user_id, starts_at, id)")
    op.execute("CREATE INDEX bookings_created ON bookings (user_id, created_at, id)")
    op.execute("CREATE INDEX bookings_room ON bookings (resource_id, starts_at)")
    op.execute("CREATE INDEX bookings_pending ON bookings (created_at) WHERE status = 'pending'")
    op.execute("""
    CREATE TABLE idempotency_keys (
        user_id bigint REFERENCES users,
        key uuid,
        request_hash text NOT NULL,
        response_body jsonb NOT NULL,
        PRIMARY KEY (user_id, key)
    )""")


def downgrade():
    for name in ("idempotency_keys", "bookings", "resources", "users"):
        op.drop_table(name)
