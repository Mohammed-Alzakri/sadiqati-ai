import http from 'node:http';
import {McpServer} from '@modelcontextprotocol/sdk/server/mcp.js';
import {StreamableHTTPServerTransport} from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import {z} from 'zod';
import {wikiSearch,registrySearch} from '../catalog.js';
const port=Number(process.env.PORT||8787),host=process.env.HOST||'127.0.0.1',token=process.env.MCP_TOKEN||'';
if(host!=='127.0.0.1'&&host!=='localhost'&&!token)throw Error('MCP_TOKEN required for non-loopback bind');
const text=x=>({content:[{type:'text',text:JSON.stringify(x)}]});
function server(){const s=new McpServer({name:'sadiqati-gateway',version:'0.2.0'});
s.registerTool('wikipedia_search',{description:'Search Arabic Wikipedia without API key',inputSchema:{query:z.string().min(1).max(1000)}},async({query})=>text(await wikiSearch(query)));
s.registerTool('mcp_catalog_search',{description:'Discover registered MCP servers; no installation',inputSchema:{query:z.string().max(200)}},async({query})=>text(await registrySearch(query)));
s.registerTool('web_search',{description:'Search configured SearXNG server; falls back to encyclopedia only when unavailable',inputSchema:{query:z.string().min(1).max(1000)}},async({query})=>{const base=process.env.SEARXNG_URL;if(!base)return text({scope:'encyclopedia',results:await wikiSearch(query)});const u=new URL('/search',base);u.search=new URLSearchParams({q:query,format:'json',language:'ar'});const r=await fetch(u,{signal:AbortSignal.timeout(20000)});if(!r.ok)throw Error('SearXNG HTTP '+r.status);return text({scope:'web',results:(await r.json()).results});});
return s;}
const app=http.createServer(async(req,res)=>{try{if(token&&req.headers.authorization!=='Bearer '+token){res.writeHead(401);return res.end('Unauthorized');}const path=new URL(req.url,'http://localhost').pathname;if(path==='/health'){res.setHeader('Content-Type','application/json');return res.end(JSON.stringify({ok:true,mcp:'/mcp'}));}if(path!=='/mcp'||req.method!=='POST'){res.writeHead(405);return res.end('Use POST /mcp');}const m=server();const transport=new StreamableHTTPServerTransport({sessionIdGenerator:undefined,enableJsonResponse:true});res.on('close',()=>{void transport.close();void m.close();});await m.connect(transport);await transport.handleRequest(req,res);}catch(e){if(!res.headersSent)res.writeHead(500);res.end('Gateway request failed');}});
app.listen(port,host,()=>console.log('Sadiqati MCP listening on http://'+host+':'+port+'/mcp'));
