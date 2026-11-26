"""Offline integration checks: HTTP calls are mocked; no API credits used."""
import os, json
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from cloud_app import app

os.environ['DEMO_USER']='reviewer'
os.environ['DEMO_PASSWORD']='test-only-not-a-deployment-secret'
auth=('reviewer',os.environ['DEMO_PASSWORD'])
url='/api/v1/ai-mediation/baseline/explain'
checks=[]
def check(label,condition):
    assert condition,label
    checks.append(label); print('PASS',label)
with patch.dict(os.environ,{'OPENAI_API_KEY':''}), TestClient(app) as c:
    check('unauthenticated endpoint blocked',c.post(url).status_code==401)
    check('five preset questions',len(c.get('/api/v1/ai-questions',auth=auth).json())==5)
    check('unknown question rejected',c.post('/api/v1/ai-mediation/baseline/nope',auth=auth).status_code==400)
    check('unknown scenario rejected',c.post('/api/v1/ai-mediation/nope/explain',auth=auth).status_code==404)
    check('request body rejected',c.post(url,auth=auth,json={'text':'private'}).status_code==400)
    check('query text rejected',c.post(url+'?q=private',auth=auth).status_code==400)
    check('cross origin blocked',c.post(url,auth=auth,headers={'Origin':'https://other.example'}).status_code==403)
    r=c.post(url,auth=auth).json();check('missing key fallback',r['mode']=='retrieval_only' and bool(r['sources']))
    check('wellbeing gate',c.post('/api/v1/ai-mediation/wellbeing/explain',auth=auth).json()['mode']=='human_review')

with patch.dict(os.environ,{'OPENAI_API_KEY':'mock-only'}), TestClient(app) as c:
    captured=[]
    def mock(url,headers,json,timeout):
        captured.append(json)
        ctx=__import__('json').loads(json['input']); ids=[d['id'] for d in ctx['evidence']]
        result={'answer':'Discuss provisional pathways and verify admission requirements.','next_steps':['Check eligibility with the institution.'],'source_ids':ids[:1],'limitations':'Heuristic scores only.'}
        return httpx.Response(200,json={'status':'completed','model':'mock-model','output':[{'type':'message','content':[{'type':'output_text','text':__import__('json').dumps(result)}]}]},request=httpx.Request('POST',url))
    with patch('genai.httpx.post',side_effect=mock) as provider:
        check('wellbeing does not call provider',c.post('/api/v1/ai-mediation/wellbeing/explain',auth=auth).json()['mode']=='human_review' and provider.call_count==0)
        r=c.post(url,auth=auth).json(); check('mocked provider response and citation',r['mode']=='live_llm' and len(r['sources'])==1)
        check('cache prevents duplicate provider charges',c.post(url,auth=auth).json()['mode']=='cached_live_llm' and provider.call_count==1)
        ctx=json.loads(captured[0]['input']); check('only aggregate fields sent',set(ctx)=={'question','status','candidates','gap_summary','caregiver_discussion_required','limitations','evidence'} and 'answers' not in captured[0]['input'])
        check('storage disabled and output capped',captured[0]['store'] is False and captured[0]['max_output_tokens']==850)
    c.app.state.rag.last_call=0
    def bad(*args,**kwargs):
        r=mock(*args,**kwargs); d=r.json(); p=d['output'][0]['content'][0]; data=json.loads(p['text']); data['source_ids']=['invented-source']; p['text']=json.dumps(data)
        return httpx.Response(200,json=d,request=httpx.Request('POST',args[0]))
    with patch('genai.httpx.post',side_effect=bad):
        check('invented citation rejected',c.post('/api/v1/ai-mediation/baseline/evidence',auth=auth).json()['mode']=='retrieval_only')
    c.app.state.rag.last_call=0
    with patch('genai.httpx.post',side_effect=httpx.ConnectError('mock outage')):
        check('provider failure fallback',c.post('/api/v1/ai-mediation/baseline/mediate',auth=auth).json()['mode']=='retrieval_only')
    c.app.state.rag.calls=30
    with patch('genai.httpx.post') as provider:
        check('process request ceiling enforced',c.post('/api/v1/ai-mediation/baseline/budget',auth=auth).json()['mode']=='retrieval_only' and provider.call_count==0)
print(f'{len(checks)}/{len(checks)} offline RAG checks passed. Live provider not tested.')
