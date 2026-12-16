"""Fail-closed engineering gates; all inputs and outputs are local, versioned by content."""
from pathlib import Path
from ..evidence import Invalid, load, write, dump, sha, now, validate, pointer, MISSING
from . import model, mysql

PHASES = {
    6: ("integration", ["mapping_coverage", "semantic_identity", "requirements_scope"]),
    7: ("dependencies", ["candidate_dispositions", "semantic_support", "discovery_limits"]),
    8: ("logical_schema", ["normalization", "mapping_reconstruction", "known_limitations"]),
    9: ("physical_schema", ["physical_constraints", "migration_scope", "load_strategy"]),
    10: ("mysql_verification", ["test_adequacy", "baseline_preservation", "verification_limits"]),
    11: ("release", ["verified_erd", "artifact_integrity", "release_scope"]),
}

def digest(obj):
    return sha(dump(obj).encode())

def code_hash():
    root=Path(__file__).resolve().parents[1]
    return digest({str(p.relative_to(root)):sha(p.read_bytes()) for p in sorted(root.rglob("*"))
                   if p.is_file() and p.suffix in (".py",".json",".md")})

def path(root,name):
    return root/"artifacts"/(name+".json")

def same(root,name,expected):
    if load(path(root,name))!=expected:
        raise Invalid("Missing/stale "+name+"; regenerate its phase output")
    return expected

def inputs(root):
    c=model.config(root); sources=model.source_inputs(root,c)
    b=model.check_integration(root,c,sources)
    return c,sources,b

def make_discovery(root):
    require(root,6)
    c,s,b=inputs(root)
    result=model.discover_all(root,c,s)
    write(path(root,"dependency-discovery"),result)
    return result

def logical(root,c,s,report):
    n=model.normalized(root,c,s,report)
    # Test all approved capture cohorts, after every source has passed Phase 5.
    batch=model.transform(c,s,n,{"discovery","repeat","holdout"})
    n["transformed_counts"]={k:len(v) for k,v in batch["rows"].items()}
    mappings=[]
    base=model.baseline(root,c)
    for m in c["mapping"]["paths"]:
        observed=next(x for x in s[m["source"]]["profile"]["paths"] if x["id"]==m["id"])
        record={**m,"resource":observed["resource"],"pattern":observed["pattern"]}
        if m["disposition"]=="map":
            record["physical_columns"]=[{"table":t["id"],"column":m["column"],"role":"mapped_fact"}
                for t in n["relations"] if t["logical_relation"]==m.get("target") and m.get("column") in t["columns"]]
            if m["target"] in base["tables"]:
                record["physical_columns"].append({"table":m["target"],"column":m["column"],"role":"read_only_match"})
                for r in c["relations"]:
                    for projection in r["projections"]:
                        if projection["source"]!=m["source"]: continue
                        for col,field in projection["fields"].items():
                            if not isinstance(field,dict) or "lookup" not in field:continue
                            rule=next(x for x in c["identity_rules"] if x["id"]==field["lookup"])
                            selector=projection["selector"]
                            pat=selector["pattern"]+"".join("/k:"+x for x in field["pointer"].split("/")[1:])
                            if model.path_id(selector["resource"],pat)==m["id"] and rule["target_table"]==m["target"] and rule["match_column"]==m["column"]:
                                record["physical_columns"].extend({"table":t["id"],"column":col,"role":"resolved_identity"} for t in n["relations"] if t["logical_relation"]==r["id"] and col in t["columns"])
        mappings.append(record)
    n["source_to_target_mapping"]=mappings
    return n,batch

def make_logical(root):
    require(root,7)
    c,s,b=inputs(root)
    n,batch=logical(root,c,s,load(path(root,"dependency-discovery")))
    write(path(root,"normalized-model"),n)
    return n

