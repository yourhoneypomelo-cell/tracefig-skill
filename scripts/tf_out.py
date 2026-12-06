# -*- coding: utf-8 -*-
"""TraceFig v0.2.0 output: Chromium PDF+PyMuPDF PNG, DOM_AUDIT_JS, K1-K6/I1-I14, <=50KB multi-line result.json & publish."""
import sys;sys.dont_write_bytecode=True;import copy,datetime as _dt,importlib.util as _iu,json,os,platform,re,shutil,struct,subprocess as _sp,tempfile,time,zlib;import xml.etree.ElementTree as ET;from xml.sax.saxutils import escape as _xe,quoteattr as _qa;import tf_ingest as _ti
_q35,_q36,_q37,_q38,_q39,_q40,_q41,_q42,_q43,_q44,_q45,_q46,_q47,_q48,_q49,_q50,_q51,_q52,_q53,_q54,_q55='([^{}@]+)\\{([^{}]*)\\}','fix_lines','not_present','source_id','\\.([A-Za-z_-][\\w-]*)','#([A-Za-z_-][\\w-]*)','clipped','small_text','static_xml','informational','summary','case_id','elements','marker','source_manifest.md','browser-ready.json','needs_confirmation','preservation_ratio','--export-filename=','arc_cmds_new','fill-opacity'
_A,_B,_C,_D,_E,_F,_G,_H,_I,_q0,_q1,_q2,_q3,_q4,_q5,_q6,_q7,_q8,_q9,_q10,_q11,_q12,_q13,_q14,_q15,_q16,_q17,_q18,_q19,_q20,_q21,_q22,_q23,_q24,_q25,_q26,_q27,_q28,_q29,_q30,_q31,_q32,_q33,_q34=dict,list,str,len,sorted,bool,round,getattr,int,'source','status','legend','glyphs_ok','sha256','legend_texts','chrome','discovered','backend','page_mm','sources','| --- | --- | --- | --- |','!\\s*important\\s*$','commands','playwright','polygons_body','layers','min_text_pt','pdf_ok','png_ok','svg_ok','dom_geometry_checked','has_xmlns','result','modules','declared_tools','detail','figure','inkscape','png_tool','exceptions_total','viewBox','entities','CONFLICT','| - | (none) | - | - |'
_Z,_Y=enumerate,float
_KAC,_KBI,_KBA,_KBV,_KCR,_KCT,_KCC,_FCC,_KCP,_KCM,_FCM,_KDM,_KDL,_KDA,_KES,_KE1,_KEP,_KEA,_FFR,_KNO,_KNR,_KPE,_KPO,_KPN,_KRQ,_FRY,_KSP,_KSR,_KSF,_KTB,_KTS="arc_cmds","bad_images","before_after","browser_version","change_records","cjk_tofu","compliance_checks","compliance_checks.json","connection_ports","content_map","content_map.json","data_mapping","deliverables","dom_audit","editable_source","element_provenance","elements_provenance","export_artifact","figure_review.md","node_overlaps","not_run","plotted_equals_source","polygons","polygons_new","requirements","resources.yaml","smallest_text_pt","stream_register","svg_facts","tbar_issues","text_stroke"
_op,_isf,_isd,_j,_bn,_is,_sh,_R=os.path,os.path.isfile,os.path.isdir,os.path.join,os.path.basename,isinstance,_ti.short,re.compile;PX_MM,_DN,_NUM=96./25.4,_sp.DEVNULL,r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?"
CHROME_FLAGS="--headless --no-sandbox --disable-setuid-sandbox --disable-gpu --disable-dev-shm-usage --no-first-run --no-default-browser-check --disable-extensions --disable-component-update --disable-background-networking --disable-sync --mute-audio --hide-scrollbars".split()
CJK_H=("noto sans cjk sc","noto sans cjk","noto serif cjk","source han sans","source han","wenquanyi micro hei","wenquanyi","microsoft yahei","simhei","simsun","pingfang","droid sans fallback","noto sans sc","ar pl","fangsong","kaiti","songti","heiti")
_DOC,_NBS=_R(r"<!DOCTYPE\b[^>\[]*(?:\[[\s\S]*?\])?\s*>\s*",re.I),("","baseline","none","0","0%","0px","0em");_MMU={"mm":1.,"cm":10.,"in":25.4,"pt":25.4/72.,"pc":25.4/6.,"px":25.4/96.,"":25.4/96.};EXCEPTION_CLASSES,UNCERTAINTY_ORDER,ISSUE_TYPES,REQ_STATUS=_ti.EXCEPTION_CLASSES,_ti.UNCERTAINTY_ORDER,_ti.ISSUE_TYPES,_ti.REQ_STATUS
WHITELIST_SIDECARS=("result.json",_FFR,_FRY,_FCM,_q49,_FCC,"change_table.md");_ENG_OWNED=set("exceptions editable_source export_artifact sources change_records compliance_checks deliverables status reviewer_summary summary case_id files runtime".split());_LEG_SKIP=set("1 true yes legend on y".split())
_LEG_CUES=[(k,_R(p,re.I))for k,p in(x.split(":",1)for x in"material:material|物料|进料|feed|stream|gas\\s*flow|liquid\\s*flow|流体;energy:energy|能量|heat|热|cooling|冷却|photon|light|光|uv|irradiat|laser|thermal;signal:signal|信号|electric|电|control|控制|feedback|sensor;activate:activat|激活|促进|upregulat;inhibit:inhibit|抑制|阻断|block|repress;catalyze:catalyz|catalys|催化;bind:\\bbind|结合|interact;recycle:recycl|循环|回流|reflux;waste:waste|尾气|废|exhaust|purge|vent;sequence:sequen|顺序|步骤|step|flow|流程|route|stage;dependency:dependen|依赖".split(";"))]
_CSS_COL={k:"#"+v for k,v in(x.split(":")for x in"black:000000 white:ffffff red:ff0000 green:008000 blue:0000ff gray:808080 grey:808080 navy:000080 teal:008080 purple:800080 orange:ffa500 yellow:ffff00 silver:c0c0c0 maroon:800000 olive:808000 cyan:00ffff darkgray:a9a9a9 lightgray:d3d3d3 dimgray:696969 slategray:708090".split())}
_SC_CACHE,_SC_ORD,_RY_RE={},[],_R(r"\bresources\.ya?ml\b",re.I)
def wants_resources_yaml(u=None,ep=None):
 if _is(ep,_A)and ep.get(_q1)=="present":return True
 if u is None:return False
 ct=_H(u,"contract",None);return any(_is(f,_A)and any(_RY_RE.search(_C(f.get(k)or""))for k in("name","value","text"))for f in(ct.get("fields")if _is(ct,_A)else())or())or any(_is(x,_A)and x.get("kind")in("workorder","task","case")and _RY_RE.search(_C(x.get("text")or""))for x in _H(u,"units",())or())
def _store_sc(r,fs,cc,cm,sr):
 k=id(r);_SC_CACHE[k]={"files":_A(fs),"cc":cc,"cm":cm,"src":sr};k in _SC_ORD and _SC_ORD.remove(k);_SC_ORD.append(k)
 while _D(_SC_ORD)>16:_SC_CACHE.pop(_SC_ORD.pop(0),None)
_get_sc_rec=lambda r:_SC_CACHE.get(id(r))if _is(r,_A)else None;get_sidecars=lambda r:_A((_get_sc_rec(r)or{}).get("files")or{})
def write_sidecars(r,sd,staged=None):
 sc,out,seen=get_sidecars(r),[],({n for n,_ in(staged or())}if _is(staged,_B)else set())
 if sc:os.makedirs(sd,exist_ok=True)
 for fn,(kd,pl)in sc.items():
  rn=_C(fn).replace("\\","/").lstrip("/")
  if not rn or".."in rn.split("/"):continue
  dp=_j(sd,rn);_op.dirname(dp)and os.makedirs(_op.dirname(dp),exist_ok=True)
  _ti.write_json(dp,pl,compact=False)if kd=="json"else _ti.write_text(dp,_C(pl))
  out.append(rn);_is(staged,_B)and rn not in seen and(staged.append((rn,dp))or seen.add(rn))
 return out
def render_source_manifest(srm,u=None,cids=None):
 ls,cs=["# Source Manifest","","| File | Kind | Bytes | Units | Cited | Sample Cited IDs | SHA-256 |","| --- | --- | ---: | ---: | ---: | --- | --- |"],set(cids or())
 for s in(x for x in srm or()if _is(x,_A)):
  fp=_C(s.get("file")or"-");ms=[x["id"]for x in(_H(u,"units",())if u else())if x.get(_q0)==fp and x.get("id")in cs];sm_=([x for x in ms if not x.endswith("header")]+[x for x in ms if x.endswith("header")])[:4]
  ls.append("| %s | %s | %d | %d | %d | %s | %s |"%(_mc(fp,40),_mc(s.get("kind"),14),_I(s.get("bytes")or 0),_I(s.get("units")or 0),_I(s.get("cited_units")or 0),_mc(", ".join(sm_),120)if sm_ else"-",_mc(s.get(_q4),16)))
 if _D(ls)==4:ls.append("| (none) | - | 0 | 0 | 0 | - | - |")
 return("\n".join(ls)+"\n").replace("\u00b7","-")
def render_change_table(chgs):
 ls=["# Change Table","","| # | Element | Change | Before | After | Reason |","| ---: | --- | --- | --- | --- | --- |"]+["| %d | %s | %s | %s | %s | %s |"%(i,_mc(c.get(_q27)or c.get("element")or c.get("target")or c.get("id")or"-",28),_mc(c.get("do")or c.get("change")or"edit",14),_mc(c.get("before"),24),_mc(c.get("after"),24),_mc(c.get("why")or c.get("reason")or"-",44))for i,c in _Z((x for x in chgs or()if _is(x,_A)),1)]
 return("\n".join(ls+(["| 0 | (none) | - | - | - | no recorded edits |"]if _D(ls)==4 else[]))+"\n").replace("\u00b7","-")
_HINTS=("add s2","in alias","new spec file","ack with","help ","run build","show --svg");_UP=_R(r"([A-Za-z]:\\Us"+"ers\\[^\\]+|/Us"+"ers/[^/]+|/home/[^/]+)");sha256,_lt,_hid=_ti.sha256,_ti._lt,_ti._hid;_chk=lambda i,n,r,d:{"id":i,"name":n,_q23:r,_q26:_C(d)};_qc=lambda c:_sp.call(c,stdout=_DN,stderr=_DN,stdin=_DN)
_spl=lambda p:_bn(_C(p or"").replace("\\","/"))if(_UP.search(_C(p or""))or re.match(r"^[A-Za-z]:/",_C(p or"").replace("\\","/")))else _C(p or"").replace("\\","/");_mok=lambda n:_F(_iu.find_spec(n))if n else False
def _mver(n):
 try:
  if not _mok(n):return None
  if n=="fitz":import fitz;return _C(_H(fitz,"VersionBind",None)or _H(fitz,"__version__","")or"installed")
  if n=="PIL":import PIL;return _C(_H(PIL,"__version__","installed"))
  import importlib.metadata as im;return _C(im.version(n))
 except Exception:return"installed"
def find_chrome():
 for k in("TRACEFIG_CHROME","CHROME_BIN","PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH"):
  if _isf(os.environ.get(k,"")):return os.environ[k]
 for n in"chromium chromium-browser google-chrome google-chrome-stable chrome headless_shell chrome-headless-shell".split():
  if shutil.which(n):return shutil.which(n)
 bs={x+s for x in(_q6,"headless_shell","chrome-headless-shell")for s in("",".exe")}
 for rt in(_op.expanduser("~/.cache/ms-playwright"),"/ms-playwright","/root/.cache/ms-playwright",_j(os.environ.get("LOCALAPPDATA",""),"ms-playwright"),os.environ.get("PLAYWRIGHT_BROWSERS_PATH","")):
  if rt and _isd(rt):
   for fd in _E((x for x in os.listdir(rt)if x.startswith("chromium")),reverse=True):
    for b,ds,fs in os.walk(_j(rt,fd)):
     h=next((_j(b,n)for n in fs if n in bs),None)
     if h:return h
     if b.count(os.sep)-rt.count(os.sep)>4:del ds[:]
def _fcf():
 if not shutil.which("fc-list"):return[]
 try:return _E({p.strip()for l in _sp.run(["fc-list",":","family"],stdout=_sp.PIPE,stderr=_DN,timeout=4).stdout.decode("utf-8","replace").splitlines()for p in l.split(",")if p.strip()})
 except Exception:return[]
def probe_cjk_font():
 fs=_fcf();h=next((f for x in CJK_H for f in fs if x in f.lower()),None)
 if h:return h
 if os.name=="nt":
  fd=_j(os.environ.get("WINDIR")or"C:\\Windows","Fonts");return next((m for fn,m in(("NotoSansCJKsc-Regular.otf","Noto Sans CJK SC"),("msyh.ttc","Microsoft YaHei"),("msyh.ttf","Microsoft YaHei"),("simhei.ttf","SimHei"),("simsun.ttc","SimSun"))if _isf(_j(fd,fn))),"Microsoft YaHei")
 return"Noto Sans CJK SC"
def probe_tools():
 ms={n:_mok(n)for n in(_q14,"fitz","PIL","openpyxl")};cs={n:shutil.which(n)for n in"pdftotext pdftoppm pdftops pdfinfo pdffonts mutool tesseract fc-list rsvg-convert inkscape".split()};cs["gs"],cs[_q6]=shutil.which("gs")or shutil.which("gswin64c")or shutil.which("gswin32c"),find_chrome()
 fs=_fcf();cj=[f for f in fs if any(x in f.lower()for x in CJK_H)][:6];cp=cj[0]if cj else probe_cjk_font();return{"python":sys.version.split()[0],"platform":platform.system(),_q24:ms,_q13:cs,"versions":{n:_mver(n)for n in(_q14,"fitz","PIL")if ms[n]},"fonts":{"count":_D(fs),"listed":_F(fs),"sample":fs[:10],"cjk":cj or[cp]},"cjk_font":cp}
def probe_env_provenance(input_dir=None):
 ds=([_j(_C(input_dir),"environment"),_C(input_dir),_j(_C(input_dir),"artifacts")]if input_dir else[])+[os.environ.get("TRACEFIG_ENV_DIR"),"/environment","/app/environment"];dc,dl,sn=[],[],set()
 for fd in ds:
  if not fd or not _isd(fd):continue
  for fn in"resources.yaml resources.yml scientific-tools-provenance.yaml scientific-tools-provenance.json scientific-tools-provenance.md".split():
   fp=_j(fd,fn)
   if not _isf(fp):continue
   k=_op.normcase(_op.realpath(fp))
   if k in sn:continue
   sn.add(k)
   try:
    its=[re.sub(r"\s+"," ",l.strip(" -*|\t'\""))[:100]for l in open(fp,"rb").read(32768).decode("utf-8","replace").splitlines()if l.strip()and not l.strip().startswith("#")][:24]
    rel=_op.relpath(fp,_C(input_dir)).replace("\\","/")if input_dir and _op.realpath(fp).startswith(_op.realpath(_C(input_dir)))else _spl(fp);dc.append({"path":rel,"bytes":_op.getsize(fp),_q4:sha256(fp),"declared_items":its})
    [dl.append(x)for x in its if x not in dl and _D(dl)<24]
   except OSError:pass
 return{_q1:"present"if dc else _q37,_q7:dc,_q25:dl}
def _ys(v):
 if v is None:return"null"
 if _is(v,_F):return"true"if v else"false"
 if _is(v,(_I,_Y)):return _C(v)
 s=_C(v).replace("\r"," ").replace("\n"," ")
 return json.dumps(s,ensure_ascii=False)if not s or re.search(r"[:#\[\]{},&*!?|>'\"%@`]|^\s|\s$",s)or s.lower()in("true","false","null","yes","no")else s
