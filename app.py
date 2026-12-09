"""Perfume Atlas REST API: private collections, public discovery and price offers.

Query parameters are validated; all SQL values are parameterized. Object ownership
is checked on the server, independently of JWT validity or frontend route guards.
"""
import os
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit

from flask import Flask, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from psycopg2.errors import ForeignKeyViolation, UniqueViolation
from psycopg2.extras import RealDictCursor
from werkzeug.exceptions import HTTPException

from auth_routes import setup_auth
from db import get_connection, init_db
from seed import seed_db

app = Flask(__name__)
app.config['JWT_SECRET_KEY'] = os.environ['JWT_SECRET_KEY']
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=4)
setup_auth(app)

PERFUME_FIELDS = (
    'brand', 'name', 'concentration', 'volume_ml', 'remaining_ml',
    'top_notes', 'heart_notes', 'base_notes', 'fragrance_family', 'status',
    'is_public',
)
PERFUME_TEXT_LIMITS = {
    'brand': 100, 'name': 150, 'concentration': 30,
    'top_notes': 4000, 'heart_notes': 4000, 'base_notes': 4000,
    'fragrance_family': 100,
}
PERFUME_STATUSES = ('owned', 'wishlist', 'want_to_test')
OFFER_FIELDS = (
    'perfume_id', 'retailer_id', 'volume_ml', 'price_kzt',
    'product_url', 'is_available',
)
SORT_CATALOG = {
    'name_asc': 'p.name ASC, p.id ASC',
    'brand_asc': 'p.brand ASC, p.name ASC, p.id ASC',
    'price_asc': 'best.price_kzt ASC NULLS LAST, p.id ASC',
    'price_desc': 'best.price_kzt DESC NULLS LAST, p.id ASC',
    'newest': 'p.id DESC',
}
SORT_PRIVATE = {
    **SORT_CATALOG,
    'volume_asc': 'p.volume_ml ASC NULLS LAST, p.id ASC',
    'volume_desc': 'p.volume_ml DESC NULLS LAST, p.id ASC',
}


def error(message, status=400):
    return jsonify({'error': message}), status


@app.errorhandler(HTTPException)
def handle_http_error(exc):
    return error(exc.description if exc.code != 500 else 'Server error', exc.code)


@app.errorhandler(Exception)
def handle_unexpected_error(exc):
    app.logger.exception('Unhandled API error')
    return error('Internal server error', 500)


def current_user_id():
    return int(get_jwt_identity())


def read_json():
    value = request.get_json(silent=True)
    if not isinstance(value, dict):
        raise ValueError('JSON object required')
    return value


def valid_url(value):
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        u = urlsplit(value.strip())
        return u.scheme in ('https', 'http') and bool(u.hostname) and not (u.username or u.password)
    except ValueError:
        return False


def positive_int(value, field):
    if type(value) is not int or value <= 0:
        raise ValueError(f'{field} must be a positive integer')
    return value


def validate_perfume(data):
    unknown = set(data) - set(PERFUME_FIELDS)
    if unknown:
        raise ValueError('Unsupported perfume fields: ' + ', '.join(sorted(unknown)))
    out = {}
    for field in PERFUME_TEXT_LIMITS:
        value = data.get(field)
        if field in ('brand', 'name'):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f'{field} is required')
        if value is not None:
            if not isinstance(value, str) or len(value.strip()) > PERFUME_TEXT_LIMITS[field]:
                raise ValueError(f'{field} must be text up to {PERFUME_TEXT_LIMITS[field]} characters')
            value = value.strip()
        out[field] = value
    if data.get('status') not in PERFUME_STATUSES:
        raise ValueError('Invalid status')
    out['status'] = data['status']
    volume = data.get('volume_ml')
    if volume is not None:
        positive_int(volume, 'volume_ml')
    remaining = data.get('remaining_ml')
    if remaining is not None:
        if type(remaining) is not int or remaining < 0:
            raise ValueError('remaining_ml must be a nonnegative integer')
        if out['status'] != 'owned' or volume is None or remaining > volume:
            raise ValueError('remaining_ml requires owned status and cannot exceed volume_ml')
    out['volume_ml'], out['remaining_ml'] = volume, remaining
    public = data.get('is_public', False)
    if not isinstance(public, bool):
        raise ValueError('is_public must be boolean')
    out['is_public'] = public
    return out


