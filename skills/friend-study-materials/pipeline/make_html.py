# -*- coding: utf-8 -*-
"""questions.json -> single-file offline quiz page (no external resources)."""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from convert import html_nodes  # noqa: E402


def table_html(rows):
    if not rows:
        return ""
    out = ['<table class="qt">']
    for i, row in enumerate(rows):
        tag = "th" if i == 0 else "td"
        out.append("<tr>" + "".join("<%s>%s</%s>" % (tag, c, tag) for c in row) + "</tr>")
    out.append("</table>")
    return "".join(out)


def build(data):
    qs = data["questions"]
    out = []
    for q in qs:
        stem = html_nodes(q["stem"])
        text = q["stem_plain"]
        opts = [{"k": o["key"], "html": html_nodes(o["nodes"])} for o in q["options"]]
        text += " " + " ".join(o["key"] + "." + plain_of(o["nodes"]) for o in q["options"])
        out.append({
            "id": q["id"], "ch": q["chapter"], "no": q["no"],
            "title": q["chapter_title"],
            "stem": stem, "table": table_html(q.get("table")),
            "opts": opts, "answer": q["answer"],
            "formula": q["formula"], "note": q.get("note") or "",
            "source": q["source"], "text": text,
        })
    return out


def plain_of(nodes):
    parts = []
    for n in nodes:
        if n["k"] == "t":
            parts.append(n["v"])
        else:
            parts.append(_tok(n["v"]))
    return "".join(parts)


def _tok(toks):
    from convert import text_of
    return text_of(toks)


