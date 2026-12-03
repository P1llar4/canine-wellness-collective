import commerce, integration, research, marketing, academy, members, security, checkout, payments, launch
import os, sqlite3, json, html, secrets, hmac, re, base64
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit, parse_qs
ROOT=Path(__file__).resolve().parent
ENVIRONMENT=os.environ.get('ENVIRONMENT','development').lower()
PRODUCTION=ENVIRONMENT=='production'
HOST=os.environ.get('HOST','0.0.0.0' if PRODUCTION else '127.0.0.1')
PORT=int(os.environ.get('PORT','8000'))
DB=Path(os.environ.get('WELLNESS_DB_PATH',str(ROOT/'wellness.db'))).expanduser()
MEDIA_DIR=Path(os.environ.get('WELLNESS_MEDIA_DIR',str(ROOT/'media'))).expanduser()
if PRODUCTION and not os.environ.get('WELLNESS_PASSWORD'): raise RuntimeError('WELLNESS_PASSWORD is required in production')
PASSWORD=os.environ.get('WELLNESS_PASSWORD') or secrets.token_urlsafe(18)
TOKEN=secrets.token_urlsafe(32)
CATEGORIES=['Puppy development','Behavior','Cooperative care','Senior wellness','Nutrition','Enrichment','Physical wellness','Product reviews']
SEED={'title':'How to Play With Your Puppy to Reduce Nipping','stage':'Puppy','category':'Puppy development','description':'Eight reward-based strategies for play, bite inhibition and self-control.','author':'Canine Wellness Collective','status':'published','image':'/puppy-nipping.png','alt':'Eight strategies for reducing puppy nipping','body':'Puppies use their mouths to explore, play and communicate. Nipping is often a normal developmental behavior associated with teething, excitement, fatigue or frustration.\n\n## Eight strategies\n1. Use long toys instead of bare hands.\n2. Play gentle tug and exchange the toy for a treat before restarting.\n3. When teeth touch skin, calmly stop interaction briefly.\n4. Alternate short play bursts with calm pauses.\n5. Redirect before excitement escalates.\n6. Offer supervised scent games.\n7. Pause and allow voluntary reengagement.\n8. Provide plenty of rest.\n\n## Measure progress\nLook for softer mouthing, fewer incidents and faster recovery. Avoid physical punishment and rough tugging. Consult a veterinarian or qualified reward-based behavior professional for escalating bites or sudden behavior changes.'}
FIELDS=list(SEED)
def connect():
    db=sqlite3.connect(DB); db.row_factory=sqlite3.Row; return db
