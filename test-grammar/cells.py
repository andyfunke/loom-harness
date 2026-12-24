import axes, formmap, templates, json
PREFER = {  # cells whose mechanism also fits a neighbour: use the neighbour's form first
 ("time","dup"):("count","dup"), ("order","partial"):("order","reorder"), ("abs","race"):("abs","leak"), ("abs","identity"):("abs","leak"), ("abs","partial"):("abs","leak"),
}
BACKLOG = {  # 16 backlog clades named by the earlier readers -> cells
 "concurrency_races": [("count","race"),("state","race"),("order","race"),("val","race"),("view","race"),("time","race")],
 "performance_budgets": [("limit","unbound"),("limit","boundary"),("time","unbound"),("time","boundary")],
 "resource_leaks": [("state","orphan"),("file","orphan"),("limit","orphan"),("limit","unbound")],
 "configuration_environment": [("val","wrong"),("sig","wrong"),("state","wrong")],
 "install_upgrade_migration": [("state","lossy"),("file","missing"),("state","stale"),("struct","stale")],
 "hostile_input_sink": [("abs","extra"),("abs","leak"),("count","extra"),("struct","extra")],
 "auth_session_crypto": [("sig","overreach"),("sig","missing"),("state","stale"),("abs","leak")],
 "privacy_retention": [("abs","leak"),("state","stale"),("file","stale")],
 "transactions_rollback": [("state","partial"),("count","dup")],
 "public_api_compat": [("struct","missing"),("val","wrong"),("sig","wrong"),("state","lossy")],
 "internationalisation": [("val","wrong"),("val","identity"),("val","lossy")],
 "streaming_large_io": [("limit","unbound"),("val","partial"),("msg","partial")],
 "signal_output": [("signal","wrong"),("signal","missing"),("signal","extra")],
 "ui_interaction": [("view","missing"),("view","wrong"),("view","stale"),("view","silent"),("view","extra")],
 "test_double_fidelity": [("count","leak"),("msg","wrong")],
 "model_backed_components": [("val","nondet"),("abs","leak"),("val","wrong")],
 "data_job_correctness": [("val","dup"),("val","stale"),("val","missing")],
}
# rubric field -> which breaks it can drive (Positive: the lawful case, a cell's test run on lawful input)
RUBRIC_BREAKS = {
 "Positive": list(axes.BRK),
 "Adverse twin": list(axes.BRK),
 "Invariant twin": ["race", "nondet", "identity", "reorder", "nonidem", "dup", "lossy"],
 "Witness": ["wrong", "missing", "extra", "lossy", "dup", "partial", "identity", "stale", "boundary"],
 "Unresolved": [],   # open items become ambiguous or held, never a form
 "Return": ["missing", "leak", "wrong", "extra", "dup", "silent", "stale", "overreach"],
}
def build():
    forms = {c: [] for c in axes.CELLS}
    for f, cs in formmap.M.items():
        for c in cs:
            if c in forms: forms[c].append(f)
    out = {}
    for c in axes.CELLS:
        o, b = c
        t = templates.T[b]
        out["%s.%s" % c] = dict(obs=o, brk=b, status="form", existing=forms[c], generic="G2.%s" % b, fires=t["fires"],
                                rubric=[r for r, bs in RUBRIC_BREAKS.items() if b in bs])
    for (o, b), why in axes.IMPOSSIBLE.items():
        out["%s.%s" % (o, b)] = dict(obs=o, brk=b, status="impossible", why=why)
    return out
if __name__ == "__main__":
    print("use check.py --accept to rewrite data/cells.json")
