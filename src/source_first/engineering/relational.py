"""Bounded deterministic FD discovery and lossless, dependency-preserving 3NF synthesis.

Proofs are relative to the reviewed FD set, not a claim of complete domain semantics.
"""
from collections import Counter, defaultdict
from itertools import combinations
from math import comb
from time import monotonic

from ..evidence import Invalid, dump, sha

MAX_ATTRIBUTES = 10  # exact closure/projection/key enumeration bound
DEFAULTS = {"max_error": 0.01, "min_rows": 100, "min_repeated_groups": 20,
            "max_width": 3, "max_tests": 20000, "max_seconds": 300,
            "max_collection_rounds": 2, "max_elapsed_days": 14}


def powerset(attrs, width=None):
    attrs = sorted(attrs)
    for size in range(min(len(attrs), width if width is not None else len(attrs)) + 1):
        yield from map(frozenset, combinations(attrs, size))


def fd(left, right):
    return frozenset(left), right


def fd_json(f):
    return {"left": sorted(f[0]), "right": f[1]}


def fd_key(f):
    return (len(f[0]), tuple(sorted(f[0])), f[1])


def closure(attrs, fds):
    result = set(attrs)
    changed = True
    while changed:
        old = len(result)
        for left, right in fds:
            if left <= result:
                result.add(right)
        changed = len(result) != old
    return frozenset(result)


def canonical_cover(fds):
    fs = sorted(set(fds), key=fd_key)
    fs = [f for f in fs if f[1] not in f[0]]
    for old in list(fs):
        if old not in fs:
            continue
        lhs, rhs = old
        for attr in sorted(lhs):
            reduced = lhs - {attr}
            if rhs in closure(reduced, fs):
                fs.remove((lhs, rhs))
                lhs = reduced
                if (lhs, rhs) not in fs:
                    fs.append((lhs, rhs))
    for f in sorted(set(fs), key=fd_key):
        others = [x for x in fs if x != f]
        if f[1] in closure(f[0], others):
            fs = others
    return sorted(set(fs), key=fd_key)


def candidate_keys(attrs, fds):
    attrs = frozenset(attrs)
    if len(attrs) > MAX_ATTRIBUTES:
        raise Invalid("Exact key proof exceeds supported attribute bound; split the logical model")
    keys = []
    for lhs in powerset(attrs):
        if not any(k <= lhs for k in keys) and attrs <= closure(lhs, fds):
            keys.append(lhs)
    return keys


def project(attrs, fds):
    attrs = frozenset(attrs)
    return canonical_cover([(lhs, rhs) for lhs in powerset(attrs)
                            for rhs in sorted((closure(lhs, fds) & attrs) - lhs)])


def form_report(attrs, fds):
    attrs = frozenset(attrs)
    keys = candidate_keys(attrs, fds)
    prime = set().union(*keys)
    # Test implied FDs, not only the submitted cover.
    bad2, bad3, badb = [], [], []
    for lhs in powerset(attrs):
        rhses = (closure(lhs, fds) & attrs) - lhs
        for rhs in sorted(rhses):
            if attrs <= closure(lhs, fds):
                continue
            f = fd_json((lhs, rhs))
            if rhs not in prime:
                bad3.append(f)
                if any(lhs < k for k in keys):
                    bad2.append(f)
            badb.append(f)
    return {"keys": [sorted(k) for k in keys], "1NF": "pass",
            "2NF": "fail" if bad2 else "pass", "3NF": "fail" if bad3 else "pass",
            "BCNF": "fail" if badb else "pass",
            "4NF": "fail" if badb else "unverified", "5NF": "fail" if badb else "unverified",
            "violations": {"2NF": bad2, "3NF": bad3, "BCNF": badb},
            "qualification": "Computed over approved FDs; MVD/JD discovery and proofs are not implemented."}


def metrics(rows, lhs, rhs):
    groups = defaultdict(Counter)
    total = 0
    for row in rows:
        values = [row.get(k) for k in (*sorted(lhs), rhs)]
        if any(v is None for v in values):
            continue
        groups[tuple(values[:-1])][values[-1]] += 1
        total += 1
    violations = sum(sum(g.values()) - max(g.values()) for g in groups.values())
    return {"comparable_rows": total, "excluded_rows": len(rows) - total,
            "determinant_groups": len(groups),
            "repeated_groups": sum(sum(g.values()) > 1 for g in groups.values()),
            "removals": violations, "error": violations / total if total else None}