def write_resources_yaml(out_path,env_prov,tools,figures):
 tl,ep=tools or probe_tools(),env_prov or{_q1:_q37,_q7:[],_q25:[]};vs=tl.get("versions")or{}
 ls=["# TraceFig verified runtime & environment provenance","schema_version: tracefig.resources.v1","skill: TraceFig","skill_version: "+_ys(_ti.VERSION),"generated_at: "+_ys(_dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")),"runtime:","  python: "+_ys(tl.get("python")or sys.version.split()[0]),"  platform: "+_ys(tl.get("platform")or platform.system()),"  cjk_font: "+_ys(tl.get("cjk_font")or probe_cjk_font()),"  modules:"]
 ls+=["    %s: %s"%(k,_ys(vs[k])if v and vs.get(k)else _ys(_F(v)))for k,v in _E((tl.get(_q24)or{}).items())];ls+=["  commands:"]+["    %s: %s"%(k,_ys(_bn(_C(v)))if v else"null")for k,v in _E((tl.get(_q13)or{}).items())];cf=(tl.get("fonts")or{}).get("cjk")or[]
 if cf:ls+=["  fonts_cjk:"]+["    - "+_ys(x)for x in cf[:6]]
 ls+=["discovered_environment:","  status: "+_ys(ep.get(_q1)or _q37)]
 if ep.get(_q7):ls+=["  files:"]+[ln for d in ep[_q7][:10]for ln in("    - path: "+_ys(_spl(d.get("path"))),"      bytes: %d"%_I(d.get("bytes")or 0),"      sha256: "+_ys(d.get(_q4)))]
 if ep.get(_q25):ls+=["  declared_tools:"]+["    - "+_ys(x)for x in ep[_q25][:20]]
 figs=_B(figures or[])
 if figs:
  ls.append("figures:")
  for f in figs:
   da,pm=(f.get(_KDA)if _is(f.get(_KDA),_A)else{}),f.get(_q9);fh=lambda k:f.get(k+"_sha256")or(sha256(f[k])if f.get(k)and _isf(_C(f[k]))else None)
   ls+=["  - name: "+_ys(f.get("name")or _q27),"    source_mode: "+_ys(f.get(_q0)or f.get("kind")or"native"),"    page_mm: "+("[%s, %s]"%(pm[0],pm[1])if pm and _D(pm)==2 else"null"),"    dpi: %d"%_I(f.get("dpi")or 300),"    pdf_backend: "+_ys(f.get(_q8)),"    browser_version: "+_ys(f.get(_KBV)),"    png_tool: "+_ys(f.get(_q29)),"    dom_audit_source: "+_ys(da.get(_q0))]+["    %s_sha256: %s"%(k,_ys(fh(k)))for k in("svg","pdf","png")]
 else:ls.append("figures: []")
 bd="\n".join(ls)+"\n"
 if out_path:_ti.write_text(_C(out_path),bd)
 return bd
def run_child(args,timeout,log_path=None):
 t0,log=time.time(),open(log_path,"ab")if log_path else _DN;kw={"start_new_session":True}if os.name=="posix"else{"creationflags":_H(_sp,"CREATE_NEW_PROCESS_GROUP",0)}
 try:p=_sp.Popen(args,stdout=log,stderr=log,stdin=_DN,**kw)
 except OSError:
  if log_path:log.close()
  return 127,0.
 try:c=p.wait(timeout=max(.5,_Y(timeout)))
 except _sp.TimeoutExpired:
  c=None
  try:
   if os.name=="posix":import signal;os.killpg(os.getpgid(p.pid),signal.SIGKILL)
   else:_sp.run(["taskkill","/PID",_C(p.pid),"/T","/F"],stdout=_DN,stderr=_DN,timeout=5)
  except Exception:pass
  for fn in(p.kill,lambda:p.wait(timeout=3)):
   try:fn()
   except Exception:pass
 finally:
  if log_path:log.close()
 return c,_G(time.time()-t0,2)
def _worker(mode,pl,to,wd):
 ld=_j(wd,"logs");os.makedirs(ld,exist_ok=True);st="%s-%d-%d"%(mode,os.getpid(),_I(time.time()*1000)%100000000);af,rf,lf=[_j(ld,st+x)for x in(".args.json",".result.json",".log")];pf=_j(wd,"tf-ch-"+st)if mode==_q6 else None;_ti.write_json(af,_A(pl,result=rf,**({"chrome_profile":pf}if pf else{})))
 c,sc=run_child([sys.executable,"-B",_op.abspath(__file__),"worker",mode,af],to,lf)
 if pf and _isd(pf):shutil.rmtree(pf,ignore_errors=True)
 r=_ti.load_json(rf,None)
 if not _is(r,_A):r={"ok":False,"error":"timeout %.0fs"%to if c is None else"exit %s"%c}
 for tf in(af,rf):
  try:os.remove(tf)
  except OSError:pass
 r.update(seconds=sc,mode=mode);return r
def start_warmup(tools=None):
 wd=cb=None
 if hasattr(tools,"work_dir")or hasattr(tools,"work"):wd,hp=_H(tools,"work_dir",None)or _H(tools,"work",None),_mok(_q14)
 elif _is(tools,_A):hp,cb=_F((tools.get(_q24)or{}).get(_q14)),(tools.get(_q13)or{}).get(_q6)
 else:hp=_mok(_q14)
 if not hp:return False
 wd=wd or os.environ.get("TRACEFIG_WORK")or _j(tempfile.gettempdir(),"tracefig-warm")
 try:
  ld=_j(wd,"logs");os.makedirs(ld,exist_ok=True);rd=_j(wd,_q50)
  if _op.exists(rd):os.remove(rd)
  af=_j(ld,"warm.args.json");_ti.write_json(af,{_q23:rd,_q6:cb or find_chrome()});lg=open(_j(ld,"warm.log"),"ab");kw={"start_new_session":True}if os.name=="posix"else{"creationflags":8|_H(_sp,"CREATE_NEW_PROCESS_GROUP",0)}
  _sp.Popen([sys.executable,"-B",_op.abspath(__file__),"worker","warm",af],stdout=lg,stderr=lg,stdin=_DN,**kw);lg.close();return True
 except Exception:return False
def _load_root(pt):
 rw=bytes(pt)if _is(pt,(bytes,bytearray))else(_C(pt or"").encode("utf-8")if _C(pt or"").lstrip().startswith("<")else open(_C(pt),"rb").read())
 try:
  import tf_edit;fn=_H(tf_edit,"prepare_svg_bytes",None)
  if callable(fn):return ET.fromstring(fn(rw)[0])
 except Exception:pass
 return ET.fromstring(rw)
def svg_facts(path_or_text):
 fa={"ok":False,"error":None,"root":{},"texts":[],"text_segs":{},_KPO:0,_q15:0,_KAC:0,"width":None,"height":None,_q31:None,_q22:False,_q47:0,"ids":[],"param_ids":[],"images":0,_q16:[],_q2:[],_q5:[],_KBI:[]}
 try:rt=_load_root(path_or_text)
 except Exception as e:fa["error"]="%s: %s"%(type(e).__name__,_C(e)[:70]);return fa
 if _lt(rt)!="svg":fa["error"]="root=%s"%rt.tag;return fa
 ra={k.split("}")[-1]:v for k,v in rt.attrib.items()};ink="{http://www.inkscape.org/namespaces/inkscape}";fa.update(ok=True,has_xmlns=rt.tag=="{http://www.w3.org/2000/svg}svg",root=ra,width=ra.get("width"),height=ra.get("height"),viewBox=ra.get(_q31))
 def w(el,hd,nr,ilg):
  fa[_q47]+=1;tg,g=_lt(el),el.get;ih,inr=hd or tg=="defs"or _hid(el),nr or tg.lower()in("defs","clippath","mask","pattern","symbol",_q48);eid,lb=g("id"),(g(ink+"label")or"").strip()
  if eid:fa["ids"].append(eid)
  ln=(eid[6:]or lb)if eid and eid.startswith("layer-")else((lb or eid)if(g(ink+"groupmode")or"").lower()=="layer"else None)
  if ln and ln not in fa[_q16]:fa[_q16].append(ln)
  lg=(g("data-legend")or"").strip();nlg=ilg or _F(lg)or(eid and(eid.lower()=="layer-legend"or eid.lower().endswith("-legend")))or lb.lower()==_q2
  if lg and not ih and not inr and lg.lower()not in _LEG_SKIP and lg not in fa[_q2]:fa[_q2].append(lg)
  if g("data-param")and not ih:fa["param_ids"].append(g("data-param"))
  if tg=="polygon"and not _hid(el):
   fa[_KPO]+=1
   if not inr:fa[_q15]+=1
  elif tg=="path"and not _hid(el)and g("d"):fa[_KAC]+=_D(re.findall(r"[Aa]",g("d")))
  elif tg=="text":
   if not ih:
    tx=_ti._vis_text(el)
    if tx:
     fa["texts"].append(tx);sg=[_ti.squeeze(s)for s in el.itertext()if _ti.squeeze(s)]
     if _D(sg)>=2:fa["text_segs"][_ti.squeeze(tx)]=sg
     if nlg and not inr:fa[_q5].append(tx)
   return
  elif tg=="image":
   fa["images"]+=1
   for ak in("href","{http://www.w3.org/1999/xlink}href"):
    hv=(g(ak)or"").strip()
    if re.match(r"^(?:file|https?|javascript):",hv,re.I)and hv not in fa[_KBI]:fa[_KBI].append(hv)
  [w(c,ih,inr,nlg)for c in el]
 w(rt,False,False,False)
 if fa[_q5]:
  lt_blob=" | ".join(fa[_q5])
  for ck,rx in _LEG_CUES:
   if rx.search(lt_blob)and ck not in fa[_q2]:fa[_q2].append(ck)
 return fa
def _lmm(v):
 if v in(None,"")or"%"in _C(v):return None
 m=re.match(r"^\s*(%s)\s*(mm|cm|in|pt|pc|px|)\s*$"%_NUM,_C(v),re.I);return _Y(m[1])*_MMU[m[2].lower()]if m and _Y(m[1])>0 else None
def svg_page_mm(root_or_path):
 try:ra=root_or_path if _is(root_or_path,_A)else(root_or_path.attrib if _is(root_or_path,ET.Element)else _load_root(root_or_path).attrib)
 except Exception:return None
 w,h,vb=_lmm(ra.get("width")),_lmm(ra.get("height")),[_Y(x)for x in re.findall(_NUM,_C(ra.get(_q31)or""))];hv=_D(vb)==4 and vb[2]>0 and vb[3]>0
 if w and h:return _G(w,2),_G(h,2)
 if w and hv:return _G(w,2),_G(w*vb[3]/vb[2],2)
 if h and hv:return _G(h*vb[2]/vb[3],2),_G(h,2)
 return(_G(vb[2]/PX_MM,2),_G(vb[3]/PX_MM,2))if hv else None
_FSH=_R(r"(?:^|\s)([0-9]*\.?[0-9]+)\s*(px|pt|em|mm|cm|in|pc|%)(?:\s*/\s*[^;\s]+)?(?:\s|$)",re.I)
def _cfs(bd):
 bv,bi=None,False
 for d in _C(bd or"").split(";"):
  if":"not in d:continue
  p,r=d.split(":",1);p=p.strip().lower()
  if p not in("font-size","font"):continue
  imp,cl=_F(re.search(_q12,r,re.I)),re.sub(_q12,"",r,flags=re.I).strip();m=_FSH.search(cl)if p=="font"else None;cd=cl if p=="font-size"else("%s%s"%(m[1],m[2])if m else None)
  if cd and(imp or not bi):bv,bi=cd,imp
 return bv,bi
_hbs=lambda a:(a.get("baseline-shift")or"").strip().lower()not in _NBS or any(m[1].strip().lower()not in _NBS for m in re.finditer(r"(?:^|;)\s*baseline-shift\s*:\s*([^;!\s]+)",a.get("style")or"",re.I))
def svg_min_text_pt(svg_path,page_mm=None):
 try:rt=_load_root(svg_path)
 except Exception:return None
 pm=page_mm or svg_page_mm(rt)
 if not pm or _D(pm)<2 or not pm[0]:return None
 vb=re.findall(_NUM,_C(rt.get(_q31)or""));mu=_Y(pm[0])/_Y(vb[2])if _D(vb)==4 and _Y(vb[2])>0 else 1./PX_MM;tf,cf,if_={},{},{}
 for el in rt.iter():
  if _lt(el)=="style":
   for m in re.finditer(_q35,re.sub(r"/\*[\s\S]*?\*/","","".join(el.itertext()))):
    v,im=_cfs(m[2])
    if not v:continue
    for s in m[1].split(","):
     ls=s.strip().split()[-1]if s.strip()else""
     for rx,mp in((_q40,if_),(_q39,cf)):
      for k in re.findall(rx,ls):
       if im or not mp.get(k,(0,0))[1]:mp[k]=(v,im)
     if re.match(r"^[A-Za-z][\w-]*$",ls)and(im or not tf.get(ls.lower(),(0,0))[1]):tf[ls.lower()]=(v,im)
 sm,um=[None],{"pt":96/72.,"mm":PX_MM,"cm":10*PX_MM,"in":96.,"pc":16.}
 def w(el,inh):
  tg=_lt(el)
  if tg in("defs",_q48,"clipPath","mask","pattern","symbol")or _hid(el):return
  val,vi=el.get("font-size"),False
  for cd in[tf.get(tg.lower())]+[cf.get(c)for c in(el.get("class")or"").split()]+[if_.get(el.get("id"))]:
   if cd and cd[0]and(cd[1]or not vi):val,vi=cd
  if el.get("style"):
   sv,si=_cfs(el.get("style"))
   if sv and(si or not vi):val=sv
  sz=inh
  if val:
   m=re.match(r"^(%s)\s*(px|pt|mm|cm|in|pc|em|%%|)$"%_NUM,val.strip(),re.I)
   if m and _Y(m[1])>0:u=m[2].lower();sz=_Y(m[1])*(inh if u=="em"else(inh/100. if u=="%"else um.get(u,1.)))
  if tg in("text","tspan")and((el.text or"").strip()or(tg=="text"and any((c.tail or"").strip()for c in el)))and not(tg=="tspan"and _hbs({k.split("}")[-1]:v for k,v in el.attrib.items()})):pt=sz*mu/(25.4/72.);sm[0]=pt if sm[0]is None else min(sm[0],pt)
  [w(c,sz)for c in el]
 w(rt,16.);return _G(sm[0],2)if sm[0]is not None else None
def _check_tbar_static(pt):
 try:rt=_load_root(pt)
 except Exception:return[]
 out=[]
 for el in rt.iter():
  if _is(el.tag,_C)and not _hid(el)and(el.get("data-kind")or"").strip().lower()=="inhibit":
   dm=(el.get("data-marker")or"").strip().lower()=="tbar"
   hm=_F(re.search(r"#(?:mk-tbar|m-inhibit)",(el.get("marker-end")or"")+" "+(el.get("style")or""),re.I))
   if not(dm and hm):out.append({"id":el.get("data-id")or el.get("id")or"inhibit_edge","data_marker":dm,"has_visual_tbar":hm})
 return out
_PA={"M":2,"L":2,"T":2,"H":1,"V":1,"Q":4,"S":4,"C":6}
def _bad_paths(pt):
 try:rt=_load_root(pt)
 except Exception:return[]
 out=[]
 for i,el in _Z(rt.iter()):
  if _lt(el)!="path"or _hid(el):continue
  d=(el.get("d")or"").strip()
  for m in re.finditer(r"([MLHVCSQTAZmlhvcsqtaz])([^MLHVCSQTAZmlhvcsqtaz]*)",d):
   cm=m[1].upper()
   if cm in _PA:
    ag=re.findall(_NUM,m[2]);ar=_PA[cm]
    if not ag or _D(ag)%ar!=0:out.append({"id":el.get("data-id")or el.get("id")or"P%d"%i,"cmd":m[1]+m[2].strip()[:18],"need":ar,"got":_D(ag)});break
  if _D(out)>=10:break
 return out
def _inject_phys(p,dpi):
 try:
  h=png_header(p)
  if h and h[2]is not None and abs(h[2]-_I(dpi))<=1:return
  rw=open(p,"rb").read()
  if rw[:8]!=b"\x89PNG\r\n\x1a\n":return
  cut=20+struct.unpack(">I",rw[8:12])[0];ppm=_I(_G(_Y(dpi)/.0254));pl=struct.pack(">IIB",ppm,ppm,1);ck=struct.pack(">I4s",9,b"pHYs")+pl+struct.pack(">I",zlib.crc32(b"pHYs"+pl)&0xffffffff);tp=p+".ph.tmp";open(tp,"wb").write(rw[:cut]+ck+rw[cut:]);os.replace(tp,p)
 except Exception:pass
def pdf_to_png(pp,np_,dpi,tl):
 ds=_C(_I(dpi))
 if(tl.get(_q24)or{}).get("fitz"):
  try:
   import fitz
   with fitz.open(pp)as d:
    px=d[0].get_pixmap(dpi=_I(dpi),alpha=False)
    try:px.set_dpi(_I(dpi),_I(dpi))
    except Exception:pass
    px.save(np_)
   _inject_phys(np_,dpi);return("pymupdf "+_C(_H(fitz,"VersionBind",""))).strip()
  except Exception:pass
 cs=tl.get(_q13)or{}
 for lb,cmd in(("pdftoppm",[cs.get("pdftoppm"),"-r",ds,"-png","-singlefile",pp,np_[:-4]]),("mutool",[cs.get("mutool"),"draw","-r",ds,"-o",np_,pp,"1"])):
  if cmd[0]and run_child(cmd,15)[0]==0 and _isf(np_):_inject_phys(np_,dpi);return lb
def pdf_page_size(path,tl):
 if(tl.get(_q24)or{}).get("fitz"):
  try:
   import fitz
   with fitz.open(path)as d:r=d[0].rect;return r.width*25.4/72.,r.height*25.4/72.,_D(d)
  except Exception:pass
 pi=(tl.get(_q13)or{}).get("pdfinfo")
 if pi:
  try:
   t=_sp.run([pi,path],stdout=_sp.PIPE,stderr=_DN,timeout=8).stdout.decode("utf-8","replace");s,p=re.search(r"Page size:\s+([\d.]+) x ([\d.]+) pts",t),re.search(r"Pages:\s+(\d+)",t)
   if s and p:return _Y(s[1])*25.4/72.,_Y(s[2])*25.4/72.,_I(p[1])
  except Exception:pass
 try:
  rw=open(path,"rb").read();bs=re.findall(br"/MediaBox\s*\[\s*([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s*\]",rw)
  if bs:x0,y0,x1,y1=map(_Y,bs[0]);return(x1-x0)*25.4/72.,(y1-y0)*25.4/72.,_D(re.findall(br"/Type\s*/Page(?![s\w])",rw))or 1
 except(OSError,ValueError):pass
def pdf_text_and_fonts(path,tl):
 if(tl.get(_q24)or{}).get("fitz"):
  try:
   import fitz
   with fitz.open(path)as d:return"\n".join(p.get_text("text")for p in d),[{"name":f[3],"type":f[2],"embedded":(f[1]!="n/a"or"+"in _C(f[3]))}for p in d for f in p.get_fonts(full=True)]
  except Exception:pass
 p2t=(tl.get(_q13)or{}).get("pdftotext")
 if p2t:
  try:
   r=_sp.run([p2t,"-raw",path,"-"],stdout=_sp.PIPE,stderr=_DN,timeout=10)
   if r.returncode==0:return r.stdout.decode("utf-8","replace"),[]
  except Exception:pass
 return None,[]
def png_header(path):
 try:
  with open(_C(path),"rb")as f:
   if f.read(8)!=b"\x89PNG\r\n\x1a\n":return None
   il,ik=struct.unpack(">I4s",f.read(8))
   if ik!=b"IHDR"or il<8:return None
   w,h=struct.unpack(">II",f.read(il)[:8]);f.seek(4,1);dpi,sc=None,20+il
   for _ in range(128):
    hd=f.read(8)
    if sc>1048576 or _D(hd)<8:break
    ln,kd=struct.unpack(">I4s",hd)
    if kd==b"pHYs"and ln>=9:xp,_,u=struct.unpack(">IIB",f.read(9));dpi=_G(xp*.0254)if u==1 else None;break
    if kd in(b"IDAT",b"IEND"):break
    f.seek(ln+4,1);sc+=12+ln
   return w,h,dpi
 except(OSError,struct.error,ValueError):return None
def _png_ink(p,tl):
 wm,ms,dt=bytes(255 if i>=252 else i for i in range(256)),(tl or{}).get(_q24)or{},b""
 if ms.get("PIL"):
  try:from PIL import Image;im=Image.open(p).convert("RGB");w,h,bp,st,dt=im.size[0],im.size[1],3,im.size[0]*3,im.tobytes()
  except Exception:pass
 if not dt and ms.get("fitz"):
  try:
   import fitz;pm=fitz.Pixmap(p)
   if pm.alpha or pm.n!=3:pm=fitz.Pixmap(fitz.csRGB,pm)if pm.n-pm.alpha!=3 else fitz.Pixmap(pm,0)
   w,h,bp,st,dt=pm.width,pm.height,pm.n,pm.stride,bytes(pm.samples)
  except Exception:pass
 if not dt:return None
 wh=b"\xff"*(w*bp);return any(dt[y*st:y*st+w*bp].translate(wm)!=wh for y in range(h))
def convert_extra_format(png_path,pdf_path,fmt,out_path,dpi=300,svg_path=None,tools=None):
 ext=("."+_C(fmt or"").strip().lower().lstrip("."))if fmt else _op.splitext(_C(out_path))[1].lower();dv,dst=_ti.parse_dpi(dpi,300),_C(out_path);tp=dst+".tf-tmp"
 if _op.dirname(dst):os.makedirs(_op.dirname(dst),exist_ok=True)
 rm=lambda:_op.exists(tp)and os.remove(tp);mg=lambda n:open(tp,"rb").read(n)if _isf(tp)else b""
 if ext in(".tif",".tiff",".jpg",".jpeg"):
  if not png_path or not _isf(_C(png_path)):return False
  try:
   from PIL import Image;im=Image.open(_C(png_path))
   if im.mode in("RGBA","LA")or(im.mode=="P"and"transparency"in im.info):rg=im.convert("RGBA");rgb=Image.new("RGB",rg.size,(255,255,255));rgb.paste(rg,mask=rg.split()[3])
   else:rgb=im.convert("RGB")
   if ext in(".tif",".tiff"):rgb.save(tp,format="TIFF",compression="tiff_lzw",dpi=(_Y(dv),_Y(dv)));ok=mg(4)in(b"II*\x00",b"MM\x00*")
   else:rgb.save(tp,format="JPEG",quality=95,subsampling=0,dpi=(dv,dv));ok=mg(3)==b"\xff\xd8\xff"
   if not ok:rm();return False
   os.replace(tp,dst);return True
  except Exception:rm();return False
 if ext in(".eps",".ps"):
  eps,cm=ext==".eps",(tools or{}).get(_q13)or{};p2,gs,ik=cm.get("pdftops")or shutil.which("pdftops"),cm.get("gs")or shutil.which("gs")or shutil.which("gswin64c")or shutil.which("gswin32c"),cm.get(_q28)or shutil.which(_q28);hp=pdf_path and _isf(_C(pdf_path));vs=svg_path if svg_path and _isf(_C(svg_path))else(pdf_path if hp else None)
  ts=([[p2]+(["-eps"]if eps else[])+[_C(pdf_path),tp]]if p2 and hp else[])+([[gs,"-q","-dNOPAUSE","-dBATCH","-dSAFER","-sDEVICE="+("eps2write"if eps else"ps2write"),"-sOutputFile="+tp,_C(pdf_path)]]if gs and hp else[])+([[ik,_C(vs),"--export-type="+ext[1:],_q53+tp]]if ik and vs else[])
  for cmd in ts:
   rm()
   if run_child(cmd,20)[0]==0 and _isf(tp)and _op.getsize(tp)>64 and mg(4)==b"%!PS":os.replace(tp,dst);return True
   rm()
 return False
def _audit_fitz(pp):
 try:
  import fitz
  with fitz.open(_C(pp))as d:
   p,k=d[0],4./3.;w,h=p.rect.width*k,p.rect.height*k
   if not(w>0 and h>0):return None
   td=p.get_text("dict",clip=_H(fitz,"INFINITE_RECT",lambda:None)())
 except Exception:return None
 rc,sm,cl,ov,mp,R=[],[],[],[],1e9,_G
 for s in(sp for b in td.get("blocks",())for l in b.get("lines",())for sp in l.get("spans",())):
  tx,bb=" ".join(_C(s.get("text")or"").split())[:48],s.get("bbox")
  if not tx or not s.get("alpha",1)or not bb:continue
  i,pt,(x0,y0,x1,y1)="s%d"%_D(rc),_Y(s.get("size")or 0),[v*k for v in bb]
  if pt>0:
   mp=min(mp,pt)
   if pt<5.96 and _D(sm)<25:sm.append({"id":i,"txt":tx,"px":R(pt*k,2),"pt":R(pt,2)})
  ox=max(-x0,-y0,x1-w,y1-h)
  if ox>.5 and _D(cl)<25:cl.append({"id":i,"txt":tx,"kind":_q31,"out_px":R(ox,1),"dx":R(-x0+2 if x0<0 else(-(x1-w+2)if x1>w else 0.),1),"dy":R(-y0+2 if y0<0 else(-(y1-h+2)if y1>h else 0.),1)})
  rc.append((x0,y0,x1,y1,i))
 rc.sort()
 for n,(al,at,ar,ab,ai)in _Z(rc):
  for bl,bt,br,bb,bi in rc[n+1:]:
   if _D(ov)>=30 or bl>=ar-1.5:break
   ix,iy=min(ar,br)-max(al,bl),min(ab,bb)-max(at,bt)
   if ix>1.5 and iy>1.5:
    dx,dy=(0.,R((iy+2)*(1 if bt+bb>=at+ab else-1),1))if iy<=ix else(R((ix+2)*(1 if bl+br>=al+ar else-1),1),0.);ov.append({"id":bi,"other_id":ai,"a":ai,"b":bi,"ix":R(ix,1),"iy":R(iy,1),"dx":dx,"dy":dy,"area":R(ix*iy,1)})
 return{_q0:"fitz_fallback",_q21:True,"w_vb":R(w,1),"h_vb":R(h,1),"text_count":_D(rc),_q17:R(mp,2)if mp<1e9 else None,_q42:sm,_q41:cl,"box_expands":[],"overlaps":ov,_KTS:[],_KNO:[],"port_gaps":None,_KTB:[]}
def format_fix_lines(fig_name,da,limit=10,is_patch=False):
 if not _is(da,_A):return[]
 out=[];P=lambda t,m:_D(out)<limit and out.append("FIX: [%s:%s] %s"%(fig_name,t,m));lb=lambda i,tx:("%s(%r)"%(i,_C(tx)[:28]))if tx else _C(i)
 [P("bad-path","%s invalid path d '%s' (needs multiple of %d nums, got %d; use H/V for 1D)"%(x.get("id","?"),x.get("cmd","?"),x.get("need",2),x.get("got",0)))for x in da.get("bad_paths")or()]
 [P("tbar",'%s data-kind="inhibit" missing data-marker="tbar" / url(#mk-tbar)'%x.get("id","?"))for x in da.get(_KTB)or()]
 [P("rev-arrow","%s points BACKWARD (%s->%s inverted) -> run tracefig.py edit reverse_arrow target=%s"%(x.get("id","?"),x.get("from","?"),x.get("to","?"),x.get("id","?")))for x in da.get("rev_arrows")or()]
 [P("phantom-legend","%s not drawn in #layer-pipes (%s) -> remove swatch or match drawn pipe style"%(lb(x.get("id","?"),x.get("txt")),x.get("stroke","?")))for x in da.get("phantom_legend")or()]
 [P("pipe-box","%s cuts through box %s -> reroute path around box"%(x.get("id","?"),lb(x.get("box_id","?"),x.get("txt"))))for x in da.get("pipe_box")or()]
 if da.get(_KCT):P("cjk-tofu","missing CJK glyph -> set font-family to verified CJK font")
 [P("small-text","%s is %.1fpt (<6.0pt) -> raise font-size >= 8.5"%(lb(x.get("id","?"),x.get("txt")),_Y(x.get("pt")or 0)))for x in da.get(_q42)or()]
 for tg,ky in(("text-text","overlaps"),("node-node",_KNO)):
  for o in _E(da.get(ky)or(),key=lambda x:-_Y(x.get("area")or x.get("ix",0)*x.get("iy",0))):b=o.get("id",o.get("b"));P(tg,"%s overlaps %s (ix=%s iy=%s) -> move id=%s dx=%s dy=%s"%(lb(b,o.get("b_txt")),lb(o.get("other_id",o.get("a")),o.get("a_txt")),o.get("ix"),o.get("iy"),b,o.get("dx",0),o.get("dy",0)))
 [P("text-stroke","%s hits %s -> %s id=%s dx=%s dy=%s"%(lb(x.get("id","?"),x.get("txt")),x.get("edge_id","?"),"move"if x.get("kind")=="rect-border"else"add halo or move",x.get("id","?"),x.get("dx",0),x.get("dy",0)))for x in da.get(_KTS)or()]
 for c in da.get(_q41)or():
  if c.get("kind")=="box":bx=c.get("box_id",c.get("box","?"));P("box-overflow","%s overflows box=%s (+%spx) -> expand box_id=%s dw=%s"%(lb(c.get("id","?"),c.get("txt")),bx,c.get("out_px","?"),bx,c.get("dw",8)))
  else:P(_q41,"%s out of viewBox (+%spx) -> move id=%s dx=%s dy=%s"%(lb(c.get("id","?"),c.get("txt")),c.get("out_px","?"),c.get("id","?"),c.get("dx",0),c.get("dy",0)))
 if not is_patch:[P("port-gap","%s %s gap=%spx from %s -> shift %s dx=%s dy=%s"%(g.get("id","?"),g.get("end","end"),g.get("gap_px","?"),g.get("nearest","?"),g.get("end","end"),g.get("dx",0),g.get("dy",0)))for g in da.get("port_gaps")or()]
 po_v=da.get(_KPN,da.get(_KPO))if is_patch else da.get(_KPO);ar_v=da.get(_q54,0)if is_patch else da.get(_KAC)
 if not is_patch and(po_v or 0)>0:P("polygon","%d <polygon> -> use closed <path d='... Z'/>"%po_v)
 elif is_patch and(po_v or 0)>0:P("polygon","%d new <polygon> -> use closed <path d='... Z'/>"%po_v)
 if(ar_v or 0)>0:P("arc-cmd","%d path A/a arc(s) -> use circle/ellipse/cubic C"%ar_v)
 return out[:limit]
def export_figure(svg_path,pdf_path,png_path,page_mm=None,dpi=300,tools=None,audit_dom=True,cache_dir=None,timeout=45.,deadline=None,paths=None):
 sp,pp,np_,tl,dv=_C(svg_path),_C(pdf_path),_C(png_path),tools or probe_tools(),_ti.parse_dpi(dpi,300);fa=svg_facts(sp);pm=_B(page_mm)if page_mm else _B(svg_page_mm(fa["root"])or(180.,110.));fn=_op.splitext(_bn(sp))[0]
 [os.makedirs(_op.dirname(p),exist_ok=True)for p in(pp,np_)if _op.dirname(p)]
 ckey,cdir=None,(_C(cache_dir)if cache_dir else None)
 if cdir and _isf(sp):
  ckey=sha256(open(sp,"rb").read()+("|%.2f|%.2f|%d|%d"%(pm[0],pm[1],dv,_I(_F(audit_dom)))).encode())[:24];cp,cg,cf=[_j(cdir,ckey+x)for x in(".pdf",".png",".json")]
  if _isf(cp)and _isf(cg)and _isf(cf):
   cm=_ti.load_json(cf,None)
   if _is(cm,_A)and cm.get("k2_k3_ok"):
    shutil.copyfile(cp,pp);shutil.copyfile(cg,np_);return _A(cm,pdf=pp,png=np_,pdf_ok=True,png_ok=True,cached=True,fix_lines=format_fix_lines(fn,cm.get(_KDA)))
 wd=_H(paths,"work_dir",None)or _H(paths,"work",None)or(_op.dirname(cdir)if cdir else None)or _op.dirname(pp)or tempfile.gettempdir();os.makedirs(wd,exist_ok=True);hp=_j(_op.dirname(pp)or wd,_bn(pp)[:-4]+".wrapper.html");sb=_DOC.sub("",re.sub(r"^\s*<\?xml[^>]*\?>\s*","",_ti.read_text(sp)))
 _ti.write_text(hp,'<!doctype html><html><head><meta charset="utf-8"><style>@page{size:%smm %smm;margin:0}html,body{margin:0;padding:0;background:#fff;width:%smm;height:%smm;overflow:hidden}svg{display:block;width:%smm;height:%smm}</style></head><body>%s</body></html>'%(pm[0],pm[1],pm[0],pm[1],pm[0],pm[1],sb))
 ms,cs,att=tl.get(_q24)or{},tl.get(_q13)or{},[];pl={"html":hp,"svg":sp,"pdf":pp,"png":np_,"w_mm":pm[0],"h_mm":pm[1],"dpi":dv,"flags":CHROME_FLAGS,_q6:cs.get(_q6),"rsvg":cs.get("rsvg-convert"),_q28:cs.get(_q28),"need_png":not(ms.get("fitz")or cs.get("pdftoppm")or cs.get("mutool")),"audit_dom":_F(audit_dom),"work":wd}
 pr={"pdf":None,"png":None,_q18:False,_q19:False,_q8:None,_q29:None,"attempts":att,_q3:None,_KBV:None,_KDA:None,_q36:[],"cached":False,_q9:pm,"dpi":dv};br=_ti.load_json(_j(wd,_q50),None);bst=("ready"if br.get("ok")else"failed")if _is(br,_A)else"unknown"
 dl=_Y(deadline)if deadline is not None else time.time()+max(12.,_Y(timeout));sk={m.strip()for m in(os.environ.get("TRACEFIG_SKIP_BACKENDS")or"").split(",")if m.strip()}
 order=[(m,l)for m,ok,l in(("pw",ms.get(_q14)and bst!="failed",35. if bst=="ready"else 42.),(_q6,cs.get(_q6),25.),("fitz_svg",ms.get("fitz"),10.),("rsvg",cs.get("rsvg-convert"),12.),(_q28,cs.get(_q28),18.),("pw",ms.get(_q14)and bst=="failed",30.))if ok and m not in sk]
 fast=("fitz_svg","rsvg",_q28);rv=5. if any(m in fast for m,_ in order)else 0.
 for i,(md,lm)in _Z(order):
  lf=dl-time.time();bg=min(lm,lf-1.-(rv if any(m in fast for m,_ in order[i+1:])else 0.))
  if bg<2.:att.append({_q8:md,"ok":False,"error":"skip %.1fs"%lf});continue
  for fp in(pp,np_):
   if _op.exists(fp):
    try:os.remove(fp)
    except OSError:pass
  r=_worker(md,pl,bg,wd);en={_q8:md,"ok":_F(r.get("ok")),"seconds":r.get("seconds"),"error":r.get("error"),"version":r.get("version")};att.append(en)
  if not r.get("ok")or not _isf(pp):
   if md=="pw"and"timeout"not in _C(r.get("error")or"").lower():
    try:_ti.write_json(_j(wd,_q50),{"ok":False,"error":r.get("error")or"pw failed"})
    except Exception:pass
   continue
  sz=pdf_page_size(pp,tl)
  if sz and(abs(sz[0]-pm[0])>.5 or abs(sz[1]-pm[1])>.5 or sz[2]!=1):en.update(ok=False,error="PDF %.1fx%.1fmm/%dp"%sz);continue
  pr.update(pdf=pp,pdf_ok=True,backend=md,glyphs_ok=r.get(_q3),browser_version=r.get("version"))
  if audit_dom and _is(r.get(_KDA),_A):pr[_KDA]=r[_KDA]
  pt=pdf_to_png(pp,np_,dv,tl)
  if pt and _isf(np_):pr.update(png=np_,png_ok=True,png_tool=pt)
  elif r.get("png")and _isf(np_):_inject_phys(np_,dv);pr.update(png=np_,png_ok=True,png_tool=md+" screenshot")
  break
 try:os.remove(hp)
 except OSError:pass
 if audit_dom:
  da=pr.get(_KDA)
  if not _is(da,_A):da=(_audit_fitz(pr["pdf"])if pr.get("pdf")and ms.get("fitz")else None)or{_q0:_q43,_q21:False,_q17:svg_min_text_pt(sp,pm),_q42:[],_q41:[],"box_expands":[],"overlaps":[],_KTS:[],_KNO:[],"port_gaps":None,_KTB:[]}
  if da.get(_q0)!=_q14:da[_KTB]=_check_tbar_static(sp)
  da.update(polygons=fa[_KPO],arc_cmds=fa[_KAC],has_xmlns=_F(fa[_q22]),bad_images=_B(fa[_KBI]),bad_paths=_bad_paths(sp),cjk_tofu=pr.get(_q3)is False,layers=_B(fa[_q16]),legend=_B(fa[_q2]));da[_q36]=pr[_q36]=format_fix_lines(fn,da,10);pr[_KDA]=da
 if cdir and ckey and pr[_q18]and pr[_q19]:
  try:
   hd,mp=png_header(np_),(pr.get(_KDA)or{}).get(_q17)
   if mp is None:mp=svg_min_text_pt(sp,pm)
   if _op.getsize(pp)>1024 and hd and(hd[2]is None or hd[2]>=min(300,dv)-2)and _png_ink(np_,tl)is not False and pr.get(_q3)is not False and(mp is None or mp>=_ti.MIN_TEXT_PT-.05):
    os.makedirs(cdir,exist_ok=True);shutil.copyfile(pp,_j(cdir,ckey+".pdf"));shutil.copyfile(np_,_j(cdir,ckey+".png"));_ti.write_json(_j(cdir,ckey+".json"),{"k2_k3_ok":True,_q8:pr[_q8],_q29:pr[_q29],_q3:pr[_q3],_KBV:pr[_KBV],_KDA:pr[_KDA],_q9:pm,"dpi":dv},True)
  except Exception:pass
 return pr
def _phex(v):
 s=re.sub(_q12,"",_C(v or""),flags=re.I).strip().lower()
 if s in _CSS_COL:return _CSS_COL[s]
 m=re.match(r"^#([0-9a-f]{3}|[0-9a-f]{6})$",s)
 if m:return"#"+("".join(c*2 for c in m[1])if _D(m[1])==3 else m[1])
 m=re.match(r"^rgba?\(\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)(?:\s*,\s*(\d*\.?\d+))?\s*\)$",s)
 if m and(m[4]is None or _Y(m[4])>.15):return"#%02x%02x%02x"%tuple(max(0,min(255,_I(_G(_Y(m[i])))))for i in(1,2,3))
_cp=lambda bd:{k:(re.sub(_q12,"",v,flags=re.I).strip(),_F(re.search(_q12,v,re.I)))for d in _C(bd or"").split(";")if":"in d for k,v in[d.split(":",1)]for k in[k.strip().lower()]if k in("fill",_q55,"opacity","stroke","stroke-width","paint-order")}
_pf_=lambda v:(lambda m:_Y(m[1])if m else None)(re.match(r"^\s*(%s)"%_NUM,_C(v or"")))
def wcag_contrast(fg,bg):
 L=lambda h:sum(w*(v/12.92 if v<=.03928 else((v+.055)/1.055)**2.4)for w,v in zip((.2126,.7152,.0722),(_I(h[i:i+2],16)/255. for i in(1,3,5))))
 a,b=_E((L(_phex(fg)or"#000000"),L(_phex(bg)or"#ffffff")),reverse=True);return _G((a+.05)/(b+.05),1)
def svg_min_contrast(pt):
 try:rt=_load_root(pt)
 except Exception:return None
 ts,cs,is_={},{},{}
 for el in(x for x in rt.iter()if _lt(x)=="style"):
  for m in re.finditer(_q35,re.sub(r"/\*[\s\S]*?\*/","","".join(el.itertext()))):
   pr=_cp(m[2])
   for sl in(m[1].split(",")if pr else()):
    ls=(sl.strip().split()or[""])[-1]
    for d in[is_.setdefault(k,{})for k in re.findall(_q40,ls)]+[cs.setdefault(k,{})for k in re.findall(_q39,ls)]+([ts.setdefault(ls.lower(),{})]if re.match(r"^[A-Za-z][\w-]*$",ls)else[]):[d.__setitem__(pk,(pv,im))for pk,(pv,im)in pr.items()if im or not d.get(pk,(0,0))[1]]
 def gp(e,k):
  v,vi=e.get(k),0
  for mp in[ts.get(_lt(e).lower())]+[cs.get(c)for c in(e.get("class")or"").split()]+[is_.get(e.get("id"))]+([_cp(e.get("style"))]if e.get("style")else[]):
   if mp and k in mp and(mp[k][1]or not vi):v,vi=mp[k]
  return v
 vb=[_Y(x)for x in re.findall(_NUM,_C(rt.get(_q31)or""))];vw,vh=(vb[2],vb[3])if _D(vb)==4 and vb[2]>0 and vb[3]>0 else(0.,0.);rs,cbg,bst=[],["#ffffff"],[None]
 def w(e,ox,oy,ifl,gbg,ib):
  tg,op=_lt(e),_pf_(gp(e,"opacity"))
  if tg in("defs",_q48,"clipPath","mask","pattern","symbol","style","script")or _hid(e)or(op is not None and op<=.05):return
  tm=re.search(r"translate\(\s*(%s)(?:[\s,]+(%s))?\s*\)"%(_NUM,_NUM),e.get("transform")or"");nx,ny,eid=ox+(_Y(tm[1])if tm else 0.),oy+(_Y(tm[2]or 0.)if tm else 0.),(e.get("id")or"").lower();ib,fv=ib or eid in("layer-bg","layer-background"),gp(e,"fill");fh=_phex(fv);nf=fh or ifl
  if tg in("rect","circle","ellipse"):
   fo=_pf_(gp(e,_q55))
   if fh and(fo is None or fo>=.45):
    if tg=="rect":
     x,y,rw,rh=[_pf_(e.get(a))or 0. for a in"x y width height".split()]
     if rw>0 and rh>0:
      rs.append((nx+x,ny+y,nx+x+rw,ny+y+rh,fh))
      if ib or(vw and vh and rw>=vw*.85 and rh>=vh*.85):cbg[0]=fh
    else:
     cx,cy,rx_,ry_=[_pf_(e.get(a))or 0. for a in("cx","cy","r"if tg=="circle"else"rx","r"if tg=="circle"else"ry")]
     if rx_>0 and ry_>0:rs.append((nx+cx-rx_,ny+cy-ry_,nx+cx+rx_,ny+cy+ry_,fh))
   return
  if tg=="text":
   if _ti._vis_text(e)and _C(fv or"").strip().lower()not in("none","transparent"):
    fg,sk,tx,ty=fh or ifl or"#000000",_phex(gp(e,"stroke")),_pf_(e.get("x")),_pf_(e.get("y"))
    bg=sk if("stroke"in _C(gp(e,"paint-order")or"").lower()and sk and(_pf_(gp(e,"stroke-width"))or 0.)>=1.5)else(next((rh for x0,y0,x1,y1,rh in reversed(rs)if tx is not None and ty is not None and x0<=nx+tx<=x1 and y0<=ny+ty-3.<=y1),None)or gbg or cbg[0]);cr=wcag_contrast(fg,bg)
    if bst[0]is None or cr<bst[0][0]:bst[0]=(cr,fg,bg)
   return
  sbg=next((_phex(gp(c,"fill"))for c in e if tg=="g"and not eid.startswith("layer-")and _lt(c)=="rect"and not _hid(c)and _phex(gp(c,"fill"))and(_pf_(gp(c,_q55))is None or _pf_(gp(c,_q55))>=.45)),gbg)
  [w(c,nx,ny,nf,sbg,ib)for c in e]
 w(rt,0.,0.,None,None,0);return bst[0]
def _patch_delta(it,fa):
 if _C(it.get(_q0)or it.get("mode")or"")not in("patch","edit-svg"):return fa.get(_KPO,0),fa.get(_KAC,0),0
 o=it.get("original");of=svg_facts(_C(o))if o and _isf(_C(o))else{};return(max(0,fa.get(_q15,0)-of.get(_q15,0)),max(0,fa.get(_KAC,0)-of.get(_KAC,0)),1)if of.get("ok")else(0,0,1)
_DKS=("overlaps",_KTS,_KNO,_q41,_q42,"port_gaps",_KTB,_KPO,_KAC,_KBI,"b04_ungrounded");_cda=lambda v:None if v is None else(_D(v)if _is(v,(_B,tuple,set,_A))else(v if type(v)is _I else _I(_F(v))))
def _sum_da(da,b04=None):
 if not _is(da,_A):return None
 sr=da.get(_q0)or _q43;o={_q0:sr,_q21:_F(da.get(_q21,sr!=_q43)),_q22:_F(da.get(_q22,True)),_KCT:_F(da.get(_KCT))}
 for k in _DKS:o[k]=sum(1 for x in(b04 or())if _is(x,_A)and x.get("level")==_q33)if(k=="b04_ungrounded"and b04 is not None)else(_cda(da.get(k))if k in("overlaps",_KTS,_KNO,_q41,_q42,"port_gaps")else(_cda(da.get(k))or 0))
 for k in("w_vb","h_vb","text_count",_q17,_KPN,_q54):
  if da.get(k)is not None:o[k]=da[k]
 return o
def _mk_info(sz_d,fts,leg,eks,dok,ed_ok,ed_d,ev_d,s6,k5ok,k5d,po,ar,i11,st14,g_d,pes,d_d,i4_info=None,leg_txt=False,sup_po=0):
 i3r=(_KNR,"none")if(not leg and not eks and not leg_txt)else(("pass",",".join(leg)or"legend present")if(not(set(eks)-set(leg))or leg_txt)else("warn","missing:"+",".join(_E(set(eks)-set(leg)))if eks else",".join(leg)));i4r=(("pass"if i4_info[0]>=4.5 else"warn"),"%.1f:1 (%s/%s)"%i4_info)if i4_info else((_KNR,"n/a"))
 i10d="poly=%d arc=%d%s"%(po,ar," (supplied:%d)"%sup_po if sup_po else"")
 return[_chk(*x)for x in(
  ("I1","sizing","pass"if sz_d else _KNR,sz_d or"n/a"),
  ("I2","fonts",_KNR if not fts else("warn"if any(not x.get("embedded")for x in fts)else"pass"),"%d"%_D(fts)),
  ("I3",_q2,i3r[0],i3r[1]),
  ("I4","WCAG",i4r[0],i4r[1]),
  ("I5","determinism","pass"if dok else _KNR,"verified"if dok else"single build"),
  ("I6","editability","pass"if ed_ok else"fail",ed_d),
  ("I7","evidence","fail"if pes is False else"pass",ev_d),
  ("I8","six_elements","pass"if s6==6 else"warn","%d/6"%s6),
  ("I9","workorder","pass"if k5ok else"warn",k5d),
  ("I10","hygiene","warn"if po or ar else"pass",i10d),
  ("I11","self_check","pass"if _D(i11)==9 else"warn","%d/9"%_D(i11)),
  ("I12","geometry",st14,g_d),
  ("I13",_KPE,_KNR if pes is None else("pass"if pes else"fail"),_C(pes)if pes is not None else"non-chart"),
  ("I14",_KDA,st14,d_d))]
def _req_rows(reqs,units,figs,pn,hwo):
 kn=set(WHITELIST_SIDECARS)|{x for p in pn for x in(_C(p).replace("\\","/"),_bn(_C(p).replace("\\","/")))}
 for f in figs:
  fn=f.get("name")
  if f.get("fig"):kn.add(_C(f["fig"]))
  if fn:
   if f.get(_q20):kn.update((fn+".svg",fn+".chart.json"))
   kn.update(fn+e for e,k in((".pdf",_q18),(".png",_q19))if f.get(k))
  mt=f.get("meta")if _is(f.get("meta"),_A)else{};kn.update(_C(r["id"])for k in(_q32,"nodes","edges")for r in mt.get(k)or()if _is(r,_A)and r.get("id"));sf=f.get(_KSF)if _is(f.get(_KSF),_A)else{};kn.update(_C(x)for x in(sf.get(_q16)or())if x);kn.update(_C(x)for x in(sf.get("all_ids")or())if x)
 if units and hasattr(units,"units"):kn.update(_C(x["id"])for x in units.units if _is(x,_A)and x.get("id"))
 rows,pr=[],[]
 for rq in reqs or():
  if not _is(rq,_A):continue
  rid,st=rq.get("id")or"R%d"%(_D(rows)+1),REQ_STATUS.get(_C(rq.get(_q1,"")).strip().lower());by=[_C(b)for b in _ti.as_list(rq.get("by"))if _C(b or"").strip()];ms=[b for b in by if not({b,b.replace("\\","/"),_bn(b.replace("\\","/"))}&kn)];fl=_ti.as_list(rq.get("from"));src=_ti.match_wo_unit(units,fl[0])if fl and units else None
  rows.append({"id":rid,"requirement":_sh(rq.get("text"),120),_q1:st or _C(rq.get(_q1)or""),"by":by,"why":_sh(rq.get("why"),120)if rq.get("why")else None,"workorder_unit":src["id"]if _is(src,_A)else None})
  if st is None:pr.append("%s bad status"%rid)
  elif st in("met","partly")and(not by or ms):pr.append("%s %s"%(rid,"empty by"if not by else"missing "+",".join(ms[:4])))
  elif st in("not_applicable","blocked")and not rq.get("why"):pr.append("%s no why"%rid)
 if not rows and hwo:pr.append("no requirement rows")
 if any(not f.get(_q20)for f in figs):pr.append("undelivered:"+",".join(_C(f.get("name"))for f in figs if not f.get(_q20)))
 if not figs:pr.append("no figures")
 return _chk("K5","contract requirements","fail"if pr else"pass","; ".join(pr)or"%d req(s) met"%_D(rows)),rows
def _in_pdf(t,sq,sm):
 s=_ti.squeeze(t)
 if not s or s in sq:return True
 ps=sm.get(s)
 if not ps or _D(ps)<2:return False
 st=0
 while True:
  p0=sq.find(ps[0],st)
  if p0<0:return False
  i,ok=p0+_D(ps[0]),True
  for p in ps[1:]:
   j=sq.find(p,i)
   if j<0 or j+_D(p)-p0>_D(s)*3+48:ok=False;break
   i=j+_D(p)
  if ok:return True
  st=p0+1
def inspect_figure(fig_entry,units=None,findings=None,tools=None,supplied_raster=False):
 it,tl=(fig_entry if _is(fig_entry,_A)else{}),tools or probe_tools();nm,sm=_C(it.get("name")or _q27),_C(it.get(_q0)or it.get("mode")or"generate");sp,pp,np_,dpi=it.get("svg"),it.get("pdf"),it.get("png"),_ti.parse_dpi(it.get("dpi"),300);hr=_F(supplied_raster or(units and _H(units,"supplied_rasters",None)))
 fa=svg_facts(sp)if sp and _isf(_C(sp))and _op.getsize(_C(sp))>0 else{"ok":False,"error":"missing/empty SVG"}
 it[_KSF]={"texts":_D(fa.get("texts")or()),"ids":_D(fa.get("ids")or()),"all_ids":_E(set(_C(x)for x in(fa.get("ids")or())if x))[:300],_q47:fa.get(_q47,0),_q16:_B(fa.get(_q16)or()),"images":fa.get("images",0),_KPO:fa.get(_KPO,0),_q15:fa.get(_q15,fa.get(_KPO,0)),_KAC:fa.get(_KAC,0),_q22:_F(fa.get(_q22)),_KBI:_B(fa.get(_KBI)or()),_q2:_B(fa.get(_q2)or()),_q5:_D(fa.get(_q5)or())}
 if not it.get(_q2)and fa.get(_q2):it[_q2]=_B(fa[_q2])
 i4c=svg_min_contrast(sp)if sp and _isf(_C(sp))and fa.get("ok")else None
 if i4c:it["_min_contrast"]=i4c
 po_e,ar_e,is_sup=_patch_delta(it,fa);it[_KSF].update(polygons_new=po_e,arc_cmds_new=ar_e,supplied_svg=is_sup);pg=_B(it[_q9])if it.get(_q9)else(_B(svg_page_mm(fa["root"]))if fa.get("ok")and svg_page_mm(fa["root"])else None)
 if pg:it[_q9]=pg
 k1r=("fail","parse:%s"%fa.get("error"))if not fa.get("ok")else(("fail","missing xmlns")if not fa.get(_q22)else(("fail","ext image:"+",".join(fa[_KBI][:2]))if fa.get(_KBI)else(("fail","no edit changes")if sm in("patch","edit-svg")and not(it.get("patch_changes")or it.get("allow_noop"))else(("fail","no live <text>")if not fa.get("texts")else(("fail","%d raster(s)"%fa["images"])if fa.get("images",0)>0 and not hr and sm not in("patch","edit-svg")else("pass","%d texts,%d layers,%d elems"%(_D(fa["texts"]),_D(fa[_q16]),fa[_q47])))))))
 it[_q20],k1=k1r[0]=="pass",_chk("K1","editable SVG",*k1r);k2p,k2n,gp=[],[],[]
 if not pp or not _isf(_C(pp))or _op.getsize(_C(pp))<=1024:k2p.append("no valid PDF")
 else:
  sz=pdf_page_size(_C(pp),tl);pt,fts=pdf_text_and_fonts(_C(pp),tl);it["pdf_fonts"]=fts
  if sz:(k2p.append("PDF %.1fx%.1fmm/%dp"%sz)if sz[2]!=1 or(pg and(abs(sz[0]-pg[0])>.5 or abs(sz[1]-pg[1])>.5))else k2n.append("PDF 1p %.1fx%.1fmm"%sz[:2]))
  if pt is not None:
   sq,lbs,sm=_ti.squeeze(pt),it.get("labels")or fa.get("texts")or[],fa.get("text_segs")or{};ms=[t for t in lbs if not _in_pdf(t,sq,sm)]
   (k2p.append("%d/%d PDF texts absent"%(_D(ms),_D(lbs)))if ms else k2n.append("%d PDF labels"%_D(lbs)))
 it[_q18]=not k2p
 if not np_ or not _isf(_C(np_))or _op.getsize(_C(np_))<128:gp.append("no valid PNG")
 else:
  hd=png_header(np_)
  if not hd:gp.append("corrupt PNG")
  else:
   it["png_px"]=[hd[0],hd[1]]
   if hd[2]is not None and hd[2]<min(300,dpi)-2:gp.append("pHYs %d<%d"%(hd[2],min(300,dpi)))
   if pg:
    ew,eh,to=pg[0]/25.4*dpi,pg[1]/25.4*dpi,max(2.5,dpi/72.+.5)
    (gp.append("PNG %dx%d!=%.0fx%.0f"%(hd[0],hd[1],ew,eh))if abs(hd[0]-ew)>to or abs(hd[1]-eh)>to else k2n.append("PNG %dx%d@%d"%(hd[0],hd[1],dpi)))
   if _png_ink(_C(np_),tl)is False:gp.append("PNG blank")
 it[_q19],k2=not gp,_chk("K2","PDF+PNG export","fail"if k2p or gp else"pass","; ".join(k2p+gp+k2n));da=it.get(_KDA)if _is(it.get(_KDA),_A)else{};st=it.get(_KSP)
 if st is None and sp and _isf(_C(sp)):st=svg_min_text_pt(sp,pg)
 if da.get(_q17)is not None:st=da[_q17]if st is None else min(_Y(st),_Y(da[_q17]))
 if st is not None:st=_G(_Y(st),2);it[_KSP]=st
 k3p,k3n=[],[]
 if st is not None:(k3p.append("min %.2fpt<%.1fpt"%(st,_ti.MIN_TEXT_PT))if st<_ti.MIN_TEXT_PT-.05 else k3n.append("min %.2fpt"%st))
 if it.get(_q3)is False or da.get(_KCT):k3p.append("CJK tofu")
 if any(c.get("kind")==_q31 and _Y(c.get("out_px")or 0)>8. for c in da.get(_q41)or()):k3p.append("severe viewBox clip")
 k3=_chk("K3","legibility & bounds","fail"if k3p else"pass","; ".join(k3p+k3n)or"ok");k4p=["%s missing"%t for t,f in(("svg",sp),("pdf",pp),("png",np_))if not f or not _isf(_C(f))or not _op.getsize(_C(f))]
 if not k4p and not it.get("cached"):
  try:sm_=_op.getmtime(_C(sp));k4p+=["%s stale"%t for t,f in(("pdf",pp),("png",np_))if _op.getmtime(_C(f))+2.<sm_]
  except OSError:pass
 k4=_chk("K4","deliverables fresh","fail"if k4p else"pass","; ".join(k4p)or"svg+pdf+png present");ps=set(WHITELIST_SIDECARS)|{nm+e for e,k in((".svg",_q20),(".pdf",_q18),(".png",_q19))if it[k]}
 k5=_req_rows(it["reqs"],units,[it],ps,False)[0]if it.get("reqs")else _chk("K5","contract requirements","pass"if it[_q20]else"fail","ok"if it[_q20]else"SVG failed");b4f=_B(it.get("b04")or());cfl=[f for f in _B(findings or())+_B(it.get("findings")or())if _is(f,_A)and f.get("level")==_q33 and not f.get("acked")]
 b4c=[f for f in b4f if _is(f,_A)and f.get("level")==_q33 and not f.get("acked")];dm=it.get(_KDM)if _is(it.get(_KDM),_A)else{};pes=it.get(_KPE)if it.get(_KPE)is not None else dm.get(_KPE);k6p=(["%d conflict(s)"%_D(cfl)]if cfl else[])+(["%d B04"%_D(b4c)]if b4c else[])+(["plotted_equals_source=False"]if pes is False else[])
 k6=_chk("K6","zero conflicts","fail"if k6p else"pass","; ".join(k6p)or"0 conflicts");gt=[k1,k2,k3,k4,k5,k6];mt=it.get("meta")if _is(it.get("meta"),_A)else{}
 es,eds,leg=mt.get(_q32)or mt.get("nodes")or[],mt.get("edges")or[],_B(_A.fromkeys(x for x in _B(it.get(_q2)or())+_B(fa.get(_q2)or())+_B(mt.get("legend_items")or())if _C(x).strip().lower()not in _LEG_SKIP))
 if leg:it[_q2]=leg
 eks,das=_E({e.get("kind","sequence")for e in eds if _is(e,_A)}),(_sum_da(da,b4f)if da else None)
 if das and is_sup:das[_KPN]=po_e;das[_q54]=ar_e
 db=(["%s=%d"%(k,po_e if(k==_KPO and is_sup)else das[k])for k in _DKS if k!=_KAC and type(das.get(k))is _I and(po_e if(k==_KPO and is_sup)else das[k])>0]+(["cjk_tofu=1"]if das.get(_KCT)else[]))if das else[];s14=_KNR if not das else("warn"if db else(_KNR if das[_q0]==_q43 else"pass"));lht=_F(fa.get(_q5))
 s6=sum(map(_F,(es or fa.get("texts"),eds or fa.get(_q16),eks or fa.get("texts"),leg or lht or fa.get("texts"),it[_q20],it[_q18]or it[_q19])))
 info=_mk_info("%.1fx%.1fmm"%(pg[0],pg[1])if pg else"",it.get("pdf_fonts")or[],leg,eks,it.get("determinism_verified"),it[_q20],"%d texts"%_D(fa.get("texts")or()),"%d/%d"%(_D(es),_D(eds)),s6,k5[_q23]=="pass",k5[_q26],po_e,ar_e,_B(range(9)),s14,das[_q0]if das else _KNR,pes,"%s (%s)"%(",".join(db)or"0 issues",das[_q0]if das else"none"),i4_info=i4c,leg_txt=lht,sup_po=fa.get(_KPO,0)if is_sup else 0)
 return{"name":nm,_q20:it[_q20],_q18:it[_q18],_q19:it[_q19],_KSP:st,"gating":gt,_q44:info,"checks":gt,"by_id":{c["id"]:c for c in gt+info},"passed":all(c[_q23]=="pass"for c in gt),_KDA:das,_q36:format_fix_lines(nm,_A(da,polygons_new=po_e,arc_cmds_new=ar_e)if da else da,10,is_patch=is_sup)}
def _svg_frame(t):
 m=re.search(r"<((?:[A-Za-z_][\w.-]*:)?)svg\b[^>]*>",t);en=t.rfind("</%ssvg>"%(m[1]or""))if m else-1
 if not m or en<m.end():return None
 tg=m[0];att=lambda k:(lambda r:r[1].strip()if r else None)(re.search(r'\s%s\s*=\s*["\']([^"\']*)["\']'%k,tg));w,h,vb=_lmm(att("width")),_lmm(att("height")),att(_q31);ns=[_Y(x)for x in re.findall(_NUM,vb)]if vb else[]
 if _D(ns)!=4 or ns[2]<=0 or ns[3]<=0:
  if not w or not h:return None
  ns=[0.,0.,w*PX_MM,h*PX_MM]
 return w or(h*ns[2]/ns[3]if h else ns[2]/PX_MM),h or(w*ns[3]/ns[2]if w else ns[3]/PX_MM),ns,t[m.end():en]
def _scope(inn,pfx):
 s=_DOC.sub("",re.sub(r"<\?xml[^>]*\?>","",inn));ids=set(re.findall(r'(?<![\w:-])id\s*=\s*["\']([^"\']+)["\']',s));cls=set()
 su=lambda t:re.sub(r'url\(\s*(["\']?)#([^)"\'\s]+)\1\s*\)',lambda m:"url(%s#%s%s%s)"%(m[1],pfx,m[2],m[1])if m[2]in ids else m[0],t)
 def sts(sm):
  def sr(rm):
   o=[]
   for sl in(x.strip()for x in rm[1].split(",")):
    if not sl or sl.startswith("@"):o.append(sl);continue
    ns=re.sub(_q40,lambda m:"#"+pfx+m[1]if m[1]in ids else m[0],re.sub(_q39,lambda m:cls.add(m[1])or"."+pfx+m[1],sl))
    o.append("#%sroot %s"%(pfx,ns)if"."not in ns and"#"not in ns else ns)
   return", ".join(o)+"{"+su(rm[2])+"}"
  return sm[1]+re.sub(_q35,sr,re.sub(r"/\*[\s\S]*?\*/","",sm[2]))+sm[3]
 s=re.sub(r"(<style\b[^>]*>)([\s\S]*?)(</style>)",sts,s,flags=re.I);s=re.sub(r'(?<![\w:-])(id\s*=\s*)(["\'])([^"\']+)\2',lambda m:m[1]+m[2]+pfx+m[3]+m[2],s)
 s=re.sub(r'((?:xlink:)?href\s*=\s*)(["\'])#([^"\']+)\2',lambda m:(m[1]+m[2]+"#"+pfx+m[3]+m[2])if m[3]in ids else m[0],su(s))
 return re.sub(r'(?<![\w:-])(class\s*=\s*)(["\'])([^"\']+)\2',lambda m:m[1]+m[2]+" ".join(pfx+c if c in cls else c for c in m[3].split())+m[2],s)if cls else s
def before_after_svg(before_bytes,after_bytes,out_svg_path=None,title_left="Before",title_right="After"):
 dec=lambda x:x.decode("utf-8","replace")if _is(x,(bytes,bytearray))else _C(x or"");L,R=_svg_frame(dec(before_bytes)),_svg_frame(dec(after_bytes))
 if not L or not R:return""
 mh=max(L[1],R[1]);cl,cr,ch=L[0]+4,R[0]+4,mh+4;W,H=24+cl+cr,22+ch
 ps=['<?xml version="1.0" encoding="UTF-8"?><svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="%.2fmm" height="%.2fmm" viewBox="0 0 %.2f %.2f" font-family=%s><rect width="%.2f" height="%.2f" fill="#f8fafc"/>'%(W,H,W,H,_qa("Arial, Helvetica, sans-serif"),W,H)]
 x=6.
 for(w,h,bx,inn),cap,px,bg,fc,bd,cw in((L,title_left,"baL-","BEFORE","#e2e8f0","#cbd5e1",cl),(R,title_right,"baR-","AFTER","#dbeafe","#1e3a5f",cr)):
  pw,ct=(17. if bg=="BEFORE"else 15.),re.sub(r"^(?:before|after)\s*:\s*","",_C(cap or""),flags=re.I).strip()
  ps.append('<rect x="%.2f" y="7.6" width="%.2f" height="5.8" rx="1.5" fill="%s" stroke="%s" stroke-width="0.25"/><text x="%.2f" y="11.55" font-size="2.9" font-weight="bold" text-anchor="middle" fill="#0f172a">%s</text>%s<rect x="%.2f" y="16" width="%.2f" height="%.2f" rx="2" fill="#fff" stroke="%s" stroke-width="0.4"/><svg id="%sroot" x="%.2f" y="%.2f" width="%.2f" height="%.2f" viewBox="%s" preserveAspectRatio="xMidYMid meet">%s</svg>'%(x,pw,fc,bd,x+pw/2.,bg,'<text x="%.2f" y="11.6" font-size="3.1" font-weight="600" fill="#0f172a">%s</text>'%(x+pw+2.4,_xe(ct))if ct else"",x,cw,ch,bd,px,x+2.,18+(mh-h)/2.,w,h," ".join("%g"%v for v in bx),_scope(inn,px)))
  x+=cw+12.
 ax,ay=12+cl,16+ch/2.
 ps.append('<g id="ba-divider-arrow"><circle cx="%.2f" cy="%.2f" r="4.2" fill="#fff" stroke="#cbd5e1" stroke-width="0.3"/><path d="M%.2f,%.2f L%.2f,%.2f" fill="none" stroke="#1e3a5f" stroke-width="0.7" stroke-linecap="round"/><path d="M%.2f,%.2f L%.2f,%.2f L%.2f,%.2f L%.2f,%.2f Z" fill="#1e3a5f"/></g></svg>'%(ax,ay,ax-2.3,ay,ax+1.1,ay,ax+2.5,ay,ax+.5,ay-1.45,ax+1.,ay,ax+.5,ay+1.45))
 out="\n".join(ps)+"\n"
 if out_svg_path:_ti.write_text(_C(out_svg_path),out)
 return out
def live_self_check():
 g,u,sw=[],_ti.Units(),lambda b,a="":'<svg xmlns="http://www.w3.org/2000/svg"%s>%s</svg>'%(a,b);u.add("T1","material","m.json","Feed enters Pump and flows from Pump into Reactor at 80 °C.")
 if not svg_facts("__no_such_tf__.svg")["ok"]:g.append("missing_svg(K1)")
 if _ti.parse_native_svg(sw('<polygon points="0,0 10,5 0,10"/>'),u)[_KPO]:g.append("polygon(I14)")
 pt=svg_min_text_pt(sw('<text x="10" y="20" font-size="4px">t</text>',' width="90mm" height="40mm" viewBox="0 0 340 151"'),(90.,40.))
 if pt is not None and pt<_ti.MIN_TEXT_PT:g.append("tiny_text(K3)")
 if any(f["code"]=="B04"and f["level"]==_q33 and f["value"]=="999"for f in _ti.b04_ungrounded_in_svg(sw("<text>999 kPa</text>"),u)):g.append("ungrounded_b04(B04)")
 for tg,cd,bd in(("reversed_flow(B09)","B09",'<g id="layer-apparatus"><g data-id="N1"><text>Pump</text></g><g data-id="N2"><text>Reactor</text></g></g><g id="layer-pipes"><path data-id="E1" data-from="N2" data-to="N1" data-kind="material" data-s="T1" d="M90,10 L10,10"/></g>'),("isolated_entity(B30)","B30",'<g id="layer-apparatus"><g data-id="N1"><text>Pump</text></g><g data-id="N2"><text>Reactor</text></g><g data-id="N3"><text>Condenser</text></g></g><g id="layer-pipes"><path data-id="E1" data-from="N1" data-to="N2" data-kind="material" d="M10,10 L90,10"/></g>'),("unlinked_steps(B31)","B31",'<g id="layer-apparatus"><g data-id="S1" data-step="1"><text>Prep</text></g><g data-id="S2" data-step="2"><text>Test</text></g></g>')):
  if any(f["code"]==cd and(f["level"]==_q33 or(cd=="B30"and f["level"]=="WARN"))for f in _ti.check_svg_semantics(_ti.parse_native_svg(sw(bd),u),u)):g.append(tg)
 if _check_tbar_static(sw('<path data-id="E1" data-kind="inhibit" marker-end="url(#mk-arrow)" d="M0,0 L40,0"/>')):g.append("missing_tbar(I14)")
 fn=svg_facts('<svg viewBox="0 0 200 100"><text x="10" y="20" font-size="10">x</text></svg>')
 if fn["ok"]and not fn[_q22]:g.append("missing_xmlns(K1)")
 return g
def _coerce(v,jt,cn=None):
 t=_C(jt or"").strip().lower()
 if not t or v is None:return v
 if t in("array","list"):return v if _is(v,_B)else[v]
 if t in("object","dict"):return v if _is(v,_A)else({"items":v}if _is(v,_B)else{"value":v})
 if t in("string","str"):
  if _is(v,_C):return v
  if cn in(_KES,_KEA):
   if _is(v,_A)and"path"in v:return _C(v["path"])
   if _is(v,_B)and v and all(_is(x,_A)and"path"in x for x in v):return", ".join(_C(x["path"])for x in v)
  return"; ".join(v)if _is(v,_B)and all(_is(x,_C)for x in v)else json.dumps(v,ensure_ascii=False)
 return v
def _neut(f):
 ps=[p.strip()for p in re.sub(r"\s+"," ",_C(f.get("msg")or"")).split(";")if p.strip()];k=[p for p in ps if not any(h in p.lower()for h in _HINTS)];return"; ".join(k)if k else(ps[0]if ps else"")
def _cprov(es,lim=60,ql=85,slim=12):
 its=([e for e in es if e.get("type")!="edge"]+[e for e in es if e.get("type")=="edge"])[:lim]if _D(es)>lim else _B(es or[]);o=[]
 for e in its:
  ss=[_C(x)for x in e.get(_q38)or()if x]
  if slim and _D(ss)>slim:ss=ss[:slim]
  r={"id":e.get("id"),"type":e.get("type","entity"),"label":_sh(e.get("label"),80),"s":ss[0]if _D(ss)==1 else ss,"quote":_sh(e.get("quote"),ql)if e.get("quote")else None,"in_svg":_F(e.get("in_svg",True))}
  if e.get("step")not in(None,""):r["step"]=e["step"]
  o.append(r)
 return o
_JTOP={k:i for i,k in _Z("reviewer_summary status case_id skill_version deliverables compliance_checks summary exceptions decisions change_records six_elements human_confirmation exception_scan plotted_equals_source editable_source export_artifact before_after sources uncertainty caption status_meaning schema_version files".split())}
_JTAIL={k:i for i,k in _Z((_KCM,_KSR,_KCP,"runtime"))}
def _reorder(res):
 def rk(pr):
  i,(k,_)=pr;c=_ti.canonical_field(_C(k));return(0,_JTOP[k],0,i)if k in _JTOP else((2,_JTAIL[k],0,i)if k in _JTAIL else((0,_JTOP[c],1,i)if c in _JTOP else((2,_JTAIL[c],1,i)if c in _JTAIL else(1,0,0,i))))
 return _A(kv for _,kv in _E(_Z(res.items()),key=rk))
def build_result(paths,units,manifest,figures,findings,tools,env_prov,change_records=None,prev_state=None,started_at=None,requests_est=0):
 mf,figs=manifest if _is(manifest,_A)else{},[f for f in figures or()if _is(f,_A)];tl,ep=tools or probe_tools(),env_prov or{_q1:_q37,_q7:[],_q25:[]};pst,chgs=prev_state if _is(prev_state,_A)else{},_B(change_records or());ctd=_H(units,"contract",None)if units else{}
 cf,sw=(_B(ctd.get("fields")or()),_B(ctd.get("status_words")or()))if _is(ctd,_A)else([],[]);cid=mf.get(_q46)or(_H(units,_q46,None)if units else None)or pst.get(_q46);elap=_G(max(0.,time.time()-_Y(started_at or pst.get("started_at")or time.time())),2);aen,aed,afs=[],[],_B(findings or())
 for fg in figs:
  [afs.append(fd)for fk in("findings","b04")for fd in fg.get(fk)or()if fd not in afs]
  mt=fg.get("meta")if _is(fg.get("meta"),_A)else{}
  if not mt and fg.get("svg")and _isf(_C(fg["svg"])):
   try:mt=fg["meta"]=_ti.parse_native_svg(_ti.read_text(fg["svg"]),units)
   except Exception:mt={}
  fn=fg.get("name")or _q27;aen+=[_A(e,_fig=e.get("_fig")or fn)for e in mt.get(_q32)or mt.get("nodes")or()if _is(e,_A)];aed+=[_A(e,_fig=e.get("_fig")or fn)for e in mt.get("edges")or()if _is(e,_A)]
 freps=[]
 for fg in figs:rp=fg.get("_inspect")if _is(fg.get("_inspect"),_A)else inspect_figure(fg,units,[],tl);fg["_inspect"]=rp;freps.append(rp)
 _CMK=set("outline requirements elements_count cited_count elements_provenance stream_register connection_ports file".split());aex,aseen,inotes=[],set(),[]
 def ae(t,d,l=None,a="review"):
  nt,dt=(t if t in EXCEPTION_CLASSES else ISSUE_TYPES.get(_C(t).lower(),"undecidable")),_sh(d,140);ky=(nt,_C(l or""),dt)
  if ky not in aseen:aseen.add(ky);aex.append({"type":nt,_q26:dt,"location":l,"action":a or"review"})
 [inotes.append(_C(w))if"skipped hidden sheet"in _C(w).lower()else ae("input_unreadable",w,"input","note")for w in(_H(units,"warnings",())if units else())]
 [inotes.append("%s: %s"%(uf.get("path","xlsx"),uf["note"]))for uf in(_H(units,"files",())if units else())if _is(uf,_A)and"skipped hidden sheet"in _C(uf.get("note")or"").lower()]
 [ae(x.get("type")or"undecidable",x.get(_q26)or x.get("msg")or"",",".join(map(_C,_ti.as_list(x.get("s"))))or None,x.get("action")or"open")for x in mf.get("issues")or()if _is(x,_A)]
 cfl=[f for f in afs if _is(f,_A)and f.get("level")==_q33 and not f.get("acked")];wrn=[f for f in afs if _is(f,_A)and f.get("level")=="WARN"and not f.get("acked")]
 [ae("conflicting_information","%s: %s"%(f.get("code")or f.get("rule")or _q33,_neut(f)),f.get("id"),"resolve")for f in cfl]
 [ae(_q51,"%s: %s"%(f.get("code")or f.get("rule")or"WARN",_neut(f)),f.get("id"),"confirm")for f in wrn if f.get("hint")is not True]
 pes=[]
 for fg in figs:
  fn,dm=fg.get("name")or _q27,(fg.get(_KDM)if _is(fg.get(_KDM),_A)else{})
  if not fg.get(_q18)or not fg.get(_q19):ae("export_failure","%s: pdf=%s png=%s"%(fn,_F(fg.get(_q18)),_F(fg.get(_q19))),fn,"retry")
  if fg.get(_q3)is False:ae("font_missing","%s: CJK glyph tofu"%fn,fn,"font")
  rp=fg.get(_KPE)if fg.get(_KPE)is not None else dm.get(_KPE)
  if fg.get(_q0)=="chart"or fg.get("kind")=="chart"or rp is not None:
   pv=False if(rp is False or any(_is(s,_A)and s.get(_KPE)is False for s in dm.get("series")or()))else(True if rp is True else None);pes.append(pv)
   if pv is False:ae("conflicting_information","%s: plotted_equals_source=False"%fn,fn,"rebuild")
  [ae(ce.get("type")or"missing_data",ce.get(_q26)or"",ce.get("location")or fn,ce.get("action")or"keep_gap")for ce in fg.get("exceptions")or()if _is(ce,_A)]
 aex.sort(key=lambda e:UNCERTAINTY_ORDER.get(e["type"],10));exi,ecnt,dv,eo,fm=aex[:30],{k:sum(e["type"]==k for e in aex)for k in EXCEPTION_CLASSES},[f for f in figs if f.get(_q20)],[],{};svgs=[f["name"]+".svg"for f in dv]
 for fg in figs:
  fn=fg.get("name")or _q27
  for ex,k,ok in((".svg","svg",_q20),(".pdf","pdf",_q18),(".png","png",_q19)):
   fp=fg.get(k)
   if fp and _isf(_C(fp)):
    h=sha256(fp);fg[k+"_sha256"]=h;fm[fn+ex]={"bytes":_op.getsize(_C(fp)),_q4:h}
    if fg.get(ok)and ex in(".pdf",".png"):eo.append({"path":fn+ex,"format":ex[1:].upper(),"rendered_by":fg.get(_q8 if ex==".pdf"else _q29),_q4:h,**({"dpi":_I(fg.get("dpi")or 300),"pixels":fg.get("png_px")}if ex==".png"else{})})
  xex=_A(fg.get("extra_exports")or{})if _is(fg.get("extra_exports"),_A)else{}
  for xk in("tiff","tif","jpg","jpeg","eps"):fg.get(xk)and xex.setdefault(xk,fg[xk])
  for xk,xfp in _E(xex.items()):
   xm={"tif":"tiff","jpeg":"jpg"}.get(_C(xk).lower().lstrip("."),_C(xk).lower().lstrip("."))
   if xm in("tiff","jpg","eps")and xfp and _isf(_C(xfp)):
    h,xn=sha256(xfp),"%s.%s"%(fn,xm);fm[xn]={"bytes":_op.getsize(_C(xfp)),_q4:h}
    any(x.get("path")==xn for x in eo)or eo.append({"path":xn,"format":xm.upper(),_q4:h,**({"dpi":_I(fg.get("dpi")or 300)}if xm!="eps"else{})})
 baf=_B(_A.fromkeys(_C(x)for x in[b for fg in figs for b in _ti.as_list(fg.get(_KBA))]+_B(pst.get("before_after_files")or())if x));odr={"fail":0,"warn":1,_KNR:2,"pass":3}
 agg=lambda ci,cn:_chk(ci,cn,"fail","no figure")if not freps else _chk(ci,cn,min((rp["by_id"][ci][_q23]for rp in freps),key=lambda x:odr.get(x,0)),_sh(" | ".join("%s:%s"%(rp["name"],rp["by_id"][ci][_q26])for rp in freps),160));k1,k2,k3=agg("K1","editable SVG"),agg("K2","PDF+PNG export"),agg("K3","legibility & bounds")
 tpes=(False if False in pes else(True if all(v is True for v in pes)else None))if pes else None;k6p=(["%d conflict(s)"%_D(cfl)]if cfl else[])+(["plotted_equals_source=False"]if tpes is False else[]);k6=_chk("K6","zero conflicts","fail"if k6p else"pass","; ".join(k6p)or"0 conflicts, B04 & source ok")
 dab={fg["name"]:rp[_KDA]for fg,rp in zip(figs,freps)if rp.get(_KDA)};dacc,s14=None,_KNR
 if dab:
  fgm={fg["name"]:fg.get(_q0)in("patch","edit-svg")for fg in figs};tot={k:sum((v.get(_KPN,0)if k==_KPO and fgm.get(fn)else v[k])for fn,v in dab.items()if type(v.get(k))is _I)for k in _DKS};tot[_KCT]=sum(_F(v.get(_KCT))for v in dab.values())
  s14="warn"if any(tot[k]>0 for k in tot if k!=_KAC)else(_KNR if{v[_q0]for v in dab.values()}=={_q43}else"pass");dacc={_q1:s14,"totals":tot,"figures":dab}
 qf=lambda ss:_sh(" / ".join(u["text"]for s in ss[:2]for u in(units.by_id(s),)if u and u.get("text")),140)if units and ss else None;efull,cids=[],{_C(x)for x in _ti.as_list(mf.get("sources_cited"))if x}
 for e in aen:
  ss=_B(e.get(_q10)or _ti._uids(e.get("s")));cids.update(ss);efull.append({"id":e.get("id"),"type":"entity",_q27:e.get("_fig"),"label":_sh(e.get("label")or e.get("text")or e.get("id"),100),"step":e.get("step"),_q38:ss,"quote":qf(ss),"in_svg":True})
 for e in aed:
  ss=_B(e.get(_q10)or _ti._uids(e.get("s")));cids.update(ss)
  efull.append({"id":e.get("id"),"type":"edge",_q27:e.get("_fig"),"label":_sh(e.get("label")or"%s->%s(%s)"%(e.get("from")or"?",e.get("to")or"?",e.get("kind")or"sequence"),100),"kind":e.get("kind"),"from":e.get("from"),"to":e.get("to"),_q48:e.get(_q48),_q38:ss,"quote":qf(ss),"in_svg":True})
 for fg in figs:
  dm=fg.get(_KDM)if _is(fg.get(_KDM),_A)else None
  if not dm or(fg.get(_q0)!="chart"and fg.get("kind")!="chart"and not dm.get("series")):continue
  fn,fid,sf=fg.get("name")or"chart",_C(fg.get("fig")or fg.get("name")or"C1"),_C(dm.get("source_file")or"");st_,sh_=_op.splitext(_bn(sf))[0],dm.get("sheet");tg_=re.sub(r"[^\w\-]+","_",_C(sh_)).strip("_")or"sheet"if sh_ else None
  hdr=("data:%s#%s!header"%(st_,tg_)if tg_ else"data:%s#header"%st_)if st_ else None
  cr=[hdr]if hdr and units and units.by_id(hdr)else[];cids.update(cr)
  fbr=[u["id"]for u in(units.units if units else())if u.get("kind")=="data"and _bn(_C(u.get(_q0)or""))==_bn(sf)and not u["id"].endswith("header")and(not tg_ or("#%s!"%tg_).lower()in u["id"].lower())]if sf else[]
  se=[]
  for si,sr_ in _Z((x for x in dm.get("series")or()if _is(x,_A)),1):
   srf=_B(_A.fromkeys(_C(x)for x in sr_.get("refs")or()if x));rs_=[u["id"]for r_ in srf for u in(units.by_id(r_),)if u]if units else[];srf=_B(_A.fromkeys(rs_))if rs_ else(srf or fbr);cids.update(srf);cr+=[x for x in srf[:3]if x not in cr]
   se.append({"id":"%s:S%d"%(fid,si),"type":"series",_q27:fn,"label":_sh(sr_.get("name")or sr_.get("column")or"S%d"%si,100),"column":sr_.get("column"),_q38:srf,"quote":qf(srf[:2])or _sh("col=%s n=%s min=%s max=%s"%(sr_.get("column")or"?",sr_.get("n"),sr_.get("min"),sr_.get("max")),140),"in_svg":True})
  cr=cr or fbr[:4];cids.update(cr);efull+=[{"id":fid,"type":"chart",_q27:fn,"label":_sh("%s: %s"%(dm.get("chart_type")or"chart",fg.get("title")or fn),100),_q38:_B(_A.fromkeys(cr)),"quote":qf(cr[:2])or _sh("source=%s rows=%s"%(sf,dm.get("rows_total")),140),"in_svg":True}]+se
 sreg=[{"id":e.get("id"),"from":e.get("from"),"to":e.get("to"),"kind":e.get("kind","sequence"),"label":e.get("label")or None,_q48:e.get(_q48),"s":e.get("s")or None}for e in aed]
 cpts=[{_q27:n.get("_fig"),"entity":n.get("id"),"label":_sh(n.get("label")or n.get("id"),48),"in_edges":[e.get("id")for e in aed if e.get("_fig")==n.get("_fig")and e.get("to")==n.get("id")],"out_edges":[e.get("id")for e in aed if e.get("_fig")==n.get("_fig")and e.get("from")==n.get("id")]}for n in aen if any(e.get("_fig")==n.get("_fig")and n.get("id")in(e.get("from"),e.get("to"))for e in aed)]
 leg=_E({x for f in figs for x in f.get(_q2)or()if _C(x).strip().lower()not in _LEG_SKIP});lht_all=any((f.get(_KSF)or{}).get(_q5,0)>0 for f in figs);eks=_E({e.get("kind","sequence")for e in aed});afts=[ft for f in figs for ft in f.get("pdf_fonts")or()]
 ect=_D(aen)or sum(_D((f.get(_KDM)or{}).get("series")or())for f in figs)or sum((f.get(_KSF)or{}).get("texts",0)for f in figs)
 six={"scientific_entities":{"count":ect,_q47:[e.get("id")for e in(aen or efull)[:30]]},"spatial_relations":{_q16:_E({l for f in figs for l in(f.get(_KSF)or{}).get(_q16)or()}),"connections":_D(aed)},"data_encoding":{"edge_kinds":eks,"numbered_steps":sum(e.get("step")not in(None,"")for e in aen)},"legend_and_labels":{"legend_entries":leg,"text_elements":sum((f.get(_KSF)or{}).get("texts",0)for f in figs)},_KES:svgs,"export_format":[e["path"]for e in eo]}
 s6,i11,dok=sum(map(_F,(ect,aed or six["spatial_relations"][_q16],eks or figs,leg or lht_all or six["legend_and_labels"]["text_elements"],svgs,eo))),live_self_check(),_F(figs and all(f.get("determinism_verified")for f in figs));cited=sum(_F(e[_q38])for e in efull);sfs=[f.get(_KSF)or{}for f in figs]
 po_t,ar_t,sp_t=sum(s.get(_KPN,s.get(_KPO,0))for s in sfs),sum(s.get(_q54,s.get(_KAC,0))for s in sfs),sum(s.get(_KPO,0)for s in sfs if s.get("supplied_svg"));i4m=min((f["_min_contrast"]for f in figs if _is(f.get("_min_contrast"),tuple)),key=lambda x:x[0],default=None)
 emit_ry,mff=wants_resources_yaml(units,ep),(mf.get("fields")if _is(mf.get("fields"),_A)else{})
 srm=[{"file":uf["path"],"kind":uf.get("kind","material"),"bytes":uf.get("bytes",0),_q4:_C(uf.get(_q4)or"")[:16]or None,"units":_D(uu),"cited_units":sum(u["id"]in cids for u in uu)}for uf in(units.files[:25]if units else())for uu in[[u for u in units.units if u.get(_q0)==uf["path"]]]];ecm,scs,ccp,cm_fn={},{},[],None
 for fl in cf:
  nm,cn=fl["name"],_ti.canonical_field(fl["name"])
  if cn==_KCM and _is(mff.get(nm),_A):ecm.update({k:v for k,v in mff[nm].items()if k not in _CMK})
  if fl.get("shape")=="path"and cn in(_KCM,_q10,_KCC,_KCR):
   pfn=fl.get("value")or{_KCM:_FCM,_q10:_q49,_KCC:_FCC,_KCR:"change_table.md"}[cn];scs[pfn]=None
   if cn==_KCM:cm_fn=pfn
   elif cn==_KCC:ccp.append((nm,pfn))
 if _is(mff.get(_KCM),_A):[ecm.setdefault(k,v)for k,v in mff[_KCM].items()if k not in _CMK]
 rr=mf.get("reqs")or(_ti.auto_reqs(units,svgs or[f["name"]+".svg"for f in figs])if units else[]);k5,rrows=_req_rows(rr,units,figs,set(fm)|set(scs)|set(WHITELIST_SIDECARS)|set(baf),_F(units and any(u.get("kind")=="workorder"for u in units.units)))
 inf=_mk_info("%d fig(s)"%_D(figs)if figs else"",afts,leg,eks,dok,_F(dv),"%d SVG(s)"%_D(dv),"%d/%d cited"%(cited,_D(efull)),s6,k5[_q23]=="pass","%d req(s)"%_D(rrows),po_t,ar_t,i11,s14,"DOM_AUDIT"if dacc else _KNR,tpes,dacc[_q1]if dacc else _KNR,i4m,lht_all,sp_t)
 outline={"figures":[{"name":f["name"],"kind":f.get("kind")or f.get(_q0)or"native",_q9:f.get(_q9)}for f in figs],_q32:[_sh(e.get("label")or e.get("id"),60)for e in(aen or[x for x in efull if x.get("type")in("series","chart")])[:30]],_q2:leg}
 fcm={"outline":outline,_KRQ:rrows,"elements_count":_D(efull),"cited_count":cited,_KEP:_cprov(efull,max(60,_D(efull)),100,0),_KSR:sreg,_KCP:cpts,**ecm}
 sout=[{"path":f["name"]+".svg","made_by":f.get(_q0)or"native",_q9:f.get(_q9),"text_elements":(f.get(_KSF)or{}).get("texts",0),_q4:f.get("svg_sha256"),**({_q52:_G(_Y(f[_q52]),4)}if f.get(_q52)is not None else{}),**{k:_I(f[k])for k in("unchanged_bytes","total_bytes")if f.get(k)is not None},**({"endpoint_proof":_B(f["endpoint_proof"])}if f.get("endpoint_proof")else{})}for f in dv]
 decs=([{"what":_sh(d.get("what"),100),"because":_sh(d.get("because"),100),"by":"agent"}for d in mf.get("decisions")or()if _is(d,_A)]+[{"what":"Export %s via %s"%(f["name"],f[_q8]),"because":"primary renderer","by":"engine"}for f in figs if f.get(_q8)])[:16]
 ryd={"output":_FRY if emit_ry else None,"emitted":_F(emit_ry),"environment":ep.get(_q1),_q7:_D(ep.get(_q7)or()),**({"files":[{"path":_spl(d.get("path")),_q4:_C(d.get(_q4)or"")[:16]}for d in ep[_q7][:6]]}if ep.get(_q7)else{})}
 rto={"skill":"TraceFig %s-native-svg"%_ti.VERSION,"python":tl.get("python"),"cjk_font":tl.get("cjk_font"),"elapsed_s":elap,"requests_est":_I(requests_est or 0),"generation":_I(pst.get("generation")or 1),"resources_yaml":ryd,"tools":{_q24:tl.get(_q24),"versions":tl.get("versions"),_q13:{k:(_bn(_C(v))if v else None)for k,v in(tl.get(_q13)or{}).items()}},"renderers":{f["name"]:{"pdf":f.get(_q8),"png":f.get(_q29),"browser":f.get(_KBV)}for f in figs},**({"notes":_B(_A.fromkeys(inotes))[:12]}if inotes else{})}
 hco={_q45:{"pending_count":_D(aex),"all_human_confirmed":not aex},"pending":[{"item":e["location"]or e["type"],"type":e["type"],"reason":_sh(e[_q26],100),"confirmed_by_human":False}for e in exi[:15]]}
 escan,delivs={k:("%d found"%ecnt[k]if ecnt[k]else"checked, none")for k in EXCEPTION_CLASSES},{"svg":svgs,"exports":[e["path"]for e in eo],"review":_FFR,**({"resources_yaml":_FRY}if emit_ry else{}),**({_KBA:baf}if baf else{})}
 vals={_KES:sout[0]if _D(sout)==1 else sout,_KEA:eo,_KCM:copy.deepcopy(fcm),"exceptions":exi,_KCR:chgs,_q10:srm,"uncertainty":[e[_q26]for e in aex if e["type"]in UNCERTAINTY_ORDER and e["type"]!=_q51][:16],_KBA:baf or None,"human_confirmation":hco,"decisions":decs,"runtime":rto,_KSR:sreg[:30],_KCP:cpts[:24],"six_elements":six,"caption":" | ".join(f["name"]for f in dv)or"none","files":_A(_E(fm.items()))}
 res,darr={"schema_version":"tracefig.result.v2",_q46:cid,"skill_version":_ti.VERSION,_q1:"complete"},0
 for fl in cf:
  nm,ln,cn,sh_=fl["name"],fl["name"].lower(),_ti.canonical_field(fl["name"]),fl.get("shape")
  if ln==_KDL and fl.get("json_type")in("array","list"):darr=1
  elif ln in(_q1,_q46):
   if nm!=ln:res[nm]=res[ln]
  elif cn in(_KCC,_q45):
   if cn==_KCC and sh_=="path":res[nm]=fl.get("value")or _FCC
  elif nm in mff and ln not in _ENG_OWNED and cn not in _ENG_OWNED and cn!=_KCM:res[nm]=_coerce(mff[nm],fl.get("json_type"))
  elif cn in vals and sh_=="path":
   pfn=fl.get("value")
   if cn in(_KES,_KEA,_KBA):res[nm]=pfn or((svgs[0]if svgs else None)if cn==_KES else((eo[0]["path"]if eo else None)if cn==_KEA else(baf[0]if baf else None)))
   elif cn==_KCM:pfn=pfn or _FCM;res[nm]=delivs[_KCM]=pfn;scs[pfn]=("json",copy.deepcopy(fcm))
   elif cn in(_q10,_KCR):
    pfn=pfn or(_q49 if cn==_q10 else"change_table.md");res[nm]=delivs[_q10 if cn==_q10 else ln]=pfn;scs[pfn]=("json",copy.deepcopy(srm if cn==_q10 else chgs))if pfn.lower().endswith(".json")else("text",render_source_manifest(srm,units,cids)if cn==_q10 else render_change_table(chgs))
   else:res[nm]=pfn or(cn+".json")
  elif cn in vals:res[nm]=_coerce(vals[cn],fl.get("json_type"),cn)
  else:res[nm]=[]if fl.get("json_type")in("array","list")else None
 eok=set("exceptions change_records uncertainty decisions stream_register connection_ports files".split());k4p=([]if cid not in(None,"")else["case_id empty"])+(["no figures"]if not freps else["%s:%s"%(rp["name"],rp["by_id"]["K4"][_q26])for rp in freps if rp["by_id"]["K4"][_q23]!="pass"])
 for fl in cf:
  nm,cn=fl["name"],_ti.canonical_field(fl["name"])
  if cn in(_KCC,_q45)or nm.lower()in(_q1,_q46,_KDL)or not fl.get("required",True):continue
  v=res.get(nm)
  if v is None:k4p.append("%s missing"%nm)
  elif v in("",[],{})and nm.lower()not in eok and cn not in eok:k4p.append("%s empty"%nm)
 k4=_chk("K4","deliverables & contract","fail"if k4p else"pass","; ".join(k4p)or"case_id, files & %d contract field(s) ok"%_D(cf));gall=[k1,k2,k3,k4,k5,k6];fk=[c["id"]for c in gall if c[_q23]=="fail"];uc=_D(units.units)if units else 0
 rst="blocked"if uc==0 else("partial"if not dv or fk else"complete");rep,pts=_ti.map_status(rst,sw),[f[_KSP]for f in dv if f.get(_KSP)is not None]
 rsum={_q1:rep,"tracefig_status":rst,"gating_passed":not fk,"failed_gates":fk,"k_gates":{c["id"]:c[_q23]for c in gall},"figures_delivered":_D(dv),"exceptions_count":_D(exi),_q30:_D(aex),"real_source_exceptions":sum(ecnt[k]for k in UNCERTAINTY_ORDER if k!=_q51),_KSP:_G(min(pts),2)if pts else None,_KDA:s14,**({_KPE:tpes}if tpes is not None else{})}
 cc={"gating":gall,_q44:inf,"six_elements":six,"self_audit":{_q32:_D(aen),"edges":_D(aed),"conflicts_open":_D(cfl),"warnings_open":_D(wrn),_q30:_D(aex)},**({_KDA:dacc}if dacc else{}),**({_KPE:{"verified":tpes}}if tpes is not None else{})};ccp_m=0
 for nm,cfn in ccp:scs[cfn]=("json",copy.deepcopy(cc));delivs[_KCC]=res[nm]=cfn;ccp_m=ccp_m or nm==_KCC
 stxt=_sh("TraceFig %s (%s): %d units, delivered %s.%s"%(_ti.VERSION,rep,uc,", ".join(f["name"]for f in dv)or"none"," Failed:%s."%",".join(fk)if fk else" All K1-K6 passed."),160);dval=_B(_A.fromkeys(svgs+[e["path"]for e in eo]+baf+_E(k for k,v in scs.items()if v is not None)+[_FFR]+([_FRY]if emit_ry else[])))if darr else delivs
 res.update(reviewer_summary=rsum,status=rep,status_meaning={"reported":rep,"tracefig_status":rst,"rule":"complete iff figures delivered & K1-K6 pass"},deliverables=dval,summary=stxt,exception_scan=escan,**({}if ccp_m else{_KCC:cc}),**({_KPE:tpes}if tpes is not None else{}))
 for fl in cf:
  nm,cn=fl["name"],_ti.canonical_field(fl["name"])
  if nm.lower()==_q1 and nm!=_q1:res[nm]=rep
  elif cn==_KCC and nm!=_KCC and fl.get("shape")!="path":res[nm]=cc
  elif cn==_q45 and nm!=_q45:res[nm]=stxt
 [res.setdefault(k,vals[k])for k in"exceptions decisions change_records six_elements human_confirmation editable_source export_artifact sources uncertainty caption content_map stream_register connection_ports runtime files".split()]
 if _is(res.get(_KES),_C):res["editable_source_detail"]=vals[_KES]
 if cm_fn:res.setdefault("outline",outline);res.setdefault(_KRQ,rrows[:20]);res.setdefault(_KE1,_cprov(efull,40,80))
 if baf:res.setdefault(_KBA,baf)
 res=_reorder(res);jsz=lambda d:_D(json.dumps(d,ensure_ascii=False,indent=1).encode("utf-8"))+1;spill=copy.deepcopy(fcm)if cm_fn==_FCM else None
 if jsz(res)>45000:
  spill=copy.deepcopy(fcm);sf_cm=cm_fn or _FCM;scs[sf_cm]=("json",copy.deepcopy(fcm))
  if _is(res[_KDL],_A):delivs[_KCM]=sf_cm
  elif sf_cm not in res[_KDL]:res[_KDL].append(sf_cm)
  for lim,ql,sl in((60,72,20),(45,52,14),(30,38,10),(18,28,6),(10,20,3),(4,16,2),(0,0,0)):
   if jsz(res)<=45000:break
   trm={"file":sf_cm,"elements_count":_D(efull),"cited_count":cited,"requirements_count":_D(rrows),"outline":outline,_KRQ:rrows[:20],_KEP:_cprov(efull,lim,ql),_KSR:sreg[:sl],_KCP:cpts[:sl],**ecm}
   for k in _B(res):
    if(k==_KCM or _ti.canonical_field(k)==_KCM)and _is(res[k],_A):res[k]=trm
   if _is(res.get(_KE1),_B):res[_KE1]=_cprov(efull,lim,ql)
   res[_KSR],res[_KCP]=sreg[:sl],cpts[:sl]
  for sn_,cn_,en_,fl_ in((10,16,14,0),(6,8,8,1)):
   if jsz(res)<=46500:break
   for k,src,n in((_q10,srm,sn_),(_KCR,chgs,cn_),("exceptions",exi,en_)):
    if _is(res.get(k),_B):res[k]=src[:n]
   if fl_:res["human_confirmation"]={_q45:hco[_q45],"pending":hco["pending"][:5]}
   else:outline[_q32]=outline[_q32][:15]
  res=_reorder(res)
 _store_sc(res,{k:v for k,v in scs.items()if v is not None},cc,fcm,srm);return res,spill
_mc=lambda v,w=60:"-"if v in(None,"")else _sh(_C(v).replace("|","/").replace("\n"," "),w).replace("\u00b7","-")
def render_figure_review(result_obj,units,figures,findings,change_records=None,sidecars=None):
 r=result_obj if _is(result_obj,_A)else{};scr=_get_sc_rec(r)or{};ls_=lambda v:_B(v)if _is(v,_B)else[];rd_=lambda k,sk:r[k]if _is(r.get(k),_A)else(sidecars[r[k]]if _is(sidecars,_A)and _is(r.get(k),_C)and _is(sidecars.get(r[k]),_A)else(scr[sk]if _is(scr.get(sk),_A)else{}))
 st,cid,excs,rs,cc,cm=_C(r.get(_q1)or"unknown"),_C(r.get(_q46)or"unknown"),ls_(r.get("exceptions")),(r.get("reviewer_summary")if _is(r.get("reviewer_summary"),_A)else{}),rd_(_KCC,"cc"),rd_(_KCM,"cm");cc_r=r.get(_KCC)
 pv,rq,sr=ls_(cm.get(_KEP)if _is(cm.get(_KEP),_B)else r.get(_KE1)),ls_(cm.get(_KRQ)if _is(cm.get(_KRQ),_B)else r.get(_KRQ)),ls_(r.get(_KSR)if _is(r.get(_KSR),_B)else cm.get(_KSR));scr_,cg,figs=r.get(_q10),ls_(change_records if change_records is not None else r.get(_KCR)),[f for f in figures or()if _is(f,_A)]
 sc_=_B(scr_)if _is(scr_,_B)else(_B(scr["src"])if _is(scr.get("src"),_B)and scr["src"]else([{"_link":scr_.strip()}]if _is(scr_,_C)and scr_.strip()else[]));exc_tot=_I(rs[_q30])if rs.get(_q30)is not None else _D(excs)
 ryd=(r.get("runtime")if _is(r.get("runtime"),_A)else{}).get("resources_yaml");ryd=ryd if _is(ryd,_A)else{};ef_=ls_(ryd.get("files"))
 env_ln="- **Environment**: `resources.yaml`=%s (`%s`%s; in `result.json`)"%("emitted"if ryd.get("emitted")else"embedded-only",ryd.get("environment")or _q37,(" sha256=%s"%ef_[0][_q4])if ef_ and _is(ef_[0],_A)and ef_[0].get(_q4)else"")
 def mk(pc,sc,rc,ec,cc_):
  ls=["# Figure Review: %s | status=%s | exceptions=%d"%(cid,st,exc_tot),"","- **Skill**: `TraceFig %s` | **K1-K6**: `%s` | **Figs**: %d | **Min text**: `%s pt` | **DOM**: `%s`"%(r.get("skill_version")or _ti.VERSION,"PASS"if rs.get("gating_passed")else"PARTIAL",_I(rs.get("figures_delivered")or _D(figs)),rs[_KSP]if rs.get(_KSP)is not None else"n/a",rs.get(_KDA)or _KNR),env_ln,"","## 1. Deliverables & Outline","","| Figure | Mode | Size (mm) | Backend | Texts | Layers | Chart |","| --- | --- | --- | --- | ---: | --- | --- |"]
  for f in figs:
   sf,pm,dm=f.get(_KSF)or{},f.get(_q9),f.get(_KDM)if _is(f.get(_KDM),_A)else{};cv=f.get(_KPE)if f.get(_KPE)is not None else dm.get(_KPE)
   ls.append("| %s | %s | %s | %s | %d | %s | %s |"%(_mc(f.get("name"),26),_mc(f.get(_q0)or f.get("kind")or"native",14),"%.1fx%.1f"%(pm[0],pm[1])if pm and _D(pm)==2 else"-",_mc(f.get(_q8)or"none",12),_I(sf.get("texts")or 0),_mc(",".join(sf.get(_q16)or()),28),_C(cv)if cv is not None else"-"))
  if not figs:ls.append("| (none) | - | - | - | 0 | - | - |")
  grows=[c for c in(_B(cc.get("gating")or())if _is(cc.get("gating"),_B)else[])+(_B(cc.get(_q44)or())if _is(cc.get(_q44),_B)else[])if _is(c,_A)]
  ls+=["","## 2. Gate Checks (K1-K6 & I1-I14)","","| ID | Check | Result | Detail |",_q11]+(["| %s | %s | `%s` | %s |"%(c.get("id"),_mc(c.get("name"),22),c.get(_q23),_mc(c.get(_q26),68))for c in grows]or(["| K1-K6 | sidecar | `%s` | see `%s` |"%("pass"if rs.get("gating_passed")else"partial",_mc(cc_r,40))]if _is(cc_r,_C)else[_q34]))
  ls+=["","## 3. Entity & Value Provenance","","| ID | Label | Source Unit | Quote |",_q11]+(["| %s | %s | %s | %s |"%(_mc(p.get("id"),14),_mc(p.get("label"),30),_mc(",".join(p["s"][:6])if _is(p.get("s"),_B)else p.get("s"),44),_mc(p.get("quote"),48))for p in[x for x in pv if _is(x,_A)and x.get("type")!="edge"][:pc]]or[_q34])
  ls+=["","## 4. Relations / Flows","","| ID | From | To | Kind | Marker | Source Unit |","| --- | --- | --- | --- | --- | --- |"]+(["| %s | %s | %s | %s | %s | %s |"%(_mc(x.get("id"),12),_mc(x.get("from"),16),_mc(x.get("to"),16),_mc(x.get("kind"),12),_mc(x.get(_q48),10),_mc(x.get("s"),42))for x in sr[:sc]if _is(x,_A)]or["| - | - | - | - | - | - |"])
  t5=["| req | %s | `%s` | %s |"%(_mc(q.get("id"),10),_mc(q.get(_q1),12),_mc(q.get("requirement"),52))for q in rq[:rc]if _is(q,_A)]+[("| src | %s | file | see sidecar |"%_mc(s["_link"],32)if(_is(s,_A)and"_link"in s)else("| src | %s | %s | %d/%d cited |"%(_mc(s.get("file"),28),_mc(s.get("kind"),12),_I(s.get("cited_units")or 0),_I(s.get("units")or 0))if _is(s,_A)else"| src | %s | file | - |"%_mc(s,28)))for s in sc_[:rc]]+["| chg | %s | %s | %s |"%(_mc(c.get("op_id")or c.get("id")or c.get("target")or c.get("element")or"chg",16),_mc(c.get("do")or c.get("change")or"edit",14),_mc(c.get("why")or c.get("reason")or c.get("after")or"-",44))for c in cg[:cc_]if _is(c,_A)]
  ls+=["","## 5. Workorder Requirements & Sources + Changes","","| Type | ID / File | Status / Kind | Detail / Cited |",_q11]+(t5 or[_q34])
  erows=[("| %s | %s | %s | %s |"%(_mc(e.get("type"),22),_mc(e.get("location"),16),_mc(e.get("action"),10),_mc(e.get(_q26),52))if _is(e,_A)else"| note | - | review | %s |"%_mc(e,52))for e in excs[:ec]]
  ls+=["","## 6. Open Exceptions","","| Type | Location | Action | Detail |",_q11]+(erows+(["| ... | +%d more | result.json | total=%d |"%(exc_tot-ec,exc_tot)]if exc_tot>_D(erows)else[])if erows else["| none | - | - | 0 open exceptions |"])
  return("\n".join(ls).rstrip()+"\n").replace("\u00b7","-")
 for cp in((24,18,12,16,10),(14,10,8,12,6),(8,6,5,8,4),(4,4,3,5,2)):
  t=mk(*cp)
  if _D(t.encode("utf-8"))<=7950:return t
 return mk(2,2,2,3,1).encode("utf-8")[:7960].decode("utf-8","ignore").rstrip()+"\n"
def publish(paths,staged_files,result_obj,review_md_text,resources_yaml_text=None,gen=1):
 paths.ensure();od,pub=paths.out_dir,{};sn=_j(paths.versions_dir,"gen-%d"%_I(gen or 1));os.makedirs(sn,exist_ok=True)
 for rel,src in(staged_files.items()if _is(staged_files,_A)else staged_files or()):
  rn,sp=_C(rel).replace("\\","/").lstrip("/"),_C(src)
  if rn=="result.json"or not _isf(sp):continue
  ds=_j(od,rn)
  if _op.dirname(ds):os.makedirs(_op.dirname(ds),exist_ok=True)
  tp=ds+".tf-tmp%d"%os.getpid();shutil.copyfile(sp,tp);os.replace(tp,ds);pub[rn]={"bytes":_op.getsize(ds),_q4:sha256(ds)}
  if rn.endswith((".svg",".pdf",".png"))and"/"not in rn:
   try:shutil.copyfile(ds,_j(sn,rn))
   except OSError:pass
 for ky,pth,tx in((_FRY,paths.resources_yaml,resources_yaml_text),(_FFR,paths.review_md,review_md_text)):
  if tx is not None:_ti.write_text(pth,tx);pub[ky]={"bytes":_op.getsize(pth),_q4:sha256(pth)}
 for fn in os.listdir(od):
  fp=_j(od,fn)
  if fn not in pub and fn!="result.json"and _isf(fp)and fn.lower().endswith((".svg",".pdf",".png",".tiff",".tif",".jpg",".jpeg",".eps")):
   try:os.remove(fp)
   except OSError:pass
 if _is(result_obj,_A):
  result_obj["files"]=_A(_E(pub.items()));jsz=lambda d:_D(json.dumps(d,ensure_ascii=False,indent=1).encode("utf-8"))+1
  for lm,sl in((20,8),(10,4),(4,2),(0,0)):
   if jsz(result_obj)<=49500:break
   cm=result_obj.get(_KCM)
   for d,k,n in((cm,_KEP,lm),(cm,_KSR,sl),(cm,_KCP,sl),(result_obj,_KE1,lm),(result_obj,_KSR,sl),(result_obj,_KCP,sl)):
    if _is(d,_A)and _is(d.get(k),_B):d[k]=d[k][:n]
  _ti.write_json(paths.result_json,result_obj,compact=False);pub["result.json"]={"bytes":_op.getsize(paths.result_json),_q4:sha256(paths.result_json)}
 return _A(_E(pub.items()))
def _prep_fitz(rw,wm=None,hm=None):
 bm,pm=_C.maketrans("0123456789+-x","₀₁₂₃₄₅₆₇₈₉₊₋ₓ"),_C.maketrans("0123456789+-","⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻")
 def fs(m):
  a,inn=m[1],m[2];bs=re.search(r'\bbaseline-shift\s*=\s*(["\'])([^"\']*)\1',a,re.I);st=None if bs else re.search(r'\bstyle\s*=\s*(["\'])([^"\']*)\1',a,re.I);sb=re.search(r'(?:^|;)\s*baseline-shift\s*:\s*([^;!\s"\']+)',st[2],re.I)if st else None;sh=(bs[2]if bs else(sb[1]if sb else"")).strip().lower()
  return m[0]if sh in _NBS else(inn.translate(bm)if sh=="sub"or sh.startswith("-")else(inn.translate(pm)if sh in("super","sup")or sh.startswith("+")or(sh and sh[0].isdigit())else m[0]))
 fl=re.sub(r'<tspan(\s+[^>]*)>((?:(?!<tspan\b)[\s\S])*?)</tspan>',fs,rw,flags=re.I)
 for _ in range(3):
  nx=re.sub(r'<tspan(\s+[^>]*)?>((?:(?!<tspan\b)[\s\S])*?)</tspan>',lambda m:m[0]if re.search(r'\b(?:x|y|dx|dy|id)\s*=',m[1]or"",re.I)else m[2],fl,flags=re.I)
  if nx==fl:break
  fl=nx
 fl=re.sub(r'<text(?![^>]*\bfont-family\s*=)(?=[\s>])','<text font-family="sans-serif"',fl);rm=re.search(r"<(?:[A-Za-z_][\w.-]*:)?svg\b[^>]*>",fl)
 if rm:
  tg=rm[0];hw,hh=_F(re.search(r"\swidth\s*=",tg)),_F(re.search(r"\sheight\s*=",tg))
  if not hw or not hh:
   uw,uh=wm,hm;vm=re.search(r'\sviewBox\s*=\s*["\']([^"\']+)["\']',tg);ns=re.findall(_NUM,vm[1])if vm else[]
   if _D(ns)==4 and _Y(ns[2])>0 and _Y(ns[3])>0:uw,uh=uw or _Y(ns[2])/PX_MM,uh or _Y(ns[3])/PX_MM
   ij=(""if hw or not uw else' width="%.2fmm"'%_Y(uw))+(""if hh or not uh else' height="%.2fmm"'%_Y(uh))
   if ij:cl=2 if tg.endswith("/>")else 1;fl=fl[:rm.start()]+tg[:-cl]+ij+tg[-cl:]+fl[rm.end():]
 return fl
def worker_main(mode,af):
 a,r,t0=_ti.load_json(af,{})or{},{"ok":False},time.time()
 try:
  if mode in("pw","warm"):
   if mode=="warm"and os.name=="posix":
    try:import signal;signal.alarm(35)
    except Exception:pass
   from playwright.sync_api import sync_playwright;import threading;play,br=sync_playwright().start(),None
   try:
    kw={"headless":True,"args":CHROME_FLAGS[1:]};mode=="warm"and kw.update(timeout=30000)
    try:br=play.chromium.launch(**kw)
    except Exception as e1:
     if a.get(_q6)and _isf(a[_q6]):br=play.chromium.launch(executable_path=a[_q6],**kw)
     else:raise e1
    r["version"]=br.version
    if mode=="warm":pg=br.new_page();pg.set_default_timeout(25000);pg.set_content("<svg xmlns='http://www.w3.org/2000/svg' width='10' height='10'><text x='1' y='9'>a</text></svg>",wait_until="domcontentloaded");pg.pdf(width="20mm",height="20mm");r["ok"]=True
    else:
     wx,hx=_Y(a["w_mm"])*PX_MM,_Y(a["h_mm"])*PX_MM;pg=br.new_context(viewport={"width":_I(wx+.999),"height":_I(hx+.999)},device_scale_factor=max(1.,_Y(a.get("dpi",300))/96.)).new_page();pg.set_content(_ti.read_text(a["html"]),wait_until="domcontentloaded")
     try:r[_q3]=pg.evaluate(GLYPH_TEST)
     except Exception:r[_q3]=None
     if a.get("audit_dom"):
      try:r[_KDA]=pg.evaluate(DOM_AUDIT_JS)
      except Exception as de:r[_KDA],r["dom_error"]=None,_C(de)[:100]
     pg.pdf(path=a["pdf"],width="%smm"%a["w_mm"],height="%smm"%a["h_mm"],print_background=True,prefer_css_page_size=True,page_ranges="1",margin={"top":"0","right":"0","bottom":"0","left":"0"})
     if a.get("need_png",True)and a.get("png"):
      try:pg.screenshot(path=a["png"],clip={"x":0,"y":0,"width":wx,"height":hx});r["png"]=True
      except Exception:r["png"]=False
     else:r["png"]=False
     r["ok"]=_isf(a["pdf"])
   except Exception as e:r["error"]="%s: %s"%(type(e).__name__,_C(e).splitlines()[0][:120]if _C(e)else"")
   finally:
    r["secs"]=_G(time.time()-t0,2)
    if not(mode=="warm"and not r.get("ok")and"timeout"in _C(r.get("error")or"").lower()):
     try:_ti.write_json(a[_q23],r)
     except Exception:pass
    ev=threading.Event();pr_=_H(_H(_H(_H(play,"_impl_obj",None),"_connection",None),"_transport",None),"_proc",None);dp=_H(pr_,"pid",None)
    def wd():
     if not ev.wait(2.):
      try:
       if dp:
        if os.name=="nt":_sp.run(["taskkill","/PID",_C(dp),"/T","/F"],stdout=_DN,stderr=_DN,timeout=5)
        else:
         try:import signal;os.killpg(os.getpgid(dp),signal.SIGKILL)
         except Exception:pr_.kill()
      except Exception:pass
      os._exit(0)
    threading.Thread(target=wd,daemon=True).start()
    for fn in(br.close if br else(lambda:None),play.stop):
     try:fn()
     except Exception:pass
    ev.set();return 0
  elif mode==_q6:
   import pathlib;pf=a.get("chrome_profile")or tempfile.mkdtemp(prefix="tf-ch-",dir=a["work"]);os.makedirs(pf,exist_ok=True)
   try:
    c=_qc([a[_q6]]+a["flags"]+["--user-data-dir="+pf,"--no-pdf-header-footer","--print-to-pdf-no-header","--print-to-pdf="+a["pdf"],pathlib.Path(a["html"]).resolve().as_uri()]);r.update(ok=c==0 and _isf(a["pdf"]),version=_bn(a.get(_q6)or _q6),**({}if c==0 and _isf(a["pdf"])else{"error":"chrome exit %s"%c}))
   finally:shutil.rmtree(pf,ignore_errors=True)
  elif mode=="fitz_svg":
   import fitz;open(a["pdf"],"wb").write(fitz.open(stream=_prep_fitz(_ti.read_text(a["svg"]),a.get("w_mm"),a.get("h_mm")).encode("utf-8"),filetype="svg").convert_to_pdf());r.update(ok=True,version="pymupdf svg")
  elif mode in("rsvg",_q28):
   b=a.get(mode);ds=_C(_I(a.get("dpi",300)));c=_qc([b,"-f","pdf","-d","96","-p","96","-o",a["pdf"],a["svg"]]if mode=="rsvg"else[b,a["svg"],"--export-type=pdf",_q53+a["pdf"]]);r.update(ok=c==0 and _isf(a["pdf"]),version=_bn(b or mode))
   if r["ok"]and a.get("need_png",True)and a.get("png"):r["png"]=_qc([b,"-f","png","-d",ds,"-p",ds,"-o",a["png"],a["svg"]]if mode=="rsvg"else[b,a["svg"],"--export-type=png","--export-dpi="+ds,_q53+a["png"]])==0 and _isf(a["png"])
  else:r["error"]="unknown "+mode
 except Exception as e:r["error"]="%s: %s"%(type(e).__name__,_C(e).splitlines()[0][:120]if _C(e)else"")
 r["secs"]=_G(time.time()-t0,2)
 if not(mode=="warm"and not r.get("ok")and"timeout"in _C(r.get("error")or"").lower()):_ti.write_json(a[_q23],r)
 return 0
DOM_AUDIT_JS=r"""()=>{let S=document.querySelector('svg');if(!S)return null;let C=getComputedStyle,M=Math,mn=M.min,mx=M.max,Q=s=>[...S.querySelectorAll(s)],R=(v,n=1)=>+v.toFixed(n),P=(a,x,n=25)=>a.length<n&&a.push(x),A=(e,k)=>e.getAttribute(k)||'',sc=S.getScreenCTM&&S.getScreenCTM(),iv=null;try{iv=sc?sc.inverse():null}catch(_){}let pV=(x,y)=>{if(!iv)return[x,y];let p=S.createSVGPoint();p.x=x;p.y=y;let q=p.matrixTransform(iv);return[q.x,q.y]},B=e=>{let r=e.getBoundingClientRect();if(!r||(!r.width&&!r.height))return[0,0,0,0,0,0];let c=[pV(r.left,r.top),pV(r.right,r.top),pV(r.left,r.bottom),pV(r.right,r.bottom)],xs=c.map(k=>k[0]),ys=c.map(k=>k[1]),x0=mn(...xs),y0=mn(...ys),x1=mx(...xs),y1=mx(...ys);return[x0,y0,x1,y1,x1-x0,y1-y0]},vv=S.viewBox&&S.viewBox.baseVal,sr=vv&&vv.width>0&&vv.height>0?[vv.x,vv.y,vv.x+vv.width,vv.y+vv.height,vv.width,vv.height]:B(S),I=(a,b)=>[mn(a[2],b[2])-mx(a[0],b[0]),mn(a[3],b[3])-mx(a[1],b[1])],O=(a,b)=>mx(b[0]-a[0],b[1]-a[1],a[2]-b[2],a[3]-b[3]),H=e=>{if(e.closest('defs,clipPath,mask,pattern,symbol,marker'))return 1;for(let c=e;c;c=c==S?0:c.parentElement){let s=C(c);if(s.display=='none'||s.visibility=='hidden'||+s.opacity==0)return 1}return 0},isF=e=>{let f=C(e).fill.trim().toLowerCase();return f&&f!='none'&&f!='transparent'&&f!='rgba(0, 0, 0, 0)'},idO=(e,p,n)=>A(e,'data-id')||e.id||p+n,SH='rect,circle,ellipse,polygon,path',tV=(e,p)=>{let m=e.getScreenCTM&&e.getScreenCTM();if(!m)return[p.x,p.y];let q=p.matrixTransform(m);return pV(q.x,q.y)},pls=Q('rect').filter(r=>!H(r)&&isF(r)&&!r.closest('#layer-bg,#layer-background,#layer-compartments')).map(r=>[B(r),r]).filter(([b])=>b[4]>0&&b[5]>0&&b[4]*b[5]<sr[4]*sr[5]*.25),hHl=e=>{let s=C(e),st=(s.stroke||'none').toLowerCase();return(s.paintOrder||'').toLowerCase().includes('stroke')&&(parseFloat(s.strokeWidth)||0)>=2&&st!='none'&&st!='transparent'},hPl=(b,e)=>pls.some(([p,r])=>p[4]<=b[4]+28&&p[5]<=b[5]+18&&I(b,p)[0]>b[4]*.7&&I(b,p)[1]>b[5]*.7&&(r.compareDocumentPosition(e)&4)),pair=(ls,o,mg,lm)=>{let s=[...ls].sort((a,b)=>a.b[0]-b.b[0]);for(let i=0;i<s.length&&o.length<lm;i++)for(let j=i+1;j<s.length&&o.length<lm;j++){let x=s[i],y=s[j];if(y.b[0]>=x.b[2]-1.5)break;let[ix,iy]=I(x.b,y.b);if(ix>1.5&&iy>1.5){let dx=0,dy=0;if(iy<=ix)dy=(y.b[1]+y.b[3]>=x.b[1]+x.b[3]?1:-1)*(iy+mg);else dx=(y.b[0]+y.b[2]>=x.b[0]+x.b[2]?1:-1)*(ix+mg);P(o,{id:y.id,other_id:x.id,a:x.id,b:y.id,a_txt:x.tx||'',b_txt:y.tx||'',ix:R(ix),iy:R(iy),dx:R(dx),dy:R(dy),area:R(ix*iy)},lm)}}};let tr=[],st=[],cl=[],bx=[],ov=[],mp=1e9,ti=0;for(let e of Q('text')){let tx=(e.textContent||'').replace(/\s+/g,' ').trim().slice(0,48);if(H(e)||!tx)continue;let r=B(e);if(!r[4]&&!r[5])continue;let id=e.id||A(e,'data-id')||'t'+ti++;let m=e.getScreenCTM(),px=(parseFloat(C(e).fontSize)||0)*(m?M.hypot(m.c,m.d):1),pt=px*.75;if(px>0){mp=mn(mp,pt);if(px<7.95)P(st,{id,txt:tx,px:R(px,2),pt:R(pt,2)})}let ob=O(r,sr);if(ob>.5)P(cl,{id,txt:tx,kind:'viewBox',out_px:R(ob),dx:R(r[0]<sr[0]?sr[0]-r[0]+2:r[2]>sr[2]?sr[2]-r[2]-2:0),dy:R(r[1]<sr[1]?sr[1]-r[1]+2:r[3]>sr[3]?sr[3]-r[3]-2:0)});let g=e.parentElement&&e.parentElement.closest('g[id],g[data-id]');if(g&&g!=S&&!/^layer-/.test(g.id||'')){let cb=0,ba=0,bid=A(g,'data-id')||g.id;for(let c of g.children)if(c.localName=='rect'&&!H(c)){let b=B(c);if(b[4]>=12&&b[5]>=10&&b[4]*b[5]>ba){ba=b[4]*b[5];cb=b;if(c.id)bid=c.id}}if(cb){let[ox,oy]=I(r,cb),o=O(r,cb);if(ox>2&&oy>2&&o>1.5){let dw=R(mx(0,r[2]-cb[2])+mx(0,cb[0]-r[0])+6);P(cl,{id,txt:tx,kind:'box',box_id:bid,box:bid,out_px:R(o),dw});P(bx,{box_id:bid,id,dw})}}}tr.push({b:r,id,tx,hl:(hHl(e)&&!e.closest('#layer-compartment-labels,#layer-title'))||hPl(r,e),el:e})}pair(tr,ov,2,30);let rbs=Q('rect').filter(e=>!H(e)&&!e.closest('#layer-bg,#layer-background,#layer-legend,[data-legend]')).map((e,i)=>{let s=C(e),sw=parseFloat(s.strokeWidth)||0,st=(s.stroke||'none').toLowerCase();if(sw<0.5||st=='none'||st=='transparent')return null;let b=B(e);return(b[4]>=8&&b[5]>=8&&!(b[4]>=sr[4]*.9&&b[5]>=sr[5]*.9))?[b,e,idO(e,'R',i)]:null}).filter(Boolean);let pe=[];for(let e of Q('path,line,polyline')){if(H(e)||!e.getTotalLength||e.closest('#layer-legend,[data-legend]'))continue;let s=C(e),mk=e.matches('[marker-end],[marker-start]')||s.markerEnd!='none'||s.markerStart!='none';if((!e.closest('#layer-pipes,#layer-edges')&&!mk)||(e.localName=='path'&&isF(e)))continue;let L=0;try{L=e.getTotalLength()}catch(_){}if(L>=8)pe.push({e,L,id:idO(e,'E',pe.length)})}let tstr=[];for(let t of tr){if(tstr.length>=25)break;let b=t.b,hit=0;for(let[rb,re,rid]of rbs){if(hit||t.el.parentElement==re.parentElement&&(re.compareDocumentPosition(t.el)&4)&&b[0]>=rb[0]+1&&b[2]<=rb[2]-1&&b[1]>=rb[1]+1&&b[3]<=rb[3]-1)continue;if(rb[4]<=b[4]+28&&rb[5]<=b[5]+18&&I(b,rb)[0]>b[4]*.7&&I(b,rb)[1]>b[5]*.7&&(re.compareDocumentPosition(t.el)&4))continue;let xo=mn(b[2],rb[2])-mx(b[0],rb[0]),yo=mn(b[3],rb[3])-mx(b[1],rb[1]);if(xo>2&&(b[1]<rb[1]+1.5&&b[3]>rb[1]-1.5||b[1]<rb[3]+1.5&&b[3]>rb[3]-1.5)){let ey=(M.abs((b[1]+b[3])*.5-rb[1])<M.abs((b[1]+b[3])*.5-rb[3]))?rb[1]:rb[3];let dy=(b[1]+b[3])*.5<ey?ey-b[3]-4:ey-b[1]+4;P(tstr,{id:t.id,edge_id:'border:'+rid,kind:'rect-border',txt:t.tx,dx:0,dy:R(dy)});hit=1}else if(yo>2&&(b[0]<rb[0]+1.5&&b[2]>rb[0]-1.5||b[0]<rb[2]+1.5&&b[2]>rb[2]-1.5)){let ex=(M.abs((b[0]+b[2])*.5-rb[0])<M.abs((b[0]+b[2])*.5-rb[2]))?rb[0]:rb[2];let dx=(b[0]+b[2])*.5<ex?ex-b[2]-4:ex-b[0]+4;P(tstr,{id:t.id,edge_id:'border:'+rid,kind:'rect-border',txt:t.tx,dx:R(dx),dy:0});hit=1}}}for(let x of pe){if(tstr.length>=25)break;let sp=mx(8,x.L/120),hi=new Set();for(let d=0;d<=x.L;d+=sp){let p=tV(x.e,x.e.getPointAtLength(d));for(let t of tr){if(t.hl||hi.has(t.id))continue;let b=t.b;if(p[0]>b[0]+1&&p[0]<b[2]-1&&p[1]>b[1]+1&&p[1]<b[3]-1){let p2=tV(x.e,x.e.getPointAtLength(d+2<=x.L?d+2:mx(0,d-2))),tx=p2[0]-p[0],ty=p2[1]-p[1],tl=M.hypot(tx,ty)||1,nx=-ty/tl,ny=tx/tl;if(((b[0]+b[2])*.5-p[0])*nx+((b[1]+b[3])*.5-p[1])*ny<0){nx=-nx;ny=-ny}let mg=mx(7,mn(b[4],b[5])*.55+3);hi.add(t.id);P(tstr,{id:t.id,edge_id:x.id,txt:t.tx,dx:R(nx*mg),dy:R(ny*mg)})}}}}let nov=[],nb=[],ap=S.querySelector('#layer-apparatus');if(ap){let sn=new Set();for(let g of ap.querySelectorAll('g[data-id],g[id]')){if(H(g))continue;let pr=g.parentElement&&g.parentElement.closest('g[data-id],g[id]');if(pr&&ap.contains(pr))continue;let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9,a=0;for(let c of g.querySelectorAll(SH)){if(H(c))continue;let b=B(c);if(b[4]||b[5]){x0=mn(x0,b[0]);y0=mn(y0,b[1]);x1=mx(x1,b[2]);y1=mx(y1,b[3]);a=1}}let gb=a?[x0,y0,x1,y1,x1-x0,y1-y0]:B(g);if(gb[4]>=2&&gb[5]>=2){nb.push({id:A(g,'data-id')||g.id,b:gb});sn.add(g)}}let ri=0;for(let r of ap.querySelectorAll('rect')){if(H(r)||(!r.id&&!A(r,'data-id')&&!A(r,'data-s')))continue;let pg=r.parentElement&&r.parentElement.closest('g[data-id],g[id]');if(pg&&sn.has(pg))continue;let b=B(r);if(b[4]>=36&&b[5]>=20&&b[4]*b[5]<sr[4]*sr[5]*.45)nb.push({id:idO(r,'N',ri++),b})}let rn=[];pair(nb,rn,3,25);for(let o of rn){let xa=nb.find(z=>z.id==o.a),yb=nb.find(z=>z.id==o.b);if(xa&&yb){let aa=xa.b[4]*xa.b[5],ba=yb.b[4]*yb.b[5],bg=aa>=ba?xa.b:yb.b,sm=aa>=ba?yb.b:xa.b;if(mx(aa,ba)>mn(aa,ba)*2.5&&sm[0]>=bg[0]-1&&sm[2]<=bg[2]+1&&sm[1]>=bg[1]-1&&sm[3]<=bg[3]+1)continue}nov.push(o)}}let cpb=Q('#layer-compartments rect,#layer-groups rect').filter(e=>!H(e)).map((e,i)=>{let r=B(e);return[r[0],r[1],r[2],r[3],e,idO(e,'C',i),r[4],r[5]]}).filter(r=>r[6]>=16&&r[7]>=12&&r[6]<=320&&r[7]<=160),sb=(nb.length?nb.map(n=>[n.b[0],n.b[1],n.b[2],n.b[3],0,n.id]):Q(SH).filter(e=>!H(e)&&(e.localName!='path'||isF(e)||/z\s*$/i.test(A(e,'d')))&&!e.matches('[marker-end],[marker-start]')&&!e.closest('#layer-pipes,#layer-edges,#layer-bg,#layer-background,#layer-compartments,#layer-groups,#layer-legend')).map((e,i)=>{let r=B(e);return[r[0],r[1],r[2],r[3],e,idO(e,'S',i),r[4],r[5]]}).filter(r=>r[6]>=2&&r[7]>=2&&!(r[6]>=sr[4]*.9&&r[7]>=sr[5]*.9))).concat(cpb),gp=[];if(sb.length)for(let x of pe)for(let[end,d]of[['start',0],['end',x.L]]){if(gp.length>=25||A(x.e,'data-open-'+end)=='1')continue;let p=tV(x.e,x.e.getPointAtLength(d)),be=1e9,nr='',bxp=p[0],byp=p[1];for(let k of sb){if(k[4]==x.e)continue;let cx=mx(k[0],mn(p[0],k[2])),cy=mx(k[1],mn(p[1],k[3])),ds=M.hypot(cx-p[0],cy-p[1]);if(ds<be){be=ds;nr=k[5];bxp=cx;byp=cy;if(!ds)break}}if(be>16){for(let y of pe){if(y.e==x.e)continue;let sp2=mx(4,y.L/200);for(let d2=0;d2<=y.L;d2+=sp2){let q=tV(y.e,y.e.getPointAtLength(d2));if(M.hypot(q[0]-p[0],q[1]-p[1])<=6){be=0;break}}if(!be)break}}if(be>16&&be<1e9)P(gp,{id:x.id,end,gap_px:R(be),dx:R(bxp-p[0]),dy:R(byp-p[1]),nearest:nr})}let sbs=[];for(let e of Q('line,path')){if(H(e)||!e.getTotalLength||A(e,'data-kind')=='inhibit')continue;let L=0;try{L=e.getTotalLength()}catch(_){}if(L>=3&&L<=24){let a=tV(e,e.getPointAtLength(0)),b=tV(e,e.getPointAtLength(L));sbs.push({e,m:[(a[0]+b[0])*.5,(a[1]+b[1])*.5],ux:(b[0]-a[0])/L,uy:(b[1]-a[1])/L})}}let tb=[];for(let e of Q('[data-kind="inhibit"]')){if(H(e))continue;let dm=A(e,'data-marker').toLowerCase()=='tbar',hm=/#(?:mk-tbar|m-inhibit)/i.test(A(e,'marker-end')+' '+C(e).markerEnd),hs=0;if(!hm&&e.getTotalLength)try{let L=e.getTotalLength();if(L>=2){let p1=tV(e,e.getPointAtLength(L)),p0=tV(e,e.getPointAtLength(mx(0,L-2))),dl=M.hypot(p1[0]-p0[0],p1[1]-p0[1])||1,vx=(p1[0]-p0[0])/dl,vy=(p1[1]-p0[1])/dl;hs=sbs.some(s=>s.e!=e&&M.hypot(s.m[0]-p1[0],s.m[1]-p1[1])<=6&&M.abs(vx*s.ux+vy*s.uy)<.5)}}catch(_){}if(!(dm&&(hm||hs)))P(tb,{id:idO(e,'E',tb.length),data_marker:dm,has_visual_tbar:!!(hm||hs)})}let pc=new Set(Q('path,line,polyline').filter(e=>!H(e)&&!e.closest('#layer-legend,[data-legend]')).map(e=>C(e).stroke).filter(s=>s&&s!='none')),plg=[];for(let e of Q('#layer-legend path,#layer-legend line,[data-legend] path,[data-legend] line')){if(H(e))continue;let sc_=C(e).stroke;if(sc_&&sc_!='none'&&!pc.has(sc_)){let b=B(e),lt='';for(let t of tr){if(M.abs((t.b[1]+t.b[3])-(b[1]+b[3]))<22&&t.b[0]>=b[0]-4&&t.b[0]<=b[2]+28){lt=t.tx;break}}P(plg,{id:idO(e,'L',plg.length),stroke:sc_,txt:lt})}}let cbx=nb.filter(n=>n.b[4]>=40&&n.b[5]>=20&&n.b[4]<=240&&n.b[5]<=110),pbx=[];for(let x of pe){if(pbx.length>=20||x.L<24)continue;let p0=tV(x.e,x.e.getPointAtLength(0)),p1=tV(x.e,x.e.getPointAtLength(x.L)),sp=mx(8,x.L/80),hi=new Set(),inB=(p,b,m)=>p[0]>b[0]+m&&p[0]<b[2]-m&&p[1]>b[1]+m&&p[1]<b[3]-m;for(let d=10;d<=x.L-10;d+=sp){let p=tV(x.e,x.e.getPointAtLength(d));for(let n of cbx){if(hi.has(n.id)||inB(p0,n.b,-4)||inB(p1,n.b,-4))continue;if(inB(p,n.b,5)){hi.add(n.id);let nt=tr.find(t=>t.b[0]>=n.b[0]-2&&t.b[2]<=n.b[2]+2&&t.b[1]>=n.b[1]-2&&t.b[3]<=n.b[3]+2);P(pbx,{id:x.id,box_id:n.id,txt:nt?nt.tx:''})}}}}let rva=[],km={sat2:/饱和器[②2]|sat\s*2/i,sat1:/饱和器[①1]|sat\s*1/i,sat:/饱和|bubbler|saturator/i,valve:/三通阀|valve/i,mixer:/混合|mixer/i,reactor:/反应|reactor|furnace/i,condenser:/冷凝|condenser/i,scrubber:/碱液|尾气|scrubber/i,exhaust:/排空|exhaust|vent/i,trap:/冷阱|cold\s*trap/i,lamp:/灯|lamp/i,gc:/gc|chromatograph/i,pid:/pid/i},fnN=nm=>{let l=nm.toLowerCase(),n=nb.find(z=>z.id.toLowerCase()==l);if(n)return n.b;let rx=km[l];if(!rx)try{rx=new RegExp(l.replace(/[.*+?^${}()|[\]\\]/g,'\\$&').replace(/[-_]/g,'\\s*'),'i')}catch(_){return null}let t=tr.find(z=>rx.test(z.tx));return t?t.b:null},dB=(p,b)=>M.hypot(mx(b[0],mn(p[0],b[2]))-p[0],mx(b[1],mn(p[1],b[3]))-p[1]);for(let x of pe){let fr=A(x.e,'data-from'),to=A(x.e,'data-to'),me=A(x.e,'marker-end')||C(x.e).markerEnd;if(!fr||!to||!me||me=='none'||A(x.e,'marker-start'))continue;let fb=fnN(fr),tb2=fnN(to);if(fb&&tb2&&M.hypot((fb[0]+fb[2]-tb2[0]-tb2[2])*.5,(fb[1]+fb[3]-tb2[1]-tb2[3])*.5)>25){let p0=tV(x.e,x.e.getPointAtLength(0)),p1=tV(x.e,x.e.getPointAtLength(x.L));if(dB(p0,tb2)+dB(p1,fb)+25<dB(p0,fb)+dB(p1,tb2))P(rva,{id:x.id,from:fr,to:to})}}return{source:'playwright',dom_geometry_checked:true,w_vb:R(sr[4]),h_vb:R(sr[5]),text_count:tr.length,min_text_pt:mp<1e9?R(mp,2):null,small_text:st,clipped:cl,box_expands:bx,overlaps:ov,text_stroke:tstr,node_overlaps:nov,port_gaps:gp,tbar_issues:tb,phantom_legend:plg,pipe_box:pbx,rev_arrows:rva}}"""
GLYPH_TEST="""()=>{let t=[...document.querySelectorAll('svg text')].map(e=>e.textContent).join(''),c=[...new Set([...t].filter(x=>{let k=x.charCodeAt(0);return k>=0x4e00&&k<=0x9fff}))].slice(0,6);if(!c.length)return null;let v=document.createElement('canvas');v.width=v.height=64;let g=v.getContext('2d');g.font='44px '+(getComputedStyle(document.querySelector('svg')).fontFamily||'sans-serif');g.textBaseline='top';let s=x=>{g.clearRect(0,0,64,64);g.fillText(x,6,6);return v.toDataURL()},m=s(String.fromCharCode(0xffff)),a=c.map(s);return a.some(x=>x==m)?false:!(c.length>1&&new Set(a).size<2)}"""
def cli_export(argv):
 import argparse;ap=argparse.ArgumentParser(prog="tf_out.py export");ap.add_argument("svg");ap.add_argument("--out-dir");ap.add_argument("--dpi",type=_Y,default=300);ap.add_argument("--timeout",type=_Y,default=45.);ap.add_argument("--audit-dom",action="store_true")
 try:a=ap.parse_args(argv)
 except SystemExit:return 1
 if not _isf(a.svg):print('{"ok":false,"error":"missing SVG"}');return 1
 sa,od=_op.abspath(a.svg),_op.abspath(a.out_dir or _op.dirname(_op.abspath(a.svg)));os.makedirs(od,exist_ok=True);st,dv,pm=_op.splitext(_bn(sa))[0],_ti.parse_dpi(a.dpi,300),svg_page_mm(sa);pp,np_=_j(od,st+".pdf"),_j(od,st+".png")
 if not pm:print('{"ok":false,"error":"no page size"}');return 1
 tw=tempfile.mkdtemp(prefix="tf-exp-",dir=od)
 try:
  tl=probe_tools();pr=export_figure(sa,pp,np_,pm,dv,tl,a.audit_dom,timeout=a.timeout,paths=_ti.Paths(work_dir=tw,out_dir=od));rp=inspect_figure({"name":st,_q0:"standalone","svg":sa,"pdf":pr["pdf"],"png":pr["png"],_q9:_B(pm),"dpi":dv,_q3:pr[_q3],_KDA:pr[_KDA]},tools=tl,supplied_raster=True);ok=_F(pr[_q18]and pr[_q19])
  print(json.dumps({"ok":ok,"svg":sa,"pdf":pp if pr[_q18]else None,"png":np_ if pr[_q19]else None,_q9:_B(pm),"dpi":dv,_q8:pr[_q8],_q29:pr[_q29],_KSP:rp[_KSP],_KDA:pr[_KDA],_q36:pr[_q36],"gating":rp["gating"]},ensure_ascii=False,indent=1));return 0 if ok else 1
 finally:shutil.rmtree(tw,ignore_errors=True)
if __name__=="__main__":
 if _D(sys.argv)>=4 and sys.argv[1]=="worker":sys.exit(worker_main(sys.argv[2],sys.argv[3]))
 if _D(sys.argv)>=2 and sys.argv[1]=="export":sys.exit(cli_export(sys.argv[2:]))
 sys.stderr.write("Usage: python3 tf_out.py export IN.svg --out-dir DIR [--dpi 300] [--audit-dom]\n");sys.exit(2)
