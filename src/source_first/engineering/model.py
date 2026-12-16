"""Integration manifests, evidence-linked projections, typed transforms and runtime rows."""
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path
import json
import re

from ..analysis import selected, path_id, DISCOVERY, HOLDOUT
from ..evidence import Invalid, MISSING, dump, load, manifest, pointer, sha, validate, decode
from ..gates import assess, artifact, is_approved
from .relational import DEFAULTS, MAX_ATTRIBUTES, metrics, fd, closure, synthesize, discover

NAME = re.compile(r"[a-z][a-z0-9_]{0,62}\Z")
TYPE = re.compile(r"(?:BIGINT|BOOLEAN|DATE|DATETIME\(6\)|VARCHAR\([1-9][0-9]{0,3}\)|DECIMAL\([1-9][0-9]?,[0-9]{1,2}\))\Z")


def ident(s):
    if not isinstance(s,str) or not NAME.fullmatch(s):
        raise Invalid("Unsafe/unsupported identifier; use lowercase snake_case, max 63 characters")
    return s


def q(s):
    return "`" + ident(s) + "`"


def sql_type(t):
    if not TYPE.fullmatch(t):
        raise Invalid("Unsupported type: choose BIGINT, BOOLEAN, DATE, DATETIME(6), VARCHAR(n) or DECIMAL(p,s)")
    if t.startswith("VARCHAR") and int(t[8:-1]) > 1024:
        raise Invalid("VARCHAR length outside supported range")
    if t.startswith("DECIMAL"):
        p,s=map(int,t[8:-1].split(","))
        if not 0 <= s <= min(p,30) or p>65:
            raise Invalid("Invalid DECIMAL precision/scale")
    return t


def convert(value, col):
    if value is MISSING:
        raise Invalid("Mapped value absent; no implicit coercion or default")
    if value is None:
        if col["nullable"]:
            return None
        raise Invalid("Required value is null")
    t=sql_type(col["type"])
    try:
        if t.startswith("VARCHAR"):
            if not isinstance(value,str) or len(value)>int(t[8:-1]):
                raise Invalid("String value incompatible with declared length/type")
            # Use NO PAD binary collation and forbid trailing spaces for portable identity.
            if value.endswith(" "):
                raise Invalid("Trailing-space strings require an explicit transformation")
            return value
        if t == "BIGINT":
            if isinstance(value,bool) or not (isinstance(value,int) or isinstance(value,str) and re.fullmatch(r"-?(0|[1-9][0-9]*)",value)):
                raise Invalid("Integer conversion requires canonical integer")
            n=int(value)
            if not -(2**63)<=n<2**63:
                raise Invalid("BIGINT overflow")
            return n
        if t == "BOOLEAN":
            if type(value) is not bool:
                raise Invalid("Boolean requires actual boolean")
            return int(value)
        if t.startswith("DECIMAL"):
            if isinstance(value,bool) or not isinstance(value,(Decimal,int,str)):
                raise Invalid("Decimal requires exact numeric or decimal string")
            p,s=map(int,t[8:-1].split(","))
            with localcontext() as ctx:
                ctx.prec=max(80,p+10)
                d=Decimal(value)
                if not d.is_finite() or abs(d)>=Decimal(10)**(p-s) or d.quantize(Decimal(1).scaleb(-s))!=d:
                    raise Invalid("Decimal overflow or precision loss")
                return format(d.quantize(Decimal(1).scaleb(-s)),"f")
        if t=="DATE":
            if not isinstance(value,str) or date.fromisoformat(value).isoformat()!=value or date.fromisoformat(value).year<1000:
                raise Invalid("DATE requires YYYY-MM-DD")
            return value
        if t=="DATETIME(6)":
            if not isinstance(value,str):
                raise Invalid("DATETIME requires explicit ISO value")
            d=datetime.fromisoformat(value)
            if d.tzinfo is not None or not 1000<=d.year<=9999:
                raise Invalid("DATETIME requires naive, already normalized time")
            return d.isoformat(sep=" ",timespec="microseconds")
    except (ValueError, InvalidOperation, OverflowError) as e:
        if isinstance(e,Invalid):
            raise
        raise Invalid("Value incompatible with declared type") from e
    raise Invalid("Unsupported conversion")