CSS = r"""
:root{
  --bg:#f5f6f8; --card:#ffffff; --fg:#1b1f24; --muted:#6b7280; --line:#e4e7ec;
  --accent:#2563eb; --accent-soft:#eef4ff; --ok:#12805c; --ok-soft:#e8f6ef;
  --bad:#c0392b; --bad-soft:#fdecea; --warn:#92610a; --warn-soft:#fdf3e2;
  --radius:14px; --shadow:0 1px 2px rgba(16,24,40,.06),0 8px 24px rgba(16,24,40,.06);
}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{
  background:var(--bg); color:var(--fg);
  font:16px/1.65 -apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB",
       "Microsoft YaHei","Segoe UI",Roboto,sans-serif;
  -webkit-text-size-adjust:100%;
}
sup,sub{font-size:.72em;line-height:0}
.top{
  position:sticky; top:0; z-index:30; backdrop-filter:saturate(180%) blur(12px);
  background:rgba(245,246,248,.88); border-bottom:1px solid var(--line);
  padding:12px 18px 10px;
}
.wrap{max-width:860px;margin:0 auto}
.top .row{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.brand h1{font-size:17px;margin:0;letter-spacing:.2px}
.brand .sub{font-size:12px;color:var(--muted);display:block;margin-top:2px}
.stats{margin-left:auto;display:flex;gap:8px;flex-wrap:wrap}
.chip{
  font-size:12.5px;padding:5px 11px;border-radius:999px;background:#fff;
  border:1px solid var(--line);color:var(--muted);white-space:nowrap;
}
.chip b{color:var(--fg);font-weight:600}
.chip.ok b{color:var(--ok)}
.chip.bad b{color:var(--bad)}
.bar{padding:10px 18px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.bar select,.bar input{
  font:inherit;font-size:14px;color:var(--fg);background:#fff;border:1px solid var(--line);
  border-radius:10px;padding:8px 10px;outline:none;
}
.bar select:focus,.bar input:focus{border-color:var(--accent);box-shadow:0 0 0 3px var(--accent-soft)}
.bar input{flex:1;min-width:150px}
.seg{display:inline-flex;background:#fff;border:1px solid var(--line);border-radius:10px;overflow:hidden}
.seg button{
  font:inherit;font-size:13.5px;padding:8px 12px;border:0;background:transparent;color:var(--muted);
  cursor:pointer;white-space:nowrap;
}
.seg button+button{border-left:1px solid var(--line)}
.seg button.on{background:var(--accent);color:#fff}
.seg button .n{font-size:11.5px;opacity:.75;margin-left:3px}
.pbar{height:3px;background:transparent}
.pbar i{display:block;height:100%;width:0;background:linear-gradient(90deg,#3b82f6,#22c55e);transition:width .25s}
main{padding:16px 18px 48px}
.card{
  background:var(--card);border:1px solid var(--line);border-radius:var(--radius);
  padding:16px 18px 14px;margin:0 0 14px;box-shadow:var(--shadow);
  scroll-margin-top:120px;
}
.card .meta{display:flex;align-items:center;gap:8px;font-size:12.5px;color:var(--muted);margin-bottom:6px}
.card .meta .no{
  font-weight:700;color:var(--fg);font-size:14px;background:var(--accent-soft);
  border-radius:8px;padding:1px 8px;
}
.card .meta .tag{background:var(--warn-soft);color:var(--warn);border-radius:6px;padding:0 7px;font-weight:600}
.card .meta .src{margin-left:auto;font-size:11.5px;opacity:.75;white-space:nowrap}
.stem{font-size:16.5px;line-height:1.7;margin:2px 0 10px}
.stem .m{white-space:nowrap}
.qt{border-collapse:collapse;margin:4px 0 12px;font-size:14px}
.qt th,.qt td{border:1px solid #cfd8e3;padding:5px 10px;text-align:center}
.qt th{background:#eef2f7;font-weight:600}
.qt td:first-child,.qt th:first-child{text-align:left;background:#f8fafc}
.opt{
  display:flex;gap:10px;align-items:flex-start;width:100%;text-align:left;
  font:inherit;font-size:15.5px;line-height:1.6;color:var(--fg);
  background:#fbfcfd;border:1px solid var(--line);border-radius:11px;
  padding:10px 12px;margin:7px 0;cursor:pointer;transition:background .15s,border-color .15s;
}
.opt:hover{border-color:#b9c6d8;background:#fff}
.opt:active{transform:scale(.995)}
.opt b{
  flex:0 0 22px;height:22px;line-height:22px;text-align:center;border-radius:50%;
  background:#eceff3;color:#4b5563;font-size:13px;font-weight:700;margin-top:2px;
}
.opt .tx{flex:1}
.opt.right{background:var(--ok-soft);border-color:#9ad3ba}
.opt.right b{background:var(--ok);color:#fff}
.opt.wrong{background:var(--bad-soft);border-color:#e7a9a2}
.opt.wrong b{background:var(--bad);color:#fff}
.opt.dim{opacity:.62}
.card.done .opt{cursor:default}
.foot{margin-top:8px;border-top:1px dashed var(--line);padding-top:9px;font-size:13.5px;color:var(--muted)}
.foot .ans{color:var(--ok);font-weight:600}
.foot .note{color:var(--warn);font-size:12.5px;margin-top:4px}
.foot .act{margin-left:auto}
.foot .row2{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.mini{
  font:inherit;font-size:12.5px;color:var(--accent);background:var(--accent-soft);
  border:1px solid #cfe0ff;border-radius:8px;padding:4px 9px;cursor:pointer;
}
.mini.ghost{background:#fff;color:var(--muted);border-color:var(--line)}
.empty{text-align:center;color:var(--muted);padding:64px 16px;font-size:15px}
.empty b{display:block;font-size:17px;color:var(--fg);margin-bottom:6px}
.wronghead{display:flex;align-items:center;gap:10px;margin:2px 0 12px}
.wronghead h2{font-size:15.5px;margin:0}
.badge{
  font-size:11.5px;padding:2px 7px;border-radius:6px;background:var(--bad-soft);
  color:var(--bad);font-weight:600;
}
footer.foot2{max-width:860px;margin:0 auto;padding:0 18px 40px;color:var(--muted);font-size:12px}
@media (max-width:560px){
  .top{padding:10px 12px 8px}
  .bar{padding:8px 12px}
  main{padding:10px 12px 36px}
  .card{padding:13px 13px 11px;border-radius:12px}
  .stem{font-size:16px}
  .opt{font-size:15px;padding:11px 11px}
  .stats .chip:nth-child(3){display:none}
  .card .meta .src{display:none}
}
@media print{
  .top,.bar,.pbar,.mini,footer.foot2{display:none}
  body{background:#fff}
  .card{box-shadow:none;border-color:#ddd;page-break-inside:avoid}
  .opt{cursor:default}
}
"""

