"""Integration smoke tests for public routes, enquiry persistence and admin configuration."""
import os
from pathlib import Path
import tempfile
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['TPO_DB_PATH']=str(Path(tempfile.gettempdir())/'tpo_smoke_test.sqlite3')
from fastapi.testclient import TestClient
from app.main import app
from app.catalog import ALL,VENUE_GROUPS

client=TestClient(app)

def test_catalogue_completeness():
    assert len(ALL)>=200
    assert sum(map(len,VENUE_GROUPS.values()))==81
    for slug in ['restaurants','nightclubs','beach_clubs','dining_entertainment','hotels','cars','jets','yachts','water','desert','flights']:
        assert any(x.category==slug for x in ALL)

def test_public_routes():
    for path in ['/','/travel','/flights','/private-jets','/experiences','/nightlife','/visas','/passport-atlas','/concierge','/membership','/about','/request','/destinations','/destinations/dubai','/destinations/sri-lanka','/destinations/morocco','/collections/restaurants','/collections/cars','/collections/jets','/experience/restaurants-nobu','/journal','/office','/sitemap.xml','/api/health']:
        r=client.get(path);assert r.status_code==200,(path,r.status_code,r.text[:200])

def test_enquiry_persists_and_no_false_booking():
    r=client.post('/api/enquiries',json={'name':'Test Guest','email':'guest@example.com','phone':'+9715000000','category':'yachts','item':'Charter','destination':'Dubai','message':'Please arrange a private sunset charter for us.','consent':True})
    assert r.status_code==200,r.text
    payload=r.json()
    assert payload['reference'].startswith('TPO-')
    assert payload['status']=='received'
    assert 'No booking' in payload['message']

def test_consent_required():
    r=client.post('/api/enquiries',json={'name':'Test Guest','email':'guest@example.com','message':'Enquiry without consent','consent':False})
    assert r.status_code==422

def test_no_default_admin():
    r=client.get('/office'); assert r.status_code==200
    assert 'Office access not configured' in r.text
    r=client.post('/api/office/login',json={'password':'admin'})
    assert r.status_code==503

def test_invalid_catalog_and_path():
    assert client.get('/experience/not-real').status_code==404
    assert client.get('/collections/not-real').status_code==404

def test_staff_login_and_status_updates(monkeypatch):
    import app.main as module
    monkeypatch.setattr(module,'ADMIN_KEY','a very secure demo only password not deployed')
    monkeypatch.setattr(module,'SESSION_SECRET','test-only-signed-cookie-session-key-very-long')
    response=client.post('/api/office/login',json={'password':'a very secure demo only password not deployed'})
    assert response.status_code==200
    office=client.get('/office')
    assert office.status_code==200 and 'Test Guest' in office.text
    with module.connect() as db:
        ref=db.execute('SELECT id FROM enquiries ORDER BY created_at DESC LIMIT 1').fetchone()['id']
    update=client.patch(f'/api/office/enquiries/{ref}',json={'status':'in_review'})
    assert update.status_code==200
    with module.connect() as db:
        assert db.execute('SELECT status FROM enquiries WHERE id=?',(ref,)).fetchone()['status']=='in_review'
    logout=client.post('/api/office/logout')
    assert logout.status_code==200
