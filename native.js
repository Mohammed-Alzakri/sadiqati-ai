import { Capacitor } from '@capacitor/core';
import { Filesystem, Directory, Encoding } from '@capacitor/filesystem';
import { SpeechRecognition } from '@capacitor-community/speech-recognition';
import { TextToSpeech } from '@capacitor-community/text-to-speech';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
window.mcpCall=async(c,query)=>{const transport=new StreamableHTTPClientTransport(new URL(c.url),{requestInit:{headers:c.key?{Authorization:'Bearer '+c.key}:{}}});const client=new Client({name:'sadiqati-ai',version:'0.1.0'});try{await client.connect(transport);const tools=await client.listTools();if(!c.model)return tools;const args=c.template?JSON.parse(c.template.replaceAll('"{{prompt}}"',JSON.stringify(query))):{query};return await client.callTool({name:c.model,arguments:args});}finally{await client.close();}};
if(Capacitor.isNativePlatform())window.native={async write(path,data,base64=false){return Filesystem.writeFile({path,directory:Directory.Documents,data,recursive:true,...(base64?{}:{encoding:Encoding.UTF8})});},async speak(text,lang,rate){return TextToSpeech.speak({text,lang,rate,pitch:1,volume:1});},async listen(lang){if(!(await SpeechRecognition.available()).available)throw Error('التعرف الصوتي غير متاح');let p=await SpeechRecognition.checkPermissions();if(p.speechRecognition!=='granted')p=await SpeechRecognition.requestPermissions();if(p.speechRecognition!=='granted')throw Error('لم يتم منح إذن الميكروفون');const r=await SpeechRecognition.start({language:lang,maxResults:1,partialResults:false,popup:true});return r.matches?.[0]||'';}};
await import('./app.js');
