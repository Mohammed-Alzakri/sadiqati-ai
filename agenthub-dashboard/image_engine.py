"""Loopback-only private image service. Model weights persist; prompts and outputs do not."""
import os,sys,json,io,time,uuid,threading,base64,random,gc
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlparse
ROOT=Path(os.getenv("JANA_MODELS","/models"))
REGISTRY={
 "Realistic Vision V1.4":("realistic-vision-v14","sd15","realistic"),
 "Pony Diffusion V6 XL":("pony-v6-xl","sdxl","illustration"),
 "Naiad V3":("naiad-v3","sd15","realistic"),
 "Dreamlike Photoreal 2.0":("dreamlike-photoreal-2","sd15","realistic"),
 "Hentai Diffusion V2":("hentai-diffusion-v2","sd15","illustration"),
 "Deliberate V2":("deliberate-v2","sd15","general")
}
def prepare():
 from huggingface_hub import snapshot_download,hf_hub_download
 root=ROOT/"realistic-vision-v14";root.mkdir(parents=True,exist_ok=True)
 # A verified author repository and safetensors only; no pickle checkpoints.
 hf_hub_download("SG161222/Realistic_Vision_V1.4","Realistic_Vision_V1.4-pruned-fp16.safetensors",local_dir=root)
 snapshot_download("stable-diffusion-v1-5/stable-diffusion-v1-5",local_dir=ROOT/"sd15-config",allow_patterns=["model_index.json","*/config.json","*/scheduler_config.json","*/preprocessor_config.json","tokenizer/*","safety_checker/model.safetensors"])
 # Marker is created only after both downloads complete.
 (root/"ready.json").write_text(json.dumps({"checkpoint":"Realistic_Vision_V1.4-pruned-fp16.safetensors","config":"sd15-config"}))
def models():
 found={}
 for name,(folder,family,style) in REGISTRY.items():
  p=ROOT/folder/"ready.json"
  try:
   config=json.loads(p.read_text())
   checkpoint=(ROOT/folder/config["checkpoint"]).resolve();cfg=(ROOT/config["config"]).resolve()
   if ROOT.resolve() not in checkpoint.parents or ROOT.resolve() not in cfg.parents:continue
   if checkpoint.is_file() and checkpoint.suffix==".safetensors" and (cfg/"model_index.json").is_file():found[name]=(checkpoint,cfg,family,style)
  except (OSError,ValueError,KeyError,TypeError):pass
 return found
def choose_model(requested,style,available):
 if requested!="auto":
  if requested not in available:raise ValueError("Requested model is not installed")
  return requested
 return next((n for n,v in available.items() if v[3]==style),next(iter(available),None))
JOBS={};LOCK=threading.Lock();PIPE=None;PIPE_NAME=None
def cleanup():
 for k,v in list(JOBS.items()):
  if time.time()-v["time"]>1200 and v["state"]!="working":JOBS.pop(k,None)
