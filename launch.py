import os
from urllib.parse import urlsplit
import payments, security

TASKS = [
('brand_name','Brand & domain','Finalize brand name','Lock the public business/brand name before launch.','manual',4,1),
('domain_choice','Brand & domain','Choose production domain','Record the final domain you intend to use.','manual',3,1),
('public_url','Brand & domain','Connect HTTPS production domain','PUBLIC_BASE_URL must be a non-local HTTPS address.','auto',5,1),
('production_env','Deployment & security','Run in production mode','ENVIRONMENT must be production before public launch.','auto',5,1),
('admin_password','Deployment & security','Set permanent administrator password','WELLNESS_PASSWORD must be set explicitly.','auto',4,1),
('persistent_storage','Deployment & security','Configure persistent database and media storage','Set WELLNESS_DB_PATH and WELLNESS_MEDIA_DIR for durable hosting storage.','auto',4,1),
('backup_drill','Deployment & security','Complete backup and restore drill','Verify the database and media folder can be restored.','manual',3,0),
('stripe_checkout','Payments','Connect Stripe checkout','Configure the Stripe secret key for real card checkout.','auto',5,1),
('stripe_billing','Payments','Configure Stripe subscriptions and webhook','Webhook secret plus Plus and Premium price IDs must be configured.','auto',4,1),
('test_purchase','Payments','Complete end-to-end test purchase','Test checkout, payment, order creation and inventory reservation.','manual',5,1),
('refund_test','Payments','Document and test refund workflow','Confirm how refunds, cancellations and inventory restoration will be handled.','manual',3,1),
('smtp','Email & support','Connect transactional email','SMTP must be configured for verification and password reset delivery.','auto',5,1),
('support_email','Email & support','Set customer support email','Publish an inbox customers can use for order and account help.','manual',3,1),
('email_test','Email & support','Test verification and reset emails','Confirm delivery, links and sender identity in production.','manual',3,1),
('approved_supplier','Commerce','Approve at least one legitimate supplier','At least one supplier should be reviewed and approved before dropshipping.','auto',4,0),
('launch_skus','Commerce','Prepare at least 10 website launch SKUs','Website catalog should contain at least ten sellable SKUs.','auto',4,0),
('margin_validation','Commerce','Validate product contribution margins','Verify supplier cost, shipping, platform fees, returns reserve and advertising assumptions.','manual',5,1),
('fulfillment_test','Commerce','Complete fulfillment test','Run one order through supplier routing, tracking and delivery status.','manual',4,1),
('amazon_affiliate','Affiliates','Configure Amazon Associates','Record approval and add compliant affiliate links/disclosure where used.','manual',2,0),
('ebay_affiliate','Affiliates','Configure eBay Partner Network','Record approval and add compliant affiliate links/disclosure where used.','manual',2,0),
('articles','Content','Publish at least 5 cornerstone articles','Build enough useful content for visitors and search engines before launch.','auto',3,0),
('academy_course','Content','Publish at least 1 complete Academy course','At least one course should be publicly usable end to end.','auto',3,0),
('lead_magnet','Content','Publish at least 1 lead magnet','Create one useful free resource tied to an email funnel.','auto',2,0),
('privacy','Legal','Publish Privacy Policy','Include data collection, account, payment, analytics and email practices.','manual',5,1),
('terms','Legal','Publish Terms of Use','Define website, membership, account and educational-use terms.','manual',5,1),
('returns','Legal','Publish shipping, returns and refund policy','State fulfillment times, returns, refunds and exceptions clearly.','manual',5,1),
('affiliate_disclosure','Legal','Publish affiliate disclosure','Disclose compensated links and material relationships.','manual',4,1),
('medical_disclaimer','Legal','Publish educational/veterinary disclaimer','Clarify that educational content is not individualized veterinary advice.','manual',3,1),
('analytics','Analytics & SEO','Connect web analytics','Set ANALYTICS_ID after the production analytics property is configured.','auto',3,0),
('search_console','Analytics & SEO','Verify search-engine webmaster account','Verify the production domain and submit it for indexing.','manual',2,0),
('seo_review','Analytics & SEO','Complete launch SEO review','Check titles, descriptions, canonical URLs, headings, image alt text and internal links.','manual',3,0),
('sitemap','Analytics & SEO','Publish sitemap and robots rules','Make production crawl/index behavior explicit.','manual',2,0),
]
VALID_STATUSES=('not_started','in_progress','ready','blocked')

