import json, re
from commerce import string, number

STAGES=['All','Puppy','Adult','Senior']
STATUSES=['draft','published']

SEED_COURSE={
    'title':'Puppy Development Foundations',
    'slug':'puppy-development-foundations',
    'stage':'Puppy',
    'summary':'Build calmer play, better communication, age-appropriate routines and cooperative handling skills.',
    'estimated_minutes':55,
    'status':'published'
}
SEED_LESSONS=[
    {
        'position':1,'title':'Why puppies use their mouths','summary':'Understand normal mouthing, teething, fatigue and overstimulation.',
        'body':'## Start with function\nPuppies use their mouths to explore, play and communicate. Mouthing is often strongest during teething, high excitement, frustration or fatigue.\n\n## Watch the pattern\nNotice what happens immediately before nipping: fast play, missed sleep, clothing movement, frustration or a need to toilet. Patterns tell you what skill or environmental change will help.\n\n## Training goal\nThe goal is not to punish normal puppy behavior. Teach appropriate targets, softer mouth pressure, disengagement and recovery.',
        'estimated_minutes':10,'status':'published',
        'questions':[
            ('Which is the best first question when a puppy starts nipping?',['How do I punish it?','What is happening immediately before it?','How do I tire the puppy out completely?','Should I hold the muzzle shut?'],1,'Look for the function and trigger before choosing an intervention.'),
            ('Which is an appropriate training goal?',['Prevent the puppy from ever using its mouth','Teach appropriate targets and recovery','Increase physical corrections','Keep the puppy awake longer'],1,'Appropriate mouth use and emotional regulation are realistic developmental goals.')]
    },
    {
        'position':2,'title':'Structured play that reduces nipping','summary':'Use toy placement, tug rules and brief pauses to make good choices easy.',
        'body':'## Put toys where teeth should go\nUse long fleece or soft tug toys so the puppy can chase and grab away from hands and clothing. Move toys away from the puppy rather than pushing them into the puppy’s face.\n\n## Use short play bursts\nPlay for several seconds, become still, then restart when the puppy can pause or disengage. The restart itself becomes a reward for self-control.\n\n## Teeth on skin\nIf teeth contact skin, stop movement and attention briefly. Resume with a toy when the puppy is calmer. Keep the consequence boring and predictable.',
        'estimated_minutes':12,'status':'published',
        'questions':[
            ('What should happen when teeth contact skin during play?',['Increase excitement','Briefly stop movement and attention','Pin the puppy down','Yell loudly'],1,'A brief, predictable pause helps teach that skin contact makes play stop.'),
            ('Why are longer tug toys useful?',['They create distance between teeth and hands','They guarantee no future biting','They make punishment easier','They replace sleep'],0,'Longer toys make appropriate targeting easier and protect hands from accidental contact.')]
    },
    {
        'position':3,'title':'Overstimulation, sleep and recovery','summary':'Recognize when more exercise is the wrong answer.',
        'body':'## Overtired puppies get mouthier\nYoung puppies often need large amounts of sleep. When a puppy becomes frantic, grabs clothing repeatedly or cannot respond to familiar cues, additional high-energy play can make the behavior worse.\n\n## Transition down\nOffer a toilet break, water, a quiet chew or sniffing activity, and a low-stimulation rest area. Rest should not be framed as punishment.\n\n## Measure recovery\nProgress includes shorter periods of frantic behavior, faster settling and easier redirection—not only fewer bites.',
        'estimated_minutes':10,'status':'published',
        'questions':[
            ('A puppy becomes increasingly frantic and cannot disengage. What may help most?',['More intense chase games','A calm transition and rest','Physical correction','Keeping the puppy awake'],1,'Escalating mouthiness can be a sign of fatigue or overstimulation.'),
            ('Which is a useful progress marker?',['The puppy never mouths anything','Faster recovery after excitement','The puppy avoids people','The puppy stops playing'],1,'Recovery time is a meaningful measure of developing regulation.')]
    },
    {
        'position':4,'title':'Consent and cooperative care foundations','summary':'Teach the puppy that participation and communication matter.',
        'body':'## Build voluntary participation\nPause handling or grooming periodically and watch whether the puppy re-engages. Reward calm approach, chin rests, stationing and other predictable start behaviors.\n\n## Keep sessions short\nOne successful nail touch or brush stroke can be more useful than forcing a long session. Stop before the puppy feels trapped or overwhelmed.\n\n## When to get help\nSeek veterinary or qualified behavior support for sudden behavior change, escalating bites, guarding, pain concerns or persistent fear.',
        'estimated_minutes':13,'status':'published',
        'questions':[
            ('What does a cooperative care approach prioritize?',['Finishing every procedure regardless of stress','Voluntary participation and predictable communication','Restraint first','Ignoring body language'],1,'Cooperative care emphasizes communication and voluntary participation.'),
            ('When is professional help especially appropriate?',['Sudden behavior change or escalating bites','Only after punishment fails','Never for puppies','Whenever the puppy plays'],0,'Sudden or escalating behavior warrants medical or behavior-professional assessment.')]
    }
]

