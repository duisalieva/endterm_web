"""PostgreSQL schema and safe, additive upgrades for existing HW4/HW5 volumes.

No tables or user records are deleted. Existing perfume records remain private until
an owner is explicitly associated with them (new creations have an owner).
"""
import os
import psycopg2


def get_connection():
    return psycopg2.connect(
        host=os.environ['DB_HOST'],
        database=os.environ['DB_NAME'],
        user=os.environ['DB_USER'],
        password=os.environ['DB_PASSWORD'],
    )


def init_db():
    connection = get_connection()
    try:
        with connection:
            with connection.cursor() as cursor:
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS postgres_sabog_table (
                        id SERIAL PRIMARY KEY,
                        brand VARCHAR(100) NOT NULL,
                        name VARCHAR(150) NOT NULL,
                        concentration VARCHAR(30),
                        volume_ml INTEGER CHECK (volume_ml > 0),
                        remaining_ml INTEGER CHECK (remaining_ml >= 0),
                        top_notes TEXT, heart_notes TEXT, base_notes TEXT,
                        fragrance_family VARCHAR(100),
                        status VARCHAR(20) NOT NULL
                            CHECK (status IN ('owned', 'wishlist', 'want_to_test')),
                        CHECK (remaining_ml IS NULL OR
                               (volume_ml IS NOT NULL AND remaining_ml <= volume_ml)),
                        CHECK (status = 'owned' OR remaining_ml IS NULL)
                    );
                """)
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS retailers (
                        id SERIAL PRIMARY KEY,
                        name VARCHAR(150) NOT NULL UNIQUE,
                        website_url TEXT NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS price_offers (
                        id SERIAL PRIMARY KEY,
                        perfume_id INTEGER NOT NULL REFERENCES postgres_sabog_table(id)
                            ON DELETE CASCADE,
                        retailer_id INTEGER NOT NULL REFERENCES retailers(id)
                            ON DELETE RESTRICT,
                        volume_ml INTEGER NOT NULL CHECK (volume_ml > 0),
                        price_kzt NUMERIC(12, 2) NOT NULL CHECK (price_kzt > 0),
                        product_url TEXT NOT NULL,
                        is_available BOOLEAN NOT NULL DEFAULT TRUE,
                        checked_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        CONSTRAINT unique_price_offer UNIQUE (perfume_id, retailer_id, volume_ml)
                    );
                """)
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS users (
                        id SERIAL PRIMARY KEY,
                        username VARCHAR(50) NOT NULL UNIQUE,
                        password_hash TEXT NOT NULL,
                        token_version INTEGER NOT NULL DEFAULT 0,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                cursor.execute("""
                    CREATE UNIQUE INDEX IF NOT EXISTS users_username_lower_unique
                    ON users (LOWER(username));
                """)
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS user_profiles (
                        user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                        display_name VARCHAR(100) NOT NULL DEFAULT '',
                        favorite_fragrance_family VARCHAR(100) NOT NULL DEFAULT '',
                        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                # Add columns rather than rebuilding tables: protects prior records.
                cursor.execute("""
                    ALTER TABLE postgres_sabog_table
                    ADD COLUMN IF NOT EXISTS owner_id INTEGER REFERENCES users(id) ON DELETE CASCADE;
                """)
                cursor.execute("""
                    ALTER TABLE postgres_sabog_table
                    ADD COLUMN IF NOT EXISTS is_public BOOLEAN NOT NULL DEFAULT FALSE;
                """)
                cursor.execute("""
                    ALTER TABLE retailers
                    ADD COLUMN IF NOT EXISTS created_by INTEGER REFERENCES users(id) ON DELETE SET NULL;
                """)
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS revoked_tokens (
                        jti VARCHAR(128) PRIMARY KEY,
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        expires_at TIMESTAMPTZ NOT NULL
                    );
                """)
                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS perfumes_owner_idx
                    ON postgres_sabog_table (owner_id, id);
                """)
                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS perfumes_public_idx
                    ON postgres_sabog_table (is_public, brand, name);
                """)
                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS offers_perfume_price_idx
                    ON price_offers (perfume_id, volume_ml, is_available, price_kzt);
                """)
                cursor.execute("""
                    INSERT INTO retailers (name, website_url)
                    VALUES ('Golden Apple', 'https://goldapple.kz'),
                           ('Parfbar', 'https://parfbar.kz')
                    ON CONFLICT (name) DO NOTHING;
                """)
    finally:
        connection.close()
