"""Local, byte-preserving capture store. Source data is untrusted, never executable."""
from __future__ import annotations
import csv
import hashlib
import http.client
import io
import json
import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from jsonschema import Draft202012Validator, FormatChecker

MAX_BYTES = 32 * 1024 * 1024
ROOT = Path(__file__).resolve().parent

class Invalid(ValueError):
    pass

def now():
    return datetime.now(timezone.utc).isoformat()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def dump(obj):
    return json.dumps(obj, ensure_ascii=True, sort_keys=True, indent=2, allow_nan=False) + "\n"

def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        tmp.write_text(dump(obj), encoding="utf-8")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)

def reject_constant(x):
    raise Invalid("Non-JSON numeric constant: " + x)

def unique_object(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise Invalid("Duplicate JSON member name (raw evidence retained)")
        result[k] = v
    return result

def parse_json(data, exact=False):
    return json.loads(data, object_pairs_hook=unique_object, parse_constant=reject_constant,
                      parse_float=Decimal if exact else float)

def load(path):
    return parse_json(path.read_bytes())

def validate(name, obj):
    schema = load(ROOT / "contracts" / (name + ".schema.json"))
    errors = sorted(Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(obj), key=lambda e: str(list(e.path)))
    if errors:
        e = errors[0]
        # Do not echo raw values in diagnostics.
        raise Invalid(f"{name}: invalid contract at {list(e.path)} ({e.validator})")
    return obj

def decode(body, fmt):
    if fmt == "json":
        return parse_json(body, exact=True)
    if fmt == "ndjson":
        text = body.decode("utf-8-sig")
        return [parse_json(line, exact=True) for line in text.splitlines() if line.strip()]
    if fmt == "csv":
        reader = csv.reader(io.StringIO(body.decode("utf-8-sig"), newline=""), strict=True)
        header = next(reader, None)
        if not header or len(header) != len(set(header)) or any(not h for h in header):
            raise Invalid("CSV requires unique nonempty header names")
        rows = []
        for row in reader:
            if len(row) != len(header):
                raise Invalid("Ragged CSV record (raw evidence retained)")
            rows.append(dict(zip(header, row)))
        return rows
    raise Invalid("Unknown format")

def kind(x):
    if x is None: return "null"
    if isinstance(x, bool): return "boolean"
    if isinstance(x, int): return "integer"
    if isinstance(x, Decimal): return "decimal"
    if isinstance(x, str): return "string"
    if isinstance(x, list): return "array"
    if isinstance(x, dict): return "object"
    raise Invalid("Unsupported value type")

def token(x):
    """Typed comparison; never conflate bool/int/string, or int/decimal."""
    t = kind(x)
    if t == "array": return (t, tuple(token(i) for i in x))
    if t == "object": return (t, tuple(sorted((k, token(v)) for k, v in x.items())))
    return (t, x)

def init(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()): raise Invalid("Workspace must be empty")
    for d in ("raw", "artifacts", "gates", "approvals", "reviews"):
        (root / d).mkdir(mode=0o700)
    (root / "manifest.jsonl").touch(mode=0o600)
    (root / "attempts.jsonl").touch(mode=0o600)
    write(root / "plan.json", {"source":"CHANGE-ME", "boundary":"Describe accessible source and exclusions", "review_mode":"llm-assisted", "resources":[], "coverage_exceptions":[]})
    return root

def manifest(root):
    rows = []
    seen = set()
    for line in (root / "manifest.jsonl").read_text(encoding="utf-8").splitlines():
        r = validate("capture", parse_json(line))
        if r["id"] in seen: raise Invalid("Duplicate capture ID")
        seen.add(r["id"])
        if r["file"] != "raw/" + r["id"] + ".body": raise Invalid("Unexpected raw file path")
        rows.append(r)
    return rows

def safe_raw(root, row):
    p = root / row["file"]
    if p.is_symlink() or (root / "raw").is_symlink() or not p.is_file(): raise Invalid("Missing or symlinked capture: " + row["id"])
    with p.open("rb") as f: b = read_limited(f)
    if len(b) != row["bytes"] or sha(b) != row["sha256"]:
        raise Invalid("Capture integrity mismatch: " + row["id"])
    return b

def store(root, resource, body, fmt, cohort, context, locator, acquired_at=None, status="ok", http_status=None, started_at=None, observation_group=None, response_headers=None):
    if not (root / "manifest.jsonl").is_file(): raise Invalid("Initialize workspace first")
    plan = validate("plan", load(root / "plan.json"))
    if resource not in {r["id"] for r in plan["resources"]}: raise Invalid("Resource not declared in plan")
    if len(body) > MAX_BYTES: raise Invalid("Capture exceeds configured limit")
    parse_status = "valid"
    try: obj = decode(body, fmt)
    except (ValueError, UnicodeError, csv.Error, RecursionError, ArithmeticError): obj, parse_status = None, "invalid"
    uid = uuid.uuid4().hex
    r = {"id":uid,"resource":resource,"cohort":cohort,"context":context,"locator":locator,"acquired_at":acquired_at or now(),"recorded_at":now(),"format":fmt,"status":status,"parse_status":parse_status,"file":f"raw/{uid}.body","bytes":len(body),"sha256":sha(body),"shape":kind(obj) if parse_status=="valid" else None,"count":len(obj) if isinstance(obj,(list,dict)) else None}
    r["acquisition_basis"] = "operator-supplied" if acquired_at else "http-request" if started_at else "import-time-only"
    if observation_group is not None: r["observation_group"]=observation_group
    if response_headers is not None: r["response_headers"]=response_headers
    if http_status is not None: r["http_status"]=http_status
    if started_at is not None: r["started_at"]=started_at
    validate("capture", r)
    # Single writer only. A crash before manifest append leaves an orphan detected by gate.
    with (root / r["file"]).open("xb") as f: f.write(body)
    with (root / "manifest.jsonl").open("a", encoding="utf-8") as f: f.write(json.dumps(r, ensure_ascii=True, allow_nan=False)+"\n")
    return r

def read_limited(fileobj):
    body = fileobj.read(MAX_BYTES + 1)
    if len(body)>MAX_BYTES: raise Invalid("Capture exceeds configured limit; no partial capture recorded")
    return body

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs): return None

