from fastapi.testclient import TestClient
from app import app

client = TestClient(app)

def test_no_fake_market_data():
    r = client.post('/predictions', json={'symbol':'EUR/USD','duration':5,'chart_frame':1})
    assert r.status_code == 409

def test_no_fake_accuracy():
    r = client.get('/analytics')
    assert r.status_code == 200
    assert r.json()['accuracy'] is None

def test_import_requires_admin():
    r = client.post('/admin/candles/import?symbol=EUR%2FUSD&source=test', files={'file':('test.csv',b'timestamp,open,high,low,close\n','text/csv')})
    assert r.status_code == 403

def test_config_requires_admin():
    assert client.get('/admin/config').status_code == 403

def test_config_rejects_arbitrary_host(monkeypatch):
    from cryptography.fernet import Fernet
    monkeypatch.setenv('ADMIN_TOKEN','test-admin-token')
    monkeypatch.setenv('CREDENTIAL_ENCRYPTION_KEY',Fernet.generate_key().decode())
    r=client.put('/admin/config/apinex',headers={'X-Admin-Token':'test-admin-token'},json={'base_url':'https://127.0.0.1/v1','api_key':'test-key','model':'example'})
    assert r.status_code==422

def test_auto_duration_abstains_without_real_candles():
    r=client.post('/predictions/auto/EUR%2FUSD')
    assert r.status_code==409
    assert client.get('/predictions').json()==[]

def test_dashboard_has_no_fabricated_accuracy():
    import os
    from unittest.mock import patch
    with patch.dict(os.environ, {'ADMIN_TOKEN':'test-dashboard-secret'}):
        r=client.get('/analytics/dashboard',headers={'X-Admin-Token':'test-dashboard-secret'})
    assert r.status_code==200
    payload=r.json()
    assert payload['overall']['accuracy'] is None
    assert payload['today']['accuracy'] is None
    assert payload['live_data_connected'] is False
