"""ERD and release artifacts generated from the verified actual database snapshot."""
import html
import json
import shutil
import subprocess
from pathlib import Path
from ..evidence import Invalid, dump, load, write, sha

def esc(x):
    return html.escape(str(x),quote=True)

def dot(snapshot):
    tables=snapshot["tables"]
    aliases={n:"t"+str(i) for i,n in enumerate(sorted(tables))}
    lines=['digraph schema {','  graph [rankdir=LR, bgcolor="white", splines=polyline, nodesep=0.35, ranksep=0.8];','  node [shape=plain,fontname="Helvetica"];','  edge [color="#64748b",fontname="Helvetica",fontsize=10];']
    for n,t in sorted(tables.items()):
        cells=[f'<TR><TD COLSPAN="3" BGCOLOR="#17324d"><FONT COLOR="white"><B>{esc(n)}</B></FONT></TD></TR>']
        for a,c in t["columns"].items():
            k="PK" if a in t["primary_key"] else "UQ" if any(a in u for u in t["unique_keys"]) else ""
            if any(a in f["columns"] for f in t["foreign_keys"]): k=(k+" FK").strip()
            cells.append(f'<TR><TD ALIGN="LEFT" BGCOLOR="#eaf0f5">{esc(k or " ")}</TD><TD ALIGN="LEFT">{esc(a)}</TD><TD ALIGN="LEFT">{esc(c["type"]+(" NULL" if c["nullable"] else ""))}</TD></TR>')
        lines.append(f'  {aliases[n]} [label=<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="6">'+''.join(cells)+'</TABLE>>];')
    for n,t in sorted(tables.items()):
        for f in t["foreign_keys"]:
            if f["target"] in aliases:
                fkset=set(f["columns"])
                one=any(set(k)<=fkset for k in [t["primary_key"],*t["unique_keys"]] if k)
                optional=any(t["columns"][a]["nullable"] for a in fkset)
                labels=", ".join(f["columns"])+" → "+", ".join(f["target_columns"])+("\nchild→parent 0..1" if optional else "\nchild→parent 1")+"; parent→child "+("0..1" if one else "0..*")
                tail="tee" if one else "crow"
                lines.append(f'  {aliases[n]} -> {aliases[f["target"]]} [label={json.dumps(labels,ensure_ascii=False)},arrowhead=tee,arrowtail={tail},dir=both];')
    return "\n".join(lines+["}"])+"\n"

def package(root,p,v):
    target=root/"release"
    if target.exists():
        # Never delete user files; require an empty output directory.
        if any(target.iterdir()): raise Invalid("Release folder already contains files; move it aside before regenerating")
    target.mkdir(parents=True,exist_ok=True)
    snap=v["introspection"]
    logical=load(root/"artifacts"/"normalized-model.json")
    files={"physical-erd.dot":dot(snap), "deployed-schema.json":dump(snap),
           "source-to-target-mapping.json":dump(logical["source_to_target_mapping"]),
           "README.md":"# Verified schema candidate\n\nThis private package was generated from a disposable MySQL instance. Inspect the SQL and normalization qualifications, verify Phase 11 approval in the originating workspace, and arrange a separately approved deployment. The SQL is additive and is not a production deployment tool. To reproduce mapped test data, run `sfdm -w WORKSPACE engineer compile` from the original approved workspace. The HTML explorer and SVG reflect the verified snapshot, not subsequent database changes.\n",
           "normalization-report.json":dump(load(root/"artifacts"/"normalized-model.json")),
           "mysql-verification.json":dump(v),
           "migration.sql" if p["mode"]=="additive" else "schema.sql":p["ddl"]}
    for n,text in files.items(): (target/n).write_bytes(text.encode("utf-8"))
    renderer=shutil.which("dot")
    if not renderer: raise Invalid("Graphviz dot required to render the physical ERD")
    subprocess.run([renderer,"-Tsvg",str(target/"physical-erd.dot"),"-o",str(target/"physical-erd.svg")],check=True,timeout=60)
    # Standalone browseable HTML, no remote resources/scripts.
    sections=[]
    for n,t in sorted(snap["tables"].items()):
        rows="".join("<tr><td>"+esc(a)+"</td><td>"+esc(c["type"])+"</td><td>"+esc("YES" if c["nullable"] else "NO")+"</td><td>"+esc("PK" if a in t["primary_key"] else "")+"</td></tr>" for a,c in t["columns"].items())
        fks="".join("<li>"+esc(", ".join(f["columns"])+" → "+f["target"]+" ("+", ".join(f["target_columns"])+")")+"</li>" for f in t["foreign_keys"])
        sections.append(f'<section><h2>{esc(n)}</h2><table><thead><tr><th>Column</th><th>Type</th><th>Nullable</th><th>Key</th></tr></thead><tbody>{rows}</tbody></table><ul>{fks}</ul></section>')
    page='<!doctype html><html lang="en"><meta charset="utf-8"><title>Verified schema</title><style>body{font:16px system-ui;color:#17324d;max-width:1100px;margin:32px auto;padding:16px}img{max-width:100%}table{border-collapse:collapse;width:100%}td,th{padding:8px;text-align:left;border-bottom:1px solid #dce3e8}section{margin:24px 0}input{padding:10px;width:100%;box-sizing:border-box}</style><h1>Verified MySQL schema</h1><p>Snapshot at verification; regenerate after changes.</p><p><a href="physical-erd.svg">Open full ERD</a></p><img src="physical-erd.svg" alt="Physical ERD"><label for="filter">Filter tables</label><input id="filter" type="search"><main>'+''.join(sections)+'</main><script>const input=document.getElementById("filter");input.addEventListener("input",()=>document.querySelectorAll("section").forEach(s=>s.hidden=!s.textContent.toLowerCase().includes(input.value.toLowerCase())))</script></html>'
    (target/"schema-explorer.html").write_text(page,encoding="utf-8")
    names=sorted(x.name for x in target.iterdir() if x.is_file())
    manifest={"verification_sha256":sha(dump(v).encode()),"files":{n:sha((target/n).read_bytes()) for n in names},
              "qualification":"Candidate release; requires Phase 11 approval. No production deployment performed."}
    write(target/"manifest.json",manifest)
    return manifest

def check_package(root,p,v):
    target=root/"release"; m=load(target/"manifest.json")
    expected={"README.md","source-to-target-mapping.json","physical-erd.dot","physical-erd.svg","deployed-schema.json","normalization-report.json","mysql-verification.json","schema-explorer.html","migration.sql" if p["mode"]=="additive" else "schema.sql"}
    if set(m["files"])!=expected or m["verification_sha256"]!=sha(dump(v).encode()):
        raise Invalid("Release manifest incomplete or stale")
    if set(x.name for x in target.iterdir())!=expected|{"manifest.json"} or any(sha((target/n).read_bytes())!=h for n,h in m["files"].items()):
        raise Invalid("Release package hash mismatch")
    if load(target/"source-to-target-mapping.json")!=load(root/"artifacts"/"normalized-model.json")["source_to_target_mapping"] or (target/"physical-erd.dot").read_text()!=dot(v["introspection"]) or load(target/"deployed-schema.json")!=v["introspection"] or load(target/"mysql-verification.json")!=v or load(target/"normalization-report.json")!=load(root/"artifacts"/"normalized-model.json") or (target/("migration.sql" if p["mode"]=="additive" else "schema.sql")).read_bytes()!=p["ddl"].encode():
        raise Invalid("Release artifacts differ from verified inputs")
    return m
