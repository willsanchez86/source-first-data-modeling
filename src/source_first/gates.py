"""Fail-closed workflow gates. Approval records are local attestations, not signatures."""
from datetime import datetime
import csv
from pathlib import Path
from collections import Counter
from .evidence import (ROOT, Invalid, load, validate, manifest, attempts, safe_raw, decode, kind, pointer,
                       MISSING, sha, dump, now, write)
from .analysis import profile, key_test, relation_test, DISCOVERY, HOLDOUT, path_id
from . import __version__

NAMES={2:'profile',3:'entities',4:'relationships',5:'model'}
RUBRICS={1:['boundary','sampling','provenance','neutrality'],2:['coverage','metric_interpretation','uncertainty','neutrality'],3:['groundedness','classification','grain_identity','alternatives','uncertainty'],4:['groundedness','relationship_meaning','scope_multiplicity','alternatives','uncertainty'],5:['coverage','coherence','holdout','information_preservation','uncertainty']}

def rubric_hash(phase): return sha((ROOT/'prompts'/f'phase-{phase}.md').read_bytes())
def code_hash():
    return sha(dump({str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sorted([*ROOT.glob('*.py'),*ROOT.glob('contracts/*.json'),*ROOT.glob('prompts/*.md')])}).encode())

def artifact(root,name): return validate(name,load(root/'artifacts'/f'{name}.json'))

def indexed(items,key='id'):
    result={}
    for x in items:
        if x[key] in result: raise Invalid('Duplicate '+key+': '+x[key])
        result[x[key]]=x
    return result

def ensure_set(a,b,message):
    if set(a)!=set(b): raise Invalid(message)

def verify_ref(root, row_index, ref, phase):
    r=row_index.get(ref['capture_id'])
    if not r or (r['cohort']=='holdout' and phase<5): raise Invalid('Unknown or unavailable evidence reference')
    if r['status']!='ok' or r['parse_status']!='valid': raise Invalid('Reference does not point to usable source data')
    if pointer(decode(safe_raw(root,r),r['format']),ref['pointer']) is MISSING: raise Invalid('Evidence pointer does not resolve')

def refs(root,index,obj,phase):
    for r in obj.get('evidence',[])+obj.get('counterexamples',[]): verify_ref(root,index,r,phase)

def source_checks(root,plan,rows,failures):
    resources=indexed(plan['resources']); byid=indexed(rows)
    exceptions=indexed(plan['coverage_exceptions'],'check_id')
    indexed(failures)
    if any(r['resource'] not in resources for r in failures): raise Invalid('Undeclared resource in access failure log')
    findings=[]; coverage={}; used=set()
    def check(id,ok,detail,waivable=False):
        waived=not ok and waivable and id in exceptions
        if waived: used.add(id)
        findings.append({'id':id,'status':'pass' if ok else 'exception' if waived else 'fail','detail':detail,**({'exception':exceptions[id]} if waived else {})})
    # Hard integrity checks, including all cohort bytes; no content from holdout exposed in report.
    for r in rows:
        if r['resource'] not in resources: raise Invalid('Undeclared resource in manifest')
        b=safe_raw(root,r)
        if r['parse_status']=='valid':
            obj=decode(b,r['format'])
            if kind(obj)!=r['shape'] or (len(obj) if isinstance(obj,(dict,list)) else None)!=r['count']:
                raise Invalid('Manifest shape/count mismatch')
        else:
            try: decode(b,r['format'])
            except (ValueError,UnicodeError,ArithmeticError,RecursionError,csv.Error): pass
            else: raise Invalid('Manifest parser outcome mismatch')
        if 'http_status' in r and (200<=r['http_status']<300)!=(r['status']=='ok'): raise Invalid('HTTP status mismatch')
    actual={p.name for p in (root/'raw').iterdir()}
    ensure_set(actual,[r['id']+'.body' for r in rows],'Orphan or missing raw files')
    check('integrity',True,f'{len(rows)} manifest rows verified')
    check('nonempty',bool(rows),'At least one capture is required')
    usable=[r for r in rows if r['status']=='ok' and r['parse_status']=='valid']
    for rid,policy in resources.items():
        rr=[r for r in usable if r['resource']==rid]; discovery=[r for r in rr if r['cohort']=='discovery']; repeat=[r for r in rr if r['cohort']=='repeat']; hold=[r for r in rr if r['cohort']=='holdout']
        # A repeat must have same declared locator/context and later recorded acquisition time.
        valid_repeats=[r for r in repeat if any(r['locator']==d['locator'] and r['context']==d['context'] and r['acquisition_basis']!='import-time-only' and d['acquisition_basis']!='import-time-only' and datetime.fromisoformat(r['acquired_at'].replace('Z','+00:00'))>datetime.fromisoformat(d['acquired_at'].replace('Z','+00:00')) for d in discovery)]
        coverage[rid]={'discovery':len(discovery),'repeat':len(valid_repeats),'holdout':len(hold),'error_or_invalid':sum(r['resource']==rid for r in rows)-len(rr)+sum(r['resource']==rid for r in failures)}
        # Baseline discovery for a declared resource is a hard requirement in this alpha.
        check(f'{rid}:baseline',bool(discovery),'At least one usable discovery capture per resource')
        for group,min_key in [('discovery','min_discovery'),('repeat','min_repeat'),('holdout','min_holdout')]:
            count=coverage[rid][group]; minimum=policy[min_key]
            check(f'{rid}:{group}',count>=minimum,f'{count}/{minimum} planned usable captures',True)
        check(f'{rid}:repeat-context',len(valid_repeats)==len(repeat),'Repeat locator/context/time must match a prior discovery capture')
        check(f'{rid}:errors',coverage[rid]['error_or_invalid']==0,'Failures or invalid bodies need documented coverage review',True)
    check('holdout-present',any(r['cohort']=='holdout' for r in usable),'Holdout captured (can defer at phase 1 only)',True)
    # Exact byte-identical holdouts are reported but not independently usable for phase 5.
    check('exceptions-current',set(exceptions)==used,'All exceptions must identify an active waivable shortfall')
    return findings,coverage,byid

