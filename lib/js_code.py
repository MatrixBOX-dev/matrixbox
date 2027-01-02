"""JavaScript of the MatrixBox web pages, as string constants. web_interface.py puts them into
the pages. Copied from web_interface.py without changes; SHELL_JS has a {frag} placeholder
that web_interface.py fills in. DOWNLOAD_JS_n are the pieces of the Apps page script
between its dynamic values."""

_WIFI_NAV_JS = """
(function(){
  var ss=document.getElementById('nav-ssid'); if(!ss) return;
  var man=document.getElementById('nav-ssid-manual'), pw=document.getElementById('nav-password');
  var rs=document.getElementById('nav-rescan'), cn=document.getElementById('nav-connect');
  function sendSSID(v,ch){fetch('/system/wifi/ssid?v='+encodeURIComponent(v)+'&channel='+(ch||''),{method:'POST'});}
  function applySel(){
    if(ss.value==='__manual__'){man.style.display='block';return;}
    man.style.display='none';
    sendSSID(ss.value, ss.options[ss.selectedIndex].getAttribute('data-ch'));
  }
  ss.addEventListener('change',applySel);
  man.addEventListener('blur',function(){if(man.value)sendSSID(man.value,'');});
  pw.addEventListener('blur',function(){if(pw.value)fetch('/system/wifi/password?v='+encodeURIComponent(pw.value),{method:'POST'});});
  rs.addEventListener('click',function(){
    var cur=ss.value==='__manual__'?man.value:ss.value;
    rs.disabled=true;
    fetch('/system/wifi/scan?current='+encodeURIComponent(cur)).then(function(r){return r.text();})
      .then(function(h){ss.innerHTML=h;applySel();}).finally(function(){rs.disabled=false;});
  });
  cn.addEventListener('click',function(){
    cn.disabled=true;
    fetch('/system/wifi/connect').then(function(){location.reload();}).catch(function(){cn.disabled=false;});
  });
})();
"""

# (The route answers with a redirect to the settings page, which the board should not have to
# build here: "manual" leaves it unfollowed.)
_THEME_JS = """<script>function _theme(d){var h=document.documentElement;if(h.classList.contains('dark')==!!d)return;h.classList.toggle('dark',!!d);fetch('/system/darkmode?set='+d,{redirect:'manual'}).catch(function(){})}</script>"""