def physical(root,c,s,b,n,batch):
    p=mysql.compile_model(n,b)
    for k,t in p["tables"].items():
        for f in t["foreign_keys"]:
            if f["target"] in p["tables"]:
                available={tuple(r[a] for a in f["target_columns"]) for r in batch["rows"][f["target"]]}
                if any(tuple(r[a] for a in f["columns"]) not in available for r in batch["rows"][k]):
                    raise Invalid("Transformed fixture contains orphan foreign key: "+k)
    p["baseline_findings"]=[{"table":k,"finding":f} for k,t in b["tables"].items()
                            for f in (["missing primary key"] if not t["primary_key"] else [])+
                            (["non-InnoDB engine"] if t["engine"]!="InnoDB" else [])]
    p["baseline_policy"]="Existing metadata must remain identical; legacy normalization not certified."
    return p

def make_physical(root):
    require(root,8)
    c,s,b=inputs(root); n=load(path(root,"normalized-model"))
    batch=model.transform(c,s,n,{"discovery","repeat","holdout"})
    p=physical(root,c,s,b,n,batch)
    write(path(root,"physical-model"),p); write(path(root,"transformed-batch"),batch)
    (root/"artifacts"/sql_name(p)).write_bytes(p["ddl"].encode("utf-8"))
    return p

def sql_name(p):
    return "migration.sql" if p["mode"]=="additive" else "schema.sql"

def dimensions(phase):
    return PHASES[phase][1]

def rubric_hash(phase):
    return digest({"phase":phase,"dimensions":dimensions(phase),"policy":"All dimensions pass with evidence references; review cannot override deterministic checks."})

def approval(root,phase,g):
    a=validate("engineering-approval",load(root/"approvals"/f"phase-{phase}.json"))
    if a["phase"]!=phase or a["gate_sha256"]!=digest(g) or g["status"]!="ready":
        raise Invalid("Phase "+str(phase)+" approval is stale or blocked")
    if a["reviewer"].strip().casefold()==load(root/"integration.json")["author"].strip().casefold():
        raise Invalid("Approval reviewer must differ from integration author")
    return a

def test_ids(p):
    ids={"ddl_and_metadata","transformed_load","repeat_import","stored_fact_reconciliation"}
    for name,t in p["tables"].items():
        # Match exact IDs recorded by mysql.verify.
        ids.add("pk:"+name)
        ids.update("null:"+name+":"+a for a,c in t["columns"].items() if not c["nullable"])
        ids.update("unique:"+name+":"+str(i) for i,_ in enumerate(t["unique_keys"]))
        ids.update("fk:"+name+":"+str(i) for i,_ in enumerate(t["foreign_keys"]))
        ids.update("check:"+name+":"+a for a,c in t["columns"].items() if c["type"]=="BOOLEAN")
    return ids

def assess(root,phase,include_review=True):
    try:
        c,s,b=inputs(root)
        subject={"configuration":c,"source_approvals":{k:v["approval"] for k,v in s.items()},
                 "baseline":b,"code_sha256":code_hash(),"phase":phase}
        for n in range(6,phase):
            g=assess_single(root,n,c,s,b,dict(subject,phase=n),True,subject.get("prior"))
            a=approval(root,n,g)
            subject["prior"]=digest(a)
        return assess_single(root,phase,c,s,b,subject,include_review,subject.get("prior"))
    except (Invalid,OSError,KeyError,ValueError,TypeError) as e:
        return {"phase":phase,"status":"blocked","reason":str(e) if isinstance(e,Invalid) else "Missing or invalid engineering artifact: "+type(e).__name__}

