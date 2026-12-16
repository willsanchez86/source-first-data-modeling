"""MySQL 8.4 DDL compiler and isolated real-instance verification.

No production deployment command. The operator supplies an already created loopback
database named sfdm_test_*. DDL is additive only, never drops or alters baseline data.
"""
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
import os
import re

from ..evidence import Invalid, dump, sha, load, write, validate
from .model import ident, q, sql_type, convert

COLLATION="utf8mb4_0900_bin"


def ordered(tables):
    byid={t["id"]:t for t in tables}
    pending=set(byid); out=[]
    while pending:
        ready=sorted(x for x in pending if all(f["target"] not in pending for f in byid[x]["foreign_keys"]))
        if not ready:
            raise Invalid("Cyclic load dependencies require explicit support; this implementation blocks cycles")
        for x in ready:
            out.append(byid[x]); pending.remove(x)
    return out


def cols(names):
    return ", ".join(q(a) for a in names)


def name(tag, table, value):
    return ident(tag+"_"+sha(dump([table,value]).encode())[:20])


def compile_model(norm,base):
    """Return exact DDL, expected metadata and first-class checks."""
    tables=ordered(norm["relations"]); expected={}; statements=[]
    for t in tables:
        id_=t["id"]; ident(id_)
        lines=[]; checks=[]; fks=[]
        for a,c in sorted(t["columns"].items()):
            typ=sql_type(c["type"])
            lines.append(q(a)+" "+typ+(" COLLATE "+COLLATION if typ.startswith("VARCHAR") else "")+(" NULL" if c["nullable"] else " NOT NULL"))
            if typ=="BOOLEAN":
                chk=name("ck",id_,a)
                lines.append(f"CONSTRAINT {q(chk)} CHECK ({q(a)} IN (0, 1))")
                checks.append(chk)
        keys=t["keys"]
        lines.append(f"PRIMARY KEY ({cols(keys[0])})")
        for k in keys[1:]:
            lines.append(f"CONSTRAINT {q(name('uq',id_,k))} UNIQUE ({cols(k)})")
        for f in t["foreign_keys"]:
            if f["target"] in base["tables"]:
                parent=base["tables"][f["target"]]
                if parent["engine"]!="InnoDB" or any(parent["columns"][b]["collation"] not in (None,COLLATION) for b in f["target_columns"]):
                    raise Invalid("Baseline FK engine/collation incompatible with generated MySQL dialect")
            lines.append(f"CONSTRAINT {q(name('fk',id_,f))} FOREIGN KEY ({cols(f['columns'])}) REFERENCES {q(f['target'])} ({cols(f['target_columns'])}) ON DELETE RESTRICT ON UPDATE RESTRICT")
            fks.append({**f,"on_delete":"RESTRICT","on_update":"RESTRICT"})
        statements.append(f"CREATE TABLE {q(id_)} (\n  "+",\n  ".join(lines)+f"\n) ENGINE=InnoDB DEFAULT CHARACTER SET=utf8mb4 COLLATE={COLLATION};")
        expected[id_]={"columns":t["columns"],"primary_key":keys[0],"unique_keys":keys[1:],"foreign_keys":fks,"checks":checks}
    ddl="\n\n".join(statements)+"\n"
    return {"tables":expected,"order":[t["id"] for t in tables],"ddl":ddl,"ddl_sha256":sha(ddl.encode()),
            "dialect":"mysql","version":base["version"],"mode":"additive" if base["tables"] else "create",
            "limitations":["No destructive or ALTER migrations; no cyclic references; no workload optimizer.",
                           "Constraint-driven indexes only; higher normalization forms unverified."]}


