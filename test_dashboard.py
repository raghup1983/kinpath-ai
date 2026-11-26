"""Regression tests for v1.1, using only bundled fictional inputs."""
from fastapi.testclient import TestClient
from app import app
from copy import deepcopy
import json
with TestClient(app) as c:
    scenarios=c.get('/api/v1/scenarios').json()
    fixtures={s['id']:c.get('/api/v1/scenarios/'+s['id']).json() for s in scenarios}
    def report(f):
        r=c.post('/api/v1/counsellor-report',json=f); assert r.status_code==200,r.text; return r.json()
    rs={k:report(f) for k,f in fixtures.items()}
    base=rs['baseline']; d=base['dashboard']; single=rs['single_caregiver']; low=rs['limited_budget']; shift=rs['career_shift']; well=rs['wellbeing']
    old=c.post('/api/v1/recommend',json=fixtures['baseline']).json()
    def count(r): return sum(sum(v.values()) for v in r['dashboard']['gap_by_caregiver'].values())
    def no_details(r): return not r['candidates'] and not r['dashboard']['career_fits'] and not r['dashboard']['gap_by_caregiver']
    checks={
      'five_scenarios':len(fixtures)==5,
      'unknown_scenario':c.get('/api/v1/scenarios/invalid').status_code==404,
      'baseline_fixture_unchanged':fixtures['baseline']==c.get('/api/v1/demo').json(),
      'original_api_unchanged':{k:v for k,v in base.items() if k!='dashboard'}==old,
      'baseline_scores':[x['common_ground_score'] for x in base['candidates']]==[.8291,.7973,.7852],
      'candidate_fit_alignment':all(x['career']==y['career'] and x['common_ground']==y['common_ground_score'] for x,y in zip(d['career_fits'],base['candidates'])) and len(d['career_fits'])==3,
      'individual_score_bounds':all(0<=v<=1 for x in d['career_fits'] for v in [x['student'],x['common_ground'],*x['caregivers'].values()]),
      'both_caregiver_scores':all(set(x['caregivers'])=={'mother','father'} for x in d['career_fits']),
      'aggregate_counts':count(base)==26 and all(sum(v.values())==13 for v in d['gap_by_caregiver'].values()),
      'gap_totals_match':all(sum(v.get(g['gap'],0) for v in d['gap_by_caregiver'].values())==g['count'] for g in base['gap_actions']),
      'parent_difference_count':d['caregiver_differences']==3,
      'career_shift':shift['candidates'][0]['career']=='Chartered accountancy',
      'single_caregiver':count(single)==13 and all(set(x['caregivers'])=={'mother'} for x in single['dashboard']['career_fits']) and single['dashboard']['caregiver_differences'] is None,
      'budget_candidates':len(low['candidates'])==3 and all(x['estimated_cost_lakh_inr_prototype']<=5 for x in low['candidates']) and low['dashboard']['blocked_count']>0,
      'wellbeing_gate':well['status']=='human_review_required' and no_details(well) and 'wellbeing' in well['opening'],
      'consent_gate':no_details(report({'counselee':{'consent':False},'teen':'bad'})),
      'insufficient_gate':no_details(report({'counselee':{'consent':True},'teen':{'answers':[]}})),
      'aggregate_only':all(set(x)=={'career','student','caregivers','common_ground'} for x in d['career_fits']) and not any(k in json.dumps(d) for k in ['option_index','mirror_id','preferred_pathways','answer_en']),
      'repeatable':report(fixtures['baseline'])==base,
      'no_cache':c.post('/api/v1/counsellor-report',json=fixtures['baseline']).headers['cache-control']=='no-store',
      'invalid_payload':c.post('/api/v1/counsellor-report',json={'counselee':{'consent':True},'teen':{'answers':[{'id':'bad','option_index':0}]}}).status_code==422,
      'cross_origin_rejected':c.post('/api/v1/counsellor-report',json=fixtures['baseline'],headers={'origin':'https://example.org'}).status_code==403,
    }
    print(json.dumps(checks,indent=2)); assert all(checks.values()),checks
    for k,r in rs.items():print(k,r['status'],[(x['career'],x['common_ground_score']) for x in r['candidates']])
    print(f'All {len(checks)} dashboard checks passed.')
