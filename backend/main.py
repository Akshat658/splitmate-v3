"""SplitMate API: authenticated, transactional group ledger."""
import os
from contextlib import contextmanager
from uuid import UUID, uuid4
from datetime import date, datetime, timezone
import base64, binascii
import httpx
import psycopg
from psycopg.types.json import Jsonb
from fastapi import FastAPI, Depends, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ConfigDict, StrictInt

app = FastAPI(title="SplitMate API", version="3.0")
origins = [x.strip().rstrip("/") for x in os.getenv("FRONTEND_ORIGINS", "http://localhost:5173").split(",") if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False, allow_methods=["GET","POST","PUT","DELETE","OPTIONS"], allow_headers=["Authorization","Content-Type"])
PALETTE = ["#b9eb76","#f7b98f","#a7baf9","#deb2ef","#f3d782"]

def problem(code, msg): raise HTTPException(code, msg)
def allowed(email):
    return email.lower() in {e.strip().lower() for e in os.getenv("ALLOWED_EMAILS","").split(",") if e.strip()}

def current_user(authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "): problem(401,"Sign in required")
    url = os.getenv("SUPABASE_URL","").rstrip("/")
    key = os.getenv("SUPABASE_ANON_KEY","")
    if not url or not key: problem(503,"Authentication is not configured")
    try:
        r=httpx.get(url+"/auth/v1/user",headers={"apikey":key,"Authorization":authorization},timeout=10)
    except httpx.HTTPError: problem(503,"Authentication service unavailable")
    if r.status_code!=200: problem(401,"Session expired")
    u=r.json(); email=(u.get("email") or "").lower()
    if not u.get("email_confirmed_at") or not allowed(email): problem(403,"This email is not approved for SplitMate")
    return {"id":str(UUID(u["id"])),"email":email,"name":(u.get("user_metadata",{}).get("display_name") or email.split("@")[0])[:60]}

@contextmanager
def db():
    url=os.getenv("DATABASE_URL")
    if not url: problem(503,"Database is not configured")
    with psycopg.connect(url,prepare_threshold=None,connect_timeout=10) as conn:
        yield conn

class Strict(BaseModel): model_config=ConfigDict(extra="forbid")
class MemberInput(Strict):
    name: str=Field(min_length=1,max_length=60)
    email: str=Field(min_length=3,max_length=254)
class GroupInput(Strict):
    name: str=Field(min_length=1,max_length=100)
    description: str=Field(default="",max_length=200)
    kind: str="other"
    members: list[MemberInput]=Field(default_factory=list,max_length=30)
class GroupSettings(Strict):
    name: str=Field(min_length=1,max_length=100)
    description: str=Field(default="",max_length=200)
    kind: str="other"
    simplify: bool=True
    note: str=Field(default="",max_length=2000)

class CommentInput(Strict):
    text: str=Field(min_length=1,max_length=1000)

class ExpenseInput(Strict):
    title: str=Field(min_length=1,max_length=150)
    amount: int=Field(gt=0,le=100_000_000,strict=True)
    payer: str
    payments: dict[str,StrictInt]|None=None
    note: str=Field(default="",max_length=2000)
    receipt: str|None=Field(default=None,max_length=900000)
    shares: dict[str,StrictInt]
    category: str
    date: date
class SettlementInput(Strict):
    from_: str=Field(alias="from")
    to: str
    amount: int=Field(gt=0,le=100_000_000,strict=True)
    date: date

def group_view(doc,user):
    # The email address is needed to resolve an invited member's stable ledger identity.
    out={**doc,"myMemberId":next(m["id"] for m in doc["members"] if m["email"]==user["email"] and not m.get("inactive"))}
    return out

def member(doc,user):
    match=next((m for m in doc["members"] if m["email"]==user["email"] and not m.get("inactive")),None)
    if not match: problem(404,"Group not found")
    return match

def load(conn,gid,user,lock=False):
    row=conn.execute("select document, revision from public.splitmate_groups where id=%s"+(" for update" if lock else ""),(gid,)).fetchone()
    if not row: problem(404,"Group not found")
    doc,rev=row; member(doc,user)
    return doc,rev

def save(conn,gid,doc,rev):
    conn.execute("update public.splitmate_groups set document=%s, revision=%s where id=%s",(Jsonb(doc),rev+1,gid))

def ledger(doc):
    b={m["id"]:0 for m in doc["members"]}
    for e in doc["expenses"]:
        for mid,n in (e.get("payments") or {e["payer"]:e["amount"]}).items(): b[mid]+=n
        for mid,n in e["shares"].items(): b[mid]-=n
    for s in doc["settlements"]: b[s["from"]]+=s["amount"]; b[s["to"]]-=s["amount"]
    return b

def suggested_transfers(doc):
    def match(b):
        debt=sorted(((k,-v) for k,v in b.items() if v<0),key=lambda x:-x[1])
        credit=sorted(((k,v) for k,v in b.items() if v>0),key=lambda x:-x[1])
        debt=[list(x) for x in debt];credit=[list(x) for x in credit];i=j=0;out=[]
        while i<len(debt) and j<len(credit):
            n=min(debt[i][1],credit[j][1]);out.append((debt[i][0],credit[j][0],n))
            debt[i][1]-=n;credit[j][1]-=n
            if not debt[i][1]:i+=1
            if not credit[j][1]:j+=1
        return out
    if doc.get("simplify",True):return match(ledger(doc))
    pairs={}
    def add(f,t,n):
        a,b=sorted((f,t));pairs[a,b]=pairs.get((a,b),0)+(n if f==a else -n)
    for e in doc["expenses"]:
        b={m["id"]:0 for m in doc["members"]}
        for k,n in (e.get("payments") or {e["payer"]:e["amount"]}).items():b[k]+=n
        for k,n in e["shares"].items():b[k]-=n
        for f,t,n in match(b):add(f,t,n)
    for s in doc["settlements"]:add(s["to"],s["from"],s["amount"])
    return [(a,b,n) if n>0 else (b,a,-n) for (a,b),n in pairs.items() if n]

def validate_expense(doc, item):
    ids={m["id"] for m in doc["members"] if not m.get("inactive")}
    if item.payer not in ids or not item.shares or not set(item.shares)<=ids: problem(422,"Invalid expense participants")
    if any(type(v) is not int or v<0 for v in item.shares.values()) or sum(item.shares.values())!=item.amount: problem(422,"Shares must add up to the expense amount")
    if item.payments is not None and (not item.payments or not set(item.payments)<=ids or any(v<=0 for v in item.payments.values()) or sum(item.payments.values())!=item.amount or item.payer not in item.payments): problem(422,"Contributions must add up to the bill")
    if item.receipt:
        if not item.receipt.startswith(("data:image/jpeg;base64,","data:image/png;base64,","data:image/webp;base64,")): problem(422,"Unsupported receipt image")
        try: raw=base64.b64decode(item.receipt.split(",",1)[1],validate=True)
        except (ValueError,binascii.Error): problem(422,"Invalid receipt encoding")
        if not raw or len(raw)>650000: problem(422,"Receipt is too large")
        if not (raw.startswith(b"\xff\xd8\xff") or raw.startswith(b"\x89PNG\r\n\x1a\n") or (raw.startswith(b"RIFF") and raw[8:12]==b"WEBP")): problem(422,"Invalid receipt format")
    if item.category not in {"Food","Transport","Sports","Shopping","Other"} or not item.title.strip(): problem(422,"Invalid description or category")

@app.get("/health")
def health(): return {"status":"ok"}

@app.get("/api/bootstrap")
def bootstrap(user=Depends(current_user)):
    with db() as conn:
        rows=conn.execute("select document from public.splitmate_groups where document->'members' @> %s::jsonb order by created_at",(Jsonb([{"email":user["email"]}]),)).fetchall()
    return {"user":user,"groups":[group_view(r[0],user) for r in rows if any(m["email"]==user["email"] and not m.get("inactive") for m in r[0]["members"])]}

@app.post("/api/groups",status_code=201)
def create_group(body:GroupInput,user=Depends(current_user)):
    if not body.name.strip(): problem(422,"Group name required")
    if body.kind not in {"trip","home","couple","other","direct"}: problem(422,"Invalid group type")
    if body.kind=="direct" and len(body.members)!=1: problem(422,"Direct expenses require one friend")
    gid=str(uuid4()); members=[{"id":str(uuid4()),"name":user["name"],"email":user["email"],"color":PALETTE[0]}]
    seen={user["email"]}
    for m in body.members:
        email=m.email.strip().lower()
        if email in seen or not allowed(email) or not m.name.strip(): problem(422,"Members must have unique approved email addresses")
        seen.add(email);members.append({"id":str(uuid4()),"name":m.name.strip(),"email":email,"color":PALETTE[(len(members))%len(PALETTE)]})
    doc={"id":gid,"ownerId":user["id"],"name":body.name.strip(),"description":body.description.strip() or "Shared expenses","emoji":{"trip":"🧭","home":"🏡","couple":"💛","direct":"🤝","other":"✨"}[body.kind],"kind":body.kind,"simplify":True,"members":members,"expenses":[],"settlements":[]}
    with db() as conn: conn.execute("insert into public.splitmate_groups(id,owner_id,document) values(%s,%s,%s)",(gid,user["id"],Jsonb(doc)))
    return group_view(doc,user)

@app.post("/api/groups/{gid}/members",status_code=201)
def add_member(gid:UUID,body:MemberInput,user=Depends(current_user)):
    with db() as conn:
        doc,rev=load(conn,gid,user,True)
        if doc.get("kind")=="direct": problem(422,"Direct circles have two members")
        owner=conn.execute("select owner_id from public.splitmate_groups where id=%s",(gid,)).fetchone()[0]
        if str(owner)!=user["id"]: problem(403,"Only the group creator can add members")
        email=body.email.strip().lower()
        if not allowed(email) or not body.name.strip() or any(m["email"]==email and not m.get("inactive") for m in doc["members"]): problem(422,"Enter a unique approved email and name")
        existing=next((m for m in doc["members"] if m["email"]==email),None)
        if existing:
            existing.pop("inactive",None);existing["name"]=body.name.strip();save(conn,gid,doc,rev);return group_view(doc,user)
        if len(doc["members"])>=31: problem(422,"Group member limit reached")
        doc["members"].append({"id":str(uuid4()),"name":body.name.strip(),"email":email,"color":PALETTE[len(doc["members"])%len(PALETTE)]})
        save(conn,gid,doc,rev)
    return group_view(doc,user)

@app.post("/api/groups/{gid}/expenses",status_code=201)
def add_expense(gid:UUID,body:ExpenseInput,user=Depends(current_user)):
    with db() as conn:
        doc,rev=load(conn,gid,user,True);validate_expense(doc,body)
        e={**body.model_dump(mode="json"),"id":str(uuid4()),"group":str(gid),"createdBy":user["id"]}
        doc["expenses"].append(e);save(conn,gid,doc,rev)
    return e

@app.put("/api/groups/{gid}/expenses/{eid}")
def edit_expense(gid:UUID,eid:UUID,body:ExpenseInput,user=Depends(current_user)):
    with db() as conn:
        doc,rev=load(conn,gid,user,True);validate_expense(doc,body)
        e=next((e for e in doc["expenses"] if e["id"]==str(eid)),None)
        if not e: problem(404,"Expense not found")
        if e["createdBy"]!=user["id"]: problem(403,"Only the creator can edit this expense")
        if any(m.get("inactive") and (m["id"] in e["shares"] or m["id"] in (e.get("payments") or {e["payer"]:e["amount"]})) for m in doc["members"]): problem(409,"Cannot change expenses involving former members")
        e.update(body.model_dump(mode="json"));save(conn,gid,doc,rev)
    return e

@app.delete("/api/groups/{gid}/expenses/{eid}")
def delete_expense(gid:UUID,eid:UUID,user=Depends(current_user)):
    with db() as conn:
        doc,rev=load(conn,gid,user,True)
        e=next((e for e in doc["expenses"] if e["id"]==str(eid)),None)
        if not e: problem(404,"Expense not found")
        if e["createdBy"]!=user["id"]: problem(403,"Only the creator can delete this expense")
        if any(m.get("inactive") and (m["id"] in e["shares"] or m["id"] in (e.get("payments") or {e["payer"]:e["amount"]})) for m in doc["members"]): problem(409,"Cannot change expenses involving former members")
        doc["expenses"].remove(e);save(conn,gid,doc,rev)
    return {"ok":True}

@app.post("/api/groups/{gid}/settlements",status_code=201)
def record_settlement(gid:UUID,body:SettlementInput,user=Depends(current_user)):
    with db() as conn:
        doc,rev=load(conn,gid,user,True); b=ledger(doc)
        if body.from_==body.to or body.from_ not in b or body.to not in b: problem(422,"Invalid settlement members")
        if not any(f==body.from_ and t==body.to and n>=body.amount for f,t,n in suggested_transfers(doc)): problem(409,"Balances changed. Refresh and try again.")
        if member(doc,user)["id"] not in (body.from_,body.to): problem(403,"Only a payment participant can record it")
        s={**body.model_dump(mode="json",by_alias=True),"id":str(uuid4()),"group":str(gid),"createdBy":user["id"]}
        doc["settlements"].append(s);save(conn,gid,doc,rev)
    return s


@app.put("/api/groups/{gid}/settings")
def update_group(gid:UUID,body:GroupSettings,user=Depends(current_user)):
    with db() as conn:
        doc,rev=load(conn,gid,user,True)
        if doc["ownerId"]!=user["id"]: problem(403,"Only the creator can change group settings")
        if not body.name.strip() or body.kind not in {"trip","home","couple","other","direct"}: problem(422,"Invalid group settings")
        if (doc.get("kind")=="direct")!=(body.kind=="direct"): problem(422,"Cannot change direct circle type")
        if doc.get("simplify",True)!=body.simplify and doc["settlements"]: problem(409,"Debt mode cannot change after recorded payments")
        doc.update(body.model_dump());doc["name"]=body.name.strip()
        doc["emoji"]={"trip":"🧭","home":"🏡","couple":"💛","direct":"🤝","other":"✨"}[body.kind]
        save(conn,gid,doc,rev)
    return group_view(doc,user)

@app.post("/api/groups/{gid}/expenses/{eid}/comments",status_code=201)
def comment(gid:UUID,eid:UUID,body:CommentInput,user=Depends(current_user)):
    with db() as conn:
        doc,rev=load(conn,gid,user,True)
        e=next((e for e in doc["expenses"] if e["id"]==str(eid)),None)
        if e is None: problem(404,"Expense not found")
        if not body.text.strip(): problem(422,"Comment is empty")
        if len(e.get("comments",[]))>=100: problem(422,"Comment limit reached")
        c={"id":str(uuid4()),"author":member(doc,user)["id"],"text":body.text.strip(),"createdAt":datetime.now(timezone.utc).isoformat()}
        e.setdefault("comments",[]).append(c);save(conn,gid,doc,rev)
    return c

@app.delete("/api/groups/{gid}")
def delete_group(gid:UUID,user=Depends(current_user)):
    with db() as conn:
        doc,_=load(conn,gid,user,True)
        if doc["ownerId"]!=user["id"]: problem(403,"Only the creator can delete a group")
        if suggested_transfers(doc): problem(409,"Settle every balance before deleting")
        conn.execute("delete from public.splitmate_groups where id=%s",(gid,))
    return {"ok":True}

@app.post("/api/groups/{gid}/leave")
def leave_group(gid:UUID,user=Depends(current_user)):
    with db() as conn:
        doc,rev=load(conn,gid,user,True)
        m=member(doc,user)
        if any(m["id"] in (f,t) for f,t,_ in suggested_transfers(doc)): problem(409,"Settle your circle balances before leaving")
        if doc["ownerId"]==user["id"]: problem(409,"The creator must retain ownership or delete a settled circle")
        m["inactive"]=True
        save(conn,gid,doc,rev)
    return {"ok":True}
