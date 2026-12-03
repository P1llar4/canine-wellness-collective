import sqlite3, hashlib, hmac, secrets, re
from datetime import datetime, timedelta, timezone

TIERS=('free','plus','premium')
TIER_RANK={'free':0,'plus':1,'premium':2}
STATUSES=('active','paused')
EMAIL_RE=re.compile(r'^[^\s@]+@[^\s@]+\.[^\s@]+$')

RESOURCE_SEED=[
    ('Puppy Nipping Quick Reference','A one-page practice guide for structured play, redirection and recovery.','free','published',
     '# Puppy Nipping Quick Reference\n\n## Before play\n- Choose a long toy that keeps teeth away from hands.\n- Keep sessions short.\n- Watch for fatigue and escalating arousal.\n\n## During play\n- Reward appropriate toy contact.\n- Pause briefly when teeth contact skin.\n- Restart when the puppy is calmer.\n\n## After play\n- Offer a calm sniffing or chewing activity.\n- Provide rest when the puppy is overtired.\n\nEducational information only; seek veterinary or qualified behavior support for sudden or escalating behavior changes.'),
    ('Cooperative Care Practice Planner','A seven-day planner for start-button behaviors and voluntary handling practice.','plus','published',
     '# Cooperative Care Practice Planner\n\nUse one short session per day. Stop before the dog becomes overwhelmed.\n\n| Day | Start behavior | Care task | Duration | What the dog communicated | Next adjustment |\n|---|---|---|---|---|---|\n| 1 | | | | | |\n| 2 | | | | | |\n| 3 | | | | | |\n| 4 | | | | | |\n| 5 | | | | | |\n| 6 | | | | | |\n| 7 | | | | | |\n\nThis planner is educational and does not replace individualized veterinary or behavior care.'),
    ('Senior Dog Home Comfort Audit','Room-by-room checklist for traction, access, rest and environmental comfort.','premium','published',
     '# Senior Dog Home Comfort Audit\n\n## Floors\n- Are high-traffic surfaces non-slip?\n- Are rug edges secured?\n\n## Rest\n- Is there a supportive, low-entry resting area?\n- Can the dog change positions comfortably?\n\n## Access\n- Are food, water and outdoor routes easy to reach?\n- Are steps or jumps avoidable where needed?\n\n## Observation\nRecord changes in mobility, sleep, appetite, elimination, interaction and willingness to move. Discuss meaningful changes with a veterinarian.')
]

def init(db):
    db.execute('PRAGMA foreign_keys=ON')
    db.executescript('''
    CREATE TABLE IF NOT EXISTS member_accounts(
      id INTEGER PRIMARY KEY,
      email TEXT NOT NULL UNIQUE COLLATE NOCASE,
      name TEXT NOT NULL,
      password_hash TEXT NOT NULL,
      salt TEXT NOT NULL,
      tier TEXT NOT NULL DEFAULT 'free',
      status TEXT NOT NULL DEFAULT 'active',
      created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS member_sessions(
      token_hash TEXT PRIMARY KEY,
      member INTEGER NOT NULL REFERENCES member_accounts(id) ON DELETE CASCADE,
      expires TEXT NOT NULL,
      created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS dog_profiles(
      id INTEGER PRIMARY KEY,
      member INTEGER NOT NULL REFERENCES member_accounts(id) ON DELETE CASCADE,
      name TEXT NOT NULL,
      stage TEXT NOT NULL,
      breed TEXT NOT NULL DEFAULT '',
      notes TEXT NOT NULL DEFAULT '',
      created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS member_progress(
      member INTEGER NOT NULL REFERENCES member_accounts(id) ON DELETE CASCADE,
      course INTEGER NOT NULL,
      lesson INTEGER NOT NULL,
      completed INTEGER NOT NULL DEFAULT 0,
      score INTEGER,
      passed INTEGER NOT NULL DEFAULT 0,
      updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      PRIMARY KEY(member,lesson)
    );
    CREATE TABLE IF NOT EXISTS member_purchases(
      id INTEGER PRIMARY KEY,
      member INTEGER NOT NULL REFERENCES member_accounts(id) ON DELETE CASCADE,
      source TEXT NOT NULL,
      external_order_id TEXT NOT NULL DEFAULT '',
      item TEXT NOT NULL,
      amount_cents INTEGER NOT NULL DEFAULT 0,
      status TEXT NOT NULL,
      created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS premium_resources(
      id INTEGER PRIMARY KEY,
      title TEXT NOT NULL,
      description TEXT NOT NULL,
      min_tier TEXT NOT NULL,
      status TEXT NOT NULL,
      body TEXT NOT NULL,
      updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    ''')
    db.execute('CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY)')
    if not db.execute("SELECT 1 FROM settings WHERE key='members_v10_resources'").fetchone():
        db.executemany('INSERT INTO premium_resources(title,description,min_tier,status,body) VALUES(?,?,?,?,?)',RESOURCE_SEED)
        db.execute("INSERT INTO settings(key) VALUES('members_v10_resources')")