def config(root):
    c=validate("engineering-plan",load(root/"integration.json"))
    for key in ("relations","sources","requirements"):
        ids=[r["id"] for r in c[key]]
        if len(ids)!=len(set(ids)):
            raise Invalid("Duplicate "+key+" ID")
    if c["target"]["dialect"]!="mysql" or not c["target"]["version"].startswith("8.4."):
        raise Invalid("This implementation supports MySQL 8.4 only")
    targets={r["id"]:r for r in c["relations"]}
    requirements={r["id"] for r in c["requirements"]}
    for r in targets.values():
        ident(r["id"])
        if len(r["columns"])>MAX_ATTRIBUTES:
            raise Invalid("Logical relation exceeds exact proof bound")
        for x,col in r["columns"].items():
            ident(x); sql_type(col["type"])
        for k in r["keys"]:
            if not set(k)<=r["columns"].keys() or any(r["columns"][a]["nullable"] for a in k):
                raise Invalid("Candidate key must reference nonnullable defined attributes")
        if not set(r["requirements"])<=requirements or (r["origin"]!="source" and not r["requirements"]):
            raise Invalid("Non-source relation needs approved requirement lineage")
        if r.get("test_fixtures") and (r["origin"]=="source" or r["projections"]):
            raise Invalid("Test-only authored fixtures are for non-source relations without projections")
        if not r["projections"] and not r.get("test_fixtures"):
            raise Invalid("Each relation requires projected evidence or explicit requirement-backed test fixtures")
        for row in r.get("test_fixtures",[]):
            if set(row)!=set(r["columns"]):
                raise Invalid("Requirement fixture must cover every declared attribute")
        for p in r["projections"]:
            if set(p["fields"])!=set(r["columns"]):
                raise Invalid("Every projected column requires explicit selector")
    return c


def baseline(root,c):
    if c["target"]["environment"]=="greenfield":
        return {"tables": {},"version":c["target"]["version"]}
    base=validate("target-snapshot",load(root/"target-schema.json"))
    if base["version"]!=c["target"]["version"] or not base["tables"]:
        raise Invalid("Brownfield requires version-matched nonempty target introspection")
    return base


def source_inputs(root,c):
    out={}
    for s in c["sources"]:
        p=(root/s["workspace"]).resolve()
        if not is_approved(p,5):
            raise Invalid("Source "+s["id"]+" has no current phase 5 approval")
        approval=load(p/"approvals"/"phase-5.json")
        out[s["id"]]={"path":p,"approval":approval,"profile":artifact(p,"profile"),
                      "entities":artifact(p,"entities"),"model":artifact(p,"model"),
                      "plan":load(p/"plan.json")}
    return out


