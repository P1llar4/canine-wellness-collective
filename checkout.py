import secrets, re
from datetime import datetime, timezone

ORDER_STATUSES=('Awaiting payment','Processing','Shipped','Delivered','Cancelled','Refunded')
PAYMENT_STATUSES=('unpaid','paid','refunded','failed')


def init(db):
    db.execute('PRAGMA foreign_keys=ON')
    db.executescript('''
    CREATE TABLE IF NOT EXISTS customer_orders(
      id INTEGER PRIMARY KEY,
      member INTEGER NOT NULL REFERENCES member_accounts(id) ON DELETE CASCADE,
      order_ref TEXT NOT NULL UNIQUE,
      status TEXT NOT NULL,
      payment_status TEXT NOT NULL,
      payment_provider TEXT NOT NULL DEFAULT '',
      provider_ref TEXT NOT NULL DEFAULT '',
      subtotal_cents INTEGER NOT NULL,
      shipping_cents INTEGER NOT NULL,
      total_cents INTEGER NOT NULL,
      tracking TEXT NOT NULL DEFAULT '',
      created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS customer_order_items(
      id INTEGER PRIMARY KEY,
      order_id INTEGER NOT NULL REFERENCES customer_orders(id) ON DELETE CASCADE,
      sku TEXT NOT NULL,
      name TEXT NOT NULL,
      quantity INTEGER NOT NULL,
      unit_price_cents INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS member_subscriptions(
      member INTEGER PRIMARY KEY REFERENCES member_accounts(id) ON DELETE CASCADE,
      provider TEXT NOT NULL,
      provider_customer_id TEXT NOT NULL DEFAULT '',
      provider_subscription_id TEXT NOT NULL DEFAULT '',
      tier TEXT NOT NULL,
      status TEXT NOT NULL,
      current_period_end TEXT NOT NULL DEFAULT '',
      updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS payment_events(
      event_id TEXT PRIMARY KEY,
      provider TEXT NOT NULL,
      event_type TEXT NOT NULL,
      created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    ''')


def catalog(db):
    rows=[]
    for r in db.execute("SELECT sku,name,kind,price,shipping,stock,listing FROM sku WHERE channel='Website' AND kind!='Affiliate' AND price>0 ORDER BY name"):
        d=dict(r); d['available']=r['kind']=='Digital' or r['stock']>0; rows.append(d)
    return rows


def create_order(db, member_id, items):
    member=db.execute("SELECT id,email_verified FROM member_accounts WHERE id=? AND status='active'",(member_id,)).fetchone()
    if not member: raise ValueError('Member account not found')
    if not member['email_verified']: raise PermissionError('Verify your email before checkout')
    if not isinstance(items,list) or not items or len(items)>20: raise ValueError('Cart must contain 1 to 20 items')
    db.execute('SAVEPOINT checkout_order')
    try:
        normalized=[]; subtotal=0; shipping=0
        for item in items:
            sku=str(item.get('sku','')).strip(); qty=int(item.get('quantity',0))
            if qty<1 or qty>20: raise ValueError('Quantity must be between 1 and 20')
            row=db.execute("SELECT * FROM sku WHERE sku=? AND channel='Website' AND kind!='Affiliate'",(sku,)).fetchone()
            if not row or row['price']<=0: raise ValueError('Product is not available for website checkout')
            if row['kind']=='Dropship':
                approved=db.execute('SELECT approved FROM suppliers WHERE id=?',(row['supplier'],)).fetchone()
                if not approved or not approved['approved']: raise ValueError('Dropship supplier is not approved')
            if row['kind']!='Digital' and row['stock']<qty: raise ValueError(f'Insufficient stock for {row["name"]}')
            subtotal+=row['price']*qty; shipping+=row['shipping']*qty
            normalized.append((row,qty))
        ref='CWC-'+datetime.now(timezone.utc).strftime('%Y%m%d')+'-'+secrets.token_hex(4).upper()
        oid=db.execute('INSERT INTO customer_orders(member,order_ref,status,payment_status,subtotal_cents,shipping_cents,total_cents) VALUES(?,?,?,?,?,?,?)',(member_id,ref,'Awaiting payment','unpaid',subtotal,shipping,subtotal+shipping)).lastrowid
        for row,qty in normalized:
            db.execute('INSERT INTO customer_order_items(order_id,sku,name,quantity,unit_price_cents) VALUES(?,?,?,?,?)',(oid,row['sku'],row['name'],qty,row['price']))
            if row['kind']!='Digital': db.execute('UPDATE sku SET stock=stock-? WHERE sku=?',(qty,row['sku']))
        db.execute('RELEASE checkout_order')
        return order(db,oid,member_id)
    except Exception:
        db.execute('ROLLBACK TO checkout_order'); db.execute('RELEASE checkout_order'); raise


