export const sources=[
["FLUX.1 Schnell","https://huggingface.co/spaces/black-forest-labs/FLUX.1-schnell","توليد صور على ZeroGPU"],
["Wan 2.2","https://huggingface.co/spaces/alexcheng0072/wan27-free-video-generator","توليد فيديو قصير على ZeroGPU"],
["Nabra","https://huggingface.co/spaces/oddadmix/Nabra-82M-Demo","توليد صوت عربي"],
["Multilingual TTS","https://huggingface.co/spaces/abidlabs/Multilingual-TTS","أصوات عربية متعددة"],
["AI Horde","https://github.com/Haidra-Org/AI-Horde","خدمة مجانية مستضافة للنص والصور"],
["Exa MCP","https://github.com/exa-labs/exa-mcp-server","بحث الويب المستضاف مع حدود مجانية"],
["GitMCP","https://github.com/idosal/git-mcp","وثائق المستودعات العامة عبر MCP"],
["MCP Registry","https://github.com/modelcontextprotocol/registry","السجل الرسمي للموصلات"],
["Awesome MCP Servers","https://github.com/punkpeye/awesome-mcp-servers","دليل مجتمعي"],
["Official MCP servers","https://github.com/modelcontextprotocol/servers","خوادم وأمثلة MCP"],
["Supergateway","https://github.com/supercorp-ai/supergateway","تحويل stdio إلى HTTP"],
["Playwright MCP","https://github.com/microsoft/playwright-mcp","تصفح واختبار"],
["ComfyUI MCP","https://github.com/Comfy-Org/comfy-mcp","استوديو محلي"],
["Ollama","https://github.com/ollama/ollama","دردشة محلية"],
["SearXNG","https://github.com/searxng/searxng","بحث متعدد المحركات"],
["ComfyUI","https://github.com/Comfy-Org/ComfyUI","صور وفيديو محلي"],
["faster-whisper","https://github.com/SYSTRAN/faster-whisper","تحويل الصوت إلى نص"],
["Piper","https://github.com/OHF-Voice/piper1-gpl","صوت محلي"],
["GitHub MCP","https://github.com/github/github-mcp-server","إدارة المستودعات (يتطلب اعتمادًا)"]
];
export const builtins=[
{id:"builtin-wiki",name:"Wikipedia — بحث موسوعي مجاني",kind:"search",protocol:"wiki",url:"https://ar.wikipedia.org/w/api.php",enabled:true},
{id:"builtin-ollama",name:"Ollama محلي",kind:"chat",protocol:"ollama",url:"http://127.0.0.1:11434",model:"qwen2.5:3b",enabled:false},
{id:"builtin-searx",name:"SearXNG بحث الويب",kind:"search",protocol:"searxng",url:"http://127.0.0.1:8080",enabled:false},
{id:"builtin-image",name:"ComfyUI صور",kind:"image",protocol:"comfy",url:"http://127.0.0.1:8188",template:"{}",enabled:false},
{id:"builtin-video",name:"ComfyUI فيديو",kind:"video",protocol:"comfy",url:"http://127.0.0.1:8188",template:"{}",enabled:false},
{id:"builtin-mcp",name:"Sadiqati MCP Gateway",kind:"tool",protocol:"mcp",url:"http://127.0.0.1:8787/mcp",enabled:false}
];
export function seedConnectors(list,defaults=builtins){return [...list,...defaults.filter(c=>!list.some(x=>x.id===c.id)).map(c=>({...c}))];}
export async function wikiSearch(q,endpoint="https://ar.wikipedia.org/w/api.php",fetcher=fetch){const u=new URL(endpoint);u.search=new URLSearchParams({action:"query",list:"search",srsearch:q,srlimit:"10",format:"json",origin:"*"});const r=await fetcher(u.toString(),{signal:AbortSignal.timeout(20000)});if(!r.ok)throw Error("Wikipedia HTTP "+r.status);const data=await r.json();return (data.query?.search??[]).map(x=>({title:x.title,url:u.origin+"/?curid="+x.pageid,content:String(x.snippet??"").replace(/<[^>]*>/g,"")}));}
export async function registrySearch(q,cursor="",fetcher=fetch){const u=new URL("https://registry.modelcontextprotocol.io/v0.1/servers");u.searchParams.set("limit","30");if(q)u.searchParams.set("search",q);if(cursor)u.searchParams.set("cursor",cursor);const r=await fetcher(u.toString(),{signal:AbortSignal.timeout(20000)});if(!r.ok)throw Error("Registry HTTP "+r.status);const j=await r.json();return {servers:(j.servers??[]).map(x=>x.server??x),next:j.metadata?.nextCursor??""};}