def init(db):
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY)')
    db.executescript('''
    CREATE TABLE IF NOT EXISTS academy_courses(
      id INTEGER PRIMARY KEY,
      title TEXT NOT NULL, slug TEXT NOT NULL UNIQUE, stage TEXT NOT NULL,
      summary TEXT NOT NULL, estimated_minutes INTEGER NOT NULL,
      status TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS academy_lessons(
      id INTEGER PRIMARY KEY,
      course INTEGER NOT NULL REFERENCES academy_courses(id) ON DELETE CASCADE,
      position INTEGER NOT NULL, title TEXT NOT NULL, summary TEXT NOT NULL,
      body TEXT NOT NULL, estimated_minutes INTEGER NOT NULL, status TEXT NOT NULL,
      UNIQUE(course,position)
    );
    CREATE TABLE IF NOT EXISTS academy_questions(
      id INTEGER PRIMARY KEY,
      lesson INTEGER NOT NULL REFERENCES academy_lessons(id) ON DELETE CASCADE,
      position INTEGER NOT NULL, prompt TEXT NOT NULL, options_json TEXT NOT NULL,
      answer_index INTEGER NOT NULL, explanation TEXT NOT NULL,
      UNIQUE(lesson,position)
    );''')
    if not db.execute("SELECT 1 FROM settings WHERE key='academy_v9_seeded'").fetchone():
        c=SEED_COURSE
        cid=db.execute('INSERT INTO academy_courses(title,slug,stage,summary,estimated_minutes,status) VALUES(?,?,?,?,?,?)',
                       (c['title'],c['slug'],c['stage'],c['summary'],c['estimated_minutes'],c['status'])).lastrowid
        for l in SEED_LESSONS:
            lid=db.execute('INSERT INTO academy_lessons(course,position,title,summary,body,estimated_minutes,status) VALUES(?,?,?,?,?,?,?)',
                           (cid,l['position'],l['title'],l['summary'],l['body'],l['estimated_minutes'],l['status'])).lastrowid
            for pos,q in enumerate(l['questions'],1):
                db.execute('INSERT INTO academy_questions(lesson,position,prompt,options_json,answer_index,explanation) VALUES(?,?,?,?,?,?)',
                           (lid,pos,q[0],json.dumps(q[1]),q[2],q[3]))
        db.execute("INSERT INTO settings(key) VALUES('academy_v9_seeded')")

def _course_rows(db,published_only=False):
    where="WHERE c.status='published'" if published_only else ''
    return db.execute(f'''SELECT c.*,COUNT(DISTINCT l.id) lessons,
        COALESCE(SUM(CASE WHEN l.status='published' THEN l.estimated_minutes ELSE 0 END),0) lesson_minutes
        FROM academy_courses c LEFT JOIN academy_lessons l ON l.course=c.id {where}
        GROUP BY c.id ORDER BY c.id DESC''').fetchall()

def data(db,published_only=True):
    courses=[dict(r) for r in _course_rows(db,published_only)]
    if published_only:
        lessons=[dict(r) for r in db.execute("SELECT * FROM academy_lessons WHERE status='published' ORDER BY course,position,id")]
    else:
        lessons=[dict(r) for r in db.execute('SELECT * FROM academy_lessons ORDER BY course,position,id')]
    allowed={x['id'] for x in lessons}
    questions=[]
    for r in db.execute('SELECT * FROM academy_questions ORDER BY lesson,position,id'):
        if r['lesson'] not in allowed: continue
        q=dict(r); q['options']=json.loads(q.pop('options_json')); questions.append(q)
    if published_only:
        valid_courses={c['id'] for c in courses}
        lessons=[l for l in lessons if l['course'] in valid_courses]
        valid_lessons={l['id'] for l in lessons}
        questions=[q for q in questions if q['lesson'] in valid_lessons]
    return {'courses':courses,'lessons':lessons,'questions':questions}

def slugify(s):
    s=re.sub(r'[^a-z0-9]+','-',s.lower()).strip('-')
    if not s: raise ValueError('Course slug is required')
    return s[:80]