def attempts(root):
    return [validate("attempt",parse_json(line)) for line in (root / "attempts.jsonl").read_text(encoding="utf-8").splitlines()]

def record_failure(root, resource, cohort, context, locator, category, started_at=None):
    plan=validate("plan",load(root/"plan.json"))
    if resource not in {r["id"] for r in plan["resources"]}: raise Invalid("Resource not declared in plan")
    row=validate("attempt",{"id":uuid.uuid4().hex,"resource":resource,"cohort":cohort,"context":context,"locator":locator,"category":category,"started_at":started_at or now(),"ended_at":now()})
    with (root/"attempts.jsonl").open("a",encoding="utf-8") as f: f.write(json.dumps(row,ensure_ascii=True,allow_nan=False)+"\n")
    return row

def http_capture(root, resource, url, fmt, cohort, context, locator, observation_group=None):
    # Explicit operator-provided HTTPS URLs only; no crawling, no credential handling.
    plan=validate("plan",load(root/"plan.json"))
    if resource not in {r["id"] for r in plan["resources"]}: raise Invalid("Resource not declared in plan")
    u = urlsplit(url)
    if u.scheme != "https" or not u.hostname or u.username is not None or u.password is not None or u.fragment:
        raise Invalid("Use an explicit HTTPS URL without credentials or fragment")
    started = now()
    req = Request(url, headers={"Accept-Encoding":"identity","User-Agent":"source-first-data-modeling/0.1"}, method="GET")
    opener = build_opener(NoRedirect())
    try:
        try: response = opener.open(req, timeout=30)
        except HTTPError as exc: response = exc
        with response as r:
            body = read_limited(r)
            status = r.code
            headers = {k.lower():v for k,v in r.headers.items() if k.lower() in {"content-type","content-length","content-encoding","date","etag","last-modified","retry-after"}}
            if "content-length" in headers and int(headers["content-length"])!=len(body): raise Invalid("HTTP body length mismatch")
    except (URLError,OSError,http.client.HTTPException,ValueError) as exc:
        # No partial body presented as successful; retain sanitized failure metadata only.
        record_failure(root,resource,cohort,context,locator,type(exc).__name__,started)
        raise
    return store(root, resource, body, fmt, cohort, context, locator, status="ok" if 200<=status<300 else "error", http_status=status, started_at=started, observation_group=observation_group, response_headers=headers)

def records(root, rows, cohorts):
    for r in rows:
        if r["cohort"] in cohorts and r["status"]=="ok" and r["parse_status"]=="valid":
            yield r, decode(safe_raw(root,r),r["format"])

def escape(s): return str(s).replace("~","~0").replace("/","~1")
def unescape(s):
    if re.search(r"~(?![01])",s): raise Invalid("Invalid JSON Pointer escape")
    return s.replace("~1","/").replace("~0","~")

MISSING = object()
def pointer(obj, path, default=MISSING):
    if path == "": return obj
    if not isinstance(path,str) or not path.startswith("/"): raise Invalid("Expected JSON Pointer")
    for raw in path.split("/")[1:]:
        k=unescape(raw)
        if isinstance(obj,dict) and k in obj: obj=obj[k]
        elif isinstance(obj,list) and re.fullmatch(r"0|[1-9][0-9]*",k) and int(k)<len(obj): obj=obj[int(k)]
        else: return default
    return obj
