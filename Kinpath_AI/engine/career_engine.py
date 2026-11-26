"""Kinpath Stage 4: prototype-only, counsellor-facing career ranking.
No observed-family validation; costs and attributes are unverified source assumptions.
"""
from collections import Counter
from pathlib import Path
import json, math, re

ROLES=('teen','mother','father')
WELLBEING={'t_sleep','t_energy'}
DRIVERS=('money','standing','meaning','mastery','belonging')

def clamp(x): return max(0.,min(1.,x))
def cosine(counts, attrs):
    a=[counts.get(k,0) for k in DRIVERS]; b=[attrs.get(k,0) for k in DRIVERS]
    den=math.sqrt(sum(x*x for x in a)*sum(x*x for x in b))
    return sum(x*y for x,y in zip(a,b))/den if den else .5

def combine(scores):
    return min(scores)*.5 if min(scores)<.35 else len(scores)/sum(1/x for x in scores)

class CareerEngine:
    def __init__(self, extracted_dir):
        root=Path(extracted_dir)
        def read(name): return json.loads((root/name).read_text(encoding='utf-8'))
        self.bank={q['id']:q for q in read('assessment_question_bank.json')}
        self.paths=read('career_pathways.json')
        self.defs=read('construct_definitions.json')
        self.sectors=read('career_sector_mapping.json')
        self.mirrors={}
        for q in self.bank.values():
            if q.get('mirror'): self.mirrors.setdefault(q['mirror'],{})[q['track']]=q

    def answers(self, session, role):
        out={}; voice=session.get(role) or {}
        track='teen' if role=='teen' else 'parent'
        for a in voice.get('answers',[]):
            qid, i=a['id'],a['option_index']; base,sep,suffix=qid.partition('__')
            q=self.bank.get(base)
            if not q or q['track']!=track or type(i) is not int or not 0<=i<len(q['opts']) or qid in out:
                raise ValueError(f'Invalid/duplicate answer {role}/{qid}')
            if q.get('per') and (not sep or suffix not in q['per']): raise ValueError(f'Missing/invalid parent suffix: {qid}')
            if sep and not (q.get('per') or q.get('dyn')): raise ValueError(f'Unexpected suffix: {qid}')
            if base in {'t_depth','t_inner','t_sure','p_depth','p_inner'} and not suffix: raise ValueError(f'Missing sector suffix: {qid}')
            out[qid]=i
        return out

    def profile(self, role, maps, voice):
        track='teen' if role=='teen' else 'parent'; dims=self.defs[track]
        tot=Counter(); cnt=Counter(); ranktot=Counter(); rankcnt=Counter(); drivers=Counter(); fears=Counter(); cons=[]; leans=Counter(); depth={}; flags=[]
        family_field=voice.get('family_field')
        # Count each base question at most once per construct; adaptive instances are averaged.
        by_base={}
        for qid,i in maps[role].items(): by_base.setdefault(qid.split('__')[0],[]).append((qid,i))
        for base, instances in by_base.items():
            q=self.bank[base]; opts=[q['opts'][i] for _,i in instances]
            for key in set().union(*(o['s'].keys() for o in q['opts'])) & set(dims):
                if key=='aware': continue # awareness comes from mirrored comparison
                val=sum(o['s'].get(key,0) for o in opts)/len(opts)
                tot[key]+=val; cnt[key]+=1
                if base not in WELLBEING: ranktot[key]+=val; rankcnt[key]+=1
            for (qid,i),o in zip(instances,opts):
                if o.get('driver') and base not in WELLBEING: drivers[o['driver']]+=1/len(opts)
                if o.get('fear'): fears[o['fear']]+=1/len(opts)
                if o.get('con'): cons.append(o['con'])
                if o.get('fam'): family_field=o['fam']
                if q.get('lean') and q['lean'][i] and base not in WELLBEING: leans[q['lean'][i]]+=1
                if base in {'t_depth','p_depth'}: depth[qid.partition('__')[2]]=o['s'].get('ground',0)
        if role!='teen':
            for m in self.defs['awareness_mirrors']:
                tq,pq=self.mirrors[m]['teen'],self.mirrors[m]['parent']; tid=tq['id']+('__'+role if tq.get('per') else '')
                ti,pi=maps['teen'].get(tid),maps[role].get(pq['id'])
                if ti is None or pi is None: continue
                to,po=tq['opts'][ti],pq['opts'][pi]
                same=to['driver']==po['driver'] if to.get('driver') and po.get('driver') else ti==pi
                tot['aware']+=2 if same else -1; cnt['aware']+=1
        def norm(t,c): return {k:round(max(-1,min(1,t[k]/(2*c[k]))),4) if c[k]>=3 else None for k in dims}
        scores=norm(tot,cnt); rank_scores=norm(ranktot,rankcnt)
        if role=='teen':
            high_body=sum(self.bank[k]['opts'][maps[role][k]]['s'].get('body',0)<=-2 for k in WELLBEING if k in maps[role])
            if high_body>=2 or (scores['pressure'] is not None and scores['pressure']>=.5): flags.append('human_review_before_recommendations')
            for qid,i in maps[role].items():
                if qid.startswith('t_sure__') and i==3 and depth.get(qid.partition('__')[2],-2)<2: flags.append('certainty_without_exposure')
        return {'answer_count':len(maps[role]),'distinct_question_count':len(by_base),'scores':scores,'item_counts':{k:cnt[k] for k in dims},'ranking_scores':rank_scores,'drivers':dict(drivers),'fears':dict(fears),'constraints':sorted(set(cons)),'sector_leans':dict(leans),'groundedness_by_sector':depth,'family_field':family_field,'preferred_pathways':[n for n in voice.get('preferred_pathways',[]) if n in {p['n'] for p in self.paths}],'flags':sorted(set(flags))}

    def teen_fit(self,p,t):
        s=t['ranking_scores']; ex=s['explore']; ef=s['efficacy']; d=cosine(t['drivers'],p['d'])
        risk=1-abs((ex+1)/2-p['risk']/3) if ex is not None else .5
        eff=1+ef*.5 if ef is not None and ef<0 and p['rigour']>=2 else 1.
        sector_bonus=.05 if any(p['n'] in self.sectors.get(k,[]) for k in t['sector_leans']) else 0.
        named_bonus=.12 if p['n'] in t['preferred_pathways'] else 0.
        return clamp((.65*d+.35*risk)*eff+sector_bonus+named_bonus)

    def parent_fit(self,p,v):
        d=cosine(v['drivers'],p['d']); fears=v['fears']; total=sum(fears.values())
        comps={'financial':.4*p['stable']/3+.3*(1-min(p['cost'],40)/40)+.3*p['d']['money']/3,'standing':p['prestige']/3,'safety':.5*p['home']/3+.5*p['stable']/3,'regret':.7}
        fear=sum(fears.get(k,0)*x for k,x in comps.items())/total if total else .6
        op=v['ranking_scores']['open']; openness=1-p['nonstd']/3*(.5-.5*(op if op is not None else 0))
        return clamp(.35*d+.35*fear+.3*openness+(.08 if p['n'] in v['preferred_pathways'] else 0.))

    def feasibility(self,p,v):
        blockers=[]; verify=[]; discussion=[]
        for c in v['constraints']:
            if c in self.defs['budget_bands_lakh'] and '40 L+' not in c and p['cost']>self.defs['budget_bands_lakh'][c]: blockers.append('Estimated cost exceeds '+c)
            elif c.startswith('budget band:'): verify.append('Confirm actual fees against '+c)
            elif c.startswith('timeline: earning by'):
                limit=4 if '21–22' in c else 7
                if p['years']>limit: blockers.append('Estimated duration exceeds '+c+' (assumes Class 12 at age 18)')
                else: verify.append('Confirm actual duration and earning age: '+c)
            elif c.startswith('geography: home city'):
                if p['home']<2: blockers.append('Prototype suggests low local availability; '+c)
                else: verify.append('Local institution availability not verified: '+c)
            elif c.startswith('geography: within state') or c.startswith('geography: safety'): verify.append('Verify institution location/safety: '+c)
            elif c.startswith('family profession: expected'):
                if not v['family_field'] or p['fam']!=v['family_field']: discussion.append('Discuss family profession expectation: '+c)
            elif c.startswith('low risk tolerance') and p['risk']>=2: discussion.append('Discuss uncertainty and fallback')
            elif 'budget' in c: verify.append('Clarify actual household budget: '+c)
        if not any(c.startswith('budget band:') for c in v['constraints']): verify.append('Budget not stated')
        return {'blockers':sorted(set(blockers)),'verification_required':sorted(set(verify)),'discussion':sorted(set(discussion))}

    def recommend(self,session,top_k=3):
        if top_k not in (2,3): raise ValueError('top_k must be 2 or 3')
        maps={role:self.answers(session,role) for role in ROLES}
        profiles={r:self.profile(r,maps,session.get(r) or {}) for r in ROLES}
        t=profiles['teen']; parents=[r for r in ROLES[1:] if maps[r]]
        # Consent gate: source HTML export records consent in counselee.consent.
        consent=(session.get('counselee') or {}).get('consent') is True
        base={'audience':'counsellor_only','prototype_only':True,'status':None,'profiles':profiles,'parent_parent_differences':[], 'candidates':[],'blocked_teen_options':[], 'ranked_paths':[], 'limitations':['Prototype career attributes, cost and duration are unverified; no labour-market or eligibility evidence yet.','Heuristic scores are not probabilities or psychometric diagnoses.','No candidate is confirmed acceptable without family/counsellor review.']}
        if not consent: return {**base,'profiles':{},'status':'consent_required'}
        if 'human_review_before_recommendations' in t['flags']: return {**base,'status':'human_review_required'}
        if t['distinct_question_count']<6 or not parents or any(profiles[r]['distinct_question_count']<6 for r in parents): return {**base,'status':'insufficient_answers'}
        if len(parents)==2:
            for m,defs in sorted(self.mirrors.items()):
                q=defs['parent']; a,b=(maps[r].get(q['id']) for r in parents)
                if a is not None and b is not None and a!=b: base['parent_parent_differences'].append({'mirror_id':m,'status':'different_responses_for_counsellor_review'})
        rows=[]
        for p in self.paths:
            tf=self.teen_fit(p,t); pf={r:self.parent_fit(p,profiles[r]) for r in parents}; checks={r:self.feasibility(p,profiles[r]) for r in parents}
            blocked=any(x['blockers'] for x in checks.values())
            rows.append({'career':p['n'],'stream':p['stream'],'cost_lakh_inr':p['cost'],'years_after_class12':p['years'],'requirements':p['need'],'teen_fit':round(tf,4),'parent_fit':{r:round(x,4) for r,x in pf.items()},'common_ground_score':round(combine([tf,*pf.values()]),4),'constraint_checks':checks,'status':'blocked_or_needs_alternative' if blocked else 'provisional_candidate','source':'Kinpath Family Intake HTML — prototype assumptions'})
        rows.sort(key=lambda r:(-r['common_ground_score'],-r['teen_fit'],r['career']))
        eligible=[r for r in rows if r['status']=='provisional_candidate']; base['ranked_paths']=rows
        base['blocked_teen_options']=sorted([r for r in rows if r['status']!='provisional_candidate'],key=lambda r:-r['teen_fit'])[:2]
        s=t['ranking_scores']; explore=('certainty_without_exposure' in t['flags'] or s['clarity'] is None or s['clarity']<-.3 or s['voice'] is None or s['voice']<-.3 or (s['ground'] is not None and s['ground']<0) or (t['groundedness_by_sector'] and all(v<0 for v in t['groundedness_by_sector'].values())))
        base['status']='no_feasible_candidate' if not eligible else 'exploration_only' if explore else 'provisional_shortlist'
        base['candidates']=eligible[:top_k]
        base['next_step']='Discuss alternatives and confirm constraints; do not override them.' if not eligible else 'Explore and shadow candidate roles before any stream decision.' if explore else 'Verify eligibility, costs, availability and family acceptance with a counsellor.'
        return base