JS = r"""
(function(){
  var DATA = window.__DATA__, KEY = window.__KEY__;
  var store = load();
  var view = {ch:"all", mode:"all", q:"", wrongOnly:false};

  function load(){
    try{
      var raw = localStorage.getItem(KEY);
      if(!raw) return {v:1, answered:{}, wrong:{}};
      var o = JSON.parse(raw);
      if(!o || o.v!==1) return {v:1, answered:{}, wrong:{}};
      o.answered = o.answered||{}; o.wrong = o.wrong||{};
      return o;
    }catch(e){ return {v:1, answered:{}, wrong:{}}; }
  }
  function save(){
    try{ localStorage.setItem(KEY, JSON.stringify(store)); }catch(e){}
  }
  function $(s,r){ return (r||document).querySelector(s); }
  function el(tag, cls, html){
    var d=document.createElement(tag);
    if(cls) d.className=cls;
    if(html!=null) d.innerHTML=html;
    return d;
  }

  var Q = {}; DATA.forEach(function(q){ Q[q.id]=q; });

  function stats(){
    var a=0, ok=0;
    DATA.forEach(function(q){
      var s=store.answered[q.id];
      if(s){ a++; if(s.ok) ok++; }
    });
    var wrongN = Object.keys(store.wrong).length;
    $("#st-ans").textContent = a+" / "+DATA.length;
    $("#st-acc").textContent = a? Math.round(ok/a*100)+"%" : "—";
    $("#st-wrong").textContent = wrongN;
    $("#pbar").style.width = (a/DATA.length*100)+"%";
    $("#n-wrong").textContent = wrongN;
  }

  function cardHTML(q){
    var st = store.answered[q.id];
    var w = store.wrong[q.id];
    var h = '';
    h += '<div class="meta"><span class="no">'+q.no+'</span>';
    h += '<span>'+q.title+'</span>';
    if(q.formula) h += '<span class="tag">公式</span>';
    if(w) h += '<span class="badge">错 '+w.n+' 次</span>';
    h += '<span class="src">'+q.source+'</span></div>';
    h += '<div class="stem">'+q.stem+'</div>';
    h += q.table || '';
    q.opts.forEach(function(o){
      var cls='opt';
      if(st){
        if(o.k===q.answer) cls+=' right';
        else if(o.k===st.k) cls+=' wrong';
        else cls+=' dim';
      }
      h += '<button class="'+cls+'" data-id="'+q.id+'" data-k="'+o.k+'">'
         + '<b>'+o.k+'</b><span class="tx">'+o.html+'</span></button>';
    });
    h += '<div class="foot">';
    if(st){
      h += '<div class="row2"><span>正确答案 <span class="ans">'+q.answer+'</span>'
         + (st.ok? '　✓ 你答对了' : '　✗ 你选了 '+st.k) + '</span>';
      h += '<span class="act"><button class="mini ghost" data-act="redo" data-id="'+q.id+'">重做本题</button></span></div>';
    } else {
      h += '<div class="row2"><span>点击选项即判分</span>'
         + '<span class="act"><button class="mini ghost" data-act="peek" data-id="'+q.id+'">先看答案</button></span></div>';
    }
    if(q.note) h += '<div class="note">注：'+q.note+'</div>';
    h += '</div>';
    return h;
  }

  function matches(q){
    if(view.wrongOnly || view.mode==='wrong'){ if(!store.wrong[q.id]) return false; }
    if(view.mode==='todo' && store.answered[q.id]) return false;
    if(view.mode==='formula' && !q.formula) return false;
    if(view.ch!=='all' && String(q.ch)!==view.ch) return false;
    if(view.q){
      var s = view.q.toLowerCase();
      if(q.text.toLowerCase().indexOf(s)<0) return false;
    }
    return true;
  }

  function render(){
    var list = $("#list");
    list.innerHTML='';
    var items = DATA.filter(matches);
    stats();
    if(!items.length){
      var e = el('div','empty');
      e.innerHTML = '<b>这里暂时没有题目</b>' + (view.mode==='wrong'
        ? '还没有做错任何题，继续保持。'
        : '换个筛选条件试试。');
      list.appendChild(e);
      return;
    }
    if(view.mode==='wrong'){
      var head = el('div','wronghead');
      head.innerHTML = '<h2>错题本</h2><span class="badge">按错次排序</span>';
      list.appendChild(head);
      items = items.slice().sort(function(a,b){
        return (store.wrong[b.id].n - store.wrong[a.id].n) ||
               (store.wrong[a.id].last - store.wrong[b.id].last);
      });
    }
    var frag = document.createDocumentFragment();
    items.forEach(function(q){
      var c = el('article','card'+(store.answered[q.id]?' done':''));
      c.id = 'c-'+q.id;
      c.innerHTML = cardHTML(q);
      frag.appendChild(c);
    });
    list.appendChild(frag);
  }

  function record(q, k){
    var st = store.answered[q.id];
    if(st) return;
    var ok = (k===q.answer);
    store.answered[q.id] = {k:k, ok:ok, t:Date.now()};
    if(!ok){
      var w = store.wrong[q.id] || {n:0, last:0};
      w.n++; w.last = Date.now();
      store.wrong[q.id] = w;
    }
    save(); stats();
    var c = document.getElementById('c-'+q.id);
    if(c){ c.classList.add('done'); c.innerHTML = cardHTML(q); }
  }

  document.addEventListener('click', function(ev){
    var t = ev.target.closest ? ev.target.closest('button') : null;
    if(!t) return;
    if(t.classList.contains('opt')){
      record(Q[t.dataset.id], t.dataset.k);
      return;
    }
    var act = t.dataset.act, id = t.dataset.id;
    if(act==='redo' && id){
      delete store.answered[id]; save();
      var c = document.getElementById('c-'+id);
      if(c){ c.classList.remove('done'); c.innerHTML = cardHTML(Q[id]); }
      stats(); return;
    }
    if(act==='peek' && id){
      var q = Q[id];
      t.textContent = '答案 '+q.answer;
      t.classList.add('peeked');
      return;
    }
    if(act==='delwrong' && id){
      delete store.wrong[id]; save(); render(); return;
    }
    if(act==='reset'){
      if(confirm('确定清空全部作答记录和错题本？此操作不可恢复。')){
        store = {v:1, answered:{}, wrong:{}}; save(); render();
      }
      return;
    }
    if(act==='mode'){
      view.mode = t.dataset.mode;
      Array.prototype.forEach.call(document.querySelectorAll('.seg [data-act=mode]'), function(b){
        b.classList.toggle('on', b.dataset.mode===view.mode);
      });
      render(); window.scrollTo({top:0,behavior:'smooth'});
      return;
    }
    if(act==='mwrong'){
      view.mode = (view.mode==='wrong' ? 'all' : 'wrong');
      Array.prototype.forEach.call(document.querySelectorAll('.seg [data-act=mode]'), function(b){
        b.classList.toggle('on', b.dataset.mode===view.mode);
      });
      render(); window.scrollTo({top:0,behavior:'smooth'});
      return;
    }
  });

  $("#ch").addEventListener('change', function(){ view.ch=this.value; render(); });
  var timer=null;
  $("#q").addEventListener('input', function(){
    var v=this.value.trim(); clearTimeout(timer);
    timer=setTimeout(function(){ view.q=v; render(); }, 150);
  });

  var chapters=[];
  DATA.forEach(function(q){ if(chapters.indexOf(q.ch)<0) chapters.push(q.ch); });
  var sel=$("#ch");
  chapters.forEach(function(ch){
    var q=DATA.filter(function(x){return x.ch===ch;})[0];
    var o=document.createElement('option');
    o.value=ch; o.textContent=q.title;
    sel.appendChild(o);
  });

  render();
})();
"""

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="color-scheme" content="light">
<title>$TITLE</title>
<style>$CSS</style>
</head>
<body>
<div class="top">
  <div class="wrap">
    <div class="row">
      <div class="brand">
        <h1>$TITLE</h1>
        <span class="sub">离线刷题页 · 点击选项立即判分 · 错题本自动记录错次</span>
      </div>
      <div class="stats">
        <span class="chip">已答 <b id="st-ans">0 / 0</b></span>
        <span class="chip ok">正确率 <b id="st-acc">—</b></span>
        <span class="chip bad">错题 <b id="st-wrong">0</b></span>
      </div>
    </div>
  </div>
