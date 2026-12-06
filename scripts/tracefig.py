#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TraceFig v0.2.0-native-svg CLI: ingest, build, edit (+ aliases)."""
import sys;sys.dont_write_bytecode=True;import hashlib,io,os,re,shutil,tempfile,time,traceback;HERE=os.path.dirname(os.path.abspath(__file__))
_A,_B,_C,_D,_E,_F,_G,_H,_I,_q0,_q1,_q2,_q3,_q4,_q5,_q6,_q7,_q8,_q9,_q10,_q11,_q12,_q13,_q14,_q15,_q16,_q17,_q18=dict,list,str,len,sorted,round,int,float,enumerate,'complete','plotted_equals_source','manifest.json','-before-after.png','generation','endpoint_proof','status','edited','max_requests_seen','dom_audit','source','smallest_text_pt','exceptions','unchanged_bytes','result.json','build_history','.edit.json','answer now (%s) - no further commands','issues'
if HERE not in sys.path:sys.path.insert(0,HERE)
import tf_ingest as _ti,tf_out as _to,tf_chart as _tc,tf_edit as _te;VERSION=SKILL_VERSION="0.2.0";CMD_SEC=_H(os.environ.get("TRACEFIG_COMMAND_SECONDS")or 40.);_op,_isf,_isd,_jn,_bn,_is,_rm=os.path,os.path.isfile,os.path.isdir,os.path.join,os.path.basename,isinstance,os.remove;_ls=lambda d:_E(os.listdir(d))if _isd(d)else[]
_md=lambda d:os.makedirs(d,exist_ok=True);_PR,_XR=re.compile(r"^(.+?)\.part(\d+)\.svg$",re.I),re.compile(r"\.(tiff?|jpe?g|eps)\b",re.I);_XMR,_SVR=re.compile(r"^\s*(?:<\?xml\b[^>]*\?>\s*|<!DOCTYPE\b[^>]*>\s*)*",re.I|re.S),re.compile(r"<svg\b([^>]*)>",re.I|re.S);_QF=("--show","--grep","--svg","--pdf-page","--table")
_DAK=("overlaps","text_stroke","node_overlaps","clipped","small_text","port_gaps","tbar_issues","polygons","rev_arrows","pipe_box","phantom_legend","bad_paths");_DF="Arial, Helvetica, 'Liberation Sans', 'Noto Sans', 'Noto Sans CJK SC', 'Microsoft YaHei', 'DejaVu Sans', sans-serif";_SR={_q0:3,"partial":2,"needs_confirmation":1}
_safe=lambda t,d="figure":re.sub(r"[^A-Za-z0-9._-]+","-",_C(t or"")).strip("-.")[:60]or d;_sl=lambda s:_C(s).replace("\\","/");_px=lambda s=None:"%s %s"%((s or{}).get("interpreter")or"python3",_sl(_jn(HERE,"tracefig.py")));_jd=lambda fp:(lambda v:v if _is(v,_A)else{})(_ti.load_json(fp,{}))if(fp and _isf(fp))else{};_wd=lambda p,sub:_jn(p.work_dir,sub)
_sd=lambda d,k,v:d.setdefault(k,v);_load=lambda p:(_ti.load_state(p),(lambda r:_ti.Units(r)if _is(r,_A)else _ti.Units())(_ti.load_json(p.units_json,None)));_cnt=lambda d,k:_D(d[k])if _is((d or{}).get(k),(_B,tuple))else _G((d or{}).get(k)or 0)
_score_tuple=lambda s,mp,db,cf:(_SR.get(_C(s or"").lower(),0),_G(mp is None or _H(mp)>=5.9999),-_G(db),-_G(cf));_sha,_rt,_wt,_wj,_lj,_sv,_EX=_to.sha256,_ti.read_text,_ti.write_text,_ti.write_json,_ti.load_json,_ti.save_state,Exception;_KP,_KE,_KB,_KO,_KC='preservation_ratio','edited_native','before-after','original','patch_changes'
_KM,_KS,_KF,_KI,_KR='edited_meta','snapshots','figures','invocations','draft_baseline'
def _cp(s,d):
 if _op.abspath(s)!=_op.abspath(d):_md(_op.dirname(d));t="%s.t%d"%(d,os.getpid());shutil.copyfile(s,t);os.replace(t,d)
def _under(f,r):
 try:return _op.commonpath([_op.realpath(r),_op.realpath(f)])==_op.realpath(r)
 except ValueError:return False
def _rel(p,f):
 try:r=_sl(_op.relpath(f,p.input_dir));return _bn(f)if r.startswith("..")else r
 except ValueError:return _bn(f)
def _find(p,nm,pin=False):
 if not nm:return None
 s=_C(nm).strip()
 if _op.isabs(s):return _op.abspath(s)if _isf(s)else None
 b=_bn(s);il=[_jn(p.input_dir,s),_jn(p.input_dir,b),_jn(p.input_dir,"artifacts",b)];wl=[_jn(d,x)for d in(p.draft_dir,_wd(p,"assembled"),p.work_dir)for x in(s,b)];return next((_op.abspath(c)for c in[s]+(il+wl if pin else wl+il)+[_jn(p.out_dir,s),_jn(p.out_dir,b)]if _isf(c)),None)
def _flags(av,vf=(),bf=()):
 o,ps,i={},[],0
 while i<_D(av):
  t=av[i]
  if t in vf and i+1<_D(av):o[t]=av[i+1];i+=2
  elif t in bf:o[t]=True;i+=1
  elif"="in t and t.split("=",1)[0]in vf:k,v=t.split("=",1);o[k]=v;i+=1
  else:ps.append(t);i+=1
 return o,ps
def _emit(ls,nxt):
 o,u,ns=[],0,"NEXT: "+_C(nxt).strip();cap=max(200,7680-_D(ns))
 for r in ls:
  ln=_C(r).rstrip();ln=(ln[:297]+"...")if _D(ln)>300 else ln
  if _D(o)>=56 or u+_D(ln)+1>cap:o.append("...");break
  o.append(ln);u+=_D(ln)+1
 sys.stdout.write("\n".join(o+[ns])+"\n");sys.stdout.flush();return 0
def _wrap_list(pfx,items,w=108,mr=3):
 pd,rs,cur=" "*_D(pfx),[],pfx
 for i,it in _I(items):
  tk,sep=_C(it).strip(),(""if cur in(pfx,pd)else", ")
  if _D(cur)+_D(sep)+_D(tk)>w and cur not in(pfx,pd):
   rs.append(cur)
   if _D(rs)>=mr:rs[-1]+=(" (+%d)"%(_D(items)-i))if _D(items)>i else"";return rs
   cur=pd+tk
  else:cur+=sep+tk
 return rs+([cur]if cur not in(pfx,pd)else[])
_mk=lambda p:(p.ensure(),[_md(_wd(p,s))for s in(_q7,"assembled","charts")],_md(p.stage_dir));_trk=lambda p:[(t+"/"+n,_jn(d,n))for t,d in(("draft",p.draft_dir),(_q7,_wd(p,_q7)))for n in _ls(d)if _isf(_jn(d,n))and n[0]!="."]+([(_q2,p.manifest_json)]if _isf(p.manifest_json)else[])
_dig=lambda ps:hashlib.sha256(b"".join(k.encode()+_sha(f).encode()for k,f in ps if _isf(f))).hexdigest()[:16];_ddig,_pdig=lambda p:_dig(_trk(p)),lambda ps:_dig([(_bn(x),x)for x in ps])
def _req(p,st):
 rv=_sd(st,"draft_revisions",{})
 for r,f in _trk(p):
  if r[0]=="e":continue
  try:so=os.stat(f);sh,mt=_sha(f)[:16],_G(so.st_mtime*1e6)
  except OSError:continue
  pv=rv.get(r);rv[r]={"s":sh,"m":mt,"w":1 if not _is(pv,_A)else _G(pv.get("w",1))+_G(pv.get("s")!=sh or pv.get("m")!=mt)}
 wr=sum(_G(v.get("w",1))for k,v in rv.items()if k.endswith((".svg",".chart.json",_q2)));st[_q8]=max(_G(st.get("calls",0))+wr+max(0,_G(st.get("builds",0))-1)+1,_G(st.get(_q8,0)or 0));return st[_q8]