def check_integration(root,c,sources):
    concepts={(sid,e["id"]) for sid,s in sources.items() for e in s["entities"]["entities"]}
    paths={(sid,x["id"]) for sid,s in sources.items() for x in s["profile"]["paths"]}
    rel={r["id"]:r for r in c["relations"]}
    b=baseline(root,c)
    for field,expected in (("entities",concepts),("paths",paths)):
        rows=c["mapping"][field]
        ids=[(r["source"],r["id"]) for r in rows]
        if set(ids)!=expected or len(ids)!=len(expected):
            raise Invalid("Mapping must account for every source "+field+" exactly once")
        for row in rows:
            if row["disposition"]=="map":
                target=row.get("target")
                if target not in rel and target not in b["tables"]:
                    raise Invalid("Unknown mapped target relation")
                if field=="paths" and row.get("column") not in (rel[target]["columns"] if target in rel else b["tables"][target]["columns"]):
                    raise Invalid("Unknown mapped target attribute")
            elif row["disposition"]=="unresolved":
                raise Invalid("Unresolved source mapping needs explicit retain/exclude disposition or a resolved mapping")
            elif row.get("target") or row.get("column"):
                raise Invalid("Retained/excluded mapping cannot claim a target")
    for r in c["relations"]:
        for p in r["projections"]:
            if p["source"] not in sources:
                raise Invalid("Unknown projection source")
            s=sources[p["source"]]
            observed={x["id"] for x in s["profile"]["paths"]}
            rid=p["selector"]["resource"]; pattern=p["selector"]["pattern"]
            if path_id(rid,pattern) not in observed:
                raise Invalid("Projection selector not observed in approved profile")
            # The pointer-to-structural-path linkage for fixed scalar object fields is exact.
            for col,field in p["fields"].items():
                if isinstance(field, dict) and "lookup" in field:
                    rule=next((x for x in c["identity_rules"] if x["id"]==field["lookup"]),None)
                    if not rule or not field["pointer"].startswith("/"):
                        raise Invalid("Lookup needs a known rule and explicit observed field pointer")
                    pid=path_id(rid,pattern+"".join("/k:"+v for v in field["pointer"].split("/")[1:]))
                    entry=next((m for m in c["mapping"]["paths"] if m["source"]==p["source"] and m["id"]==pid),None)
                    if not entry or entry["disposition"]!="map" or entry.get("target")!=rule["target_table"] or entry.get("column")!=rule["match_column"]:
                        raise Invalid("Lookup must map the source path to the existing target match attribute")
                if isinstance(field, str) and field.startswith("/"):
                    parts=field.split("/")[1:]
                    if any(re.fullmatch(r"[0-9]+",v) for v in parts):
                        raise Invalid("Array indexing in projections is unsupported; select array occurrences instead")
                    pid=path_id(rid,pattern+"".join("/k:"+v for v in parts))
                    mapped=next((m for m in c["mapping"]["paths"] if m["source"]==p["source"] and m["id"]==pid),None)
                    if not mapped or mapped["disposition"]!="map" or mapped.get("target")!=r["id"] or mapped.get("column")!=col:
                        raise Invalid("Projection has no matching source-path disposition")
    for m in c["mapping"]["paths"]:
        if m["disposition"]!="map":
            continue
        if m["target"] not in rel:
            matched=False
            for r in c["relations"]:
                for p in r["projections"]:
                    for f in p["fields"].values():
                        if not isinstance(f,dict) or "lookup" not in f or p["source"]!=m["source"]:
                            continue
                        rule=next((x for x in c["identity_rules"] if x["id"]==f["lookup"]),None)
                        pat=p["selector"]["pattern"]+"".join("/k:"+v for v in f["pointer"].split("/")[1:])
                        if rule and rule["target_table"]==m["target"] and rule["match_column"]==m["column"] and path_id(p["selector"]["resource"],pat)==m["id"]:
                            matched=True
            if not matched: raise Invalid("Existing mapped attribute has no executable exact lookup")
            continue
        r=rel[m["target"]]
        found=False
        for p in r["projections"]:
            f=p["fields"].get(m["column"])
            if p["source"]==m["source"] and isinstance(f,str) and f.startswith("/"):
                pat=p["selector"]["pattern"]+"".join("/k:"+v for v in f.split("/")[1:])
                found |= path_id(p["selector"]["resource"],pat)==m["id"]
        if not found:
            raise Invalid("Mapped path has no executable projection; mark retained or implement mapping")
    # Require explicit owned/readonly boundaries. No changes or writes to baseline tables in this slice.
    if set(rel)&set(b["tables"]):
        raise Invalid("Use existing baseline tables only as readonly matching/reference targets; additive migrations only")
    for rule in c["identity_rules"]:
        if rule["target_table"] not in b["tables"]:
            raise Invalid("Identity rule requires an existing read-only target")
        table=b["tables"][rule["target_table"]]
        if rule["match_column"] not in table["columns"] or rule["return_column"] not in table["columns"]:
            raise Invalid("Unknown identity match/return attribute")
        if [rule["match_column"]] not in [table["primary_key"],*table["unique_keys"]] or table["columns"][rule["match_column"]]["nullable"]:
            raise Invalid("Automatic identity matching requires an enforced non-null unique target key")
        if rule["on_unresolved"]!="block":
            raise Invalid("Only fail-closed unresolved identity handling is supported by this implementation")
    ids=[r["id"] for r in c["identity_rules"]]
    if len(ids)!=len(set(ids)):
        raise Invalid("Duplicate identity rules")
    # Lookup rows are private initial matching evidence; exact verification rechecks against live clone.
    for rule in c["identity_rules"]:
        if rule["id"] not in c["reference_rows"]:
            raise Invalid("Missing explicitly provided reference rows for identity rule")
    return b


