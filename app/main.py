"""The Privilege Office: deployable concierge request website.

No claim of live booking is made until a verified supplier adapter is enabled.
"""
from __future__ import annotations
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import hmac
import json
import csv
import io
import os
from pathlib import Path
import secrets
import sqlite3
import time
from urllib.parse import quote
from xml.sax.saxutils import escape as xml_escape

from fastapi import FastAPI, Request, HTTPException, Query
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, EmailStr, Field, field_validator

from .catalog import ALL, BY_ID, GROUPS, CATEGORY_LABELS, CATEGORY_COPY, HOME_FEATURED, UNSPLASH

ROOT=Path(__file__).resolve().parents[1]
DB=Path(os.environ.get('TPO_DB_PATH',ROOT/'data'/'privilege.sqlite3'))
DB.parent.mkdir(parents=True,exist_ok=True)
app=FastAPI(title='The Privilege Office',version='1.0.0',docs_url=None,redoc_url=None)
app.mount('/static', StaticFiles(directory=ROOT/'static'),name='static')
# Starlette's Jinja2Templates enables autoescaping by default; passing `autoescape`
# explicitly is rejected by current Starlette releases and broke test collection.
views=Jinja2Templates(directory=ROOT/'templates')

NAV=[('Destinations','/destinations'),('Experiences','/explore?category=desert'),('Dining & Nightlife','/explore?category=restaurants'),('Travel','/travel'),('Visas & Passports','/visas'),('Business','/explore?category=business')]
COUNTRIES=[{'slug':'dubai','name':'Dubai','region':'United Arab Emirates','caption':'Where exceptional experiences begin.','image':'https://images.unsplash.com/photo-1512453979798-5ea266f8880c?w=1400&q=85','status':'Active enquiries'},
{'slug':'sri-lanka','name':'Sri Lanka','region':'Indian Ocean','caption':'Private retreats, remarkable landscapes.','image':'https://images.unsplash.com/photo-1544735716-392fe2489ffa?w=1400&q=85','status':'Concierge enquiries'},
{'slug':'morocco','name':'Morocco','region':'North Africa','caption':'A rich world of heritage and private discovery.','image':'https://images.unsplash.com/photo-1489749798305-4fea3ae63d43?w=1400&q=85','status':'Planned expansion'}]

class Enquiry(BaseModel):
    name:str=Field(min_length=2,max_length=140)
    email:EmailStr
    phone:str=Field(default='',max_length=50)
    category:str=Field(default='concierge',max_length=90)
    item:str=Field(default='',max_length=180)
    destination:str=Field(default='Dubai',max_length=90)
    date:str=Field(default='',max_length=50)
    guests:str=Field(default='',max_length=20)
    message:str=Field(min_length=5,max_length=4000)
    consent:bool
    website:str=Field(default='',max_length=200)
    @field_validator('name','category','item','destination','date','guests','message')
    @classmethod
    def trim(cls,v): return v.strip()

# SQLite persists customer requests. Runs without external accounts.
def connect():
    db=sqlite3.connect(str(DB),timeout=20)
    db.row_factory=sqlite3.Row
    return db

def init_db():
    with connect() as db:
        db.execute('''CREATE TABLE IF NOT EXISTS enquiries (
          id TEXT PRIMARY KEY,created_at TEXT NOT NULL,name TEXT NOT NULL,email TEXT NOT NULL,
          phone TEXT NOT NULL,category TEXT NOT NULL,item TEXT NOT NULL,destination TEXT NOT NULL,
          requested_date TEXT NOT NULL,guests TEXT NOT NULL,message TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'new'
        )''')
        db.execute('CREATE INDEX IF NOT EXISTS idx_enquiries_created ON enquiries(created_at DESC)')
        db.execute('CREATE INDEX IF NOT EXISTS idx_enquiries_status ON enquiries(status)')
        db.commit()
init_db()

