"""Train Kinpath prototype gap classifiers using Stage 2 exports.
Usage: python train_model.py --project-dir /path/to/Kinpath_Capstone
Outputs models/ and evaluation/. Requires pandas, numpy, scikit-learn, joblib, matplotlib.
"""
import argparse
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--project-dir',type=Path,required=True)
PROJECT_DIR=parser.parse_args().project_dir.resolve()

# ## 16. Load the frozen benchmark and validate inputs
import json, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import sklearn, joblib
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, cross_validate, cross_val_predict, GroupKFold
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, classification_report, confusion_matrix, make_scorer, ConfusionMatrixDisplay
from sklearn.base import clone
import matplotlib.pyplot as plt

TRAIN_DIR = PROJECT_DIR / 'data' / 'training'
MODEL_DIR = PROJECT_DIR / 'models'
EVAL_DIR = PROJECT_DIR / 'evaluation'
for d in (MODEL_DIR,EVAL_DIR): d.mkdir(parents=True,exist_ok=True)
schema = json.loads((TRAIN_DIR/'feature_schema.json').read_text())
FEATURE_COLS = schema['features']
TARGET = schema['target']
GAP_CLASSES = schema['classes']
SEED = schema['seed']
cat_cols, num_cols = schema['categorical_features'], schema['numeric_features']
train_df = pd.read_csv(TRAIN_DIR/'gap_train.csv', keep_default_na=False)
test_df = pd.read_csv(TRAIN_DIR/'gap_test.csv', keep_default_na=False)
benchmark = pd.read_csv(TRAIN_DIR/'gap_training_cases.csv', keep_default_na=False)
assert all(schema['checks'].values()) and schema['label_source']=='prototype_html_rule'
assert len(train_df)==166 and len(test_df)==42 and len(benchmark)==208
assert not set(train_df.case_id)&set(test_df.case_id)
assert set(train_df.case_id)|set(test_df.case_id)==set(benchmark.case_id)
assert benchmark.case_id.is_unique and set(benchmark[TARGET])==set(GAP_CLASSES)
assert benchmark['label_source'].eq('prototype_html_rule').all()
assert benchmark['is_observed_family'].astype(str).str.lower().eq('false').all()
assert set(cat_cols+num_cols)==set(FEATURE_COLS)
assert not set(FEATURE_COLS)&{'gap_label','case_id','label_source','is_observed_family','split','mirror_group_fold'}
for part in (train_df,test_df):
    cols=['case_id']+FEATURE_COLS+[TARGET]
    pd.testing.assert_frame_equal(part[cols].sort_values('case_id').reset_index(drop=True),benchmark[benchmark.case_id.isin(part.case_id)][cols].sort_values('case_id').reset_index(drop=True))
X_train,y_train=train_df[FEATURE_COLS],train_df[TARGET]
X_test,y_test=test_df[FEATURE_COLS],test_df[TARGET]
print('Training:',X_train.shape,'Testing:',X_test.shape,'scikit-learn:',sklearn.__version__)

# One-hot encode categorical features; scale the numeric fields for Logistic Regression. Fit preproces
def build_pipeline(estimator, scale=False):
    pre = ColumnTransformer([
        ('categorical',OneHotEncoder(handle_unknown='ignore'),cat_cols),
        ('numeric',StandardScaler() if scale else 'passthrough',num_cols)])
    return Pipeline([('preprocess',pre),('classifier',estimator)])

candidates = {
    'Logistic Regression':build_pipeline(LogisticRegression(max_iter=2000,random_state=SEED),True),
    'Decision Tree':build_pipeline(DecisionTreeClassifier(random_state=SEED)),
    'Random Forest':build_pipeline(RandomForestClassifier(n_estimators=200,random_state=SEED,n_jobs=1))}
print('Candidates:',list(candidates))

# Use 5-fold stratified cross-validation within the 166 training cases. Select by mean macro F1 (ties:
cv = StratifiedKFold(n_splits=5,shuffle=True,random_state=SEED)
scoring = {'accuracy':'accuracy', 'macro_f1':make_scorer(f1_score,average='macro',labels=GAP_CLASSES,zero_division=0),
           'macro_precision':make_scorer(precision_score,average='macro',labels=GAP_CLASSES,zero_division=0),
           'macro_recall':make_scorer(recall_score,average='macro',labels=GAP_CLASSES,zero_division=0)}
cv_rows=[]
for name,pipe in candidates.items():
    scores=cross_validate(pipe,X_train,y_train,cv=cv,scoring=scoring,error_score='raise')
    cv_rows.append({'model':name,**{f'cv_{k}_mean':float(np.mean(scores['test_'+k])) for k in scoring},
                    'cv_macro_f1_std':float(np.std(scores['test_macro_f1']))})
comparison=pd.DataFrame(cv_rows).sort_values(['cv_macro_f1_mean','cv_accuracy_mean','model'],ascending=[False,False,True]).reset_index(drop=True)
selected_name=comparison.loc[0,'model']
print('Selected using training-only CV:',selected_name)
print(comparison.round(4).to_string(index=False))

# The following test comparison is descriptive only: the selected model remains the one chosen in Sect
def metrics(y,p):
    return {'accuracy':accuracy_score(y,p), 'macro_precision':precision_score(y,p,labels=GAP_CLASSES,average='macro',zero_division=0),
            'macro_recall':recall_score(y,p,labels=GAP_CLASSES,average='macro',zero_division=0),
            'macro_f1':f1_score(y,p,labels=GAP_CLASSES,average='macro',zero_division=0)}
