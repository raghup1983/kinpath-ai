"""Offline integration tests for the consolidated capstone upgrade."""
import os, json, copy
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from cloud_app import app
os.environ['DEMO_USER']='reviewer';os.environ['DEMO_PASSWORD']='test-only-not-a-deployment-secret'
auth=('reviewer',os.environ['DEMO_PASSWORD']); checks=[]
def check(name, result):
    assert result,name
    checks.append(name);print('PASS',name)
with patch.dict(os.environ,{'OPENAI_API_KEY':'mock-only'}), TestClient(app) as c:
    def post(f,**kw):return c.post('/api/v1/simulation-report',auth=auth,json={'fictional':True,'family':f},**kw)
    def ask(f,q='explain',h=()):return c.post('/api/v1/simulation-mediation',auth=auth,json={'fictional':True,'family':f,'question_id':q,'history':list(h)})
    base=c.get('/api/v1/scenarios/baseline',auth=auth).json()
    for sid in ('baseline','career_shift','single_caregiver','limited_budget','wellbeing'):
        f=c.get('/api/v1/scenarios/'+sid,auth=auth).json()
        check('editable simulation parity '+sid,post(f).json()==c.post('/api/v1/demo-report/'+sid,auth=auth).json())
    check('auth required',c.post('/api/v1/simulation-report',json={'fictional':True,'family':base}).status_code==401)
    check('fictional declaration required',c.post('/api/v1/simulation-report',auth=auth,json={'fictional':False,'family':base}).status_code==422)
    check('cross origin denied',post(base,headers={'Origin':'https://other.example'}).status_code==403)
    f=copy.deepcopy(base);f['teen']['preferred_pathways']=['Chartered accountancy'];check('edited preference changes ranking',post(f).json()['candidates'][0]['career']=='Chartered accountancy')
    f=copy.deepcopy(base);f['counselee']['consent']=False;check('consent safety',post(f).json()['status']=='consent_required')
    f=copy.deepcopy(base);f['teen']['answers']=[];check('incomplete response gate',post(f).json()['status']=='insufficient_answers')
    f=copy.deepcopy(base);f['teen']['name']='example';check('extra personal field refused',post(f).status_code==422)
    f=copy.deepcopy(base);f['teen']['answers'].append(f['teen']['answers'][0]);check('duplicate answer refused',post(f).status_code==422)
    f=copy.deepcopy(base);f['teen']['answers'][0]['option_index']=4;check('invalid option refused',post(f).status_code==422)
    f=copy.deepcopy(base);f['teen']['answers'][0]['id']='unknown';check('invalid question refused',post(f).status_code==422)
    check('request size bounded',c.post('/api/v1/simulation-report',auth=auth,content=b'x'*25000,headers={'Content-Type':'application/json'}).status_code==413)
    m=c.get('/api/v1/career-intelligence',auth=auth).json();check('30 unique cards',len(m['cards'])==len({x['id'] for x in m['cards']})==30)
    check('24 scored plus 6 unranked',sum(x['ranked'] for x in m['cards'])==24)
    check('role salary and demand not invented',all('Not verified' in x['salary'] and 'Not verified' in x['demand'] for x in m['cards']))
    check('market sources linked',len(m['sources'])==5 and all(set(x['source_ids'])<={s['id'] for s in m['sources']} for x in m['cards']))
    check('free text rejected',ask(base,'arbitrary text').status_code==422)
    check('history bounded',ask(base,'explain',['budget']*4).status_code==422)
    captured=[]
    def mock(url,headers,json,timeout):
        ctx=__import__('json').loads(json['input']);captured.append(ctx)
        result={'answer':'Discuss the shortlist and verify evidence.','next_steps':['Check course criteria.'],'source_ids':[ctx['evidence'][0]['id']],'limitations':'Prototype only.'}
        return httpx.Response(200,json={'status':'completed','model':'mock-model','output':[{'type':'message','content':[{'type':'output_text','text':__import__('json').dumps(result)}]}]},request=httpx.Request('POST',url))
    with patch('genai.httpx.post',side_effect=mock) as provider:
        f=c.get('/api/v1/scenarios/wellbeing',auth=auth).json();check('wellbeing blocks provider',ask(f).json()['mode']=='human_review' and provider.call_count==0)
        check('first AI turn',ask(base).json()['mode']=='live_llm')
        c.app.state.rag.last_call=0
        check('second contextual turn',ask(base,'budget',['explain']).json()['mode']=='live_llm')
        check('previous turn grounded server-side',len(captured[-1]['prior_ai_turns'])==1 and len(captured[-1]['prior_questions'])==1)
        check('market evidence added',any(e['id']=='MARKET-PLFS-2025' for e in captured[-1]['evidence']))
        check('no raw answers sent',all('option_index' not in json.dumps(x) and 'preferred_pathways' not in json.dumps(x) for x in captured))
        check('duplicate conversation cached',ask(base,'budget',['explain']).json()['mode']=='cached_live_llm' and provider.call_count==2)
print(f'{len(checks)}/{len(checks)} v1.4 integration checks passed. Provider mocked.')
