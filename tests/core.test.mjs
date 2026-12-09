import test from 'node:test';import assert from 'node:assert/strict';import {fill,getPath,retrieve,publicState,historyContext,validUrl} from '../core.js';
test('nested templates safely preserve quotes and Unicode',()=>{assert.deepEqual(fill({a:['{{prompt}}',{model:'{{model}}'}]},{prompt:'اختبار "صورة"',model:'qwen'}),{a:['اختبار "صورة"',{model:'qwen'}]})});
test('extract nested media response',()=>assert.equal(getPath({data:[{url:'https://example.com/a.png'}]},'data.0.url'),'https://example.com/a.png'));
test('Arabic recall ranks relevant notes',()=>assert.deepEqual(retrieve('أحب تصميم المواقع',[{text:'أحب تصميم المواقع'},{text:'السفر'}]),['أحب تصميم المواقع']));
test('backup omits connector credentials',()=>assert.deepEqual(publicState({connectors:[{name:'A',key:'secret'}],profile:'p'}),{connectors:[{name:'A'}],profile:'p'}));
test('context chronological and bounded',()=>assert.deepEqual(historyContext({messages:[{role:'user',text:'first'},{role:'assistant',text:'next'},{role:'user',text:'last'}]},8),[{role:'assistant',content:'next'},{role:'user',content:'last'}]));
test('reject unsafe URL protocols',()=>{assert.throws(()=>validUrl('javascript:alert(1)'));assert.throws(()=>validUrl('https://u:p@example.com'));assert.equal(validUrl('https://example.com'),'https://example.com/')});