def init(db):
    db.executescript('''CREATE TABLE IF NOT EXISTS launch_tasks(task_key TEXT PRIMARY KEY,category TEXT NOT NULL,label TEXT NOT NULL,description TEXT NOT NULL,mode TEXT NOT NULL,weight INTEGER NOT NULL,critical INTEGER NOT NULL,status TEXT NOT NULL DEFAULT 'not_started',notes TEXT NOT NULL DEFAULT '',url TEXT NOT NULL DEFAULT '');CREATE TABLE IF NOT EXISTS launch_config(key TEXT PRIMARY KEY,value TEXT NOT NULL DEFAULT '');''')
    for row in TASKS:
        db.execute('''INSERT INTO launch_tasks(task_key,category,label,description,mode,weight,critical) VALUES(?,?,?,?,?,?,?) ON CONFLICT(task_key) DO UPDATE SET category=excluded.category,label=excluded.label,description=excluded.description,mode=excluded.mode,weight=excluded.weight,critical=excluded.critical''',row)
    for key in ('target_date','brand_name','domain','support_email','launch_owner','notes'):
        db.execute('INSERT OR IGNORE INTO launch_config(key,value) VALUES(?,?)',(key,''))

def _auto(db,key):
    if key=='public_url':
        raw=os.environ.get('PUBLIC_BASE_URL','http://127.0.0.1:8000'); u=urlsplit(raw); ok=u.scheme=='https' and bool(u.hostname) and u.hostname not in ('localhost','127.0.0.1','0.0.0.0'); return ('ready' if ok else 'not_started',raw)
    if key=='production_env':
        v=os.environ.get('ENVIRONMENT','development').lower(); return ('ready' if v=='production' else 'in_progress',v)
    if key=='admin_password':
        ok=bool(os.environ.get('WELLNESS_PASSWORD')); return ('ready' if ok else 'not_started','Explicit password configured' if ok else 'Using generated development password')
    if key=='persistent_storage':
        a=os.environ.get('WELLNESS_DB_PATH',''); b=os.environ.get('WELLNESS_MEDIA_DIR',''); ok=bool(a and b); return ('ready' if ok else 'not_started',f'DB: {a or "default local"} · Media: {b or "default local"}')
    if key=='stripe_checkout':
        st=payments.status(); return ('ready' if st['stripe_configured'] else 'not_started','Stripe secret key configured' if st['stripe_configured'] else 'Stripe not configured')
    if key=='stripe_billing':
        st=payments.status(); vals=(st['stripe_webhook_configured'],st['plus_subscription_configured'],st['premium_subscription_configured']); ok=all(vals); return ('ready' if ok else ('in_progress' if any(vals) else 'not_started'),f'webhook={vals[0]} · plus={vals[1]} · premium={vals[2]}')
    if key=='smtp':
        st=security.status(); return ('ready' if st['smtp_configured'] else 'not_started','SMTP configured' if st['smtp_configured'] else 'SMTP not configured')
    if key=='approved_supplier':
        n=db.execute('SELECT COUNT(*) n FROM suppliers WHERE approved=1').fetchone()['n']; return ('ready' if n else 'not_started',f'{n} approved supplier(s)')
    if key=='launch_skus':
        n=db.execute("SELECT COUNT(*) n FROM sku WHERE channel='Website' AND kind!='Affiliate' AND price>0").fetchone()['n']; return ('ready' if n>=10 else ('in_progress' if n else 'not_started'),f'{n}/10 sellable website SKUs')
    if key=='articles':
        n=db.execute("SELECT COUNT(*) n FROM articles WHERE status='published'").fetchone()['n']; return ('ready' if n>=5 else ('in_progress' if n else 'not_started'),f'{n}/5 published articles')
    if key=='academy_course':
        n=db.execute("SELECT COUNT(*) n FROM academy_courses WHERE status='published'").fetchone()['n']; return ('ready' if n>=1 else 'not_started',f'{n}/1 published course(s)')
    if key=='lead_magnet':
        n=db.execute("SELECT COUNT(*) n FROM lead_magnets WHERE status='Active'").fetchone()['n']; return ('ready' if n>=1 else 'not_started',f'{n}/1 active lead magnet(s)')
    if key=='analytics':
        aid=os.environ.get('ANALYTICS_ID','').strip(); return ('ready' if aid else 'not_started',aid or 'ANALYTICS_ID not set')
    return ('not_started','')