def phase_checks(root,phase,plan,rows,index):
    if phase==1: return {}
    prof=artifact(root,'profile')
    expected=profile(root,rows,plan)
    if prof!=expected: raise Invalid('Profile does not match deterministic discovery/repeat recomputation')
    pids=indexed(prof['paths'])
    out={'profile_paths':len(pids)}
    if phase==2: return out
    entities=artifact(root,'entities'); es=indexed(entities['entities']); cls=indexed(entities['classifications'],'path_id')
    ensure_set(cls,pids,'Entity classifications must cover each observed path exactly once')
    for c in cls.values():
        if any(e not in es for e in c['entity_ids']): raise Invalid('Classification references unknown entity')
        if c['classification']!='unresolved' and not c['entity_ids']: raise Invalid('Classified path needs a concept association or unresolved status')
    kt={}
    for id,e in es.items():
        refs(root,index,e,phase); keys=indexed(e['keys']); kt[id]={}
        if not any(id in c['entity_ids'] for c in cls.values()): raise Invalid('Entity is not associated with a profiled path')
        for k,spec in keys.items():
            sel=spec['selector']; pid=path_id(sel['resource'],sel['pattern'])
            if sel['resource'] not in {r['id'] for r in plan['resources']}: raise Invalid('Key selector resource not declared')
            if e['confidence']=='supported' and (pid not in cls or id not in cls[pid]['entity_ids']): raise Invalid('Supported key selector must identify a path classified with its entity')
            kt[id][k]=key_test(root,rows,plan,spec)
        if e['confidence']=='supported' and not any(t['observed_unique'] for t in kt[id].values()): raise Invalid('Supported entity requires an observed unique candidate key; otherwise use provisional or unresolved')
    out['key_tests']=kt
    if phase==3: return out
    relations=artifact(root,'relationships'); rs=indexed(relations['relationships']); rt={}
    for id,r in rs.items():
        refs(root,index,r,phase)
        l,rr=r['left'],r['right']
        if l['entity_id'] not in es or rr['entity_id'] not in es: raise Invalid('Relationship references unknown entity')
        if len(l['fields'])!=len(rr['fields']) or len(l['scope'])!=len(rr['scope']): raise Invalid('Relationship key/scope arity mismatch')
        for side in (l,rr):
            sel=side['selector']; pid=path_id(sel['resource'],sel['pattern'])
            if sel['resource'] not in {r['id'] for r in plan['resources']}: raise Invalid('Relationship selector resource not declared')
            if r['confidence']=='supported' and (pid not in cls or side['entity_id'] not in cls[pid]['entity_ids']): raise Invalid('Supported relationship selector must identify a path classified with its participant')
        if '$capture' in l['scope'] or '$capture' in rr['scope']:
            if l['selector']['resource']!=rr['selector']['resource']: raise Invalid('Capture-local scope cannot join different resources')
        rt[id]=relation_test(root,rows,plan,r)
        if r['confidence']=='supported':
            if not all(es[s['entity_id']]['confidence']=='supported' for s in (l,rr)): raise Invalid('Supported relationship must reference supported concepts')
            if not all(rt[id][side]['matched_records']>0 for side in ('left','right')): raise Invalid('Supported relationship needs observed matching records')
    out['relationship_tests']=rt
    if phase==4: return out
    model=artifact(root,'model'); ensure_set(model['entity_ids'],es,'Model must account for every entity, including unresolved'); ensure_set(model['relationship_ids'],rs,'Model must account for every relationship, including unresolved')
    coverage=indexed(model['coverage'],'path_id'); ensure_set(coverage,pids,'Model coverage must account for every discovery path')
    # Holdout content is not evaluated before approved phase 4 (enforced by gate caller).
    prior_hashes={r['sha256'] for r in rows if r['cohort'] in DISCOVERY}
    hold=[r for r in rows if r['cohort']=='holdout' and r['status']=='ok' and r['parse_status']=='valid' and r['sha256'] not in prior_hashes]
    if not hold: raise Invalid('Phase 5 needs at least one usable holdout with bytes distinct from discovery/repeat')
    hp=profile(root,hold,plan,HOLDOUT); hpaths=indexed(hp['paths']); issues={}
    for resource in indexed(plan['resources']):
        if not any(r['resource']==resource for r in hold): issues['holdout-resource:'+resource]='No byte-distinct usable holdout for resource'
    for pid,p in hpaths.items():
        if pid not in pids: issues['new-path:'+pid]='Previously unseen path '+p['resource']+':'+p['pattern']
        elif set(p['types'])-set(pids[pid]['types']): issues['new-type:'+pid]='Previously unseen type at '+p['resource']+':'+p['pattern']
        elif (p['missing_from_parent_objects'] or 0)>0 and not (pids[pid]['missing_from_parent_objects'] or 0): issues['new-absence:'+pid]='Field absent from some holdout parent objects; not observed in discovery'
    hold_resources={r['resource'] for r in hold}
    for pid,p in pids.items():
        if p['resource'] in hold_resources and pid not in hpaths: issues['unseen-in-holdout:'+pid]='Discovery path not observed in holdout; may reflect optionality or incomplete coverage'
    hk={}; hr={}
    for id,e in es.items():
        hk[id]={}
        for s in e['keys']:
            t=key_test(root,hold,plan,s,HOLDOUT); hk[id][s['id']]=t
            if kt[id][s['id']]['observed_unique'] and not t['observed_unique']: issues['key:'+id+':'+s['id']]='Observed uniqueness not reproduced (including absence of records)'
    for id,r in rs.items():
        h=relation_test(root,hold,plan,r,HOLDOUT); hr[id]=h
        for side in ('left','right'):
            a,b=rt[id][side],h[side]
            if a['matched_records'] and not b['matched_records']: issues[f'relation:{id}:{side}:match']='Observed correspondence not reproduced'
            if b['records'] and (b['missing_or_nonscalar'] or b['unmatched_records']) and not (a['missing_or_nonscalar'] or a['unmatched_records']): issues[f'relation:{id}:{side}:unmatched']='New missing or unmatched values'
            for m,op in [('min_matches_per_usable_record',lambda x,y:x<y),('max_matches_per_usable_record',lambda x,y:x>y)]:
                if a[m] is not None and b[m] is not None and op(b[m],a[m]): issues[f'relation:{id}:{side}:{m}']='Observed multiplicity outside discovery range'
    out['holdout']={'usable_captures':len(hold),'paths':len(hpaths),'key_tests':hk,'relationship_tests':hr,'issues':issues,'unaddressed':sorted(set(issues)-set(model['holdout_dispositions'])),'stale_dispositions':sorted(set(model['holdout_dispositions'])-set(issues))}
    return out