def validate_retailer(data):
    if set(data) - {'name', 'website_url'}:
        raise ValueError('Unsupported retailer fields')
    name = data.get('name')
    url = data.get('website_url')
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 150:
        raise ValueError('Store name is required (max 150 characters)')
    if not valid_url(url):
        raise ValueError('Valid http(s) store URL is required')
    return {'name': name.strip(), 'website_url': url.strip()}


def validate_offer(data):
    if set(data) - set(OFFER_FIELDS):
        raise ValueError('Unsupported price offer fields')
    for field in ('perfume_id', 'retailer_id', 'volume_ml'):
        positive_int(data.get(field), field)
    number = data.get('price_kzt')
    if isinstance(number, bool) or not isinstance(number, (int, float, str, Decimal)):
        raise ValueError('price_kzt must be a positive number')
    try:
        price = Decimal(str(number))
        if not price.is_finite() or price <= 0 or price > Decimal('9999999999.99'):
            raise ValueError('Invalid price_kzt')
        if price != price.quantize(Decimal('0.01')):
            raise ValueError('price_kzt supports at most two decimal places')
    except (InvalidOperation, OverflowError):
        raise ValueError('Invalid price_kzt') from None
    if not valid_url(data.get('product_url')):
        raise ValueError('Valid http(s) product URL is required')
    availability = data.get('is_available', True)
    if not isinstance(availability, bool):
        raise ValueError('is_available must be boolean')
    return {
        'perfume_id': data['perfume_id'],
        'retailer_id': data['retailer_id'],
        'volume_ml': data['volume_ml'],
        'price_kzt': str(price),
        'product_url': data['product_url'].strip(),
        'is_available': availability,
    }


def parse_filters(*, catalog=False):
    """One filter/pagination contract shared by private and public collections."""
    options = {}
    for key, default, maximum in [('page', 1, 1000000), ('page_size', 9, 50)]:
        raw = request.args.get(key, str(default))
        if not raw.isascii() or not raw.isdecimal():
            raise ValueError(f'{key} must be a positive integer')
        number = int(raw)
        if number < 1 or number > maximum:
            raise ValueError(f'{key} must be between 1 and {maximum}')
        options[key] = number
    options['search'] = request.args.get('search', '').strip()
    options['brand'] = request.args.get('brand', '').strip()
    if len(options['search']) > 100 or len(options['brand']) > 100:
        raise ValueError('search and brand must not exceed 100 characters')
    raw_volume = request.args.get('volume_ml')
    if raw_volume:
        if not raw_volume.isascii() or not raw_volume.isdecimal() or int(raw_volume) <= 0:
            raise ValueError('volume_ml must be a positive integer')
        options['volume_ml'] = int(raw_volume)
    else:
        options['volume_ml'] = None
    options['sort'] = request.args.get('sort', 'name_asc' if catalog else 'newest')
    if options['sort'] not in (SORT_CATALOG if catalog else SORT_PRIVATE):
        raise ValueError('Unsupported sort option')
    if not catalog:
        options['status'] = request.args.get('status', '')
        if options['status'] and options['status'] not in PERFUME_STATUSES:
            raise ValueError('Invalid status')
        options['low_stock'] = request.args.get('low_stock', 'false')
        if options['low_stock'] not in ('true', 'false'):
            raise ValueError('low_stock must be true or false')
    return options


