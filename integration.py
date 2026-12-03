import csv,io,json
import commerce

def init(db):
    db.executescript('''CREATE TABLE IF NOT EXISTS supplier_feed(supplier INTEGER NOT NULL,sku TEXT NOT NULL,cost INTEGER NOT NULL,stock INTEGER NOT NULL,shipping INTEGER NOT NULL,lead_days INTEGER NOT NULL,updated TEXT DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(supplier,sku));
    CREATE TABLE IF NOT EXISTS feed_events(id INTEGER PRIMARY KEY,supplier INTEGER,sku TEXT,old_cost INTEGER,new_cost INTEGER,old_stock INTEGER,new_stock INTEGER,created TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS fulfillment(order_id INTEGER PRIMARY KEY,supplier INTEGER NOT NULL,status TEXT NOT NULL,reference TEXT NOT NULL DEFAULT '',updated TEXT DEFAULT CURRENT_TIMESTAMP);''')

def data(db):
    return {**{t:[dict(r) for r in db.execute('SELECT * FROM '+t)] for t in ['supplier_feed','feed_events','fulfillment']},**commerce.list_data(db),'connections':[{'name':n,'status':'Not connected','mode':'Manual only'} for n in ['Amazon SP-API','eBay Sell API','Supplier API']]}

def save(db,action,d):
    db.execute('BEGIN IMMEDIATE')
    if action=='import':
        supplier=int(d['supplier']); approved=db.execute('SELECT approved FROM suppliers WHERE id=?',(supplier,)).fetchone()
        if not approved or not approved[0]: raise ValueError('Approved supplier required')
        reader=csv.DictReader(io.StringIO(d['csv'])); required={'sku','cost','stock','shipping','lead_days'}
        if not required.issubset(reader.fieldnames or []): raise ValueError('Required columns: sku,cost,stock,shipping,lead_days')
        seen=set()
        for row in reader:
            sku=commerce.string(row,'sku'); cost=commerce.number(row,'cost',100); stock=commerce.number(row,'stock'); shipping=commerce.number(row,'shipping',100); lead=commerce.number(row,'lead_days',maxval=365)
            if sku in seen or len(seen)>=5000: raise ValueError('Duplicate SKU or feed too large')
            seen.add(sku)
            old=db.execute('SELECT * FROM supplier_feed WHERE supplier=? AND sku=?',(supplier,sku)).fetchone()
            if old and (old['cost']!=cost or old['stock']!=stock): db.execute('INSERT INTO feed_events(supplier,sku,old_cost,new_cost,old_stock,new_stock) VALUES(?,?,?,?,?,?)',(supplier,sku,old['cost'],cost,old['stock'],stock))
            db.execute('INSERT INTO supplier_feed(supplier,sku,cost,stock,shipping,lead_days) VALUES(?,?,?,?,?,?) ON CONFLICT(supplier,sku) DO UPDATE SET cost=excluded.cost,stock=excluded.stock,shipping=excluded.shipping,lead_days=excluded.lead_days,updated=CURRENT_TIMESTAMP',(supplier,sku,cost,stock,shipping,lead))
        if not seen: raise ValueError('Empty feed')
        return {'imported':len(seen)}
    if action=='sync':
        supplier=int(d['supplier']); sku=commerce.string(d,'sku')
        feed=db.execute('SELECT f.* FROM supplier_feed f JOIN suppliers s ON s.id=f.supplier WHERE f.supplier=? AND f.sku=? AND s.approved=1',(supplier,sku)).fetchone()
        target=db.execute("SELECT * FROM sku WHERE sku=? AND supplier=? AND kind='Dropship'",(sku,supplier)).fetchone()
        if not feed or not target: raise ValueError('Matching approved dropship SKU and feed required')
        reserved=db.execute("SELECT COALESCE(SUM(quantity),0) FROM orders WHERE sku=? AND status IN ('Pending','Processing')",(sku,)).fetchone()[0]
        db.execute('UPDATE sku SET cost=?,shipping=?,stock=? WHERE sku=?',(feed['cost'],feed['shipping'],max(0,feed['stock']-reserved),sku)); return {'ok':True,'reserved':reserved}
    if action=='queue':
        oid=int(d['order_id']); row=db.execute("SELECT o.*, k.supplier FROM orders o JOIN sku k USING(sku) JOIN suppliers s ON s.id=k.supplier WHERE o.id=? AND o.status IN ('Pending','Processing') AND k.kind='Dropship' AND s.approved=1",(oid,)).fetchone()
        if not row: raise ValueError('Eligible pending dropship order required')
        db.execute("INSERT INTO fulfillment(order_id,supplier,status) VALUES(?,?,'Ready')",(oid,row['supplier'])); return {'ok':True}
    if action=='record':
        oid=int(d['order_id']); ref=commerce.string(d,'reference'); row=db.execute("SELECT f.* FROM fulfillment f JOIN orders o ON o.id=f.order_id JOIN suppliers s ON s.id=f.supplier WHERE f.order_id=? AND f.status='Ready' AND o.status IN ('Pending','Processing') AND s.approved=1",(oid,)).fetchone()
        if not row: raise ValueError('Active ready fulfillment required')
        db.execute("UPDATE fulfillment SET status='Submitted manually',reference=?,updated=CURRENT_TIMESTAMP WHERE order_id=?",(ref,oid)); db.execute("UPDATE orders SET status='Processing' WHERE id=?",(oid,)); return {'ok':True}
    raise ValueError('Unknown action')
