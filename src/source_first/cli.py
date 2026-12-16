"""Command line workflow. All outputs remain local unless the operator shares them."""
import argparse
import csv
import http.client
import json
import sys
from pathlib import Path
from urllib.error import URLError
from . import __version__
from .evidence import (ROOT, Invalid, init, load, validate, write, dump, manifest, store, read_limited,
                       http_capture, record_failure, parse_json, safe_raw, decode, pointer, MISSING)
from .analysis import profile, key_test, relation_test
from .gates import gate, approve, is_approved, packet, assess, artifact, NAMES, rubric_hash

def require(root, phase):
    if not is_approved(root,phase): raise Invalid(f'Phase {phase} approval is missing, blocked or stale; run gate and approve first')

def add_capture_args(p):
    p.add_argument('--resource',required=True)
    p.add_argument('--format',choices=['json','csv','ndjson'],default='json')
    p.add_argument('--cohort',choices=['discovery','repeat','holdout'],default='discovery')
    p.add_argument('--context',default='{}',help='JSON object of nonsecret request/scope metadata')
    p.add_argument('--observation-group',help='Explicit cross-resource observation grouping, distinct from request context')
    p.add_argument('--locator',required=True,help='Sanitized source locator; never credentials')

def main(argv=None):
    p=argparse.ArgumentParser(prog='sfdm',description='Source-first data discovery and conceptual modeling')
    p.add_argument('--version',action='version',version=__version__)
    p.add_argument('--workspace','-w',type=Path,default=Path('workspace'),help='Private local workspace (default: ./workspace)')
    sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('init',help='Initialize an empty workspace')
    f=sub.add_parser('capture-file',help='Preserve an existing source export'); add_capture_args(f); f.add_argument('file',type=Path); f.add_argument('--acquired-at',help='Actual source acquisition timestamp (ISO 8601); default is import time'); f.add_argument('--status',choices=['ok','error'],default='ok'); f.add_argument('--http-status',type=int)
    h=sub.add_parser('capture-http',help='Capture one explicitly supplied public HTTPS GET'); add_capture_args(h); h.add_argument('url')
    x=sub.add_parser('record-failure',help='Log a sanitized external acquisition failure without a body'); x.add_argument('--resource',required=True); x.add_argument('--locator',required=True); x.add_argument('--cohort',choices=['discovery','repeat','holdout'],default='discovery'); x.add_argument('--context',default='{}'); x.add_argument('--category',required=True,help='Short nonsecret failure category')
    sub.add_parser('profile',help='Generate deterministic discovery/repeat profile after phase 1 approval')
    for name in ('gate','approve','review-packet','import-review'):
        s=sub.add_parser(name); s.add_argument('phase',type=int,choices=range(1,6))
        if name=='approve': s.add_argument('--reviewer',required=True); s.add_argument('--note',required=True)
        if name=='review-packet': s.add_argument('--out',type=Path,required=True)
        if name=='import-review': s.add_argument('file',type=Path)
    for name in ('test-key','test-relationship'):
        s=sub.add_parser(name); s.add_argument('file',type=Path,help='Single key or relationship specification JSON')
    s=sub.add_parser('schema'); s.add_argument('name',choices=['capture','attempt','plan','profile','entities','relationships','model','review','approval'])
    s=sub.add_parser('evidence'); s.add_argument('capture_id'); s.add_argument('pointer',nargs='?',default=''); s.add_argument('--holdout',action='store_true',help='Explicitly inspect reserved sample after phase 4 approval')
    s=sub.add_parser('diagram',help='Generate conceptual Graphviz DOT after phase 5 approval'); s.add_argument('--out',type=Path,required=True)
    sub.add_parser('status',help='Show current approval validity for all five phases')
    # Dispatch the second command group before argparse handles its nested flags.
    args=list(sys.argv[1:] if argv is None else argv)
    if "engineer" in args:
        i=args.index("engineer")
        if i==0 or (i==2 and args[0] in ("-w","--workspace")):
            from .engineering.cli import main as engineering_main
            return engineering_main(Path(args[1]) if i==2 else Path("workspace"),args[i+1:])
    sub.add_parser("engineer",help="Integration, normalization, MySQL verification and ERD (phases 6–11)")
    a=p.parse_args(argv); root=a.workspace
    try:
        if a.cmd=='init': init(root); print(f'Initialized {root}; edit plan.json before capture.'); return 0
        if a.cmd=='schema': print((ROOT/'contracts'/f'{a.name}.schema.json').read_text(encoding='utf-8'),end=''); return 0
        if a.cmd in ('capture-file','capture-http'):
            context=parse_json(a.context)
            if a.cmd=='capture-file':
                with a.file.open('rb') as f: body=read_limited(f)
                r=store(root,a.resource,body,a.format,a.cohort,context,a.locator,a.acquired_at,a.status,a.http_status,observation_group=a.observation_group)
            else: r=http_capture(root,a.resource,a.url,a.format,a.cohort,context,a.locator,a.observation_group)
            print(dump({k:r[k] for k in ('id','resource','cohort','bytes','sha256','status','parse_status')}),end='')
            return 0 if r['status']=='ok' and r['parse_status']=='valid' else 2
        if a.cmd=='record-failure':
            r=record_failure(root,a.resource,a.cohort,parse_json(a.context),a.locator,a.category); print('Recorded failed attempt '+r['id']); return 0
        if a.cmd=='profile':
            require(root,1); result=validate('profile',profile(root,manifest(root),load(root/'plan.json'))); write(root/'artifacts'/'profile.json',result); print(f'Profile written: {len(result["paths"])} observed paths.'); return 0
        if a.cmd=='gate':
            g=gate(root,a.phase); print(dump(g),end=''); return 0 if g['status']=='ready' else 2
        if a.cmd=='approve': print(dump(approve(root,a.phase,a.reviewer,a.note)),end=''); return 0
        if a.cmd=='status':
            for phase in range(1,6): print(f'Phase {phase}: '+('APPROVED (current)' if is_approved(root,phase) else 'NOT APPROVED'))
            return 0
        if a.cmd=='review-packet':
            result=packet(root,a.phase); write(a.out,result); print(f'Private review packet written to {a.out}'); return 0
        if a.cmd=='import-review':
            review=validate('review',load(a.file)); g=assess(root,a.phase,include_review=False)
            if g['status']!='ready' or review['phase']!=a.phase or review['subject_sha256']!=g['subject_sha256'] or review['rubric_sha256']!=rubric_hash(a.phase): raise Invalid('Review is not bound to current ready deterministic gate')
            write(root/'reviews'/f'phase-{a.phase}.json',review)
            g=gate(root,a.phase); print(dump(g),end=''); return 0 if g['status']=='ready' else 2
        if a.cmd in ('test-key','test-relationship'):
            require(root,2 if a.cmd=='test-key' else 3)
            spec=load(a.file); rows=manifest(root); plan=load(root/'plan.json')
            # Hypothesis tests are exploratory; formal catalog schema enforced at gate.
            result=key_test(root,rows,plan,spec) if a.cmd=='test-key' else relation_test(root,rows,plan,spec)
            print(dump(result),end=''); return 0
        if a.cmd=='evidence':
            r=next((r for r in manifest(root) if r['id']==a.capture_id),None)
            if not r: raise Invalid('Unknown capture')
            if r['cohort']=='holdout':
                if not a.holdout: raise Invalid('Holdout reserved; explicit --holdout and current phase 4 approval required')
                require(root,4)
            if r['status']!='ok' or r['parse_status']!='valid': raise Invalid('Capture not usable')
            obj=pointer(decode(safe_raw(root,r),r['format']),a.pointer)
            if obj is MISSING: raise Invalid('Pointer does not resolve')
            print(repr(obj))  # Decimal values remain exact; this is a diagnostic representation, not JSON.
            return 0
        if a.cmd=='diagram':
            require(root,5); e=artifact(root,'entities'); r=artifact(root,'relationships'); g=assess(root,5)
            lines=['digraph source_concepts {','  rankdir=LR;','  node [shape=box];']
            q=lambda text: json.dumps(text,ensure_ascii=True)
            aliases={x['id']:f'e{i}' for i,x in enumerate(e['entities'])}
            for x in e['entities']: lines.append(f'  {aliases[x["id"]]} [label={q(x["name"]+" ["+x["confidence"]+"]")}];')
            for x in r['relationships']:
                t=g['details']['relationship_tests'][x['id']]; l=t['left']; rr=t['right']
                label=f'{x["name"]} [{x["confidence"]}]\nobserved left→right {l["min_matches_per_usable_record"]}..{l["max_matches_per_usable_record"]}; right→left {rr["min_matches_per_usable_record"]}..{rr["max_matches_per_usable_record"]}\npermitted: unknown'
                lines.append(f'  {aliases[x["left"]["entity_id"]]} -> {aliases[x["right"]["entity_id"]]} [label={q(label)},dir=none];')
            a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_text('\n'.join(lines+['}'])+'\n',encoding='utf-8'); print(f'Wrote {a.out}'); return 0
    except (Invalid,ValueError,OSError,KeyError,TypeError,ArithmeticError,RecursionError,csv.Error,URLError,http.client.HTTPException) as e:
        print('sfdm: '+(str(e) if isinstance(e,Invalid) else type(e).__name__+': input or acquisition failed; inspect local configuration'),file=sys.stderr); return 2
    return 2
