"""Idempotent clearly labelled sample catalog; no hard-coded login credentials.

Only demo rows are made public. Previously saved real perfumes are never
published or assigned to a new owner automatically.
"""
from db import get_connection

SAMPLES = [
    ('Amber Library', 'Oriental', 100, 29000),
    ('Rose Nocturne', 'Floral', 50, 33000),
    ('Cedar Rain', 'Woody', 100, 41000),
    ('Velvet Fig', 'Fruity', 75, 38000),
    ('Neroli Morning', 'Citrus', 100, 27000),
    ('Midnight Iris', 'Powdery', 50, 45000),
    ('Salted Jasmine', 'Floral', 100, 36000),
    ('Sandal Smoke', 'Woody', 100, 52000),
    ('Black Tea', 'Aromatic', 75, 40000),
    ('Vanilla Haze', 'Gourmand', 50, 30000),
    ('Green Atlas', 'Fresh', 100, 28000),
    ('Oud Eclipse', 'Oriental', 100, 58000),
]


def seed_db():
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                # Former HW5 sample records, where present, may be shared as samples.
                cur.execute("""
                    UPDATE postgres_sabog_table SET is_public = TRUE
                    WHERE owner_id IS NULL AND brand = 'Demo Fragrance House'
                      AND name LIKE 'Demo Eau %'
                """)
                perfume_ids = []
                for name, family, ml, _ in SAMPLES:
                    cur.execute("""
                        SELECT id FROM postgres_sabog_table
                        WHERE brand = 'Sample Atelier' AND name = %s
                        ORDER BY id LIMIT 1
                    """, (name,))
                    found = cur.fetchone()
                    if found:
                        perfume_id = found[0]
                        cur.execute("""
                            UPDATE postgres_sabog_table SET is_public = TRUE
                            WHERE id = %s AND owner_id IS NULL
                        """, (perfume_id,))
                    else:
                        cur.execute("""
                            INSERT INTO postgres_sabog_table
                                (brand, name, concentration, volume_ml,
                                 fragrance_family, status, is_public)
                            VALUES ('Sample Atelier', %s, 'EDP', %s, %s, 'wishlist', TRUE)
                            RETURNING id
                        """, (name, ml, family))
                        perfume_id = cur.fetchone()[0]
                    perfume_ids.append(perfume_id)

                shop_ids = []
                for index in range(1, 11):
                    shop_name = f'Sample Store {index:02d}'
                    cur.execute("""
                        INSERT INTO retailers (name, website_url)
                        VALUES (%s, %s) ON CONFLICT (name) DO NOTHING
                    """, (shop_name, f'https://example.com/store-{index:02d}'))
                    cur.execute('SELECT id FROM retailers WHERE name = %s', (shop_name,))
                    shop_ids.append(cur.fetchone()[0])

                for idx, (name, family, ml, base_price) in enumerate(SAMPLES):
                    for offset in (0, 1):
                        shop = shop_ids[(idx + offset) % len(shop_ids)]
                        cur.execute("""
                            INSERT INTO price_offers
                                (perfume_id, retailer_id, volume_ml, price_kzt,
                                 product_url, is_available)
                            VALUES (%s, %s, %s, %s, %s, TRUE)
                            ON CONFLICT (perfume_id, retailer_id, volume_ml)
                            DO NOTHING
                        """, (
                            perfume_ids[idx], shop, ml, base_price + offset * 2500,
                            f'https://example.com/sample-{idx + 1}-{offset + 1}'
                        ))
    finally:
        conn.close()


if __name__ == '__main__':
    from db import init_db
    init_db()
    seed_db()
    print('Sample catalog ready; no user accounts were seeded.')