def data(db):
    config={r['key']:r['value'] for r in db.execute('SELECT * FROM launch_config')}; tasks=[]; total=0; earned=0
    pts={'ready':1,'in_progress':.5,'not_started':0,'blocked':0}
    for row in db.execute('SELECT * FROM launch_tasks ORDER BY rowid'):
        d=dict(row)
        if d['mode']=='auto': d['status'],d['check_detail']=_auto(db,d['task_key'])
        else: d['check_detail']='Manual verification'
        total+=d['weight']; earned+=d['weight']*pts[d['status']]; tasks.append(d)
    score=round(100*earned/total) if total else 0; critical=[t for t in tasks if t['critical'] and t['status']!='ready']
    gate='Public launch ready' if score>=90 and not critical else 'Soft-launch candidate' if score>=75 and len(critical)<=2 else 'Internal testing' if score>=45 else 'Foundation incomplete'
    cats=[]
    for category in dict.fromkeys(t['category'] for t in tasks):
        g=[t for t in tasks if t['category']==category]; w=sum(t['weight'] for t in g); e=sum(t['weight']*pts[t['status']] for t in g); cats.append({'name':category,'score':round(100*e/w) if w else 0,'ready':sum(t['status']=='ready' for t in g),'total':len(g)})
    metrics={'members':db.execute("SELECT COUNT(*) n FROM member_accounts WHERE status='active'").fetchone()['n'],'published_articles':db.execute("SELECT COUNT(*) n FROM articles WHERE status='published'").fetchone()['n'],'website_skus':db.execute("SELECT COUNT(*) n FROM sku WHERE channel='Website' AND kind!='Affiliate' AND price>0").fetchone()['n'],'approved_suppliers':db.execute('SELECT COUNT(*) n FROM suppliers WHERE approved=1').fetchone()['n'],'published_courses':db.execute("SELECT COUNT(*) n FROM academy_courses WHERE status='published'").fetchone()['n'],'campaigns':db.execute('SELECT COUNT(*) n FROM campaigns').fetchone()['n'],'orders':db.execute('SELECT COUNT(*) n FROM customer_orders').fetchone()['n']}
    return {'score':score,'gate':gate,'critical_remaining':len(critical),'critical':critical[:8],'categories':cats,'tasks':tasks,'config':config,'metrics':metrics,'payments':payments.status(),'security':security.status()}

def save(db,action,d):
    if action=='task':
        key=str(d.get('task_key','')).strip(); row=db.execute('SELECT mode FROM launch_tasks WHERE task_key=?',(key,)).fetchone()
        if not row: raise ValueError('Launch task not found')
        status=str(d.get('status','')).strip()
        if status not in VALID_STATUSES: raise ValueError('Invalid launch status')
        notes=str(d.get('notes','')).strip()[:4000]; url=str(d.get('url','')).strip()[:1000]
        if url:
            u=urlsplit(url)
            if u.scheme not in ('http','https') or not u.hostname: raise ValueError('Use a valid URL')
        if row['mode']=='auto': db.execute('UPDATE launch_tasks SET notes=?,url=? WHERE task_key=?',(notes,url,key))
        else: db.execute('UPDATE launch_tasks SET status=?,notes=?,url=? WHERE task_key=?',(status,notes,url,key))
        return {'ok':True}
    if action=='config':
        for key in ('target_date','brand_name','domain','support_email','launch_owner','notes'):
            if key in d:
                value=str(d.get(key,'')).strip()[:4000]; db.execute('INSERT INTO launch_config(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(key,value))
        return {'ok':True}
    raise ValueError('Unknown launch action')