def paginated_perfumes(cursor, options, *, catalog=False):
    conditions = ["p.is_public = TRUE" if catalog else "p.owner_id = %s"]
    params = [] if catalog else [current_user_id()]
    if options['search']:
        conditions.append('(p.name ILIKE %s OR p.brand ILIKE %s)')
        params += ['%' + options['search'] + '%'] * 2
    if options['brand']:
        conditions.append('p.brand ILIKE %s')
        params.append('%' + options['brand'] + '%')
    if options['volume_ml']:
        conditions.append('p.volume_ml = %s')
        params.append(options['volume_ml'])
    if not catalog:
        if options['status']:
            conditions.append('p.status = %s')
            params.append(options['status'])
        if options['low_stock'] == 'true':
            conditions.append("p.status = 'owned' AND p.remaining_ml <= 30")
    where = ' AND '.join(conditions)
    cursor.execute(f'SELECT COUNT(*) AS count FROM postgres_sabog_table p WHERE {where}', params)
    total = cursor.fetchone()['count']
    # LATERAL finds the best *available, exact bottle volume* offer.
    lateral = """
        LEFT JOIN LATERAL (
          SELECT po.price_kzt, po.id AS offer_id, r.name AS retailer_name
          FROM price_offers po JOIN retailers r ON r.id = po.retailer_id
          WHERE po.perfume_id = p.id AND po.is_available = TRUE
            AND po.volume_ml = p.volume_ml
          ORDER BY po.price_kzt ASC, po.id ASC LIMIT 1
        ) best ON TRUE
    """
    if catalog:
        columns = """p.id, p.brand, p.name, p.concentration, p.volume_ml,
                     p.fragrance_family, best.price_kzt AS best_price_kzt,
                     best.offer_id AS best_offer_id, best.retailer_name"""
        order = SORT_CATALOG[options['sort']]
    else:
        columns = "p.*, best.price_kzt AS best_price_kzt, best.retailer_name"
        order = SORT_PRIVATE[options['sort']]
    offset = (options['page'] - 1) * options['page_size']
    cursor.execute(f"""
        SELECT {columns} FROM postgres_sabog_table p {lateral}
        WHERE {where} ORDER BY {order} LIMIT %s OFFSET %s
    """, params + [options['page_size'], offset])
    return {
        'results': cursor.fetchall(),
        'pagination': {
            'page': options['page'],
            'page_size': options['page_size'],
            'total_items': total,
            'total_pages': (total + options['page_size'] - 1) // options['page_size'],
        },
    }


def owner_error(cursor, perfume_id):
    cursor.execute('SELECT owner_id FROM postgres_sabog_table WHERE id = %s', (perfume_id,))
    row = cursor.fetchone()
    if row is None:
        return error('Perfume not found', 404)
    if row['owner_id'] != current_user_id():
        return error('You can only manage your own perfumes', 403)
    return None


def retailer_owner_error(cursor, retailer_id):
    cursor.execute('SELECT created_by FROM retailers WHERE id = %s', (retailer_id,))
    row = cursor.fetchone()
    if row is None:
        return error('Retailer not found', 404)
    if row['created_by'] != current_user_id():
        return error('Only the store creator can change this store', 403)
    return None


def offer_owner_error(cursor, offer_id):
    cursor.execute("""
        SELECT p.owner_id FROM price_offers o
        JOIN postgres_sabog_table p ON p.id = o.perfume_id
        WHERE o.id = %s
    """, (offer_id,))
    row = cursor.fetchone()
    if row is None:
        return error('Price offer not found', 404)
    if row['owner_id'] != current_user_id():
        return error('You can only manage offers for your own perfumes', 403)
    return None


def fetch_offer(cursor, offer_id):
    cursor.execute("""
        SELECT o.*, r.name AS retailer_name, r.website_url AS retailer_website,
               p.brand AS perfume_brand, p.name AS perfume_name
        FROM price_offers o JOIN retailers r ON r.id = o.retailer_id
        JOIN postgres_sabog_table p ON p.id = o.perfume_id
        WHERE o.id = %s
    """, (offer_id,))
    return cursor.fetchone()


@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok', 'project': 'Perfume Atlas End-term'}), 200


# PUBLIC DISCOVERY: no ownership data, inventory/remaining_ml or private offers.
@app.route('/api/catalog', methods=['GET'])
def catalog():
    try:
        options = parse_filters(catalog=True)
    except ValueError as exc:
        return error(str(exc))
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            return jsonify(paginated_perfumes(cur, options, catalog=True)), 200
    finally:
        conn.close()