def connect(database,readonly=False):
    # Document the pilot intentionally only allows local connections; tunnel to remote is not supported.
    host=os.environ.get("SFDM_MYSQL_HOST","127.0.0.1")
    if host not in ("127.0.0.1","localhost","::1"):
        raise Invalid("Only loopback MySQL connections are supported")
    ident(database)
    if not readonly and not database.startswith("sfdm_test_"):
        raise Invalid("Verification requires a disposable sfdm_test_* database")
    try:
        import mysql.connector
    except ImportError as e:
        raise Invalid("Install the optional mysql extra: python -m pip install '.[mysql]'") from e
    return mysql.connector.connect(host=host,port=int(os.environ.get("SFDM_MYSQL_PORT","3306")),
           user=os.environ.get("SFDM_MYSQL_USER","sfdm"),password=os.environ.get("SFDM_MYSQL_PASSWORD",""),
           database=database,autocommit=False,connection_timeout=10)


def query(conn,sql,args=()):
    cur=conn.cursor(dictionary=True)
    try:
        cur.execute(sql,args)
        return cur.fetchall()
    finally:
        cur.close()


def execute(conn,sql,args=()):
    cur=conn.cursor()
    try:
        cur.execute(sql,args)
    finally:
        cur.close()


def server_type(t):
    return t.upper().replace("TINYINT(1)","BOOLEAN")


def snapshot(conn,database):
    version=query(conn,"SELECT VERSION() AS v")[0]["v"]
    if not re.fullmatch(r"8\.4\.[0-9]+",version):
        raise Invalid("Unsupported MySQL server version; use official MySQL 8.4.x")
    tables={}
    for tbl in query(conn,"SELECT TABLE_NAME AS n, ENGINE AS e, TABLE_COLLATION AS c FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA=%s ORDER BY TABLE_NAME",(database,)):
        if tbl["e"] is None:
            raise Invalid("Views or non-table objects require an expanded baseline introspector")
        n=ident(tbl["n"]); meta={"columns":{},"primary_key":[],"unique_keys":[],"foreign_keys":[],"indexes":[],"checks":[],"engine":tbl["e"],"collation":tbl["c"]}
        for col in query(conn,"SELECT COLUMN_NAME AS n, COLUMN_TYPE AS t, IS_NULLABLE AS u, COLLATION_NAME AS c, COLUMN_DEFAULT AS d, EXTRA AS e FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s ORDER BY ORDINAL_POSITION",(database,n)):
            meta["columns"][col["n"]]={"type":server_type(col["t"]),"nullable":col["u"]=="YES","collation":col["c"],"default":str(col["d"]) if col["d"] is not None else None,"extra":col["e"]}
        indexes=defaultdict(list)
        for x in query(conn,"SELECT INDEX_NAME AS n, NON_UNIQUE AS nu, SEQ_IN_INDEX AS seq, COLUMN_NAME AS c, SUB_PART AS sub FROM INFORMATION_SCHEMA.STATISTICS WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s ORDER BY INDEX_NAME,SEQ_IN_INDEX",(database,n)):
            indexes[x["n"]].append(x)
        for i,x in indexes.items():
            # Baseline records all index details; only full-column unique keys are reusable.
            meta["indexes"].append({"name":i,"columns":[a["c"] for a in x],"unique":not x[0]["nu"],"prefix":[a["sub"] for a in x]})
            if not x[0]["nu"] and all(a["c"] is not None and a["sub"] is None for a in x):
                if i=="PRIMARY": meta["primary_key"]=[a["c"] for a in x]
                else: meta["unique_keys"].append([a["c"] for a in x])
        fkg=defaultdict(list)
        for x in query(conn,"SELECT k.CONSTRAINT_NAME AS n, k.COLUMN_NAME AS c, k.REFERENCED_TABLE_NAME AS t, k.REFERENCED_TABLE_SCHEMA AS s, k.REFERENCED_COLUMN_NAME AS rc, r.DELETE_RULE AS d, r.UPDATE_RULE AS u FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE k JOIN INFORMATION_SCHEMA.REFERENTIAL_CONSTRAINTS r ON k.CONSTRAINT_SCHEMA=r.CONSTRAINT_SCHEMA AND k.CONSTRAINT_NAME=r.CONSTRAINT_NAME AND k.TABLE_NAME=r.TABLE_NAME WHERE k.TABLE_SCHEMA=%s AND k.TABLE_NAME=%s AND k.REFERENCED_TABLE_NAME IS NOT NULL ORDER BY k.CONSTRAINT_NAME,k.ORDINAL_POSITION",(database,n)):
            if x["s"]!=database:
                raise Invalid("Cross-schema references unsupported for safe baseline comparison")
            fkg[x["n"]].append(x)
        for x in fkg.values():
            meta["foreign_keys"].append({"columns":[a["c"] for a in x],"target":x[0]["t"],"target_columns":[a["rc"] for a in x],"on_delete":x[0]["d"],"on_update":x[0]["u"]})
        meta["checks"]=query(conn,"SELECT t.CONSTRAINT_NAME AS name,t.ENFORCED AS enforced,c.CHECK_CLAUSE AS clause FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS t JOIN INFORMATION_SCHEMA.CHECK_CONSTRAINTS c ON t.CONSTRAINT_SCHEMA=c.CONSTRAINT_SCHEMA AND t.CONSTRAINT_NAME=c.CONSTRAINT_NAME WHERE t.TABLE_SCHEMA=%s AND t.TABLE_NAME=%s AND t.CONSTRAINT_TYPE='CHECK' ORDER BY t.CONSTRAINT_NAME",(database,n))
        show=query(conn,"SHOW CREATE TABLE "+q(n))[0]
        # Capture raw DDL except volatile next auto-increment counter; row counts separately.
        meta["ddl"]=re.sub(r" AUTO_INCREMENT=[0-9]+","",show["Create Table"])
        tables[n]=meta
    # Any trigger/routine/event changes cannot be verified by this limited snapshot; block rather than omit.
    for view in ("TRIGGERS","ROUTINES","EVENTS"):
        col={"TRIGGERS":"TRIGGER_SCHEMA","ROUTINES":"ROUTINE_SCHEMA","EVENTS":"EVENT_SCHEMA"}[view]
        if query(conn,f"SELECT COUNT(*) AS n FROM INFORMATION_SCHEMA.{view} WHERE {col}=%s",(database,))[0]["n"]:
            raise Invalid("Target has "+view.lower()+" outside supported additive-snapshot scope")
    return validate("target-snapshot",{"version":version,"tables":tables})


