"""Additive business CRM module for 2027m. Mount behind the existing owner session.
No credentials, contact records or payment data are stored in source control."""
import json
import sqlite3
import uuid
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlsplit
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parent
CURRENCIES = {"SAR", "YER", "USD", "AED", "EUR", "KWD", "QAR", "OMR", "BHD"}
STATES = {"جديد", "قيد العمل", "بانتظار العميل", "مكتمل"}
def clean(val, maxlen=300):
    return str(val or "").strip()[:maxlen]
def dateval(value):
    value = clean(value, 10)
    if value:
        datetime.strptime(value, "%Y-%m-%d")
    return value
def money(value):
    try:
        d = Decimal(str(value or "0"))
        if not d.is_finite() or d < 0 or d > Decimal("999999999.99"):
            raise ValueError()
        return int(d.quantize(Decimal("0.01")) * 100)
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("أدخل مبلغًا صحيحًا غير سالب")
def phone(value):
    val = clean(value, 60).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789"))
    if not re.fullmatch(r"[+\d() .-]+", val) or not 6 <= len(re.sub(r"\D","", val)) <= 15:
        raise ValueError("أدخل رقم هاتف صالحًا")
    digits = re.sub(r"\D", "", val)
    return ("+" + digits) if val.startswith("+") else digits
def website(value):
    raw = clean(value, 600)
    if "://" not in raw:
        raw = "https://" + raw
    p = urlsplit(raw)
    if p.scheme not in ("https","http") or not p.hostname or p.username or p.password or not re.fullmatch(r"[a-zA-Z0-9.-]+", p.hostname) or "." not in p.hostname:
        raise ValueError("رابط الموقع غير صالح")
    return "https://" + p.hostname.lower().removeprefix("www.") + "/"