def _bump(p,t0,end=False):
 st=_ti.load_state(p)
 if st:
  if end:st["last_call_end"]=time.time()
  else:st["calls"]=_G(st.get("calls",0))+1;st["last_call_start"]=t0;_req(p,st)
  _sv(p,st)
def _sync(s,d,prune=False):
 kp={n for n in _ls(s)if _isf(_jn(s,n))and n[0]!="."}
 if kp:_md(d);[_cp(_jn(s,n),_jn(d,n))for n in _E(kp)]
 if prune:[_rm(_jn(d,n))for n in _ls(d)if n not in kp and _isf(_jn(d,n))and n[0]!="."]
_excs=lambda raw:[({"type":"undecidable","detail":x.strip()}if _is(x,_C)else _A(x,type=_C(x.get("type")or x.get("class")or"undecidable"),detail=_C(x.get("detail")or x.get("message")or x.get("reason")or x.get("text")or"").strip()))for x in(raw or())if((_is(x,_C)and x.strip())or(_is(x,_A)and _C(x.get("detail")or x.get("message")or x.get("reason")or x.get("text")or"").strip()))]
_reqs=lambda raw:[_A(r,id=_C(r.get("id")or("R%d"%i)),text=_C(r.get("text")or r.get("requirement")or""))for i,r in _I(raw or(),1)if _is(r,_A)]
def _pgroups(dd):
 g={}
 for fn in _ls(dd):
  m=_PR.match(fn)
  if m and _isf(_jn(dd,fn)):g.setdefault(_safe(m.group(1)),[]).append((_G(m.group(2)),_jn(dd,fn)))
 return{k:[f for _,f in _E(v)]for k,v in _E(g.items())}
def _infer_vb(body):
 mb=re.search(r'<g[^>]*id=["\']layer-bg["\'][^>]*>(.*?)</g>',body,re.I|re.S)
 for sc in([mb.group(1)]if mb else[])+[body[:2400]]:
  for rm in re.finditer(r"<rect\b([^>]+)>",sc,re.I):
   ra=rm.group(1);mw,mh=re.search(r'\bwidth=["\'](\d+(?:\.\d+)?)["\']',ra),re.search(r'\bheight=["\'](\d+(?:\.\d+)?)["\']',ra)
   if mw and mh:
    w,h=_H(mw.group(1)),_H(mh.group(1));mx_=re.search(r'\bx=["\'](-?\d+(?:\.\d+)?)["\']',ra);my_=re.search(r'\by=["\'](-?\d+(?:\.\d+)?)["\']',ra);xv,yv=(_H(mx_.group(1))if mx_ else 0.),(_H(my_.group(1))if my_ else 0.)
    if w>=300 and h>=140 and xv<=12 and yv<=12:return w+max(0.,xv)*2,h+max(0.,yv)*2
 mxr,myr=0.,0.
 for rm in re.finditer(r"<rect\b([^>]+)>",body,re.I):
  ra=rm.group(1);mx_=re.search(r'\bx=["\'](\d+(?:\.\d+)?)["\']',ra);mw=re.search(r'\bwidth=["\'](\d+(?:\.\d+)?)["\']',ra);my_=re.search(r'\by=["\'](\d+(?:\.\d+)?)["\']',ra);mh=re.search(r'\bheight=["\'](\d+(?:\.\d+)?)["\']',ra)
  if mx_ and mw:mxr=max(mxr,_H(mx_.group(1))+_H(mw.group(1)))
  if my_ and mh:myr=max(myr,_H(my_.group(1))+_H(mh.group(1)))
 if mxr>700 or myr>440:return max(680.,_F(mxr+16)),max(416.,_F(myr+24))
 return None
def assemble_fragments(name,part_paths,fig_cfg=None,font_family=None):
 c=fig_cfg if _is(fig_cfg,_A)else{};hwh=bool((c.get("w_mm")or c.get("width_mm"))and(c.get("h_mm")or c.get("height_mm")));wm,hm=_H(c.get("w_mm")or c.get("width_mm")or 180.),_H(c.get("h_mm")or c.get("height_mm")or 110.);vb=_C(c.get("viewBox")or c.get("viewbox")or"").strip();ot,bds=None,[]
 for i,pp in _I(part_paths):
  s=_XMR.sub("",_rt(pp).lstrip("\ufeff").replace("\r\n","\n")).strip();m=_SVR.search(s)
  if m:
   if i==0 and ot is None:
    a=m.group(1).strip();mv=re.search(r'\bviewBox\s*=\s*["\']\s*[-\d.]+\s+[-\d.]+\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s*["\']',a,re.I)
    if mv and not hwh:wm,hm=_F(_H(mv.group(1))*25.4/96.,2),_F(_H(mv.group(2))*25.4/96.,2)
    vb_=vb or("0 0 %d %d"%(_G(_F(wm*96./25.4)),_G(_F(hm*96./25.4))))
    for k,v in(("xmlns=",'xmlns="http://www.w3.org/2000/svg"'),("width=",'width="%gmm"'%wm),("height=",'height="%gmm"'%hm)):
     if k not in a:a=(a+" "+v).strip()
    ot="<svg %s>"%(a+(""if"viewbox="in a.lower()else(' viewBox="%s"'%vb_)))
   s=s[m.end():]
  s=re.sub(r"</svg\s*>\s*$","",s,flags=re.I).strip()
  if s:bds.append(s)
 jb="\n".join(bds)
 if not ot:
  if not hwh and not vb:
   iv=_infer_vb(jb)
   if iv:vw,vh=iv;vb="0 0 %g %g"%(vw,vh);wm,hm=_F(vw*25.4/96.,2),_F(vh*25.4/96.,2)
  vb=vb or("0 0 %d %d"%(_G(_F(wm*96./25.4)),_G(_F(hm*96./25.4))));ot='<svg xmlns="http://www.w3.org/2000/svg" width="%gmm" height="%gmm" viewBox="%s" font-family="%s" data-fig="%s">'%(wm,hm,vb,(font_family or _DF).replace('"',"'"),_safe(name))
 return'<?xml version="1.0" encoding="UTF-8"?>\n%s\n%s\n</svg>\n'%(ot,jb)