visits=defaultdict(list)
def rate_limit(client:str,max_calls=7,window=900):
    now=time.monotonic()
    recent=[t for t in visits[client] if now-t<window]
    if len(recent)>=max_calls: return False
    recent.append(now)
    visits[client]=recent
    return True

def render(request:Request,view:str,**context):
    data={'request':request,'brand':'The Privilege Office','nav':NAV,'countries':COUNTRIES,
          'groups':GROUPS,'category_labels':CATEGORY_LABELS,'year':datetime.now().year,
          'title':'The Privilege Office | Privately Arranged','description':'A private concierge for travel, luxury experiences, reservations, mobility and business services in Dubai, Sri Lanka and beyond.',
          'active':''}
    data.update(context)
    return views.TemplateResponse(request,view,data)

@app.get('/',response_class=HTMLResponse)
def home(request:Request):
    featured=HOME_FEATURED
    spotlight=[BY_ID.get(x) for x in ['restaurants-nobu','restaurants-sexy-fish','restaurants-krasota','restaurants-gal','beach_clubs-nikki-beach','nightclubs-ora']]
    return render(request,'home.html',title='The Privilege Office | Everything, Exceptionally Arranged',featured=featured,spotlight=[x for x in spotlight if x],hero_image='https://images.unsplash.com/photo-1512453979798-5ea266f8880c?w=1800&q=88',active='home')

