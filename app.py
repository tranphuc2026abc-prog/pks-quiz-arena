import asyncio, json, time, os
from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse

BASE=Path(__file__).parent
app=FastAPI(title="PKS QUIZ ARENA")
Q=json.loads((BASE/'questions.json').read_text(encoding='utf8'))
PIN=os.getenv('PKS_ADMIN_PIN','246810')
CODES=os.getenv('PKS_TEAM_CODES','1011,2022,3033,4044,5055,6066').split(',')
if len(CODES)!=6 or len(set(CODES))!=6: raise RuntimeError("PKS_TEAM_CODES phải gồm 6 mã khác nhau")
lock=asyncio.Lock()
clients={}

def initial():
    return dict(round=1,index=0,phase='idle',deadline=0,scores=[0]*6,answers={},buzz=[],mode='lock',turn=0,blocked=[],tiles=[],used=[],revealed=False,log=[],eligible=list(range(6)),kind='question',duration=20)

S=initial()
if (BASE/'state.json').exists():
    try:
        S.update(json.loads((BASE/'state.json').read_text(encoding='utf8')))
        S['phase']='closed'
        S['deadline']=0
    except (OSError,ValueError): S=initial()

def question():
    return Q[str(S['round'])][S['index']]

def save():
    p=BASE/'state.tmp'
    p.write_text(json.dumps(S,ensure_ascii=False),encoding='utf8')
    p.replace(BASE/'state.json')

def view(role,team):
    q=question()
    d={k:v for k,v in S.items() if k not in ('answers','log')}
    d['question']={k:v for k,v in q.items() if k not in ('correct','guide','keyword')}
    d['now']=time.time()
    d['submitted']=list(S['answers'])
    d['mine']=S['answers'].get(str(team)) if role=='team' else None
    d['role']=role
    d['team']=team
    if role=='admin' or S['revealed']:
        d['question']={k:v for k,v in q.items() if role=='admin' or k!='keyword'}
        d['answers']=S['answers']
    if role=='admin': d['log']=S['log'][-15:]
    if S['round'] in (2,3) and S['phase']=='idle' and role!='admin': d['question']={}
    return d

async def broadcast():
    for ws,(role,team) in list(clients.items()):
        try: await asyncio.wait_for(ws.send_json(view(role,team)),1)
        except Exception: clients.pop(ws,None)

def close():
    S.update(phase='closed',deadline=0)

def score(team,points):
    S['scores'][team]+=points
    S['log'].append(f'Đội {team+1}: {points:+d} điểm')

def reset_lot():
    S.update(phase='idle',deadline=0,answers={},buzz=[],revealed=False,eligible=list(range(6)),kind='question')

@app.get('/health')
def health(): return {'ok':True}

@app.get('/')
def home(): return FileResponse(BASE/'index.html')

@app.get('/results')
def results(pin:str=''):
    if pin!=PIN: return JSONResponse({'error':'Sai PIN'},403)
    return JSONResponse(S)

@app.websocket('/ws')
async def socket(ws:WebSocket):
    await ws.accept()
    try:
        auth=await ws.receive_json()
        role=auth.get('role')
        team=int(auth.get('team',-1))
        code=str(auth.get('code',''))
        if not (role=='screen' or role=='admin' and code==PIN or role=='team' and 0<=team<6 and code==CODES[team]):
            await ws.send_json({'error':'Sai mã truy cập'})
            await ws.close()
            return
        async with lock:
            clients[ws]=(role,team)
            await ws.send_json(view(role,team))
        while True:
            m=await ws.receive_json()
            a=m.get('action')
            async with lock:
                if S['deadline'] and time.time()>=S['deadline']: close()
                if role=='admin':
                    if a=='reset':
                        S.clear()
                        S.update(initial())
                    elif a=='round':
                        r=int(m['value'])
                        if r in (1,2,3):
                            S.update(round=r,index=0,turn=0,tiles=[],used=[],blocked=[])
                            reset_lot()
                    elif a=='next':
                        if S['round']==1 and S['revealed'] and S['index']<len(Q['1'])-1:
                            S['index']+=1
                            reset_lot()
                        elif S['round']!=1:
                            S['turn']=(S['turn']+1)%6
                            reset_lot()
                    elif a=='turn':
                        S['turn']=int(m['value'])%6
                    elif a=='open':
                        if S['phase']=='idle':
                            S['duration']=max(1,min(600,int(m.get('duration',20))))
                            S['phase']='open'
                            S['deadline']=time.time()+S['duration']
                            S['eligible']=[S['turn']] if S['round'] in (2,3) else list(range(6))
                    elif a=='close': close()
                    elif a=='reveal':
                        if not S['revealed']:
                            close()
                            S['revealed']=True
                            if S['round']==1:
                                for t,v in S['answers'].items():
                                    if v['answer']==question()['correct']:
                                        score(int(t),int(Q['settings']['correct_points']))
                    elif a=='buzzopen':
                        S.update(phase='buzz',buzz=[],mode=m.get('mode','lock'),kind=m.get('kind','question'),deadline=time.time()+max(1,min(600,int(m.get('duration',20)))))
                        S['eligible']=[i for i in range(6) if i not in S['blocked']] if S['kind']=='keyword' else [i for i in range(6) if i!=S['turn']]
                    elif a=='score':
                        score(int(m['team'])%6,max(-1000,min(1000,int(m['points']))))
                    elif a=='tile' and S['round']==2:
                        if S['index'] not in S['tiles']: S['tiles'].append(S['index'])
                    elif a=='block':
                        t=int(m['team'])%6
                        if t not in S['blocked']: S['blocked'].append(t)
                elif role=='team':
                    if a=='answer' and S['round']==1 and S['phase']=='open' and str(team) not in S['answers'] and m.get('value') in ('A','B','C','D'):
                        S['answers'][str(team)]={'answer':m['value'],'seconds':round(time.time()-(S['deadline']-S['duration']),3)}
                    elif a=='buzz' and S['phase']=='buzz' and team in S['eligible'] and team not in S['buzz']:
                        S['buzz'].append(team)
                        if S['mode']=='lock': close()
                    elif a=='pick' and S['round'] in (2,3) and S['phase']=='idle' and team==S['turn']:
                        i=int(m['value'])
                        used=S['used'] if S['round']==3 else S['tiles']
                        if 0<=i<len(Q[str(S['round'])]) and i not in used:
                            S['index']=i
                            S['phase']='open'
                            S['eligible']=[team]
                            S['duration']=180 if S['round']==3 else 30
                            S['deadline']=time.time()+S['duration']
                            if S['round']==3: S['used'].append(i)
                save()
                await broadcast()
    except (WebSocketDisconnect,ValueError,KeyError,TypeError): pass
    finally: clients.pop(ws,None)

@app.on_event('startup')
async def start():
    async def tick():
        while True:
            await asyncio.sleep(.25)
            async with lock:
                if S['deadline'] and time.time()>=S['deadline']:
                    close()
                    save()
                    await broadcast()
    asyncio.create_task(tick())
