#!/usr/bin/env python3
"""Synthetic end-to-end engineering demo. Scripted approvals are for invented examples only."""
import argparse
from pathlib import Path
from source_first.evidence import write, load, Invalid
from source_first.engineering import workflow as w, mysql
from source_first.engineering.relational import DEFAULTS
from source_first.engineering.export import package
from run_demo import prepare, prepare_model, synthetic_approve

def run(root, database=None, brownfield=False):
    if root.exists() and any(root.iterdir()):
        raise Invalid("Choose a fresh demo workspace")
    src=root/"source"; eng=root/"integration"
    plan,refs=prepare(src);prepare_model(src,plan,refs);synthetic_approve(src,5)
    for d in ("artifacts","approvals","reviews"): (eng/d).mkdir(parents=True,exist_ok=True)
    version="8.4.0"
    if brownfield and not database: raise Invalid("Brownfield demo requires a disposable MySQL database")
    if database:
        if not database.startswith("sfdm_test_"):raise Invalid("Demo requires a disposable sfdm_test_* database")
        conn=mysql.connect(database)
        try:
            snap=mysql.snapshot(conn,database)
            if snap["tables"]:raise Invalid("Demo requires an empty disposable database")
            version=snap["version"]
            if brownfield:
                mysql.execute(conn,"CREATE TABLE legacy_station (id VARCHAR(16) COLLATE utf8mb4_0900_bin NOT NULL PRIMARY KEY) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin")
                for id_ in ("s1","s2","s3","s4"):
                    mysql.execute(conn,"INSERT INTO legacy_station (id) VALUES (%s)",(id_,))
                conn.commit()
                write(eng/"target-schema.json",mysql.snapshot(conn,database))
        finally:conn.close()
    rels=[]
    design={"stations":("station",{"id":"VARCHAR(16)","label":"VARCHAR(80)"},["id"]),
            "readings":("reading",{"reading_id":"VARCHAR(16)","station_id":"VARCHAR(16)","value":"DECIMAL(8,2)"},["reading_id"])}
    for resource,(rid,cols,keys) in design.items():
        rels.append({"id":rid,"description":"Synthetic "+rid,"grain":"One stable "+rid+" fact in this invented domain",
                     "origin":"source","requirements":[],"columns":{k:{"type":v,"nullable":False,"description":k} for k,v in cols.items()},
                     "keys":[keys],"projections":[{"source":"weather","selector":{"resource":resource,"pattern":"/*"},"fields":{k:"/"+k for k in cols}}]})
    profile=load(src/"artifacts/profile.json")
    mapping=[]
    for row in profile["paths"]:
        rid,cols,_=design[row["resource"]]; f=row["pattern"].removeprefix("/*/k:")
        mapped=f in cols
        m={"source":"weather","id":row["id"],"disposition":"map" if mapped else "retain",
           "reason":"Synthetic scalar fact" if mapped else "Retain raw context, nested observations and containers; not part of this fact model"}
        if mapped:m.update(target=rid,column=f)
        mapping.append(m)
    c={"author":"synthetic-schema-author","review_mode":"human-only","target":{"environment":"greenfield","dialect":"mysql","version":version},
       "sources":[{"id":"weather","workspace":"../source"}],"requirements":[],"workload":"Synthetic fixture lookups; constraint-driven indexes only",
       "scope":"Declared station and reading facts; raw observations retained separately.",
       "mapping":{"entities":[{"source":"weather","id":r,"disposition":"map","target":r,"reason":"Synthetic fact scope"} for r in ("station","reading")],"paths":mapping},
       "relations":rels,"foreign_keys":[{"relation":"reading","columns":["station_id"],"target":"station","target_columns":["id"],"reason":"Synthetic station lookup"}],
       "identity_rules":[],"reference_rows":{},"dependency_config":DEFAULTS}
    if brownfield:
        c["target"]["environment"]="brownfield"
        c["relations"]=[r for r in rels if r["id"]=="reading"]
        c["relations"][0]["projections"][0]["fields"]["station_id"]={"lookup":"station_identity","pointer":"/station_id"}
        c["mapping"]["entities"][0]["target"]="legacy_station"
        for row in c["mapping"]["paths"]:
            if row.get("target")=="station":
                row.pop("target");row.pop("column");row["disposition"]="retain"
                row["reason"]="Existing station master remains authoritative; retain source evidence without writing it"
            if row.get("target")=="reading" and row.get("column")=="station_id":
                row["target"]="legacy_station";row["column"]="id";row["reason"]="Exact reference match to read-only master"
        c["foreign_keys"][0]["target"]="legacy_station"
        c["identity_rules"]=[{"id":"station_identity","target_table":"legacy_station","match_column":"id","return_column":"id","on_unresolved":"block","reason":"Invented synthetic identity equivalence"}]
        c["reference_rows"]={"station_identity":[{"id":v} for v in ("s1","s2","s3","s4")]}
    write(eng/"integration.json",c)
    def approved(phase):
        g=w.assess(eng,phase)
        if g["status"]!="ready":raise Invalid(str(g))
        w.approve(eng,phase,"synthetic-schema-reviewer","Fixture-only attestation; never use automatic approval on real evidence.")
        print(f"Phase {phase}: approved for synthetic fixtures")
    approved(6);report=w.make_discovery(eng)
    ds=[]
    for r in report["relations"]:
        for candidate in r["candidates"]:
            if candidate["category"]!="key_implied":
                ds.append({"candidate_id":candidate["id"],"status":"rejected","rejection_basis":"semantic_reason",
                           "reason":"Invented domain permits coincidental values and recurring labels; only declared identity keys determine other attributes."})
    write(eng/"dependency-decisions.json",{"reviewer":"synthetic-dependency-reviewer","discovery_hash":w.digest(report),
          "decisions":ds,"batch_rules":[],"assertions":[],"bcnf_exceptions":{}})
    approved(7);w.make_logical(eng);approved(8);p=w.make_physical(eng);approved(9)
    assert w.assess(eng,10)["status"]=="blocked"
    if database:
        v=w.verify(eng,database);approved(10);package(eng,p,v);approved(11)
        print("Actual MySQL verified in disposable database; release artifacts: "+str(eng/"release"))
    else:
        print("Offline demo complete. Phase 10 and 11 blocked until actual MySQL verification.")
    print("DDL: "+str(eng/"artifacts"/w.sql_name(p)))
    return eng

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--workspace",type=Path,required=True);p.add_argument("--verify-database");p.add_argument("--brownfield",action="store_true")
    a=p.parse_args();run(a.workspace,a.verify_database,a.brownfield)
