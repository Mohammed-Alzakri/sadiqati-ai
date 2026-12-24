import json, os, re, time, urllib.request, urllib.parse, urllib.error, html, socket, ipaddress, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from collections import deque, defaultdict
from urllib.parse import urlparse

MODEL=os.getenv("MODEL","qwen2.5:7b")
OLLAMA=os.getenv("OLLAMA_URL","http://127.0.0.1:11434")
HUB=os.getenv("HUB_URL","http://127.0.0.1:8001")
TEAM=[
 ("ليان","المديرة العامة","تنظيم الفريق، فهم الأوامر، تخطيط التنفيذ، متابعة النتائج"),
 ("سارة","مديرة المواقع","WordPress، HTML وCSS، صيانة المواقع، تجربة المستخدم"),
 ("نور","خبيرة SEO","الفهرسة، Search Console، الكلمات المفتاحية، البيانات المنظمة"),
 ("جنى","المصممة","الصور، الهوية البصرية، واجهات UI/UX، البوسترات"),
 ("ريم","منتجة الفيديو","الفيديو، المونتاج، السيناريو، المؤثرات"),
 ("لمى","مساعدة الصوت","الإملاء الصوتي، تحويل النص لصوت، الإنتاج الصوتي"),
 ("تالا","مديرة التواصل","منصات التواصل الاجتماعي، المحتوى، جدولة المنشورات"),
 ("رغد","مديرة الإعلانات","الإعلانات، الاستهداف، قياس الأداء، التحويلات"),
 ("هيا","وكيلة المتصفح","البحث والتصفح والتحقق من الصفحات"),
 ("دانا","مهندسة التكامل","GitHub، APIs، MCP، الموصلات والخدمات"),
 ("ميس","السكرتيرة","الرسائل، المواعيد، تنظيم العمل"),
 ("رنا","مدققة الجودة","الاختبارات، اكتشاف الأخطاء، مراجعة النتائج"),
 ("شهد","مديرة الأتمتة","الجدولة، سير العمل، المهام المتكررة"),
 ("نوف","مديرة الملفات","المستندات، الملفات، التقارير والأرشفة")
]
BY_NAME={a[0]:a for a in TEAM}
KEYS={
 "سارة":["wordpress","ووردبريس","موقع","المواقع","الرئيسية","القالب","التصميم البرمجي","صفحة"],
 "نور":["سيو","seo","أرشفة","ارشف","فهرسة","جوجل","google search","search console","كلمات مفتاحية","ميتا"],
 "جنى":["صورة","صور","شعار","لوجو","بوستر","هوية","رسم","صمم","تصميم صورة"],
 "ريم":["فيديو","مونتاج","ريل","مقطع","فلم"],
 "لمى":["صوت","صوتي","دبلجة","تفريغ","نطق"],
 "تالا":["سوشيال","انستجرام","تيك توك","فيسبوك","منشور","نشر","هاشتاج"],
 "رغد":["إعلان","إعلانات","حملة","ميزانية إعلانية","google ads"],
 "هيا":["متصفح","ابحث","تصفح","صفحات الويب"],
 "دانا":["github","جيت هب","مستودع","api","موصل","ربط","mcp"],
 "ميس":["موعد","بريد","إيميل","رسالة للعميل","سكرتير"],
 "رنا":["اختبر","تدقيق","راجع","أخطاء","خطأ"],
 "شهد":["جدول","أتمتة","مجدول","تلقائي"],
 "نوف":["ملف","مجلد","مستند","تقرير","pdf"]
}
LOCK=threading.Semaphore(2)
ACTIVITY=defaultdict(deque)
def speak(prompt, history=None, max_tokens=210):
 messages=[{"role":"system","content":prompt}]
 for item in (history or [])[-8:]:
  if isinstance(item,dict) and item.get("role") in ("user","assistant"):
   messages.append({"role":item["role"],"content":str(item.get("content",""))[:1300]})
 payload={"model":MODEL,"stream":False,"messages":messages,"options":{"num_predict":max_tokens,"temperature":0.65}}
 raw=json.dumps(payload,ensure_ascii=False).encode("utf-8")
 req=urllib.request.Request(OLLAMA+"/api/chat",raw,{"Content-Type":"application/json"})
 with LOCK:
  with urllib.request.urlopen(req,timeout=165) as resp: ans=json.loads(resp.read(120000))
 reply=str(ans.get("message",{}).get("content","")).strip()
 return reply or "لم أتمكن من تكوين رد واضح."
