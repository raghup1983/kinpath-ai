"""Kinpath offline counsellor-only prototype. No network calls or family data persistence."""
import argparse, hashlib, json, sys
from pathlib import Path
from importlib.metadata import version
import joblib, pandas as pd, sklearn
from engine.career_engine import CareerEngine
from engine.mediation_engine import EvidenceIndex, grounded_mediation

class KinpathInference:
    def __init__(self, project_dir):
        self.root=Path(project_dir).resolve()
        self.engine=CareerEngine(self.root/'data'/'extracted')
        model_path=self.root/'models'/'gap_classifier.joblib'
        self.metadata=json.loads((self.root/'models'/'model_metadata.json').read_text())
        manifest=json.loads((self.root/'data'/'extracted'/'source_manifest.json').read_text())
        schema=json.loads((self.root/'data'/'training'/'feature_schema.json').read_text())
        if self.metadata['source_sha256']!=manifest['source_sha256'] or self.metadata['source_sha256']!=schema['source_sha256']:
            raise ValueError('Model and source versions differ')
        if self.metadata['feature_columns']!=schema['features']:
            raise ValueError('Model feature schema differs')
        if self.metadata['sklearn_version']!=sklearn.__version__:
            raise RuntimeError('Use the exact scikit-learn version listed in requirements.txt or rebuild artifacts')
        if hashlib.sha256(model_path.read_bytes()).hexdigest()!=self.metadata['model_sha256']:
            raise ValueError('Model checksum differs')
        # Joblib is pickle-based: use only trusted, locally generated bundles.
        self.model=joblib.load(model_path)
        self.index=EvidenceIndex.load(self.root/'knowledge_base'/'tfidf_index.joblib')
        if list(self.model.feature_names_in_)!=self.metadata['feature_columns']:
            raise ValueError('Loaded model feature names differ')
        docs=json.loads((self.root/'knowledge_base'/'career_documents.json').read_text())
        if self.index.docs!=docs: raise ValueError('Evidence index and corpus differ')

    def reference_gap(self,mirror, ti, pi):
        if ti is None or pi is None:
            return 'unanswered'
        if type(ti) is not int or type(pi) is not int or not (0 <= ti < 4 and 0 <= pi < 4):
            raise ValueError('Option indices must be integers from 0 to 3')
        tq, pq = self.engine.mirrors[mirror]['teen'], self.engine.mirrors[mirror]['parent']
        to, po = tq['opts'][ti], pq['opts'][pi]
        if mirror == 'unsaid':
            return 'information'
        if ti == pi:
            return 'aligned'
        if to.get('driver') and po.get('driver'):
            return 'information' if to['driver'] == po['driver'] else 'values'
        if po.get('con') or to.get('con'):
            return 'constraint'
        if mirror == 'whodecides':
            return 'values'
        return 'information'

    def pair_features(self,mirror, ti, pi):
        if type(ti) is not int or type(pi) is not int or not (0 <= ti < 4 and 0 <= pi < 4):
            raise ValueError('Both answers must be valid option indices')
        tq, pq = self.engine.mirrors[mirror]['teen'], self.engine.mirrors[mirror]['parent']
        to, po = tq['opts'][ti], pq['opts'][pi]
        td, pd_ = to.get('driver'), po.get('driver')
        return {'mirror_id':mirror, 'teen_option_index':ti, 'parent_option_index':pi,
                'same_option':int(ti == pi), 'teen_driver':td or 'none',
                'parent_driver':pd_ or 'none', 'both_drivers_present':int(bool(td and pd_)),
                'drivers_match':int(bool(td and pd_ and td == pd_)),
                'teen_constraint_present':int(bool(to.get('con'))),
                'parent_constraint_present':int(bool(po.get('con')))}

    def family_pair_rows(self,session):
        def answer_map(role):
            out = {}
            for row in (session.get(role) or {}).get('answers', []):
                qid, opt = row['id'], row['option_index']
                if qid in out or type(opt) is not int or not 0 <= opt < 4:
                    raise ValueError(f'Invalid or duplicate answer: {role}/{qid}')
                out[qid] = opt
            return out
        teen = answer_map('teen')
        result = []
        for role in ('mother','father'):
            parent = answer_map(role)
            if not parent:
                continue
            for mirror, defs in sorted(self.engine.mirrors.items()):
                tq, pq = defs['teen'], defs['parent']
                tid = tq['id'] + ('__' + role if tq.get('per') else '')
                ti, pi = teen.get(tid), parent.get(pq['id'])
                result.append({'parent_role':role,'mirror_id':mirror,
                               'status':'ready' if ti is not None and pi is not None else 'unanswered',
                               'features':self.pair_features(mirror,ti,pi) if ti is not None and pi is not None else None})
        return result

    def predict(self, session):
        """Return a counsellor report; the rule labels are authoritative, ML is a comparison."""
        if not isinstance(session,dict): raise ValueError('Expected JSON object')
        profile=session.get('counselee') or {}
        if not isinstance(profile,dict): raise ValueError('Invalid consent object')
        # Refuse processing of responses before a positive consent flag.
        if profile.get('consent') is not True:
            return grounded_mediation({'status':'consent_required'},self.index)
        clean={'counselee':{'consent':True}}
        for role in ('teen','mother','father'):
            voice=session.get(role)
            if voice is None: continue
            if not isinstance(voice,dict): raise ValueError('Invalid voice object')
            answers=voice.get('answers',[])
            if not isinstance(answers,list) or len(answers)>200: raise ValueError('Invalid answers array')
            sanitized=[]
            for a in answers:
                if not isinstance(a,dict) or not isinstance(a.get('id'),str) or type(a.get('option_index')) is not int:
                    raise ValueError('Invalid answer format')
                sanitized.append({'id':a['id'],'option_index':a['option_index']})
            preferred=voice.get('preferred_pathways',[])
            if not isinstance(preferred,list) or not all(isinstance(p,str) for p in preferred): raise ValueError('Invalid preferences')
            clean[role]={'answers':sanitized,'preferred_pathways':preferred}
            if isinstance(voice.get('family_field'),str): clean[role]['family_field']=voice['family_field']
        result=self.engine.recommend(clean)
        result['gap_map']=[]
        report=grounded_mediation(result,self.index)
        if result['status'] not in ('provisional_shortlist','exploration_only'):
            return report
        rows=self.family_pair_rows(clean)
        ready=[r for r in rows if r['status']=='ready']
        predictions=self.model.predict(pd.DataFrame([r['features'] for r in ready],columns=self.metadata['feature_columns'])) if ready else []
        preds=iter(predictions)
        for row in rows:
            f=row['features']
            rule=self.reference_gap(row['mirror_id'],f['teen_option_index'],f['parent_option_index']) if f else 'unanswered'
            ml=str(next(preds)) if f else None
            result['gap_map'].append({'parent_role':row['parent_role'],'mirror_id':row['mirror_id'],'rule_gap':rule,'experimental_ml_gap':ml})
        report=grounded_mediation(result,self.index)
        report['model_diagnostics']={'selected_model':self.metadata['selected_model'],'ready_pairs':len(ready),'rule_ml_disagreements':sum(r['experimental_ml_gap']!=r['rule_gap'] for r in result['gap_map'] if r['experimental_ml_gap'] is not None),'policy':'Rule labels govern the prototype; ML is experimental.'}
        return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-dir',type=Path,default=Path(__file__).resolve().parent)
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--output',type=Path,help='Optional local report file; default stdout')
    args=parser.parse_args()
    try:
        if args.input.stat().st_size>1_000_000: raise ValueError('Input too large')
        session=json.loads(args.input.read_text(encoding='utf-8'))
        result=KinpathInference(args.project_dir).predict(session)
        text=json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)
        if args.output:
            if args.output.resolve()==args.input.resolve(): raise ValueError('Output must differ from input')
            args.output.write_text(text+'\n',encoding='utf-8')
        else: print(text)
    except Exception as e:
        # Do not echo answers, user-supplied strings or paths in error messages.
        print('Kinpath inference failed ('+type(e).__name__+'). Check input schema, artifact integrity and dependencies.',file=sys.stderr)
        return 1
    return 0

if __name__=='__main__': raise SystemExit(main())