PRODUCT_FIELDS=['name','stage','category','description','benefits','cautions','criteria','url','affiliate','status']
PRODUCTS=[
('Long fleece tug toy','Puppy','Play','Gentle interactive play with distance from hands.','Structured tug and toy redirection.','Supervise; avoid rough jerking and loose fibers.','Soft material, suitable length, secure seams.'),
('Rubber enrichment toy','All','Enrichment','Food-based engagement and quiet activity.','Independent exploration and enrichment.','Choose size to prevent swallowing; inspect for damage.','Appropriate size, durable material, easy cleaning.'),
('Orthopedic dog bed','Senior','Comfort','Supportive resting surface for older dogs.','Comfort and accessible rest.','Not a treatment for pain; consult a veterinarian.','Low entry, washable cover, supportive foam.'),
('Non-slip floor runner','Senior','Mobility','Improves traction on smooth household floors.','More secure footing.','Secure edges to avoid trip hazards.','Non-slip backing, low profile, washable.'),
('Soft grooming brush','All','Cooperative care','Tool for gentle brushing practice.','Short voluntary handling sessions.','Match brush to coat; stop if uncomfortable.','Rounded tips, suitable coat type, comfortable grip.'),
('Snuffle mat','All','Enrichment','Supervised food-search activity.','Encourages sniffing and slower engagement.','Remove if chewing or swallowing fabric.','Washable, secure construction, appropriate difficulty.')]
def init():
    DB.parent.mkdir(parents=True,exist_ok=True); MEDIA_DIR.mkdir(parents=True,exist_ok=True)
    with connect() as db:
        commerce.init(db)
        integration.init(db)
        research.init(db)
        marketing.init(db)
        academy.init(db)
        members.init(db)
        security.init(db)
        checkout.init(db)
        launch.init(db)
        db.execute('CREATE TABLE IF NOT EXISTS articles (id INTEGER PRIMARY KEY, '+','.join(f'{k} TEXT NOT NULL' for k in FIELDS)+', updated TEXT DEFAULT CURRENT_TIMESTAMP)')
        db.execute('CREATE TABLE IF NOT EXISTS products (id INTEGER PRIMARY KEY, '+','.join(k+' TEXT NOT NULL' for k in PRODUCT_FIELDS)+')')
        db.execute('CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY)')
        if not db.execute("SELECT 1 FROM settings WHERE key='seeded'").fetchone():
            db.execute('INSERT INTO articles ('+','.join(FIELDS)+') VALUES ('+','.join('?' for _ in FIELDS)+')',list(SEED.values()))
            db.execute("INSERT INTO settings VALUES ('seeded')")
        if not db.execute("SELECT 1 FROM settings WHERE key='products_v4'").fetchone():
            db.executemany('INSERT INTO products ('+','.join(PRODUCT_FIELDS)+') VALUES ('+','.join('?' for _ in PRODUCT_FIELDS)+')',[(*r,'','no','published') for r in PRODUCTS])
            db.execute("INSERT INTO settings VALUES ('products_v4')")
def esc(x): return html.escape(str(x),quote=True)
def body_html(s):
    return ''.join('<h2>'+esc(line[3:])+'</h2>' if line.startswith('## ') else '<p>'+esc(line)+'</p>' for line in s.splitlines() if line.strip())
