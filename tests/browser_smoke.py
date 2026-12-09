from playwright.sync_api import sync_playwright
from pathlib import Path
html=Path(__file__).resolve().parents[1]/'standalone.html'
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--allow-file-access-from-files'])
 page=b.new_page(viewport={'width':390,'height':844}); errors=[]; page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  u=r.request.url
  if r.request.method=='OPTIONS':r.fulfill(status=204,headers={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'*','Access-Control-Allow-Methods':'GET,POST,OPTIONS'});return
  headers={'Access-Control-Allow-Origin':'*'}
  if '/api/chat' in u:
   body=r.request.post_data_json; assert body['messages'][0]['role']=='system'; r.fulfill(json={'message':{'content':'رد اختبار فعلي من موصل محاكى'}},headers=headers)
  elif '/search?' in u:r.fulfill(json={'results':[{'title':'مصدر اختبار','url':'https://example.org/source','content':'مقتطف'}]},headers=headers)
  elif '/image' in u:r.fulfill(json={'data':[{'b64_json':'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aQqkAAAAASUVORK5CYII='}]},headers=headers)
  else:r.fulfill(status=404,headers=headers)
 page.route('http://127.0.0.1:8765/**',route);page.route('http://127.0.0.1:8765/',lambda r:r.fulfill(content_type='text/html',body=html.read_text()));page.goto('http://127.0.0.1:8765/');page.locator('#messages').wait_for()
 page.locator('[data-tab=people]').click();page.fill('#pname','نور');page.fill('#persona','صديقة اختبار');page.locator('#personForm button[type=submit],#personForm button:not([type])').first.click();assert page.get_by_text('نور',exact=True).count()==1
 page.locator('[data-tab=memory]').click();page.fill('#profile','محمد');page.click('#saveProfile');page.fill('#note','أحب البرمجة');page.locator('#noteForm button').click();assert page.locator('#notes').inner_text().find('أحب البرمجة')>=0
 def connector(name,kind,protocol,url,model='',template='',path=''):
  page.locator('[data-tab=settings]').click();page.fill('#cname',name);page.select_option('#kind',kind);page.select_option('#protocol',protocol);page.fill('#url',url);page.fill('#model',model);page.fill('#template',template);page.fill('#resultPath',path);page.locator('#connectorForm button:not([type])').click()
 connector('mock chat','chat','ollama','http://127.0.0.1:8765','qwen');connector('mock search','search','searxng','http://127.0.0.1:8765');connector('mock media','image','json','http://127.0.0.1:8765/image',template='{"prompt":"{{prompt}}"}',path='data')
 page.locator('[data-tab=chat]').click();page.fill('#prompt','أحب البرمجة');page.click('#send');page.get_by_text('رد اختبار فعلي من موصل محاكى',exact=True).wait_for(timeout=10000)
 page.select_option('#mode','deep');page.fill('#prompt','بحث تجريبي');page.click('#send');page.get_by_text('مصدر اختبار',exact=True).wait_for(timeout=10000)
 page.select_option('#mode','image');page.fill('#prompt','صورة اختبار');page.click('#send');page.get_by_text('تم إنشاء وحفظ 1 ملف في الاستوديو.',exact=True).wait_for(timeout=10000)
 page.locator('[data-tab=media]').click();page.locator('#gallery img').wait_for();page.reload();page.locator('[data-tab=media]').click();page.locator('#gallery img').wait_for();assert not errors,errors
 print('PASS: browser UI, persona, memory, chat, deep search, image storage, reload. All network endpoints mocked.');b.close()
