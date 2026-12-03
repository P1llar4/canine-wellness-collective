from datetime import date
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from commerce import string, number, url

CHANNELS=['Website','Facebook','Instagram','Email','Pinterest','TikTok','Amazon','eBay','Other']
OBJECTIVES=['Awareness','Leads','Sales','Retention','Affiliate clicks']
CAMPAIGN_STATUSES=['Draft','Planned','Active','Paused','Complete']
CONTENT_STATUSES=['Idea','Draft','Scheduled','Published']
FORMATS=['Article','Email','Reel','Short video','Carousel','Static post','Landing page','Ad','Other']
STAGES=['All','Puppy','Adult','Senior']
LEAD_STATUSES=['Draft','Active','Retired']

def iso_date(d,k,required=True):
    s=string(d,k,required)
    if not s: return ''
    try: return date.fromisoformat(s).isoformat()
    except ValueError: raise ValueError('Invalid '+k)

def init(db):
    db.execute('PRAGMA foreign_keys=ON')
    db.executescript('''
    CREATE TABLE IF NOT EXISTS campaigns(
      id INTEGER PRIMARY KEY,
      name TEXT NOT NULL, channel TEXT NOT NULL, objective TEXT NOT NULL,
      audience TEXT NOT NULL, offer TEXT NOT NULL, budget INTEGER NOT NULL,
      aov INTEGER NOT NULL, contribution INTEGER NOT NULL,
      status TEXT NOT NULL, start_date TEXT NOT NULL, end_date TEXT NOT NULL,
      landing_url TEXT NOT NULL, utm_source TEXT NOT NULL, utm_medium TEXT NOT NULL,
      utm_campaign TEXT NOT NULL, notes TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS campaign_metrics(
      id INTEGER PRIMARY KEY,
      campaign INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
      observed TEXT NOT NULL, impressions INTEGER NOT NULL, clicks INTEGER NOT NULL,
      leads INTEGER NOT NULL, conversions INTEGER NOT NULL,
      spend INTEGER NOT NULL, revenue INTEGER NOT NULL, notes TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS content_calendar(
      id INTEGER PRIMARY KEY,
      campaign INTEGER REFERENCES campaigns(id) ON DELETE SET NULL,
      platform TEXT NOT NULL, publish_date TEXT NOT NULL, format TEXT NOT NULL,
      headline TEXT NOT NULL, cta TEXT NOT NULL, status TEXT NOT NULL,
      url TEXT NOT NULL, notes TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS lead_magnets(
      id INTEGER PRIMARY KEY,
      name TEXT NOT NULL, stage TEXT NOT NULL, topic TEXT NOT NULL,
      landing_url TEXT NOT NULL, asset_url TEXT NOT NULL,
      status TEXT NOT NULL, notes TEXT NOT NULL
    );''')

def tracked_url(r):
    base=r.get('landing_url','')
    if not base: return ''
    u=urlsplit(base)
    q=dict(parse_qsl(u.query,keep_blank_values=True))
    for key,field in [('utm_source','utm_source'),('utm_medium','utm_medium'),('utm_campaign','utm_campaign')]:
        val=r.get(field,'')
        if val: q[key]=val
    return urlunsplit((u.scheme,u.netloc,u.path,urlencode(q),u.fragment))

def enrich_campaign(row, metric_rows):
    r=dict(row)
    m=[x for x in metric_rows if x['campaign']==r['id']]
    sums={k:sum(int(x[k]) for x in m) for k in ['impressions','clicks','leads','conversions','spend','revenue']}
    impressions=sums['impressions']; clicks=sums['clicks']; leads=sums['leads']; conversions=sums['conversions']; spend=sums['spend']; revenue=sums['revenue']
    r.update(sums)
    r['tracked_url']=tracked_url(r)
    r['budget_dollars']=round(r['budget']/100,2)
    r['spend_dollars']=round(spend/100,2)
    r['revenue_dollars']=round(revenue/100,2)
    r['ctr']=round(100*clicks/impressions,2) if impressions else 0
    r['cpc']=round(spend/clicks/100,2) if clicks else 0
    r['cpl']=round(spend/leads/100,2) if leads else 0
    r['cpa']=round(spend/conversions/100,2) if conversions else 0
    r['conversion_rate']=round(100*conversions/clicks,2) if clicks else 0
    r['roas']=round(revenue/spend,2) if spend else 0
    r['break_even_cpa']=round(r['contribution']/100,2)
    r['break_even_roas']=round(r['aov']/r['contribution'],2) if r['contribution'] else 0
    r['modeled_ad_contribution']=round((conversions*r['contribution']-spend)/100,2)
    r['budget_remaining']=round((r['budget']-spend)/100,2)
    return r