def order(db, order_id, member_id=None):
    q='SELECT * FROM customer_orders WHERE id=?'; args=[order_id]
    if member_id is not None: q+=' AND member=?'; args.append(member_id)
    row=db.execute(q,args).fetchone()
    if not row: raise ValueError('Order not found')
    d=dict(row); d['items']=[dict(x) for x in db.execute('SELECT sku,name,quantity,unit_price_cents FROM customer_order_items WHERE order_id=? ORDER BY id',(order_id,))]
    return d


def member_orders(db, member_id):
    out=[]
    for row in db.execute('SELECT id FROM customer_orders WHERE member=? ORDER BY id DESC',(member_id,)):
        out.append(order(db,row['id'],member_id))
    return out


def set_provider_ref(db, order_id, provider, ref):
    db.execute('UPDATE customer_orders SET payment_provider=?,provider_ref=?,updated=CURRENT_TIMESTAMP WHERE id=? AND payment_status=\'unpaid\'',(provider,ref,order_id))


def mark_paid(db, order_id, provider='stripe', provider_ref=''):
    row=db.execute('SELECT * FROM customer_orders WHERE id=?',(order_id,)).fetchone()
    if not row: raise ValueError('Order not found')
    if row['payment_status']=='paid': return {'ok':True,'already_paid':True}
    if row['payment_status']!='unpaid': raise ValueError('Order cannot be marked paid')
    db.execute("UPDATE customer_orders SET payment_status='paid',status='Processing',payment_provider=?,provider_ref=?,updated=CURRENT_TIMESTAMP WHERE id=?",(provider,provider_ref or row['provider_ref'],order_id))
    db.execute('INSERT INTO member_purchases(member,source,external_order_id,item,amount_cents,status) VALUES(?,?,?,?,?,?)',(row['member'],'Website',row['order_ref'],f'Website order {row["order_ref"]}',row['total_cents'],'Paid'))
    return {'ok':True}


def cancel_unpaid(db, order_id, member_id=None):
    row=db.execute('SELECT * FROM customer_orders WHERE id=?',(order_id,)).fetchone()
    if not row or (member_id is not None and row['member']!=member_id): raise ValueError('Order not found')
    if row['payment_status']!='unpaid' or row['status']!='Awaiting payment': raise ValueError('Only unpaid orders can be cancelled')
    db.execute('SAVEPOINT cancel_order')
    try:
        for item in db.execute('SELECT * FROM customer_order_items WHERE order_id=?',(order_id,)):
            sku=db.execute('SELECT kind FROM sku WHERE sku=?',(item['sku'],)).fetchone()
            if sku and sku['kind']!='Digital': db.execute('UPDATE sku SET stock=stock+? WHERE sku=?',(item['quantity'],item['sku']))
        db.execute("UPDATE customer_orders SET status='Cancelled',updated=CURRENT_TIMESTAMP WHERE id=?",(order_id,))
        db.execute('RELEASE cancel_order')
        return {'ok':True}
    except Exception:
        db.execute('ROLLBACK TO cancel_order'); db.execute('RELEASE cancel_order'); raise


def update_shipping(db, order_id, status, tracking=''):
    if status not in ('Processing','Shipped','Delivered'): raise ValueError('Invalid order status')
    row=db.execute('SELECT * FROM customer_orders WHERE id=?',(order_id,)).fetchone()
    if not row or row['payment_status']!='paid': raise ValueError('Paid order not found')
    if status=='Shipped' and not str(tracking).strip(): raise ValueError('Tracking is required for shipped orders')
    db.execute('UPDATE customer_orders SET status=?,tracking=?,updated=CURRENT_TIMESTAMP WHERE id=?',(status,str(tracking).strip() or row['tracking'],order_id))
    return {'ok':True}


def subscription(db, member_id, provider, tier, status, customer_id='', subscription_id='', current_period_end=''):
    if tier not in ('free','plus','premium'): raise ValueError('Invalid membership tier')
    db.execute('''INSERT INTO member_subscriptions(member,provider,provider_customer_id,provider_subscription_id,tier,status,current_period_end,updated)
                  VALUES(?,?,?,?,?,?,?,CURRENT_TIMESTAMP)
                  ON CONFLICT(member) DO UPDATE SET provider=excluded.provider,provider_customer_id=excluded.provider_customer_id,
                  provider_subscription_id=excluded.provider_subscription_id,tier=excluded.tier,status=excluded.status,
                  current_period_end=excluded.current_period_end,updated=CURRENT_TIMESTAMP''',(member_id,provider,customer_id,subscription_id,tier,status,current_period_end))
    effective=tier if status in ('active','trialing') else 'free'
    db.execute('UPDATE member_accounts SET tier=? WHERE id=?',(effective,member_id))
    return {'ok':True,'tier':effective}
