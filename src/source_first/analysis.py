"""Deterministic observations, not semantic inference."""
from collections import Counter, defaultdict
from .evidence import kind, token, escape, pointer, MISSING, records, Invalid, dump, sha

DISCOVERY = {"discovery", "repeat"}
HOLDOUT = {"holdout"}

def walk(obj, pattern="", actual="", maps=frozenset()):
    yield pattern, actual, obj
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk(v, pattern + ("/@" if pattern in maps else "/k:" + escape(k)), actual + "/" + escape(k), maps)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk(v, pattern + "/*", actual + "/" + str(i), maps)

def map_config(plan):
    return {r["id"]: set(r.get("map_paths", [])) for r in plan["resources"]}

def path_id(resource, pattern):
    return sha(dump([resource,pattern]).encode())[:24]

def ref(r, p): return {"capture_id":r["id"],"pointer":p}

def profile(root, rows, plan, cohorts=DISCOVERY):
    profiles = {}
    maps = map_config(plan)
    for r, obj in records(root,rows,cohorts):
        resource=r["resource"]
        for pattern, actual, value in walk(obj,maps=maps[resource]):
            id_=path_id(resource,pattern)
            if id_ not in profiles:
                profiles[id_] = {"id":id_,"resource":resource,"pattern":pattern,"occurrences":0,"types":Counter(),"distinct":set(),"captures":set(),"empty":Counter(),"examples":[],"length_min":None,"length_max":None,"numeric_min":None,"numeric_max":None,"arrays_with_duplicates":0,"object_key_sets":Counter()}
            p=profiles[id_]; t=kind(value)
            p["occurrences"]+=1; p["types"][t]+=1; p["captures"].add(r["id"])
            if len(p["examples"])<3: p["examples"].append(ref(r,actual))
            # Distinctness for scalar values only; object/array identity has no assumed semantics.
            if t not in {"object","array"}: p["distinct"].add(token(value))
            if t in {"object","array","string"}:
                n=len(value); p["empty"][t]+=int(n==0)
                p["length_min"]=n if p["length_min"] is None else min(n,p["length_min"])
                p["length_max"]=n if p["length_max"] is None else max(n,p["length_max"])
            if t in {"integer","decimal"}:
                p["numeric_min"]=value if p["numeric_min"] is None else min(p["numeric_min"],value)
                p["numeric_max"]=value if p["numeric_max"] is None else max(p["numeric_max"],value)
            if t=="array": p["arrays_with_duplicates"]+=int(len({token(v) for v in value})<len(value))
            if t=="object": p["object_key_sets"][tuple(sorted(value))]+=1
    for p in profiles.values():
        p["distinct_scalars"]=len(p.pop("distinct")); p["capture_count"]=len(p.pop("captures"))
        p["null_count"]=p["types"].get("null",0)
        for k in ("numeric_min","numeric_max"):
            if p[k] is not None: p[k]=str(p[k])
        p["object_key_sets"]=[{"keys":list(k),"count":v} for k,v in sorted(p["object_key_sets"].items())]
        parent, _, tail = p["pattern"].rpartition("/")
        pp=profiles.get(path_id(p["resource"],parent))
        # Fixed object fields: one possible occurrence per object at the immediate parent path.
        if p["pattern"] and tail.startswith("k:") and pp:
            p["parent_object_count"]=pp["types"].get("object",0)
            p["missing_from_parent_objects"]=p["parent_object_count"]-p["occurrences"]
        else: p["parent_object_count"]=p["missing_from_parent_objects"]=None
    return {"cohorts":sorted(cohorts),"paths":sorted(profiles.values(),key=lambda p:(p["resource"],p["pattern"]))}

def selected(root, rows, plan, selector, cohorts):
    maps=map_config(plan)
    for r,obj in records(root,rows,cohorts):
        if r["resource"]!=selector["resource"]: continue
        for pattern,actual,value in walk(obj,maps=maps[r["resource"]]):
            if pattern==selector["pattern"]:
                yield r,actual,value

def key_value(r,value,fields,scope):
    vals=[pointer(value,f) for f in fields]
    ctx=[r["id"] if s=="$capture" else r["cohort"] if s=="$cohort" else r.get("observation_group",MISSING) if s=="$observation" else r["context"].get(s,MISSING) for s in scope]
    if any(v is MISSING or v is None or isinstance(v,(list,dict)) for v in vals+ctx): return None
    return tuple(token(v) for v in ctx+vals)

def key_test(root, rows, plan, spec, cohorts=DISCOVERY):
    counts=Counter(); missing=0; total=0; examples=[]; first={}
    for r,p,v in selected(root,rows,plan,spec["selector"],cohorts):
        total+=1; key=key_value(r,v,spec["fields"],spec["scope"])
        if key is None:
            missing+=1
            if len(examples)<10: examples.append(ref(r,p))
        else:
            counts[key]+=1
            if key in first and len(examples)<10: examples.extend([first[key],ref(r,p)])
            else: first[key]=ref(r,p)
    return {"records":total,"missing_or_nonscalar":missing,"distinct_scoped_keys":len(counts),"duplicate_rows":sum(n-1 for n in counts.values()),"examples":examples[:10],"observed_unique":bool(total and not missing and all(n==1 for n in counts.values()))}

def relation_test(root, rows, plan, spec, cohorts=DISCOVERY):
    # Explicit context fields define comparable groups; no implicit temporal equivalence.
    left=Counter(); right=Counter(); totals=[0,0]; missing=[0,0]; refs=[{},{}]; missing_refs=[]
    for i,(counts,side) in enumerate(zip((left,right),(spec["left"],spec["right"]))):
        for r,p,v in selected(root,rows,plan,side["selector"],cohorts):
            totals[i]+=1
            key=key_value(r,v,side["fields"],side["scope"])
            if key is None:
                missing[i]+=1
                if len(missing_refs)<10: missing_refs.append(ref(r,p))
            else: counts[key]+=1; refs[i].setdefault(key,ref(r,p))
    def side_metrics(a,b,i):
        distribution=Counter()
        for k,n in a.items(): distribution[b.get(k,0)]+=n
        unmatched=distribution.get(0,0)
        examples=[refs[i][k] for k in a if b.get(k,0)==0][:10]
        return {"records":totals[i],"missing_or_nonscalar":missing[i],"matched_records":sum(n for k,n in a.items() if k in b),"unmatched_records":unmatched,"multiple_target_records":sum(n for k,n in a.items() if b.get(k,0)>1),"min_matches_per_usable_record":min(distribution) if distribution else None,"max_matches_per_usable_record":max(distribution) if distribution else None,"distribution":{str(k):v for k,v in sorted(distribution.items())},"unmatched_examples":examples}
    return {"left":side_metrics(left,right,0),"right":side_metrics(right,left,1),"missing_examples":missing_refs}
