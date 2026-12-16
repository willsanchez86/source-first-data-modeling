"""Known-answer tests for the engineering extension; no server mocked as successful."""
import copy
import tempfile
import unittest
from pathlib import Path
from source_first.evidence import Invalid, write, load, validate
from source_first.engineering.relational import fd, closure, synthesize, form_report, metrics, discover, DEFAULTS
from source_first.engineering.model import convert, lookup, key_rows
from source_first.engineering.mysql import compile_model, compare
from source_first.engineering import workflow as w
from source_first.engineering.export import dot
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"examples"))
from run_engineering_demo import run

class EngineeringTests(unittest.TestCase):
    def test_transitive_decomposition(self):
        attrs={"employee_id","department_id","department_name"}
        fds=[fd(["employee_id"],"department_id"),fd(["department_id"],"department_name")]
        self.assertEqual(form_report(attrs,fds)["3NF"],"fail")
        got=synthesize(attrs,fds)
        self.assertEqual({frozenset(x) for x in got["parts"]},{frozenset({"employee_id","department_id"}),frozenset({"department_id","department_name"})})
        self.assertTrue(got["proof"]["lossless"])
        self.assertTrue(got["proof"]["dependency_preserving"])
        self.assertTrue(all(f["BCNF"]=="pass" and f["4NF"]=="unverified" for f in got["forms"]))

    def test_partial_and_bcnf(self):
        self.assertEqual(form_report({"a","b","c"},[fd(["a","b"],"c"),fd(["a"],"c")])["2NF"],"fail")
        f=form_report({"a","b","c"},[fd(["a","b"],"c"),fd(["c"],"b")])
        self.assertEqual(f["3NF"],"pass");self.assertEqual(f["BCNF"],"fail");self.assertEqual(f["4NF"],"fail")

    def test_approximate_discovery_and_triage(self):
        rows=[{"id":str(i),"group":"g"+str(i//3),"description":"x"+str(i//3)} for i in range(120)]
        rows[-1]["description"]="error"
        r={"id":"item","columns":{a:{} for a in rows[0]},"keys":[["id"]]}
        m=metrics(rows,["group"],"description")
        self.assertEqual(m["removals"],1);self.assertAlmostEqual(m["error"],1/120)
        report=discover(r,rows,DEFAULTS)
        cand=next(x for x in report["candidates"] if x["left"]==["group"] and x["right"]=="description")
        self.assertEqual(cand["category"],"review")
        self.assertTrue(any(c["category"]=="key_implied" for c in report["candidates"]))
        with self.assertRaises(Invalid):discover(r,rows,{**DEFAULTS,"max_tests":1})

    def test_strict_types_and_identity(self):
        col={"type":"DECIMAL(5,2)","nullable":False}
        self.assertEqual(convert("12.30",col),"12.30")
        with self.assertRaises(Invalid):convert("12.345",col)
        rule={"match_column":"external","return_column":"id"}
        refs=[{"external":"42","id":7}]
        self.assertEqual(lookup(rule,refs,"42"),("matched",7))
        self.assertEqual(lookup(rule,refs,42),("unmatched",None))
        self.assertEqual(lookup(rule,refs*2,"42"),("ambiguous",None))
        with self.assertRaises(Invalid):key_rows({"id":"t","keys":[["id"]]},[{"id":1,"x":1},{"id":1,"x":2}])

    def test_greenfield_end_to_end_and_staleness(self):
        with tempfile.TemporaryDirectory() as tmp:
            eng=run(Path(tmp)/"demo")
            for phase in range(6,10):w.require(eng,phase)
            self.assertEqual(w.assess(eng,10)["status"],"blocked")
            self.assertEqual(w.assess(eng,11)["status"],"blocked")
            path=w.path(eng,"physical-model");p=load(path)
            self.assertIn("FOREIGN KEY",p["ddl"])
            self.assertIn("CREATE TABLE",p["ddl"])
            self.assertNotIn("DROP TABLE",p["ddl"])
            # Approval cannot be made by the author or carried over after dependency decisions change.
            with self.assertRaises(Invalid):w.approve(eng,6,"synthetic-schema-author","self approval")
            d=load(eng/"dependency-decisions.json")
            saved=copy.deepcopy(d)
            d["decisions"]=d["decisions"][:-1];write(eng/"dependency-decisions.json",d)
            self.assertEqual(w.assess(eng,7)["status"],"blocked")
            self.assertEqual(w.assess(eng,9)["status"],"blocked")
            write(eng/"dependency-decisions.json",saved)
            w.require(eng,9)
            (eng/"artifacts/schema.sql").write_text("SELECT 1;")
            self.assertEqual(w.assess(eng,9)["status"],"blocked")

    def test_combined_sources_and_requirement_fixtures(self):
        with tempfile.TemporaryDirectory() as tmp:
            eng=run(Path(tmp)/"demo")
            c=load(eng/"integration.json")
            c["sources"].append({"id":"second","workspace":"../source"})
            for kind in ("entities","paths"):
                c["mapping"][kind]+=[{**x,"source":"second"} for x in c["mapping"][kind]]
            for r in c["relations"]:
                r["projections"] += [{**x,"source":"second"} for x in r["projections"]]
            c["requirements"]=[{"id":"audit","description":"Synthetic run status fact, not inferred from the source"}]
            c["relations"].append({"id":"run_status","description":"Requirement fixture","grain":"One run",
                "origin":"operational","requirements":["audit"],"columns":{"run_id":{"type":"BIGINT","nullable":False,"description":"Run"}},
                "keys":[["run_id"]],"projections":[],"test_fixtures":[{"run_id":1}]})
            write(eng/"integration.json",c)
            self.assertEqual(w.assess(eng,6)["status"],"ready")
            w.approve(eng,6,"independent","Fixture only")
            report=w.make_discovery(eng)
            self.assertEqual(report["projected_counts"]["run_status"],1)
            self.assertEqual(report["projected_counts"]["reading"],12)
            self.assertEqual(w.assess(eng,7)["status"],"blocked") # old decisions are stale

    def test_brownfield_additive_baseline_and_erd(self):
        col={"type":"BIGINT","nullable":False,"description":"ID"}
        legacy={"columns":{"id":{"type":"BIGINT","nullable":False,"collation":None,"default":None,"extra":""}},
                "primary_key":["id"],"unique_keys":[],"foreign_keys":[],"checks":[],"indexes":[],
                "engine":"InnoDB","collation":"utf8mb4_0900_bin","ddl":"CREATE TABLE legacy (id BIGINT PRIMARY KEY)"}
        base={"version":"8.4.0","tables":{"legacy":legacy}}
        validate("target-snapshot",base)
        norm={"relations":[{"id":"extension","columns":{"id":col},"keys":[["id"]],"foreign_keys":[{"columns":["id"],"target":"legacy","target_columns":["id"]}]}]}
        p=compile_model(norm,base)
        self.assertEqual(p["mode"],"additive")
        self.assertNotIn("CREATE TABLE `legacy`",p["ddl"])
        self.assertIn("REFERENCES `legacy`",p["ddl"])
        changed=copy.deepcopy(base);changed["tables"]["legacy"]["engine"]="MyISAM"
        self.assertTrue(any("baseline metadata changed" in x for x in compare(p,changed,base)))
        self.assertIn("legacy",dot(base))
        self.assertIn("BIGINT",dot(base))

if __name__=="__main__":unittest.main()