def _hash_password(password,salt_hex):
    return hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt_hex),310_000).hex()

def _validate_password(password):
    if not isinstance(password,str) or len(password)<10 or len(password)>200:
        raise ValueError('Password must be 10 to 200 characters')

def _clean_email(email):
    email=str(email or '').strip().lower()
    if len(email)>254 or not EMAIL_RE.fullmatch(email): raise ValueError('Enter a valid email address')
    return email

def _name(value,label='Name'):
    value=str(value or '').strip()
    if not value or len(value)>120: raise ValueError(f'{label} is required and must be under 120 characters')
    return value

def register(db,data):
    email=_clean_email(data.get('email')); name=_name(data.get('name')); password=str(data.get('password') or '')
    _validate_password(password)
    salt=secrets.token_hex(16); ph=_hash_password(password,salt)
    try:
        mid=db.execute('INSERT INTO member_accounts(email,name,password_hash,salt,tier,status,email_verified) VALUES(?,?,?,?,?,?,?)',(email,name,ph,salt,'free','active',0)).lastrowid
    except sqlite3.IntegrityError:
        raise ValueError('An account with that email already exists')
    token=_new_session(db,mid)
    return {'ok':True,'token':token,'member':public_member(db,mid)}

def login(db,data):
    email=_clean_email(data.get('email')); password=str(data.get('password') or '')
    row=db.execute('SELECT * FROM member_accounts WHERE email=?',(email,)).fetchone()
    # Perform a comparable hash even for missing accounts.
    salt=row['salt'] if row else '00'*16
    candidate=_hash_password(password,salt)
    expected=row['password_hash'] if row else '00'*32
    if not row or not hmac.compare_digest(candidate,expected): raise ValueError('Incorrect email or password')
    if row['status']!='active': raise ValueError('This account is not active')
    token=_new_session(db,row['id'])
    return {'ok':True,'token':token,'member':public_member(db,row['id'])}

def _new_session(db,member):
    raw=secrets.token_urlsafe(32); digest=hashlib.sha256(raw.encode()).hexdigest()
    expires=(datetime.now(timezone.utc)+timedelta(days=30)).isoformat()
    db.execute('DELETE FROM member_sessions WHERE expires < ?',(datetime.now(timezone.utc).isoformat(),))
    db.execute('INSERT INTO member_sessions(token_hash,member,expires) VALUES(?,?,?)',(digest,member,expires))
    return raw

def logout(db,raw):
    if raw: db.execute('DELETE FROM member_sessions WHERE token_hash=?',(hashlib.sha256(raw.encode()).hexdigest(),))

def session_token(cookie_header):
    for part in (cookie_header or '').split(';'):
        k,sep,v=part.strip().partition('=')
        if sep and k=='cwc_member': return v
    return ''

def session_member(db,cookie_header):
    raw=session_token(cookie_header)
    if not raw:return None
    digest=hashlib.sha256(raw.encode()).hexdigest(); now=datetime.now(timezone.utc).isoformat()
    row=db.execute('''SELECT a.* FROM member_sessions s JOIN member_accounts a ON a.id=s.member
                      WHERE s.token_hash=? AND s.expires>? AND a.status='active' ''',(digest,now)).fetchone()
    return row

