import os, json, time, hmac, hashlib
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import checkout

STRIPE_API='https://api.stripe.com/v1'


def init(db):
    checkout.init(db)


def configured(): return bool(os.environ.get('STRIPE_SECRET_KEY'))
def dev_mode(): return os.environ.get('PAYMENTS_MODE','disabled').lower()=='dev' and os.environ.get('ENVIRONMENT','development').lower()!='production'
def public_base(): return os.environ.get('PUBLIC_BASE_URL','http://127.0.0.1:8000').rstrip('/')


def status():
    return {
      'stripe_configured':configured(),
      'stripe_webhook_configured':bool(os.environ.get('STRIPE_WEBHOOK_SECRET')),
      'dev_payment_mode':dev_mode(),
      'plus_subscription_configured':bool(os.environ.get('STRIPE_PLUS_PRICE_ID')),
      'premium_subscription_configured':bool(os.environ.get('STRIPE_PREMIUM_PRICE_ID'))
    }


def _post(endpoint, params):
    key=os.environ.get('STRIPE_SECRET_KEY')
    if not key: raise ValueError('Stripe is not configured')
    req=Request(STRIPE_API+endpoint,data=urlencode(params).encode(),headers={'Authorization':'Bearer '+key,'Content-Type':'application/x-www-form-urlencoded'})
    try:
        with urlopen(req,timeout=25) as r: return json.loads(r.read())
    except HTTPError as e:
        try: detail=json.loads(e.read()).get('error',{}).get('message','Stripe request failed')
        except Exception: detail='Stripe request failed'
        raise ValueError(detail)


def order_checkout(db, member_id, order_id):
    order=checkout.order(db,order_id,member_id); member=db.execute('SELECT email FROM member_accounts WHERE id=?',(member_id,)).fetchone()
    if order['payment_status']!='unpaid' or order['status']!='Awaiting payment': raise ValueError('Order is not awaiting payment')
    p={'mode':'payment','success_url':public_base()+'/account?checkout=success','cancel_url':public_base()+f'/checkout?order={order_id}&checkout=cancel','client_reference_id':order['order_ref'],'customer_email':member['email'],'metadata[order_id]':str(order_id)}
    i=0
    for item in order['items']:
        p[f'line_items[{i}][quantity]']=str(item['quantity']); p[f'line_items[{i}][price_data][currency]']=os.environ.get('STRIPE_CURRENCY','usd'); p[f'line_items[{i}][price_data][unit_amount]']=str(item['unit_price_cents']); p[f'line_items[{i}][price_data][product_data][name]']=item['name']; i+=1
    if order['shipping_cents']:
        p[f'line_items[{i}][quantity]']='1'; p[f'line_items[{i}][price_data][currency]']=os.environ.get('STRIPE_CURRENCY','usd'); p[f'line_items[{i}][price_data][unit_amount]']=str(order['shipping_cents']); p[f'line_items[{i}][price_data][product_data][name]']='Shipping'
    session=_post('/checkout/sessions',p); checkout.set_provider_ref(db,order_id,'stripe',session['id'])
    return {'ok':True,'checkout_url':session['url'],'session_id':session['id'],'order':order}


def membership_checkout(db, member_id, tier):
    if tier not in ('plus','premium'): raise ValueError('Choose Plus or Premium')
    price=os.environ.get('STRIPE_PLUS_PRICE_ID' if tier=='plus' else 'STRIPE_PREMIUM_PRICE_ID')
    if not price: raise ValueError(f'Stripe {tier.title()} price is not configured')
    member=db.execute('SELECT email FROM member_accounts WHERE id=?',(member_id,)).fetchone()
    p={'mode':'subscription','success_url':public_base()+'/account?membership=success','cancel_url':public_base()+'/account?membership=cancel','customer_email':member['email'],'client_reference_id':str(member_id),'line_items[0][price]':price,'line_items[0][quantity]':'1','metadata[member_id]':str(member_id),'metadata[tier]':tier,'subscription_data[metadata][member_id]':str(member_id),'subscription_data[metadata][tier]':tier}
    session=_post('/checkout/sessions',p)
    return {'ok':True,'checkout_url':session['url'],'session_id':session['id']}


def verify_webhook(raw, signature):
    secret=os.environ.get('STRIPE_WEBHOOK_SECRET')
    if not secret: raise ValueError('Stripe webhook secret is not configured')
    parts={}
    for p in (signature or '').split(','):
        k,sep,v=p.partition('=')
        if sep: parts.setdefault(k,[]).append(v)
    try: ts=int(parts.get('t',['0'])[0])
    except ValueError: raise ValueError('Invalid Stripe signature')
    if abs(time.time()-ts)>300: raise ValueError('Stripe signature timestamp is outside tolerance')
    signed=str(ts).encode()+b'.'+raw; expected=hmac.new(secret.encode(),signed,hashlib.sha256).hexdigest()
    if not any(hmac.compare_digest(expected,v) for v in parts.get('v1',[])): raise ValueError('Invalid Stripe signature')
    return json.loads(raw)


def process_event(db,event):
    eid=str(event.get('id','')); etype=str(event.get('type',''))
    if not eid or not etype: raise ValueError('Invalid Stripe event')
    if db.execute('SELECT 1 FROM payment_events WHERE event_id=?',(eid,)).fetchone(): return {'ok':True,'duplicate':True}
    obj=((event.get('data') or {}).get('object') or {}); meta=obj.get('metadata') or {}
    if etype=='checkout.session.completed':
        if obj.get('mode')=='payment' and meta.get('order_id'):
            checkout.mark_paid(db,int(meta['order_id']),'stripe',str(obj.get('id','')))
        elif obj.get('mode')=='subscription' and meta.get('member_id') and meta.get('tier'):
            checkout.subscription(db,int(meta['member_id']),'stripe',meta['tier'],'active',str(obj.get('customer') or ''),str(obj.get('subscription') or ''))
    elif etype in ('customer.subscription.updated','customer.subscription.deleted'):
        meta=obj.get('metadata') or {}; mid=meta.get('member_id'); tier=meta.get('tier','free')
        if mid:
            status='cancelled' if etype.endswith('deleted') else str(obj.get('status','inactive'))
            checkout.subscription(db,int(mid),'stripe',tier,status,str(obj.get('customer') or ''),str(obj.get('id') or ''),str(obj.get('current_period_end') or ''))
    db.execute('INSERT INTO payment_events(event_id,provider,event_type) VALUES(?,?,?)',(eid,'stripe',etype))
    return {'ok':True}