def data(db):
    metrics=[dict(r) for r in db.execute('SELECT * FROM campaign_metrics ORDER BY observed DESC,id DESC')]
    campaigns=[enrich_campaign(r,metrics) for r in db.execute('SELECT * FROM campaigns ORDER BY id DESC')]
    return {
      'campaigns':campaigns,
      'metrics':metrics,
      'content':[dict(r) for r in db.execute('SELECT * FROM content_calendar ORDER BY publish_date,id')],
      'lead_magnets':[dict(r) for r in db.execute('SELECT * FROM lead_magnets ORDER BY id DESC')]
    }

def save(db,action,d):
    db.execute('PRAGMA foreign_keys=ON')
    if action=='campaign':
        fields=['name','channel','objective','audience','offer','budget','aov','contribution','status','start_date','end_date','landing_url','utm_source','utm_medium','utm_campaign','notes']
        vals=[string(d,'name'),string(d,'channel'),string(d,'objective'),string(d,'audience'),string(d,'offer',False),number(d,'budget',100),number(d,'aov',100),number(d,'contribution',100),string(d,'status'),iso_date(d,'start_date'),iso_date(d,'end_date'),url(d,'landing_url'),string(d,'utm_source',False),string(d,'utm_medium',False),string(d,'utm_campaign',False),string(d,'notes',False)]
        if vals[1] not in CHANNELS or vals[2] not in OBJECTIVES or vals[8] not in CAMPAIGN_STATUSES: raise ValueError('Invalid campaign fields')
        if vals[10] < vals[9]: raise ValueError('End date must be on or after start date')
        if vals[7] > vals[6] and vals[6]: raise ValueError('Contribution per conversion cannot exceed average order value')
        if d.get('id'):
            cid=int(d['id'])
            if not db.execute('UPDATE campaigns SET '+','.join(k+'=?' for k in fields)+' WHERE id=?',vals+[cid]).rowcount: raise ValueError('Campaign not found')
        else:
            cid=db.execute('INSERT INTO campaigns('+','.join(fields)+') VALUES('+','.join('?' for _ in fields)+')',vals).lastrowid
        return {'ok':True,'id':cid}
    if action=='metric':
        cid=int(d['campaign'])
        if not db.execute('SELECT 1 FROM campaigns WHERE id=?',(cid,)).fetchone(): raise ValueError('Campaign not found')
        vals=(cid,iso_date(d,'observed'),number(d,'impressions'),number(d,'clicks'),number(d,'leads'),number(d,'conversions'),number(d,'spend',100),number(d,'revenue',100),string(d,'notes',False))
        if vals[3]>vals[2] or vals[4]>vals[3] or vals[5]>vals[3]: raise ValueError('Metrics are internally inconsistent')
        db.execute('INSERT INTO campaign_metrics(campaign,observed,impressions,clicks,leads,conversions,spend,revenue,notes) VALUES(?,?,?,?,?,?,?,?,?)',vals)
        return {'ok':True}
    if action=='content':
        cid=int(d['campaign']) if d.get('campaign') else None
        if cid and not db.execute('SELECT 1 FROM campaigns WHERE id=?',(cid,)).fetchone(): raise ValueError('Campaign not found')
        vals=(cid,string(d,'platform'),iso_date(d,'publish_date'),string(d,'format'),string(d,'headline'),string(d,'cta',False),string(d,'status'),url(d,'url'),string(d,'notes',False))
        if vals[1] not in CHANNELS or vals[3] not in FORMATS or vals[6] not in CONTENT_STATUSES: raise ValueError('Invalid content fields')
        db.execute('INSERT INTO content_calendar(campaign,platform,publish_date,format,headline,cta,status,url,notes) VALUES(?,?,?,?,?,?,?,?,?)',vals)
        return {'ok':True}
    if action=='lead_magnet':
        vals=(string(d,'name'),string(d,'stage'),string(d,'topic'),url(d,'landing_url'),url(d,'asset_url'),string(d,'status'),string(d,'notes',False))
        if vals[1] not in STAGES or vals[5] not in LEAD_STATUSES: raise ValueError('Invalid lead magnet fields')
        if d.get('id'):
            lid=int(d['id'])
            if not db.execute('UPDATE lead_magnets SET name=?,stage=?,topic=?,landing_url=?,asset_url=?,status=?,notes=? WHERE id=?',(*vals,lid)).rowcount: raise ValueError('Lead magnet not found')
        else: lid=db.execute('INSERT INTO lead_magnets(name,stage,topic,landing_url,asset_url,status,notes) VALUES(?,?,?,?,?,?,?)',vals).lastrowid
        return {'ok':True,'id':lid}
    if action=='delete_campaign':
        cid=int(d['id'])
        db.execute('DELETE FROM campaigns WHERE id=?',(cid,))
        return {'ok':True}
    if action=='delete_content':
        db.execute('DELETE FROM content_calendar WHERE id=?',(int(d['id']),))
        return {'ok':True}
    if action=='delete_lead_magnet':
        db.execute('DELETE FROM lead_magnets WHERE id=?',(int(d['id']),))
        return {'ok':True}
    raise ValueError('Unknown marketing action')