@app.route('/api/catalog/<int:perfume_id>', methods=['GET'])
def catalog_item(perfume_id):
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT id, brand, name, concentration, volume_ml, fragrance_family
                FROM postgres_sabog_table WHERE id = %s AND is_public = TRUE
            """, (perfume_id,))
            item = cur.fetchone()
        return (jsonify(item), 200) if item else error('Catalog item not found', 404)
    finally:
        conn.close()


@app.route('/api/catalog/<int:perfume_id>/offers', methods=['GET'])
def catalog_offers(perfume_id):
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute('SELECT 1 FROM postgres_sabog_table WHERE id=%s AND is_public=TRUE', (perfume_id,))
            if cur.fetchone() is None:
                return error('Catalog item not found', 404)
            cur.execute("""
                SELECT o.id, o.perfume_id, o.volume_ml, o.price_kzt,
                       o.product_url, o.is_available, o.checked_at,
                       r.id AS retailer_id, r.name AS retailer_name
                FROM price_offers o JOIN retailers r ON r.id = o.retailer_id
                WHERE o.perfume_id = %s ORDER BY o.volume_ml, o.price_kzt
            """, (perfume_id,))
            return jsonify(cur.fetchall()), 200
    finally:
        conn.close()


# PERSONAL COLLECTION: JWT plus object-level ownership checks.
@app.route('/api/perfumes', methods=['GET'])
@jwt_required()
def get_perfumes():
    try:
        options = parse_filters()
    except ValueError as exc:
        return error(str(exc))
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            return jsonify(paginated_perfumes(cur, options)), 200
    finally:
        conn.close()


@app.route('/api/perfumes/<int:perfume_id>', methods=['GET'])
@jwt_required()
def get_perfume(perfume_id):
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            problem = owner_error(cur, perfume_id)
            if problem:
                return problem
            cur.execute('SELECT * FROM postgres_sabog_table WHERE id=%s', (perfume_id,))
            return jsonify(cur.fetchone()), 200
    finally:
        conn.close()


@app.route('/api/perfumes', methods=['POST'])
@jwt_required()
def create_perfume():
    try:
        data = validate_perfume(read_json())
    except ValueError as exc:
        return error(str(exc))
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                columns = list(PERFUME_FIELDS) + ['owner_id']
                values = [data[key] for key in PERFUME_FIELDS] + [current_user_id()]
                fields = ', '.join(columns)
                placeholders = ', '.join(['%s'] * len(columns))
                cur.execute(
                    f'INSERT INTO postgres_sabog_table ({fields}) VALUES ({placeholders}) RETURNING *',
                    values,
                )
                item = cur.fetchone()
        return jsonify(item), 201
    finally:
        conn.close()


@app.route('/api/perfumes/<int:perfume_id>', methods=['PUT', 'PATCH'])
@jwt_required()
def update_perfume(perfume_id):
    try:
        incoming = read_json()
    except ValueError as exc:
        return error(str(exc))
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                problem = owner_error(cur, perfume_id)
                if problem:
                    return problem
                if request.method == 'PATCH':
                    cur.execute('SELECT * FROM postgres_sabog_table WHERE id=%s', (perfume_id,))
                    original = cur.fetchone()
                    combined = {key: original[key] for key in PERFUME_FIELDS}
                    combined.update(incoming)
                else:
                    combined = incoming
                try:
                    data = validate_perfume(combined)
                except ValueError as exc:
                    return error(str(exc))
                assignments = ', '.join(f'{name} = %s' for name in PERFUME_FIELDS)
                cur.execute(f"""
                    UPDATE postgres_sabog_table SET {assignments} WHERE id=%s RETURNING *
                """, [data[key] for key in PERFUME_FIELDS] + [perfume_id])
                item = cur.fetchone()
        return jsonify(item), 200
    finally:
        conn.close()


@app.route('/api/perfumes/<int:perfume_id>', methods=['DELETE'])
@jwt_required()
def delete_perfume(perfume_id):
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                problem = owner_error(cur, perfume_id)
                if problem:
                    return problem
                cur.execute('DELETE FROM postgres_sabog_table WHERE id=%s RETURNING id', (perfume_id,))
        return jsonify({'message': 'Perfume deleted', 'id': perfume_id}), 200
    finally:
        conn.close()


# STORES: public directory; only creator may change or remove a store.
@app.route('/api/retailers', methods=['GET'])
def get_retailers():
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute('SELECT id, name, website_url, created_at, created_by FROM retailers ORDER BY name')
            return jsonify(cur.fetchall()), 200
    finally:
        conn.close()


@app.route('/api/retailers/<int:retailer_id>', methods=['GET'])
def get_retailer(retailer_id):
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute('SELECT id, name, website_url, created_at, created_by FROM retailers WHERE id=%s', (retailer_id,))
            row = cur.fetchone()
        return (jsonify(row), 200) if row else error('Retailer not found', 404)
    finally:
        conn.close()


@app.route('/api/retailers', methods=['POST'])
@jwt_required()
def create_retailer():
    try:
        data = validate_retailer(read_json())
    except ValueError as exc:
        return error(str(exc))
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    INSERT INTO retailers (name, website_url, created_by)
                    VALUES (%s, %s, %s) RETURNING *
                """, (data['name'], data['website_url'], current_user_id()))
                item = cur.fetchone()
        return jsonify(item), 201
    except UniqueViolation:
        return error('Store name already exists', 409)
    finally:
        conn.close()


