/* 北交所研究台 · 旧版辅助保护脚本（桌面端原生页签版本）
   盘中参谋已直接嵌入旧版顶栏的「盘中参谋」页签，不再使用弹窗、遮罩或关闭按钮。
   本脚本负责两件事：
   1) 把原研究台的置顶名单 bse.top.v1 同步给盘中参谋（优先 postMessage 发给同页 iframe，
      绕开 Chrome/Electron 对 http 公网地址→127.0.0.1 的 Private Network Access 拦截；
      本地 file/loopback 页面没有 iframe 时才退回 JSONP）。
   2) 盘前开关过期时在旧版外围因子面板加历史记录标注，不修改原数据。 */
(function(){
  'use strict';
  if(window.__advisorBridgeLoaded) return;
  window.__advisorBridgeLoaded=true;
  var nativeShell=!!(window.BseNative && window.BseNative.notify); /* 手机原生壳：跳过桌面旧面板标注，但自选/置顶同步照跑 */
  var ADVISOR='http://127.0.0.1:8790';
  var lastPinnedSig=null;   /* null 表示本次页面生命周期还没成功同步过；空名单也要同步，才能清掉服务端旧名单 */
  var seq=0, pending={id:0,sig:null,at:0};

  function cleanTop(){
    try{
      var raw=localStorage.getItem('bse.top.v1'); if(raw===null||raw===undefined) return null;
      var arr=JSON.parse(raw); if(!Array.isArray(arr)) return null;
      var seen={},codes=[];
      arr.forEach(function(c){ c=String(c||'').replace(/^bj/i,''); if(/^92\d{4}$/.test(c)&&!seen[c]){ seen[c]=1; codes.push(c); } });
      if(codes.length>40) codes=codes.slice(0,40);
      return codes;
    }catch(e){ return null; }
  }
  function advisorFrame(){
    var f=document.getElementById('advisorInlineFrame');
    if(f&&f.contentWindow) return f;
    var list=document.querySelectorAll('iframe');
    for(var i=0;i<list.length;i++){ try{ if(/127\.0\.0\.1:8790|localhost:8790/.test(list[i].src||'')) return list[i]; }catch(e){} }
    return null;
  }
  function sendJsonp(sig){
    try{
      if(!(location.protocol==='file:'||location.hostname==='127.0.0.1'||location.hostname==='localhost')) return;
      var el=document.createElement('script'); el.charset='utf-8';
      el.src=ADVISOR+'/api/pinned.js?source=desktop-bse.top.v1&codes='+encodeURIComponent(sig)+'&_='+Date.now();
      el.onload=function(){ lastPinnedSig=sig; pending.sig=null; el.remove(); };
      el.onerror=function(){ try{ el.remove(); }catch(e){} };
      (document.head||document.documentElement).appendChild(el);
    }catch(e){}
  }
  function syncPinned(){
    try{
      var codes=cleanTop(); if(codes===null) return;
      var sig=codes.join(',');
      if(sig===lastPinnedSig) return;
      var now=Date.now();
      var frame=advisorFrame();
      if(frame){
        if(pending.sig!==sig || now-(pending.at||0)>1200){
          seq++; pending={id:seq,sig:sig,at:now};
          try{ frame.contentWindow.postMessage({type:'bse-pinned-sync',id:pending.id,sig:sig,source:'desktop-bse.top.v1',codes:codes},'*'); }catch(e){}
        }
        return;
      }
      /* 没有 iframe（或 iframe 还没建好）：本地安全上下文用 JSONP 兜底；公网 http 源被 PNA 拦截，等 iframe 出现再发 */
      if(now-(pending.at||0)>2500){ pending={id:0,sig:sig,at:now}; sendJsonp(sig); }
    }catch(e){}
  }
  window.addEventListener('message',function(ev){
    try{
      var d=ev.data||{}; if(!d||d.type!=='bse-pinned-ack') return;
      var frame=advisorFrame(); if(frame&&ev.source!==frame.contentWindow) return;
      if(pending.id&&d.id&&d.id!==pending.id) return; /* 旧请求的回执不覆盖新名单 */
      window.__advisorPinnedAck=d;
      if(d.ok){ lastPinnedSig=(d.sig!==undefined?String(d.sig):(pending.sig||'')); pending.sig=null; }
    }catch(e){}
  });
  window.addEventListener('storage',function(e){ if(e&&e.key==='bse.top.v1') syncPinned(); });

  function guardMacro(){
    var boxes=document.querySelectorAll('.mc-box');
    for(var i=0;i<boxes.length;i++){
      var box=boxes[i], dateEl=box.querySelector('.mc-date'); if(!dateEl) continue;
      var txt=dateEl.textContent||''; var m=txt.match(/(\d{4})-(\d{2})-(\d{2})\s+(\d{2}):(\d{2})/); if(!m) continue;
      var updated=new Date(+m[1],+m[2]-1,+m[3],+m[4],+m[5]);
      var now=new Date(); var ymdr=function(d){return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');};
      /* v109：盘前开关是“今天能不能开仓”的全天风险开关，同日任意时段生成都算有效（含 09:20~14:30 盘前补跑）；跨日才算过期 */
      var validSameDay=ymdr(updated)===ymdr(now);
      if(validSameDay){
        if(box.dataset.adviserStale==='1'){ delete box.dataset.adviserStale; box.classList.remove('mc-stale'); var tag0=box.querySelector('.macro-stale-tag'); if(tag0)tag0.remove(); }
        continue;
      }
      if(box.dataset.adviserStale==='1') continue;
      box.dataset.adviserStale='1'; box.classList.add('mc-stale');
      var badges=box.querySelectorAll('.mc-badge');
      for(var j=0;j<badges.length;j++){
        if(/可开新仓|暂停新开仓|盘前/.test(badges[j].textContent||'')){
          badges[j].classList.remove('ok'); badges[j].classList.add('warn'); badges[j].textContent='盘前评估已过期 · 仅历史记录';
        }
      }
      if(dateEl.parentNode&&!dateEl.parentNode.querySelector('.macro-stale-tag')){
        var s=document.createElement('span'); s.className='macro-stale-tag'; s.textContent='非有效时段'; dateEl.parentNode.appendChild(s);
      }
    }
  }
  /* v108：自选名单（bse.watch）实时同步给盘中参谋——以前只同步置顶，加/删自选要整页重开才生效 */
  var lastWatchSig=null, watchSends=0, lastWatchAck=null;
  function readArr(key){
    try{ var raw=localStorage.getItem(key); if(raw===null||raw===undefined) return null; var a=JSON.parse(raw); return Array.isArray(a)?a:null; }catch(e){ return null; }
  }
  function cleanCodes(arr){
    var seen={}, out=[];
    (arr||[]).forEach(function(c){ c=String(c||'').replace(/^bj/i,''); if(/^92\d{4}$/.test(c)&&!seen[c]){ seen[c]=1; out.push(c); } });
    return out.slice(0,40);
  }
  function syncWatch(){
    try{
      var list=cleanCodes(readArr('bse.watch')); if(list===null) return;
      var top=cleanCodes(readArr('bse.top.v1'));
      var alerts=null;
      try{ var pd=JSON.parse(localStorage.getItem('bse.pd.cloud.v1')||'null'); if(pd&&Array.isArray(pd.list)) alerts=pd.list; }catch(e){}
      var sig=list.join(',')+'|'+(top===null?'':top.join(','))+'|'+(alerts?alerts.length:'-');
      if(sig===lastWatchSig) return;
      var frame=advisorFrame(); if(!frame||!frame.contentWindow) return;
      try{ frame.contentWindow.postMessage({ type:'bse-watch-sync', list:list, top:(top===null?undefined:top), alerts:alerts, sig:sig, at:Date.now(), source:'desktop-bse.watch' }, '*'); }catch(e){}
      lastWatchSig=sig; watchSends++;
    }catch(e){}
  }
  window.__advisorWatchSync={ sends:function(){return watchSends;}, lastAck:function(){return lastWatchAck;}, sig:function(){return lastWatchSig;}, run:syncWatch, reset:function(){ lastWatchSig=null; } };
  window.addEventListener('message',function(ev){
    try{
      var d=ev.data||{}; if(!d||d.type!=='bse-watch-ack') return;
      lastWatchAck=d; window.__advisorWatchAck=d;
    }catch(e){}
  });
  window.addEventListener('storage',function(e){
    if(!e||!e.key) return;
    if(e.key==='bse.watch'||e.key==='bse.top.v1'||e.key==='bse.pd.cloud.v1') syncWatch();
  });
  /* iframe 重建（srcdoc 重新注入 / 服务重启）后要重发一遍，否则新页面拿不到当前名单 */
  (function watchFrameBind(){
    var f=document.getElementById('advisorInlineFrame');
    if(f){ f.addEventListener('load',function(){ lastWatchSig=null; setTimeout(syncWatch,300); }); return; }
    setTimeout(watchFrameBind,1500);
  })();
  function boot(){
    if(!document.getElementById('advisor-legacy-guard-css')){
      var css=document.createElement('style'); css.id='advisor-legacy-guard-css';
      css.textContent='.macro-stale-tag{display:inline-block;margin-left:6px;padding:1px 6px;border-radius:5px;font-size:11px;font-weight:700;color:#b42318;background:#fff0ee;border:1px solid #fecaca}.mc-stale{opacity:.62;filter:grayscale(.25)}';
      (document.head||document.documentElement).appendChild(css);
    }
    if(!nativeShell){ guardMacro(); setInterval(guardMacro,3000); }
    syncPinned(); setInterval(syncPinned,2000);
    syncWatch(); setInterval(syncWatch,1500);   /* v108：自选增删 1.5 秒一轮，交互后最迟 1.5 秒内到盘中参谋 */
    window.addEventListener('focus',function(){ syncPinned(); syncWatch(); });
    document.addEventListener('visibilitychange',function(){ if(!document.hidden){ syncPinned(); syncWatch(); } });
  }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',boot); else boot();
})();
