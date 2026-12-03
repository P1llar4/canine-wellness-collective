from commerce import string, number, url

def init(db):
    db.executescript('''CREATE TABLE IF NOT EXISTS opportunities(id INTEGER PRIMARY KEY, name TEXT NOT NULL, channel TEXT NOT NULL, stage TEXT NOT NULL, keyword TEXT NOT NULL, source TEXT NOT NULL, notes TEXT NOT NULL, price INTEGER NOT NULL, cost INTEGER NOT NULL, shipping INTEGER NOT NULL, fee INTEGER NOT NULL, reserve INTEGER NOT NULL, ads INTEGER NOT NULL, demand INTEGER NOT NULL, competition INTEGER NOT NULL, confidence INTEGER NOT NULL, status TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS quotes(id INTEGER PRIMARY KEY, opportunity INTEGER NOT NULL REFERENCES opportunities(id), supplier TEXT NOT NULL, source TEXT NOT NULL, cost INTEGER NOT NULL, shipping INTEGER NOT NULL, lead INTEGER NOT NULL, notes TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS observations(id INTEGER PRIMARY KEY, opportunity INTEGER NOT NULL REFERENCES opportunities(id), keyword TEXT NOT NULL, source TEXT NOT NULL, observed TEXT NOT NULL, price INTEGER NOT NULL, notes TEXT NOT NULL);''')

def metrics(r):
    pre=r['price']-r['cost']-r['shipping']-r['price']*(r['fee']+r['reserve'])/10000
    net=pre-r['ads']; margin=100*net/r['price'] if r['price'] else 0
    score=round(35*r['demand']/5+25*(5-r['competition'])/5+20*r['confidence']/5+20*max(0,min(1,margin/30)),1)
    return dict(r, contribution=round(net/100,2), margin=round(margin,2), break_even_ads=round(pre/100,2), score=score, viable=net>0)

def data(db):
    return {'opportunities':sorted([metrics(dict(r)) for r in db.execute('SELECT * FROM opportunities')],key=lambda r:(r['viable'],r['score']),reverse=True), **{t:[dict(r) for r in db.execute('SELECT * FROM '+t)] for t in ['quotes','observations']}}

def save(db,action,d):
    if action=='opportunity':
        fields=['name','channel','stage','keyword','source','notes','price','cost','shipping','fee','reserve','ads','demand','competition','confidence','status']
        vals=[string(d,k,k not in ['keyword','notes']) if k!='source' else url(d,k) for k in fields[:6]]
        vals += [number(d,k,100,10000 if k in ['fee','reserve'] else 100000000) for k in fields[6:12]]
        vals += [number(d,k,maxval=5) for k in fields[12:15]]+[string(d,'status')]
        if vals[1] not in ['Website','Amazon','eBay','Other'] or vals[2] not in ['Puppy','Adult','Senior','All'] or vals[-1] not in ['Idea','Researching','Validated','Rejected'] or not vals[6] or min(vals[12:15])<1: raise ValueError('Invalid opportunity fields')
        if vals[9]+vals[10]>10000: raise ValueError('Combined fees and reserve cannot exceed 100%')
        if d.get('id'):
            if not db.execute('UPDATE opportunities SET '+','.join(k+'=?' for k in fields)+' WHERE id=?',vals+[int(d['id'])]).rowcount: raise ValueError('Opportunity not found')
        else: db.execute('INSERT INTO opportunities('+','.join(fields)+') VALUES('+','.join('?' for _ in fields)+')',vals)
    elif action in ['quote','observation']:
        oid=int(d['opportunity'])
        if not db.execute('SELECT 1 FROM opportunities WHERE id=?',(oid,)).fetchone(): raise ValueError('Opportunity not found')
        if action=='quote': db.execute('INSERT INTO quotes(opportunity,supplier,source,cost,shipping,lead,notes) VALUES(?,?,?,?,?,?,?)',(oid,string(d,'supplier'),url(d,'source'),number(d,'cost',100),number(d,'shipping',100),number(d,'lead',maxval=365),string(d,'notes',False)))
        else:
            from datetime import date
            observed=date.fromisoformat(string(d,'observed')).isoformat()
            db.execute('INSERT INTO observations(opportunity,keyword,source,observed,price,notes) VALUES(?,?,?,?,?,?)',(oid,string(d,'keyword'),url(d,'source'),observed,number(d,'price',100),string(d,'notes',False)))
    elif action=='delete':
        oid=int(d['id']); db.execute('DELETE FROM quotes WHERE opportunity=?',(oid,)); db.execute('DELETE FROM observations WHERE opportunity=?',(oid,)); db.execute('DELETE FROM opportunities WHERE id=?',(oid,))
    else: raise ValueError('Unknown research action')
    return {'ok':True}
