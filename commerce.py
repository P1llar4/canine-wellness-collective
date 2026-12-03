import json, sqlite3, re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from urllib.parse import urlsplit

def init(db):
    db.executescript('''CREATE TABLE IF NOT EXISTS suppliers(id INTEGER PRIMARY KEY,name TEXT NOT NULL, url TEXT NOT NULL, approved INTEGER NOT NULL, notes TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sku(sku TEXT PRIMARY KEY,name TEXT NOT NULL,channel TEXT NOT NULL,kind TEXT NOT NULL,supplier INTEGER,price INTEGER NOT NULL,cost INTEGER NOT NULL,shipping INTEGER NOT NULL,fee_bp INTEGER NOT NULL,ads INTEGER NOT NULL,reserve_bp INTEGER NOT NULL,stock INTEGER NOT NULL,listing TEXT NOT NULL, FOREIGN KEY(supplier) REFERENCES suppliers(id));
CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY,channel TEXT NOT NULL,reference TEXT NOT NULL,sku TEXT NOT NULL,quantity INTEGER NOT NULL,price INTEGER NOT NULL,status TEXT NOT NULL,tracking TEXT NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP,UNIQUE(channel,reference),FOREIGN KEY(sku) REFERENCES sku(sku));''')
CHANNELS=['Website','Amazon','eBay','Other']
KINDS=['Dropship','Wholesale','Digital','Affiliate']
STATUSES=['Pending','Processing','Shipped','Delivered','Cancelled','Refunded']
def string(d,k,required=True):
    s=str(d.get(k,'')).strip()
    if (required and not s) or len(s)>1000: raise ValueError('Invalid '+k)
    return s
def number(d,k,scale=1,maxval=100000000):
    try:
        n=Decimal(str(d.get(k,0)))*scale
        if not n.is_finite() or n<0 or n>maxval or n!=n.to_integral_value(): raise ValueError('Invalid '+k)
        return int(n)
    except InvalidOperation: raise ValueError('Invalid '+k)
def url(d,k):
    s=string(d,k,False); u=urlsplit(s)
    if s and (u.scheme!='https' or not u.hostname or u.username or u.password): raise ValueError('Use HTTPS URLs')
    return s
def list_data(db):
    return {t:[dict(r) for r in db.execute('SELECT * FROM '+t)] for t in ['suppliers','sku','orders']}
def save(db,p,d):
    db.execute('PRAGMA foreign_keys=ON')
    if p=='supplier':
        values=(string(d,'name'),url(d,'url'),number(d,'approved',maxval=1),string(d,'notes',False))
        if d.get('id'):
            if not db.execute('UPDATE suppliers SET name=?,url=?,approved=?,notes=? WHERE id=?',(*values,int(d['id']))).rowcount: raise ValueError('Supplier not found')
        else: db.execute('INSERT INTO suppliers(name,url,approved,notes) VALUES(?,?,?,?)',values)
    elif p=='sku':
        sku=string(d,'sku'); channel=string(d,'channel'); kind=string(d,'kind'); supplier=int(d['supplier']) if d.get('supplier') else None
        if not re.fullmatch(r'[A-Za-z0-9._-]{1,64}',sku) or channel not in CHANNELS or kind not in KINDS: raise ValueError('Invalid SKU, channel or type')
        if supplier and not db.execute('SELECT 1 FROM suppliers WHERE id=?',(supplier,)).fetchone(): raise ValueError('Unknown supplier')
        vals=(sku,string(d,'name'),channel,kind,supplier,number(d,'price',100),number(d,'cost',100),number(d,'shipping',100),number(d,'fee',100,10000),number(d,'ads',100),number(d,'reserve',100,10000),number(d,'stock'),url(d,'listing'))
        db.execute('INSERT INTO sku VALUES('+','.join('?'*len(vals))+') ON CONFLICT(sku) DO UPDATE SET '+','.join(k+'=excluded.'+k for k in ['name','channel','kind','supplier','price','cost','shipping','fee_bp','ads','reserve_bp','stock','listing']),vals)
    elif p=='order':
        db.execute('BEGIN IMMEDIATE'); sku=string(d,'sku'); row=db.execute('SELECT * FROM sku WHERE sku=?',(sku,)).fetchone(); qty=number(d,'quantity')
        if not row or not qty or row['kind']=='Affiliate': raise ValueError('Select a sellable SKU and positive quantity')
        if row['kind']=='Dropship' and not db.execute('SELECT 1 FROM suppliers WHERE id=? AND approved=1',(row['supplier'],)).fetchone(): raise ValueError('Approve a wholesale supplier before logging dropship orders')
        if row['kind']!='Digital' and row['stock']<qty: raise ValueError('Insufficient recorded stock')
        db.execute('INSERT INTO orders(channel,reference,sku,quantity,price,status,tracking) VALUES(?,?,?,?,?,?,?)',(row['channel'],string(d,'reference'),sku,qty,row['price'],'Pending',''))
        if row['kind']!='Digital': db.execute('UPDATE sku SET stock=stock-? WHERE sku=?',(qty,sku))
    elif p=='status':
        status=string(d,'status'); id=int(d['id']); tracking=string(d,'tracking',False)
        transitions={'Pending':['Processing','Cancelled'],'Processing':['Shipped','Cancelled'],'Shipped':['Delivered','Refunded'],'Delivered':['Refunded'],'Cancelled':[],'Refunded':[]}
        db.execute('BEGIN IMMEDIATE'); row=db.execute('SELECT orders.*,sku.kind FROM orders JOIN sku USING(sku) WHERE orders.id=?',(id,)).fetchone()
        if not row or status not in transitions[row['status']]: raise ValueError('Invalid order transition')
        if status=='Shipped' and row['kind']!='Digital' and not tracking: raise ValueError('Tracking required')
        if status=='Cancelled' and row['kind']!='Digital': db.execute('UPDATE sku SET stock=stock+? WHERE sku=?',(row['quantity'],row['sku']))
        db.execute('UPDATE orders SET status=?,tracking=? WHERE id=?',(status,tracking or row['tracking'],id))
    else: raise ValueError('Unknown action')
    return {'ok':True}