def save(db,action,d):
    db.execute('PRAGMA foreign_keys=ON')
    if action=='course':
        title=string(d,'title'); slug=slugify(string(d,'slug',False) or title); stage=string(d,'stage'); summary=string(d,'summary'); mins=number(d,'estimated_minutes'); status=string(d,'status')
        if stage not in STAGES or status not in STATUSES or mins<0: raise ValueError('Invalid course fields')
        vals=(title,slug,stage,summary,mins,status)
        if d.get('id'):
            cid=int(d['id'])
            if not db.execute('UPDATE academy_courses SET title=?,slug=?,stage=?,summary=?,estimated_minutes=?,status=? WHERE id=?',(*vals,cid)).rowcount: raise ValueError('Course not found')
        else: cid=db.execute('INSERT INTO academy_courses(title,slug,stage,summary,estimated_minutes,status) VALUES(?,?,?,?,?,?)',vals).lastrowid
        return {'ok':True,'id':cid}
    if action=='lesson':
        cid=int(d['course']);
        if not db.execute('SELECT 1 FROM academy_courses WHERE id=?',(cid,)).fetchone(): raise ValueError('Course not found')
        position=number(d,'position'); title=string(d,'title'); summary=string(d,'summary'); body=string(d,'body'); mins=number(d,'estimated_minutes'); status=string(d,'status')
        if position<1 or mins<0 or status not in STATUSES: raise ValueError('Invalid lesson fields')
        vals=(cid,position,title,summary,body,mins,status)
        if d.get('id'):
            lid=int(d['id'])
            if not db.execute('UPDATE academy_lessons SET course=?,position=?,title=?,summary=?,body=?,estimated_minutes=?,status=? WHERE id=?',(*vals,lid)).rowcount: raise ValueError('Lesson not found')
        else: lid=db.execute('INSERT INTO academy_lessons(course,position,title,summary,body,estimated_minutes,status) VALUES(?,?,?,?,?,?,?)',vals).lastrowid
        return {'ok':True,'id':lid}
    if action=='question':
        lid=int(d['lesson']);
        if not db.execute('SELECT 1 FROM academy_lessons WHERE id=?',(lid,)).fetchone(): raise ValueError('Lesson not found')
        position=number(d,'position'); prompt=string(d,'prompt'); explanation=string(d,'explanation',False)
        opts=d.get('options')
        if isinstance(opts,str): opts=[x.strip() for x in opts.split('\n') if x.strip()]
        if not isinstance(opts,list) or len(opts)<2 or len(opts)>8: raise ValueError('Provide 2 to 8 answer options')
        opts=[str(x).strip() for x in opts]
        if any(not x for x in opts): raise ValueError('Answer options cannot be blank')
        answer=int(d.get('answer_index',-1))
        if position<1 or answer<0 or answer>=len(opts): raise ValueError('Invalid question position or correct answer')
        vals=(lid,position,prompt,json.dumps(opts),answer,explanation)
        if d.get('id'):
            qid=int(d['id'])
            if not db.execute('UPDATE academy_questions SET lesson=?,position=?,prompt=?,options_json=?,answer_index=?,explanation=? WHERE id=?',(*vals,qid)).rowcount: raise ValueError('Question not found')
        else: qid=db.execute('INSERT INTO academy_questions(lesson,position,prompt,options_json,answer_index,explanation) VALUES(?,?,?,?,?,?)',vals).lastrowid
        return {'ok':True,'id':qid}
    if action=='delete_course':
        db.execute('DELETE FROM academy_courses WHERE id=?',(int(d['id']),)); return {'ok':True}
    if action=='delete_lesson':
        db.execute('DELETE FROM academy_lessons WHERE id=?',(int(d['id']),)); return {'ok':True}
    if action=='delete_question':
        db.execute('DELETE FROM academy_questions WHERE id=?',(int(d['id']),)); return {'ok':True}
    raise ValueError('Unknown academy action')

def workbook(db,course_id):
    course=db.execute("SELECT * FROM academy_courses WHERE id=? AND status='published'",(course_id,)).fetchone()
    if not course: raise ValueError('Course not found')
    lessons=db.execute("SELECT * FROM academy_lessons WHERE course=? AND status='published' ORDER BY position",(course_id,)).fetchall()
    out=[f"# {course['title']} — Workbook",'',course['summary'],'',f"Estimated learning time: {course['estimated_minutes']} minutes plus practice.",'','Use this workbook for personal educational practice. It is not veterinary or individualized behavior advice.','']
    for l in lessons:
        out += [f"## Lesson {l['position']}: {l['title']}",'',l['summary'],'',l['body'],'','### Reflection','','1. What did you notice in your dog or routine that connects to this lesson?','','2. What is one change you will test this week?','','3. What result will tell you the change is helping?','']
        qs=db.execute('SELECT * FROM academy_questions WHERE lesson=? ORDER BY position',(l['id'],)).fetchall()
        if qs:
            out += ['### Knowledge check','']
            for q in qs:
                out.append(f"{q['position']}. {q['prompt']}")
                for i,opt in enumerate(json.loads(q['options_json'])):
                    out.append(f"   - [ ] {chr(65+i)}. {opt}")
                out.append('')
    out += ['## Practice log','', '| Date | Skill practiced | What happened | Next adjustment |','|---|---|---|---|','| | | | |','| | | | |','| | | | |','']
    return '\n'.join(out), slugify(course['title'])+'-workbook.md'
