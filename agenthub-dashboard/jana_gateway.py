"""Jana conversations, image queue and owner gallery. No image-vault encryption."""
import base64, hashlib, json, os, pathlib, re, secrets, sqlite3, threading, time
import urllib.request, urllib.error
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlparse
ROOT=pathlib.Path(os.getenv("JANA_DATA","/data"));ROOT.mkdir(parents=True,exist_ok=True)
FILES=ROOT/"images";FILES.mkdir(exist_ok=True);os.chmod(ROOT,0o700);os.chmod(FILES,0o700)
QUEUE_WAKE=threading.Event()
DB=ROOT/"jana.sqlite3"; STATIC=pathlib.Path(os.getenv("JANA_STATIC","/app"))
IMAGE=os.getenv("JANA_IMAGE_URL","http://127.0.0.1:8190");OLLAMA=os.getenv("JANA_OLLAMA_URL","http://127.0.0.1:11434")
ORIGINS={"https://team.mzak.tech","https://mzak.tech"};COOKIE="jana_device"
MIMES={"image/png":"png","image/jpeg":"jpg","image/webp":"webp"}
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def conn():
 c=sqlite3.connect(DB,timeout=15);c.row_factory=sqlite3.Row;c.execute("PRAGMA journal_mode=WAL")
 c.executescript("""CREATE TABLE IF NOT EXISTS claims(hash TEXT PRIMARY KEY,expires INTEGER,used INTEGER DEFAULT 0);
 CREATE TABLE IF NOT EXISTS sessions(hash TEXT PRIMARY KEY,expires INTEGER);
 CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,created INTEGER,prompt TEXT,payload TEXT,status TEXT,progress INTEGER,backend_job TEXT,output TEXT,error TEXT,updated INTEGER);
 CREATE TABLE IF NOT EXISTS photos(id TEXT PRIMARY KEY,created INTEGER,prompt TEXT,model TEXT,seed TEXT,mime TEXT,name TEXT,bytes INTEGER);""");return c
def request(base,path,data=None,timeout=8):
 try:
  b=json.dumps(data).encode() if data is not None else None
  req=urllib.request.Request(base+path,data=b,headers={"Content-Type":"application/json"})
  with urllib.request.urlopen(req,timeout=timeout) as r:return r.status,json.loads(r.read(16000000))
 except urllib.error.HTTPError as e:
  try:return e.code,json.loads(e.read(100000))
  except Exception:return e.code,{"error":"backend error"}
 except Exception:return 503,{"error":"image backend unavailable"}
def translate(prompt):
 if not re.search(r"[\u0600-\u06ff]",prompt):return prompt
 try:
  code,d=request(OLLAMA,"/api/chat",{"model":"qwen3:1.7b","stream":False,"think":False,"keep_alive":"2m","messages":[{"role":"system","content":"Translate Arabic image descriptions into a concise English visual prompt. Preserve all visual details, clothing and ages. If the subject is clearly an adult woman or adult man, describe them as adult. Output only the English image prompt; no questions or explanations."},{"role":"user","content":prompt}],"options":{"num_predict":180,"temperature":0.1}},timeout=16)
  result=d.get("message",{}).get("content","").strip()
  if code==200 and result and len(result)<1500 and not result.endswith("?"):return result
 except Exception:pass
 return prompt
def auth(headers):
 try:
  cookies=SimpleCookie();cookies.load(headers.get("Cookie",""));token=cookies[COOKIE].value
  if not re.fullmatch(r"[A-Za-z0-9_-]{43}",token):return False
  with conn() as c:return bool(c.execute("SELECT 1 FROM sessions WHERE hash=? AND expires>?",(digest(token),int(time.time()))).fetchone())
 except Exception:return False
def activate(token):
 if not re.fullmatch(r"[A-Za-z0-9_-]{43}",token):return None
 now=int(time.time());session=secrets.token_urlsafe(32)
 with conn() as c:
  c.execute("BEGIN IMMEDIATE")
  row=c.execute("UPDATE claims SET used=1 WHERE hash=? AND expires>=? AND used=0",(digest(token),now))
  if row.rowcount!=1:return None
  c.execute("INSERT INTO sessions VALUES(?,?)",(digest(session),now+180*86400))
 return session
def meta(row):return {"id":row["id"],"time":row["created"],"prompt":row["prompt"],"model":row["model"],"seed":row["seed"],"mime":row["mime"],"name":row["name"],"bytes":row["bytes"],"url":"/api/jana/gallery/"+row["id"]}
def store_photo(raw,mime,prompt,model,seed,name):
 if mime not in MIMES or len(raw)>12000000 or len(raw)<16:raise ValueError("Invalid image")
 if mime=="image/png" and not raw.startswith(b"\x89PNG\r\n\x1a\n"):raise ValueError("Invalid PNG")
 if mime=="image/jpeg" and not raw.startswith(b"\xff\xd8"):raise ValueError("Invalid JPEG")
 if mime=="image/webp" and not (raw[:4]==b"RIFF" and raw[8:12]==b"WEBP"):raise ValueError("Invalid WebP")
 id=secrets.token_hex(16);path=FILES/(id+"."+MIMES[mime]);tmp=path.with_suffix(".tmp");tmp.write_bytes(raw);os.replace(tmp,path)
 with conn() as c:
  c.execute("INSERT INTO photos VALUES(?,?,?,?,?,?,?,?)",(id,int(time.time()),prompt[:2500],model[:120],str(seed or ""),mime,name[:180],len(raw)))
  return meta(c.execute("SELECT * FROM photos WHERE id=?",(id,)).fetchone())