@app.route('/api/retailers/<int:retailer_id>', methods=['PUT', 'PATCH'])
@jwt_required()
def update_retailer(retailer_id):
    try:
        incoming = read_json()
    except ValueError as exc:
        return error(str(exc))
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                problem = retailer_owner_error(cur, retailer_id)
                if problem:
                    return problem
                if request.method == 'PATCH':
                    cur.execute('SELECT name,website_url FROM retailers WHERE id=%s', (retailer_id,))
                    data = dict(cur.fetchone()); data.update(incoming)
                else:
                    data = incoming
                try:
                    validated = validate_retailer(data)
                except ValueError as exc:
                    return error(str(exc))
                cur.execute("""
                    UPDATE retailers SET name=%s, website_url=%s WHERE id=%s RETURNING *
                """, (validated['name'], validated['website_url'], retailer_id))
                item = cur.fetchone()
        return jsonify(item), 200
    except UniqueViolation:
        return error('Store name already exists', 409)
    finally:
        conn.close()


@app.route('/api/retailers/<int:retailer_id>', methods=['DELETE'])
@jwt_required()
def delete_retailer(retailer_id):
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                problem = retailer_owner_error(cur, retailer_id)
                if problem:
                    return problem
                cur.execute('DELETE FROM retailers WHERE id=%s RETURNING id', (retailer_id,))
        return jsonify({'message': 'Retailer deleted', 'id': retailer_id}), 200
    except ForeignKeyViolation:
        return error('Store has price offers and cannot be deleted', 409)
    finally:
        conn.close()


@app.route('/api/retailers/<int:retailer_id>/offers', methods=['GET'])
def get_retailer_offers(retailer_id):
    """Public shop offers only; never return a private user's inventory."""
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute('SELECT 1 FROM retailers WHERE id=%s', (retailer_id,))
            if cur.fetchone() is None:
                return error('Retailer not found', 404)
            cur.execute("""
                SELECT o.id, o.perfume_id, o.volume_ml, o.price_kzt,
                       o.product_url, o.is_available, p.brand AS perfume_brand,
                       p.name AS perfume_name
                FROM price_offers o JOIN postgres_sabog_table p ON p.id=o.perfume_id
                WHERE o.retailer_id=%s AND p.is_public=TRUE
                ORDER BY p.brand, p.name
            """, (retailer_id,))
            return jsonify(cur.fetchall()), 200
    finally:
        conn.close()


# PRICE OFFERS: private per-owner editing and reading, public via catalog.
@app.route('/api/price-offers', methods=['GET'])
@jwt_required()
def get_price_offers():
    raw = request.args.get('perfume_id')
    if raw is not None:
        if not raw.isascii() or not raw.isdecimal() or int(raw) < 1:
            return error('perfume_id must be positive integer')
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            where = 'WHERE p.owner_id=%s'
            params = [current_user_id()]
            if raw:
                where += ' AND o.perfume_id=%s'
                params.append(int(raw))
            cur.execute(f"""
                SELECT o.*, r.name AS retailer_name, p.name AS perfume_name,
                       p.brand AS perfume_brand
                FROM price_offers o JOIN retailers r ON r.id=o.retailer_id
                JOIN postgres_sabog_table p ON p.id=o.perfume_id
                {where} ORDER BY o.checked_at DESC, o.id DESC
            """, params)
            return jsonify(cur.fetchall()), 200
    finally:
        conn.close()


@app.route('/api/price-offers/<int:offer_id>', methods=['GET'])
@jwt_required()
def get_price_offer(offer_id):
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            problem = offer_owner_error(cur, offer_id)
            if problem:
                return problem
            return jsonify(fetch_offer(cur, offer_id)), 200
    finally:
        conn.close()


@app.route('/api/price-offers', methods=['POST'])
@jwt_required()
def create_price_offer():
    try:
        data = validate_offer(read_json())
    except ValueError as exc:
        return error(str(exc))
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                problem = owner_error(cur, data['perfume_id'])
                if problem:
                    return problem
                cur.execute('SELECT 1 FROM retailers WHERE id=%s', (data['retailer_id'],))
                if cur.fetchone() is None:
                    return error('Retailer not found', 404)
                cur.execute("""
                    INSERT INTO price_offers
                        (perfume_id, retailer_id, volume_ml, price_kzt,
                         product_url, is_available)
                    VALUES (%s, %s, %s, %s, %s, %s) RETURNING id
                """, [data[key] for key in OFFER_FIELDS])
                item = fetch_offer(cur, cur.fetchone()['id'])
        return jsonify(item), 201
    except UniqueViolation:
        return error('Offer already exists for this perfume, store and volume', 409)
    finally:
        conn.close()


