"""Local operator-only transfer of legacy unowned perfume rows (no HTTP endpoint).

python claim_legacy.py --list
python claim_legacy.py --username galatea --perfume-id 1
"""
import argparse
from db import get_connection


def main():
    parser = argparse.ArgumentParser(description='Assign a pre-HW5 perfume to its rightful new account')
    parser.add_argument('--list', action='store_true', help='List the IDs of records with no owner')
    parser.add_argument('--username', help='Existing user username to receive an unowned record')
    parser.add_argument('--perfume-id', type=int, help='Existing unowned perfume ID')
    args = parser.parse_args()
    if not args.list and (not args.username or not args.perfume_id or args.perfume_id <= 0):
        parser.error('Specify --list OR both --username and --perfume-id')
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                if args.list:
                    cur.execute("""
                        SELECT id, brand, name, status FROM postgres_sabog_table
                        WHERE owner_id IS NULL AND NOT (
                            brand IN ('Demo Fragrance House', 'Sample Atelier')
                        ) ORDER BY id
                    """)
                    for row in cur.fetchall():
                        print(f'ID {row[0]}: {row[1]} — {row[2]} ({row[3]})')
                    return
                cur.execute('SELECT id FROM users WHERE LOWER(username)=LOWER(%s)', (args.username,))
                user = cur.fetchone()
                if user is None:
                    raise SystemExit('Username not found. Sign up using the frontend first.')
                cur.execute("""
                    UPDATE postgres_sabog_table SET owner_id=%s, is_public=FALSE
                    WHERE id=%s AND owner_id IS NULL
                      AND brand NOT IN ('Sample Atelier', 'Demo Fragrance House')
                    RETURNING id
                """, (user[0], args.perfume_id))
                result = cur.fetchone()
                if result is None:
                    raise SystemExit('Not an unowned legacy record (or record not found).')
                print(f'Record #{result[0]} is now private and owned by {args.username}.')
    finally:
        conn.close()


if __name__ == '__main__':
    main()