def _cmd_query(p,av):
 st,u=_load(p);px=_px(st)
 if not u.units:return _emit(["No index."],px+" ingest")
 st[_KI]=_G(st.get(_KI,0))+1;_sv(p,st);fl,rs=(av[0],av[1:])if(av and av[0].startswith("--"))else("",_B(av))
 if fl=="--svg":
  nm=rs[0]if rs else((u.supplied_svgs or[None])[0]);tg=_find(p,nm,True)
  if not tg:return _emit(["SVG not found: %s"%nm],px+" ingest --svg FILE")
  rb=open(tg,"rb").read();return _emit(["FILE: %s (%d B)"%(nm,_D(rb))]+_te.format_inventory(rb," ".join(rs[1:]).strip()or None).splitlines(),"%s edit %s %s/ops.json --out %s.svg"%(px,nm,_sl(p.work_dir),_safe(_op.splitext(_bn(tg))[0])))
 if fl=="--pdf-page":
  pn=rs[0]if rs else None;tg=_find(p,pn,True);no=max(1,_G(rs[1]))if(_D(rs)>1 and rs[1].isdigit())else 1
  if not tg:return _emit(["PDF not found."],px+" ingest --pdf-page FILE 1")
  opng,rd=_jn(p.work_dir,"pages","%s-p%d.png"%(_safe(_op.splitext(_bn(tg))[0],"pdf"),no)),None;_md(_op.dirname(opng))
  if((st.get("tools")or{}).get("modules")or{}).get("fitz"):
   try:
    import fitz
    with fitz.open(tg)as d:
     if no<=_D(d):d[no-1].get_pixmap(dpi=200,alpha=False).save(opng);rd="fitz"
   except _EX:pass
  pgs=_ti.pdf_pages(tg);return _emit((["PNG %s"%_sl(opng)]if rd else["PDF %s p%d/%d:"%(pn,no,_D(pgs))])+(["  "+l.strip()[:160]for l in _C(pgs[no-1]).splitlines()if l.strip()][:34]if 1<=no<=_D(pgs)else[]),("read_image "+_sl(opng))if rd else(px+" build"))
 if fl=="--table":
  o,ps=_flags(rs,("--sheet","--rows"));tn=ps[0]if ps else None;sh=o.get("--sheet")
  if tn and"#"in tn and tn.split("#",1)[0].lower().endswith((".xlsx",".xls",".xlsm")):tn,sh_=tn.split("#",1);sh=sh or sh_
  tg=_find(p,tn,True)
  if not tg:return _emit(["Table not found."],px+" ingest --table FILE")
  tb=_tc.load_table(tg,sheet=sh);hs=tb["headers"];nr=max(1,min(35,_G(o["--rows"])))if _C(o.get("--rows","")).isdigit()else 15
  return _emit((["XLSX: "+",".join(n for n,_ in _ti.xlsx_sheets(tg))]if tg.lower().endswith(".xlsx")else[])+["TABLE %s: %dr x %dc"%(tn,tb["raw_count"],_D(hs)),"COLS: "+" | ".join(hs)]+["  r%d: %s"%(i," | ".join("%s=%s"%(h,rw.get(h))for h in hs[:10]))for i,rw in _I(tb["rows"][:nr],1)],px+" build")
 if fl=="--grep":
  q=" ".join(rs).strip();hs=u.search(q,limit=36);return _emit(["GREP %r: %d"%(q,_D(hs))]+["[%s] %s"%(x["id"],x["text"][:200])for x in hs],px+" build")
 cm={};[cm.setdefault(x["parent"],[]).append(x)for x in u.units if x.get("parent")]
 top=[x["id"]for x in u.units if not x.get("parent")];lo=[i.lower()for i in top];wt,ls=[],[]
 for tk in([q for a in rs for q in re.split(r"[,\s]+",a)if q]if rs else[]):
  tl=tk.lower()
  if tl in("task","workorder","wo","case"):wt+=[x for x in u.units if x["kind"]==("workorder"if tl in("workorder","wo")else tl)]
  elif".."in tk and all(z.lower()in lo for z in tk.split("..",1)):i0,i1=_E(lo.index(z.lower())for z in tk.split("..",1));wt+=[u.by_id(i)for i in top[i0:i1+1]if u.by_id(i)]
  else:h=u.by_id(tk);wt.append(h)if h else ls.append(tk+": missing")
 if not rs:wt=[x for x in u.units if not x.get("parent")and x["kind"]in _ti.EVIDENCE_KINDS][:18]
 for x in wt:ls+=["[%s] %s"%(r["id"],r["text"][:220])for r in(cm.get(x["id"])or[x])]
 return _emit(ls or["No match."],px+" build")
def cmd_ingest(p,av):
 if av and av[0]in _QF:return _cmd_query(p,av)
 _mk(p);pv=_ti.load_state(p);st={k:pv[k]for k in(_KR,"baseline","baseline_complete","last_complete","undo_records","before_after_files","before_svg",_q8,"draft_revisions","edit_records",_KM,"published",_q15,_KS)if k in pv};u,warns=_ti.index_input(p)
 _wt(p.units_txt,"\n".join("%s\t%s"%(x["id"],x["text"][:1400])for x in u.sentences())+"\n")
 dig,dm=_ti.write_source_digest(p,u,65536),_ti.detect_modes(u);tl,cjk,envp=_to.probe_tools(),_to.probe_cjk_font(),_to.probe_env_provenance(p.input_dir);warm,cid=bool(_to.start_warmup(tl)),u.case_id or"unknown";py=next((n for n in("python3","python")if shutil.which(n)),_sl(sys.executable))
 st.update(version=VERSION,started_at=pv.get("started_at")or time.time(),builds=pv.get("builds",0),generation=pv.get(_q4,0),invocations=pv.get(_KI,0)+1,calls=pv.get("calls",0)+1,interpreter=py,tools=tl,cjk_font=cjk,env_provenance=envp,warmup_started=warm,case_id=cid,supplied_svg=dm["supplied_svgs"],supplied_raster=dm["supplied_rasters"],data_files=dm["data_files"],deliverables=dm["deliverables"],problems=_B(warns))
 _sd(st,"published",{});_sd(st,_q15,[]);_sd(st,_KS,{});est=_req(p,st);_sv(p,st)
 if not st["published"].get("files"):
  try:_wj(p.result_json,_to.build_result(p,u,{"case_id":cid},[],[],tl,envp,[],st,st["started_at"],est)[0])
  except OSError:st["problems"].append("out ro");_sv(p,st)
 md,cm,yn=tl.get("modules")or{},tl.get("commands")or{},lambda v:"y"if v else"n"
 ls=["TRACEFIG %s: %d files, %d units"%(VERSION,_D(u.files),_D(u.units)),"CASE_ID: "+cid,"MODE: "+(dm.get("mode_str")or"generate"),"DELIVERABLE NAMES: "+(", ".join(dm["deliverables"][:8])or"(infer)"),"CJK_FONT: "+(cjk or"none"),"TOOLS: py=%s pw=%s fitz=%s pil=%s chrome=%s chart=stdlib_svg"%(tl.get("python","?"),yn(md.get("playwright")),yn(md.get("fitz")),yn(md.get("PIL")),yn(cm.get("chrome")))]
 ls+=["%s: %s"%(lb,", ".join(vs[:6]))for lb,vs in(("SUPPLIED_SVGS",dm["supplied_svgs"]),("DATA_FILES",dm["data_files"]),("RASTERS",dm["supplied_rasters"]))if vs];cands,cps=dm.get("candidate_entities")or[],dm.get("chunk_plans")or[]
 gm="generate"in(dm.get("modes")or());ls+=(["CHUNK PLAN (est %d):"%_D(cands)]+["  - "+c.get("hint","%s.part1.svg+%s.part2.svg <=90L"%(c["name"],c["name"]))for c in cps[:4]])if cps else(["CHUNK PLAN: est %d (split EVERY SVG -> part1.svg+part2.svg <=90L; think <=8 lines, no coord math)"%_D(cands)]if gm else[])
 dp=_sl(dig["path"]);ls+=["WARN: "+_C(w)[:120]for w in warns[:3]]+["DIGEST: %s (%d B)"%(dp,dig["bytes"])];return _emit(ls,"read %s in 1 call, %s (<8L thought, zero x+w/y+h math), then: %s build"%(dp,("write %s/<fig>.part1.svg + part2.svg (<=90L each)"%_sl(p.draft_dir))if gm else("write 1 file to %s"%_sl(p.draft_dir)),_px(st)))
