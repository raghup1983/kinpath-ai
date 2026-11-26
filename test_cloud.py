import os
os.environ['DEMO_USER']='reviewer'
os.environ['DEMO_PASSWORD']='test-only-not-a-deployment-secret'
from fastapi.testclient import TestClient
from cloud_app import app
from app import app as local_app
with TestClient(app) as c, TestClient(local_app) as local:
    auth=('reviewer',os.environ['DEMO_PASSWORD'])
    assert c.get('/healthz').json()=={'status':'ready'}
    assert c.get('/').status_code==401
    assert c.get('/static/app.js').status_code==401
    assert c.get('/api/v1/scenarios').status_code==401
    assert c.post('/api/v1/demo-report/baseline').status_code==401
    assert c.get('/',auth=('reviewer','wrong')).status_code==401
    assert c.get('/',auth=auth).status_code==200
    assert c.get('/api/v1/assessment',auth=auth).status_code==200
    fixtures=c.get('/api/v1/scenarios',auth=auth).json();assert len(fixtures)==5
    for f in fixtures:
        sid=f['id']; data=c.get('/api/v1/scenarios/'+sid,auth=auth).json()
        expected=local.post('/api/v1/counsellor-report',json=data).json()
        r=c.post('/api/v1/demo-report/'+sid,auth=auth);assert r.status_code==200 and r.json()==expected
        print(sid,r.json()['status'])
    assert c.post('/api/v1/demo-report/baseline',auth=auth,json={'personal':'example'}).status_code==400
    assert c.post('/api/v1/recommend',auth=auth,json={}).status_code==404
    assert c.post('/api/v1/counsellor-report',auth=auth,json={}).status_code==404
    assert c.post('/api/v1/demo-report/not-found',auth=auth).status_code==404
    assert c.post('/api/v1/demo-report/baseline',auth=auth,headers={'Origin':'https://other.example'}).status_code==403
    assert c.get('/',auth=auth,headers={'Host':'bad.example'}).status_code==400
    assert c.get('/',auth=auth).headers['Cache-Control']=='no-store'
    print('All hosted demo assertions passed (22 including five scenario parity checks).')
