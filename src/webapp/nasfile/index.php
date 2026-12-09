<?php /* nasfile/index.php — modern file manager for the Edimax NVR-4 (PHP4-compatible host, modern-browser client) */
@ini_set('display_errors', '0');
@session_start();
$logged = !empty($_SESSION['nasfile_ok']);
?>
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>nasfile — NVR</title>
<style>
:root{--bg:#0f1216;--panel:#171c23;--panel2:#1e242d;--line:#2a313c;--txt:#e6ebf2;--dim:#8b95a5;--acc:#4f8cff;--acc2:#69d2a0;--danger:#ff6b6b}
*{box-sizing:border-box;margin:0;padding:0}
body{font:14px/1.45 -apple-system,'Segoe UI',Roboto,Ubuntu,sans-serif;background:var(--bg);color:var(--txt);min-height:100vh}
a{color:var(--acc)}
/* login */
.login{display:flex;align-items:center;justify-content:center;min-height:100vh}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:36px;width:340px;box-shadow:0 10px 40px rgba(0,0,0,.4)}
.card h1{font-size:20px;margin-bottom:4px}
.card .sub{color:var(--dim);margin-bottom:22px}
input[type=text],input[type=password]{width:100%;padding:11px 12px;border-radius:9px;border:1px solid var(--line);background:var(--panel2);color:var(--txt);margin-bottom:12px;font-size:14px;outline:none}
input:focus{border-color:var(--acc)}
button{cursor:pointer;border:0;border-radius:9px;padding:11px 16px;font-size:14px;font-weight:600;background:var(--acc);color:#fff}
button:hover{filter:brightness(1.1)}
button.ghost{background:var(--panel2);color:var(--txt);border:1px solid var(--line)}
button.danger{background:var(--danger)}
.err{color:var(--danger);font-size:13px;margin-top:10px;min-height:18px}
/* app */
header{display:flex;align-items:center;gap:14px;padding:12px 20px;background:var(--panel);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:5}
.logo{font-weight:700;font-size:16px}
.logo span{color:var(--acc)}
header .sp{flex:1}
.tabs{display:flex;gap:6px;padding:12px 20px 0;flex-wrap:wrap}
.tab{padding:7px 14px;border-radius:9px;background:var(--panel2);border:1px solid var(--line);color:var(--dim);cursor:pointer;font-size:13px}
.tab.active{background:var(--acc);border-color:var(--acc);color:#fff;font-weight:600}
.crumbs{padding:10px 20px 0;color:var(--dim);font-size:13px;display:flex;flex-wrap:wrap;gap:4px;align-items:center}
.crumbs a{color:var(--dim);cursor:pointer;text-decoration:none}
.crumbs a:hover{color:var(--acc)}
main{padding:14px 20px 90px}
table{width:100%;border-collapse:collapse}
tr.row{cursor:pointer}
tr.row:hover td{background:var(--panel2)}
td{padding:9px 10px;border-bottom:1px solid var(--line);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:46vw}
td.size,td.mtime{color:var(--dim);font-size:13px;max-width:none}
td .nm{display:inline-flex;align-items:center;gap:9px}
.ic{width:20px;height:20px;flex:0 0 20px;display:inline-flex}
tr:hover .acts{opacity:1}
.acts{opacity:.25;display:inline-flex;gap:4px;float:right}
.acts button{padding:4px 9px;font-size:12px;background:var(--panel2);border:1px solid var(--line);color:var(--txt);font-weight:400}
.acts .del{color:var(--danger)}
.empty{color:var(--dim);text-align:center;padding:50px 0}
/* drop overlay */
#drop{position:fixed;inset:0;background:rgba(15,18,22,.86);display:none;align-items:center;justify-content:center;z-index:50;border:3px dashed var(--acc);border-radius:20px;margin:14px}
#drop.on{display:flex}
#drop div{font-size:26px;font-weight:700}
/* uploads */
#ups{position:fixed;bottom:0;left:0;right:0;background:var(--panel);border-top:1px solid var(--line);max-height:34vh;overflow:auto;display:none;z-index:9}
#ups .t{padding:8px 20px;font-weight:600;font-size:13px;color:var(--dim)}
.up{padding:4px 20px 10px;font-size:13px}
.up .nm{margin-bottom:4px}
.bar{height:7px;border-radius:5px;background:var(--panel2);overflow:hidden}
.bar i{display:block;height:100%;background:linear-gradient(90deg,var(--acc),var(--acc2));width:0}
.up.done .bar i{background:var(--acc2)}
.up.fail .nm{color:var(--danger)}
.top-actions{display:flex;gap:8px}
/* layout with tree sidebar */
.wrap{display:flex;min-height:calc(100vh - 110px)}
aside{width:240px;flex:0 0 240px;border-right:1px solid var(--line);padding:10px 0 80px;overflow:auto;font-size:13px}
@media (max-width:760px){aside{display:none}}
.tnode{padding:5px 10px 5px 0;display:flex;align-items:center;gap:5px;cursor:pointer;color:var(--dim);border-left:3px solid transparent}
.tnode:hover{background:var(--panel2);color:var(--txt)}
.tnode.cur{border-left-color:var(--acc);color:var(--txt);background:var(--panel2)}
.chev{width:16px;height:16px;flex:0 0 16px;text-align:center;opacity:.6}
.chev:hover{opacity:1}
.chev.open{transform:rotate(90deg)}
.tname{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
tul{display:block}
.subtree.hide{display:none}
</style>
</head>
<body>
<div id="drop"><div>⬇ Drop files to upload</div></div>

<div class="login" id="loginView" style="<?php echo $logged?'display:none':''?>">
  <div class="card">
    <h1>nas<span style="color:var(--acc)">file</span></h1>
    <div class="sub">Edimax NVR-4 file manager</div>
    <input type="text" id="lu" placeholder="User" autocomplete="username">
    <input type="password" id="lp" placeholder="Password" autocomplete="current-password">
    <button style="width:100%" onclick="dologin()">Sign in</button>
    <div class="err" id="lerr"></div>
  </div>
</div>

<div id="app" style="<?php echo $logged?'':'display:none'?>">
  <header>
    <div class="logo">nas<span>file</span></div>
    <div class="top-actions">
      <button class="ghost" onclick="mkdirPrompt()">＋ Folder</button>
      <button class="ghost" onclick="pick()">⬆ Upload</button>
    </div>
    <div class="sp"></div>
    <span style="color:var(--dim)" id="whoami"></span>
    <button class="ghost" onclick="dologout()">Log out</button>
  </header>
  <div class="tabs" id="tabs"></div>
  <div class="wrap">
    <aside id="tree"></aside>
    <div style="flex:1;min-width:0">
      <div class="crumbs" id="crumbs"></div>
      <main>
        <table><tbody id="rows"></tbody></table>
        <div class="empty" id="empty">Empty directory — drop files here to upload</div>
      </main>
    </div>
  </div>
  <input type="file" id="fileInput" multiple style="display:none">
  <div id="ups"><div class="t">Uploads</div><div id="uplist"></div></div>
</div>

<script>
var TOK='', ROOTS=[], CUR='', BUSY=false;
var api='api.php';
function $(i){return document.getElementById(i)}
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function fmt(n){if(n>1073741824)return(n/1073741824).toFixed(1)+' GB';if(n>1048576)return(n/1048576).toFixed(1)+' MB';if(n>1024)return(n/1024).toFixed(1)+' KB';return n+' B'}
function dt(t){if(!t)return'';var d=new Date(t*1000);return d.toISOString().slice(0,16).replace('T',' ')}

function post(data, cb, errcb){
  var f=new FormData(); f.append('tok',TOK);
  for(var k in data) f.append(k,data[k]);
  fetch(api,{method:'POST',body:f}).then(function(r){return r.json()}).then(cb).catch(errcb||function(e){alert('request failed: '+e)});
}

function dologin(){
  var f=new FormData(); f.append('op','login'); f.append('user',$('lu').value); f.append('pass',$('lp').value);
  fetch(api,{method:'POST',body:f}).then(function(r){return r.json()}).then(function(j){
    if(!j.ok){$('lerr').textContent=j.err||'login failed';return}
    TOK=j.tok; ROOTS=j.roots; $('loginView').style.display='none'; $('app').style.display='';
    $('whoami').textContent=j.user; startApp();
  }).catch(function(e){$('lerr').textContent='request failed'})
}
function dologout(){post({op:'logout'},function(){location.reload()})}

function startApp(){
  CUR=ROOTS[0]||'/';
  $('tabs').innerHTML='';
  ROOTS.forEach(function(r){
    var b=document.createElement('div'); b.className='tab'; b.textContent=r; b.dataset.root=r;
    b.onclick=function(){CUR=r;render()}; $('tabs').appendChild(b);
  });
  treeRoot();
  render();
}
/* ---- tree view (lazy expand on click, loads child dirs via op=list) ---- */
function treeRoot(){
  var t=$('tree'); t.innerHTML='';
  ROOTS.forEach(function(r){ addTreeNode(t,r,r,0) });
  paintTree();
}
function addTreeNode(container,path,label,depth){
  var row=document.createElement('div');
  row.className='tnode'; row.dataset.path=path;
  row.style.paddingLeft=(10+depth*14)+'px';
  var chev=document.createElement('span'); chev.className='chev'; chev.textContent='▸';
  var name=document.createElement('span'); name.className='tname'; name.textContent=label;
  var sub=document.createElement('div'); sub.className='subtree hide';
  row.appendChild(chev); row.appendChild(name);
  container.appendChild(row); container.appendChild(sub);
  row.onclick=function(){CUR=path;render()};
  chev.onclick=function(ev){
    ev.stopPropagation();
    if(sub.classList.contains('hide')){
      if(!sub.dataset.loaded){
        sub.dataset.loaded='1';
        fetch(api+'?op=list&dir='+encodeURIComponent(path)+'&tok='+TOK).then(function(r){return r.json()}).then(function(j){
          if(j.ok){
            j.dirs.sort(function(a,b){return a.name<b.name?-1:1}).forEach(function(e){
              addTreeNode(sub,path.replace(/\/$/,'')+'/'+e.name,e.name,depth+1);
            });
          } else {
            var m=document.createElement('div'); m.className='tnode';
            m.style.paddingLeft=(10+(depth+1)*14)+'px'; m.textContent='—'; sub.appendChild(m);
          }
          paintTree();
        });
      }
      sub.classList.remove('hide'); chev.classList.add('open');
    } else { sub.classList.add('hide'); chev.classList.remove('open') }
  };
}
function paintTree(){
  Array.prototype.forEach.call($('tree').querySelectorAll('.tnode'),function(n){
    if(n.dataset.path) n.classList.toggle('cur',n.dataset.path===CUR);
  });
}
function paintTabs(){
  var base=CUR.split('/')[1]&&('/'+CUR.split('/')[1]);
  Array.prototype.forEach.call($('tabs').children,function(b){
    b.className='tab'+(b.dataset.root===base?' active':'');
  });
}

function crumbs(){
  $('crumbs').innerHTML='';
  var parts=CUR.split('/').filter(Boolean), acc='';
  var home=document.createElement('a'); home.textContent=parts[0]; home.onclick=function(){CUR=parts[0];render()};
  $('crumbs').appendChild(home);
  for(var i=1;i<parts.length;i++){acc+='/'+parts[i];(function(p){
    var s=document.createElement('span'); s.textContent='›';
    var a=document.createElement('a'); a.textContent=p; a.onclick=function(){CUR=parts[0]+p;render()};
    $('crumbs').appendChild(s); $('crumbs').appendChild(a);
  })(acc)}
}

var ICO_DIR='<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="#e8c268" stroke-width="2"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>';
var ICO_FILE='<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="#8b95a5" stroke-width="2"><path d="M6 2h9l5 5v13a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2z"/></svg>';

function render(){
  paintTabs(); crumbs(); paintTree(); $('rows').innerHTML=''; $('empty').style.display='none';
  fetch(api+'?op=list&dir='+encodeURIComponent(CUR)+'&tok='+TOK).then(function(r){return r.json()}).then(function(j){
    if(!j.ok){$('rows').innerHTML='<tr><td class="empty">'+esc(j.err)+'</td></tr>';return}
    var n=0, tb=$('rows');
    j.dirs.sort(function(a,b){return a.name<b.name?-1:1});
    j.files.sort(function(a,b){return a.name<b.name?-1:1});
    j.dirs.concat(j.files).forEach(function(e){
      n++;
      var tr=document.createElement('tr'); tr.className='row';
      var td=document.createElement('td');
      var nm=document.createElement('span'); nm.className='nm';
      var icw=document.createElement('span'); icw.innerHTML=e.isdir?ICO_DIR:ICO_FILE;
      var sp=document.createElement('span'); sp.textContent=e.name;
      nm.appendChild(icw.firstChild); nm.appendChild(sp);
      var acts=document.createElement('span'); acts.className='acts';
      if(!e.isdir){var b1=document.createElement('button');b1.textContent='⬇';b1.onclick=function(ev){ev.stopPropagation();dl(e.name)};acts.appendChild(b1)}
      var b2=document.createElement('button');b2.textContent='✎';b2.onclick=function(ev){ev.stopPropagation();renamePrompt(e.name)};acts.appendChild(b2);
      var b3=document.createElement('button');b3.className='del';b3.textContent='✕';b3.onclick=function(ev){ev.stopPropagation();delPath(e.name,e.isdir)};acts.appendChild(b3);
      td.appendChild(nm); td.appendChild(acts); tr.appendChild(td);
      var sz=document.createElement('td'); sz.className='size'; sz.textContent=e.isdir?'—':fmt(e.size); tr.appendChild(sz);
      var mt=document.createElement('td'); mt.className='mtime'; mt.textContent=dt(e.mtime); tr.appendChild(mt);
      if(e.isdir)tr.onclick=function(){CUR=CUR.replace(/\/$/,'')+'/'+e.name;render()};
      tb.appendChild(tr);
    });
    $('empty').style.display=n?'none':'';
  }).catch(function(e){$('rows').innerHTML='<tr><td class="empty">request failed</td></tr>'});
}

function join(name){return CUR.replace(/\/$/,'')+'/'+name}
/* hex-encode UTF-8 — the device busybox has no base64 applet, but a tiny awk
   hex decoder (hexdec.awk) runs fine */
function hx(s){s=unescape(encodeURIComponent(s));var o='';for(var i=0;i<s.length;i++){var c=s.charCodeAt(i);o+=(c<16?'0':'')+c.toString(16)}return o}
function dl(n){location.href='dl.cgi?file='+hx(join(n))+'&tok='+TOK}
function delPath(n,isdir){
  if(!confirm('Delete '+n+'?'+(isdir?' (and everything inside)':'')))return;
  post({op:'delete',path:join(n)},function(j){j.ok?(treeRoot(),render()):alert(j.err)});
}
function renamePrompt(n){
  var nn=prompt('Rename to:',n); if(!nn||nn===n)return;
  post({op:'rename',from:join(n),to:nn},function(j){j.ok?(treeRoot(),render()):alert(j.err)});
}
function mkdirPrompt(){
  var n=prompt('New folder name:'); if(!n)return;
  post({op:'mkdir',dir:CUR,name:n},function(j){j.ok?(treeRoot(),render()):alert(j.err)});
}
function pick(){$('fileInput').click()}
$('fileInput').onchange=function(){enqueue(this.files); this.value=''};

/* ---- drag & drop (files and folders, recursively) ---- */
var dragDepth=0;
window.addEventListener('dragenter',function(e){e.preventDefault();dragDepth++;$('drop').classList.add('on')});
window.addEventListener('dragleave',function(e){e.preventDefault();if(--dragDepth<=0){dragDepth=0;$('drop').classList.remove('on')}});
window.addEventListener('dragover',function(e){e.preventDefault()});
window.addEventListener('drop',function(e){
  e.preventDefault();dragDepth=0;$('drop').classList.remove('on');
  var out=[],pending=0,finished=false;
  function maybeDone(){if(pending===0&&!finished){finished=true;enqueue(out)}}
  function takeEntry(en,rel){
    pending++;
    if(en.isFile){
      en.file(function(f){
        /* store flattened relative path so nested names don't collide */
        try{Object.defineProperty(f,'_rel',{value:rel+en.name})}catch(_){}
        out.push(f);pending--;maybeDone();
      },function(){pending--;maybeDone()});
    } else if(en.isDirectory){
      var r=en.createReader();
      (function next(){
        r.readEntries(function(batch){
          if(!batch.length){pending--;maybeDone();return}
          batch.forEach(function(b){takeEntry(b,rel+en.name+'/')});
          next();
        },function(){pending--;maybeDone()});
      })();
    } else {pending--;maybeDone()}
  }
  var items=e.dataTransfer.items;
  if(items&&items.length&&items[0].webkitGetAsEntry){
    Array.prototype.forEach.call(items,function(it){
      var en=it.webkitGetAsEntry();
      if(en)takeEntry(en,'');
      else{var f=it.getAsFile();if(f)out.push(f)}
    });
    maybeDone();
  } else enqueue(e.dataTransfer.files);
});

/* ---- chunked uploads via CGI (PHP4 FastCGI wedges on big POSTs; raw-body
   CGI transfers are immune). CHUNK small enough for smooth progress. ---- */
var CHUNK=15*1024*1024, QUEUE=[], UPLOADING=false;
function enqueue(files){
  if(!files||!files.length)return;
  Array.prototype.forEach.call(files,function(f){QUEUE.push(f)});
  $('ups').style.display='';
  if(!UPLOADING)pump();
}
function pump(){
  if(!QUEUE.length){UPLOADING=false;return}
  UPLOADING=true;
  var f=QUEUE.shift(), row=addUpRow(f._rel||f.name);
  uploadChunks(f,0,row);
}
function addUpRow(name){
  var d=document.createElement('div'); d.className='up';
  d.innerHTML='<div class="nm">'+esc(name)+'</div><div class="bar"><i></i></div>';
  $('uplist').prepend(d); return d;
}
function setBar(row,p){row.querySelector('.bar i').style.width=Math.round(p*100)+'%'}
function uploadChunks(f,idx,row){
  var last=(idx+1)*CHUNK>=f.size;
  var blob=f.slice?f.slice(idx*CHUNK,(idx+1)*CHUNK):null;
  if(!blob){row.className='up fail';row.querySelector('.nm').textContent+=' — unsupported browser';pump();return}
  var qs='up.cgi?path='+hx(join(f._rel||f.name))+'&idx='+idx+'&last='+(last?1:0)+'&tok='+TOK;
  var xhr=new XMLHttpRequest();
  xhr.open('POST',qs);
  xhr.upload.onprogress=function(e){if(e.lengthComputable)setBar(row,(idx*CHUNK+e.loaded)/f.size)};
  xhr.onload=function(){
    var j={}; try{j=JSON.parse(xhr.responseText)}catch(_){}
    if(!j.ok){row.className='up fail';row.querySelector('.nm').textContent+=' — '+(j.err||'failed');pump();return}
    if(last){row.className='up done';setBar(row,1);render();pump()}
    else uploadChunks(f,idx+1,row);
  };
  xhr.onerror=function(){row.className='up fail';pump()};
  xhr.send(blob);
}

function boot(){
  /* page reloaded with a live server-side session: fetch tok+roots first */
  fetch(api+'?op=whoami').then(function(r){return r.json()}).then(function(j){
    if(!j.ok){$('app').style.display='none';$('loginView').style.display='flex';return}
    TOK=j.tok; ROOTS=j.roots; $('whoami').textContent=j.user; startApp();
  }).catch(function(){$('app').style.display='none';$('loginView').style.display='flex'});
}
<?php if ($logged) echo 'boot();'; ?>

</script>
</body>
</html>