def run(jobid,data):
 global PIPE,PIPE_NAME
 try:
  import torch
  from diffusers import StableDiffusionPipeline,StableDiffusionXLPipeline
  torch.set_num_threads(2)
  available=models();name=choose_model(data.get("model","auto"),data.get("style","realistic"),available)
  if not name:raise ValueError("No model installed")
  checkpoint,cfg,family,style=available[name]
  if PIPE_NAME!=name:
   PIPE=None;PIPE_NAME=None;gc.collect()
   if family=="sdxl":raise ValueError("SDXL requires a separately validated GPU-capable backend")
   # No network downloads at generation time; retain the pipeline safety checker.
   from diffusers.pipelines.stable_diffusion.safety_checker import StableDiffusionSafetyChecker
   checker=StableDiffusionSafetyChecker.from_pretrained(str(cfg/"safety_checker"),use_safetensors=True,local_files_only=True)
   PIPE=StableDiffusionPipeline.from_single_file(str(checkpoint),config=str(cfg),torch_dtype=torch.float32,local_files_only=True,safety_checker=checker)
   PIPE.set_progress_bar_config(disable=True);PIPE.enable_attention_slicing();PIPE_NAME=name
  w,h=data["width"],data["height"];seed=data.get("seed")
  if not isinstance(seed,int) or not 0<=seed<2**32:seed=random.randrange(2**32)
  rng=torch.Generator(device="cpu").manual_seed(seed)
  def progress(pipe,step,timestep,kwargs):
   with LOCK:JOBS[jobid]["progress"]=min(95,int((step+1)/data["steps"]*90))
   return kwargs
  with torch.inference_mode():
   out=PIPE(prompt=data["prompt"],negative_prompt=data.get("negative",""),width=w,height=h,num_inference_steps=data["steps"],guidance_scale=data["cfg"],generator=rng,callback_on_step_end=progress)
  if out.nsfw_content_detected and any(out.nsfw_content_detected):raise ValueError("Image not returned by the model safety checker")
  buf=io.BytesIO();out.images[0].save(buf,format="PNG")
  with LOCK:JOBS[jobid].update(state="complete",progress=100,image=base64.b64encode(buf.getvalue()).decode(),model=name,seed=seed,time=time.time())
 except Exception as e:
  # Never include user prompt or generated image in error logs.
  with LOCK:JOBS[jobid].update(state="failed",error=type(e).__name__,time=time.time())
class Handler(BaseHTTPRequestHandler):
 def respond(self,status,data):
  raw=json.dumps(data,ensure_ascii=False).encode();self.send_response(status);self.send_header("Content-Type","application/json");self.send_header("Cache-Control","no-store");self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
 def do_GET(self):
  path=urlparse(self.path).path
  if path=="/status":return self.respond(200,{"available":bool(models()),"installed_models":list(models()),"backend":"local-diffusers-cpu","max_size":768,"max_steps":20})
  if path.startswith("/jobs/"):
   job=path.split("/")[-1]
   with LOCK:
    cleanup();v=JOBS.get(job)
    if not v:return self.respond(404,{"error":"Job not found"})
    out=dict(v)
    if out["state"]=="complete":JOBS.pop(job,None)
   return self.respond(200,out)
  return self.respond(404,{"error":"not found"})
 def do_POST(self):
  if self.path!="/jobs":return self.respond(404,{"error":"not found"})
  try:
   n=int(self.headers.get("Content-Length","0"))
   if not 0<n<=24000:raise ValueError()
   d=json.loads(self.rfile.read(n));prompt=str(d["prompt"]).strip()[:1600]
   if not prompt:raise ValueError()
   d={"prompt":prompt,"negative":str(d.get("negative",""))[:1000],"model":str(d.get("model","auto")),"style":str(d.get("style","realistic")),"width":int(d.get("width",512)),"height":int(d.get("height",512)),"steps":int(d.get("steps",12)),"cfg":float(d.get("cfg",7)),"seed":d.get("seed")}
   if any(x<256 or x>768 or x%64 for x in (d["width"],d["height"])) or not 4<=d["steps"]<=20 or not 1<=d["cfg"]<=12:raise ValueError()
   if not choose_model(d["model"],d["style"],models()):return self.respond(503,{"error":"No model installed"})
  except (ValueError,KeyError,TypeError):return self.respond(400,{"error":"Invalid request or model not installed"})
  with LOCK:
   cleanup()
   if any(x["state"]=="working" for x in JOBS.values()):return self.respond(409,{"error":"Image engine busy"})
   job=uuid.uuid4().hex;JOBS[job]={"state":"working","progress":0,"time":time.time()}
  threading.Thread(target=run,args=(job,d),daemon=True).start();return self.respond(202,{"job":job})
 def log_message(self,*args):pass
if __name__=="__main__":
 if "--prepare" in sys.argv:prepare()
 else:
  os.environ["HF_HUB_OFFLINE"]="1";os.environ["TRANSFORMERS_OFFLINE"]="1"
  ThreadingHTTPServer(("127.0.0.1",8190),Handler).serve_forever()