def discover(relation, rows, config):
    columns = sorted(relation["columns"])
    keys = [frozenset(k) for k in relation["keys"]]
    expected = sum(comb(len(columns), n) * (len(columns)-n)
                   for n in range(min(len(columns), config["max_width"])+1))
    emitted, tests = [], 0
    start = monotonic()
    # Deterministic order and recorded search bounds. Timeout is a hard incomplete-search outcome.
    for lhs in powerset(columns, config["max_width"]):
        for rhs in sorted(set(columns) - lhs):
            if tests >= config["max_tests"] or monotonic()-start > config["max_seconds"]:
                raise Invalid("FD search budget exhausted; narrow the scope or approve a new discovery configuration")
            tests += 1
            m = metrics(rows, lhs, rhs)
            implied = any(k <= lhs for k in keys)
            if implied and m["removals"]:
                raise Invalid("Approved key implies a contradicted dependency")
            if not implied and (m["error"] is None or m["error"] > config["max_error"]):
                continue
            if implied:
                category = "key_implied"
            elif not m["repeated_groups"] and lhs:
                category = "sample_unique"
            elif m["comparable_rows"] < config["min_rows"] or m["repeated_groups"] < config["min_repeated_groups"]:
                category = "low_support"
            else:
                category = "review"
            candidate = {"relation": relation["id"], **fd_json((lhs,rhs))}
            emitted.append({**candidate, "id": sha(dump(candidate).encode())[:24], "category": category, "metrics": m,
                            "implied_by": [sorted(k) for k in keys if k <= lhs]})
    return {"relation": relation["id"], "tested": tests, "expected": expected,
            "attribute_count": len(columns), "max_width": config["max_width"],
            "exhaustive_width": config["max_width"] >= len(columns)-1,
            "candidates": emitted, "row_count": len(rows),
            "note": "Candidate coverage is bounded; observed equality does not establish a semantic FD."}


def chase_lossless(attrs, fds, parts):
    """FD tableau chase. A row with all distinguished symbols proves losslessness."""
    attrs = sorted(attrs)
    rows = [[f"a:{a}" if a in p else f"b:{i}:{a}" for a in attrs] for i,p in enumerate(parts)]
    pos = {a:i for i,a in enumerate(attrs)}
    changed = True
    while changed:
        changed = False
        for left, rhs in fds:
            target = pos[rhs]
            for i,j in combinations(range(len(rows)),2):
                if all(rows[i][pos[a]] == rows[j][pos[a]] for a in left):
                    x,y=rows[i][target],rows[j][target]
                    if x == y:
                        continue
                    keep,drop = (x,y) if x.startswith("a:") or not y.startswith("a:") else (y,x)
                    for row in rows:
                        for n,v in enumerate(row):
                            if v == drop:
                                row[n] = keep
                    changed = True
        if any(all(x == f"a:{a}" for x,a in zip(row,attrs)) for row in rows):
            return True
    return False


def synthesize(attrs, fds):
    attrs = frozenset(attrs)
    cover = canonical_cover(fds)
    groups = defaultdict(set)
    for left,right in cover:
        groups[left].update(left | {right})
    parts = set(map(frozenset,groups.values()))
    parts = {p for p in parts if not any(p < q for q in parts)}
    keys = candidate_keys(attrs, cover)
    if not any(k <= p for k in keys for p in parts):
        parts.add(keys[0])
    parts = sorted(parts, key=lambda p:(len(p),sorted(p)))
    if set().union(*parts) != attrs:
        raise Invalid("Decomposition does not cover all attributes")
    projected = [project(p, cover) for p in parts]
    union = [f for fs in projected for f in fs]
    if not chase_lossless(attrs, cover, parts) or not all(r in closure(l, union) for l,r in cover):
        raise Invalid("Required lossless/dependency-preserving proof failed")
    reports = [form_report(p, pfs) for p,pfs in zip(parts,projected)]
    if any(r["3NF"] != "pass" for r in reports):
        raise Invalid("Synthesis did not produce 3NF")
    # SQL requires a nonempty key; zero-attribute key/singleton is an unsupported case.
    if any(not r["keys"] or not r["keys"][0] for r in reports):
        raise Invalid("Empty natural key/singleton synthesis requires an explicit reviewed model")
    return {"parts":[sorted(p) for p in parts], "proof":{"lossless":True,"dependency_preserving":True,
            "method":"FD tableau chase and projected closure", "cover":[fd_json(f) for f in cover]},
            "forms":reports, "projected_fds":[[fd_json(f) for f in fs] for fs in projected]}