def public_member(db,member_id):
    r=db.execute('SELECT id,email,name,tier,status,created,email_verified,email_verified_at FROM member_accounts WHERE id=?',(member_id,)).fetchone()
    return dict(r) if r else None

def _completion(db,member_id):
    courses=[]
    for c in db.execute("SELECT * FROM academy_courses WHERE status='published' ORDER BY id"):
        lessons=db.execute("SELECT id FROM academy_lessons WHERE course=? AND status='published' ORDER BY position",(c['id'],)).fetchall()
        total=len(lessons)
        done=0
        for l in lessons:
            has_q=db.execute('SELECT 1 FROM academy_questions WHERE lesson=? LIMIT 1',(l['id'],)).fetchone() is not None
            p=db.execute('SELECT * FROM member_progress WHERE member=? AND lesson=?',(member_id,l['id'])).fetchone()
            if p and p['completed'] and (not has_q or p['passed']): done+=1
        pct=round(done/total*100) if total else 0
        courses.append({'id':c['id'],'title':c['title'],'slug':c['slug'],'lessons':total,'completed_lessons':done,'percent':pct,'complete':pct==100})
    return courses

def progress_rows(db,member_id):
    return [dict(r) for r in db.execute('SELECT course,lesson,completed,score,passed,updated FROM member_progress WHERE member=? ORDER BY course,lesson',(member_id,))]

def dashboard(db,member_id):
    member=public_member(db,member_id)
    dogs=[dict(r) for r in db.execute('SELECT * FROM dog_profiles WHERE member=? ORDER BY id',(member_id,))]
    purchases=[dict(r) for r in db.execute('SELECT * FROM member_purchases WHERE member=? ORDER BY id DESC',(member_id,))]
    resources=[]
    rank=TIER_RANK.get(member['tier'],0)
    for r in db.execute("SELECT id,title,description,min_tier,status,updated FROM premium_resources WHERE status='published' ORDER BY id"):
        d=dict(r); d['unlocked']=rank>=TIER_RANK.get(d['min_tier'],99); resources.append(d)
    return {'member':member,'dogs':dogs,'courses':_completion(db,member_id),'progress':progress_rows(db,member_id),'purchases':purchases,'resources':resources}

def save_dog(db,member_id,data):
    name=_name(data.get('name'),'Dog name'); stage=str(data.get('stage') or '').strip(); breed=str(data.get('breed') or '').strip()[:120]; notes=str(data.get('notes') or '').strip()[:2000]
    if stage not in ('Puppy','Adult','Senior'): raise ValueError('Choose Puppy, Adult or Senior')
    if data.get('id'):
        did=int(data['id']); cur=db.execute('UPDATE dog_profiles SET name=?,stage=?,breed=?,notes=? WHERE id=? AND member=?',(name,stage,breed,notes,did,member_id))
        if not cur.rowcount: raise ValueError('Dog profile not found')
    else: did=db.execute('INSERT INTO dog_profiles(member,name,stage,breed,notes) VALUES(?,?,?,?,?)',(member_id,name,stage,breed,notes)).lastrowid
    return {'ok':True,'id':did}

def delete_dog(db,member_id,data):
    db.execute('DELETE FROM dog_profiles WHERE id=? AND member=?',(int(data['id']),member_id)); return {'ok':True}

def save_progress(db,member_id,data):
    course=int(data.get('course')); lesson=int(data.get('lesson'))
    row=db.execute("SELECT l.id,l.course FROM academy_lessons l JOIN academy_courses c ON c.id=l.course WHERE l.id=? AND l.course=? AND l.status='published' AND c.status='published'",(lesson,course)).fetchone()
    if not row: raise ValueError('Published lesson not found')
    completed=1 if data.get('completed') else 0
    score=data.get('score'); passed=1 if data.get('passed') else 0
    if score is not None:
        score=int(score)
        if score<0 or score>100: raise ValueError('Score must be 0 to 100')
    db.execute('''INSERT INTO member_progress(member,course,lesson,completed,score,passed,updated)
                  VALUES(?,?,?,?,?,?,CURRENT_TIMESTAMP)
                  ON CONFLICT(member,lesson) DO UPDATE SET course=excluded.course,completed=excluded.completed,
                  score=COALESCE(excluded.score,member_progress.score),passed=CASE WHEN excluded.score IS NULL THEN member_progress.passed ELSE excluded.passed END,updated=CURRENT_TIMESTAMP''',
               (member_id,course,lesson,completed,score,passed))
    return {'ok':True}