def _discover_figures(p,mr,st):
 pgs,fcfg,order,ch,sv,ed=_pgroups(p.draft_dir),{},[],{},{},{};reg=lambda n:order.append(n)if(n and n not in order)else None
 for fc in(mr.get(_KF)or()):
  if _is(fc,_A):
   n=_safe(fc.get("name")or fc.get("id")or"")
   if n:fcfg[n]=_A(fc);reg(n)
 for fn in _ls(p.draft_dir):
  fp,lo=_jn(p.draft_dir,fn),fn.lower()
  if not _isf(fp)or fn.startswith(".")or lo.endswith("-before-after.svg")or _PR.match(fn):continue
  if lo.endswith(".chart.json"):n=_safe(fn[:-11]);ch[n]=fp;reg(n)
  elif lo.endswith(".svg"):
   if re.match(r"^part\d+\.svg$",lo):continue
   n=_safe(fn[:-4]);sv[n]=fp;reg(n)
 [reg(n)for n in pgs]
 if _D(order)>1:
  real_=[x for x in order if not re.match(r"^(?:test-|probe|tmp-|debug-)",x,re.I)]
  if real_:order=real_
 for fn in _ls(_wd(p,_q7)):
  if fn.endswith(_q16):em=_jd(_jn(_wd(p,_q7),fn));ed[_safe(em.get("name")or fn[:-10])]=em
 out=[]
 for i,n in _I(order,1):
  cfg,em,cp_,pts,s=fcfg.get(n)or{},ed.get(n)or(st.get(_KM)or{}).get(n)or{},ch.get(n),pgs.get(n),sv.get(n)
  if cp_ or(_C(cfg.get("kind")or"").lower()=="chart"and cfg.get("data")):
   mg=_A(cfg,**(_jd(cp_)if cp_ else{}));mg.setdefault("name",n);mg.setdefault("id",cfg.get("id")or("F%d"%i));out.append({"name":n,"mode":"chart","cfg":mg})
  elif s and em.get(_q10)=="patch":out.append({"name":n,"mode":"patch","svg_path":s,"cfg":cfg,"edit_meta":em})
  elif s and(not pts or(em.get(_q10)==_KE and em.get("base_parts_digest")==_pdig(pts))or _op.getmtime(s)>=max(_op.getmtime(x)for x in pts)):
   out.append({"name":n,"mode":_KE if em.get(_q10)==_KE else"native","svg_path":s,"cfg":cfg,"edit_meta":em})
  elif pts:out.append({"name":n,"mode":"parts","parts":pts,"cfg":cfg})
 return out
def _utgt(p,st,num=None):
 now,sn=_ddig(p),st.get(_KS)or{};return next((_G(k)for k in _E((x for x in sn if _C(x).isdigit()),key=_G,reverse=True)if(num is None or _G(k)==num)and(sn[k]or{}).get(_q6)==_q0 and(num is not None or(sn[k]or{}).get("digest")!=now)and _isd(_jn(p.versions_dir,(sn[k]or{}).get("folder")or("gen-%s"%k),"draft"))),None)
def _collect_fixes(items,all_f,gates,lim=10):
 o=[];add=lambda s:o.append(s)if(_D(o)<lim and s and s not in o)else None
 for it in items:
  [add(l if l.startswith("FIX:")else("FIX: "+l))for l in _to.format_fix_lines(it["name"],it.get(_q9)or{},limit=lim,is_patch=it.get(_q10)in("patch","edit-svg"))]
  if it.get(_q1)is False:add("FIX: [%s:chart] plotted_equals_source=False"%it["name"])
 [add("FIX: [%s %s] %s"%(f.get("rule",f.get("code","K6")),f.get("id","-"),_C(f.get("msg",""))[:100]))for f in(all_f or())if _is(f,_A)and f.get("level")in("CONFLICT","ERROR")]
 [add("FIX: [%s] %s"%(g["id"],_C(g.get("detail",""))[:110]))for g in(gates or())if _is(g,_A)and g.get("result")=="fail"and g.get("id")!="K6"]
 return o[:lim]
def _find_manifest(p,explicit=None):
 if explicit:
  c=_find(p,explicit)
  if c and _isf(c):return c
 cs=[x for x in(p.manifest_json,_jn(p.draft_dir,_q2),_jn(_op.dirname(p.work_dir),_q2))if x and _isf(x)];return max(cs,key=lambda f:_op.getmtime(f))if cs else p.manifest_json