def lookup(rule, refs, value):
    # Compare typed values without string casts. Never choose arbitrarily.
    if value is None or value is MISSING:
        return "unmatched",None
    same=[r for r in refs if type(r.get(rule["match_column"])) is type(value) and r.get(rule["match_column"])==value]
    if len(same)!=1:
        return "ambiguous" if same else "unmatched",None
    matched=same[0].get(rule["return_column"])
    return ("matched",matched) if matched is not None else ("unmatched",None)


def mapped_row(r,p,obj,ctx,c,provenance,decisions):
    row={}
    for name,field in p["fields"].items():
        if isinstance(field,str):
            value=pointer(obj,field)
        elif "context" in field:
            value=ctx.get(field["context"],MISSING)
        elif "constant" in field:
            value=field["constant"]
        elif "lookup" in field:
            rule=next((x for x in c["identity_rules"] if x["id"]==field["lookup"]),None)
            if not rule:
                raise Invalid("Unknown identity rule")
            external=pointer(obj,field["pointer"])
            status,value=lookup(rule,c["reference_rows"][rule["id"]],external)
            # Evidence references rather than exposed values in error diagnostics.
            decisions.append({"rule":rule["id"],"status":status,"evidence":provenance})
            if status!="matched":
                raise Invalid("Identity resolution "+status+"; publication blocked")
        else:
            raise Invalid("Unknown mapping operator")
        row[name]=convert(value,r["columns"][name])
    return row


def projections(c,sources,cohorts):
    rows={r["id"]:[] for r in c["relations"]}; decisions=[]; counts=Counter()
    for r in c["relations"]:
        for item in r.get("test_fixtures",[]):
            rows[r["id"]].append({k:convert(v,r["columns"][k]) for k,v in item.items()})
            counts[r["id"]]+=1
        for p in r["projections"]:
            s=sources[p["source"]]; workspace=s["path"]
            for capture,actual,obj in selected(workspace,manifest(workspace),s["plan"],p["selector"],cohorts):
                ev={"source":p["source"],"capture_id":capture["id"],"pointer":actual}
                row=mapped_row(r,p,obj,capture["context"],c,ev,decisions)
                rows[r["id"]].append(row); counts[r["id"]]+=1
    return rows,decisions,dict(counts)


def key_rows(relation, rows):
    # Set semantics allowed only for identical repeated facts, never conflicting keys.
    keys=relation["keys"]
    seen=[{} for _ in keys]; unique={}
    for row in rows:
        t=tuple((k,row[k]) for k in sorted(row))
        for ks,d in zip(keys,seen):
            k=tuple(row[a] for a in ks)
            if any(v is None for v in k) or (k in d and d[k]!=t):
                raise Invalid("Candidate key has null or conflicting facts in projected population: "+relation["id"])
            d[k]=t
        unique[t]=row
    return list(unique.values())


def discover_all(root,c,sources):
    rows,_,counts=projections(c,sources,DISCOVERY)
    out=[]
    for r in c["relations"]:
        key_rows(r,rows[r["id"]])
        if not rows[r["id"]] and r["projections"]:
            raise Invalid("No discovery rows for projected relation")
        out.append(discover(r,rows[r["id"]],c["dependency_config"]))
    return {"relations":out,"projected_counts":counts,"configuration":c["dependency_config"]}