fitted={name:clone(pipe).fit(X_train,y_train) for name,pipe in candidates.items()}
test_preds={name:pipe.predict(X_test) for name,pipe in fitted.items()}
test_rows=[{'model':name,**{'test_'+k:v for k,v in metrics(y_test,pred).items()}} for name,pred in test_preds.items()]
test_comparison=pd.DataFrame(test_rows)
comparison=comparison.merge(test_comparison,on='model',validate='one_to_one')
comparison['selected']=comparison.model.eq(selected_name)
selected_model=fitted[selected_name]
y_pred=test_preds[selected_name]
print(comparison.round(4).to_string(index=False))
print('Reference rule agreement with own labels: 1.0 (by construction)')
report=pd.DataFrame(classification_report(y_test,y_pred,labels=GAP_CLASSES,output_dict=True,zero_division=0)).T
print(report.round(4).to_string())
cm=confusion_matrix(y_test,y_pred,labels=GAP_CLASSES)
ConfusionMatrixDisplay(cm,display_labels=GAP_CLASSES).plot(xticks_rotation=30)
plt.title(f'{selected_name} — held-out option pairs')
plt.tight_layout(); plt.close()
ax=comparison.set_index('model')[['cv_macro_f1_mean','test_macro_f1']].plot.bar(rot=15,ylim=(0,1.05))
ax.set_ylabel('Macro F1'); ax.set_title('Training CV vs held-out option pairs'); plt.tight_layout(); plt.close()

# Use GroupKFold by mirror ID on the entire finite benchmark. This is a separate diagnostic (not used 
X_all,y_all=benchmark[FEATURE_COLS],benchmark[TARGET]
groups=benchmark['mirror_id']
group_cv=GroupKFold(n_splits=5)
group_splits=list(group_cv.split(X_all,y_all,groups=groups))
assert all(not set(groups.iloc[a])&set(groups.iloc[b]) for a,b in group_splits)
group_rows=[]
group_predictions=benchmark[['case_id','mirror_id',TARGET]].copy()
for name,pipe in candidates.items():
    pred=cross_val_predict(pipe,X_all,y_all,cv=group_splits,method='predict')
    group_rows.append({'model':name,**{'group_'+k:v for k,v in metrics(y_all,pred).items()}})
    group_predictions[name]=pred
group_comparison=pd.DataFrame(group_rows)
print(group_comparison.round(4).to_string(index=False))
per_mirror=[]
for mid,part in group_predictions.groupby('mirror_id'):
    per_mirror.append({'mirror_id':mid,'support':len(part),'classes_present':','.join(sorted(part[TARGET].unique())),
                       'accuracy':accuracy_score(part[TARGET],part[selected_name])})
per_mirror=pd.DataFrame(per_mirror)
print(per_mirror.round(4).to_string(index=False))

# Persist the **training-only fitted pipeline**, not a refit on the test set, so the saved model corre
model_path=MODEL_DIR/'gap_classifier.joblib'
joblib.dump(selected_model,model_path)
comparison=comparison.merge(group_comparison,on='model',validate='one_to_one')
comparison.to_csv(EVAL_DIR/'model_comparison.csv',index=False)
report.to_csv(EVAL_DIR/'classification_report.csv')
pd.DataFrame(cm,index=GAP_CLASSES,columns=GAP_CLASSES).to_csv(EVAL_DIR/'confusion_matrix.csv')
heldout=test_df[['case_id','mirror_id',TARGET]].copy()
for name,pred in test_preds.items(): heldout[name]=pred
heldout.to_csv(EVAL_DIR/'heldout_predictions.csv',index=False)
group_predictions.to_csv(EVAL_DIR/'grouped_oof_predictions.csv',index=False)
per_mirror.to_csv(EVAL_DIR/'grouped_per_mirror.csv',index=False)
metadata={'selected_model':selected_name,'selection_metric':'training-only 5-fold stratified CV macro F1',
          'feature_columns':FEATURE_COLS,'classes':GAP_CLASSES,'seed':SEED,
          'source_sha256':schema['source_sha256'],'label_source':schema['label_source'],
          'train_rows':len(train_df),'test_rows':len(test_df),'sklearn_version':sklearn.__version__,
          'model_sha256':hashlib.sha256(model_path.read_bytes()).hexdigest(),
          'training_csv_sha256':hashlib.sha256((TRAIN_DIR/'gap_train.csv').read_bytes()).hexdigest(),
          'metrics':comparison.loc[comparison.selected].iloc[0].to_dict(),
          'limitations':['Exhaustive rule-labelled pairs; no observed families.','Reference rule is exact by construction; model approximates it.',
                         'Grouped CV is a diagnostic using all 208 benchmark rows.','Not validated for real-family decisions; no psychometric claim.'],
          'deployment_policy':'Use deterministic rules as baseline; model for demonstration only.'}
(MODEL_DIR/'model_metadata.json').write_text(json.dumps(metadata,indent=2,default=lambda v:v.item() if hasattr(v,'item') else str(v)),encoding='utf-8')
loaded_model=joblib.load(model_path)
assert np.array_equal(loaded_model.predict(X_test),y_pred)
print('Saved and reloaded:',model_path)

print("Training completed. Model:",model_path)
