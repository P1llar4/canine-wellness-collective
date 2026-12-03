import os, re, ssl, smtplib, secrets, hashlib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

TOKEN_KINDS=('verify','reset')


def init(db):
    cols={r['name'] for r in db.execute('PRAGMA table_info(member_accounts)')}
    if 'email_verified' not in cols:
        db.execute('ALTER TABLE member_accounts ADD COLUMN email_verified INTEGER NOT NULL DEFAULT 1')
    if 'email_verified_at' not in cols:
        db.execute("ALTER TABLE member_accounts ADD COLUMN email_verified_at TEXT NOT NULL DEFAULT ''")
    db.execute('''CREATE TABLE IF NOT EXISTS account_tokens(
        token_hash TEXT PRIMARY KEY,
        member INTEGER NOT NULL REFERENCES member_accounts(id) ON DELETE CASCADE,
        kind TEXT NOT NULL,
        expires TEXT NOT NULL,
        used INTEGER NOT NULL DEFAULT 0,
        created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )''')


def _now(): return datetime.now(timezone.utc)
def _hash(raw): return hashlib.sha256(raw.encode()).hexdigest()

def _public_base():
    return os.environ.get('PUBLIC_BASE_URL','http://127.0.0.1:8000').rstrip('/')


def _smtp_configured():
    return bool(os.environ.get('SMTP_HOST') and os.environ.get('SMTP_FROM'))


def _send_email(to, subject, text):
    if not _smtp_configured(): return False
    host=os.environ['SMTP_HOST']; port=int(os.environ.get('SMTP_PORT','587'))
    user=os.environ.get('SMTP_USER',''); password=os.environ.get('SMTP_PASSWORD','')
    use_tls=os.environ.get('SMTP_USE_TLS','1')!='0'
    msg=EmailMessage(); msg['From']=os.environ['SMTP_FROM']; msg['To']=to; msg['Subject']=subject; msg.set_content(text)
    with smtplib.SMTP(host,port,timeout=20) as smtp:
        if use_tls: smtp.starttls(context=ssl.create_default_context())
        if user: smtp.login(user,password)
        smtp.send_message(msg)
    return True


def issue_token(db, member_id, kind, minutes):
    if kind not in TOKEN_KINDS: raise ValueError('Invalid token type')
    db.execute('DELETE FROM account_tokens WHERE member=? AND kind=?',(member_id,kind))
    raw=secrets.token_urlsafe(36); expires=(_now()+timedelta(minutes=minutes)).isoformat()
    db.execute('INSERT INTO account_tokens(token_hash,member,kind,expires) VALUES(?,?,?,?)',(_hash(raw),member_id,kind,expires))
    return raw


def request_verification(db, member):
    if member['email_verified']: return {'ok':True,'already_verified':True}
    raw=issue_token(db,member['id'],'verify',24*60)
    url=f'{_public_base()}/verify?token={raw}'
    sent=_send_email(member['email'],'Verify your Canine Wellness Collective account',f'Open this link to verify your email address:\n\n{url}\n\nThis link expires in 24 hours.')
    result={'ok':True,'sent':sent}
    if not sent and os.environ.get('ENVIRONMENT','development').lower()!='production':
        result['dev_url']=url
        print('DEV verification link:',url,flush=True)
    return result


def verify_email(db, raw):
    row=_token_row(db,raw,'verify')
    db.execute("UPDATE member_accounts SET email_verified=1,email_verified_at=CURRENT_TIMESTAMP WHERE id=?",(row['member'],))
    db.execute('UPDATE account_tokens SET used=1 WHERE token_hash=?',(_hash(raw),))
    return True


def request_reset(db, email):
    email=str(email or '').strip().lower()
    row=db.execute('SELECT id,email,name FROM member_accounts WHERE email=?',(email,)).fetchone()
    result={'ok':True,'message':'If that account exists, password reset instructions have been prepared.'}
    if not row: return result
    raw=issue_token(db,row['id'],'reset',60)
    url=f'{_public_base()}/reset?token={raw}'
    sent=_send_email(row['email'],'Reset your Canine Wellness Collective password',f'Open this link to choose a new password:\n\n{url}\n\nThis link expires in 60 minutes.')
    if not sent and os.environ.get('ENVIRONMENT','development').lower()!='production':
        result['dev_url']=url
        print('DEV password reset link:',url,flush=True)
    return result


def reset_password(db, raw, new_password):
    row=_token_row(db,raw,'reset')
    if not isinstance(new_password,str) or len(new_password)<10 or len(new_password)>200:
        raise ValueError('Password must be 10 to 200 characters')
    salt=secrets.token_hex(16)
    ph=hashlib.pbkdf2_hmac('sha256',new_password.encode(),bytes.fromhex(salt),310_000).hex()
    db.execute('UPDATE member_accounts SET password_hash=?,salt=? WHERE id=?',(ph,salt,row['member']))
    db.execute('UPDATE account_tokens SET used=1 WHERE token_hash=?',(_hash(raw),))
    db.execute('DELETE FROM member_sessions WHERE member=?',(row['member'],))
    return {'ok':True}


def _token_row(db, raw, kind):
    if not raw or len(raw)>500: raise ValueError('Invalid or expired link')
    row=db.execute('SELECT * FROM account_tokens WHERE token_hash=? AND kind=? AND used=0',(_hash(raw),kind)).fetchone()
    if not row or row['expires']<=_now().isoformat(): raise ValueError('Invalid or expired link')
    return row


def status():
    return {'smtp_configured':_smtp_configured(),'public_base_url':_public_base()}