def decision_set(root,c,report,rows):
    d=validate("dependency-decisions",load(root/"dependency-decisions.json"))
    if d["discovery_hash"]!=sha(dump(report).encode()):
        raise Invalid("Dependency decisions stale relative to discovery")
    if d["reviewer"].casefold().strip()==c["author"].casefold().strip():
        raise Invalid("Independent dependency reviewer required")
    candidates={x["id"]:x for r in report["relations"] for x in r["candidates"] if x["category"]!="key_implied"}
    individual={x["candidate_id"]:x for x in d["decisions"]}
    if len(individual)!=len(d["decisions"]) or set(individual)-set(candidates):
        raise Invalid("Unknown or repeated candidate disposition")
    dispositions=dict(individual)
    for rule in d["batch_rules"]:
        if not rule["reason"].strip(): raise Invalid("Batch disposition needs a reviewed semantic reason")
        members={k for k,v in candidates.items() if v["category"]==rule["category"] and k not in individual}
        if set(rule["members"])!=members or not members or any(k in dispositions for k in members):
            raise Invalid("Stale, overlapping or incomplete batch membership")
        for k in members:
            dispositions[k]={"candidate_id":k,"status":"rejected","reason":rule["reason"],"rejection_basis":"semantic_reason","rule_id":rule["id"]}
    if set(dispositions)!=set(candidates):
        raise Invalid("Every non-implied candidate needs individual or reviewed batch disposition")
    byrel={r["id"]:[] for r in c["relations"]}; unresolved=defaultdict(list)
    for id,x in dispositions.items():
        candidate=candidates[id]; rel=candidate["relation"]; f=fd(candidate["left"],candidate["right"])
        if x["status"]=="approved":
            if candidate["metrics"]["removals"] or candidate["metrics"]["excluded_rows"]:
                raise Invalid("Supported implementation cannot enforce a conflicted or partially observed FD; remediate or redesign")
            byrel[rel].append(f)
        elif x["status"]=="non_reliance":
            unresolved[rel].append((f,x))
        elif x["status"]=="rejected":
            if not x["reason"].strip():
                raise Invalid("Rejection needs a semantic reason")
            if x.get("rejection_basis")=="counterexample":
                relspec=next(r for r in c["relations"] if r["id"]==rel)
                fixture=[{k:convert(v,relspec["columns"][k]) for k,v in row.items()} for row in x["fixture"]]
                if any(set(row)!=set(relspec["columns"]) for row in fixture) or not metrics(fixture,*f)["removals"]:
                    raise Invalid("Rejection counterexample must violate the candidate FD")
                key_rows(relspec,fixture)
        else:
            raise Invalid("Unresolved material dependency is blocking")
    # Explicit requirement-backed semantic dependencies can be asserted even when search is bounded.
    req={r["id"] for r in c["requirements"]}
    for x in d["assertions"]:
        rel=next((r for r in c["relations"] if r["id"]==x["relation"]),None)
        if not rel or x["requirement_id"] not in req or not set(x["left"]+[x["right"]])<=rel["columns"].keys():
            raise Invalid("Invalid semantic dependency assertion")
        f=fd(x["left"],x["right"])
        if metrics(rows[rel["id"]],*f)["removals"]:
            raise Invalid("Asserted semantic dependency contradicted by comparable data")
        byrel[rel["id"]].append(f)
    for r in c["relations"]:
        attrs=set(r["columns"])
        for key in r["keys"]:
            byrel[r["id"]].extend(fd(key,a) for a in attrs-set(key))
        fs=byrel[r["id"]]
        for f,x in unresolved[r["id"]]:
            if f[1] in closure(f[0],fs):
                raise Invalid("Non-reliance contradicts a dependency actually used in the model")
            fixture=[{k:convert(v,r["columns"][k]) for k,v in row.items()} for row in x["fixture"]]
            if any(set(row)!=attrs for row in fixture) or not metrics(fixture,*f)["removals"]:
                raise Invalid("Non-reliance needs a complete counterfactual that violates the candidate FD")
            key_rows(r,fixture)
            if any(metrics(fixture,*known)["removals"] or metrics(fixture,*known)["excluded_rows"] for known in fs):
                raise Invalid("Non-reliance fixture violates an approved FD")
            # Synthesis proves losslessness for all approved-FD-valid instances including the counterfactual.
        for f in fs:
            m=metrics(rows[r["id"]],*f)
            # All FD attributes must be total for formal projection and proof in this slice.
            if m["removals"] or m["excluded_rows"]:
                raise Invalid("Approved FD has conflicting or NULL source evidence")
    return byrel,d,dispositions