def cmd_build(p,av,t0,note="",title="BUILD"):
 bo,_=_flags(av or[],("--manifest",));st,u=_load(p);px,od,dd,wd=_px(st),p.out_dir,p.draft_dir,p.work_dir;mj=_find_manifest(p,bo.get("--manifest"))
 if not st.get("tools"):return _emit(["No state."],"%s ingest"%px)
 _mk(p);st[_KI]=_G(st.get(_KI,0))+1;mr=_jd(mj);acks=_B(mr.get("acks")or())
 man={**{k:_B(mr.get(k)or())for k in(_KF,"sources_cited","acks","decisions")},"case_id":mr.get("case_id")or st.get("case_id")or u.case_id,"reqs":_reqs(mr.get("reqs")),_q18:_excs(mr.get(_q18))+_excs(mr.get(_q12)),"fields":_A(mr.get("fields")or{})};fdefs=_discover_figures(p,mr,st)
 if not fdefs:return _emit(["No drafts in %s."%_sl(dd)],"%s build"%px)
 gen,nb=_G(st.get(_q4,0))+1,_G(st.get("builds",0))+1;stg=_jn(p.stage_dir,"gen-%d-%d"%(gen,nb));_md(stg);tl,cf=st["tools"],st.get("cjk_font")
 fam=("Arial,'%s',%s"%(cf.replace("'",""),_DF))if(cf and cf.lower()not in _DF.lower())else _DF;dl=(time.time()if CMD_SEC>10. else t0)+CMD_SEC*min(4,max(1,_D(fdefs)+1))-4.;ackn={n for a in acks for n in _ti.numbers_in(_C(a))};items,all_f,txts,serrs=[],[],[],[]
 for idx,fd in _I(fdefs,1):
  nm,mode,cfg,em=fd["name"],fd["mode"],fd.get("cfg")or{},fd.get("edit_meta")or{};ssvg,sem,b04,cex,dmap,pes,rt,pmh,cttl=_jn(stg,nm+".svg"),[],[],[],None,None,None,None,None
  if mode=="chart":
   try:cr=_tc.render_chart(cfg,p.input_dir,_wd(p,"charts"),tools=tl)
   except _EX as e:serrs.append("chart %s: %s"%(nm,_C(e)[:110]));continue
   stxt=cr.get("svg")or _rt(cr["svg_path"]);_wt(ssvg,stxt);dmap,pes,rt,pmh,sk,lbs,cttl=cr.get("data_mapping"),cr.get(_q1),"stdlib_svg",cr.get("page_mm"),"chart",cr.get("labels")or[],cr.get("title");cex=_excs(cr.get(_q12));man[_q18]+=[x for x in cex if x not in man[_q18]];meta=_ti.parse_native_svg(stxt,u)
  elif mode=="patch":
   _cp(fd["svg_path"],ssvg);stxt=_rt(ssvg);alw=set(ackn)
   if em.get(_KO)and _isf(em[_KO]):[alw.update(_ti.numbers_in(t))for t in _ti.extract_svg_text(_rt(em[_KO]))[0]]
   b04,meta,sk=_ti.b04_ungrounded_in_svg(stxt,u,alw,acks),_ti.parse_native_svg(stxt,u),"patch";lbs=meta.get("texts")or[]
   if _is(em.get("fields"),_A):man["fields"].update(em["fields"])
   if em.get("reqs"):sr={r["id"]for r in man["reqs"]};man["reqs"]+=[r for r in _reqs(em["reqs"])if r["id"]not in sr]
   man[_q18]+=_excs(em.get(_q18))
  else:
   raw=assemble_fragments(nm,fd["parts"],cfg,fam)if mode=="parts"else _rt(fd["svg_path"]);stxt,ei=_ti.enrich_native_svg(raw,u);_wt(ssvg,stxt);_wt(_jn(_wd(p,"assembled"),nm+".svg"),stxt)
   meta=_ti.parse_native_svg(stxt,u);sem=(_ti.check_svg_semantics(_A(meta,acks=acks,name=nm),u)or[])+[{"code":"B02","rule":"B02","level":"WARN","id":m,"msg":"unknown data-s %r"%m}for m in(ei.get("missing_unit_ids")or())[:6]];b04=_ti.b04_ungrounded_in_svg(stxt,u,ackn,acks);w_,h_=cfg.get("w_mm")or cfg.get("width_mm"),cfg.get("h_mm")or cfg.get("height_mm")
   pmh,sk,lbs=([_F(_H(w_),2),_F(_H(h_),2)]if(w_ and h_)else None),(_KE if mode==_KE else"generate"),meta.get("texts")or[]
  txts.append(stxt);fa=_to.svg_facts(ssvg);dpi=_ti.parse_dpi(cfg.get("dpi"),300)
  spm=fa.get("ok")and _to.svg_page_mm(fa["root"]);pm=_B(spm)if spm else pmh;exp=_to.export_figure(ssvg,_jn(stg,nm+".pdf"),_jn(stg,nm+".png"),pm,dpi,tl,True,p.cache_dir,deadline=dl,paths=p)if pm else{};da=_A(exp[_q9])if _is(exp.get(_q9),_A)else{};smpt=_to.svg_min_text_pt(ssvg,pm)if pm else None
  if da.get("min_text_pt")is not None:smpt=_F(min(smpt,_H(da["min_text_pt"]))if smpt is not None else _H(da["min_text_pt"]),2)
  pr_=em.get(_KP)
  items.append({**{k:exp.get(k)for k in("pdf","png","backend","png_tool","browser_version","glyphs_ok")},"fig":_C(cfg.get("id")or em.get("fig_id")or("F%d"%idx)),"name":nm,"title":cttl or cfg.get("title"),"kind":_C(cfg.get("kind")or sk),_q10:sk,"svg":ssvg,"page_mm":pm,"dpi":dpi,_q9:da,_q11:smpt,"labels":lbs,"meta":meta,"findings":sem,"b04":b04,_KO:em.get(_KO),_KC:_B(em.get(_KC)or()),_KP:pr_,"untouched_ratio":pr_,_q13:em.get(_q13),"total_bytes":em.get("total_bytes"),_q5:_B(em.get(_q5)or()),"data_mapping":dmap,_q1:pes,"renderer":rt,"chart_exceptions":cex,"missing_data":bool(cex)})
  all_f+=sem+b04
 if not items:return _emit(["BUILD failed:"]+serrs[:8],"%s build"%px)
 cfs=[f for f in((u.contract or{}).get("fields")or())if _is(f,_A)];blob=" ".join([x["text"]for x in u.units if x["kind"]in("workorder","task")]+[_C(f.get(k,""))for f in cfs for k in("name","value","text")]);efmts=_E({"tif":"tiff","jpeg":"jpg"}.get(m.group(1).lower(),m.group(1).lower())for m in _XR.finditer(blob))
 wba=any(_ti.canonical_field(f.get("name",""))=="before_after"for f in cfs);staged,baf=[],[]
 for i in items:
  nm=i["name"];staged.append((nm+".svg",i["svg"]))
  if i.get("pdf")and _isf(i["pdf"])and _op.getsize(i["pdf"])>1024:staged.append((nm+".pdf",i["pdf"]))
  if i.get("png")and _to.png_header(i["png"]):staged.append((nm+".png",i["png"]))
  for fm in efmts:
   de=_jn(stg,"%s.%s"%(nm,fm))
   if time.time()<dl-3.:
    try:
     if _to.convert_extra_format(i.get("png"),i.get("pdf"),fm,de,i["dpi"],i["svg"],tl)and _isf(de):staged.append(("%s.%s"%(nm,fm),de));i.setdefault("extra_exports",{})[fm]=de
    except _EX:pass
  bef=i.get(_KO)if(i[_q10]=="patch"or wba)else None
  if not bef and wba:
   cb,po=(st.get("before_svg")or{}).get(nm),_jn(od,nm+".svg");bef=cb if(cb and _isf(cb))else None
   if not bef and _isf(po)and _sha(po)!=_sha(i["svg"]):bef=_jn(wd,"before",nm+".svg");_cp(po,bef);_sd(st,"before_svg",{})[nm]=bef
  if bef and _isf(bef)and _sha(bef)!=_sha(i["svg"])and time.time()<dl-3.:
   bst=nm[:-7]if(nm.endswith("-edited")and nm[:-7]==os.path.splitext(_bn(bef))[0])else nm;bs=_jn(stg,bst+"-before-after")
   if _to.before_after_svg(open(bef,"rb").read(),open(i["svg"],"rb").read(),bs+".svg","Before: "+_bn(bef),"After: "+nm+".svg")and _isf(bs+".svg"):
    if _to.export_figure(bs+".svg",bs+".pdf",bs+".png",_to.svg_page_mm(bs+".svg"),150,tl,False,deadline=dl,paths=p).get("png")and _to.png_header(bs+".png"):
     staged.append((bst+_q3,bs+".png"));baf.append(bst+_q3);i["before_after_png"]=bst+_q3
     if bst!=nm and _isf(_jn(od,nm+_q3)):
      try:_rm(_jn(od,nm+_q3))
      except OSError:pass
 if not man["reqs"]:man["reqs"]=_ti.auto_reqs(u,[n for n,_ in staged]+(["resources.yaml"]if _to.wants_resources_yaml(u,st.get("env_provenance")or{})else[])+["figure_review.md",_q14])
 sfd="gen-%d"%nb;sd=_jn(p.versions_dir,sfd)
 if _isd(sd):shutil.rmtree(sd,ignore_errors=True)
 _sync(dd,_jn(sd,"draft"));_sync(_wd(p,_q7),_jn(sd,_q7))
 if _isf(mj):_cp(mj,_jn(sd,_q2))
 cs={i["name"]:_sha(i["svg"])[:12]for i in items};_sd(st,_KR,{_q4:gen,"snap":cs})
 df=lambda b:[{"element":n+".svg","change":"revised"if n in b else"added","before":b.get(n),"after":h,"reason":"build %d"%nb}for n,h in _E(cs.items())if b.get(n)!=h]+[{"element":n+".svg","change":"removed","before":b[n],"after":None,"reason":"build %d"%nb}for n in _E(b)if n not in cs]
 chgs=(df((st.get("baseline")or st[_KR]).get("snap")or{})or(df(st[_KR].get("snap")or{})if st.get("baseline")else[]))+[_A(c,figure=c.get("figure")or(i["name"]+".svg"))for i in items for c in i[_KC]]+_B(st.get("undo_records")or())
 st.update(builds=nb,generation=gen,change_records=chgs,before_after_files=baf or[f for f in(st.get("before_after_files")or())if _isf(_jn(od,f))]);est,envp=_req(p,st),st.get("env_provenance")or{};res,spill=_to.build_result(p,u,man,items,all_f,tl,envp,chgs,st,st.get("started_at"),est);_to.write_sidecars(res,stg,staged)
 if spill is not None and not any(n=="content_map.json"for n,_ in staged):scm=_jn(stg,"content_map.json");_wj(scm,spill);staged.append(("content_map.json",scm))
 cc_o=res.get("compliance_checks")if _is(res.get("compliance_checks"),_A)else((_to._get_sc_rec(res)or{}).get("cc")or{});gates=_B(cc_o.get("gating")or())if _is(cc_o,_A)else[];gm={g["id"]:g.get("result")for g in gates if _is(g,_A)}
 status=_q0 if(gates and all(v=="pass"for v in gm.values()))else("partial"if any(gm.get(k)=="pass"for k in("K1","K2","K3"))else"blocked")
 if status==_q0 and not st.get("baseline_complete"):st["baseline"],st["baseline_complete"]={_q4:gen,"snap":cs},True
 cfl=sum(1 for f in all_f if _is(f,_A)and f.get("level")in("CONFLICT","ERROR"));hist=_sd(st,_q15,[]);hist.append({"build":nb,"seconds_since_start":_ti.elapsed(st),_q6:status,"failed_checks":[g["id"]for g in gates if g.get("result")=="fail"],"conflicts":cfl,_q4:gen});res[_q15]=hist[-10:]
 for i in items:
  for ox in(".svg",".pdf"):
   fp_=_jn(od,i["name"]+"-before-after"+ox)
   if _isf(fp_):
    try:_rm(fp_)
    except OSError:pass
 ryt=_to.write_resources_yaml(None,envp,tl,items)if _to.wants_resources_yaml(u,envp)else None;lc,cbs_prev,secs_now=st.get("last_complete")or{},sum(1 for h in hist[:-1]if h.get(_q6)==_q0),_ti.elapsed(st);lc_dir,lc_figs,cur_figs=lc.get("dir"),set(lc.get("figs")or()),set(i["name"]for i in items);kept_c=None
 if status!=_q0 and not title.startswith("UNDO")and lc_dir and _isd(lc_dir)and lc_figs and lc_figs<=cur_figs and(secs_now>420 or est>=28 or cbs_prev>=2):
  kept_c=_G(lc.get("build")or 0);_md(od)
  for fn_ in _ls(lc_dir):
   if fn_==_q14:continue
   sf_=_jn(lc_dir,fn_)
   if _isf(sf_):_cp(sf_,_jn(od,fn_))
  if _isf(_jn(lc_dir,_q14)):_cp(_jn(lc_dir,_q14),_jn(od,_q14))
  pub=_B(lc.get("files")or _E(fn_ for fn_ in _ls(od)if _isf(_jn(od,fn_))));hist[-1]["kept_complete"]=kept_c
 else:
  pub=_to.publish(p,staged,res,_to.render_figure_review(res,u,items,all_f,chgs),ryt,gen=gen)
  if status==_q0:
   lcd=_jn(wd,"last_complete_out")
   if _isd(lcd):shutil.rmtree(lcd,ignore_errors=True)
   _md(lcd)
   for fn_ in pub:
    sf_=_jn(od,fn_)
    if _isf(sf_):_cp(sf_,_jn(lcd,fn_))
   st["last_complete"]={"build":nb,_q4:gen,"figs":[i["name"]for i in items],"files":_E(pub),"dir":lcd}
 pts=[_H(i[_q11])for i in items if i.get(_q11)is not None];cpt=min(pts)if pts else None;dbad=sum(sum(_cnt(i.get(_q9),k)for k in _DAK)for i in items);csc=_B(_score_tuple(status,cpt,dbad,cfl))
 sn=_sd(st,_KS,{});sn[_C(nb)]={"folder":sfd,"digest":_ddig(p),_q6:status,"smallest_pt":cpt,"dom_issues":dbad,"conflicts":cfl,"score":csc}
 if kept_c is None:st["published"]={_q4:gen,"files":pub,_KF:[i["name"]for i in items]}
 _sv(p,st)
 secs,cbs,ut,op=_ti.elapsed(st),sum(1 for h in hist if h.get(_q6)==_q0),_utgt(p,st),_sl(od);worse=ut is not None and tuple(csc)<tuple((sn.get(_C(ut))or{}).get("score")or(3,1,0,0));ls=["WARN: "+e for e in serrs[:3]]+["%s: status=%s (%s) b=%d g=%d t+%ds ~%d/64req"%(title,status,res.get(_q6),nb,gen,secs,est)]+(["NOTE: "+note]if note else[])
 if kept_c is not None:ls.append("KEPT_COMPLETE: preserved verified COMPLETE output/ from b=%d (blocked regression to %s at b=%d; failed=%s)."%(kept_c,status,nb,",".join("%s(%s)"%(g["id"],_ti.short(g.get("detail")or"",60))for g in gates if g.get("result")=="fail")or"-"))
 pbad=sum(sum(_cnt(i.get(_q9),k)for k in _DAK if k!="port_gaps")for i in items);need_pol=kept_c is None and status==_q0 and pbad>0 and cbs<=2 and secs<690 and est<42 and not title.startswith("UNDO");over_b=(est>=32 or secs>440)if status==_q0 else(est>=46 or secs>700)
 if kept_c is not None:ls.append("BUDGET: verified COMPLETE output/ preserved from b=%d -> answer now."%kept_c)
 elif need_pol:ls.append("POLISH: %d hit(s) (t+%ds ~%d/64req; b=%d safe) -> patch FIX."%(pbad,secs,est,nb))
 elif over_b:ls.append(("BUDGET: `%s undo`, then answer."%px)if(status!=_q0 and ut is not None)else("BUDGET: answer now (%s)."%res.get(_q6)))
 elif status==_q0 and(cbs>=2 or est>=24 or secs>360):ls.append("BUDGET: complete after review (~%d/64req, t+%ds) -> answer now."%(est,secs))
 if worse and kept_c is None:ls.append("UNDO: tracefig.py undo (vs b=%d)"%ut)
 ls+=["FILES %s: %s"%(op,", ".join(_E(pub))),"CHECKS: "+" ".join("%s=%s"%(g["id"],g.get("result"))for g in gates)]
 for i in items:
  da=i.get(_q9)or{};ex_=(" plotted_equals_source=%s"%i[_q1])if i.get(_q1)is not None else((" ops=%d pres=%.1f%%"%(_D(i.get(_KC)or()),_H(i[_KP])*100))if i.get(_KP)is not None else"")
  ls.append("FIG %s[%s]: %smm min=%spt %s/%s dom=%s(%s)%s"%(i["name"],i[_q10],i.get("page_mm"),i.get(_q11)or"?",i.get("backend")or"-",i.get("png_tool")or"-",da.get(_q10,"-")," ".join("%s=%d"%(lb,_cnt(da,k))for lb,k in zip(("ov","txt_line","nn","cl","sm","gp","tb","po","rv","pb","pl","bp"),_DAK)),ex_))
 done_now=kept_c is not None or(not need_pol and status==_q0 and(cbs>=2 or over_b or title.startswith("UNDO")));fxs=[]if done_now else _collect_fixes(items,all_f,gates,10)
 if kept_c is not None:ls.append("DONE: preserved COMPLETE output/ from b=%d (no extra edits needed)."%kept_c)
 elif done_now:ls.append("DONE: all K1-K6 pass; verified in result.json & figure_review.md (no extra scripts or edits needed).")
 else:ls+=fxs+_wrap_list("NOT IN SVG: ",_ti.not_in_svg(txts,u,limit=10))
 vs=", ".join("%s/%s"%(op,x)for x in _E(n for n in pub if n.endswith(".png"))[:4])or op
 nxt=("answer now (COMPLETE output/ preserved from b=%d) - no further commands"%kept_c)if kept_c is not None else(("edit ONLY colliding tag (<8 lines thought, no rewrite), rebuild & read_image %s"%vs)if need_pol else((("%s undo"%px)if(status!=_q0 and ut is not None)else(_q17%res.get(_q6)))if over_b else((_q17%res.get(_q6))if done_now else(("Review, always: read_image %s; %s"%(vs,("patch any real overlap via `%s edit`, then answer"%px)if fxs else("check NOT IN SVG, then answer (%s)"%res.get(_q6))))if status==_q0 else("patch FIX: via `%s edit`"%px if fxs else"fix failed K1-K6 checks and rebuild")))))
 return _emit(ls,nxt)