def normalize(s):return re.sub(r"[إأآٱ]","ا",s.lower())
def choose(message):
 t=normalize(message)
 hits=[]
 for name in BY_NAME:
  n=normalize(name)
  if re.search(r"(?<!\w)(?:يا\s*|@)?"+re.escape(n)+r"(?!\w)",t):
   hits.append(name)
 if "ليان" in hits and len(hits)>1:hits.remove("ليان")
 if hits:return hits[:3]
 if any(w in t for w in ["كل الفريق","جميع المساعدات","كلكم","كلكن","عرفوني","تعرفن","اجتماع كامل"]):return [x[0] for x in TEAM[1:]]
 for name, keys in KEYS.items():
  if any(normalize(w) in t for w in keys):return [name]
 return []
def is_site_check(message):
 return bool(re.search(r"https?://[^\s]+",message) and any(x in normalize(message) for x in ["افحص","فحص","seo","سيو","ارشف","موقع","رابط"]))
def get_safe_url(message):
 m=re.search(r"https?://[^\s<>'\"]+",message)
 if not m:return None
 u=m.group(0).rstrip(".,؛،)")
 p=urlparse(u)
 if p.scheme not in ("http","https") or not p.hostname or p.username or p.password:return None
 h=p.hostname.lower()
 if h in ("localhost",) or h.endswith((".local",".internal")):return None
 try:
  for rec in socket.getaddrinfo(h,p.port or (443 if p.scheme=="https" else 80)):
   ip=ipaddress.ip_address(rec[4][0])
   if not ip.is_global:return None
 except: return None
 return u
def quick_site_check(url):
 # A lightweight public-URL check; not an authenticated WordPress action.
 checks={}
 for label,u in [("الصفحة",url),("robots.txt",urllib.parse.urljoin(url,"/robots.txt")),("sitemap.xml",urllib.parse.urljoin(url,"/sitemap.xml"))]:
  try:
   req=urllib.request.Request(u,headers={"User-Agent":"AgentHub-Website-Checker/1.0"})
   with urllib.request.urlopen(req,timeout=12) as resp:
    data=resp.read(80000).decode("utf-8",errors="replace")
    entry={"status":resp.status,"url":resp.url}
    if label=="الصفحة":
     m=re.search(r"<title[^>]*>(.*?)</title>",data,re.I|re.S)
     if m:entry["title"]=html.unescape(re.sub(r"\s+"," ",m.group(1))).strip()[:140]
     m=re.search(r'<meta\s+[^>]*name=["\']description["\'][^>]*content=["\']([^"\']*)',data,re.I)
     if m:entry["description"]=m.group(1)[:200]
     entry["has_canonical"]=bool(re.search(r'rel=["\']canonical["\']',data,re.I))
     entry["has_noindex"]=bool(re.search(r'noindex',data,re.I))
    checks[label]=entry
  except urllib.error.HTTPError as e: checks[label]={"status":e.code}
  except Exception as e: checks[label]={"error":type(e).__name__}
 return checks
def server_status():
 out={}
 for name,url in [("مدير الوكلاء",HUB+"/health"),("النموذج المحلي",OLLAMA+"/api/tags")]:
  try:
   with urllib.request.urlopen(url,timeout=7) as r:
    data=json.loads(r.read(30000))
    out[name]={"status":r.status,"ok":r.status==200}
    if name=="مدير الوكلاء":
     for key in ("version","mode","planner"):
      if key in data:out[name][key]=data[key]
    else:out[name]["models"]=[x.get("name") for x in data.get("models",[])][:8]
  except Exception as e:out[name]={"ok":False,"error":type(e).__name__}
 return out
def public_github_repo(message):
 m=re.search(r"https?://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)",message)
 if not m:return None
 owner,repo=m.groups()
 repo=repo.removesuffix(".git")
 url="https://api.github.com/repos/"+owner+"/"+repo
 req=urllib.request.Request(url,headers={"Accept":"application/vnd.github+json","User-Agent":"2027m-AgentHub"})
 try:
  with urllib.request.urlopen(req,timeout=15) as r:
   d=json.loads(r.read(150000))
   return {"repo":d.get("full_name"),"url":d.get("html_url"),"description":d.get("description"),"language":d.get("language"),"branch":d.get("default_branch"),"archived":d.get("archived"),"updated_at":d.get("updated_at"),"stars":d.get("stargazers_count")}
 except urllib.error.HTTPError as e:return {"repo":owner+"/"+repo,"http_status":e.code,"error":"تعذر قراءة مستودع عام"}
 except Exception as e:return {"repo":owner+"/"+repo,"error":type(e).__name__}

