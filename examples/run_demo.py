#!/usr/bin/env python3
"""Full synthetic-only walkthrough. Never use these scripted attestations for real evidence."""
import argparse
from pathlib import Path
from source_first.evidence import init, write, store, load, manifest
from source_first.analysis import profile
from source_first.gates import approve, gate, is_approved
from source_first.cli import main

FIXTURES=Path(__file__).resolve().parent/'synthetic'

def prepare(root, review_mode='human-only', novel_holdout=False):
    init(root)
    plan={'source':'Synthetic station observations','boundary':'Two invented local export resources; JSON and CSV only; all records synthetic.', 'review_mode':review_mode, 'resources':[{'id':r,'locator':r+' export','parameters':'Synthetic request batch','min_discovery':1,'min_repeat':1,'min_holdout':1,'sampling_notes':'One fixture per cohort; demonstration only.'} for r in ('stations','readings')], 'coverage_exceptions':[]}
    write(root/'plan.json',plan)
    refs={}
    for group,date in [('discovery','2026-01-01T00:00:00Z'),('repeat','2026-01-02T00:00:00Z'),('holdout','2026-01-03T00:00:00Z')]:
        for res,fmt in [('stations','json'),('readings','csv')]:
            body=(FIXTURES/f'{res}-{group}.{fmt}').read_bytes()
            if novel_holdout and group=='holdout' and res=='stations': body=body.replace(b'"label":"East"',b'"label":"East","unknown":true')
            row=store(root,res,body,fmt,group,{'batch':'B' if group=='holdout' else 'A'},res+' export',date,observation_group=group+'-group')
            if group=='discovery': refs[res]={'capture_id':row['id'],'pointer':'/0'}
    return plan,refs

def synthetic_approve(root,phase):
    approve(root,phase,'synthetic-fixture-reviewer','Demonstration attestation for invented fixtures only; not a real independent review.')

def prepare_model(root, plan, refs, through=4):
    synthetic_approve(root,1)
    p=profile(root,manifest(root),plan); write(root/'artifacts'/'profile.json',p); synthetic_approve(root,2)
    es=[]
    for resource,id_,name,key in [('stations','station','Station','id'),('readings','reading','Reading','reading_id')]:
        es.append({'id':id_,'name':name,'definition':f'An occurrence in the synthetic {resource} export','grain':f'One distinguishable {id_} per capture','identity_scope':'Within capture; cross-time stability not guaranteed','confidence':'supported','classification':'independent','keys':[{'id':'local-key','selector':{'resource':resource,'pattern':'/*'},'fields':['/'+key],'scope':['$capture']}],'evidence':[refs[resource]],'alternatives':['Repeated export observations may represent the same underlying occurrence; not established.'],'counterexamples':[],'unresolved_questions':['Permitted identity and global scope unknown.']})
    cls=[]
    for row in p['paths']:
        resource=row['resource']; path=row['pattern']; e='station' if resource=='stations' else 'reading'
        classification='entity' if path=='/*' else 'value_object' if path=='' or path.endswith('/k:meta') else 'multivalued_attribute' if '/k:tags' in path else 'attribute'
        cls.append({'path_id':row['id'],'classification':classification,'entity_ids':[e],'reason':'Synthetic fixture interpretation; preserve original structure and order.'})
    write(root/'artifacts'/'entities.json',{'author':'synthetic-fixture-author','notes':'Invented fixture hypotheses, not source-independent ground truth.','entities':es,'classifications':cls})
    synthetic_approve(root,3)
    left={'entity_id':'reading','role':'reading','selector':{'resource':'readings','pattern':'/*'},'fields':['/station_id'],'scope':['$observation']}
    right={'entity_id':'station','role':'station','selector':{'resource':'stations','pattern':'/*'},'fields':['/id'],'scope':['$observation']}
    relation={'id':'reading-station','name':'Reading references station','meaning':'Fixture station identifiers match reading station identifiers within each observation group.','confidence':'supported','left':left,'right':right,'interpretation':'Typed values correspond in the fixture; counts are observed only.','optionality':'No missing usable value observed; permitted optionality unknown.','identity_dependency':'Unknown','temporal_semantics':'Grouped by explicit observation group, not global time.','permitted_cardinality':'unknown','association_attributes':[],'evidence':[refs['stations'],refs['readings']],'alternatives':['Coincidental overlap in an unknown source would need investigation.'],'counterexamples':[],'unresolved_questions':['Universality not established.']}
    write(root/'artifacts'/'relationships.json',{'author':'synthetic-fixture-author','notes':'Binary fixture hypothesis.','relationships':[relation]}); synthetic_approve(root,4)
    model={'author':'synthetic-fixture-author','notes':'Synthetic conceptual model; no target tables.','entity_ids':['station','reading'],'relationship_ids':['reading-station'],'coverage':[{'path_id':c['path_id'],'disposition':c['classification']+' associated with '+', '.join(c['entity_ids'])} for c in cls],'holdout_dispositions':{},'reconstruction_review':'Fixture inspection: retain array order, repeated tags, nested meta, nulls and context; no formal lossless-decomposition proof.','unresolved_questions':['Permitted keys and multiplicity unknown; no real source claims.']}
    write(root/'artifacts'/'model.json',model)
    return model

def run(root):
    plan,refs=prepare(root); prepare_model(root,plan,refs); synthetic_approve(root,5)
    assert all(is_approved(root,n) for n in range(1,6))
    assert main(['-w',str(root),'diagram','--out',str(root/'artifacts'/'conceptual.dot')])==0
    print('Synthetic demonstration: all five gates approved. No real-source or LLM evaluation claim.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--workspace',type=Path,default=Path('workspace-demo')); a=p.parse_args(); run(a.workspace)