def compare(expected,actual,base):
    failures=[]
    if actual["version"]!=expected["version"]:
        failures.append("server version")
    if set(actual["tables"])!=set(base["tables"])|set(expected["tables"]):
        failures.append("unexpected/missing tables")
    for n,t in base["tables"].items():
        if actual["tables"].get(n)!=t:
            failures.append("baseline metadata changed: "+n)
    for n,t in expected["tables"].items():
        a=actual["tables"].get(n)
        if not a: continue
        if a["engine"]!="InnoDB" or a["collation"]!=COLLATION:
            failures.append(n+": engine/collation")
        if set(a["columns"])!=set(t["columns"]):
            failures.append(n+": columns")
        for k,v in t["columns"].items():
            av=a["columns"].get(k,{})
            if av.get("type")!=v["type"] or av.get("nullable")!=v["nullable"] or av.get("default") is not None or av.get("extra")!="":
                failures.append(n+"."+k+": type/null/default/extra")
            if v["type"].startswith("VARCHAR") and av.get("collation")!=COLLATION:
                failures.append(n+"."+k+": collation")
        if a["primary_key"]!=t["primary_key"] or sorted(a["unique_keys"])!=sorted(t["unique_keys"]):
            failures.append(n+": keys")
        if sorted(map(dump,a["foreign_keys"]))!=sorted(map(dump,t["foreign_keys"])):
            failures.append(n+": references")
        if sorted(ch["name"] for ch in a["checks"] if ch["enforced"]=="YES")!=sorted(t["checks"]):
            failures.append(n+": enforced checks")
    return failures


