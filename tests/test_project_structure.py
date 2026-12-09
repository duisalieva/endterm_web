"""No-dependency static checks for the End-term deliverable.

Run these alongside real Docker/PostgreSQL/Postman testing; they cannot replace E2E.
"""
import ast
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WRITE_METHODS = {'POST', 'PUT', 'PATCH', 'DELETE'}
PUBLIC_WRITES = {'/api/auth/signup', '/api/auth/login'}


def route_contracts(path):
    tree = ast.parse((ROOT / path).read_text(encoding='utf-8'))
    found = []
    for fn in tree.body:
        if not isinstance(fn, ast.FunctionDef):
            continue
        routes = []
        for dec in fn.decorator_list:
            if not (isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute)
                    and dec.func.attr == 'route'):
                continue
            url = ast.literal_eval(dec.args[0])
            methods = ['GET']
            for opt in dec.keywords:
                if opt.arg == 'methods':
                    methods = ast.literal_eval(opt.value)
            routes.append((url, methods))
        if not routes:
            continue
        protected = any(isinstance(d, ast.Call) and isinstance(d.func, ast.Name)
                        and d.func.id == 'jwt_required' for d in fn.decorator_list)
        for url, methods in routes:
            for method in methods:
                found.append((url, method, protected))
    return found


class EndtermContractTests(unittest.TestCase):
    def test_python_syntax(self):
        for path in ('app.py', 'auth_routes.py', 'db.py', 'seed.py', 'claim_legacy.py'):
            with self.subTest(path=path):
                ast.parse((ROOT / path).read_text(encoding='utf-8'))

    def test_api_endpoint_count_and_auth(self):
        endpoints = route_contracts('app.py') + route_contracts('auth_routes.py')
        self.assertGreaterEqual(len(endpoints), 25)
        self.assertTrue(any(method == 'GET' and not protected for _, method, protected in endpoints))
        for url, method, protected in endpoints:
            if method in WRITE_METHODS and url not in PUBLIC_WRITES:
                self.assertTrue(protected, f'{method} {url} must require JWT')
        self.assertIn(('/api/auth/logout', 'POST', True), endpoints)
        self.assertIn(('/api/catalog', 'GET', False), endpoints)

    def test_database_relationships_and_non_destructive_migrations(self):
        src = (ROOT / 'db.py').read_text(encoding='utf-8')
        for tbl in ('postgres_sabog_table','retailers','price_offers','users','user_profiles','revoked_tokens'):
            self.assertIn('CREATE TABLE IF NOT EXISTS ' + tbl, src)
        for phrase in ('owner_id INTEGER REFERENCES users(id)',
                       'is_public BOOLEAN NOT NULL DEFAULT FALSE',
                       'user_id INTEGER PRIMARY KEY REFERENCES users(id)',
                       'REFERENCES postgres_sabog_table(id)',
                       'REFERENCES retailers(id)',
                       'ADD COLUMN IF NOT EXISTS'):
            self.assertIn(phrase, src)
        self.assertNotIn('DROP TABLE', src)
        self.assertIn('SAMPLES = [', (ROOT/'seed.py').read_text())
        self.assertNotIn('generate_password_hash', (ROOT/'seed.py').read_text())

    def test_query_auth_and_permissions_present(self):
        src = (ROOT / 'app.py').read_text()
        for key in ('page_size', 'search', 'brand', 'sort', 'volume_ml', 'status', 'low_stock'):
            self.assertIn(key, src)
        for name in ('owner_error', 'retailer_owner_error', 'offer_owner_error'):
            self.assertIn('def ' + name, src)
        self.assertIn('ORDER BY po.price_kzt', src)
        self.assertIn("po.volume_ml = p.volume_ml", src)
        self.assertIn("token_in_blocklist_loader", (ROOT / 'auth_routes.py').read_text())

    def test_three_services(self):
        src = (ROOT / 'compose.yaml').read_text()
        for service in ('  frontend:', '  backend:', '  sabog_docker_db:'):
            self.assertIn(service, src)
        self.assertIn('perfume_data:', src)
        self.assertIn('claim_legacy.py', (ROOT / 'Dockerfile').read_text())

    def test_ui_services_and_reloadable_filters(self):
        for name in ('authService', 'catalogService', 'perfumeService', 'offerService', 'retailerService'):
            self.assertTrue((ROOT / f'frontend/src/api/{name}.js').exists())
        app = (ROOT / 'frontend/src/App.jsx').read_text()
        for path in ('/perfumes', '/profile', '/login', '/signup', '/stores', '/catalog/:id'):
            self.assertIn(f'path="{path}"', app)
        for page in ('Explore.jsx', 'Perfumes.jsx'):
            self.assertIn('useSearchParams', (ROOT / 'frontend/src/pages' / page).read_text())
        for page in (ROOT / 'frontend/src/pages').glob('*.jsx'):
            self.assertNotIn('fetch(', page.read_text(), f'{page.name} must call domain API service')
        for name in ('PriceOffers.jsx', 'Stores.jsx', 'CatalogItem.jsx'):
            self.assertTrue((ROOT/'frontend/src/pages'/name).exists())

    def test_postman_contract(self):
        path = ROOT / 'postman/Perfume_Atlas_Endterm.postman_collection.json'
        data = json.loads(path.read_text(encoding='utf-8'))
        requests = [it for group in data['item'] for it in group['item']]
        self.assertGreaterEqual(len(requests), 35)
        raw = '\n'.join(it['request']['url']['raw'] for it in requests)
        for fragment in ('/catalog?', '/api/auth/logout', '/price-offers', '/api/auth/password'):
            self.assertIn(fragment, raw)
        self.assertNotIn('realpassword123', path.read_text())

    def test_no_secrets_present(self):
        self.assertFalse((ROOT / '.env').exists())
        self.assertTrue((ROOT / '.env.example').exists())
        self.assertIn('REPLACE_WITH', (ROOT/'.env.example').read_text())
        self.assertFalse((ROOT / '.git').exists())


if __name__ == '__main__':
    unittest.main()