DOWNLOAD_JS_0 = """
function _rowRefresh(row,app){
    fetch('/f/app_row?app='+encodeURIComponent(app)).then(function(r){if(!r.ok)throw new Error('row');return r.text()}).then(function(h){
        var t=document.createElement('div');t.innerHTML=h;var n=t.firstElementChild;
        if(!n||!row.parentNode)throw new Error('row');
        row.parentNode.replaceChild(n,row);_run(n);_szShow();
        // The Storage bar too (a delete gave space back); the size notes are checked against it again.
        fetch('/f/storage').then(function(r){if(!r.ok)throw 0;return r.text()}).then(function(h){
            var b=document.getElementById('storage-free'),t=document.createElement('div');t.innerHTML=h;
            if(b&&t.firstElementChild){b.parentNode.replaceChild(t.firstElementChild,b);_szShow()}
        }).catch(function(){});
    }).catch(function(){nav('/f/download')});
}
function _busyWait(url,btn){
    var row=btn.closest?btn.closest('.download-item'):null;
    // The button keeps its size while it works: a ring turns where the icon was.
    var old=btn.innerHTML,bw=btn.style.width,bh=btn.style.height,r=btn.getBoundingClientRect();btn.style.width=r.width+'px';btn.style.height=r.height+'px';btn.disabled=true;btn.innerHTML='<span class="btn-spin"></span>';
    var w=document.createElement('div');w.className='busy-warn';w.textContent='\\u26A0 Writing to disk \\u2014 do not turn off!';document.body.appendChild(w);
    var warn=w.textContent;
    function fail(){w.remove();btn.innerHTML=old;btn.style.width=bw;btn.style.height=bh;btn.disabled=false}
    // After an install the whole page loads again (new version, notes, buttons); after a delete only its row.
    function done(){w.remove();var m=/[?&](install|delete)=([^&]+)/.exec(url);if(m&&m[1]==='delete'&&row&&row.parentNode){_rowRefresh(row,decodeURIComponent(m[2]))}else nav('/f/download')}
    // A running app is closed first (installing needs the start page). It is not started again: the
    // board stays on the start page (a started app takes over the board, and the page would wait for ever).
    // After a system update the board restarts by itself: the page waits for it and reloads.
    function askRestart(){
        w.remove();
        if(confirm('Restart the board now to use the new system?')){fetch('/system/reset',{method:'POST'}).then(function(){},function(){});_waitRestart()}
        else done();
    }
    function act(was){
        w.textContent=warn;
        var inst=/[?&]install=/.test(url),sep=url.indexOf('?')<0?'?':'&';
        function after(){
            if(url.indexOf('install=system')>=0)askRestart();
            else done();
        }
        if(!inst){fetch(url,{method:"POST"}).then(after).catch(fail);return}
        // One request: the board then downloads and writes by itself (lib/updater.py), also when this
        // page is closed or the phone sleeps. The page only asks how far it is. The board does not
        // answer while it works, so no answer means: ask again (about ten minutes long).
        var lost=0;
        function ask(){
            var c=window.AbortController?new AbortController():null,t=setTimeout(function(){if(c)c.abort()},5000);
            fetch('/system/update',c?{cache:'no-store',signal:c.signal}:{cache:'no-store'}).then(function(r){if(!r.ok||r.redirected)throw 0;return r.json()}).then(function(s){
                clearTimeout(t);lost=0;
                // "mem": the board's memory was too full for a download. It restarts and installs by itself.
                if(s.mem){w.remove();_waitInstall();return}
                if(s.busy){setTimeout(ask,2000);return}
                if(s.failed.length){if(s.error)_toast(s.error,'error');done();return}
                if(s.done.length)after();else done();
            }).catch(function(){clearTimeout(t);if(++lost>=150)fail();else setTimeout(ask,2000)});
        }
        fetch(url+sep+'phase=start',{method:"POST"}).then(function(r){return r.text()}).then(function(t){
            if(t==='started'){setTimeout(ask,2000);return}
            if(t==='busy')_toast('The board is already installing something. Try again when it is done.','error');
            else if(window._pf)_pf();
            fail();
        }).catch(fail);
    }
    if(window._whenHome)_whenHome(act,fail,function(a){w.textContent='Closing '+a+'...'});else act('');}
// The board restarts, installs by itself (lib/updater.py) and, after a system update, restarts once more.
// The page waits until the board is back and no longer updating, then loads again.
function _waitInstall(){
    var b=document.createElement('div');
    b.style.cssText='position:fixed;top:52px;left:0;right:0;background:#ff8a1f;color:#000;text-align:center;font-weight:700;font-size:.86rem;padding:10px;z-index:200';
    b.textContent='The board restarts to free memory, then installs by itself. This page reloads when it is done.';
    document.body.appendChild(b);
    var n=0,back=false,idle=0;
    function again(){if(++n>=200)location.reload();else setTimeout(p,2000)}
    function p(){_state().then(function(s){
        if(s.boot!==_BOOT)back=true;
        if(back&&!s.updating&&!s.restart){if(++idle>=3){location.reload();return}}else idle=0;
        again();
    },function(){idle=0;again()})}
    setTimeout(p,3000);
}
function installthirdparty(app,e){_busyWait("/?install="+encodeURIComponent(app)+"&third_party=1",e.currentTarget)}
function _sdIcon(v){
    var e=v.emoji||'',i=v.icon,n;
    if(e){n=document.createElement('span');n.style.cssText='font-size:.95rem;margin-right:5px;flex-shrink:0';n.textContent=e;return n;}
    if(typeof i!=='string'||!i)return null;
    if(i.charAt(0)==='<'){n=document.createElement('div');n.style.cssText='width:20px;height:20px;flex-shrink:0;margin-right:6px;border-radius:4px;overflow:hidden';n.innerHTML=i.replace('<svg ','<svg width="100%" height="100%" ');return n;}
    n=document.createElement('img');n.src='data:'+(i.indexOf('/9j/')===0?'image/jpeg':'image/png')+';base64,'+i;n.width=20;n.height=20;
    n.style.cssText='width:20px;height:20px;border-radius:4px;object-fit:cover;flex-shrink:0;margin-right:6px;vertical-align:middle';return n;
}
function _sdApply(a,v){
    var ic=document.getElementById('ic-'+a),dt=document.getElementById('dt-'+a);
    if(!ic||!dt||!v||typeof v!=='object')return;
    var n=_sdIcon(v),p,c,k;
    ic.textContent='';
    dt.textContent='';
    if(v.description){p=document.createElement('div');p.style.cssText='font-size:.75rem;color:var(--muted);margin-top:3px';p.textContent=v.description;dt.appendChild(p);}
    // every version up to data-ver (the newest, or the update waiting), newest first
    var hi=parseFloat(dt.getAttribute('data-ver')),lo=parseFloat(dt.getAttribute('data-from')),list=[],f,j,shown=1;
    for(k in v){if(k.charAt(0)==='v'&&Array.isArray(v[k])&&v[k].length){f=parseFloat(k.slice(1));if(!isNaN(f)&&(isNaN(hi)||f<=hi))list.push([f,k.slice(1),v[k]]);}}
    list.sort(function(a,b){return b[0]-a[0]});
    // Shown: every version an update waiting brings (newer than data-from), else only the newest.
    // The older ones fold away so a long history stays short.
    if(!isNaN(lo)){shown=0;for(j=0;j<list.length;j++)if(list[j][0]>lo)shown++;shown=Math.max(1,shown);}
    var more=null,ul,li,s,folded=list.length-shown;
    if(folded>0){
        more=document.createElement('details');more.className='ver-more';
        s=document.createElement('summary');s.innerHTML='<span class="caret">&#x25BE;</span>';
        s.appendChild(document.createTextNode(folded===1?'1 earlier version':folded+' earlier versions'));
        more.appendChild(s);
    }
    for(j=0;j<list.length;j++){
        c=list[j][2];
        // each version is folded: a click on its number opens what changed in it
        p=document.createElement('details');p.className='ver-notes';
        s=document.createElement('summary');s.className='ver-label';s.title='What changed';s.textContent='v'+list[j][1];
        s.insertAdjacentHTML('beforeend','<span class="caret">&#x25BE;</span>');p.appendChild(s);
        ul=document.createElement('ul');
        for(k=0;k<c.length;k++){li=document.createElement('li');li.textContent=c[k];ul.appendChild(li);}
        p.appendChild(ul);
        (j<shown?dt:more).appendChild(p);
    }
    if(more)dt.appendChild(more);
}
function _sdStart(){
    _szShow();
    var m=document.getElementById('sd-pending');
    if(!m)return;
    var apps=JSON.parse(m.getAttribute('data-apps'));
    m.removeAttribute('id');
    _sdRun(m.getAttribute('data-base'),m.getAttribute('data-apps-base'),apps);
}
function _sdRun(base,appsBase,apps){
    var miss=[];
    function get(u){return fetch(u).then(function(r){
        if(r.status===404)return null;
        if(!r.ok)throw new Error(r.status);
        return r.text().then(function(t){try{return JSON.parse(t)}catch(e){return null}});
    });}
    function slow(i){
        if(i>=miss.length)return;
        if(!document.getElementById('dt-'+miss[i]))return;
        get('/f/store-detail?app='+encodeURIComponent(miss[i])).then(function(d){_sdApply(miss[i],d)}).catch(function(){}).then(function(){slow(i+1)});
    }
    Promise.all(apps.map(function(x){
        return get((x[0]==='system'?base:appsBase+x[0]+'/')+'v'+x[1]).then(function(d){_sdApply(x[0],d)}).catch(function(){miss.push(x[0])});
    })).then(function(){slow(0)});
}
// GitHub is asked by the browser, not by the board: while the board downloads, it answers nothing
// else (up to a minute on a weak WiFi signal). The board only downloads when the browser cannot.
var _GH_STORE="""