def assess_single(root,phase,c,s,b,subject,include_review,prior):
    details={"rule_catalog":load(Path(__file__).with_name("rules.json")),"scope":c["scope"],"requirements":c["requirements"],"workload":c["workload"],
             "source_approvals":subject["source_approvals"],"baseline_sha256":digest(b)}
    if phase>=6:
        details["integration"]={"mapping":c["mapping"],"relations":c["relations"],"identity_rules":c["identity_rules"]}
    if phase>=7:
        report=same(root,"dependency-discovery",model.discover_all(root,c,s))
        rows,_,_=model.projections(c,s,{"discovery","repeat"})
        _,decisions,dispositions=model.decision_set(root,c,report,rows)
        details["discovery"]=report; details["decisions"]=decisions; details["dispositions"]=dispositions
    if phase>=8:
        n,batch=logical(root,c,s,report); same(root,"normalized-model",n)
        details["normalized_model"]=n
    if phase>=9:
        p=physical(root,c,s,b,n,batch); same(root,"physical-model",p); same(root,"transformed-batch",batch)
        if (root/"artifacts"/sql_name(p)).read_bytes()!=p["ddl"].encode():
            raise Invalid("Generated SQL differs from current model")
        details["physical_model"]=p; details["batch_sha256"]=digest(batch)
    if phase>=10:
        v=load(path(root,"mysql-verification"))
        if v.get("status")!="pass" or v.get("engine")!="mysql" or v.get("version")!=p["version"] or v.get("ddl_sha256")!=p["ddl_sha256"] or v.get("batch_sha256")!=digest(batch) or v.get("baseline_sha256")!=digest(b) or v.get("code_sha256")!=subject["code_sha256"] or v.get("phase9_approval")!=digest(load(root/"approvals/phase-9.json")):
            raise Invalid("Current real MySQL verification is missing, failed or stale")
        ids=[t["id"] for t in v["tests"] if t["status"]=="pass"]
        if set(ids)!=test_ids(p) or len(ids)!=len(v["tests"]) or len(ids)!=len(set(ids)) or mysql.compare(p,v["introspection"],b):
            raise Invalid("Verification test coverage or deployed metadata mismatch")
        details["mysql_verification"]=v
    if phase>=11:
        from .export import check_package
        details["release"]=check_package(root,p,v)
    subject["prior"]=prior
    subject["details"]=details
    result={"phase":phase,"status":"ready","subject_sha256":digest(subject),"rubric_sha256":rubric_hash(phase),"details":details}
    if include_review and c["review_mode"]=="llm-assisted":
        r=validate("engineering-review",load(root/"reviews"/f"phase-{phase}.json"))
        if r["phase"]!=phase or r["subject_sha256"]!=result["subject_sha256"] or r["rubric_sha256"]!=result["rubric_sha256"]:
            raise Invalid("Stale engineering review")
        ids=[x["id"] for x in r["dimensions"]]
        if set(ids)!=set(dimensions(phase)) or len(ids)!=len(set(ids)) or any(x["status"]!="pass" for x in r["dimensions"]):
            raise Invalid("Engineering review missing, failed or uncertain dimensions")
        for x in r["dimensions"]:
            if any(not ref.startswith("/details/") or pointer(result,ref) is MISSING for ref in x["references"]):
                raise Invalid("Review references must resolve to current gate evidence")
        result["review"]=r
    return result

def require(root,phase):
    g=assess(root,phase)
    if g["status"]!="ready":
        raise Invalid("Phase "+str(phase)+" blocked: "+g["reason"])
    return approval(root,phase,g)

def approve(root,phase,reviewer,note):
    g=assess(root,phase)
    if g["status"]!="ready":
        raise Invalid(g["reason"])
    if reviewer.strip().casefold()==model.config(root)["author"].strip().casefold():
        raise Invalid("Independent reviewer required")
    a=validate("engineering-approval",{"phase":phase,"gate_sha256":digest(g),"reviewer":reviewer,"note":note,"approved_at":now()})
    write(root/"approvals"/f"phase-{phase}.json",a)
    return a

def verify(root,database):
    require(root,9)
    c,s,b=inputs(root); p=load(path(root,"physical-model")); batch=load(path(root,"transformed-batch"))
    write(path(root,"mysql-verification"),{"status":"blocked","reason":"Verification started; no current pass"})
    result=mysql.verify(database,p,b,batch,c)
    result["code_sha256"]=code_hash()
    result["phase9_approval"]=digest(load(root/"approvals/phase-9.json"))
    write(path(root,"mysql-verification"),result)
    return result
