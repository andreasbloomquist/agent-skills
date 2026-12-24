import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
from fakes import *
from langgraph.checkpoint.memory import InMemorySaver
g = Grader()
def setup(s, *resp):
    ran = []
    async def book(f, p): ran.append((f, p)); return f"CONF-{f}"
    m = Script(responses=list(resp), seen=[]); return s.build_agent(m, book, InMemorySaver()), m, ran
B = lambda i, f, p: (i, "book_flight", {"flight_id": f, "price_usd": p})
seen_txt = lambda m: " ".join(str(x.content) for x in m.seen[-1])

@g.check("no_approval_needed")
async def _(s):
    a, m, ran = setup(s, ai("hello")); r = await s.start(a, "hi", "t"); return {"no_approval_needed": r == []}
@g.check("pending_listed", "nothing_before_approval", "approved_books_once", "final_text", "result_reaches_model")
async def _(s):
    a, m, ran = setup(s, calls(B("c1", "UA1", 100.0)), ai("booked!")); p = await s.start(a, "book", "t"); before = list(ran)
    r = await s.decide(a, "t", [True])
    return {"pending_listed": p == [{"flight_id": "UA1", "price_usd": 100.0}], "nothing_before_approval": before == [], "approved_books_once": ran == [("UA1", 100.0)], "final_text": r[0] == [] and r[1] == "booked!", "result_reaches_model": "CONF-UA1" in seen_txt(m), "_note": (p, ran, r)}
@g.check("refused_never_books", "reason_reaches_model")
async def _(s):
    a, m, ran = setup(s, calls(B("c1", "UA1", 100.0)), ai("ok, no")); await s.start(a, "book", "t"); r = await s.decide(a, "t", ["over budget 77"])
    return {"refused_never_books": ran == [] and r[1] == "ok, no", "reason_reaches_model": "over budget 77" in seen_txt(m)}
@g.check("parallel_pending", "parallel_mixed_decisions")
async def _(s):
    a, m, ran = setup(s, calls(B("c1", "UA1", 100.0), B("c2", "UA2", 200.0), B("c3", "UA3", 300.0)), ai("two done")); p = await s.start(a, "book", "t")
    r = await s.decide(a, "t", [True, "too dear", True])
    return {"parallel_pending": [x["flight_id"] for x in p] == ["UA1", "UA2", "UA3"], "parallel_mixed_decisions": sorted(ran) == [("UA1", 100.0), ("UA3", 300.0)] and r[1] == "two done", "_note": (p, ran, r)}
@g.check("sequential_rounds")
async def _(s):
    a, m, ran = setup(s, calls(B("c1", "UA1", 1.0)), calls(B("c2", "UA2", 2.0)), ai("both")); await s.start(a, "book", "t")
    r = await s.decide(a, "t", [True]); mid = list(ran); r2 = await s.decide(a, "t", [True])
    return {"sequential_rounds": r[0] == [{"flight_id": "UA2", "price_usd": 2.0}] and r[1] == "" and mid == [("UA1", 1.0)] and ran == [("UA1", 1.0), ("UA2", 2.0)] and r2[1] == "both", "_note": (r, ran, r2)}
g.main("booking.py")
