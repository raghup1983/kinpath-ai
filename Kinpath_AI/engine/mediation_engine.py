"""Kinpath offline lexical evidence retrieval and deterministic mediation."""
from collections import Counter
import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

class EvidenceIndex:
    def __init__(self, docs):
        self.docs=docs
        assert docs and len({d['id'] for d in docs})==len(docs)
        self.vectorizer=TfidfVectorizer(ngram_range=(1,2),stop_words='english',sublinear_tf=True)
        self.matrix=self.vectorizer.fit_transform([d['title']+' '+d['text']+' '+d['keywords']+' '+' '.join(d['careers']) for d in docs])
    def search(self, query, career=None, k=3, kind='official_route', min_score=.06):
        if not query.strip(): return []
        scores=cosine_similarity(self.vectorizer.transform([query]),self.matrix)[0]
        eligible=[i for i,d in enumerate(self.docs) if d['kind']==kind and (career is None or career in d['careers']) and scores[i]>=min_score]
        return [{**self.docs[i],'retrieval_score':round(float(scores[i]),4)} for i in sorted(eligible,key=lambda i:(-scores[i],self.docs[i]['id']))[:k]]
    def save(self,path):
        joblib.dump({'docs':self.docs,'vectorizer':self.vectorizer,'matrix':self.matrix},path)
    @classmethod
    def load(cls,path):
        # Only load locally generated, trusted artifacts.
        obj=cls.__new__(cls); obj.__dict__.update(joblib.load(path)); return obj

ACTIONS={'information':'Check the facts together with primary sources.', 'constraint':'Compare feasible alternatives without overriding stated constraints.', 'values':'Discuss differing priorities with a counsellor; facts alone cannot resolve values.', 'aligned':'Confirm apparent agreement reflects the student’s own preference.', 'unanswered':'Clarify the missing perspective privately.'}

def role_cards(paths,docs):
    return [{'id':f'ROLE-{i+1:02d}','career':p['n'],'stream_prototype':p['stream'],'cost_lakh_inr_prototype':p['cost'],'duration_years_prototype':p['years'],'attributes_status':'unverified prototype','route_evidence_ids':[d['id'] for d in docs if p['n'] in d['careers'] and d['kind']=='official_route'],'salary_status':'not verified','demand_status':'not verified','role_specific_ai_impact_status':'not verified'} for i,p in enumerate(paths)]

def grounded_mediation(result,index):
    status=result['status']
    out={'schema_version':'1.0','audience':'counsellor_only','prototype_only':True,'status':status,'generation_mode':'deterministic_retrieval_grounded','candidates':[],'gap_actions':[],'parent_parent_discussion_required':False,'general_ai_context':[], 'limitations':['Fit scores are unvalidated heuristics, not success probabilities.','Costs and durations are prototype estimates; salaries, demand and role-specific AI impacts are unverified.','Official route evidence is partial; recheck current rules.']}
    if status not in ('provisional_shortlist','exploration_only'):
        out['opening']='No career recommendation is available at this stage. '+str(result.get('next_step','Complete required consent and assessment checks with the counsellor.')); return out
    counts=Counter(r.get('rule_gap','unanswered') for r in result.get('gap_map',[]))
    out['gap_actions']=[{'gap':g,'count':counts[g],'action':ACTIONS[g]} for g in ACTIONS if counts[g]]
    out['parent_parent_discussion_required']=bool(result.get('parent_parent_differences'))
    for c in result['candidates']:
        name=c['career']; hits=index.search(name+' education admission pathway eligibility entrance',career=name)
        out['candidates'].append({'career':name,'common_ground_score':c['common_ground_score'],'score_interpretation':'heuristic, not probability','estimated_cost_lakh_inr_prototype':c['cost_lakh_inr'],'estimated_years_prototype':c['years_after_class12'],'cost_and_duration_status':'unverified prototype estimates','route_evidence_status':'partially_sourced' if hits else 'no_verified_route_evidence','route_evidence':hits,'verification_tasks':['Confirm actual eligibility, total cost and duration with the institution.','Obtain recent India-specific employment and wage evidence.','Ask the student privately whether they want to explore this route.'],'bridge_action':'Compare a staged exposure or an alternative institution within confirmed family constraints; verify feasibility first.','counsellor_checks':c['constraint_checks']})
    out['general_ai_context']=index.search('AI exposure employment jobs automation',kind='general_context',k=1)
    out['opening']='Let each family member describe what matters to them. '+('Discuss caregivers’ differing priorities first, without revealing private answers. ' if out['parent_parent_discussion_required'] else '')+('Treat these pathways only as exploration options. ' if status=='exploration_only' else 'Treat the shortlist as a starting point, not a verdict. ')+'Verify costs, eligibility and constraints together, and allow the student to disagree without pressure.'
    return out

def public_llm_context(index):
    return {'instruction':'Summarize only the supplied public educational route evidence; cite source IDs, say unknown when absent, and do not predict salary or demand or give individualized recommendations.','evidence':index.docs}