def cmd_edit(p,av,t0):
 st,u=_load(p);px,ed=_px(st),_wd(p,_q7)
 if not st.get("tools"):return _emit(["No state."],"%s ingest"%px)
 _mk(p);o,ps=_flags(av,("--out","--fig"),("--no-build",))
 if _D(ps)<2:return _emit(["Usage: edit <in.svg> <ops.json> [--out N.svg] [--no-build]"],"%s help ops"%px)
 inp,opf=_find(p,ps[0]),_find(p,ps[1]);obj=_lj(opf,None)if opf else None
 if not inp or obj is None:return _emit(["Missing SVG or ops JSON."],"%s ingest --svg FILE"%px)
 ex=obj if _is(obj,_A)else{};ops=obj if _is(obj,_B)else(ex.get("ops")if _is(ex.get("ops"),_B)else(ex.get("svgops")if _is(ex.get("svgops"),_B)else([ex]if ex.get("do")else[])))
 if not ops:return _emit(["Empty ops."],"%s help ops"%px)
 acks={_C(z)for a in(ex.get("acks")or())for z in(_ti.as_list(a.get("ids")or a.get("id"))if _is(a,_A)else[a])if z};nops=[_norm_op(x,i,acks)for i,x in _I(ops,1)if _is(x,_A)];rb=open(inp,"rb").read();rep=_te.patch_svg(rb,nops,units=u)
 if rep.get("errors"):return _emit(["EDIT failed (0 B):"]+["  - "+_C(e)[:160]for e in rep["errors"][:10]],"fix %s (`%s ingest --svg %s arrows`)"%(ps[1],px,ps[0]))
 fin,ist=_under(inp,p.input_dir),_safe(_op.splitext(_bn(inp))[0]);ro=_bn(_C(o.get("--out")or ex.get("name")or((ist+"-edited")if fin else ist)).replace("\\","/"));ost=_safe(ro[:-4]if ro.lower().endswith(".svg")else ro,ist);pem=_jd(_jn(ed,ost+_q16))or _jd(_jn(ed,ist+_q16))
 if fin:sk,orig,pc="patch",inp,[]
 elif pem.get(_q10)=="patch"and pem.get(_KO)and _isf(pem[_KO]):sk,orig,pc="patch",pem[_KO],_B(pem.get(_KC)or())
 else:
  sk,pc=_KE,_B(pem.get(_KC)or());orig=pem[_KO]if(pem.get(_KO)and _isf(pem[_KO]))else _jn(p.work_dir,"before",ost+".orig.svg")
  if not _isf(orig):_cp(inp,orig)
 dst=_jn(p.draft_dir,ost+".svg");t="%s.t%d"%(dst,os.getpid());open(t,"wb").write(rep["new_bytes"]);os.replace(t,dst);pg,rat,rs=_pgroups(p.draft_dir).get(ost),_H(rep.get(_KP,1.)),(_rel(p,orig)if _under(orig,p.input_dir)else _bn(orig));nc=[_A(c,figure=ost+".svg",source=rs,untouched_ratio=rat)for c in(rep.get("changes")or())]
 em={**{k:ex[k]for k in("reqs","decisions","acks","fields")if ex.get(k)},"name":ost,"fig_id":_C(o.get("--fig")or ex.get("fig")or pem.get("fig_id")or"F1"),_q10:sk,_KO:orig,_KP:rat,_q13:_G(rep.get(_q13,_D(rb))),"total_bytes":_G(rep.get("total_bytes",_D(rb))),_q5:_B(pem.get(_q5)or())+_B(rep.get(_q5)or()),_KC:pc+nc,"base_parts_digest":_pdig(pg)if pg else pem.get("base_parts_digest")}
 iss=_excs(ex.get(_q18))+_excs(ex.get(_q12))
 if iss:em[_q18]=iss
 _wj(_jn(ed,ost+_q16),em);_sd(st,_KM,{})[ost]=em;_sd(st,"before_svg",{})[ost]=orig;_sd(st,"edit_records",{})[ost]=em[_KC];_sv(p,st)
 man_rev=fin and any(_C(x.get("do")or"").lower()=="set_attr"and _C(x.get("attr")or"").lower()in("points","d")for x in nops)and not any(_C(x.get("do")or"").lower()=="reverse_arrow"for x in nops);tip_="TIP: use reverse_arrow op (not manual set_attr on points/d) to flip arrows so tails stay flush with ports."if man_rev else""
 return _emit(["EDIT staged: %s.svg [%s] (%d ops, pres=%.1f%%)"%(ost,sk,_D(nc),rat*100)]+([tip_]if tip_ else[]),"%s build"%px)if o.get("--no-build")else cmd_build(p,[],t0,note=tip_,title="EDIT+BUILD")
