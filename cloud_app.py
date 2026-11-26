"""Password-protected hosted simulation demo. Not a real family intake service."""
import os, secrets, base64, json, hashlib
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.concurrency import run_in_threadpool
from genai import DemoRAG, QUESTIONS
from app import lifespan as engine_lifespan, assessment, scenarios, scenario, detailed_report, Family, ROLES
from pydantic import ValidationError
from market_intelligence import catalog, SOURCES

ROOT=Path(__file__).resolve().parent
@asynccontextmanager
async def lifespan(app):
    user=os.environ.get('DEMO_USER','reviewer')
    password=os.environ.get('DEMO_PASSWORD','')
    if not user or ':' in user or len(password)<16:
        raise RuntimeError('Set DEMO_USER and a DEMO_PASSWORD of at least 16 characters.')
    app.state.rag=DemoRAG()
    app.state.demo_credentials=f'{user}:{password}'.encode('utf-8')
    async with engine_lifespan(app):
        yield

app=FastAPI(title='Kinpath — Hosted Fictional Demo',version='1.4.0-demo',lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
hosts=['localhost','127.0.0.1','testserver']
for h in (os.environ.get('RENDER_EXTERNAL_HOSTNAME',''),os.environ.get('DEMO_HOST','')):
    if h: hosts.append(h)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=hosts)

@app.middleware('http')
async def protect(request,call_next):
    # Health is public for the cloud health probe. Every other route requires credentials.
    if request.url.path!='/healthz':
        try:
            scheme, token=request.headers.get('authorization','').split(' ',1)
            ok=scheme.lower()=='basic' and secrets.compare_digest(base64.b64decode(token,validate=True),request.app.state.demo_credentials)
        except (ValueError,TypeError): ok=False
        if not ok:
            response=JSONResponse({'detail':'Demo authentication required'},status_code=401,headers={'WWW-Authenticate':'Basic realm="Kinpath capstone", charset="UTF-8"'})
        else: response=await call_next(request)
    else: response=await call_next(request)
    response.headers.update({'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY','X-Robots-Tag':'noindex, nofollow, noarchive','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"})
    return response

@app.get('/healthz')
def probe(request:Request):
    return {'status':'ready'} if hasattr(request.app.state,'engine') else JSONResponse({'status':'not_ready'},503)
@app.get('/api/v1/health')
def health(request:Request):
    e=request.app.state.engine
    return {'status':'ready','model':e.metadata['selected_model'],'pathways':len(e.engine.paths),'mode':'hosted_fictional_simulation'}
app.get('/api/v1/assessment')(assessment)
app.get('/api/v1/scenarios')(scenarios)
app.get('/api/v1/scenarios/{scenario_id}')(scenario)
@app.post('/api/v1/demo-report/{scenario_id}')
async def report(scenario_id:str,request:Request):
    origin=request.headers.get('origin')
    if origin and origin not in {f'https://{request.headers.get("host")}',f'http://{request.headers.get("host")}'}:
        raise HTTPException(403,'Cross-origin request not supported')
    # No client-supplied family payload, even with credentials.
    async for chunk in request.stream():
        if chunk: raise HTTPException(400,'Only bundled scenarios are supported; do not submit personal data.')
    fixture=scenario(scenario_id,request)
    return await run_in_threadpool(detailed_report,request.app.state.engine,fixture)
@app.get('/api/v1/ai-questions')
def ai_questions():
    return [{'id':k,'text':v} for k,v in QUESTIONS.items()]
@app.post('/api/v1/ai-mediation/{scenario_id}/{question_id}')
async def ai_mediation(scenario_id:str,question_id:str,request:Request):
    origin=request.headers.get('origin')
    if origin and origin not in {f'https://{request.headers.get("host")}',f'http://{request.headers.get("host")}'}:
        raise HTTPException(403,'Cross-origin request not supported')
    if request.url.query or question_id not in QUESTIONS:
        raise HTTPException(400,'Select a bundled fictional question only.')
    async for chunk in request.stream():
        if chunk: raise HTTPException(400,'No personal or free-text submissions are accepted.')
    fixture=scenario(scenario_id,request)
    engine=request.app.state.engine
    def generate():
        report=detailed_report(engine,fixture)
        return request.app.state.rag.ask(scenario_id,question_id,report,engine.index)
    return await run_in_threadpool(generate)
@app.get('/api/v1/career-intelligence')
def career_intelligence():
    return catalog()

async def simulation_payload(request, mediation=False):
    origin=request.headers.get('origin')
    if origin and origin not in {f'https://{request.headers.get("host")}',f'http://{request.headers.get("host")}'}:
        raise HTTPException(403,'Cross-origin request not supported')
    if request.url.query or request.headers.get('content-type','').split(';')[0].strip().lower()!='application/json':
        raise HTTPException(400,'Only structured fictional simulation submissions are accepted.')
    raw=bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>24000: raise HTTPException(413,'Request too large')
        raw.extend(chunk)
    try:
        body=json.loads(raw)
        expected={'fictional','family','question_id','history'} if mediation else {'fictional','family'}
        if not isinstance(body,dict) or set(body)!=expected or body['fictional'] is not True: raise ValueError()
        family=Family.model_validate(body['family'])
        schema=assessment(request)
        for r in ROLES:
            v=getattr(family,r)
            if v is None: continue
            allowed={q['id']: {o['index'] for o in q['options']} for q in schema['questions'][r]}
            if len({a.id for a in v.answers})!=len(v.answers) or any(a.id not in allowed or a.option_index not in allowed[a.id] for a in v.answers): raise ValueError()
            if len(set(v.preferred_pathways))!=len(v.preferred_pathways) or not set(v.preferred_pathways)<=set(schema['pathways']): raise ValueError()
            if r=='teen' and any(a.id.startswith('t_parentview__') and getattr(family,a.id.split('__')[1],None) is None for a in v.answers): raise ValueError()
        clean=family.model_dump(exclude_none=True)
        if mediation:
            q=body['question_id']; history=body['history']
            if not isinstance(q,str) or q not in QUESTIONS or not isinstance(history,list) or len(history)>3 or any(not isinstance(h,str) or h not in QUESTIONS for h in history): raise ValueError()
            return clean,q,tuple(history)
        return clean
    except (ValueError,TypeError,KeyError,AttributeError,ValidationError):
        raise HTTPException(422,'Use only fictional consent, known question IDs, option indices, predefined pathways and preset mediation questions.') from None

@app.post('/api/v1/simulation-report')
async def simulation_report(request:Request):
    clean=await simulation_payload(request)
    return await run_in_threadpool(detailed_report,request.app.state.engine,clean)

@app.post('/api/v1/simulation-mediation')
async def simulation_mediation(request:Request):
    clean,q,history=await simulation_payload(request,True)
    engine=request.app.state.engine
    # Cache on aggregate report, not raw answers or user identifiers.
    def generate():
        report=detailed_report(engine,clean)
        key='simulation:'+hashlib.sha256(json.dumps(report,sort_keys=True).encode()).hexdigest()
        return request.app.state.rag.ask(key,q,report,engine.index,history,SOURCES)
    return await run_in_threadpool(generate)

@app.get('/')
def home(): return FileResponse(ROOT/'cloud_web/index.html')
app.mount('/static',StaticFiles(directory=ROOT/'cloud_web'),name='static')