@app.get('/explore',response_class=HTMLResponse)
def explore(request:Request,category:str='',destination:str='All',q:str='',page:int=1):
    if category and category not in CATEGORY_LABELS: raise HTTPException(404)
    filt=[x for x in ALL if (not category or x.category==category) and (not destination or destination=='All' or x.country==destination) and (not q or q.casefold() in (x.name+' '+x.label+' '+x.location+' '+x.description).casefold())]
    page=max(1,min(page,1000)); per_page=21
    pg=filt[(page-1)*per_page:page*per_page]
    title=CATEGORY_LABELS.get(category,'Discover Privilege')
    desc=CATEGORY_COPY.get(category,'Considered experiences, carefully curated.')
    return render(request,'listing.html',title=f'{title} | The Privilege Office',active='explore',page_title=title,page_intro=desc,items=pg,total=len(filt),current_category=category,current_destination=destination,query=q,page=page,total_pages=(len(filt)+per_page-1)//per_page,hero_image=(pg[0].image if pg else ''))

@app.get('/collections/{category}',response_class=HTMLResponse)
def collections(request:Request,category:str):
    if category not in CATEGORY_LABELS: raise HTTPException(404)
    return explore(request,category=category,destination='All')

@app.get('/experience/{item_id}',response_class=HTMLResponse)
def experience(request:Request,item_id:str):
    item=BY_ID.get(item_id)
    if not item: raise HTTPException(404)
    related=[x for x in ALL if x.category==item.category and x.id!=item.id][:4]
    return render(request,'detail.html',title=f'{item.name} | The Privilege Office',description=item.description,item=item,related=related,active='explore')

@app.get('/destinations',response_class=HTMLResponse)
def destinations(request:Request):
    return render(request,'destinations.html',title='Our Destinations | The Privilege Office',active='destinations')

@app.get('/destinations/{slug}',response_class=HTMLResponse)
def destination(request:Request,slug:str):
    c=next((d for d in COUNTRIES if d['slug']==slug),None)
    if not c: raise HTTPException(404)
    name={'dubai':'Dubai','sri-lanka':'Sri Lanka','morocco':'Morocco'}[slug]
    items=[x for x in ALL if x.country==name][:12]
    return render(request,'destination.html',title=f'{name} | The Privilege Office',country=c,items=items,active='destinations')

@app.get('/travel',response_class=HTMLResponse)
def travel(request:Request):
    categories=[g for g in GROUPS if g['slug'] in ['flights','hotels','villas','cars','jets','yachts','chauffeurs']]
    return render(request,'hub.html',title='Travel | The Privilege Office',page_title='Travel, privately arranged.',page_intro='From your first flight to your last transfer, one office oversees every detail.',cards=categories,active='travel',hero_image='https://images.unsplash.com/photo-1436491865332-7a61a109cc05?w=1800&q=85')

@app.get('/experiences',response_class=HTMLResponse)
def experiences(request:Request):
    categories=[g for g in GROUPS if g['slug'] in ['desert','water','air','wellness','culture','events']]
    return render(request,'hub.html',title='Experiences | The Privilege Office',page_title='The art of experiencing more.',page_intro='The spectacular and the unexpected, thoughtfully brought together.',cards=categories,active='explore',hero_image=UNSPLASH['desert'])

@app.get('/nightlife',response_class=HTMLResponse)
def nightlife(request:Request):
    categories=[g for g in GROUPS if g['slug'] in ['restaurants','nightclubs','beach_clubs','dining_entertainment']]
    return render(request,'hub.html',title='Dining & Nightlife | The Privilege Office',page_title='An evening worth remembering.',page_intro='Curated dining, coastal afternoons and after-dark addresses.',cards=categories,active='explore',hero_image=BY_ID['restaurants-nobu'].image)

@app.get('/flights',response_class=HTMLResponse)
def flights(request:Request):
    return render(request,'air_search.html',title='Private Flight Planning | The Privilege Office',mode='flights',active='travel')

@app.get('/private-jets',response_class=HTMLResponse)
def private_jets(request:Request):
    return render(request,'air_search.html',title='Private Jet Charter | The Privilege Office',mode='jets',active='travel')

@app.get('/car-rentals')
def car_rentals(): return RedirectResponse('/collections/cars',status_code=302)
@app.get('/hotels')
def hotels(): return RedirectResponse('/collections/hotels',status_code=302)
@app.get('/yachts')
def yachts(): return RedirectResponse('/collections/yachts',status_code=302)
@app.get('/jet-skis')
def jet_skis(): return RedirectResponse('/collections/water',status_code=302)
@app.get('/restaurants')
def restaurants(): return RedirectResponse('/collections/restaurants',status_code=302)
@app.get('/lounges')
def lounges(): return RedirectResponse('/collections/nightclubs',status_code=302)
@app.get('/visa-services')
def visa_services(): return RedirectResponse('/visas',status_code=302)

@app.get('/visas',response_class=HTMLResponse)
def visas(request:Request):
    return render(request,'visas.html',title='Visas & Global Mobility | The Privilege Office',description='Explore travel documentation, prepare submissions and ask a human specialist to verify requirements.',active='visas')

@app.get('/passport-atlas',response_class=HTMLResponse)
def passports(request:Request):
    return render(request,'passport.html',title='Passport Atlas | The Privilege Office',description='Explore passport and entry document considerations. Official requirements always take precedence.',active='visas')

@app.get('/concierge',response_class=HTMLResponse)
def concierge(request:Request):
    return render(request,'concierge.html',title='Private Concierge | The Privilege Office',active='concierge')

@app.get('/membership',response_class=HTMLResponse)
def membership(request:Request):
    return render(request,'membership.html',title='Membership | The Privilege Office')

@app.get('/about',response_class=HTMLResponse)
def about(request:Request):
    return render(request,'about.html',title='Our Philosophy | The Privilege Office')

@app.get('/request',response_class=HTMLResponse)
def request_page(request:Request,category:str='',item:str='',destination:str='Dubai'):
    item_obj=BY_ID.get(item)
    return render(request,'request.html',title='Make a Private Request | The Privilege Office',category=category,item=item_obj,destination=destination,active='concierge')

@app.get('/contact',response_class=HTMLResponse)
def contact(request:Request): return RedirectResponse('/request',status_code=302)

@app.get('/journal',response_class=HTMLResponse)
def journal(request:Request):
    return render(request,'journal.html',title='The Journal | The Privilege Office')

@app.get('/api/catalog')
def api_catalog(category:str='',country:str='',q:str='',limit:int=Query(50,ge=1,le=250)):
    return {'count':len(ALL),'items':[x.dict() for x in ALL if (not category or x.category==category) and (not country or x.country==country) and (not q or q.lower() in x.name.lower())][:limit]}

@app.post('/api/enquiries')
async def create_enquiry(request:Request,payload:Enquiry):
    origin=request.headers.get('origin')
    if origin:
        try:
            from urllib.parse import urlparse
            src=urlparse(origin); dest=request.url
            allowed={(dest.scheme,dest.netloc)}
            configured=os.environ.get('TPO_SITE_URL','')
            if configured:
                live=urlparse(configured)
                allowed.add((live.scheme,live.netloc))
            if (src.scheme,src.netloc) not in allowed:
                return JSONResponse({'error':'Invalid request origin.'},status_code=403)
        except Exception:
            return JSONResponse({'error':'Invalid request origin.'},status_code=403)
    if payload.website:
        return JSONResponse({'ok':True,'message':'Request received.'},status_code=202)
    if not payload.consent:
        raise HTTPException(422,'Consent is required.')
    ip=request.client.host if request.client else 'unknown'
    if not rate_limit(ip):
        raise HTTPException(429,'Too many requests. Please contact our office directly.')
    uid=secrets.token_hex(7).upper()
    ref=f'TPO-{uid}'
    try:
        with connect() as db:
            db.execute('INSERT INTO enquiries (id,created_at,name,email,phone,category,item,destination,requested_date,guests,message,status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                       (ref,datetime.now(timezone.utc).isoformat(),payload.name,payload.email,payload.phone,payload.category,payload.item,payload.destination,payload.date,payload.guests,payload.message,'new'))
            db.commit()
    except sqlite3.Error:
        raise HTTPException(500,'Unable to save your request. Please contact us by email.')
    return {'ok':True,'reference':ref,'status':'received','message':'Your private request has been received for review. No booking or supplier availability has been confirmed.'}

@app.get('/api/health')
def health():
    try:
        with connect() as db: db.execute('SELECT 1').fetchone()
        return {'status':'ok','storage':'available','booking_mode':'enquiry_only'}
    except sqlite3.Error: return JSONResponse({'status':'degraded'},status_code=503)

# Admin only enabled when a private key is set; no credentials packaged.
ADMIN_KEY=os.environ.get('TPO_ADMIN_KEY','')
SESSION_SECRET=os.environ.get('TPO_SESSION_SECRET','')
def session_valid(request:Request):
    if not ADMIN_KEY or not SESSION_SECRET: return False
    cookie=request.cookies.get('tpo_session','')
    try:
        t,nonce,sig=cookie.split('.')
        if abs(time.time()-int(t))>43200:return False
        good=hmac.new(SESSION_SECRET.encode(),f'{t}.{nonce}'.encode(),hashlib.sha256).hexdigest()
        return hmac.compare_digest(good,sig)
    except Exception:return False

@app.get('/office',response_class=HTMLResponse)
def office(request:Request):
    if not ADMIN_KEY or not SESSION_SECRET: return render(request,'office.html',admin_disabled=True,logged_in=False,title='Office | The Privilege Office')
    if not session_valid(request): return render(request,'office.html',admin_disabled=False,logged_in=False,title='Office Sign In')
    with connect() as db:
        result=[dict(row) for row in db.execute('SELECT * FROM enquiries ORDER BY created_at DESC LIMIT 200').fetchall()]
    return render(request,'office.html',admin_disabled=False,logged_in=True,enquiries=result,title='Office | The Privilege Office')

class Login(BaseModel): password:str
@app.post('/api/office/login')
def office_login(request:Request,payload:Login):
    if not ADMIN_KEY or not SESSION_SECRET: raise HTTPException(503,'Admin not configured.')
    ip=request.client.host if request.client else 'unknown'
    if not rate_limit('office-'+ip,5,900):raise HTTPException(429,'Too many attempts')
    if not secrets.compare_digest(payload.password,ADMIN_KEY): raise HTTPException(401,'Invalid access key.')
    t=str(int(time.time())); nonce=secrets.token_hex(12)
    sig=hmac.new(SESSION_SECRET.encode(),f'{t}.{nonce}'.encode(),hashlib.sha256).hexdigest()
    response=JSONResponse({'ok':True})
    response.set_cookie('tpo_session',f'{t}.{nonce}.{sig}',max_age=43200,httponly=True,secure=os.environ.get('TPO_SECURE_COOKIES','false').lower()=='true',samesite='strict')
    return response
@app.post('/api/office/logout')
def office_logout():
    res=JSONResponse({'ok':True});res.delete_cookie('tpo_session');return res

@app.get('/api/office/export.csv')
def office_export(request:Request):
    if not session_valid(request): raise HTTPException(401,'Unauthorized')
    buff=io.StringIO()
    fields=['id','created_at','name','email','phone','category','item','destination','requested_date','guests','message','status']
    writer=csv.writer(buff)
    writer.writerow(fields)
    with connect() as db:
        for entry in db.execute('SELECT '+','.join(fields)+' FROM enquiries ORDER BY created_at DESC LIMIT 10000').fetchall():
            values=[]
            for v in entry:
                value=str(v or '')
                # Guard against spreadsheet formula injection in CSV exports.
                if value.startswith(('=','+','-','@','\t','\r')):value="'"+value
                values.append(value)
            writer.writerow(values)
    return Response(buff.getvalue(),media_type='text/csv',headers={'Content-Disposition':'attachment; filename="tpo-enquiries.csv"','Cache-Control':'no-store'})

class StatusUpdate(BaseModel): status:str
@app.patch('/api/office/enquiries/{ref}')
def update_status(request:Request,ref:str,payload:StatusUpdate):
    if not session_valid(request):raise HTTPException(401)
    if payload.status not in ['new','in_review','quoted','closed']:raise HTTPException(422,'Invalid status')
    with connect() as db:
        cur=db.execute('UPDATE enquiries SET status=? WHERE id=?',(payload.status,ref));db.commit()
        if not cur.rowcount:raise HTTPException(404)
    return {'ok':True}

@app.middleware('http')
async def security_headers(request:Request,call_next):
    response=await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['X-Frame-Options']='DENY'
    response.headers['Referrer-Policy']='strict-origin-when-cross-origin'
    response.headers['Permissions-Policy']='geolocation=(), microphone=(), payment=()'
    return response

@app.get('/robots.txt')
def robots():return Response('User-agent: *\nAllow: /\nDisallow: /office\nDisallow: /api/\nSitemap: https://theprivilegeoffice.com/sitemap.xml\n',media_type='text/plain')
@app.get('/sitemap.xml')
def sitemap():
    base=os.environ.get('TPO_SITE_URL','https://theprivilegeoffice.com').rstrip('/')
    p=['/','/flights','/private-jets','/car-rentals','/hotels','/yachts','/jet-skis','/explore','/experiences','/nightlife','/travel','/visas','/passport-atlas','/concierge','/destinations','/destinations/dubai','/destinations/sri-lanka','/about','/membership','/journal']
    p.extend(f'/collections/{x}' for x in CATEGORY_LABELS)
    p.extend(f'/experience/{x.id}' for x in ALL if x.country=='Dubai')
    xml='<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join(f'<url><loc>{xml_escape(base+path)}</loc></url>' for path in p)+'</urlset>'
    return Response(xml,media_type='application/xml')

@app.exception_handler(404)
async def not_found(request:Request,exc):
    response=render(request,'404.html',title='Page not found | The Privilege Office')
    response.status_code=404
    return response

if __name__=='__main__':
    import uvicorn
    uvicorn.run('app.main:app',host='0.0.0.0',port=int(os.getenv('PORT','8000')),reload=False)