def _norm_op(x,i,acks):
 o=_A(x);o["id"]=_C(o.get("id")or o.get("op_id")or("OP%d"%i))
 if not o.get("do")and o.get("op"):o["do"]=o["op"]
 if not o.get("why")and o.get("reason"):o["why"]=o["reason"]
 d=_C(o.get("do")or"").lower()
 if d in("set_attr","set_style")and"to"not in o:
  for k in("value","new"):
   if k in o:o["to"]=o[k];break
 elif d in("insert","insert_before"):
  if not o.get("svg"):
   for k in("xml","markup","content","html","fragment","to","new"):
    if _is(o.get(k),_C)and"<"in o[k]:o["svg"]=o[k];break
  if not any(o.get(k)for k in("into","parent","before","after"))and o.get("target"):o["before"if d=="insert_before"else"after"]=o["target"]
 elif d=="rewire":
  _xy=lambda v:(_is(v,(_B,tuple))and _D(v)==2)or(_is(v,_C)and bool(re.match(r"^\s*-?\d+(?:\.\d+)?[\s,]+-?\d+(?:\.\d+)?\s*$",v)))
  if not(o.get("to_box")or o.get("to_xy"))and _xy(o.get("to")):o["to_xy"]=[_H(z)for z in re.split(r"[\s,]+",o["to"].strip())]if _is(o["to"],_C)else _B(o["to"])
  if not(o.get("from_box")or o.get("from_xy"))and _xy(o.get("from")):o["from_xy"]=[_H(z)for z in re.split(r"[\s,]+",o["from"].strip())]if _is(o["from"],_C)else _B(o["from"])
 if o["id"]in acks or _C(o.get("target")or"")in acks:o["ack"]=True
 return o
