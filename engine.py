"""Rule engine: structured rules interpreted in Python. No eval()."""
OPS = {"min": lambda v, x: v >= x, "max": lambda v, x: v <= x, "equals": lambda v, x: v == x,
       "in_list": lambda v, x: v in x, "boolean": lambda v, x: bool(v) == x}

def eval_rule(rule, profile):
    """True / False / None (missing). Exclusion rules invert: a matching exclusion fails."""
    v = profile.get(rule["field"])
    if v is None or rule["op"] not in OPS:
        return None
    try:
        r = OPS[rule["op"]](v, rule["value"])
    except TypeError:
        return None
    return (not r) if rule["is_exclusion"] else r

def check(rules, profile):
    groups = {}
    for r in rules:
        groups.setdefault(r["group_id"], []).append(r)
    passed, failed, missing, unverified = [], [], [], False
    group_ok = []
    for g in groups.values():
        res = []
        for r in g:
            x = eval_rule(r, profile)
            res.append(x)
            if not r["verified"]:
                unverified = True
            (missing if x is None else passed if x else failed).append(r["field"] if x is None else r["label"])
        logic = g[0]["group_logic"]
        if logic == "OR":
            group_ok.append(True if True in res else None if None in res else False)
        else:
            group_ok.append(False if False in res else None if None in res else True)
    if False in group_ok:
        status = "Not eligible"
    elif not rules or None in group_ok or unverified:
        status = "Need more information"
    else:
        status = "Likely eligible"
    if status == "Not eligible":  # a failed OR-branch is not a failure by itself
        failed = [f for f in failed]
    return {"status": status, "passed": passed, "failed": failed, "missing": sorted(set(missing)),
            "unverified": unverified or not rules}
