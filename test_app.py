import asyncio
from fastapi.testclient import TestClient
from app import app, S, initial

def test_health():
    with TestClient(app) as c:
        assert c.get('/health').json()=={'ok': True}
        assert c.get('/').status_code==200

def test_six_teams_and_lock():
    S.clear(); S.update(initial())
    with TestClient(app) as c, c.websocket_connect('/ws') as admin, c.websocket_connect('/ws') as a, c.websocket_connect('/ws') as b:
        admin.send_json({'role':'admin','team':-1,'code':'246810'}); admin.receive_json()
        a.send_json({'role':'team','team':0,'code':'1011'}); a.receive_json()
        b.send_json({'role':'team','team':1,'code':'2022'}); b.receive_json()
        admin.send_json({'action':'buzzopen','mode':'lock','kind':'keyword','duration':20})
        admin.receive_json(); a.receive_json(); b.receive_json()
        a.send_json({'action':'buzz'}); a.receive_json()
        b.receive_json(); admin.receive_json()
        b.send_json({'action':'buzz'}); b.receive_json()
        assert S['buzz']==[0] and S['phase']=='closed'
