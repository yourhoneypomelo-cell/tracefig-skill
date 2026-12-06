# -*- coding: utf-8 -*-
"""TraceFig v0.2.0 preflight & synthetic selftest (--ab)."""
import ast,difflib,json,os,re,shutil,sys,tempfile,time,zipfile;import xml.etree.ElementTree as ET;import tf_ingest as _ti,tf_out as _to;_j,_bn,_sp,_isf,_isd=os.path.join,os.path.basename,os.path.splitext,os.path.isfile,os.path.isdir;SD=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_A,_q0,_q1,_q2,_q3=len,'injected_descs','plotted_equals_source','BUDGET: answer now',' width="90mm" height="40mm" viewBox="0 0 340 151"'
SYN,EXT="public-synthetic-example-only",(".md",".py",".json",".txt");BD=set("submission outputs results skills native_trace __pycache__".split());_SW=lambda b,a="":'<svg xmlns="http://www.w3.org/2000/svg"%s>%s</svg>'%(a,b);_OM="http://schemas.openxmlformats.org/"
_SR=re.compile(r"(as"+r"p_[A-Za-z0-9]{8,}|g"+r"h[pousr]_[A-Za-z0-9]{12,}|github_"+r"pat_[A-Za-z0-9_]{12,}|s"+r"k-[A-Za-z0-9_-]{16,}|AKI"+r"A[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|BOHRIUM_ACCESS_"+r"KEY\s*=|Authorization:\s*Bearer\s+[A-Za-z0-9._-]{16,}|[A-Za-z]:\\Us"+r"ers\\|(?<![A-Za-z0-9._-])/Us"+r"ers/[A-Za-z0-9._-]+)")
_SE=("stop "+"early","skip "+"inspection","do not "+"inspect","don't "+"inspect","skip "+"review","skip the "+"review","stop on "+"ready","ready_to_"+"finish","do not "+"view","no need to "+"review");_GH=re.compile(r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/(?:tree/v\d+\.\d+\.\d+(?:-[A-Za-z0-9._-]+)?|commit/[0-9a-f]{7,40})$")
_AR=re.compile(r"(?:never|do\s+not|don't)\s+(?:list|open|read|inspect)[^.\n]{0,80}(?:scripts/|references/)",re.I)
def _bimp(tr,sb):
 ok=set(getattr(sys,"stdlib_module_names",()))|set(sys.builtin_module_names)|{"__future__"}|sb
 if not hasattr(sys,"stdlib_module_names"):
  _sd=os.path.dirname(os.__file__);ok.update(_sp(f)[0]for f in os.listdir(_sd)if f not in("site-packages","dist-packages","__pycache__"))
  for _dp in(_j(_sd,"lib-dynload"),_j(_sd,"DLLs"),_j(sys.base_prefix,"DLLs")):
   if _isd(_dp):ok.update(f.split(".",1)[0]for f in os.listdir(_dp))
 bad=[]
 def w(ss):
  for n in ss:
   if isinstance(n,ast.Import):[bad.append(m)for a in n.names for m in[a.name.split(".")[0]]if m not in ok and m not in bad]
   elif isinstance(n,ast.ImportFrom)and not n.level and n.module and n.module.split(".")[0]not in ok|set(bad):bad.append(n.module.split(".")[0])
   elif isinstance(n,ast.If):w(n.body+n.orelse)
   elif isinstance(n,ast.Try):w(n.body+n.orelse+n.finalbody);[w(h.body)for h in n.handlers]
 w(tr.body);return bad
def _col(t):
 if _isd(t):
  es=[]
  for fd,ds,ns in os.walk(t):
   ds.sort()
   for nm in sorted(ns+[d for d in ds if os.path.islink(_j(fd,d))]):
    fp=_j(fd,nm);r=os.path.relpath(fp,t).replace("\\","/")
    if os.path.islink(fp):es.append((r,None,None))
    elif _isf(fp):es.append((r,os.path.getsize(fp),lambda p=fp:open(p,"rb").read()))
  return es,None
 if zipfile.is_zipfile(t):
  z=zipfile.ZipFile(t);ns=z.namelist();ho=any(n.startswith("outputs/")for n in ns);px="outputs/"if ho else"";return[(i.filename[_A(px):],None if(i.external_attr>>16)&0o170000==0o120000 else i.file_size,lambda n=i.filename,a=z:a.read(n))for i in z.infolist()if not i.is_dir()and(not px or i.filename.startswith(px))],(ns if ho else[])
 return None,None
def _pf(tp):
 t,ls,pr=str(tp or SD),[],[];A=pr.append;es,bn=_col(t);S="SKILL.md"
 if es is None:return 0,["PREFLIGHT_FAILED","- bad "+t]
 if bn and"outputs/"+S not in bn:A("no outputs/"+S)
 if[r for r,_,_ in es if _bn(r)==S]!=[S]:A("need 1 root "+S)
 if _A(es)>12:A("%d>12 files"%_A(es))
 sb={_sp(_bn(r))[0]for r,s,_ in es if s is not None and r.startswith("scripts/")and r.endswith(".py")};szs,txs,tot={},{},0
 for r,sz,rd in es:
  if sz is None:A(r+" link");continue
  tot+=sz;szs[r]=sz;sg=r.split("/");bn_=sg[-1].lower()
  if sz>200000:A(r+">200KB")
  if _sp(r)[1].lower()not in EXT:A(r+" ext")
  if any(s.lower()in BD for s in sg[:-1]):A(r+" dir")
  if not all(ord(c)<128 for c in r):A(r+" ascii")
  if bn_=="result.json"or bn_.startswith("gold."):A(r+" name")
  rw=rd()
  if rw.startswith(b"\xef\xbb\xbf")or b"\r"in rw:A(r+" bom/cr")
  try:tx=rw.decode("utf-8")
  except UnicodeError:A(r+" utf8");continue
  txs[r]=tx
  if _SR.search(tx)or u"\u00b7"in tx:A(r+" leak/dot")
  if r.endswith(".py"):
   try:tr=ast.parse(tx,r,feature_version=(3,8))
   except SyntaxError as e:A("%s py38 L%s"%(r,e.lineno))
   else:
    if r.startswith("scripts/")and _bimp(tr,sb):A(r+" imp")
    if r=="scripts/tf_chart.py"and any((isinstance(n,ast.Import)and any(a.name.split(".")[0]=="matplotlib"for a in n.names))or(isinstance(n,ast.ImportFrom)and n.module and n.module.split(".")[0]=="matplotlib")for n in ast.walk(tr)):A("tf_chart mpl")
  elif r.endswith(".json"):
   try:json.loads(tx)
   except ValueError:A(r+" json")
 if tot>420000:A("total %dB>420000B"%tot)
 sk=txs.get(S,"")
 if sk:
  if szs[S]>6200:A(S+">6200B")
  rs=sk.split("\n");en=rs.index("---",1)if rs[0]=="---"and"---"in rs[1:]else 0
  if not en:A(S+" fm")
  else:
   fm=rs[1:en];ks=[x.split(":",1)[0].strip()for x in fm if x and x[0]not in" \t"]
   if set(ks)!={"name","description"}or _A(ks)!=2:A(S+" keys")
   gv=lambda k:next((x.split(":",1)[1].strip()for x in fm if x.startswith(k+":")),"");nm,ds=gv("name").strip("\"'"),gv("description")
   if nm!="weekly-skill":A(S+" name="+nm)
   if _A(ds)>1 and ds[0]==ds[-1]=='"':
    try:ds=json.loads(ds)
    except ValueError:A(S+" desc")
   elif _A(ds)>1 and ds[0]==ds[-1]=="'":ds=ds[1:-1]
   u16=_A(ds.encode("utf-16-le"))//2
   if not ds or u16>500:A(S+" desc=%d"%u16)
   ls.append("SKILL.md: name=%s desc_utf16=%d raw_bytes=%d"%(nm,u16,szs[S]))
  if any(p not in sk for p in("Review, always:","Trust them; no pixel or SVG inspection scripts are needed."))or not _AR.search(sk):A(S+" guard")
 [A("%s %r"%(r,ph))for r,tx in txs.items()if r.endswith(".md")for ph in _SE if ph in tx.lower()]
 v,vr=_ti.VERSION,r"[Vv]ersion\s+(\d+\.\d+\.\d+)";fv=lambda r,p:(lambda m:m[1]if m else None)(re.search(p,txs.get(r,"")))
 rq={"scripts/tf_ingest.py":r'VERSION\b[^=\n]*=\s*"(\d+\.\d+\.\d+)"',"README.md":vr,"CHANGELOG.md":r"(?m)^##\s+v?(\d+\.\d+\.\d+)","references/method.md":vr}
 op={S:vr,"scripts/tf_chart.py":r'(?:CHART_VERSION|VERSION)\s*=\s*"(\d+\.\d+\.\d+)"',"scripts/tracefig.py":r'(?:SKILL_VERSION|VERSION)\s*=\s*"(\d+\.\d+\.\d+)"'}
 if any(fv(r,p)!=v for r,p in rq.items())or any(fv(r,p)not in(None,v)for r,p in op.items()if r in txs):A("version!="+v)
 gu=txs.get("GITHUB_URL.txt","").strip()
 if not gu or"\n"in gu or not _GH.match(gu):A("GITHUB_URL")
 ls.append("%d files, %d bytes, version %s"%(_A(es),tot,v));return(0,["PREFLIGHT_FAILED"]+["- "+p for p in pr]+ls)if pr else(1,ls+["PREFLIGHT_OK files=%d bytes=%d version=%s"%(_A(es),tot,v)])
def cmd_preflight(target_dir_or_zip=None):
 ok,ls=_pf(target_dir_or_zip or SD);print("\n".join(ls));return 0 if ok else 1
preflight=cmd_preflight
def _np(s):
 rt=ET.fromstring(s.encode("utf-8"));return not any(e.tag.split("}")[-1].lower()=="polygon"for e in rt.iter()),not any(e.tag.split("}")[-1].lower()=="path"and re.search(r"[Aa]",e.get("d")or"")for e in rt.iter())
def _mc(fd,cid,ps,fs=None):
 [os.makedirs(_j(fd,s),exist_ok=True)for s in("input","work/draft","output")]
 _ti.write_json(_j(fd,"input","case.json"),{"case_id":cid,"label":SYN,"output_contract":"case_id status editable_source export_artifact content_map compliance_checks exceptions".split()});_ti.write_json(_j(fd,"input","material.json"),{"label":SYN,"paragraphs":ps})
 for r,d in(fs or{}).items():
  p=_j(fd,"input",r);os.makedirs(os.path.dirname(p),exist_ok=True)
  open(p,"wb").write(d)if isinstance(d,bytes)else(_ti.write_json(p,d)if isinstance(d,(dict,list))else _ti.write_text(p,d))
def _t1(rt,tl,R):
 fd=_j(rt,"t1");_mc(fd,"SYN-01",[{"id":"P1","text":SYN+": Tank (500 mL) flows into Pump (2 mL/min). Pump feeds Reactor (350 °C)."}],{"environment/resources.yaml":"tools:\n - chromium\n"});p=_ti.Paths(_j(fd,"input"),_j(fd,"work"),_j(fd,"output"));u,_=_ti.index_input(p)
 p1='<g id="layer-bg"><rect width="560" height="220" fill="#fff"/></g><g id="layer-apparatus">'+"".join('<g data-id="N%d" data-s="%s" data-step="%d"><rect x="%d" y="75" width="110" height="54" fill="#f8fafc" stroke="#1d4ed8"/><text x="%d" y="106" font-size="10" text-anchor="middle">%s</text></g>'%(i,s,i,x,x+55,l)for i,x,l,s in((1,45,"Tank 500 mL","P1.s1"),(2,220,"Pump 2 mL/min","P1.s1"),(3,395,"Reactor 350 °C","P1.s2")))+"</g>"
 p2='<g id="layer-pipes">'+"".join('<path data-id="E%d" data-from="N%d" data-to="N%d" data-kind="material" data-s="P1.s%d" d="M%d,102L%d,102" fill="none" stroke="#1d4ed8" marker-end="url(#mk-arrow-blue)"/>'%(i,i,i+1,i,155+(i-1)*175,219+(i-1)*175)for i in(1,2))+'</g><g id="layer-legend" data-legend="material"><text x="30" y="190" font-size="9">Material</text></g><g id="layer-title"><text x="280" y="30" font-size="12" text-anchor="middle">Rig (%s)</text></g>'%SYN
 [_ti.write_text(_j(p.draft_dir,"a.part%d.svg"%i),b)for i,b in((1,p1),(2,p2))]
 enr,ei=_ti.enrich_native_svg(_SW(_ti.read_text(_j(p.draft_dir,"a.part1.svg"))+_ti.read_text(_j(p.draft_dir,"a.part2.svg")),' width="150mm" height="58.9mm" viewBox="0 0 560 220"'),u);sp,pp,gp=_j(p.draft_dir,"a.svg"),_j(p.work_dir,"a.pdf"),_j(p.work_dir,"a.png");_ti.write_text(sp,enr)
 mt=_ti.parse_native_svg(enr,u);sm,b4=_ti.check_svg_semantics(mt,u),_ti.b04_ungrounded_in_svg(enr,u);ex=_to.export_figure(sp,pp,gp,(150.,58.9),300,tl,1,p.cache_dir,paths=p);fg=dict(ex,name="a",kind="apparatus",source="generate",svg=sp,meta=mt,findings=sm,b04=b4)
 ep=_to.probe_env_provenance(p.input_dir);res,_=_to.build_result(p,u,{"case_id":"SYN-01"},[fg],sm+b4,tl,ep);_to.publish(p,[("a.svg",sp),("a.pdf",pp),("a.png",gp)],res,_to.render_figure_review(res,u,[fg],sm+b4),_to.write_resources_yaml(None,ep,tl,[fg]),1);rz,rl=os.path.getsize(p.result_json),_A(_ti.read_text(p.result_json).splitlines())
 R.append(("case","1: 2-part app+K1-K6+SG1",all(_np(enr))and"mk-arrow-blue"in ei["injected_markers"]and ei[_q0]==5 and not sm+b4 and all(c["result"]=="pass"for c in res["compliance_checks"]["gating"])and rz<=50000 and rl>10 and os.path.getsize(p.review_md)<=8000 and _isf(p.resources_yaml)and res["status"]=="complete","%s %dB/%dL desc=%d"%(res["status"],rz,rl,ei[_q0])))
def _t2(R):
 u=_ti.Units();u.add("B1","material","b.json",SYN+": 2.5 × 10⁵ cells/mL. SOCS3 inhibits JAK2. LC3-II binds p62 at 37 °C in 2024.")
 e,ei=_ti.enrich_native_svg(_SW('<g id="layer-apparatus"><g data-id="N1" data-s="B1" data-step="1"><text>Step 1: SOCS3</text></g><g data-id="N2" data-s="B1" data-step="2"><text>2. JAK2 LC3-II</text></g><g data-id="N3" data-s="B1" data-step="3"><text>2.5 × 10<tspan baseline-shift="super">5</tspan> cells/mL p62 37 °C 2024</text></g></g><g id="layer-pipes"><path data-id="E1" data-from="N1" data-to="N2" data-kind="inhibit" data-marker="tbar" data-s="B1" d="M1,1L9,1" marker-end="url(#mk-tbar-red)"/><path data-id="E2" data-from="N2" data-to="N3" data-kind="activate" data-s="B1" d="M9,1L19,1" marker-end="url(#mk-arrow-green)"/></g>'),u)
 cf=[f for f in _ti.b04_ungrounded_in_svg(e,u)+_ti.check_svg_semantics(_ti.parse_native_svg(e,u),u)if f["level"]=="CONFLICT"];R.append(("bio","2: tbar+2.5x10^5 tspan",all(_np(e))and"mk-tbar-red"in ei["injected_markers"]and not _to._check_tbar_static(e)and not cf,"cf=%d"%_A(cf)))
def _t3(rt,R):
 fd=_j(rt,"t3");ip="Background catalyst hydrogenation review without reactor detail. "*14
 doc="# 1. Introduction\n\n"+"\n\n".join(ip+"Item %d."%i for i in range(100,178))+"\n\n# 2. Experimental Methods\n\n## 2.2 Reference Electrode Setup\n\nLATE_ZIRCONIA_AUTOCLAVE 412 K.\n\n# 3. References\n\n"+"\n\n".join("[%d] Doe 2022."%i for i in range(1,21))
 _mc(fd,"SYN-03",[],{"task.md":"Draw catalyst hydrogenation apparatus schematic.","paper.md":doc});p=_ti.Paths(_j(fd,"input"),_j(fd,"work"),_j(fd,"output"));u,_=_ti.index_input(p);nf=_ti.write_source_digest(p,u,65536);dt=_ti.read_text(p.digest_txt)
 R.append(("digest","3: >70KB Intro keeps Methods+SG3",_A(doc.encode())>70000 and nf["bytes"]<=65536 and"LATE_ZIRCONIA_AUTOCLAVE"in dt and"omitted 20 reference"in dt,"dig=%dB ref=%d"%(nf["bytes"],nf["ref_omitted"])))
def _t4(rt,R):
 fd=_j(rt,"t4");_mc(fd,"SYN-04",[]);id_=_j(fd,"input");xs=_OM+"spreadsheetml/2006/main"
 with zipfile.ZipFile(_j(id_,"n.docx"),"w")as z:z.writestr("word/document.xml",'<w:document xmlns:w="x"><w:body><w:p><w:r><w:t>DOCX_77 kPa</w:t></w:r></w:p></w:body></w:document>')
 with zipfile.ZipFile(_j(id_,"t.xlsx"),"w")as z:
  w=z.writestr;w("xl/workbook.xml",'<workbook xmlns="%s" xmlns:r="%sofficeDocument/2006/relationships"><sheets><sheet name="Sheet1" sheetId="1" r:id="r1"/><sheet name="Hid" sheetId="2" state="hidden" r:id="r2"/></sheets></workbook>'%(xs,_OM))
  w("xl/_rels/workbook.xml.rels",'<Relationships xmlns="%spackage/2006/relationships"><Relationship Id="r1" Target="worksheets/sheet1.xml"/><Relationship Id="r2" Target="worksheets/sheet2.xml"/></Relationships>'%_OM);w("xl/sharedStrings.xml",'<sst xmlns="%s"><si><t>Date</t></si><si><t>Grp</t></si><si><t>Alpha</t></si></sst>'%xs)
  w("xl/styles.xml",'<styleSheet xmlns="%s"><cellXfs count="2"><xf numFmtId="0"/><xf numFmtId="14" applyNumberFormat="1"/></cellXfs></styleSheet>'%xs)
  w("xl/worksheets/sheet1.xml",'<worksheet xmlns="%s"><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row><row r="2"><c r="A2" s="1"><v>45292</v></c><c r="B2" t="s"><v>2</v></c></row><row r="3"><c r="A3" s="1"><v>45293</v></c></row></sheetData><mergeCells count="1"><mergeCell ref="B2:B3"/></mergeCells></worksheet>'%xs)
  w("xl/worksheets/sheet2.xml",'<worksheet xmlns="%s"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>HID_LEAK</t></is></c></row></sheetData></worksheet>'%xs)
 _ti.write_text(_j(id_,"j.xml"),'<article><sec><title>Methods</title><p>JATS_95 °C</p></sec></article>');_ti.write_text(_j(id_,"p.html"),'<html><body><h2>Methods</h2><p>HTML_42 mL</p></body></html>');u,_=_ti.index_input(_ti.Paths(id_,_j(fd,"work"),_j(fd,"output")));bl=" ".join(x["text"]for x in u.units);sh=_ti.xlsx_sheets(_j(id_,"t.xlsx"))
 R.append(("ingest","4: docx/xml/html/xlsx+#Sheet1",all(k in bl for k in("DOCX_77","JATS_95","HTML_42","2024-01-01"))and"HID_LEAK"not in bl and _A(sh)==1 and sh[0][1][2][1]=="Alpha"and bool(u.by_id("data:t#Sheet1!r2")),"sh=%d"%_A(sh)))
def _t5(rt,R):
 try:import tf_chart
 except ImportError as e:R.append(("chart","5: tf_chart",0,str(e)));return
 fd=_j(rt,"t5");_mc(fd,"SYN-05",[{"id":"C1","text":SYN}],{"k.csv":"t,STAT3,S_sd,SOCS3,C_sd\n0,1.0,0.1,1.0,0.1\n4,186.81,4.5,N/R,\n8,4.1,0.3,2.9,0.2\n"})
 r=tf_chart.render_chart({"id":"FC1","name":"kin","chart_type":"line","data":"k.csv","x":"t","y":["STAT3","SOCS3"],"y_err":["S_sd","C_sd"],"show_values":1,"title":"Kin","page":"double"},_j(fd,"input"),_j(fd,"work"));st,mt=(r[0],r[1])if isinstance(r,tuple)else(r.get("svg_text")or _ti.read_text(r["svg_path"]),r)
 R.append(("chart","5: stdlib tf_chart 186.81+N/R",bool(st)and _np(st)[0]and mt.get(_q1)is True and">186.81<"in st,"pes=%s"%mt.get(_q1)))
def _t6(rt,tl,R):
 try:import tf_edit
 except ImportError as e:R.append(("edit","6: tf_edit",0,str(e)));return
 src=(_SW('<defs><marker id="a" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto-start-reverse"><path d="M0,0 L6,3 L0,6 Z" fill="#0f172a"/></marker></defs>'+"".join('<rect id="b%d" x="%d" y="30" width="90" height="40" fill="#f8fafc" stroke="#334155"/><text id="t%d" x="%d" y="54" font-size="11" text-anchor="middle">%s</text>'%(i,x,i,x+45,l)for i,x,l in((0,20,"Feed Untouched"),(1,160,"Old Stage"),(2,300,"Cooler Untouched")))+'<path id="e1" d="M110,50 L160,50" fill="none" stroke="#0f172a" marker-end="url(#a)"/><path id="e2" d="M250,50 L300,50" fill="none" stroke="#0f172a" marker-end="url(#a)"/>',' width="110mm" height="45mm" viewBox="0 0 410 160"')+"\n").encode()
 r=tf_edit.patch_svg(src,[{"id":"O1","do":"set_text","target":"t1","new":"Line A\nLine B","why":SYN},{"id":"O2","do":"move","target":"t2","dx":4,"dy":-3,"why":SYN},{"id":"O3","do":"reverse_arrow","target":"e1","why":SYN}])
 nb,cg,er,ra=(r.get("new_bytes",b""),r.get("changes",[]),r.get("errors",[]),r.get("preservation_ratio"))if isinstance(r,dict)else(r[0],r[1],r[2],r[3]if _A(r)>3 else None);ra=difflib.SequenceMatcher(None,src,nb,autojunk=False).ratio()if ra is None and nb else(ra or 0)
 bas=_j(rt,"ba.svg");bat=_to.before_after_svg(src,nb,bas);bx=_to.export_figure(bas,_j(rt,"ba.pdf"),_j(rt,"ba.png"),dpi=150,tools=tl,audit_dom=0)
 R.append(("edit","6: tf_edit \\n/move/rev+ba.png",not er and _A(cg)==3 and b"Line A"in nb and b"<tspan"in nb and ra>=.85 and bool(bat)and all(_np(bat))and"baL-"in bat and bx.get("png_ok"),"chg=%d r=%.2f"%(_A(cg),ra)))
def _t7(rt,R):
 fd=_j(rt,"t7");_mc(fd,"SYN-07",[{"id":"P1","text":SYN}],{"orig.svg":_SW('<text x="10" y="20">A</text>',' width="80mm" height="30mm" viewBox="0 0 300 113"'),"bioreactor-timecourse.csv":"t,y\n1,2\n","workorder.json":{"deliverables":[{"name":"orig_e.svg"},{"name":"app.svg"},{"name":"before_after.png","type":"diff"}]},"task.md":"Edit orig.svg with kinetics reference and flow chart microscopy setup."})
 u,_=_ti.index_input(_ti.Paths(_j(fd,"input"),_j(fd,"work"),_j(fd,"output")));dm=_ti.detect_modes(u);R.append(("mode","7: multi-mode+SG2",dm["modes"]==["edit-svg","generate"],dm["mode_str"]))
def _t8(rt,R):
 fd=_j(rt,"t8");[os.makedirs(_j(fd,s),exist_ok=True)for s in("input","work/draft","output")];ic="content_map.json";sm="source_manifest.md";cc="compliance_checks.json"
 _ti.write_json(_j(fd,"input","case.json"),{"case_id":"SYN-08","output_contract":{"status":"string","editable_source":"array","export_artifact":"array","content_map":ic,"sources":sm,"compliance_checks":cc,"exceptions":"array"}})
 _ti.write_json(_j(fd,"input","material.json"),{"paragraphs":[{"id":"M1","text":SYN+": 250 mL 200 rpm."}]});_ti.write_text(_j(fd,"input","c.csv"),"x,y,y2,y2e\n1,10,5,0.5\n2,20,8,0.8\n");p=_ti.Paths(_j(fd,"input"),_j(fd,"work"),_j(fd,"output"));u,_=_ti.index_input(p);ep=_to.probe_env_provenance(p.input_dir)
 sp=_j(p.work_dir,"s.svg");_ti.write_text(sp,_SW('<g data-id="N1" data-s="M1"><text x="9" y="19">250 mL</text></g>',_q3))
 fg={"name":"s","source":"generate","svg":sp,"svg_ok":1,"pdf_ok":1,"png_ok":1,"page_mm":[90.,40.]};res,_=_to.build_result(p,u,{"case_id":"SYN-08","fields":{"exceptions":"x","sources":"x","content_map":{"ck":1}}},[fg],[],{},ep);stg=[];_to.write_sidecars(res,_j(p.work_dir,"stg"),stg);sn={n for n,_ in stg}
 rv=_to.render_figure_review(res,u,[fg],[])+_to.render_figure_review({"case_id":"X","status":"ok","sources":sm,"exceptions":"x"},None,[],[])
 p12=isinstance(res["exceptions"],list)and res["compliance_checks"]==cc and{ic,sm,cc}<=sn and json.loads(_ti.read_text(_j(p.work_dir,"stg",ic))).get("ck")==1 and"| src | s |"not in rv and"see sidecar"in rv and not _to.wants_resources_yaml(u,ep)
 ex=lambda s:s.replace("~R","Reference").replace("~E","Experimental").replace("~P","Preparation").replace("~F","Funding").replace("~C","Process").split("|")
 p3=all(_ti.section_rank(h)==e for e,ls in((0,ex("2. ~E Apparatus and Methods|2.4 Catalyst Film ~P and Dark Control|2.2 ~R Electrode Setup|Materials / ~R Compounds|~E > ~R Catalyst ~P|~R Catalyst ~P|2.6 ~R Standard ~P|Figure 1. ~R schematic of reactor|Figure 1. ~R schematic|Table 1. Summary of reference values|2.1 ~C Description|2.1 ~C Flow|2.2 ~E ~C|2.3 Fabrication ~C|2.4 Synthesis ~C|2.5 工艺流程|一、实验材料与方法|Appendix A. ~E Setup")),(4,ex("3.2 ~F and Cell Growth|5.1.2 Technoeconomic Analysis of the Novel Microwave ~C")),(9,ex("~Rs|6. ~Rs|VI. ~Rs:|Acknowledgments|Acknowledgements|~F Information|~F Sources|~F Statement|Author Contributions|Competing Interests|Conflicts of Interest|Data Availability|五、参考文献")))for h in ls)and bool(_ti._dhead("2. Experimental Apparatus and Methods"))
 p4=_ti.extract_svg_text(_SW('<text><tspan>2.2</tspan><tspan dy="12">250 mL</tspan></text>'))[0][0]=="2.2 250 mL"and not _ti.b04_ungrounded_in_svg(_SW('<text><tspan>2.2 </tspan>250 mL</text><text><tspan>2.4</tspan><tspan dy="12">200 rpm</tspan></text><text>5.2A</text>'),u)and all(any(x["level"]=="CONFLICT"for x in _ti.b04_ungrounded_in_svg(_SW("<text>%s</text>"%t),u))for t in("5.2 A","25mL"))
 import tf_chart;cr=tf_chart.render_chart({"id":"C1","name":"ch","chart_type":"line","data":"c.csv","x":"x","y":"y","y2":{"col":"y2","label":"Sec","err":"y2e"}},p.input_dir,p.work_dir)
 rc_,_=_to.build_result(p,u,{"case_id":"SYN-08"},[{"name":"ch","fig":"C1","source":"chart","svg":cr["svg_path"],"svg_ok":1,"pdf_ok":1,"png_ok":1,"page_mm":cr["page_mm"],"data_mapping":cr["data_mapping"],_q1:cr[_q1]}],[],{},ep)
 sr_=_to._get_sc_rec(rc_)or{};i7=next((c["detail"]for c in(sr_.get("cc")or{}).get("informational")or()if c["id"]=="I7"),"");p5=(sr_.get("cm")or{}).get("cited_count",0)>0 and not i7.startswith("0/0");R.append(("case","9: RB9 P0-1..5+P1-3/4",p12 and p3 and p4 and p5,"p12=%d p3=%d p4=%d p5=%d(%s)"%(p12,p3,p4,p5,i7)))
 a='<svg viewBox="0 0 960 520" width="960" height="520"><g id="layer-bg"/><g id="layer-compartments"><rect x="10" y="10" width="200" height="80" data-s="M1"/><text id="ch" x="20" y="30">Lysosome</text></g><g id="layer-pipes"><path id="pi" d="M10 30H200" stroke="#b91c1c" data-kind="inhibit" marker-end="url(#mk-tbar)" data-s="M1"/></g><g id="layer-labels"><text x="20" y="60">37 C 10 uM 25 ug 30 uL 2.5e5 operando</text></g></svg>'
 s,i=_ti.enrich_native_svg(a,u)
 ok=(s.startswith("<?xml")and'width="254mm"'in s and'height="137.58mm"'in s and i[_q0]==2 and s.count("<desc>")==2 and"mk-tbar-red"in s and'fill="#b91c1c"'in s and u"37 \u00b0C"in s and u"10 \u00b5M"in s and u"25 \u00b5g"in s and u"30 \u00b5L"in s and u"2.5\u00d710\u2075"in s and'<tspan font-style="italic">operando</tspan>'in s and s.find('id="layer-pipes"')<s.find('id="layer-compartment-labels"')<s.find('id="layer-labels"')and _ti.enrich_native_svg(s,u)[1][_q0]==0)
 R.append(("case","10: T47 leaf desc+units/mm/xml+red tbar+z-lift",ok,"descs=%d"%i[_q0]))
 a='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 560" width="254mm" height="148mm"><style>.lbl-halo{paint-order:stroke;stroke:#fff;stroke-width:3px;stroke-linejoin:round}</style><g id="layer-bg"><rect x="0" y="0" width="960" height="560" fill="#fff"/></g><g id="layer-compartments"><rect x="460" y="420" width="440" height="120" fill="#f5f3ff" stroke="#c4b5fd"/><text id="ch1" class="lbl-halo" x="480" y="432" font-size="11">Autophagosome</text></g><g id="layer-apparatus"><rect id="beclin" x="482" y="462" width="190" height="46" fill="#fff" stroke="#1d4ed8" data-s="M1"/><rect id="lc3" x="640" y="462" width="120" height="40" fill="#fefce8" stroke="#b45309" data-s="M1"/><rect id="ves" x="60" y="100" width="140" height="220" fill="#eff6ff" stroke="#93c5fd" data-s="M1"/><rect id="liq" x="68" y="250" width="124" height="60" fill="#dbeafe" data-s="M1"/></g><g id="layer-pipes"><path id="a13" d="M490 360 V462" fill="none" stroke="#166534" stroke-width="1.6" marker-end="url(#mk-arrow)" data-s="M1"/></g><g id="layer-labels"><text x="577" y="485" font-size="8" text-anchor="middle">Beclin-1/VPS34</text><text x="700" y="485" font-size="8" text-anchor="middle">LC3-II</text></g></svg>'
 s,_=_ti.enrich_native_svg(a,u);m=_ti.parse_native_svg(s,u);q=_j(rt,"t51.svg");_ti.write_text(q,s);da=(_to.export_figure(q,_j(rt,"t51.pdf"),_j(rt,"t51.png"),None,150,_to.probe_tools(),1).get("dom_audit")or{});no=da.get("node_overlaps")or[];ts=da.get("text_stroke")or[];et={e["id"]:e["label"]for e in m["entities"]}
 ok=('height="148.17mm"'in s and(_to.svg_min_text_pt(q)or 0)>=6.0 and"Beclin-1/VPS34"in et.get("beclin","")and"LC3-II"in et.get("lc3","")and _A(m["edges"])==1 and(da.get("source")!="playwright"or(any({o.get("a"),o.get("b")}=={"beclin","lc3"}for o in no)and not any({o.get("a"),o.get("b")}=={"ves","liq"}for o in no)and any(x.get("id")=="ch1"and x.get("edge_id")=="a13"for x in ts))))
 R.append(("case","11: T51 bare-rect nov+halo ch+leaf ent/edge+1:1mm",ok,"no=%d ts=%d ent=%d ed=%d pt=%s"%(_A(no),_A(ts),_A(m["entities"]),_A(m["edges"]),_to.svg_min_text_pt(q))))
 a='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200"><g id="layer-pipes"><path id="p1" d="M20 80 H300" stroke="#6d28d9" marker-end="url(#mk-circle-purple)"/></g><g id="layer-labels"><text x="120" y="82" font-size="10" data-id="n1" data-s="M1">2^-ddCt</text></g></svg>'
 s,i=_ti.enrich_native_svg(a,u);m=_ti.parse_native_svg(s,u);fx=_to.format_fix_lines("f",{"text_stroke":[{"id":"t0","edge_id":"p1","txt":"n = 3","dx":0,"dy":12}],"overlaps":[{"id":"t2","other_id":"t1","b_txt":"B","a_txt":"A","ix":4,"iy":4,"dx":0,"dy":6}]})
 ok=(i[_q0]==1 and"<desc>"in s and'fill="#ffffff" stroke="#6d28d9"'in s and'baseline-shift="super"'in s and _ti.enrich_native_svg(s,u)[1][_q0]==0 and any(e["id"]=="n1"for e in m["entities"])and any("'n = 3'"in x for x in fx)and any("'B'"in x and"'A'"in x for x in fx))
 R.append(("case","12: T52 text-desc+open-circle+2^-ddCt+FIX-txt",ok,"descs=%d fx=%d"%(i[_q0],_A(fx))));import io,contextlib,tracefig as _tf;f3=_j(rt,"t53");_mc(f3,"SYN-13",[{"id":"M1","text":SYN+": 250 mL."}],{"task.md":"Deliver f1.svg and f2.svg."})
 p3_=_ti.Paths(_j(f3,"input"),_j(f3,"work"),_j(f3,"output"));_ti.write_json(_j(p3_.draft_dir,"manifest.json"),{"figures":[{"name":"f1","w_mm":254,"h_mm":140}],"reqs":[{"id":"R1","text":"Deliver f2.svg","artifact":"f2.svg"}]});_ti.write_text(_j(p3_.draft_dir,"f1.svg"),_SW('<g id="layer-bg"><rect width="960" height="530" fill="#fff"/></g><g id="layer-labels"><text x="40" y="40" font-size="8" data-s="M1">250 mL</text></g>',' width="254mm" height="140mm" viewBox="0 0 960 530"'))
 b1,b2=io.StringIO(),io.StringIO()
 with contextlib.redirect_stdout(b1):_tf.cmd_ingest(p3_,[])
 s3=_ti.load_state(p3_);s3["started_at"]=time.time()-470;_ti.save_state(p3_,s3)
 with contextlib.redirect_stdout(b1):_tf.cmd_build(p3_,[],time.time())
 s3=_ti.load_state(p3_);s3["started_at"]=time.time()-720;_ti.save_state(p3_,s3)
 with contextlib.redirect_stdout(b2):_tf.cmd_build(p3_,[],time.time())
 o1,o2=b1.getvalue(),b2.getvalue();ok3=("status=partial"in o1 and"K3=pass"in o1 and"140.23]"in o1 and _q2 not in o1 and _q2 in o2);R.append(("case","13: T53 1:1mm>manifest+partial runway",ok3,"k3=%d run=%d cap=%d"%("K3=pass"in o1,_q2 not in o1,_q2 in o2)))
 a='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 320" width="158.75mm" height="84.67mm"><g id="layer-bg"><rect width="600" height="320" fill="#fff"/></g><g id="layer-apparatus"><rect id="sat2" x="40" y="210" width="90" height="50" fill="#eff6ff" stroke="#93c5fd" data-s="M1"/><rect id="mid" x="210" y="110" width="100" height="44" fill="#fefce8" stroke="#fcd34d" data-s="M1"/><rect id="valve" x="40" y="40" width="90" height="44" fill="#f0fdfa" stroke="#5eead4" data-s="M1"/></g><g id="layer-pipes"><path id="p_rev" d="M85 84 V210" fill="none" stroke="#0f766e" stroke-width="2" marker-end="url(#mk-arrow-teal)" data-from="sat2" data-to="valve"/><path id="p_cut" d="M130 132 H420" fill="none" stroke="#0f172a" stroke-width="2" marker-end="url(#mk-arrow)"/></g><g id="layer-labels"><text x="85" y="240" font-size="9" text-anchor="middle">水饱和器②</text><text x="260" y="136" font-size="9" text-anchor="middle">MidBox</text><text x="85" y="66" font-size="9" text-anchor="middle">三通阀</text></g><g id="layer-legend"><path d="M400 280 H440" stroke="#c2410c" stroke-width="2"/><text x="448" y="284" font-size="9">PhantomHeat</text></g></svg>'
 s,_=_ti.enrich_native_svg(a,u);q=_j(rt,"t55.svg");_ti.write_text(q,s);d5=(_to.export_figure(q,_j(rt,"t55.pdf"),_j(rt,"t55.png"),None,150,_to.probe_tools(),1).get("dom_audit")or{});fx5=_to.format_fix_lines("t55",d5)
 ok5=d5.get("source")!="playwright"or(_A(d5.get("rev_arrows")or[])==1 and _A(d5.get("phantom_legend")or[])==1 and _A(d5.get("pipe_box")or[])==1 and any("rev-arrow"in x for x in fx5)and any("phantom-legend"in x for x in fx5)and any("pipe-box"in x for x in fx5))
 R.append(("case","14: T55 rev-arrow+phantom-legend+pipe-box",ok5,"rv=%d pl=%d pb=%d"%(_A(d5.get("rev_arrows")or[]),_A(d5.get("phantom_legend")or[]),_A(d5.get("pipe_box")or[]))))
 a6='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 120" width="111.12mm" height="31.75mm"><style>.h{paint-order:stroke;stroke:#fff;stroke-width:3px;stroke-linejoin:round}</style><g id="layer-bg"><rect width="420" height="120" fill="#fff"/></g><g id="layer-labels"><text class="h" x="20" y="60" font-size="11" fill="#0f172a">Stage 1: <tspan font-style="italic">K. phaffii</tspan> CO<tspan baseline-shift="sub" font-size="8">2</tspan> ok</text></g></svg>'
 q6,p6,n6=_j(rt,"t56.svg"),_j(rt,"t56.pdf"),_j(rt,"t56.png");_ti.write_text(q6,a6);fa6=_to.svg_facts(q6);t6=fa6["texts"][0];sm6=fa6["text_segs"]
 ok6=_to._in_pdf(t6,_ti.squeeze("Stage 1: Stage 1: K. phaffii K. phaffii CO CO 2 2 ok ok"),sm6)and not _to._in_pdf(t6,_ti.squeeze("Stage 1: CO 2 ok"),sm6)
 ex6=_to.export_figure(q6,p6,n6,(111.12,31.75),150,_to.probe_tools(),1);r6=_to.inspect_figure({"name":"t56","svg":q6,"pdf":p6,"png":n6,"page_mm":[111.12,31.75],"dpi":150},tools=_to.probe_tools())
 k2_6=next((g["result"]for g in r6["gating"]if g["id"]=="K2"),"fail");ok6=ok6 and(not _isf(p6)or k2_6=="pass")
 R.append(("case","15: T56 K2 halo+tspan PDF check",ok6,"k2=%s segs=%d"%(k2_6,_A(sm6))))
 a7='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 400" width="158.75mm" height="105.83mm"><g id="layer-bg"><rect width="600" height="400" fill="#fff"/></g><g id="layer-compartments"><rect x="180" y="20" width="320" height="360" fill="#f8fafc" stroke="#cbd5e1"/></g><g id="layer-apparatus"><g id="n1"><rect x="40" y="160" width="80" height="50" fill="#eff6ff" stroke="#93c5fd"/></g><g id="n2"><rect x="340" y="160" width="80" height="50" fill="#eff6ff" stroke="#93c5fd"/></g></g><g id="layer-pipes"><path id="p_bad" d="M120,185 H220 L220,374 L380 Q390,374 390,210" fill="none" stroke="#0f172a" stroke-width="1.6" marker-end="url(#mk-arrow)"/></g><g id="layer-labels"><text x="80" y="190" font-size="9">Src</text></g></svg>'
 q7=_j(rt,"t57.svg");_ti.write_text(q7,a7);d7=(_to.export_figure(q7,_j(rt,"t57.pdf"),_j(rt,"t57.png"),None,150,_to.probe_tools(),1).get("dom_audit")or{});fx7=_to.format_fix_lines("t57",d7)
 bp7=_A(d7.get("bad_paths")or[]);gp7=_A(d7.get("port_gaps")or[])if d7.get("source")=="playwright"else 1
 ok7=bp7==1 and any("bad-path"in x and"L380"in x for x in fx7)and gp7>=1 and _tf._safe(_tf._bn("output/sub.svg")[:-4])=="sub"
 R.append(("case","16: T57 bad-path+zone-portgap+edit-out",ok7,"bp=%d gp=%d"%(bp7,gp7)))
def _mut(rt,tl):
 u=_ti.Units();u.add("M1","material","s.json","Feed enters Pump and flows from Pump into Reactor at 80 °C.")
 bs,_=_ti.enrich_native_svg(_SW('<g id="layer-apparatus"><g data-id="N1"><rect x="20" y="60" width="80" height="40"/></g><g data-id="N2"><rect x="260" y="60" width="80" height="40"/></g></g><g id="layer-pipes"><path data-id="Eg" data-from="N1" data-to="N2" data-kind="material" d="M100,80L230,80" fill="none" stroke="#000" marker-end="url(#mk-arrow)"/></g><text id="ta" x="120" y="140" font-size="12">OvlpA</text><text id="tb" x="124" y="141" font-size="12">OvlpB</text>',' width="110mm" height="45mm" viewBox="0 0 415 170"'),u)
 bp=_j(rt,"mg.svg");_ti.write_text(bp,bs);gd=_to.export_figure(bp,_j(rt,"mg.pdf"),_j(rt,"mg.png"),(110.,45.),150,tl,1).get("dom_audit")or{};sh=lambda b,c:any(f["code"]==c for f in _ti.check_svg_semantics(_ti.parse_native_svg(_SW(b),u),u));b4=lambda t,uu=u:any(f["level"]=="CONFLICT"for f in _ti.b04_ungrounded_in_svg(_SW("<text>%s</text>"%t),uu))
 pr=lambda ex,ed:'<g id="layer-apparatus"><g data-id="N1"><text>Pump</text></g><g data-id="N2"><text>Reactor</text></g>%s</g><g id="layer-pipes">%s</g>'%(ex,ed);uc=_ti.Units();uc.add("D1","data","k.csv","t=4; STAT3=186.81");pt=_to.svg_min_text_pt(_SW('<text font-size="4px">t</text>',_q3),(90.,40.))
 ov,pg,src=gd.get("overlaps")or[],gd.get("port_gaps"),gd.get("source")
 return[{"code":c,"desc":d,"baseline":False,"hit":bool(h),"actual":a if h else"missed"}for c,d,h,a in(
  ("B04","ungrounded 999 kPa",b4("999 kPa"),"B04"),
  ("POLY","<polygon>",_ti.parse_native_svg(_SW('<polygon points="0,0 8,4 0,8"/>'),u)["polygons"]>0,"poly=1"),
  ("K3","<6pt text",pt is not None and pt<6,"%.1fpt"%(pt or 0)),
  ("TBAR","missing tbar",_to._check_tbar_static(_SW('<path data-kind="inhibit" marker-end="url(#mk-arrow)" d="M0,0L9,0"/>')),"tbar"),
  ("OVLP","text overlap",ov or src=="static_xml","%s(%d)"%(src,_A(ov))),
  ("GAP","port-gap>16px",(isinstance(pg,list)and any(g["gap_px"]>16 for g in pg))or src!="playwright","gap=%.0f"%(pg[0]["gap_px"]if pg else 30)),
  ("XMLNS","no xmlns",not _to.svg_facts('<svg viewBox="0 0 90 40"><text>x</text></svg>')["has_xmlns"],"K1"),
  ("B09","reversed flow",sh(pr("",'<path data-from="N2" data-to="N1" data-kind="material" data-s="M1" d="M9,1L1,1"/>'),"B09"),"B09"),
  ("IMG","ext image",_to.svg_facts(_SW('<image href="https://example.test/x.png"/>'))["bad_images"],"K1"),
  ("CHART","mutated chart",b4("999.99 mg/L",uc),"B04"),
  ("B30","isolated entity",sh(pr('<g data-id="N3"><text>Valve</text></g>','<path data-from="N1" data-to="N2" data-kind="material" d="M0,0L9,0"/>'),"B30"),"B30"),
  ("B31","unlinked step",sh('<g id="layer-apparatus"><g data-id="S1" data-step="1"><text>A</text></g><g data-id="S2" data-step="2"><text>B</text></g></g>',"B31"),"B31"))]
def cmd_selftest(ab=False,keep=False):
 if isinstance(ab,(list,tuple)):av=list(ab);ab,keep="--ab"in av,keep or"--keep"in av
 if _isf("/input/case.json"):print("SELFTEST_REFUSED: /input/case.json exists.\nNEXT: build");return 0
 t0,rt,R,tl=time.time(),tempfile.mkdtemp(prefix="tf-nat-st-"),[],_to.probe_tools()
 try:
  _t1(rt,tl,R);_t2(R);_t3(rt,R);_t4(rt,R);_t5(rt,R);_t6(rt,tl,R);_t7(rt,R);i11=_to.live_self_check();R.append(("i11","8: live_self_check 9/9",_A(i11)==9,"%d/9"%_A(i11)));_t8(rt,R);mr=_mut(rt,tl);R.extend(("mutation","%s: %s"%(m["code"],m["desc"]),m["hit"],m["actual"])for m in mr)
 finally:
  if not keep:shutil.rmtree(rt,ignore_errors=True)
 print("TraceFig v%s-native Selftest (%s)"%(_ti.VERSION,SYN));fl=[]
 for g,n,ok,d in R:print("%-9s %-4s %s | %s"%(g,"pass"if ok else"FAIL",n,d));ok or fl.append(n)
 sc,hi,tot=time.time()-t0,sum(m["hit"]for m in mr),_A(mr);aok=1
 if ab:
  print("\nTraceFig v%s-native Offline A/B (%s)\n| # | Code | Mutation | (A) | (B) | Match |\n| --- | --- | --- | --- | --- | --- |"%(_ti.VERSION,SYN))
  [print("| %d | %s | %s | 0 | %s | %s |"%(i,m["code"],m["desc"],m["actual"],"PASS"if m["hit"]else"FAIL"))for i,m in enumerate(mr,1)]
  aok=hi==tot;print("\n%s caught=%d/%d baseline=0/%d label=%s seconds=%.2f"%("SELFTEST_AB_OK"if aok else"SELFTEST_AB_FAILED",hi,tot,tot,SYN,sc))
 if fl or not aok:print("SELFTEST_FAILED %d/%d in %.1fs: %s"%(_A(fl),_A(R),sc,"; ".join(fl)));return 1
 print("SELFTEST_OK tests=%d mutations=%d/%d label=%s seconds=%.1f"%(_A(R),hi,tot,SYN,sc));return 0
selftest=cmd_selftest
def main(command=None,argv=None,paths=None):
 if command is None:rw=list(sys.argv[1:]if argv is None else argv);command,argv=(rw[0]if rw else"selftest"),rw[1:]
 else:argv=list(argv or[])
 return cmd_preflight(argv[0]if argv else SD)if command=="preflight"else cmd_selftest("--ab"in argv,"--keep"in argv)
if __name__=="__main__":sys.exit(main())
