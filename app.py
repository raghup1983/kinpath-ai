"""Local-only Kinpath capstone demo. Fictional data only; not a production service."""
from contextlib import asynccontextmanager
from pathlib import Path
import json, sys, re
from copy import deepcopy
from collections import Counter
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, ValidationError

ROOT=Path(__file__).resolve().parent
AI=ROOT/'Kinpath_AI'
sys.path.insert(0,str(AI))
from inference import KinpathInference
ROLES=('teen','mother','father')

class StrictModel(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
class Consent(StrictModel):
    consent:StrictBool=False
class Answer(StrictModel):
    id:str=Field(min_length=1,max_length=100)
    option_index:StrictInt=Field(ge=0,le=3)
class Voice(StrictModel):
    answers:list[Answer]=Field(default_factory=list,max_length=100)
    preferred_pathways:list[str]=Field(default_factory=list,max_length=3)
class Family(StrictModel):
    counselee:Consent
    teen:Voice|None=None
    mother:Voice|None=None
    father:Voice|None=None

@asynccontextmanager
async def lifespan(app):
    app.state.engine=KinpathInference(AI)
    app.state.fixture=json.loads((AI/'samples/stage4_family_input.json').read_text(encoding='utf-8'))
    yield

app=FastAPI(title='Kinpath Common Ground Engine — Local Demo',version='1.1.0',lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=['localhost','127.0.0.1','[::1]','testserver'])
@app.middleware('http')
async def headers(request,call_next):
    response=await call_next(request)
    response.headers['Cache-Control']='no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers['X-Frame-Options']='DENY'
    if not request.url.path.startswith(('/docs','/redoc')):
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    return response

@app.get('/api/v1/health')
def health(request:Request):
    e=request.app.state.engine
    return {'status':'ready','model':e.metadata['selected_model'],'pathways':len(e.engine.paths),'evidence_documents':len(e.index.docs),'mode':'fictional_local_demo','sklearn_version':e.metadata['sklearn_version']}

@app.get('/api/v1/assessment')
def assessment(request:Request):
    e=request.app.state.engine
    result={r:[] for r in ROLES}
    replacements={'years':'10','age':'about 25','teenname':'the student','career':'a career of their own choosing','moment':'a family gathering','city':'your city','subject':'a subject they enjoy'}
    for role in ROLES:
        for q in e.engine.bank.values():
            if q.get('dyn') or q['track']!=('teen' if role=='teen' else 'parent'): continue
            for parent in q.get('per',[None]):
                def render(s):
                    vals={**replacements,'parent':('your '+parent) if parent else 'your parent'}
                    return re.sub(r'\{(\w+)\}',lambda m:vals.get(m.group(1),m.group(0)),s)
                result[role].append({'id':q['id']+('__'+parent if parent else ''),'prompt':render(q['stems'][0]),'options':[{'index':i,'text':render(o['t'])} for i,o in enumerate(q['opts'])]})
    return {'questions':result,'pathways':[p['n'] for p in e.engine.paths],'scope':'English static assessment for fictional demo; adaptive probes not included.'}

@app.get('/api/v1/demo')
def demo(request:Request):
    return request.app.state.fixture

SCENARIOS = {
    'baseline': ('Baseline family', 'Two caregivers; technology preferences.'),
    'career_shift': ('Career preference shift', 'Student chooses chartered accountancy.'),
    'single_caregiver': ('One caregiver', 'Student and mother / guardian.'),
    'limited_budget': ('Limited budget', 'Both caregivers state a budget of up to ₹5 lakh.'),
    'wellbeing': ('Human review required', 'Fictional wellbeing responses trigger the safety gate.'),
}

@app.get('/api/v1/scenarios')
def scenarios():
    return [{'id':k,'title':v[0],'description':v[1]} for k,v in SCENARIOS.items()]

@app.get('/api/v1/scenarios/{scenario_id}')
def scenario(scenario_id:str, request:Request):
    if scenario_id not in SCENARIOS: raise HTTPException(404,'Unknown fictional scenario')
    f=deepcopy(request.app.state.fixture)
    def change(role, qid, opt):
        next(a for a in f[role]['answers'] if a['id']==qid)['option_index']=opt
    if scenario_id=='career_shift': f['teen']['preferred_pathways']=['Chartered accountancy']
    if scenario_id=='single_caregiver':
        f.pop('father'); f['teen']['answers']=[a for a in f['teen']['answers'] if a['id']!='t_parentview__father']
    if scenario_id=='limited_budget':
        for role in ('mother','father'): change(role,'p_budget',0)
    if scenario_id=='wellbeing':
        change('teen','t_sleep',3); change('teen','t_energy',3)
    return f

SAFETY_MESSAGES={
    'human_review_required':'Pause career recommendations. The fictional assessment triggered a wellbeing review flag; a counsellor should check in privately before continuing. This is not a diagnosis.',
    'consent_required':'Simulated guardian consent is required before assessment processing.',
    'insufficient_answers':'Complete at least six distinct assessment questions for the student and each participating caregiver.',
    'no_feasible_candidate':'No pathway meets the current prototype constraints. Discuss alternatives without overriding the stated limits.',
}

def detailed_report(engine, clean):
    report=engine.predict(clean)
    report['dashboard']={'career_fits':[], 'gap_by_caregiver':{}, 'caregiver_differences':None, 'ranked_count':0,'blocked_count':0}
    if report['status'] in SAFETY_MESSAGES:
        report['opening']=SAFETY_MESSAGES[report['status']]
        return report
    if report['status'] not in ('provisional_shortlist','exploration_only'): return report
    ranking=engine.engine.recommend(clean)
    d=report['dashboard']
    d['career_fits']=[{'career':c['career'],'student':c['teen_fit'],'caregivers':c['parent_fit'],'common_ground':c['common_ground_score']} for c in ranking['candidates']]
    d['ranked_count']=len(ranking['ranked_paths'])
    d['blocked_count']=sum(r['status']!='provisional_candidate' for r in ranking['ranked_paths'])
    counts={}
    for row in engine.family_pair_rows(clean):
        f=row['features']; gap=engine.reference_gap(row['mirror_id'],f['teen_option_index'],f['parent_option_index']) if f else 'unanswered'
        counts.setdefault(row['parent_role'],Counter())[gap]+=1
    d['gap_by_caregiver']={k:dict(v) for k,v in counts.items()}
    if len(counts)==2: d['caregiver_differences']=len(ranking['parent_parent_differences'])
    return report

def request_schema():
    # Inline definitions so references are valid inside the OpenAPI request body.
    schema=Family.model_json_schema(); defs=schema.pop('$defs',{})
    def expand(x):
        if isinstance(x,list): return [expand(v) for v in x]
        if isinstance(x,dict):
            if '$ref' in x: return expand(defs[x['$ref'].split('/')[-1]])
            return {k:expand(v) for k,v in x.items()}
        return x
    return expand(schema)

@app.post('/api/v1/counsellor-report',response_class=JSONResponse,openapi_extra={'requestBody':{'required':True,'content':{'application/json':{'schema':request_schema()}}}})
@app.post('/api/v1/recommend',response_class=JSONResponse,openapi_extra={'requestBody':{'required':True,'content':{'application/json':{'schema':request_schema()}}}})
async def recommend(request:Request):
    engine=request.app.state.engine
    def predict(clean):
        return detailed_report(engine,clean) if request.url.path.endswith('/counsellor-report') else engine.predict(clean)
    if request.headers.get('content-type','').split(';')[0].strip().lower()!='application/json':
        raise HTTPException(415,'Send application/json')
    origin=request.headers.get('origin')
    if origin and origin not in {f'http://{request.headers.get("host")}',f'https://{request.headers.get("host")}'}:
        raise HTTPException(403,'Cross-origin submission not supported')
    data=bytearray()
    async for chunk in request.stream():
        if len(data)+len(chunk)>100_000: raise HTTPException(413,'Request too large')
        data.extend(chunk)
    try:
        payload=json.loads(data)
        if not isinstance(payload,dict): raise ValueError()
        # Match the existing inference policy: do not process answer fields without consent.
        consent=payload.get('counselee')
        if not isinstance(consent,dict) or consent.get('consent') is not True:
            return await run_in_threadpool(predict,{'counselee':{'consent':False}})
        validated=Family.model_validate(payload)
        catalog={p['n'] for p in request.app.state.engine.engine.paths}
        allowed={role:{q['id'] for q in qs} for role,qs in assessment(request)['questions'].items()}
        for role in ROLES:
            voice=getattr(validated,role)
            if voice and (len(set(voice.preferred_pathways))!=len(voice.preferred_pathways) or not set(voice.preferred_pathways)<=catalog or any(a.id not in allowed[role] for a in voice.answers)):
                raise ValueError()
        clean=validated.model_dump(exclude_none=True)
        return await run_in_threadpool(predict,clean)
    except (ValidationError,ValueError,KeyError,TypeError,UnicodeError):
        raise HTTPException(422,'Invalid family input. Check question IDs, option indices, duplicate answers and pathway names.') from None

@app.get('/',include_in_schema=False)
def home(): return FileResponse(ROOT/'web/index.html')
app.mount('/static',StaticFiles(directory=ROOT/'web'),name='static')