def cmd_undo(p,av,t0):
 st,_=_load(p);px,ed=_px(st),_wd(p,_q7)
 if not st.get("tools"):return _emit(["No state."],px+" ingest")
 num=_G(av[0])if(av and av[0].isdigit())else None;tgt=None if(av and num is None)else _utgt(p,st,num)
 if tgt is None:return _emit(["Nothing to undo."],px+" build")
 sd,fb,bak=_jn(p.versions_dir,(st[_KS][_C(tgt)]or{}).get("folder")or("gen-%d"%tgt)),_G(st.get("builds",0)),tempfile.mkdtemp(prefix="tfu-",dir=p.work_dir)
 def _sw(a,pr=False):
  _sync(_jn(a,"draft"),p.draft_dir,pr);_sync(_jn(a,_q7),ed,pr)
  ms=_jn(a,_q2);_cp(ms,p.manifest_json)if _isf(ms)else(_rm(p.manifest_json)if(pr and _isf(p.manifest_json))else None)
 try:
  _sync(p.draft_dir,_jn(bak,"draft"));_sync(ed,_jn(bak,_q7))
  if _isf(p.manifest_json):_cp(p.manifest_json,_jn(bak,_q2))
  _sw(sd,True)
 except _EX as e:_sw(bak,True);return _emit(["UNDO err: %s"%_C(e)[:100]],px+" build")
 finally:shutil.rmtree(bak,ignore_errors=True)
 _sd(st,"undo_records",[]).append({"element":"draft","change":"undo","before":"b%d"%fb,"after":"b%d"%tgt,"reason":"undo gen-%d"%tgt});st[_KM]={_safe(f[:-10]):_jd(_jn(ed,f))for f in _ls(ed)if f.endswith(_q16)};_sv(p,st);return cmd_build(p,[],t0,"Restored b%d."%tgt,"UNDO (b%d)"%tgt)
def cmd_help(p,av):
 px,tp=_px(_ti.load_state(p)),(av[0]if av else"").strip().lower()
 H={"ops":'OPS JSON list (use "do" & "why"; target=id|idx:N, optional occurrence|near_id):\n  set_text: {"do":"set_text","target":"id|idx:N","new":"Line1\\nLine2","why":"..."}\n  set_attr/set_style: {"do":"set_attr","target":"id","attr":"fill","to":"#e0f2fe","important":true}\n  move/delete/reverse_arrow: {"do":"move","target":"id","dx":0,"dy":-6} | {"do":"reverse_arrow","target":"id|idx:N"} (ALWAYS use reverse_arrow to flip arrows; never manual set_attr on points/d)\n  rewire: {"do":"rewire","target":"id","to_box":"box-id","to_port":"left|right|top|bottom"} (or "to_xy":[x,y])\n  insert: {"do":"insert","svg":"<g id=\\"x\\">...</g>","after|before|into":"anchor-id"} (0 <polygon>)',"chart":'CHART draft/<n>.chart.json:\n  {"name":"fig","chart_type":"bar|grouped_bar|stacked_bar|barh|line|scatter|dual_axis|box","data":"artifacts/f.xlsx","sheet":"Sheet1","x":"col","y":["c1","c2"],"err":["e1","e2"],"y2":"c3","page":"double","show_values":true,"fit":"linear"}\n  Note: data="artifacts/f.xlsx#Sheet1" also supported; N/R stays gap (never 0).',"svg":'SVG FRAGMENTS (draft/<n>.part1.svg .. part3.svg, <=110 lines each):\n  part1.svg: start with <svg viewBox="0 0 W H"> (width/height mm auto 1:1 from viewBox; 340=90mm, 680=180mm, 960=254mm), <style>.lbl-halo{...}</style>, <g id="layer-bg"> + <g id="layer-compartments">\n  part2.svg: bare <g id="layer-apparatus">...</g> (no <svg> wrapper needed)\n  part3.svg: <g id="layer-pipes">, <g id="layer-labels">, <g id="layer-legend">, <g id="layer-title"> (closing </svg> auto-added)\n  Markers auto-injected: url(#mk-arrow|mk-tbar|mk-circle|mk-diamond[-blue|-teal|-red|-amber|-green|-purple|-slate]). Open ends: data-open-start="1" / data-open-end="1".',"manifest":'MANIFEST (save to work/manifest.json or work/draft/manifest.json, or pass --manifest PATH):\n  {"case_id":"...","figures":[{"name":"fig","kind":"generate","w_mm":254,"h_mm":140,"viewBox":"0 0 960 530"}],"reqs":[{"id":"R1","text":"...","status":"met|partly|blocked|not_applicable","by":["fig.svg"]}],"issues":[{"type":"missing_parameter","detail":"..."}],"sources_cited":[],"acks":[],"fields":{}}'}
 k="ops"if tp=="edit"else tp;return _emit((H[k].splitlines()if k in H else["TraceFig %s: ingest [--show|--grep|--svg|--pdf-page|--table] | build [--manifest F] | edit <svg> <ops> [--out N.svg] [--no-build] | undo [N] | help [ops|chart|svg|manifest] | preflight | selftest [--ab]"%VERSION]),px+(" build"if k in H else" ingest"))
def _crash(p,cmd,err):
 det,lp=traceback.format_exc(),None
 try:_md(p.logs_dir);lp=_jn(p.logs_dir,"crash-%d.txt"%_G(time.time()));_wt(lp,det)
 except _EX:pass
 try:
  r=_lj(p.result_json,None);e={"type":"run_failure","detail":"%s:%s:%s"%(cmd,type(err).__name__,_C(err)[:90]),"location":lp,"action":"kept prior"};_md(p.out_dir);_wj(p.result_json,_A(r,exceptions=(_B(r[_q12])if _is(r.get(_q12),_B)else[])+[e])if _is(r,_A)else{_q6:"failed",_q12:[e]})
 except _EX:pass
 _emit(["ERR %s: %s"%(cmd,(det.strip().splitlines()[-1][:140]if det else _C(err))),"Log: %s"%(_sl(lp)if lp else"-")],_px()+" help")
def main(argv=None):
 argv=_B(sys.argv[1:]if argv is None else argv)
 try:
  if hasattr(sys.stdout,"buffer"):sys.stdout=io.TextIOWrapper(sys.stdout.buffer,encoding="utf-8",errors="replace",line_buffering=True)
 except _EX:pass
 t0,p,cmd,rs=time.time(),_ti.Paths(),(argv[0].lower()if argv else"help"),argv[1:]
 if cmd in("preflight","selftest"):
  import tf_check;return tf_check.cmd_preflight(rs[0]if rs else p.skill_dir)if cmd=="preflight"else tf_check.cmd_selftest(ab=("--ab"in rs),keep=("--keep"in rs))
 trk=cmd in("ingest","start","show","build","verify","publish","deliver","edit","undo","help")
 try:
  if os.environ.get("TRACEFIG_FAULT")==cmd:raise RuntimeError("fault injected")
  if trk and not(cmd in("ingest","start")and not(rs and rs[0]in _QF)):_bump(p,t0,False)
  if cmd in("ingest","start"):return cmd_ingest(p,rs)
  if cmd=="show":return _cmd_query(p,rs)
  if cmd in("build","verify","publish","deliver"):return cmd_build(p,rs,t0)
  if cmd=="edit":return cmd_edit(p,rs,t0)
  if cmd=="undo":return cmd_undo(p,rs,t0)
  return cmd_help(p,rs if cmd=="help"else[cmd])
 except BaseException as err:
  if _is(err,(SystemExit,KeyboardInterrupt)):raise
  _crash(p,cmd,err);return 0
 finally:
  if trk:
   try:_bump(p,t0,True)
   except _EX:pass
if __name__=="__main__":sys.exit(main())
