"""CLI for the integration and schema-engineering workflow."""
import argparse
from pathlib import Path
import sys
from ..evidence import ROOT, Invalid, dump, load, write, validate
from . import workflow as w, mysql
from .relational import DEFAULTS

def main(root,argv):
    p=argparse.ArgumentParser(prog="sfdm engineer",description="Gated schema engineering from approved source workspaces")
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("init")
    for cmd in ("discover","normalize","compile","status","package"):
        sub.add_parser(cmd)
    for cmd in ("gate","approve","review-packet","import-review"):
        s=sub.add_parser(cmd); s.add_argument("phase",type=int,choices=range(6,12))
        if cmd=="approve": s.add_argument("--reviewer",required=True); s.add_argument("--note",required=True)
        if cmd=="review-packet": s.add_argument("--out",type=Path,required=True)
        if cmd=="import-review": s.add_argument("file",type=Path)
    s=sub.add_parser("schema");s.add_argument("name",choices=["engineering-plan","dependency-decisions","target-snapshot","engineering-review","engineering-approval"])
    s=sub.add_parser("snapshot");s.add_argument("--database",required=True)
    s=sub.add_parser("verify");s.add_argument("--database",required=True);s.add_argument("--confirm-test-db",required=True)
    a=p.parse_args(argv)
    try:
        if a.cmd=="init":
            if root.exists() and any(root.iterdir()):raise Invalid("Use a new private integration workspace")
            for d in ("artifacts","approvals","reviews"): (root/d).mkdir(parents=True,exist_ok=True)
            write(root/"integration.json",{"author":"","review_mode":"human-only","target":{"environment":"greenfield","dialect":"mysql","version":"8.4.0"},"sources":[],"requirements":[],"workload":"","scope":"","mapping":{"entities":[],"paths":[]},"relations":[],"foreign_keys":[],"identity_rules":[],"reference_rows":{},"dependency_config":DEFAULTS})
            print("Edit integration.json using the engineering-plan contract and documentation.");return 0
        if a.cmd=="schema":print((ROOT/"contracts"/(a.name+".schema.json")).read_text(),end="");return 0
        if a.cmd=="status":
            for phase in range(6,12):
                try:w.require(root,phase);status="APPROVED (current)"
                except (Invalid,OSError,ValueError,KeyError) as e:status="NOT APPROVED"
                print(f"Phase {phase} ({w.PHASES[phase][0]}): {status}")
            return 0
        if a.cmd=="snapshot":
            conn=mysql.connect(a.database,readonly=True)
            try:result=mysql.snapshot(conn,a.database)
            finally:conn.close()
            write(root/"target-schema.json",result)
            print("Private target schema snapshot written.");return 0
        if a.cmd=="gate":
            result=w.assess(root,a.phase);print(dump(result),end="");return 0 if result["status"]=="ready" else 2
        if a.cmd=="approve":result=w.approve(root,a.phase,a.reviewer,a.note)
        elif a.cmd=="review-packet":
            result=w.assess(root,a.phase,include_review=False)
            if result["status"]!="ready":raise Invalid(result["reason"])
            write(a.out,{"gate":result,"rubric":{"dimensions":w.dimensions(a.phase),"sha256":w.rubric_hash(a.phase)}})
            print("Private review packet written.");return 0
        elif a.cmd=="import-review":
            result=validate("engineering-review",load(a.file));g=w.assess(root,a.phase,include_review=False)
            if g["status"]!="ready" or result["phase"]!=a.phase or result["subject_sha256"]!=g["subject_sha256"] or result["rubric_sha256"]!=g["rubric_sha256"]:raise Invalid("Review not bound to current gate")
            write(root/"reviews"/f"phase-{a.phase}.json",result)
            g=w.assess(root,a.phase);print(dump(g),end="");return 0 if g["status"]=="ready" else 2
        elif a.cmd=="discover":result=w.make_discovery(root)
        elif a.cmd=="normalize":result=w.make_logical(root)
        elif a.cmd=="compile":result=w.make_physical(root)
        elif a.cmd=="verify":
            if a.confirm_test_db!=a.database or not a.database.startswith("sfdm_test_"):raise Invalid("Confirm the exact disposable sfdm_test_* database name")
            result=w.verify(root,a.database)
        elif a.cmd=="package":
            w.require(root,10)
            from .export import package
            result=package(root,load(w.path(root,"physical-model")),load(w.path(root,"mysql-verification")))
        else:return 2
        print(dump(result),end="");return 0
    except (Invalid,OSError,ValueError,KeyError,TypeError,ArithmeticError) as e:
        print("sfdm engineer: "+(str(e) if isinstance(e,Invalid) else type(e).__name__+": missing or invalid local input"),file=sys.stderr);return 2
    except Exception as e:
        print("sfdm engineer: "+type(e).__name__+"; operation failed, inspect private inputs and disposable instance",file=sys.stderr);return 2