def answer(message,history=None):
 t=message.strip()[:2500]
 if not t:return []
 targets=choose(t)
 result=[]
 if "ليان" in targets and len(targets)==1:targets=[]
 if any(k in normalize(t) for k in ["افحص الخادم","فحص الخادم","افحص السيرفر","فحص السيرفر","افحص vps","حاله الخادم","حالة الخادم"]):
  data=server_status()
  result.append({"agent":"شهد","role":"مديرة الأتمتة","kind":"tool","text":"نتيجة فحص حالة الخدمات الفعلي:\\n"+json.dumps(data,ensure_ascii=False,indent=2)})
  result.append({"agent":"ليان","role":"المديرة العامة","kind":"summary","text":"تم فحص واجهات حالة الخدمات على الخادم. النتائج أعلاه توضح الخدمات المستجيبة؛ وهذا لا يثبت سلامة كل مهمة أو موصل."})
  return result
 if "github.com/" in t.lower() and any(k in normalize(t) for k in ["افحص","حلل","راجع","مستودع","github","جيت هب"]):
  data=public_github_repo(t)
  if data:
   result.append({"agent":"دانا","role":"مهندسة التكامل","kind":"tool","text":"بيانات المستودع العام من GitHub API:\\n"+json.dumps(data,ensure_ascii=False,indent=2)})
   result.append({"agent":"ليان","role":"المديرة العامة","kind":"summary","text":"هذه بيانات موثقة من GitHub حول المستودع. لم أقم بتثبيت أدواته أو تعديل المشروع."})
   return result
 if is_site_check(t):
  u=get_safe_url(t)
  if u:
   checks=quick_site_check(u)
   result.append({"agent":"سارة","role":"مديرة المواقع","kind":"tool","text":"نتيجة فحص HTTP الفعلي للرابط "+u+":\n"+json.dumps(checks,ensure_ascii=False,indent=2)})
   brief=speak("أنت ليان المديرة العامة. اشرح موجزًا نتيجة فحص HTTP للموقع بنبرة دقيقة. لا تدعي صلاحيات WordPress أو Google Search Console أو تغيير الموقع. لا تخترع تحسينات منفذة.\nالبيانات: "+json.dumps(checks,ensure_ascii=False),[{"role":"user","content":t}],180)
   result.append({"agent":"ليان","role":"المديرة العامة","kind":"reply","text":brief})
   return result
  result.append({"agent":"ليان","role":"المديرة العامة","kind":"reply","text":"لم أتمكن من تأكيد أن الرابط يشير إلى موقع عام صالح للفحص. أرسل عنوان HTTPS عامًا."})
  return result
 if not targets:
  sys="أنت ليان، المديرة العامة لفريق 2027m Agent Hub، والواجهة هي محادثة واحدة مع المستخدم. أجيبي بالعربية بشكل طبيعي ومباشر مثل ChatGPT، من دون طلب الاختيار بين أمر ودردشة. لديك فريق متخصص ويمكنك استدعاؤه عند الحاجة، لكن لا تدعي أن أدوات خارجية نفذت مهمة إلا إذا ظهر لك ناتج أداة حقيقي. قدراتك الحالية: محادثة عبر النموذج المحلي وفحص HTTP عام للمواقع وفحص حالة خدمات الخادم وقراءة معلومات مستودعات GitHub العامة. أدوات التعديل المباشر في WordPress أو GitHub ليست موصولة بهذه الواجهة. يمكنك وضع خطط تقنية وتفسير الأخطاء. عند التحية ردي طبيعيًا."
  result.append({"agent":"ليان","role":"المديرة العامة","kind":"reply","text":speak(sys,(history or [])+[{"role":"user","content":t}],260)})
  return result
 # Always introduce delegated discussion, with the manager remaining the default interlocutor.
 if len(targets)>5:
  result.append({"agent":"ليان","role":"المديرة العامة","kind":"handoff","text":"استدعيت الفريق للتعريف بأنفسهن، وستظهر المشاركات تباعًا."})
 else:
  result.append({"agent":"ليان","role":"المديرة العامة","kind":"handoff","text":"سأطلب رأي "+ " و".join(targets)+" في هذا الموضوع."})
 for name in targets:
  a=BY_NAME[name]
  prompt=f"أنت {a[0]}، {a[1]} في فريق عمل تديره ليان. مهاراتك: {a[2]}. يطلب المستخدم: {t}\nأجيبي بصيغة الشخصية وبالعربية بصورة موجزة ومفيدة، ولا تدعي تنفيذ أعمال خارجية لم تنفذها. في الاجتماعات تحدثي بصيغة طبيعية."
  response=speak(prompt,[{"role":"user","content":t}],180 if len(targets)<6 else 65)
  result.append({"agent":name,"role":a[1],"kind":"delegate","text":response})
 if len(targets)<=2 and not any(k in normalize(t) for k in ["عرفيني","عرفنا","عرفن","تعريف","من انت","مين انت","تخصصك"]):
  summary_prompt=("أنت ليان المديرة العامة، ولست "+targets[-1]+". علّقي على إجابة زميلتك باسم ليان فقط. ابدئي بجملة 'خلاصة الفريق:'، وقدّمي خطوة عملية واحدة أو ملاحظة موجزة مرتبطة بسؤال المستخدم. لا تتكلمي بلسان الزميلة ولا تقولي إنك نفذت إجراء خارجيًا. رد الزميلة: "+result[-1]["text"])
  conclusion=speak(summary_prompt,[{"role":"user","content":t}],90)
  if re.search(r"(?:أنا|اسمي)\s*"+re.escape(targets[-1]),conclusion):
   conclusion="خلاصة الفريق: استمعت إلى مداخلة "+targets[-1]+" وسأتابع تنسيق الخطوة التالية بناءً على طلبك."
  result.append({"agent":"ليان","role":"المديرة العامة","kind":"summary","text":conclusion})
 return result