class CRM:
    def __init__(self, db, seed=None, work_overview=None):
        self.db = Path(db)
        self.db.parent.mkdir(parents=True, exist_ok=True)
        self.work_overview = work_overview
        with self.connect() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS crm_sites(url TEXT PRIMARY KEY, name TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS crm_clients(id TEXT PRIMARY KEY, name TEXT NOT NULL, phone TEXT NOT NULL UNIQUE,
              location TEXT NOT NULL, site TEXT REFERENCES crm_sites(url), currency TEXT NOT NULL,
              agreed INTEGER NOT NULL CHECK(agreed>=0), paid INTEGER NOT NULL CHECK(paid>=0 AND paid<=agreed),
              status TEXT NOT NULL, notes TEXT NOT NULL, created TEXT NOT NULL, updated TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS crm_tasks(id TEXT PRIMARY KEY, title TEXT NOT NULL,
              client_id TEXT REFERENCES crm_clients(id), site TEXT REFERENCES crm_sites(url), due TEXT NOT NULL,
              status TEXT NOT NULL, notes TEXT NOT NULL, updated TEXT NOT NULL);
            """)
        if seed:
            if isinstance(seed, (str, Path)):
                seed = json.loads(Path(seed).read_text(encoding="utf-8"))
            self.import_sites(seed)

    @contextmanager
    def connect(self):
        c = sqlite3.connect(self.db, timeout=10)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA journal_mode=WAL")
        try:
            with c:
                yield c
        finally:
            c.close()

    def import_sites(self, items):
        with self.connect() as c:
            for item in items:
                url = website(item.get("url") or item.get("site"))
                c.execute("INSERT OR IGNORE INTO crm_sites VALUES(?,?)", (url, clean(item.get("name"), 180) or url))

    def overview(self):
        with self.connect() as c:
            sites = [dict(r) for r in c.execute("SELECT * FROM crm_sites ORDER BY name,url")]
            clients = [dict(r) for r in c.execute("SELECT *,(agreed-paid) AS remaining FROM crm_clients ORDER BY updated DESC")]
            tasks = [dict(r) for r in c.execute("SELECT * FROM crm_tasks ORDER BY CASE WHEN due='' THEN 1 ELSE 0 END,due,updated DESC")]
        work = {"runs":[],"steps":[],"sites":[]}
        if self.work_overview:
            try:
                data = self.work_overview()
                self.import_sites(data.get("sites",[]))
                with self.connect() as c:
                    sites = [dict(r) for r in c.execute("SELECT * FROM crm_sites ORDER BY name,url")]
                work = {key:data.get(key,[]) for key in work}
            except Exception:
                work["unavailable"] = True
        totals = {}
        for r in clients:
            cur = totals.setdefault(r["currency"], {"agreed":0,"paid":0,"remaining":0})
            for k in cur:
                cur[k] += r[k]
        return {"sites":sites,"clients":clients,"tasks":tasks,"totals":totals,"work":work}

    def add_site(self, data):
        url = website(data.get("url"))
        name = clean(data.get("name"),180) or url
        with self.connect() as c:
            c.execute("INSERT INTO crm_sites VALUES(?,?) ON CONFLICT(url) DO UPDATE SET name=excluded.name",(url,name))
        return {"url":url,"name":name}

    def save_client(self, d):
        i = clean(d.get("id"),32)
        n = clean(d.get("name"),160)
        if not n:
            raise ValueError("اسم العميل مطلوب")
        p = phone(d.get("phone"))
        site = website(d["site"]) if d.get("site") else None
        currency = clean(d.get("currency"),3)
        if currency not in CURRENCIES:
            raise ValueError("حدد العملة")
        agreed, paid = money(d.get("agreed")), money(d.get("paid"))
        if paid > agreed:
            raise ValueError("المدفوع لا يمكن أن يتجاوز المبلغ المتفق عليه")
        status = clean(d.get("status"),30)
        if status not in STATES:
            raise ValueError("حدد حالة العميل")
        now = datetime.now(timezone.utc).isoformat()
        fields = (n,p,clean(d.get("location"),600),site,currency,agreed,paid,status,clean(d.get("notes"),3000))
        try:
            with self.connect() as c:
                if i:
                    r=c.execute("UPDATE crm_clients SET name=?,phone=?,location=?,site=?,currency=?,agreed=?,paid=?,status=?,notes=?,updated=? WHERE id=?", fields+(now,i))
                    if not r.rowcount: raise ValueError("العميل غير موجود")
                else:
                    i = uuid.uuid4().hex
                    c.execute("INSERT INTO crm_clients VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (i,)+fields+(now,now))
        except sqlite3.IntegrityError:
            raise ValueError("الرقم مسجل بالفعل أو الموقع غير موجود في الدليل")
        return {"id":i,"remaining":agreed-paid}
    def save_task(self,d):
        i=clean(d.get("id"),32)
        title=clean(d.get("title"),200)
        if not title: raise ValueError("عنوان المتابعة مطلوب")
        client=clean(d.get("client_id"),32) or None
        site=website(d["site"]) if d.get("site") else None
        due=dateval(d.get("due"))
        state=clean(d.get("status"),30)
        if state not in STATES: raise ValueError("حدد حالة المتابعة")
        now=datetime.now(timezone.utc).isoformat()
        fields=(title,client,site,due,state,clean(d.get("notes"),3000),now)
        try:
            with self.connect() as c:
                if i:
                    r=c.execute("UPDATE crm_tasks SET title=?,client_id=?,site=?,due=?,status=?,notes=?,updated=? WHERE id=?",fields+(i,))
                    if not r.rowcount: raise ValueError("المتابعة غير موجودة")
                else:
                    i=uuid.uuid4().hex
                    c.execute("INSERT INTO crm_tasks VALUES(?,?,?,?,?,?,?,?)",(i,)+fields)
        except sqlite3.IntegrityError:
            raise ValueError("العميل أو الموقع غير موجود")
        return {"id":i}
    def manager_context(self, client_phone=None):
        """Private gateway use only: data for authorized owner/business requests, never for unrelated WhatsApp contacts."""
        d=self.overview()
        if client_phone:
            p=phone(client_phone)
            matches=[r for r in d["clients"] if r["phone"].lstrip("+")==p.lstrip("+")]
            ids={r["id"] for r in matches}
            return {"clients":matches, "tasks":[r for r in d["tasks"] if r["client_id"] in ids]}
        return d

    def dispatch(self, handler, authorized):
        """Call before the existing GET/POST handlers; returns False for other routes.
        authorized(handler) must validate the existing owner session; never expose this API unauthenticated.
        """
        p=urlsplit(handler.path).path
        if p not in {"/business/", "/business/app.js", "/business/style.css", "/api/business/overview", "/api/business/client", "/api/business/task", "/api/business/site"}:
            return False
        if not authorized(handler):
            handler.send_json(401,{"error":"افتح لوحة الإدارة عبر رابطك الحالي أولًا"})
            return True
        try:
            if handler.command == "GET":
                assets={"/business/":("index.html","text/html"),"/business/app.js":("app.js","application/javascript"),"/business/style.css":("style.css","text/css")}
                if p in assets:
                    fn,typ=assets[p]
                    body=(ROOT/fn).read_bytes()
                    handler.send_response(200)
                    handler.send_header("Content-Type",typ+"; charset=utf-8")
                    handler.send_header("Content-Length",str(len(body)))
                    handler.send_header("Cache-Control","no-store")
                    handler.end_headers()
                    handler.wfile.write(body)
                elif p=="/api/business/overview":
                    handler.send_json(200,self.overview())
                else: handler.send_json(405,{"error":"طريقة الطلب غير صالحة"})
            elif handler.command=="POST" and p in {"/api/business/client","/api/business/task","/api/business/site"}:
                size=int(handler.headers.get("Content-Length","0"))
                if not 0<size<=12000 or handler.headers.get_content_type()!="application/json":
                    raise ValueError("طلب غير صالح")
                d=json.loads(handler.rfile.read(size))
                if not isinstance(d,dict): raise ValueError("طلب غير صالح")
                fn={"/api/business/client":self.save_client,"/api/business/task":self.save_task,"/api/business/site":self.add_site}[p]
                handler.send_json(200,fn(d))
            else: handler.send_json(405,{"error":"طريقة الطلب غير صالحة"})
        except (ValueError,KeyError,TypeError,InvalidOperation):
            handler.send_json(400,{"error": str(__import__("sys").exc_info()[1])[:200]})
        except Exception:
            handler.send_json(500,{"error":"تعذر إتمام العملية"})
        return True