def normalized(root,c,sources,report):
    rows,_,_=projections(c,sources,DISCOVERY)
    fs,decisions,_=decision_set(root,c,report,rows)
    result={"relations":[],"proofs":{},"qualification":"3NF synthesis relative to approved FDs; 4NF/5NF not verified."}
    baseline_names=set(baseline(root,c)["tables"])
    used=set(baseline_names)
    for r in c["relations"]:
        # Nullable fact columns aren't supported by the classical set/FD proof implementation.
        if any(col["nullable"] for col in r["columns"].values()):
            raise Invalid("Nullable relational attributes require a reviewed representation; this proof engine requires total domains")
        proof=synthesize(r["columns"],fs[r["id"]])
        result["proofs"][r["id"]]=proof
        parts=[]
        for i,(attrs,form) in enumerate(zip(proof["parts"],proof["forms"]),1):
            name=r["id"] if len(proof["parts"])==1 else r["id"]+"_"+str(i)
            ident(name)
            if name in used:
                raise Invalid("Generated table name collides with existing or generated table")
            used.add(name)
            if form["BCNF"]!="pass":
                reason=decisions["bcnf_exceptions"].get(r["id"])
                if not reason:
                    raise Invalid("3NF/BCNF trade-off requires independently reviewed reason")
            part={"id":name,"logical_relation":r["id"],"columns":{a:r["columns"][a] for a in attrs},
                  "keys":form["keys"],"foreign_keys":[],"forms":{k:form[k] for k in ("1NF","2NF","3NF","BCNF","4NF","5NF")}}
            parts.append(part)
        # Add only decomposition references whose original attribute correspondence and unique target are established.
        for child in parts:
            for parent in parts:
                if child is parent:
                    continue
                for k in parent["keys"]:
                    if set(k)<set(child["columns"]) and not any(set(k)==set(ck) for ck in child["keys"]):
                        child["foreign_keys"].append({"columns":k,"target":parent["id"],"target_columns":k})
                        break
        # Each declared FK identifies exact ordered columns in surviving relations (no fuzzy naming).
        result["relations"].extend(parts)
    for fk in c["foreign_keys"]:
        children=[r for r in result["relations"] if r["logical_relation"]==fk["relation"] and set(fk["columns"])<=r["columns"].keys()]
        targets=[r for r in result["relations"] if r["logical_relation"]==fk["target"] and fk["target_columns"] in r["keys"]]
        if fk["target"] in baseline_names:
            t=baseline(root,c)["tables"][fk["target"]]
            if fk["target_columns"] not in [t["primary_key"],*t["unique_keys"]]:
                raise Invalid("Existing FK target must be a unique key")
            targets=[{"id":fk["target"],"columns":t["columns"]}]
        if len(children)!=1 or len(targets)!=1 or len(fk["columns"])!=len(fk["target_columns"]):
            raise Invalid("FK mapping ambiguous after normalization; refine logical model")
        for a,b in zip(fk["columns"],fk["target_columns"]):
            if children[0]["columns"][a]["type"]!=targets[0]["columns"][b]["type"]:
                raise Invalid("FK type incompatibility")
        ref={"columns":fk["columns"],"target":targets[0]["id"],"target_columns":fk["target_columns"]}
        if ref not in children[0]["foreign_keys"]:
            children[0]["foreign_keys"].append(ref)
    return result


def transform(c,sources,norm,cohorts):
    rows,decisions,counts=projections(c,sources,cohorts)
    out={}
    for r in norm["relations"]:
        raw=rows[r["logical_relation"]]
        proof=norm["proofs"][r["logical_relation"]]
        for f in proof["proof"]["cover"]:
            m=metrics(raw,f["left"],f["right"])
            if m["removals"] or m["excluded_rows"]:
                raise Invalid("Approved dependency contradicted in transformed fixtures: "+r["logical_relation"])
        projected=[{k:v[k] for k in r["columns"]} for v in raw]
        out[r["id"]]=key_rows(r,projected)
    # Check source->project->natural join reconstruction (set facts) in addition to FD proof.
    for logical in c["relations"]:
        parts=[r for r in norm["relations"] if r["logical_relation"]==logical["id"]]
        original=key_rows(logical,rows[logical["id"]])
        # Full natural join valid within bounded test data; guard pathological blowup.
        joined=[{}]
        for r in parts:
            nxt=[]
            for a in joined:
                for b in out[r["id"]]:
                    if all(a[k]==b[k] for k in a.keys() & b.keys()):
                        nxt.append({**a,**b})
                        if len(nxt)>100000:
                            raise Invalid("Reconstruction exceeds safe in-memory test bound")
            joined=nxt
        canon=lambda seq:{dump(r) for r in seq}
        if canon(joined)!=canon(original):
            raise Invalid("Source relational projection reconstruction mismatch")
    return {"rows":out,"counts":counts,"identity_decisions":decisions,
            "qualification":"Set-of-facts reconstruction of declared mapped projections and authored test fixtures, not raw document reconstruction. Test-only batch, never production data."}