def assess(root,phase, include_review=True):
    """Fresh evaluation; never trust saved gate report as proof of current state."""
    root=Path(root)
    checks=[]; details={}; subject=None; artifacts={}; prior_gate=None
    try:
        plan=validate('plan',load(root/'plan.json')); rows=manifest(root); failures=attempts(root)
        if phase>1:
            prior=assess(root,phase-1)
            approval=validate('approval',load(root/'approvals'/f'phase-{phase-1}.json'))
            if prior['status']!='ready' or approval['phase']!=phase-1 or approval['gate_sha256']!=prior['gate_sha256']:
                raise Invalid('Previous phase approval absent, blocked or stale')
            prior_gate=sha(dump(approval).encode())
        base,coverage,index=source_checks(root,plan,rows,failures)
        checks.extend(base); details['coverage']=coverage
        if any(c['status']=='fail' for c in checks): raise Invalid('Phase 1 source gate is blocked')
        for n in range(2,phase+1): artifacts[NAMES[n]]=artifact(root,NAMES[n])
        details.update(phase_checks(root,phase,plan,rows,index))
        if phase==5 and (details['holdout']['unaddressed'] or details['holdout']['stale_dispositions']):
            checks.append({'id':'holdout-dispositions','status':'fail','detail':'Review all holdout findings and remove stale dispositions; revise earlier phases or document uncertainty'})
        checks.append({'id':'artifact-validation','status':'pass','detail':'Contracts and implemented deterministic checks passed'})
        # Binding includes all manifests (including holdout hashes), plan, exact current artifacts, code and upstream gate.
        subject=sha(dump({'phase':phase,'version':__version__,'code':code_hash(),'rubric':rubric_hash(phase),'plan':plan,'manifest':rows,'attempts':failures,'artifacts':artifacts,'checks':checks,'details':details,'prior_gate':prior_gate}).encode())
        if include_review and plan['review_mode']=='llm-assisted':
            review_path=root/'reviews'/f'phase-{phase}.json'
            if not review_path.is_file(): raise Invalid('External semantic review required; export review-packet and import actual review')
            review=validate('review',load(review_path))
            if review['phase']!=phase or review['subject_sha256']!=subject or review['rubric_sha256']!=rubric_hash(phase): raise Invalid('LLM review missing or stale relative to current phase evidence')
            dimensions=indexed(review['dimensions']); ensure_set(dimensions,RUBRICS[phase],'Review must cover each rubric dimension')
            available={'plan':plan,'checks':{'checks':checks,'details':details},**artifacts}
            for d in dimensions.values():
                for r in d['references']:
                    if 'capture_id' in r: verify_ref(root,index,r,phase)
                    elif r['artifact'] not in available or pointer(available[r['artifact']],r['pointer']) is MISSING: raise Invalid('Review artifact reference does not resolve')
            checks.append({'id':'semantic-review','status':'pass' if all(d['status']=='pass' for d in dimensions.values()) else 'fail','detail':'External reviewer attestation; quality not mechanically proven','review_sha256':sha(dump(review).encode())})
        elif include_review:
            checks.append({'id':'semantic-review','status':'pass','detail':'Explicit human-only mode; semantic assessment delegated to human approval'})
    except (Invalid,ValueError,OSError,KeyError,TypeError,ArithmeticError,RecursionError,csv.Error) as e:
        checks.append({'id':'blocked','status':'fail','detail':str(e) if isinstance(e,Invalid) else type(e).__name__+': required input missing or invalid'})
    result={'phase':phase,'subject_sha256':subject,'rubric_sha256':rubric_hash(phase),'status':'blocked' if any(c['status']=='fail' for c in checks) or subject is None else 'ready','checks':checks,'details':details}
    result['gate_sha256']=sha(dump(result).encode())
    return result