@app.route('/api/price-offers/<int:offer_id>', methods=['PUT', 'PATCH'])
@jwt_required()
def update_price_offer(offer_id):
    try:
        incoming = read_json()
    except ValueError as exc:
        return error(str(exc))
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                problem = offer_owner_error(cur, offer_id)
                if problem:
                    return problem
                if request.method == 'PATCH':
                    cur.execute('SELECT * FROM price_offers WHERE id=%s', (offer_id,))
                    original = cur.fetchone()
                    data = {key: original[key] for key in OFFER_FIELDS}
                    data.update(incoming)
                else:
                    data = incoming
                try:
                    validated = validate_offer(data)
                except ValueError as exc:
                    return error(str(exc))
                problem = owner_error(cur, validated['perfume_id'])
                if problem:
                    return problem
                cur.execute('SELECT 1 FROM retailers WHERE id=%s', (validated['retailer_id'],))
                if cur.fetchone() is None:
                    return error('Retailer not found', 404)
                cur.execute("""
                    UPDATE price_offers SET
                        perfume_id=%s, retailer_id=%s, volume_ml=%s,
                        price_kzt=%s, product_url=%s, is_available=%s,
                        checked_at=CURRENT_TIMESTAMP
                    WHERE id=%s RETURNING id
                """, [validated[key] for key in OFFER_FIELDS] + [offer_id])
                item = fetch_offer(cur, offer_id)
        return jsonify(item), 200
    except UniqueViolation:
        return error('Offer already exists for this perfume, store and volume', 409)
    finally:
        conn.close()


@app.route('/api/price-offers/<int:offer_id>', methods=['DELETE'])
@jwt_required()
def delete_price_offer(offer_id):
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                problem = offer_owner_error(cur, offer_id)
                if problem:
                    return problem
                cur.execute('DELETE FROM price_offers WHERE id=%s RETURNING id', (offer_id,))
        return jsonify({'message': 'Offer deleted', 'id': offer_id}), 200
    finally:
        conn.close()


@app.route('/api/perfumes/<int:perfume_id>/offers', methods=['GET'])
@jwt_required()
def get_perfume_offers(perfume_id):
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            problem = owner_error(cur, perfume_id)
            if problem:
                return problem
            cur.execute("""
                SELECT o.*, r.name AS retailer_name, r.website_url AS retailer_website
                FROM price_offers o JOIN retailers r ON r.id=o.retailer_id
                WHERE o.perfume_id=%s ORDER BY o.volume_ml, o.price_kzt
            """, (perfume_id,))
            return jsonify(cur.fetchall()), 200
    finally:
        conn.close()


@app.route('/api/perfumes/<int:perfume_id>/cheapest', methods=['GET'])
@jwt_required()
def get_cheapest_offer(perfume_id):
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            problem = owner_error(cur, perfume_id)
            if problem:
                return problem
            cur.execute('SELECT id, name, brand, volume_ml FROM postgres_sabog_table WHERE id=%s', (perfume_id,))
            perfume = cur.fetchone()
            raw = request.args.get('volume_ml')
            if raw is not None:
                if not raw.isascii() or not raw.isdecimal() or int(raw) <= 0:
                    return error('volume_ml must be a positive integer')
                volume = int(raw)
            else:
                volume = perfume['volume_ml']
            if not volume:
                return error('Specify valid volume_ml')
            cur.execute("""
                SELECT o.*, r.name AS retailer_name, r.website_url AS retailer_website
                FROM price_offers o JOIN retailers r ON r.id=o.retailer_id
                WHERE o.perfume_id=%s AND o.volume_ml=%s AND o.is_available=TRUE
                ORDER BY o.price_kzt ASC, o.id ASC LIMIT 1
            """, (perfume_id, volume))
            best = cur.fetchone()
            if best is None:
                return error('No available offers for this volume', 404)
            return jsonify({
                'perfume_id': perfume_id, 'perfume_name': perfume['name'],
                'perfume_brand': perfume['brand'], 'requested_volume_ml': volume,
                'cheapest_offer': best,
            }), 200
    finally:
        conn.close()


if __name__ == '__main__':
    print('Initializing Perfume Atlas database (additive migrations only)', flush=True)
    init_db()
    seed_db()
    app.run(host='0.0.0.0', port=5051)
