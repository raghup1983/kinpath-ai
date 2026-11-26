"""HTTP integration tests against actual packaged inference. Fictional data only."""
from copy import deepcopy
from fastapi.testclient import TestClient
from app import app, AI
import json, re

with TestClient(app) as c:
    h=c.get('/api/v1/health'); bank=c.get('/api/v1/assessment'); d=c.get('/api/v1/demo'); fixture=d.json()
    r=c.post('/api/v1/recommend',json=fixture); result=r.json()
    expected=json.loads((AI/'samples/stage6_inference_output.json').read_text(encoding='utf-8'))
    def post(x): return c.post('/api/v1/recommend',json=x)
    def change(role,qid,opt):
        x=deepcopy(fixture); next(a for a in x[role]['answers'] if a['id']==qid)['option_index']=opt; return x
    bad=change('teen','t_weather',4)
    dup=deepcopy(fixture); dup['teen']['answers'].append(dup['teen']['answers'][0])
    single=deepcopy(fixture); single.pop('father')
    well=change('teen','t_sleep',2); next(a for a in well['teen']['answers'] if a['id']=='t_energy')['option_index']=3
    low=change('mother','p_budget',0)
    private=deepcopy(fixture); private['counselee']['name']='PRIVATE_SENTINEL'
    unknown=deepcopy(fixture); unknown['teen']['answers'][0]['id']='bad_question'
    badpref=deepcopy(fixture); badpref['teen']['preferred_pathways']=['invalid']
    q=bank.json(); root=c.get('/')
    checks={
        'health_ready':h.status_code==200 and h.json()['pathways']==24,
        'web_home':root.status_code==200 and 'Fictional data only' in root.text,
        'static_assets':all(c.get('/static/'+p).status_code==200 for p in ['style.css','app.js']),
        'assessment_counts':[len(q['questions'][r]) for r in ('teen','mother','father')]==[20,19,19],
        'assessment_no_unresolved_template':not re.search(r'\{[a-z]+\}',json.dumps(q)),
        'assessment_no_scoring_tags':all(set(a)=={'id','prompt','options'} for v in q['questions'].values() for a in v),
        'demo_matches_stage6':r.status_code==200 and result==expected,
        'model_comparisons':result['model_diagnostics']['ready_pairs']==26,
        'consent_gate':post({'counselee':{'consent':False},'teen':'bad'}).json()['status']=='consent_required',
        'strict_index':post(bad).status_code==422,
        'duplicate_answer':post(dup).status_code==422,
        'unknown_question':post(unknown).status_code==422,
        'unknown_preference':post(badpref).status_code==422,
        'single_caregiver':post(single).json()['status'] in ('provisional_shortlist','exploration_only','no_feasible_candidate'),
        'insufficient_answers':post({'counselee':{'consent':True},'teen':{'answers':[]}}).json()['status']=='insufficient_answers',
        'wellbeing_gate':post(well).json()['status']=='human_review_required' and not post(well).json()['candidates'],
        'budget_gate':all(p['estimated_cost_lakh_inr_prototype']<=5 for p in post(low).json()['candidates']),
        'no_private_fields':post(private).status_code==422 and 'PRIVATE_SENTINEL' not in post(private).text,
        'no_cache':r.headers['cache-control']=='no-store',
        'cross_origin_rejected':c.post('/api/v1/recommend',json=fixture,headers={'origin':'https://example.org'}).status_code==403,
        'size_limit':c.post('/api/v1/recommend',content='x'*100001,headers={'content-type':'application/json'}).status_code==413,
        'content_type':c.post('/api/v1/recommend',content='{}').status_code==415,
        'invalid_json':c.post('/api/v1/recommend',content='{',headers={'content-type':'application/json'}).status_code==422,
        'repeatable':post(fixture).json()==result,
        'openapi':c.get('/openapi.json').status_code==200,
    }
    print(json.dumps(checks,indent=2)); assert all(checks.values()),checks
    print(f'All {len(checks)} HTTP integration checks passed.')