def canonical(value,col):
    if value is None: return None
    if isinstance(value,datetime):return value.isoformat(sep=" ",timespec="microseconds")
    if isinstance(value,date):return value.isoformat()
    if isinstance(value,Decimal):return format(value,"f")
    if col["type"]=="BOOLEAN":return int(value)
    return value


def insert(conn,table,row):
    names=sorted(row)
    execute(conn,f"INSERT INTO {q(table)} ({cols(names)}) VALUES ("+", ".join(["%s"]*len(names))+")",tuple(row[x] for x in names))


def load_batch(conn,model,batch,commit=False):
    """Atomic insert-or-confirm identical fact. Conflicts block the whole transaction.
    Existing target tables are never written; no delete or dangerous blind upsert.
    """
    counts={"inserted":0,"unchanged":0}
    try:
        for n in model["order"]:
            table=model["tables"][n]; keys=table["primary_key"]
            for r in batch["rows"][n]:
                names=sorted(r)
                existing=query(conn,f"SELECT {cols(names)} FROM {q(n)} WHERE "+" AND ".join(q(k)+"=%s" for k in keys)+" FOR UPDATE",tuple(r[k] for k in keys))
                if existing:
                    if len(existing)!=1 or {k:canonical(existing[0][k],table["columns"][k]) for k in names}!=r:
                        raise Invalid("Existing fact conflicts with input: "+n+"; transaction rolled back")
                    counts["unchanged"]+=1
                else:
                    insert(conn,n,r); counts["inserted"]+=1
        if commit: conn.commit()
        return counts
    except Exception:
        conn.rollback()
        raise