DOWNLOAD_JS_0A = """,_GH_APPS_API="""

DOWNLOAD_JS_1 = """,_GH_TP_API="""

DOWNLOAD_JS_2 = """,_GH_TP_RAW="""

DOWNLOAD_JS_3 = """;
function _gh(u,asText,hdr){
    var c=window.AbortController?new AbortController():null,t=setTimeout(function(){if(c)c.abort()},8000),o={};
    if(c)o.signal=c.signal;if(hdr)o.headers=hdr;
    return fetch(u,o).then(function(r){
        if(!r.ok)throw new Error('HTTP '+r.status);
        return asText?r.text():r.json();
    }).then(function(d){clearTimeout(t);return d},function(e){clearTimeout(t);throw e});
}
function _ghSnapshot(api,branch){
    // The file list of one snapshot (commit id) of a repository's branch (main if not given), so
    // every download is the same version. Without the id the list of the branch itself.
    var sha='';branch=branch||'main';
    return _gh(api+'/commits/'+branch,true,{'Accept':'application/vnd.github.sha'}).then(function(s){
        s=(s||'').trim();if(/^[0-9a-f]{40}$/.test(s))sha=s;
    },function(){}).then(function(){
        return _gh(sha?api+'/git/trees/'+sha+'?recursive=1':api+'/git/trees/'+branch+'?recursive=1');
    }).then(function(d){
        var p=[],i;
        if(!d||!d.tree||!d.tree.length)throw new Error('no file list');
        for(i=0;i<d.tree.length;i++){if(d.tree[i].type==='blob')p.push(d.tree[i].path);}
        return {sha:sha,paths:p};
    });
}
function _storeFromGitHub(){
    if(!_GH_STORE||!_GH_APPS_API)return Promise.reject(new Error('no GitHub address'));
    // The system (root files and lib) comes from the main repository, the apps from their own one.
    // The apps: from the branch in their address (the slim "dist" copy), else from main.
    var sys,apps,aapi=_GH_APPS_API.split('/git/trees/'),abr=(aapi[1]||'main').split('?')[0];
    return _ghSnapshot(_GH_STORE.split('/git/trees/')[0]).then(function(s){
        sys=s;return _ghSnapshot(aapi[0],abr).then(function(a){a.branch=abr;return a},function(){
            return _ghSnapshot(aapi[0],'main').then(function(a){a.branch='main';return a});});
    }).then(function(a){
        apps=a;
        var p=[],i,x;
        for(i=0;i<sys.paths.length;i++){x=sys.paths[i];if(x.indexOf('/')<0||/^lib\//.test(x))p.push(x);}
        if(!p.length)throw new Error('no files');
        return fetch('/f/store',{method:'POST',body:JSON.stringify({sha:sys.sha,paths:p,apps_sha:apps.sha,apps_paths:apps.paths,apps_branch:apps.branch})});
    }).then(function(r){if(!r.ok)throw new Error('board refused the list');return r;});
}
// The list data.t-skylt.se keeps (made every 5 minutes from GitHub): GitHub answers only 60
// questions an hour per internet connection, shared by every board and phone there. Only for the
// standard repositories; "Update list" (force) and other repositories ask GitHub itself.
var _SERVER_LIST='https://data.t-skylt.se/appstore/latest';
function _stdStore(){
    return (_GH_STORE||'').toLowerCase().indexOf('/repos/matrixbox-dev/matrixbox/git/trees/')>0
        &&(_GH_APPS_API||'').toLowerCase().indexOf('/repos/matrixbox-dev/matrixbox-apps/git/trees/dist')>0;
}
function _storeFromServer(force){
    if(force||!_stdStore())return Promise.reject(new Error('not the standard list'));
    return _gh(_SERVER_LIST).then(function(d){
        if(!d||!d.system||!d.apps||!d.system.paths||!d.system.paths.length)throw new Error('no list');
        return fetch('/f/store',{method:'POST',body:JSON.stringify({sha:d.system.sha,paths:d.system.paths,apps_sha:d.apps.sha,apps_paths:d.apps.paths,apps_branch:d.apps.branch})});
    }).then(function(r){if(!r.ok)throw new Error('board refused the list');return r;});
}
// About how much room each app takes, from the list data.t-skylt.se keeps (the sizes of the slim
// copies the boards get), shown in its row before it is installed or updated. Only the browser
// asks; nothing when the list cannot be read. An install needs the app's size plus a little
// (files take whole 512-byte blocks), as the phone app counts it.
var _SZ=null;
function _szFmt(n){var k=n/1024;return k<1000?Math.max(1,Math.round(k))+' KB':(k/1024).toFixed(1)+' MB';}
function _szShow(){
    if(_SZ===null){_SZ=false;if(!_stdStore())return;_gh(_SERVER_LIST).then(function(d){
        var m={},i,c=(d&&d.catalog)||[];
        for(i=0;i<c.length;i++)if(c[i].size)m[c[i].name]=c[i].size;
        if(d&&d.system&&d.system.size)m.system=d.system.size;
        _SZ=m;_szShow();
    },function(){});return;}
    if(!_SZ)return;
    var bar=document.getElementById('storage-free'),free=bar?+bar.getAttribute('data-free'):NaN;
    Object.keys(_SZ).forEach(function(a){
        var dt=document.getElementById('dt-'+a),row=dt&&dt.parentNode,nm=row&&row.querySelector('.download-name'),box,old,s,n,t;
        if(!nm)return;
        old=row.querySelector('.sz-est');if(old)old.parentNode.removeChild(old);
        n=nm.classList.contains('not-installed');
        // installed apps already show their size: only an update waiting gets its new size
        if(!n&&!row.querySelector('.btn-update'))return;
        t=(n?'About ':'Update: about ')+_szFmt(_SZ[a]);
        s=document.createElement('div');s.className='sz-est';s.style.cssText='font-size:.7rem;color:var(--muted);margin-top:1px';
        if(n&&!isNaN(free)&&_SZ[a]*1.05+2048>free){t+=' – more than the '+_szFmt(free)+' free';s.style.color='#ff7777';}
        s.textContent=t;
        box=nm.parentNode.parentNode;box.appendChild(s);
    });
}
function _loadStore(force){
    var box=document.getElementById('store-list');
    if(!box)return;
    box.innerHTML='<div style="display:flex;justify-content:center;align-items:center;gap:10px;padding:24px 0;color:var(--muted);font-size:.85rem"><span style="display:inline-block;width:18px;height:18px;border:2px solid var(--surface3);border-top-color:var(--accent);border-radius:50%;animation:spin .6s linear infinite"></span>Loading apps...</div>';
    _storeFromServer(force).catch(_storeFromGitHub).catch(function(){return fetch('/f/store'+(force?'?reload=1':''));})
    .then(function(r){return r.text().then(function(h){if(!r.ok)throw new Error(h);return h;})})
    .then(function(h){if(!document.body.contains(box))return;box.innerHTML=h;_run(box);_sdStart();})
    .catch(function(){if(!document.body.contains(box))return;box.innerHTML='<div style="text-align:center;padding:16px"><p style="color:#ff7777;margin-bottom:12px">Store loading failed. Check your connection and try again.</p><button class="btn btn-sm btn-warning" onclick="_loadStore(true)">Try again</button></div>';});
}
function _thirdPartyFromGitHub(){
    var ok=/^[A-Za-z0-9_-]+$/;
    return _gh(_GH_TP_API).then(function(d){
        var names=[],i,p;
        if(!d||!d.tree)throw new Error('no file list');
        for(i=0;i<d.tree.length;i++){p=d.tree[i].path.split('/');if(d.tree[i].type==='blob'&&p.length===2&&p[1]==='__init__.py'&&ok.test(p[0])&&names.indexOf(p[0])<0)names.push(p[0]);}
        names.sort();
        return Promise.all(names.map(function(a){
            return _gh(_GH_TP_RAW+a+'/__init__.py',true).then(function(src){
                var m={},re=/^[ \\t]*(_RAW|_API|_PREFIX)[^"\\n]*"([^"]*)"/gm,q;
                while((q=re.exec(src)))m[q[1]]=q[2];
                if(!m._RAW||!m._API||!m._PREFIX)throw new Error('no source');
                return _gh(m._API).then(function(t){
                    var vf='',j,rel;
                    for(j=0;j<t.tree.length;j++){
                        if(t.tree[j].type!=='blob'||t.tree[j].path.indexOf(m._PREFIX)!==0)continue;
                        rel=t.tree[j].path.slice(m._PREFIX.length);
                        if(/^v[0-9]/.test(rel)&&rel>vf)vf=rel;
                    }
                    if(!vf)return [a,'',{}];
                    return _gh(m._RAW+m._PREFIX+vf).then(function(v){
                        var o={};
                        if(v&&v.description)o.description=v.description;
                        if(v&&v[vf])o[vf]=v[vf];
                        return [a,vf.slice(1),o];
                    });
                });
            }).catch(function(){return [a,'',{}];});
        }));
    }).then(function(rows){return fetch('/f/third-party',{method:'POST',body:JSON.stringify(rows)});})
    .then(function(r){if(!r.ok)throw new Error('board refused the list');return r;});
}
function _loadThirdPartyApps(btn){
    var box=document.getElementById('third-party-content');
    btn.disabled=true;btn.textContent='Loading...';
    _thirdPartyFromGitHub().catch(function(){return fetch('/f/third-party');})
    .then(function(r){return r.text().then(function(h){if(!r.ok)throw new Error(h);return h;})})
    .then(function(h){box.innerHTML=h;_run(box);})
    .catch(function(){box.innerHTML='<p style="color:#ff7777;margin:8px 0">3rd party apps failed to load.</p><button class="btn btn-sm btn-warning" onclick="_loadThirdPartyApps(this)">Try again</button>';});
}
function _loadThirdPartyReadme(){
    var notice=document.getElementById('third-party-readme');
    if(!notice)return;
    notice.textContent='Loading notice...';
    _gh(_GH_TP_RAW+'README.md',true).catch(function(){
        return fetch('/f/third-party-readme').then(function(r){
            return r.text().then(function(text){if(!r.ok)throw new Error(text);return text;});
        });
    }).then(function(text){notice.textContent=text.trim().split(/\\n\\s*\\n/).map(function(p){return p.replace(/\\s+/g,' ')}).join('\\n\\n');})
    .catch(function(){
        notice.innerHTML='Notice could not be loaded. <button class="btn btn-sm btn-warning" onclick="_loadThirdPartyReadme()">Try again</button>';
    });
}
"""