def resource_download(db,member_id,resource_id):
    member=public_member(db,member_id)
    r=db.execute("SELECT * FROM premium_resources WHERE id=? AND status='published'",(resource_id,)).fetchone()
    if not r: raise ValueError('Resource not found')
    if TIER_RANK.get(member['tier'],0)<TIER_RANK.get(r['min_tier'],99): raise PermissionError('Membership upgrade required')
    filename=re.sub(r'[^a-z0-9]+','-',r['title'].lower()).strip('-')+'.md'
    return r['body'],filename

def admin_data(db):
    members=[]
    for r in db.execute('SELECT id,email,name,tier,status,created FROM member_accounts ORDER BY id DESC'):
        d=dict(r); d['dogs']=db.execute('SELECT COUNT(*) n FROM dog_profiles WHERE member=?',(r['id'],)).fetchone()['n']; d['purchases']=db.execute('SELECT COUNT(*) n FROM member_purchases WHERE member=?',(r['id'],)).fetchone()['n']; members.append(d)
    resources=[dict(r) for r in db.execute('SELECT * FROM premium_resources ORDER BY id DESC')]
    purchases=[dict(r) for r in db.execute('''SELECT p.*,a.email,a.name member_name FROM member_purchases p JOIN member_accounts a ON a.id=p.member ORDER BY p.id DESC''')]
    return {'members':members,'resources':resources,'purchases':purchases}

def admin_save(db,action,data):
    if action=='member':
        mid=int(data['id']); tier=str(data.get('tier')); status=str(data.get('status'))
        if tier not in TIERS or status not in STATUSES: raise ValueError('Invalid membership fields')
        if not db.execute('UPDATE member_accounts SET tier=?,status=? WHERE id=?',(tier,status,mid)).rowcount: raise ValueError('Member not found')
        if status!='active': db.execute('DELETE FROM member_sessions WHERE member=?',(mid,))
        return {'ok':True}
    if action=='purchase':
        mid=int(data['member']);
        if not db.execute('SELECT 1 FROM member_accounts WHERE id=?',(mid,)).fetchone(): raise ValueError('Member not found')
        source=_name(data.get('source'),'Source'); item=_name(data.get('item'),'Item'); external=str(data.get('external_order_id') or '').strip()[:160]; status=_name(data.get('status'),'Status')[:40]
        amount=int(data.get('amount_cents') or 0)
        if amount<0: raise ValueError('Amount cannot be negative')
        pid=db.execute('INSERT INTO member_purchases(member,source,external_order_id,item,amount_cents,status) VALUES(?,?,?,?,?,?)',(mid,source,external,item,amount,status)).lastrowid
        return {'ok':True,'id':pid}
    if action=='resource':
        title=_name(data.get('title'),'Title'); desc=_name(data.get('description'),'Description'); tier=str(data.get('min_tier')); status=str(data.get('status')); body=_name(data.get('body'),'Body')
        if tier not in TIERS or status not in ('draft','published'): raise ValueError('Invalid resource fields')
        vals=(title,desc,tier,status,body)
        if data.get('id'):
            rid=int(data['id']); cur=db.execute('UPDATE premium_resources SET title=?,description=?,min_tier=?,status=?,body=?,updated=CURRENT_TIMESTAMP WHERE id=?',(*vals,rid))
            if not cur.rowcount: raise ValueError('Resource not found')
        else: rid=db.execute('INSERT INTO premium_resources(title,description,min_tier,status,body) VALUES(?,?,?,?,?)',vals).lastrowid
        return {'ok':True,'id':rid}
    if action=='delete_resource':
        db.execute('DELETE FROM premium_resources WHERE id=?',(int(data['id']),)); return {'ok':True}
    if action=='delete_purchase':
        db.execute('DELETE FROM member_purchases WHERE id=?',(int(data['id']),)); return {'ok':True}
    raise ValueError('Unknown member administration action')