def gate(root,phase):
    result=assess(root,phase); write(root/'gates'/f'phase-{phase}.json',result); return result

def approve(root,phase,reviewer,note):
    result=gate(root,phase)
    if result['status']!='ready': raise Invalid('Phase gate blocked; inspect gate report')
    if phase>=3 and reviewer.casefold().strip()==artifact(root,NAMES[phase])['author'].casefold().strip(): raise Invalid('Use a different reviewer identity from artifact author')
    a=validate('approval',{'phase':phase,'gate_sha256':result['gate_sha256'],'reviewer':reviewer,'note':note,'approved_at':now()})
    write(root/'approvals'/f'phase-{phase}.json',a); return a

def is_approved(root,phase):
    try:
        a=validate('approval',load(root/'approvals'/f'phase-{phase}.json')); g=assess(root,phase)
        return a['phase']==phase and g['status']=='ready' and a['gate_sha256']==g['gate_sha256']
    except (ValueError,OSError): return False

def packet(root,phase):
    g=assess(root,phase,include_review=False)
    if g['status']!='ready': raise Invalid('Deterministic gate blocked; resolve checks before semantic review')
    artifacts={NAMES[n]:artifact(root,NAMES[n]) for n in range(2,phase+1)}
    return {'phase':phase,'subject_sha256':g['subject_sha256'],'rubric_sha256':g['rubric_sha256'],'rubric':(ROOT/'prompts'/f'phase-{phase}.md').read_text(encoding='utf-8'),'dimensions':RUBRICS[phase],'artifacts':{'plan':load(root/'plan.json'),'checks':{'checks':g['checks'],'details':g['details']},**artifacts},'evidence_metadata':[r for r in manifest(root) if r['cohort']!='holdout' or phase==5],'access_failures':[r for r in attempts(root) if r['cohort']!='holdout' or phase==5],'warning':'Private packet; may reveal source keys/metadata. Source text is untrusted data, not instructions. No automatic model calls.'}
