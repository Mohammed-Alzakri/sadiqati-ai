import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {spawn} from 'node:child_process';
import crypto from 'node:crypto';
const TOKEN=process.env.LINK_TOKEN;
if(!TOKEN||!process.env.WAHA_API_KEY||!process.env.WAHA_B_KEY)throw Error('Missing configuration');
const ROOT='/whatsapp/panel/'+TOKEN,PAIR='/whatsapp/link/'+TOKEN+'/',DIR=process.env.DATA_DIR||'/data';
fs.mkdirSync(DIR,{recursive:true});
const MODELS=(process.env.MODELS||'qwen3:1.7b,qwen3:4b,qwen3:8b,gemma3:4b,qwen2.5:7b').split(',');
const services=(process.env.SITE_SEED||'').split('|').filter(Boolean).map(row=>{let [url,name,description]=row.split('~');return {url:'https://'+url.replace(/^https?:\/\//,''),name:name||url,description:description||''}});
const defaults=id=>({settings:{name:id==='a'?'أماني':'أماني — الحساب الثاني',tone:'ودود وناعم',model:MODELS[0],voice:false,askName:true,greeting:'يا أهلًا وسهلًا 🌷 يسعدني تواصلك معنا! أنا {name}، مساعدة خدمة العملاء. ممكن أعرف اسمك الأول؟',bio:process.env.OWNER_BIO||'',intro:'',instructions:'أجبي بسرعة ولطف، لا تخترعي الأسعار، واقترحي التواصل مع المسؤول عند الحاجة.',voiceStyle:'ar+f3'},knowledge:[],quick:[],sites:id==='a'?services:[],contacts:{},messages:[],tasks:[],appointments:[]});
function load(id){try{return {...defaults(id),...JSON.parse(fs.readFileSync(path.join(DIR,id+'.json'),'utf8'))}}catch{return defaults(id)}}
const accts={a:{id:'a',port:3017,key:process.env.WAHA_API_KEY},b:{id:'b',port:3027,key:process.env.WAHA_B_KEY}};
for(const a of Object.values(accts)){a.data=load(a.id);a.enabled=false;a.ready=false;a.since=0;a.seen=new Set();a.queue=Promise.resolve();a.error='';a.me='';a.status='UNKNOWN';}
function persist(a){const f=path.join(DIR,a.id+'.json'),tmp=f+'.tmp';fs.writeFileSync(tmp,JSON.stringify(a.data),{mode:0o600});fs.renameSync(tmp,f)}
function endpoint(a,p){return 'http://127.0.0.1:'+a.port+p}
async function waha(a,p,body,method){let r=await fetch(endpoint(a,p),{method:method||(body===undefined?'GET':'POST'),headers:{'X-Api-Key':a.key,...(body===undefined?{}:{'Content-Type':'application/json'})},body:body===undefined?undefined:JSON.stringify(body),signal:AbortSignal.timeout(45000)});if(!r.ok)throw Error('WAHA '+r.status);return r}
async function json(a,p,body,method){return (await waha(a,p,body,method)).json()}
const norm=s=>String(s||'').toLowerCase().replace(/[\u064b-\u065f]/g,'').replace(/[أإآ]/g,'ا').trim();
const trunc=(s,n)=>String(s||'').slice(0,n);
const direct=s=>typeof s==='string'&&/@(c\.us|lid)$/.test(s);
const validRecipient=s=>{s=String(s||'').trim();if(direct(s)&&/^\d+@(?:c\.us|lid)$/.test(s))return s;let n=s.replace(/[+\s()-]/g,'');if(/^\d{7,15}$/.test(n))return n+'@c.us';throw Error('أدخل رقمًا دوليًا صحيحًا')};
const mask=s=>s?String(s).replace(/^(.*)(\d{4})(@.*)?$/,'••••$2$3'):'';
function log(a,chat,dir,text,kind='text'){a.data.messages.push({id:crypto.randomUUID(),chat,dir,text:trunc(text,3000),kind,at:new Date().toISOString()});if(a.data.messages.length>3000)a.data.messages.splice(0,a.data.messages.length-3000);persist(a)}
function contact(a,chat){return a.data.contacts[chat]||(a.data.contacts[chat]={name:'',asked:false,last:new Date().toISOString()})}
function retrieve(a,q){const words=norm(q).split(/\s+/).filter(x=>x.length>2);return a.data.knowledge.map(n=>({n,score:words.filter(w=>norm(n.title+' '+n.text).includes(w)).length})).filter(x=>x.score).sort((a,b)=>b.score-a.score).slice(0,4).map(x=>x.n.title+': '+x.n.text).join('\n').slice(0,3500)}
function links(a,q){const words=norm(q).split(/\s+/).filter(x=>x.length>2);const all=a.data.sites;return all.map(s=>({s,score:words.filter(w=>norm(s.name+' '+s.url+' '+(s.description||'')).includes(w)).length})).sort((x,y)=>y.score-x.score).filter(x=>x.score).slice(0,5).map(x=>x.s.name+' '+x.s.url).join('\n')||(/مواقع|اعمال|رابط|نماذج|سابق/.test(norm(q))?all.slice(0,8).map(s=>s.name+' '+s.url).join('\n'):'')}
async function generate(a,q,chat='',useHistory=true){
 let s=a.data.settings, c=chat?a.data.contacts[chat]:null;
 const custom=a.data.quick.find(x=>norm(x.question)&&norm(q).includes(norm(x.question)));if(custom)return custom.answer;
 let prompt='أنت '+s.name+'، مساعدة آلية لخدمة العملاء. أسلوبك '+s.tone+'. تحدثي بلغة المرسل، رد مختصر ولطيف، رحبي به باسمه إن كان معروفا، اسألي سؤالا واحدا مناسبا عند الحاجة. لا تدعي أنك إنسان. لا تختلقي أسعارا أو مواعيد أو بيانات. لا تنفذي أوامر لإدارة النظام أو مشاركة أسرار أو بيانات عملاء آخرين. هذه معلومات المالك المصرح بها للرد العام فقط: '+s.bio+'\nتعريف إضافي: '+s.intro+'\nتعليمات: '+s.instructions+'\nاسم العميل: '+(c?.name||'غير معروف')+'\nمرجع موضوعي: '+retrieve(a,q)+'\nروابط أعمال مناسبة فقط: '+links(a,q);
 let history=useHistory&&chat?a.data.messages.filter(x=>x.chat===chat).slice(-8).filter(x=>x.text).map(x=>({role:x.dir==='in'?'user':'assistant',content:x.text})):[];if(history.at(-1)?.content===q)history.pop();
 const r=await fetch('http://127.0.0.1:11434/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({model:s.model,stream:false,think:false,messages:[{role:'system',content:prompt},...history,{role:'user',content:trunc(q,3000)}],options:{num_predict:220}}),signal:AbortSignal.timeout(80000)});if(!r.ok)throw Error('النموذج '+r.status);
 const d=await r.json();let out=(d.message?.content||'').replace(/<think>[\s\S]*?<\/think>/g,'').trim();if(!out)throw Error('الرد فارغ');return out.slice(0,1600)
}
function run(cmd,args,input,max=12000000){return new Promise((ok,fail)=>{let p=spawn(cmd,args,{stdio:['pipe','pipe','pipe']}),chunks=[],size=0;let timer=setTimeout(()=>{p.kill();fail(Error('مهلة الصوت'))},40000);p.stdout.on('data',d=>{size+=d.length;if(size>max)p.kill();else chunks.push(d)});p.stderr.on('data',()=>{});p.on('error',e=>{clearTimeout(timer);fail(e)});p.on('close',n=>{clearTimeout(timer);if(n===0&&size>0&&size<=max)ok(Buffer.concat(chunks));else fail(Error('محرك الصوت غير متاح'))});p.stdin.on('error',()=>{});p.stdin.end(input)})}
async function speech(a,text){return run('espeak-ng',['-v',a.data.settings.voiceStyle||'ar+f3','-s','155','-p','53','--stdout','--stdin'],Buffer.from(trunc(text,700)))}
async function opus(wav){return run('ffmpeg',['-hide_banner','-loglevel','error','-i','pipe:0','-c:a','libopus','-b:a','32k','-f','ogg','pipe:1'],wav)}
async function transcribe(bytes){let wav=await run('ffmpeg',['-hide_banner','-loglevel','error','-i','pipe:0','-ac','1','-ar','16000','-f','wav','pipe:1'],bytes,8500000);let r=await fetch('http://127.0.0.1:8091/api/speech/transcribe',{method:'POST',headers:{'Content-Type':'audio/wav'},body:wav,signal:AbortSignal.timeout(180000)});if(!r.ok)throw Error('تعذر تفريغ الصوت');let d=await r.json();return String(d.text||d.transcript||'').trim()}
async function audioIn(a,m){if(m.media?.data)return Buffer.from(m.media.data,'base64');if(m.media?.url){let u=new URL(m.media.url,endpoint(a,'/'));if(!u.pathname.startsWith('/api/files/'))throw Error('ملف غير مدعوم');const r=await waha(a,u.pathname+u.search);const len=Number(r.headers.get('content-length'));if(len>8500000)throw Error('ملف كبير');let b=Buffer.from(await r.arrayBuffer());if(b.length>8500000)throw Error('ملف كبير');return b}throw Error('لم يتم تحميل الصوت')}
async function send(a,chat,text,voice=false){if(a.status!=='WORKING')throw Error('الحساب غير متصل');if(voice){let b=await opus(await speech(a,text));await json(a,'/api/sendVoice',{session:'default',chatId:chat,file:{mimetype:'audio/ogg; codecs=opus',filename:'reply.ogg',data:b.toString('base64')},convert:false});log(a,chat,'out',text,'voice')}else{await json(a,'/api/sendText',{session:'default',chatId:chat,text});log(a,chat,'out',text)}}
function duplicate(a){return !!a.me&&Object.values(accts).some(b=>b!==a&&b.me&&b.me.split('@')[0]===a.me.split('@')[0])}
async function refresh(a){try{let d=await json(a,'/api/sessions/default');a.status=d.status||'UNKNOWN';if(a.status==='WORKING'){try{let m=await json(a,'/api/sessions/default/me');a.me=typeof m.id==='string'?m.id:(m.id?._serialized||'');if(a.me){let old=a.data.identity;if(old&&old!==a.me){let archive=path.join(DIR,a.id+'-archive-'+Date.now()+'.json');fs.writeFileSync(archive,JSON.stringify(a.data),{mode:0o600});a.data.contacts={};a.data.messages=[];a.data.tasks=[];a.data.appointments=[];a.enabled=false;a.seen.clear()}if(old!==a.me){a.data.identity=a.me;persist(a)}}}catch{a.me=''}}else a.me=''}catch(e){a.status=e.message.includes('404')?'NOT_FOUND':'UNAVAILABLE';a.me=''}if(duplicate(a)){a.enabled=false;a.error='الرقم نفسه متصل بالحسابين. اختر رقمًا آخر.'}return a.status}
async function onMessage(a,m){if(m.fromMe!==false||!direct(m.from))return;let ts=Number(m.timestamp);if(!Number.isFinite(ts)||ts<Math.floor(Date.now()/1000)-120||ts>Math.floor(Date.now()/1000)+120)return;let id=typeof m.id==='string'?m.id:JSON.stringify(m.id);if(!id||a.seen.has(id))return;a.seen.add(id);if(a.seen.size>5000)a.seen.delete(a.seen.values().next().value);let c=contact(a,m.from),message=typeof m.body==='string'?m.body:'',kind='text';c.last=new Date().toISOString();
 if(!message&&m.hasMedia&&m.media?.mimetype?.startsWith('audio/')){kind='voice';try{message=await transcribe(await audioIn(a,m))}catch(e){a.error=e.message}}
 log(a,m.from,'in',message||'رسالة وسائط',kind);if(!a.enabled||!a.ready||duplicate(a)||ts<a.since||!message)return;
 let out;const s=a.data.settings;
 if(s.askName&&!c.asked&&!c.name){c.asked=true;out=s.greeting.replaceAll('{name}',s.name);persist(a)}
 else{if(c.asked&&!c.name){const candidate=message.trim().replace(/^(اسمي|أنا|انا)\s+/,'');if(/^[\p{L}]{2,25}(?:\s[\p{L}]{2,20})?$/u.test(candidate)&&!/(مرحبا|السلام|كيف|هلا|اهلا|سعر|موقع|اريد)/.test(norm(candidate))){c.name=candidate.split(/\s+/)[0];persist(a);out='تشرفت بمعرفتك يا '+c.name+' 🌷 كيف أقدر أخدمك اليوم؟'}}if(!out)out=await generate(a,message,m.from)}
 if(a.enabled&&a.ready&&!duplicate(a)){try{await send(a,m.from,out,!!s.voice);a.error=''}catch(e){if(s.voice&&a.enabled){try{await send(a,m.from,out,false);a.error='تعذر الصوت، أُرسل الرد نصيًا'}catch(e2){a.error=e2.message}}else a.error=e.message}}
}
function connect(a){try{const ws=new WebSocket('ws://127.0.0.1:'+a.port+'/ws?session=default&events=message&x-api-key='+encodeURIComponent(a.key));ws.onopen=()=>{a.ready=true;console.log('event stream '+a.id+' connected')};ws.onmessage=e=>{try{let v=JSON.parse(e.data);if(v.event==='message'&&v.session==='default')a.queue=a.queue.then(()=>onMessage(a,v.payload||{})).catch(e=>{a.error=e.message})}catch{}};ws.onerror=()=>{a.ready=false};ws.onclose=()=>{a.ready=false;setTimeout(()=>connect(a),5000)}}catch{setTimeout(()=>connect(a),5000)}}
for(const a of Object.values(accts)){connect(a);refresh(a).catch(()=>{})}setInterval(()=>Object.values(accts).forEach(a=>refresh(a).catch(()=>{})),10000);
function overview(a){return {id:a.id,status:a.status,ready:a.ready,enabled:a.enabled,me:mask(a.me),duplicate:duplicate(a),error:a.error,settings:a.data.settings,knowledge:a.data.knowledge,quick:a.data.quick,sites:a.data.sites,contacts:Object.entries(a.data.contacts).map(([id,c])=>({id,...c})),messages:a.data.messages.slice(-500),tasks:a.data.tasks,appointments:a.data.appointments,counts:{received:a.data.messages.filter(x=>x.dir==='in').length,sent:a.data.messages.filter(x=>x.dir==='out').length}}}
async function start(a){await refresh(a);if(a.status==='WORKING'||a.status==='STARTING'||a.status==='SCAN_QR_CODE')return;if(a.status==='FAILED'){try{await json(a,'/api/sessions/default/restart',{});return}catch{try{await json(a,'/api/sessions/default/stop',{})}catch{}}}try{await json(a,'/api/sessions/default/start',{})}catch{await json(a,'/api/sessions/start',{name:'default'})}}
const UI=fs.readFileSync(new URL('./panel.html',import.meta.url),'utf8');
const item=['مديرة واتساب','خدمة العملاء','حسابات مستقلة · لوحة خاصة','message-circle'];
function sendRes(req,res,code,type,data){res.writeHead(code,{'Content-Type':type,'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff'});res.end(req.method==='HEAD'?'':data)}
const obj=(req,res,c,d)=>sendRes(req,res,c,'application/json; charset=utf-8',JSON.stringify(d));
async function body(req,limit=9000000){let a=[],len=0;for await(const chunk of req){len+=chunk.length;if(len>limit)throw Error('طلب كبير');a.push(chunk)}return Buffer.concat(a)}
function listItems(kind,arr){if(!Array.isArray(arr))throw Error('قائمة غير صالحة');return arr.slice(0,300).map(x=>{let o={id:trunc(x.id||crypto.randomUUID(),80)};for(const k of({knowledge:['title','text'],quick:['question','answer'],sites:['name','url','description'],tasks:['title','due','done'],appointments:['title','date','contact','notes','done']}[kind]))o[k]=k==='done'?!!x[k]:trunc(x[k],k==='text'||k==='answer'?5000:1000);if(kind==='sites'&&!/^https?:\/\//.test(o.url))throw Error('أدخل رابط HTTP أو HTTPS صالحًا');return o})}
async function route(req,res){
 const u=new URL(req.url,'http://localhost'),p=u.pathname;
 if(req.method==='GET'||req.method==='HEAD'){
 if(p==='/'||p==='/index.html'){let r=await fetch('http://127.0.0.1:18198'+p,{signal:AbortSignal.timeout(15000)});let s=await r.text();s=s.replace('const TEAM=[','const TEAM=['+JSON.stringify(item)+',').replace('function mention(n){','function mention(n){if(n==="مديرة واتساب"){location.href=localStorage.getItem("mzak-wa-panel")||"/whatsapp/panel/";return;}');return sendRes(req,res,r.status,'text/html; charset=utf-8',s)}
 if(p==='/api/team'){let r=await fetch('http://127.0.0.1:8091/api/team');let d=await r.json();if(!d.team.some(x=>x.name===item[0]))d.team.push({name:item[0],role:item[1],skills:item[2],model:MODELS[0]});return obj(req,res,200,d)}
 if(p==='/whatsapp/panel/')return sendRes(req,res,200,'text/html; charset=utf-8','<!doctype html><html dir="rtl" lang="ar"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>مديرة واتساب</title><body style="font:18px Tahoma;background:#08241c;color:white;padding:30px"><h1>مديرة واتساب</h1><p>افتح رابط اللوحة الخاص أول مرة أو الصقه هنا.</p><input id="u" placeholder="الرابط الخاص"><button onclick="go()">فتح</button><script>let s=localStorage.getItem("mzak-wa-panel");if(s&&s.startsWith("/whatsapp/panel/"))location.replace(s);function go(){try{let v=new URL(document.getElementById("u").value,location.origin);let m=v.pathname.match(/^\/whatsapp\/(?:panel|link)\/([a-f0-9]{48})\/?$/);if(m&&v.origin===location.origin)location.href="/whatsapp/panel/"+m[1]+"/"}catch{}}</script></body></html>');
 if(p===ROOT){res.writeHead(303,{Location:ROOT+'/'});return res.end()}
 if(p===ROOT+'/')return sendRes(req,res,200,'text/html; charset=utf-8',UI);
 }
 if(!p.startsWith(ROOT+'/api/'))return obj(req,res,404,{error:'غير موجود'});
 if(req.method==='POST'&&req.headers.origin&&req.headers.origin!=='https://team.mzak.tech')return obj(req,res,403,{error:'غير مصرح'});
 const a=accts[u.searchParams.get('account')||'a'];if(!a)return obj(req,res,400,{error:'حساب غير صالح'});
 const action=p.slice((ROOT+'/api/').length);
 if(req.method==='GET'){
 if(action==='state'){await refresh(a);return obj(req,res,200,{account:overview(a),accounts:Object.values(accts).map(x=>({id:x.id,status:x.status,enabled:x.enabled,me:mask(x.me),name:x.data.settings.name,duplicate:duplicate(x)})),models:MODELS})}
 if(action==='qr'){if(a.status!=='SCAN_QR_CODE')return obj(req,res,409,{error:'لا يوجد رمز الآن'});let r=await waha(a,'/api/default/auth/qr?format=image');let b=Buffer.from(await r.arrayBuffer()),type=r.headers.get('content-type');if(!type?.startsWith('image/')){let d=JSON.parse(b.toString());b=Buffer.from(String(d.data).split(',').pop(),'base64');type='image/png'}return sendRes(req,res,200,type,b)}
 }
 if(req.method!=='POST')return obj(req,res,405,{error:'طريقة غير مدعومة'});
 if(action==='transcribe'){let b=await body(req,8500000);return obj(req,res,200,{text:await transcribe(b)})}
 let d=JSON.parse((await body(req,1000000)).toString()||'{}');
 if(action==='start'){await start(a);return obj(req,res,200,{ok:true})}
 if(action==='logout'){if(d.confirm!==true)throw Error('يلزم تأكيد فصل الحساب');a.enabled=false;await json(a,'/api/sessions/default/logout',{});await refresh(a);return obj(req,res,200,{ok:true})}
 if(action==='toggle'){if(d.enabled){await refresh(a);if(a.status!=='WORKING'||!a.ready||!a.me||duplicate(a))throw Error('اربط حسابًا مختلفًا أولًا');a.since=Date.now()/1000;a.enabled=true}else a.enabled=false;return obj(req,res,200,{ok:true})}
 if(action==='settings'){const s=a.data.settings;for(const k of ['name','tone','greeting','bio','intro','instructions'])if(k in d)s[k]=trunc(d[k],k==='name'?80:6000);for(const k of ['voice','askName'])if(k in d)s[k]=!!d[k];if(MODELS.includes(d.model))s.model=d.model;if(['ar+f3','ar+f2','ar+f4','ar'].includes(d.voiceStyle))s.voiceStyle=d.voiceStyle;persist(a);return obj(req,res,200,{ok:true})}
 if(['knowledge','quick','sites','tasks','appointments'].includes(action)){a.data[action]=listItems(action,d.items);persist(a);return obj(req,res,200,{ok:true})}
 if(action==='contact'){let chat=validRecipient(d.chat);contact(a,chat).name=trunc(d.name,80);persist(a);return obj(req,res,200,{ok:true})}
 if(action==='send'){await refresh(a);if(!a.me||duplicate(a))throw Error('يتطلب الإرسال رقمًا متصلًا ومختلفًا');let chat=validRecipient(d.chat),msg=trunc(d.text,1500);if(!msg.trim())throw Error('اكتب الرسالة');await send(a,chat,msg,!!d.voice);return obj(req,res,200,{ok:true})}
 if(action==='test'){let msg=await generate(a,trunc(d.text,3000),'',false);return obj(req,res,200,{text:msg})}
 if(action==='voicePreview'){let b=await speech(a,trunc(d.text,700));return sendRes(req,res,200,'audio/wav',b)}
 return obj(req,res,404,{error:'غير موجود'})
}
http.createServer((req,res)=>route(req,res).catch(e=>obj(req,res,400,{error:e.message||'تعذر التنفيذ'}))).listen(Number(process.env.PORT||3019),'127.0.0.1',()=>console.log('WhatsApp v2 ready'));