def update_job(id,**kw):
 kw["updated"]=int(time.time())
 with conn() as c:c.execute("UPDATE jobs SET "+",".join(k+"=?" for k in kw)+" WHERE id=?",(*kw.values(),id))
def public_job(row):
 x={"id":row["id"],"job":row["id"],"state":row["status"],"progress":row["progress"],"prompt":row["prompt"],"created":row["created"],"error":row["error"]}
 if row["output"]:
  with conn() as c:
   p=c.execute("SELECT * FROM photos WHERE id=?",(row["output"],)).fetchone()
   if p:x["photo"]=meta(p)
 return x
def queue_loop():
 while True:
  try:
   QUEUE_WAKE.clear()
   with conn() as c:job=c.execute("SELECT * FROM jobs WHERE status IN ('queued','working') ORDER BY CASE status WHEN 'working' THEN 0 ELSE 1 END,created,id LIMIT 1").fetchone()
   if not job:QUEUE_WAKE.wait(5);continue
   id=job["id"]
   if int(time.time())-job["created"]>3600:update_job(id,status="failed",error="انتهت مهلة المهمة. أعد إرسال الوصف.");continue
   if job["status"]=="queued":
    payload=json.loads(job["payload"])
    if not payload.get("_prepared"):
     payload["prompt"]=translate(payload["prompt"]);payload["_prepared"]=True
     update_job(id,payload=json.dumps(payload,ensure_ascii=False))
    payload.pop("_prepared",None)
    code,d=request(IMAGE,"/jobs",payload,timeout=13)
    if code==202 and re.fullmatch(r"[a-f0-9]{32}",str(d.get("job",""))):update_job(id,status="working",backend_job=d["job"],progress=0)
    elif code in (409,503,502):time.sleep(3)
    else:update_job(id,status="failed",error=str(d.get("error","تعذر بدء التصميم"))[:200])
   else:
    code,d=request(IMAGE,"/jobs/"+job["backend_job"],timeout=8)
    if code==200 and d.get("state")=="complete":
     raw=base64.b64decode(d["image"],validate=True)
     photo=store_photo(raw,"image/png",job["prompt"],str(d.get("model","محلي")),d.get("seed"),"صورة جنى")
     update_job(id,status="complete",progress=100,output=photo["id"],error="")
    elif code==200 and d.get("state")=="failed":update_job(id,status="failed",error=str(d.get("error","تعذر التوليد"))[:200])
    elif code==200:update_job(id,progress=max(0,min(99,int(d.get("progress",0)))))
    elif code==404:update_job(id,status="failed",error="لم تعد المهمة متاحة في المحرك.")
    time.sleep(0.5)
  except Exception as e:
   print("JANA_QUEUE_ERROR",type(e).__name__,flush=True);time.sleep(3)