def verify(database,physical,base,batch,config):
    """Runs only after explicit caller confirmation. On failure the disposable clone may retain DDL."""
    conn=connect(database)
    try:
        execute(conn,"SET SESSION sql_mode = 'STRICT_ALL_TABLES,NO_ZERO_DATE,NO_ZERO_IN_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION'")
        execute(conn,"SET SESSION time_zone = '+00:00'")
        execute(conn,"SET SESSION foreign_key_checks=1")
        execute(conn,"SET SESSION unique_checks=1")
        before=snapshot(conn,database)
        if before!=base:
            raise Invalid("Disposable clone baseline does not match approved snapshot; do not run DDL")
        # Confirm every approved initial identity lookup against actual target reference rows.
        for rule in config["identity_rules"]:
            expected=config["reference_rows"][rule["id"]]
            m=rule["match_column"]; r=rule["return_column"]
            for item in expected:
                actual=query(conn,f"SELECT {cols(list(dict.fromkeys([m,r])))} FROM {q(rule['target_table'])} WHERE {q(m)}=%s",(item[m],))
                if actual!=[{k:item[k] for k in dict.fromkeys([m,r])}]:
                    raise Invalid("Live reference rows differ from approved lookup evidence")
        conn.commit()
        for statement in physical["ddl"].split(";"):
            if statement.strip(): execute(conn,statement)
        after=snapshot(conn,database)
        faults=compare(physical,after,base)
        if faults:
            raise Invalid("Metadata mismatch: "+", ".join(faults[:10]))
        tests=[{"id":"ddl_and_metadata","status":"pass"}]
        if any(not batch["rows"][n] for n in physical["order"]):
            raise Invalid("Every generated table needs at least one actual transformed fixture row")
        res=load_batch(conn,physical,batch,commit=True)
        total=sum(len(rs) for rs in batch["rows"].values())
        if res != {"inserted":total,"unchanged":0}: raise Invalid("Initial load counts differ")
        res2=load_batch(conn,physical,batch,commit=True)
        if res2 != {"inserted":0,"unchanged":total}: raise Invalid("Idempotence failure")
        tests += [{"id":"transformed_load","status":"pass","rows":total},{"id":"repeat_import","status":"pass"}]
        from mysql.connector import Error
        def negative(label,table,row,codes):
            try:
                insert(conn,table,row)
            except Error as e:
                conn.rollback()
                if e.errno not in codes:
                    raise Invalid("Unexpected constraint failure for "+label) from e
                tests.append({"id":label,"status":"pass","mysql_errno":e.errno})
            else:
                conn.rollback()
                raise Invalid("Expected rejection not enforced: "+label)
        # Duplicate/null tests. Use DELETE in rollback-only test transaction? Not necessary: insert duplicate with null.
        for n in physical["order"]:
            t=physical["tables"][n]; sample=batch["rows"][n][0]
            negative("pk:"+n,n,sample,{1062})
            for attr,col in t["columns"].items():
                if not col["nullable"]:
                    negative("null:"+n+":"+attr,n,{**sample,attr:None},{1048})
            # Alternate keys and FK behavior are also tested with targeted mutations below. If no
            # safe typed mutation can be made, fail verification rather than pretend a negative test ran.
            def fresh(attr, values):
                typ=t["columns"][attr]["type"]
                if typ.startswith("VARCHAR"):
                    for i in range(1,1000):
                        v="x"+str(i)
                        if len(v)<=int(typ[8:-1]) and v not in values:return v
                elif typ=="BIGINT":
                    for i in range(1,1000):
                        if -i not in values:return -i
                elif typ.startswith("DECIMAL"):
                    for i in range(1,1000):
                        try:v=convert(str(i),t["columns"][attr])
                        except Invalid:continue
                        if v not in values:return v
                raise Invalid("No safe negative-test mutation for "+n+"."+attr)
            def distinct(attr):
                return fresh(attr,{r[attr] for r in batch["rows"][n]})
            for i,key in enumerate(t["unique_keys"]):
                diff=next((k for k in t["primary_key"] if k not in key),None)
                if diff is None: raise Invalid("Cannot isolate alternate-key test")
                negative("unique:"+n+":"+str(i),n,{**sample,diff:distinct(diff)},{1062})
            for i,f in enumerate(t["foreign_keys"]):
                # Free all primary key components not in the referenced columns; if FK shares PK,
                # its changed component also changes identity.
                attr=f["columns"][0]
                parent=f["target"]; parent_attr=f["target_columns"][0]
                seen=query(conn,f"SELECT {q(parent_attr)} FROM {q(parent)}")
                values={canonical(x[parent_attr],t["columns"][attr]) for x in seen}
                candidate={**sample,attr:fresh(attr,values|{r[attr] for r in batch["rows"][n]})}
                for k in t["primary_key"]:
                    if k not in f["columns"]:
                        candidate[k]=distinct(k)
                negative("fk:"+n+":"+str(i),n,candidate,{1452})
            for attr,col in t["columns"].items():
                if col["type"]=="BOOLEAN":
                    candidate={**sample,attr:2}
                    for k in t["primary_key"]:
                        if k!=attr:candidate[k]=distinct(k)
                    negative("check:"+n+":"+attr,n,candidate,{3819})
        # Reconcile exact loaded rows, not only counts, and confirm no baseline table data changed
        # through any generated statements (those statements never address baseline for writes).
        for n in physical["order"]:
            t=physical["tables"][n]
            actual=query(conn,f"SELECT {cols(sorted(t['columns']))} FROM {q(n)}")
            got={dump({k:canonical(v,t["columns"][k]) for k,v in row.items()}) for row in actual}
            if got!={dump(r) for r in batch["rows"][n]}:
                raise Invalid("Persisted data differs from transformed facts: "+n)
        tests.append({"id":"stored_fact_reconciliation","status":"pass"})
        final=snapshot(conn,database)
        if compare(physical,final,base):raise Invalid("Schema changed during tests")
        return {"status":"pass","engine":"mysql","version":final["version"],"tests":tests,
                "introspection":final,"ddl_sha256":physical["ddl_sha256"],
                "batch_sha256":sha(dump(batch).encode()),"baseline_sha256":sha(dump(base).encode()),
                "limitations":["No general UPDATE/DELETE synchronization or legacy ALTER rehearsal; append-or-confirm behavior verified.",
                               "Single build plus repeat DML load, not an independent second clean build."]}
    finally:
        conn.close()