class Handler(BaseHTTPRequestHandler):
 def send_json(self,status,obj):
  raw=json.dumps(obj,ensure_ascii=False).encode("utf-8")
  self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8");self.send_header("Cache-Control","no-store");self.send_header("Content-Length",str(len(raw)));self.send_header("X-Content-Type-Options","nosniff");self.end_headers();self.wfile.write(raw)
 def do_GET(self):
  p=urlparse(self.path).path
  if p=="/api/health":
   try:
    with urllib.request.urlopen(OLLAMA+"/api/tags",timeout=5) as r: good=(r.status==200)
   except:good=False
   return self.send_json(200 if good else 503,{"ok":good,"model":MODEL,"mode":"director-first"})
  if p=="/api/image/status":
   return self.send_json(200,{"available":False,"encrypted_vault":True,"storage":"browser-indexeddb","installed_models":[],"message":"No verified private image generation service"})
  if p in ("/photo-studio.css","/photo-studio.js"):
   try:
    filename=p[1:]
    data=open("/app/"+filename,"rb").read()
    self.send_response(200)
    self.send_header("Content-Type","text/css; charset=utf-8" if filename.endswith(".css") else "application/javascript; charset=utf-8")
    self.send_header("Cache-Control","no-cache")
    self.send_header("X-Content-Type-Options","nosniff")
    self.send_header("Content-Length",str(len(data)))
    self.end_headers();self.wfile.write(data)
   except: self.send_error(404)
   return
  if p=="/api/team":
   return self.send_json(200,{"team":[{"name":a,"role":b,"skills":c} for a,b,c in TEAM]})
  if p in ("/","/index.html"):
   try:
    data=open("/app/index.html","rb").read()
    self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.send_header("Content-Length",str(len(data)));self.send_header("Cache-Control","no-store");self.end_headers();self.wfile.write(data)
   except: self.send_error(500)
   return
  self.send_error(404)
 def do_POST(self):
  p=urlparse(self.path).path
  if p not in ("/api/message","/api/chat"):return self.send_error(404)
  try:
   n=int(self.headers.get("Content-Length","0"))
   if n<1 or n>28000:return self.send_json(413,{"error":"رسالة غير صالحة"})
   d=json.loads(self.rfile.read(n))
   message=str(d.get("message",""))[:2500]
   history=d.get("history",[])
   if not isinstance(history,list):history=[]
   if p=="/api/chat":
    # Keep legacy API clients functioning.
    name=str(d.get("agent","ليان"))[:32]
    if name not in BY_NAME:name="ليان"
    a=BY_NAME[name]
    reply=speak(f"أنت {name} {a[1]}، مهاراتك {a[2]}. أجب بالعربية، ولا تدعي تنفيذًا غير مثبت.",[{"role":"user","content":message}],180)
    return self.send_json(200,{"agent":name,"reply":reply})
   if not message.strip():return self.send_json(400,{"error":"أدخل رسالة"})
   messages=answer(message,history[-10:])
   return self.send_json(200,{"messages":messages,"model":MODEL})
  except Exception as e:
   print("API error:",type(e).__name__,str(e)[:200],flush=True)
   return self.send_json(502,{"error":"تعذر إكمال الرد من النموذج المحلي"})
 def log_message(self,*args):pass
ThreadingHTTPServer(("0.0.0.0",8091),Handler).serve_forever()
