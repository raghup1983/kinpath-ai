"""Password-protected, fixture-only hosted capstone demo. Not a family intake service."""
import os, secrets, base64
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.concurrency import run_in_threadpool
from genai import DemoRAG, QUESTIONS
from app import lifespan as engine_lifespan, assessment, scenarios, scenario, detailed_report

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

app=FastAPI(title='Kinpath — Hosted Fictional Demo',version='1.3.0-demo',lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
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
    return {'status':'ready','model':e.metadata['selected_model'],'pathways':len(e.engine.paths),'mode':'hosted_fixture_demo'}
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
@app.get('/')
def home(): return FileResponse(ROOT/'cloud_web/index.html')
app.mount('/static',StaticFiles(directory=ROOT/'cloud_web'),name='static')
