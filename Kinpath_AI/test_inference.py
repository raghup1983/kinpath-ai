"""Standalone integration tests using fictional data only. Run: python test_inference.py"""
from pathlib import Path
from copy import deepcopy
import json, subprocess, sys
from inference import KinpathInference

ROOT=Path(__file__).resolve().parent
app=KinpathInference(ROOT)
fixture=json.loads((ROOT/'samples'/'stage4_family_input.json').read_text())
expected=json.loads((ROOT/'samples'/'stage5_mediation_output.json').read_text())
report=app.predict(fixture)
def change(role,qid,option):
    s=deepcopy(fixture)
    next(a for a in s[role]['answers'] if a['id']==qid)['option_index']=option
    return s

def rejected(s):
    try: app.predict(s)
    except (ValueError,KeyError,TypeError): return True
    return False

single=deepcopy(fixture); single.pop('father')
private=deepcopy(fixture); private['counselee']['name']='PRIVATE_TEST_NAME'; private['teen']['answers'][0]['answer_en']='PRIVATE_TEST_ANSWER'; private['teen']['transcript']='PRIVATE_TEST_TRANSCRIPT'
sparse={'counselee':{'consent':True},'teen':{'answers':[]}}
well=change('teen','t_sleep',2); next(a for a in well['teen']['answers'] if a['id']=='t_energy')['option_index']=3
invalid=change('teen','t_weather',8)
duplicate=deepcopy(fixture); duplicate['teen']['answers'].append(duplicate['teen']['answers'][0])
low=change('mother','p_budget',0)
gender=deepcopy(fixture); gender['counselee']['gender']='arbitrary'
cli=subprocess.run([sys.executable,str(ROOT/'inference.py'),'--input',str(ROOT/'samples'/'stage4_family_input.json')],capture_output=True,text=True)
checks={
 'standalone_status':report['status']=='provisional_shortlist',
 'same_stage5_report':{k:v for k,v in report.items() if k!='model_diagnostics'}==expected,
 'three_candidates':len(report['candidates'])==3,
 'model_used':report['model_diagnostics']['ready_pairs']==26,
 'rule_authority':report['model_diagnostics']['policy'].startswith('Rule labels'),
 'consent_before_response_parsing':app.predict({'counselee':{'consent':False},'teen':'invalid'})['status']=='consent_required',
 'consent_no_candidates':not app.predict({})['candidates'],
 'sparse_gate':app.predict(sparse)['status']=='insufficient_answers',
 'wellbeing_gate':app.predict(well)['status']=='human_review_required' and not app.predict(well)['candidates'],
 'single_parent':app.predict(single)['status'] in ('provisional_shortlist','exploration_only','no_feasible_candidate'),
 'invalid_answer_rejected':rejected(invalid),
 'duplicate_answer_rejected':rejected(duplicate),
 'budget_screen':all(c['estimated_cost_lakh_inr_prototype']<=5 for c in app.predict(low)['candidates']),
 'gender_invariance':app.predict(gender)==report,
 'private_metadata_ignored':app.predict(private)==report and 'PRIVATE_TEST' not in json.dumps(app.predict(private)),
 'deterministic':app.predict(fixture)==report,
 'known_citations':all(e['id'] in {d['id'] for d in app.index.docs} for c in report['candidates'] for e in c['route_evidence']),
 'cli_roundtrip':cli.returncode==0 and json.loads(cli.stdout)==report,
 'json_serialization':bool(json.dumps(report,allow_nan=False)),
}
assert all(checks.values()),checks
if __name__=='__main__':
    print(json.dumps(checks,indent=2)); print(f'All {len(checks)} Stage 6 checks passed.')