def valid_image(s): return s=='/puppy-nipping.png' or bool(re.fullmatch(r'/media/[a-f0-9]{32}\.(png|jpg|webp)',s)) or s==''
class Handler(BaseHTTPRequestHandler):
    def send(self, data, status=200, kind='text/html; charset=utf-8', headers=None):
        if isinstance(data,str): data=data.encode()
        self.send_response(status); self.send_header('Content-Type',kind); self.send_header('Content-Length',str(len(data))); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Cache-Control','no-store'); self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self' https://checkout.stripe.com"); self.send_header('Referrer-Policy','same-origin'); self.send_header('Permissions-Policy','camera=(), microphone=(), geolocation=()')
        if PRODUCTION: self.send_header('Strict-Transport-Security','max-age=31536000; includeSubDomains')
        for k,v in (headers or {}).items(): self.send_header(k,v)
        self.end_headers(); self.wfile.write(data)
    def js(self,data,status=200): self.send(json.dumps(data),status,'application/json')
    def cookie(self,name,value,max_age=None,same_site='Lax'):
        parts=[f'{name}={value}','HttpOnly',f'SameSite={same_site}','Path=/']
        if max_age is not None: parts.append(f'Max-Age={int(max_age)}')
        if PRODUCTION: parts.append('Secure')
        return '; '.join(parts)
    def auth(self): return any(hmac.compare_digest(c.strip(),'wellness='+TOKEN) for c in self.headers.get('Cookie','').split(';'))
    def read_json(self):
        n=int(self.headers.get('Content-Length','0'))
        if n>9_000_000 or n<0: raise ValueError('Request too large')
        return json.loads(self.rfile.read(n))
    def do_GET(self):
        p=urlsplit(self.path).path
        if p=='/healthz': return self.js({'ok':True,'version':'11.1','environment':ENVIRONMENT})
        if p=='/launch': return self.send((ROOT/'launch.html').read_text(encoding="utf-8"))
        if p=='/api/launch':
            if not self.auth(): return self.js({'error':'Sign in required'},401)
            with connect() as db: return self.js(launch.data(db))
        if p=='/checkout': return self.send((ROOT/'checkout.html').read_text(encoding="utf-8"))
        if p=='/reset': return self.send((ROOT/'reset.html').read_text(encoding="utf-8"))
        if p=='/verify':
            token=parse_qs(urlsplit(self.path).query).get('token',[''])[0]
            try:
                with connect() as db: security.verify_email(db,token)
                return self.send('<!doctype html><meta charset="utf-8"><title>Email verified</title><main style="font:16px system-ui;max-width:650px;margin:70px auto;padding:20px"><h1>Email verified</h1><p>Your account is verified. You can return to your member account and continue.</p><p><a href="/account">Open member account</a></p></main>')
            except ValueError as e: return self.send('<!doctype html><meta charset="utf-8"><title>Verification link</title><main style="font:16px system-ui;max-width:650px;margin:70px auto;padding:20px"><h1>Verification link unavailable</h1><p>'+esc(e)+'</p><p><a href="/account">Return to account</a></p></main>',400)
        if p=='/api/platform/status': return self.js({'payments':payments.status(),'email':security.status(),'environment':ENVIRONMENT})
        if p=='/api/store/catalog':
            with connect() as db: return self.js({'products':checkout.catalog(db)})
        if p=='/api/member/orders':
            with connect() as db:
                m=members.session_member(db,self.headers.get('Cookie',''))
                if not m: return self.js({'error':'Member sign in required'},401)
                return self.js({'orders':checkout.member_orders(db,m['id'])})
        if p=='/account': return self.send((ROOT/'account.html').read_text(encoding="utf-8"))
        if p=='/member-admin': return self.send((ROOT/'member-admin.html').read_text(encoding="utf-8"))
        if p=='/api/member/me':
            with connect() as db:
                m=members.session_member(db,self.headers.get('Cookie',''))
                return self.js({'signed_in':bool(m),'member':members.public_member(db,m['id']) if m else None})
        if p=='/api/member/dashboard':
            with connect() as db:
                m=members.session_member(db,self.headers.get('Cookie',''))
                if not m: return self.js({'error':'Member sign in required'},401)
                data=members.dashboard(db,m['id']); data['orders']=checkout.member_orders(db,m['id'])
                sub=db.execute('SELECT * FROM member_subscriptions WHERE member=?',(m['id'],)).fetchone(); data['subscription']=dict(sub) if sub else None
                return self.js(data)
        if p=='/api/member/progress':
            with connect() as db:
                m=members.session_member(db,self.headers.get('Cookie',''))
                if not m: return self.js({'error':'Member sign in required'},401)
                return self.js({'progress':members.progress_rows(db,m['id'])})
        if p=='/api/member/admin':
            if not self.auth(): return self.js({'error':'Administrator sign in required'},401)
            with connect() as db:
                data=members.admin_data(db)
                data['customer_orders']=[dict(r) for r in db.execute('''SELECT o.*,a.email,a.name member_name FROM customer_orders o JOIN member_accounts a ON a.id=o.member ORDER BY o.id DESC''')]
                return self.js(data)
        if p=='/api/member/resource/download':
            try:
                rid=int(parse_qs(urlsplit(self.path).query).get('id',['0'])[0])
                with connect() as db:
                    m=members.session_member(db,self.headers.get('Cookie',''))
                    if not m: return self.send('Member sign in required',401,'text/plain; charset=utf-8')
                    text_data,filename=members.resource_download(db,m['id'],rid)
                return self.send(text_data,kind='text/markdown; charset=utf-8',headers={'Content-Disposition':f'attachment; filename="{filename}"'})
            except PermissionError as e: return self.send(str(e),403,'text/plain; charset=utf-8')
            except (ValueError,TypeError) as e: return self.send(str(e),404,'text/plain; charset=utf-8')
        if p=='/academy': return self.send((ROOT/'academy.html').read_text(encoding="utf-8"))
        if p=='/academy-admin': return self.send((ROOT/'academy-admin.html').read_text(encoding="utf-8"))
        if p=='/api/academy':
            with connect() as db: return self.js(academy.data(db,True))
        if p=='/api/academy/admin':
            if not self.auth(): return self.js({'error':'Sign in required'},401)
            with connect() as db: return self.js(academy.data(db,False))
        if p=='/api/academy/workbook':
            try:
                course=int(parse_qs(urlsplit(self.path).query).get('course',['0'])[0])
                with connect() as db: text_data,filename=academy.workbook(db,course)
                return self.send(text_data,kind='text/markdown; charset=utf-8',headers={'Content-Disposition':f'attachment; filename="{filename}"'})
            except (ValueError,TypeError): return self.send('Course not found',404,'text/plain; charset=utf-8')
        if p=='/marketing': return self.send((ROOT/'marketing.html').read_text(encoding="utf-8"))
        if p=='/api/marketing':
            if not self.auth(): return self.js({'error':'Sign in required'},401)
            with connect() as db: return self.js(marketing.data(db))
        if p=='/research': return self.send((ROOT/'research.html').read_text(encoding="utf-8"))
        if p=='/api/research':
            if not self.auth(): return self.js({'error':'Sign in required'},401)
            with connect() as db: return self.js(research.data(db))
        if p=='/integrations': return self.send((ROOT/'integrations.html').read_text(encoding="utf-8"))
        if p=='/api/integrations':
            if not self.auth(): return self.js({'error':'Sign in required'},401)
            with connect() as db: return self.js(integration.data(db))
        if p=='/commerce': return self.send((ROOT/'commerce.html').read_text(encoding="utf-8"))
        if p=='/api/commerce':
            if not self.auth(): return self.js({'error':'Sign in required'},401)
            with connect() as db: return self.js(commerce.list_data(db))
        if p=='/': return self.send((ROOT/'index.html').read_text(encoding="utf-8"))
        if p=='/assessment': return self.send((ROOT/'assessment.html').read_text(encoding="utf-8"))
        if p=='/assessment.js': return self.send((ROOT/'assessment.js').read_text(encoding="utf-8"),kind='text/javascript; charset=utf-8')
        if p in ['/shop','/shop-admin']: return self.send((ROOT/('shop.html' if p=='/shop' else 'shop-admin.html')).read_text(encoding="utf-8"))
        if p in ['/api/products','/api/admin/products']:
            if p.startswith('/api/admin') and not self.auth():return self.js({'error':'Sign in required'},401)
            with connect() as db: rows=db.execute('SELECT * FROM products '+("WHERE status='published'" if p=='/api/products' else '')+' ORDER BY id').fetchall()
            return self.js([dict(r) for r in rows])
        if p=='/admin': return self.send((ROOT/'admin.html').read_text(encoding="utf-8"))
        if p=='/api/articles' or p=='/api/admin':
            if p.endswith('admin') and not self.auth(): return self.js({'error':'Sign in required'},401)
            with connect() as db: rows=db.execute('SELECT * FROM articles '+("WHERE status='published'" if p.endswith('articles') else '')+' ORDER BY updated DESC,id DESC').fetchall()
            return self.js([dict(r) for r in rows])
        if re.fullmatch(r'/article/\d+',p):
            with connect() as db: a=db.execute("SELECT * FROM articles WHERE id=? AND status='published'",(int(p.split('/')[-1]),)).fetchone()
            if not a:return self.send('Not found',404)
            img=f'<img src="{esc(a["image"])}" alt="{esc(a["alt"])}">' if a['image'] else ''
            style=(ROOT/'index.html').read_text(encoding="utf-8").split('<style>',1)[1].split('</style>',1)[0]
            return self.send(f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="description" content="{esc(a["description"])}"><title>{esc(a["title"])}</title><style>{style}</style><nav><a href="/#library">← Wellness library</a></nav><section class="article"><span class="eyebrow">{esc(a["category"])} · {esc(a["stage"])}</span><h1 style="font-size:clamp(2rem,5vw,3.5rem)">{esc(a["title"])}</h1><p>{esc(a["author"])}</p>{img}{body_html(a["body"])}<p><small>Educational information, not individualized veterinary advice.</small></p></section></html>')
        if p=='/puppy-nipping.png':
            f=ROOT/'puppy-nipping.png'
            if f.is_file(): return self.send(f.read_bytes(),kind='image/png')
        if re.fullmatch(r'/media/[a-f0-9]{32}\.(png|jpg|webp)',p):
            f=MEDIA_DIR/p.split('/')[-1]
            if f.is_file():return self.send(f.read_bytes(),kind={'png':'image/png','jpg':'image/jpeg','webp':'image/webp'}[f.suffix[1:]])
        self.send('Not found',404)
    def do_POST(self):
        p=urlsplit(self.path).path
        try:
            if p=='/api/payments/stripe/webhook':
                n=int(self.headers.get('Content-Length','0'))
                if n<1 or n>2_000_000: return self.js({'error':'Invalid webhook size'},400)
                raw=self.rfile.read(n)
                event=payments.verify_webhook(raw,self.headers.get('Stripe-Signature',''))
                with connect() as db: result=payments.process_event(db,event)
                return self.js(result)
            if self.headers.get('Content-Type','').split(';')[0]!='application/json': return self.js({'error':'JSON required'},415)
            d=self.read_json()
            if p=='/api/login':
                if not hmac.compare_digest(str(d.get('password','')),PASSWORD):return self.js({'error':'Incorrect password'},401)
                return self.send('{"ok":true}',kind='application/json',headers={'Set-Cookie':self.cookie('wellness',TOKEN,same_site='Strict')})
            if p=='/api/member/register':
                with connect() as db:
                    result=members.register(db,d); token=result.pop('token'); m=db.execute('SELECT * FROM member_accounts WHERE id=?',(result['member']['id'],)).fetchone(); verification=security.request_verification(db,m)
                result['verification']=verification
                return self.send(json.dumps(result),kind='application/json',headers={'Set-Cookie':self.cookie('cwc_member',token,2592000,'Lax')})
            if p=='/api/member/login':
                with connect() as db: result=members.login(db,d)
                token=result.pop('token')
                return self.send(json.dumps(result),kind='application/json',headers={'Set-Cookie':self.cookie('cwc_member',token,2592000,'Lax')})
            if p=='/api/member/logout':
                with connect() as db: members.logout(db,members.session_token(self.headers.get('Cookie','')))
                return self.send('{"ok":true}',kind='application/json',headers={'Set-Cookie':self.cookie('cwc_member','',0,'Lax')})
            if p=='/api/member/request-reset':
                with connect() as db: result=security.request_reset(db,d.get('email'))
                return self.js(result)
            if p=='/api/member/reset-password':
                with connect() as db: result=security.reset_password(db,str(d.get('token','')),str(d.get('password','')))
                return self.js(result)
            if p in ['/api/member/request-verification','/api/member/dog','/api/member/dog/delete','/api/member/progress','/api/checkout/order','/api/checkout/cancel','/api/checkout/dev-pay','/api/checkout/membership','/api/checkout/dev-membership']:
                with connect() as db:
                    m=members.session_member(db,self.headers.get('Cookie',''))
                    if not m: return self.js({'error':'Member sign in required'},401)
                    if p=='/api/member/request-verification': result=security.request_verification(db,m)
                    elif p=='/api/member/dog': result=members.save_dog(db,m['id'],d)
                    elif p=='/api/member/dog/delete': result=members.delete_dog(db,m['id'],d)
                    elif p=='/api/member/progress': result=members.save_progress(db,m['id'],d)
                    elif p=='/api/checkout/order':
                        order=checkout.create_order(db,m['id'],d.get('items'))
                        if payments.configured():
                            try: result=payments.order_checkout(db,m['id'],order['id'])
                            except Exception:
                                checkout.cancel_unpaid(db,order['id'],m['id']); raise
                        else: result={'ok':True,'order':order,'payment_required':True,'dev_payment_available':payments.dev_mode(),'message':'Stripe is not configured.'}
                    elif p=='/api/checkout/cancel': result=checkout.cancel_unpaid(db,int(d.get('order_id')),m['id'])
                    elif p=='/api/checkout/dev-pay':
                        if not payments.dev_mode(): raise PermissionError('Development payment mode is disabled')
                        order=checkout.order(db,int(d.get('order_id')),m['id']); result=checkout.mark_paid(db,order['id'],'development','dev-'+secrets.token_hex(6))
                    elif p=='/api/checkout/membership':
                        if not m['email_verified']: raise PermissionError('Verify your email before starting a paid membership')
                        if payments.configured(): result=payments.membership_checkout(db,m['id'],str(d.get('tier','')))
                        else: result={'ok':False,'payment_required':True,'dev_payment_available':payments.dev_mode(),'message':'Stripe subscription billing is not configured.'}
                    elif p=='/api/checkout/dev-membership':
                        if not m['email_verified']: raise PermissionError('Verify your email before starting a paid membership')
                        if not payments.dev_mode(): raise PermissionError('Development payment mode is disabled')
                        tier=str(d.get('tier',''))
                        if tier not in ('plus','premium'): raise ValueError('Choose Plus or Premium')
                        result=checkout.subscription(db,m['id'],'development',tier,'active',subscription_id='dev-'+secrets.token_hex(6))
                return self.js(result)
            if not self.auth():return self.js({'error':'Sign in required'},401)
            if p.startswith('/api/launch/'):
                with connect() as db: result=launch.save(db,p.split('/')[-1],d)
                return self.js(result)
            if p.startswith('/api/member-admin/'):
                with connect() as db: result=members.admin_save(db,p.split('/')[-1],d)
                return self.js(result)
            if p=='/api/customer-order/status':
                with connect() as db: result=checkout.update_shipping(db,int(d.get('order_id')),str(d.get('status','')),str(d.get('tracking','')))
                return self.js(result)
            if p.startswith('/api/academy/'):
                with connect() as db: result=academy.save(db,p.split('/')[-1],d)
                return self.js(result)
            if p.startswith('/api/marketing/'):
                with connect() as db: result=marketing.save(db,p.split('/')[-1],d)
                return self.js(result)
            if p.startswith('/api/research/'):
                with connect() as db: result=research.save(db,p.split('/')[-1],d)
                return self.js(result)
            if p.startswith('/api/integrations/'):
                with connect() as db: result=integration.save(db,p.split('/')[-1],d)
                return self.js(result)
            if p.startswith('/api/commerce/'):
                with connect() as db: result=commerce.save(db,p.split('/')[-1],d)
                return self.js(result)
            if p=='/api/logout':return self.send('{"ok":true}',kind='application/json',headers={'Set-Cookie':self.cookie('wellness','',0,'Strict')})
            if p=='/api/products/save':
                a={k:str(d.get(k,'')).strip() for k in PRODUCT_FIELDS}
                if not a['name'] or not a['description'] or a['stage'] not in ['All','Puppy','Adult','Senior'] or a['status'] not in ['draft','published'] or a['affiliate'] not in ['yes','no'] or a['category'] not in ['Play','Enrichment','Comfort','Mobility','Cooperative care','Nutrition']:raise ValueError('Invalid product fields')
                if a['url']:
                    u=urlsplit(a['url'])
                    if u.scheme!='https' or not u.hostname or u.username or u.password:raise ValueError('Use a valid HTTPS merchant URL')
                with connect() as db:
                    if d.get('id'):
                        id=int(d['id']);cur=db.execute('UPDATE products SET '+','.join(k+'=?' for k in PRODUCT_FIELDS)+' WHERE id=?',list(a.values())+[id])
                        if not cur.rowcount:raise ValueError('Product not found')
                    else:id=db.execute('INSERT INTO products ('+','.join(PRODUCT_FIELDS)+') VALUES ('+','.join('?' for _ in PRODUCT_FIELDS)+')',list(a.values())).lastrowid
                return self.js({'id':id})
            if p=='/api/products/delete':
                with connect() as db:db.execute('DELETE FROM products WHERE id=?',(int(d['id']),))
                return self.js({'ok':True})
            if p=='/api/upload':
                raw=base64.b64decode(d['data'],validate=True)
                if len(raw)>6_000_000:raise ValueError('Image must be under 6 MB')
                ext='png' if raw.startswith(b'\x89PNG\r\n\x1a\n') else 'jpg' if raw.startswith(b'\xff\xd8\xff') else 'webp' if raw[:4]==b'RIFF' and raw[8:12]==b'WEBP' else None
                if not ext:raise ValueError('Use PNG, JPEG or WebP')
                name=secrets.token_hex(16)+'.'+ext; MEDIA_DIR.mkdir(parents=True,exist_ok=True); (MEDIA_DIR/name).write_bytes(raw);return self.js({'image':'/media/'+name})
            if p=='/api/save':
                a={k:str(d.get(k,'' )).strip() for k in FIELDS}
                if not a['title'] or not a['body'] or a['status'] not in ['draft','published'] or a['stage'] not in ['All','Puppy','Adult','Senior'] or a['category'] not in CATEGORIES or not valid_image(a['image']) or (a['image'] and not a['alt']):raise ValueError('Complete title, body, category and image alt text')
                with connect() as db:
                    if d.get('id'):
                        cur=db.execute('UPDATE articles SET '+','.join(k+'=?' for k in FIELDS)+', updated=CURRENT_TIMESTAMP WHERE id=?',list(a.values())+[int(d['id'])]); id=int(d['id'])
                        if not cur.rowcount:raise ValueError('Article not found')
                    else:id=db.execute('INSERT INTO articles ('+','.join(FIELDS)+') VALUES ('+','.join('?' for _ in FIELDS)+')',list(a.values())).lastrowid
                return self.js({'id':id})
            if p=='/api/delete':
                with connect() as db:db.execute('DELETE FROM articles WHERE id=?',(int(d['id']),))
                return self.js({'ok':True})
            return self.js({'error':'Not found'},404)
        except PermissionError as e:return self.js({'error':str(e)},403)
        except (ValueError,KeyError,TypeError,sqlite3.IntegrityError) as e:return self.js({'error':str(e)},400)
        except Exception as e:
            print('Server error:',repr(e),flush=True)
            return self.js({'error':'Unexpected server error'},500)
if __name__=='__main__':
    init()
    local=f'http://127.0.0.1:{PORT}'
    print(f'''Canine Wellness Collective v11.1
Website: {local}/
Member account: {local}/account
Checkout: {local}/checkout
Wellness assessment: {local}/assessment
Marketplace: {local}/shop
Article Studio: {local}/admin
Product Studio: {local}/shop-admin
Commerce Command Center: {local}/commerce
Supplier Integration Studio: {local}/integrations
Product Intelligence Studio: {local}/research
Marketing Automation Studio: {local}/marketing
Wellness Academy: {local}/academy
Academy Studio: {local}/academy-admin
Membership Studio: {local}/member-admin
Launch Command Center: {local}/launch
Health check: {local}/healthz
Admin password: {PASSWORD}
Environment: {ENVIRONMENT}
Stripe configured: {payments.configured()}
SMTP configured: {security.status()['smtp_configured']}''',flush=True)
    ThreadingHTTPServer((HOST,PORT),Handler).serve_forever()

