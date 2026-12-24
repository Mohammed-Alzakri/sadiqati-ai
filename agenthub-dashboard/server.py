import json,urllib.request,urllib.error,os
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlparse
from functools import partial
MODEL=os.getenv("MODEL","qwen2.5:7b")
OLLAMA=os.getenv("OLLAMA_URL","http://127.0.0.1:11434")
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  p=urlparse(self.path).path
  if p=="/api/health":
   try:
    r=urllib.request.urlopen(OLLAMA+"/api/tags",timeout=5)
    payload={"ok":r.status==200,"model":MODEL}
    self.send_json(200,payload)
   except Exception as e: self.send_json(503,{"ok":False,"error":"inference unavailable"})
   return
  if p in ("/","/index.html"): p="/index.html"
  else: return self.send_error(404)
  try:
   raw=open("/app/index.html","rb").read()
   self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
  except: self.send_error(500)
 def send_json(self,status,payload):
  body=json.dumps(payload,ensure_ascii=False).encode()
  self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8");self.send_header("Cache-Control","no-store");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
 def do_POST(self):
  if urlparse(self.path).path!="/api/chat":return self.send_error(404)
  try:
   n=int(self.headers.get("Content-Length","0"))
   if n<1 or n>10000:return self.send_json(413,{"error":"invalid size"})
   d=json.loads(self.rfile.read(n))
   agent=str(d.get("agent","مساعدة"))[:64]; role=str(d.get("role","مساعدة"))[:100]; specialty=str(d.get("specialty","عام"))[:120]; message=str(d.get("message",""))[:2500]
   if not message.strip():return self.send_json(400,{"error":"message required"})
   system=f"أنت مساعدة افتراضية باسم {agent} ودورك {role} وتخصصك {specialty}. تحدثي بالعربية باختصار ووضوح. عند طلب التعريف، اذكري اسمك وتخصصك وقدمي ردًا قصيرًا. أنت شخصية ضمن فريق وكيلات، وليست لديك صلاحية تنفيذ مهام خارج الدردشة إلا إن توفرت أدوات فعلية. لا تدعي تنفيذ أي مهمة لم تنفذيها."
   payload=json.dumps({"model":MODEL,"stream":False,"messages":[{"role":"system","content":system},{"role":"user","content":message}],"options":{"num_predict":160}}).encode()
   req=urllib.request.Request(OLLAMA+"/api/chat",data=payload,headers={"Content-Type":"application/json"})
   with urllib.request.urlopen(req,timeout=135) as r: ans=json.loads(r.read())
   self.send_json(200,{"reply":ans.get("message",{}).get("content","").strip(),"agent":agent})
  except Exception as e:self.send_json(502,{"error":"تعذر الاتصال بالنموذج المحلي"})
 def log_message(self,*args):pass
ThreadingHTTPServer(("0.0.0.0",8091),Handler).serve_forever()