DOWNLOAD_JS_4 = """_loadThirdPartyReadme();
"""

SHELL_JS = """
function _run(c){var sc=c.querySelectorAll('script');for(var i=0;i<sc.length;i++){var n=document.createElement('script');n.textContent=sc[i].textContent;document.head.appendChild(n)}}
function nav(u){var c=document.getElementById('content');c.innerHTML='<div style="display:flex;justify-content:center;padding:60px 0"><span style="display:inline-block;width:28px;height:28px;border:3px solid var(--surface3);border-top-color:var(--accent);border-radius:50%;animation:spin .6s linear infinite"></span></div>';fetch(u).then(function(r){return r.text()}).then(function(h){c.innerHTML=h;_run(c);var p=u.replace('/f/apps','/').replace('/f/','/');history.pushState({f:u},'',p);window.scrollTo(0,0)})}
window.addEventListener('popstate',function(e){var u=e.state&&e.state.f||'{frag}';fetch(u).then(function(r){return r.text()}).then(function(h){var c=document.getElementById('content');c.innerHTML=h;_run(c)})});
history.replaceState({f:'{frag}'},'');
function sav(e){e.preventDefault();var b=new URLSearchParams(new FormData(e.target)).toString();fetch('/system/settings',{method:'POST',body:b,headers:{'Content-Type':'application/x-www-form-urlencoded'}}).then(function(){nav('/f/apps')})}
"""