</div>
<div class="bar wrap">
  <select id="ch" aria-label="章节"><option value="all">全部章节</option></select>
  <div class="seg">
    <button data-act="mode" data-mode="all" class="on">全部</button>
    <button data-act="mode" data-mode="todo">未做</button>
    <button data-act="mode" data-mode="formula">公式题</button>
    <button data-act="mode" data-mode="wrong">错题本<span class="n" id="n-wrong">0</span></button>
  </div>
  <input id="q" type="search" placeholder="搜索题干 / 选项…" aria-label="搜索">
  <button class="mini ghost" data-act="reset">重置</button>
</div>
<div class="pbar"><i id="pbar"></i></div>
<main class="wrap"><div id="list"></div></main>
<footer class="foot2">共 $N 题 · 数据来自《$SOURCE》 · 记录仅保存在本机浏览器</footer>
<script>window.__DATA__ = $DATA; window.__KEY__ = "$KEY";</script>
<script>$JS</script>
</body>
</html>
"""


def main(src, out):
    data = json.load(open(src, encoding="utf-8"))
    meta = data["meta"]
    items = build(data)
    payload = json.dumps(items, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("</", "<\\/")
    fp = hashlib.sha1(payload.encode("utf-8")).hexdigest()[:8]
    # stable per deck (not per build): rebuilding after a text fix keeps the friend's progress
    key = meta.get("storage_key") or ("quiz_%s_%d_v1" % (
        hashlib.sha1(meta["title"].encode("utf-8")).hexdigest()[:6], meta["total"]))
    page = (HTML.replace("$CSS", CSS).replace("$JS", JS)
            .replace("$TITLE", meta["title"]).replace("$DATA", payload)
            .replace("$KEY", key).replace("$N", str(meta["total"]))
            .replace("$SOURCE", meta["source_doc"]))
    with open(out, "w", encoding="utf-8") as f:
        f.write(page)
    print("wrote", out, os.path.getsize(out), "bytes; key", key)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
