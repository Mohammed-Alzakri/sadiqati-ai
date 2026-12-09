package com.alzakri.sadiqati;

import android.app.Activity;
import android.content.Intent;
import android.content.ContentResolver;
import android.content.UriPermission;
import android.database.Cursor;
import android.net.Uri;
import android.provider.DocumentsContract;
import android.provider.DocumentsContract.Document;
import android.util.Base64;
import androidx.activity.result.ActivityResult;
import com.getcapacitor.*;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.annotation.ActivityCallback;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.net.*;
import java.util.*;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;

@CapacitorPlugin(name="MeLove")
public class MeLovePlugin extends Plugin {
  private final ExecutorService io=Executors.newSingleThreadExecutor();
  private final ExecutorService downloads=Executors.newFixedThreadPool(2);
  private android.content.SharedPreferences prefs(){return getContext().getSharedPreferences("me_love_tree",0);}
  private ContentResolver cr(){return getContext().getContentResolver();}
  private Uri tree(){String value=prefs().getString("uri","");if(value.isEmpty())throw new IllegalStateException("اختر مجلد laen love");Uri u=Uri.parse(value);for(UriPermission p:cr().getPersistedUriPermissions())if(p.getUri().equals(u)&&p.isReadPermission()&&p.isWritePermission())return u;throw new IllegalStateException("أعد منح صلاحية مجلد laen love");}
  private Uri root(Uri t){return DocumentsContract.buildDocumentUriUsingTree(t,DocumentsContract.getTreeDocumentId(t));}
  private String display(Uri u){try(Cursor c=cr().query(u,new String[]{Document.COLUMN_DISPLAY_NAME},null,null,null)){if(c!=null&&c.moveToFirst())return c.getString(0);}throw new IllegalStateException("تعذر قراءة المجلد");}
  private String[] parts(String path){if(path==null||path.length()>1200||path.startsWith("/")||path.contains("\\")||path.indexOf(0)>=0)throw new IllegalArgumentException("Invalid path");if(path.isEmpty())return new String[0];String[] out=path.split("/",-1);if(out.length>16)throw new IllegalArgumentException("Path too deep");for(String x:out)if(x.isEmpty()||x.equals(".")||x.equals("..")||x.length()>200)throw new IllegalArgumentException("Invalid path segment");return out;}
  private static class Entry{String id,name,mime;long size;Entry(String i,String n,String m,long s){id=i;name=n;mime=m;size=s;}}
  private List<Entry> children(Uri t,Uri parent){List<Entry> out=new ArrayList<>();Uri list=DocumentsContract.buildChildDocumentsUriUsingTree(t,DocumentsContract.getDocumentId(parent));try(Cursor c=cr().query(list,new String[]{Document.COLUMN_DOCUMENT_ID,Document.COLUMN_DISPLAY_NAME,Document.COLUMN_MIME_TYPE,Document.COLUMN_SIZE},null,null,null)){if(c!=null)while(c.moveToNext())out.add(new Entry(c.getString(0),c.getString(1),c.getString(2),c.isNull(3)?-1:c.getLong(3)));}return out;}
  private Entry child(Uri t,Uri p,String n){for(Entry e:children(t,p))if(n.equals(e.name))return e;return null;}
  private Uri doc(Uri t,Entry e){return DocumentsContract.buildDocumentUriUsingTree(t,e.id);}
  private Uri dir(Uri t,String path,boolean create)throws Exception{Uri u=root(t);for(String n:parts(path)){Entry e=child(t,u,n);if(e==null){if(!create)throw new FileNotFoundException(n);u=DocumentsContract.createDocument(cr(),u,Document.MIME_TYPE_DIR,n);if(u==null)throw new IOException("Cannot create folder");}else{if(!Document.MIME_TYPE_DIR.equals(e.mime))throw new IOException("Path is not directory");u=doc(t,e);}}return u;}
  private Entry file(Uri t,String path)throws Exception{int i=path.lastIndexOf('/');parts(path);Uri p=dir(t,i<0?"":path.substring(0,i),false);Entry e=child(t,p,path.substring(i+1));if(e==null||Document.MIME_TYPE_DIR.equals(e.mime))throw new FileNotFoundException(path);return e;}
  @PluginMethod public void pick(PluginCall call){Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_WRITE_URI_PERMISSION|Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION|Intent.FLAG_GRANT_PREFIX_URI_PERMISSION);startActivityForResult(call,i,"picked");}
  @ActivityCallback private void picked(PluginCall call,ActivityResult result){if(call==null)return;if(result.getResultCode()!=Activity.RESULT_OK||result.getData()==null){call.reject("لم يتم اختيار مجلد");return;}try{Intent data=result.getData();Uri u=data.getData();if(u==null)throw new IOException("No folder");String n=display(root(u));if(!n.equalsIgnoreCase("laen love"))throw new IOException("اختر أو أنشئ مجلدًا باسم laen love");int flags=data.getFlags()&(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_WRITE_URI_PERMISSION);cr().takePersistableUriPermission(u,flags);prefs().edit().putString("uri",u.toString()).apply();tree();JSObject o=new JSObject();o.put("name",n);o.put("uri",u.toString());call.resolve(o);}catch(Exception e){call.reject(e.getMessage());}}
  @PluginMethod public void status(PluginCall call){io.execute(()->{JSObject o=new JSObject();try{Uri t=tree();o.put("ready",true);o.put("name",display(root(t)));o.put("uri",t.toString());}catch(Exception e){o.put("ready",false);o.put("error",e.getMessage());}call.resolve(o);});}
  @PluginMethod public void init(PluginCall call){io.execute(()->{try{Uri t=tree();JSArray a=call.getArray("dirs");if(a==null||a.length()>100)throw new IOException("Invalid dirs");for(int i=0;i<a.length();i++)dir(t,a.getString(i),true);call.resolve();}catch(Exception e){call.reject(e.getMessage());}});}
  @PluginMethod public void write(PluginCall call){io.execute(()->{try{Uri t=tree();String path=call.getString("path",""),value=call.getString("data","");String[] pp=parts(path);if(pp.length==0)throw new IOException("Missing filename");String name=pp[pp.length-1];Uri parent=dir(t,String.join("/",Arrays.copyOf(pp,pp.length-1)),true);Entry existing=child(t,parent,name);JSObject o=new JSObject();if(existing!=null){o.put("exists",true);call.resolve(o);return;}byte[] b=Boolean.TRUE.equals(call.getBoolean("base64",false))?Base64.decode(value,Base64.DEFAULT):value.getBytes(StandardCharsets.UTF_8);if(b.length>32*1024*1024)throw new IOException("File too large");String mime=call.getString("mime","application/json");Uri u=DocumentsContract.createDocument(cr(),parent,mime,name);if(u==null)throw new IOException("Cannot create file");try(OutputStream s=cr().openOutputStream(u,"w")){if(s==null)throw new IOException("Cannot open file");s.write(b);}catch(Exception e){try{DocumentsContract.deleteDocument(cr(),u);}catch(Exception ignored){}throw e;}o.put("exists",false);call.resolve(o);}catch(Exception e){call.reject(e.getMessage());}});}
  private void walk(Uri t,Uri p,String prefix,JSArray out,int depth){if(depth>12||out.length()>=2500)return;for(Entry e:children(t,p)){if(out.length()>=2500)return;String path=prefix+e.name;boolean d=Document.MIME_TYPE_DIR.equals(e.mime);JSObject o=new JSObject();o.put("path",path);o.put("directory",d);o.put("mime",e.mime);o.put("size",e.size);out.put(o);if(d)walk(t,doc(t,e),path+"/",out,depth+1);}}
  @PluginMethod public void list(PluginCall call){io.execute(()->{try{Uri t=tree();JSArray a=new JSArray();walk(t,root(t),"",a,0);JSObject o=new JSObject();o.put("entries",a);o.put("limited",a.length()>=2500);call.resolve(o);}catch(Exception e){call.reject(e.getMessage());}});}
  private byte[] readBound(InputStream s,int max)throws IOException{if(s==null)throw new IOException("No stream");try(InputStream in=s;ByteArrayOutputStream out=new ByteArrayOutputStream()){byte[] b=new byte[8192];int n;while((n=in.read(b))!=-1){if(out.size()+n>max)throw new IOException("File exceeds size limit");out.write(b,0,n);}return out.toByteArray();}}
  @PluginMethod public void read(PluginCall call){io.execute(()->{try{Uri t=tree();Entry e=file(t,call.getString("path",""));boolean binary=Boolean.TRUE.equals(call.getBoolean("base64",false));int max=binary?32*1024*1024:6*1024*1024;byte[] b=readBound(cr().openInputStream(doc(t,e)),max);JSObject o=new JSObject();o.put("data",binary?Base64.encodeToString(b,Base64.NO_WRAP):new String(b,StandardCharsets.UTF_8));o.put("mime",e.mime);call.resolve(o);}catch(Exception e){call.reject(e.getMessage());}});}
  @PluginMethod public void fetchBinary(PluginCall call){downloads.execute(()->{HttpURLConnection c=null;try{URL url=new URL(call.getString("url",""));if(!"https".equals(url.getProtocol())||url.getUserInfo()!=null)throw new IOException("HTTPS required");c=(HttpURLConnection)url.openConnection();c.setConnectTimeout(7000);c.setReadTimeout(16000);c.setInstanceFollowRedirects(false);c.setRequestProperty("Accept","image/*,video/*,audio/*,application/octet-stream");for(int i=0;i<4;i++){int code=c.getResponseCode();if(code>=300&&code<400){String loc=c.getHeaderField("Location");URL next=new URL(url,loc);if(!"https".equals(next.getProtocol())||next.getUserInfo()!=null)throw new IOException("Invalid redirect");c.disconnect();url=next;c=(HttpURLConnection)url.openConnection();c.setConnectTimeout(7000);c.setReadTimeout(16000);c.setInstanceFollowRedirects(false);continue;}if(code<200||code>=300)throw new IOException("HTTP "+code);byte[] b=readBound(c.getInputStream(),24*1024*1024);JSObject o=new JSObject();o.put("mime",c.getContentType()==null?"application/octet-stream":c.getContentType().split(";")[0]);o.put("data",Base64.encodeToString(b,Base64.NO_WRAP));call.resolve(o);return;}throw new IOException("Too many redirects");}catch(Exception e){call.reject(e.getMessage());}finally{if(c!=null)c.disconnect();}});}
}