class Handler(BaseHTTPRequestHandler):
 def send_bytes(self,code,raw,content_type="application/json; charset=utf-8",cookie=None):
  self.send_response(code);self.send_header("Content-Type",content_type);self.send_header("Content-Length",str(len(raw)));self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff")
  if cookie:self.send_header("Set-Cookie",cookie)
  self.end_headers()
  try:self.wfile.write(raw)
  except (BrokenPipeError,ConnectionResetError):pass
 def send_json(self,code,d,cookie=None):self.send_bytes(code,json.dumps(d,ensure_ascii=False).encode(),cookie=cookie)
 def require_owner(self):
  if auth(self.headers):return True
  self.send_json(401,{"error":"فعّل جهازك مرة واحدة من رابط جنى."});return False
 def body(self,limit):
  n=int(self.headers.get("Content-Length","0"))
  if n<1 or n>limit:raise ValueError("حجم الطلب غير صالح")
  return json.loads(self.rfile.read(n))
 def do_GET(self):
  p=urlparse(self.path).path
  if p in ("/photo-studio.js","/photo-studio.css"):
   f=STATIC/p[1:];return self.send_bytes(200,f.read_bytes(),"application/javascript; charset=utf-8" if p.endswith(".js") else "text/css; charset=utf-8")
  if p=="/api/jana/status":
   code,d=request(IMAGE,"/status",timeout=5)
   return self.send_json(200,{"available":code==200 and bool(d.get("available")),"activated":auth(self.headers),"installed_models":d.get("installed_models",[]),"backend":d.get("backend","unavailable"),"max_size":d.get("max_size",768)})
  if not self.require_owner():return
  if p=="/api/jana/gallery":
   with conn() as c:rows=c.execute("SELECT * FROM photos ORDER BY created DESC,id DESC LIMIT 300").fetchall()
   return self.send_json(200,{"photos":[meta(x) for x in rows]})
  if p=="/api/jana/jobs":
   with conn() as c:rows=c.execute("SELECT * FROM jobs ORDER BY created DESC,id DESC LIMIT 100").fetchall()
   return self.send_json(200,{"jobs":[public_job(x) for x in rows]})
  if re.fullmatch(r"/api/jana/jobs/[a-f0-9]{32}",p):
   with conn() as c:row=c.execute("SELECT * FROM jobs WHERE id=?",(p.rsplit("/",1)[-1],)).fetchone()
   return self.send_json(200,public_job(row)) if row else self.send_json(404,{"error":"المهمة غير موجودة"})
  if re.fullmatch(r"/api/jana/gallery/[a-f0-9]{32}",p):
   with conn() as c:row=c.execute("SELECT * FROM photos WHERE id=?",(p.rsplit("/",1)[-1],)).fetchone()
   if not row:return self.send_json(404,{"error":"الصورة غير موجودة"})
   f=FILES/(row["id"]+"."+MIMES[row["mime"]]);return self.send_bytes(200,f.read_bytes(),row["mime"]) if f.is_file() else self.send_json(404,{"error":"الملف غير موجود"})
  return self.send_json(404,{"error":"غير موجود"})
 def do_POST(self):
  p=urlparse(self.path).path
  if self.headers.get("Origin","") not in ORIGINS:return self.send_json(403,{"error":"المصدر غير مصرح"})
  try:
   if p=="/api/jana/activate":
    token=str(self.body(2048).get("token",""));session=activate(token)
    if not session:return self.send_json(403,{"error":"رابط التفعيل غير صالح أو استُخدم سابقًا"})
    return self.send_json(200,{"activated":True},COOKIE+"="+session+"; Path=/api/jana; Secure; HttpOnly; SameSite=Strict; Max-Age=15552000")
   if not self.require_owner():return
   if p=="/api/jana/jobs":
    d=self.body(24000);prompt=str(d.get("prompt","")).strip()[:2000]
    if not prompt:raise ValueError("اكتب وصف الصورة")
    width,height=int(d.get("width",512)),int(d.get("height",512));steps=int(d.get("steps",9 if d.get("model")=="Alibaba Z-Image-Turbo" else 8));cfg=float(d.get("cfg",7))
    if any(v<256 or v>768 or v%64 for v in (width,height)) or not 4<=steps<=20 or not 1<=cfg<=12:raise ValueError("إعدادات الصورة غير صالحة")
    count=max(1,min(4,int(d.get("count",1))))
    payload={"prompt":prompt,"model":str(d.get("model","auto"))[:120],"style":str(d.get("style","realistic"))[:30],"negative":str(d.get("negative",""))[:500],"width":width,"height":height,"steps":steps,"cfg":cfg,"seed":d.get("seed")}
    if payload["model"]=="Alibaba Z-Image-Turbo" and steps==12:payload["steps"]=9
    ids=[];now=int(time.time())
    with conn() as c:
     if c.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('queued','working')").fetchone()[0]+count>30:return self.send_json(429,{"error":"قائمة التصميم ممتلئة مؤقتًا"})
     for _ in range(count):
      id=secrets.token_hex(16);ids.append(id);c.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?)",(id,now,prompt,json.dumps(payload,ensure_ascii=False),"queued",0,"","","",now))
    QUEUE_WAKE.set()
    return self.send_json(202,{"jobs":ids})
   if p=="/api/jana/upload":
    d=self.body(16500000);raw=base64.b64decode(d["image"],validate=True)
    photo=store_photo(raw,str(d.get("mime","")),str(d.get("prompt","")),"صورة مضافة","",str(d.get("name","صورة")))
    return self.send_json(201,{"photo":photo})
   if re.fullmatch(r"/api/jana/gallery/[a-f0-9]{32}/delete",p):
    self.body(1024);id=p.split("/")[-2]
    with conn() as c:
     row=c.execute("SELECT * FROM photos WHERE id=?",(id,)).fetchone()
     if row:c.execute("DELETE FROM photos WHERE id=?",(id,));(FILES/(id+"."+MIMES[row["mime"]])).unlink(missing_ok=True)
    return self.send_json(200,{"deleted":bool(row)})
   return self.send_json(404,{"error":"غير موجود"})
  except (ValueError,KeyError,TypeError,OverflowError) as e:return self.send_json(400,{"error":str(e)[:180]})
  except Exception as e:print("JANA_API_ERROR",type(e).__name__,flush=True);return self.send_json(500,{"error":"تعذر تنفيذ العملية"})
 def log_message(self,*args):pass
if __name__=="__main__":
 conn().close();threading.Thread(target=queue_loop,daemon=True).start();ThreadingHTTPServer(("127.0.0.1",8194),Handler).serve_forever()
