# -*- coding: utf-8 -*-
"""TraceFig v0.2.0 ingest, priority digest, native-SVG parse/enrich, B04 & semantics."""
import csv,datetime as _dt,hashlib,html as _ht,io,json,math,os,posixpath as _pp,re,subprocess,time,unicodedata as _ud,zipfile;import xml.etree.ElementTree as ET;from xml.sax.saxutils import escape as _xe;_R,_rs,_rm,_ru,_rf,_is,_op=re.compile,re.search,re.match,re.sub,re.findall,isinstance,os.path
_z0,_z1,_z2,_z3,_z4,_z5,_z6,_z7,_z8,_z9,_z10,_z11,_z12,_z13,_z14,_z15,_z16,_z17,_z18,_z19,_z20,_z21,_z22,_z23,_z24,_z25,_z26,_z27,_z28='bytes','label','table','title','supplied_rasters','hidden','missing_unit_ids','case_id','sources','<[^>]+>','required_fields','external_images','value','CONFLICT','supplied-raster','properties','supplied_svgs','panel','legend_items','supplied-svg','\\bid\\s*=\\s*(["\\\'])([^"\\\']+)\\1','optional','uncached','numFmtId','fields','texts','files','source','style'
_A,_B,_C,_D,_E,_F,_G,_H,_q0,_q1,_q2,_q3,_q4,_q5,_q6,_q7,_q8,_q9,_q10,_q11,_q12,_q13,_q14=dict,list,str,len,sorted,bool,set,int,'workorder','material','section_rank','deliverables','status_words','parent','entities','caption','required','optional_fields','section','<g\\b[^>]*\\bid\\s*=\\s*["\\\']layer-pipes["\\\'][^>]*>','status','header','candidate_entities'
_Z,_Y=enumerate,float
VERSION,MIN_TEXT_PT,SYMBOL_PORTS,SYMBOL_WORDS="0.2.0",6.0,{},();EVIDENCE_KINDS=(_q1,"text","pdf","data","art",_q0);EDGE_KINDS=tuple("material energy signal sequence dependency recycle waste activate inhibit catalyze bind".split())
_EA={k:v for v,w in(("inhibit","inhibits inhibition repress represses block blocks suppress suppresses"),("activate","activates activation promote promotes induce induces upregulate"),("catalyze","catalyzes catalysis"),("bind","binds binding interact interacts"))for k in w.split()};BIO_EDGE_KINDS=_G("activate inhibit catalyze bind".split())
BIO_FIG_KINDS=_G("mechanism pathway biology bio signaling signalling".split());IMAGE_EXT=(".png",".jpg",".jpeg",".gif",".webp",".tif",".tiff",".bmp");_UNSUP=_G(".doc .ppt .xls .xlsb .odt .ods .odp .rtf .eps .ai .cdr .psd .vsd .vsdx .cdx .opj .mat .h5 .parquet .zip .tar .gz .7z .rar".split())
EXCEPTION_CLASSES=tuple("missing_material missing_parameter missing_data ambiguous_description conflicting_information undecidable needs_confirmation font_missing export_failure canvas_overflow tool_unavailable input_unreadable run_failure".split())
UNCERTAINTY_ORDER={k:i for i,k in _Z("missing_material missing_parameter missing_data conflicting_information ambiguous_description undecidable needs_confirmation".split())}
ISSUE_TYPES={k:v for v,w in(("missing_parameter","missing missing_param missing_parameter uncontrolled not_reported"),("missing_material","missing_material"),("missing_data","missing_data"),("ambiguous_description","ambiguous ambiguous_description"),("conflicting_information","conflict conflicting_information interface_conflict"),("undecidable","undecidable"),("font_missing","font_missing"),("canvas_overflow","canvas_overflow"))for k in w.split()}
REQ_STATUS={k:v for v,w in(("met","met done complete completed"),("partly","partly partial"),("not_applicable","not_applicable n/a na"),("blocked","blocked"))for k in w.split()};_MXML,_SC=30<<20,(_C,_H,_Y,_F);_s=lambda v:_C(v or"").strip();_lo=lambda v:_s(v).lower();_lt=lambda e:e.tag.split("}")[-1]if _is(e.tag,_C)else""
_ws=lambda s:_ru(r"\s+"," ",_C(s or"")).strip();_ek=lambda v:_EA.get(_lo(v),_lo(v))if v not in(None,"")else"sequence";_ok=lambda v:_is(v,_SC)and not _is(v,_F)and _F(_s(v))
_uk=lambda k:_ru(r"#s(?=\d+$)",".s",_lo(k))
as_list=lambda v:[]if v is None else([x for x in v if x is not None]if _is(v,(_B,tuple))else[v]);_uids=_split_uids=lambda r:[t for t in re.split(r"[,;\s]+",_s(r))if t]
class Paths(object):
 def __init__(s,input_dir=None,work_dir=None,out_dir=None):
  j,g=_op.join,os.environ.get;s.input_dir=s.input=_C(g("TRACEFIG_INPUT")or"/input"if input_dir is None else input_dir);s.work_dir=s.work=_C(g("TRACEFIG_WORK")or"/app/work/tracefig"if work_dir is None else work_dir);s.out_dir=s.out=_C(g("TRACEFIG_OUT")or"/app/output"if out_dir is None else out_dir)
  s.skill_dir=s.skill=_op.dirname(_op.dirname(_op.abspath(__file__)));s.draft_dir=s.draw=j(s.work_dir,"draft");s.logs_dir=s.logs=j(s.work_dir,"logs");s.stage_dir=s.stage=j(s.work_dir,"stage");s.cache_dir=j(s.work_dir,"cache")
  s.units_json,s.units_txt,s.state_json,s.manifest_json,s.digest_txt=[j(s.work_dir,f)for f in("units.json","units.txt","state.json","manifest.json","source_digest.txt")];s.state=s.state_json;s.versions_dir,s.result_json,s.review_md,s.resources_yaml=[j(s.out_dir,f)for f in("versions","result.json","figure_review.md","resources.yaml")]
 def ensure(s):[os.makedirs(d,exist_ok=True)for d in(s.work_dir,s.draft_dir,s.out_dir,s.versions_dir,s.cache_dir,s.logs_dir)]
def read_text(p):
 r=open(_C(p),"rb").read()
 if r[:2]in(b"\xff\xfe",b"\xfe\xff"):return r.decode("utf-16","replace")
 for e in("utf-8-sig","gb18030"):
  try:return r.decode(e)
  except UnicodeError:pass
 return r.decode("latin-1","replace")
def write_text(p,tx):
 p=_C(p);d=_op.dirname(p)
 if d:os.makedirs(d,exist_ok=True)
 t="%s.t%d"%(p,os.getpid())
 with open(t,"w",encoding="utf-8",newline="\n")as f:f.write(_C(tx).replace("\r\n","\n").replace("\r","\n"))
 os.replace(t,p)
def load_json(p,default=None):
 try:return json.loads(read_text(p))
 except(OSError,ValueError,TypeError):return default
write_json=lambda p,o,compact=False:write_text(p,json.dumps(o,ensure_ascii=False,**({"separators":(",",":")}if compact else{"indent":1}))+"\n")
def sha256(x):
 h=hashlib.sha256()
 if _is(x,(bytes,bytearray,memoryview)):h.update(bytes(x));return h.hexdigest()
 with open(_C(x),"rb")as f:
  for c in iter(lambda:f.read(1<<20),b""):h.update(c)
 return h.hexdigest()
load_state=lambda p:load_json(p.state_json,{})or{};save_state=lambda p,s:write_json(p.state_json,s);elapsed=lambda s:_H(max(0.,time.time()-_Y(s["started_at"])))if _is(s,_A)and s.get("started_at")else 0
def parse_dpi(v,default=300):
 if v in(None,"")or _is(v,_F):return _H(default)
 try:return max(72,min(1200,_H(round(v if _is(v,(_H,_Y))else _Y(_rs(r"\d+(?:\.\d+)?",_C(v))[0])))))
 except(TypeError,ValueError):return _H(default)
_TR=_C.maketrans("‐‑‒–—―−﹘﹣－‘’´“”","----------'''\"\"")
_SUPC="⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺";SUP,SUB=_C.maketrans(_SUPC,"0123456789-+"),_C.maketrans("₀₁₂₃₄₅₆₇₈₉₋₊","0123456789-+");_SCIG=_R(r"(\d+(?:\.\d+)?)\s*[x×*]\s*10(?:\s*\^\s*([-+]?\d{1,3})|([%s]+))"%_SUPC,re.I);_GM=_A(zip("alpha beta gamma delta epsilon zeta theta kappa lambda sigma omega".split(),"αβγδεζθκλσω"));_GRE=_R(r"(%s)(?![a-z]{2})"%"|".join(_GM))
_STOP=_G("the a an of and or in on at to for with by from into via per is are was were be as that this these its using used system unit device apparatus step stage".split());has_cjk=lambda s:_F(_rs(r"[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af]",_C(s or"")))
def short(s,n=120):
 t=_ws(s)
 if _D(t)<=n:return t
 if n<=3:return t[:max(0,n)]
 h=t[:n-3];sp=h.rfind(" ");return(h[:sp]if sp>=_H(n*.55)else h).rstrip(" ,;:-")+"..."
def normalize_sci(tx):
 s=_C(tx or"").replace("µ","μ").replace("Ω","Ω").replace("\u00ad","").replace("\u200b","");s=_SCIG.sub(lambda m:"%s x 10^%s"%(m[1],m[2]if m[2]is not None else m[3].translate(SUP)),s);s=_ru(r"(?<!\d)10([%s]+)"%_SUPC,lambda m:"10^"+m[1].translate(SUP),s)
 s=_ru(r"(?<=\d)(\s*[x×*]\s*10)([-−–+])(\d{1,3})(?![\d.])",lambda m:m[1]+"^"+("-"if m[2]in"-−–"else"+")+m[3],s,flags=re.I);s=_ru(r"(?<![A-Za-z0-9.\-])10[-−](\d{1,2})(?![\d.\-])(?=\s*(?:[A-Za-zμµ%°℃/,;)\]]|$))",r"10^-\1",s)
 return _ru(r"(?<=[A-Za-zμµΩ])(?:([%s]+)|\^\s*([-+]?[1-9]))(?![A-Za-z0-9])"%_SUPC,lambda m:"^"+(m[1].translate(SUP)if m[1]else m[2]),s).replace("−","-").translate(SUB).translate(SUP)
_ngl=lambda t:_ru(r"(?<![a-z])mu(?![a-z])","μ",_GRE.sub(lambda m:_GM[m[1]],t))if t else t
def norm(s):
 t=_ru(r"(\w)-\s*\n\s*(\w)",r"\1\2",_ud.normalize("NFKC",_C(s or"")).translate(_TR).translate(SUP).translate(SUB).replace("\u00ad","").replace("\u200b","")).replace("µ","μ");return _ws(_ru(r"(?<![A-Za-z])(CO|SO|NO|CH|NH|PO|TiO|SiO|H|N|O|Cl)\s+([234])(?![0-9A-Za-z])",r"\1\2",t)).lower()
_gl=lambda t:_ngl(norm(t));squeeze=lambda s:_ru(r"[\s\-_.,;:()\[\]{}'\"/\\^]+","",_gl(s))
def _tm(tm,tn,pl=0):
 w=_gl(tm)
 if not w:return 0
 l=r"(?<![a-z])"if"a"<=w[0]<="z"else"";r=((r"(?:e?s)?"if pl and _D(w)>3 else"")+r"(?![a-z0-9α-ω])")if"a"<=w[-1]<="z"else"";return _F(_rs(l+re.escape(w)+r,tn))
def _kws(t):
 o=[]
 for w in _rf(r"p-[a-zα-ω][a-zα-ω\d]+|[a-zα-ω\d]+_[a-zα-ω\d]+|[a-zα-ω]{1,5}-(?:\d+[a-zα-ω]?|[α-ω][a-z0-9]{0,3})|[a-zα-ω][a-zα-ω\d]+",_gl(t)):
  if w.startswith("p-")and _D(w)>2:o.append(w)
  elif"-"in w:o.append(w.replace("-",""))
  elif"_"in w or _rm(r"^[a-zα-ω]\d",w):o.append(w)
  elif w not in _STOP and _D(w)>2:o.append(w if _rs(r"[\dα-ω]",w)else next((w[:-_D(f)]for f in("ation","ing","ies","es","ed","s")if _D(w)>_D(f)+3 and w.endswith(f)),w))
 return o
def _mentions(nms,tn):
 st=_ws(_gl(tn).replace("_"," "))
 if not st:return 0
 sw,sq=_G(_kws(st)),squeeze(st)
 for nm in _B(nms)+[_ru(r"[（(][^）)]*[）)]"," ",_C(n or""))for n in nms if"("in _C(n or"")or"（"in _C(n or"")]:
  nn=_ws(_gl(nm).replace("_"," "))
  if not nn:continue
  if has_cjk(nn):
   if nn in st or squeeze(nn)in sq or any(z in nn and any(_tm(e,st,1)for e in o)for z,o in _ZH_EQ.items()):return 1
  else:
   gp=not nn.startswith(("p-","phospho"))
   if any(not(gp and m.start()>=2 and st[m.start()-2:m.start()]=="p-"and(m.start()==2 or not st[m.start()-3].isalnum()))for m in re.finditer(r"(?<![a-z0-9α-ω])%s(?![a-z0-9α-ω])"%re.escape(nn),st)):return 1
   if not _rm(r"^[a-z]\s+\S+$",nn):
    ws=_kws(nn)
    if ws and not(_D(ws)==1 and _rs(r"[\dα-ω]",ws[0]))and sum(w in sw or(_D(w)>4 and not w.startswith("p-")and not _rs(r"[\dα-ω]",w)and any(o.startswith(w[:5])for o in sw))for w in ws)>=(_D(ws)if _D(ws)<3 else _H(math.ceil(.6*_D(ws)))):return 1
 return 0
NUM_RE=_R(r"(?<![\w.])(?:[-+]?10\s*\^\s*[-+]?\d+|[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:[.,]\d+)?(?:\s*[x×*]\s*10\s*\^\s*[-+]?\d+|e[-+]?\d+)?)",re.I)
def to_float(tok):
 s,pw=norm(normalize_sci(tok)).replace(" ",""),0;m=_rm(r"^([-+]?)(?:(.*?)[x×*])?10\^([-+]?\d+)$",s)
 if m:
  pw=_H(m[3]);s=m[1]+(m[2]or"1")
  if abs(pw)>308:return None
 s=s.replace(",","")if _rm(r"^[-+]?\d{1,3}(,\d{3})+(\.\d+)?$",s)else(s.replace(",",".")if _rm(r"^[-+]?\d+,\d+$",s)else s)
 try:v=_Y(s)*(10.**pw);return v if math.isfinite(v)else None
 except(ValueError,OverflowError):return None
def numbers_in(tx):
 t=_ru(r"(?<=[\d\s])[x×*](?=\s*\d)"," x ",_ru(r"([\u3400-\u9fff])(?=\d)",r"\1 ",norm(normalize_sci(tx))));t=_ru(r"(?<![\d.])\d+(?:,\d+){2,}(?:\.\d+)?(?![\d.])",lambda m:m[0]if _rm(r"^\d{1,3}(?:,\d{3})+(?:\.\d+)?$",m[0])else m[0].replace(","," "),t);return _E({_Y("%.9g"%abs(v))for m in NUM_RE.finditer(t)for v in(to_float(m[0]),)if v is not None})
corpus_numbers=lambda u:u.corpus_numbers()if hasattr(u,"corpus_numbers")else{n for x in(getattr(u,"units",None)or u or())for n in numbers_in(x.get("text","")if _is(x,_A)else _C(x or""))};_CAP=_R(r"^(?:(?:supplementary|extended\s+data)\s+)?(?:fig(?:ure)?\.?|scheme|table)\s*s?\d+[a-z]?\s*[:.|\-–—]|^附?[图表]\s*s?\d+(?:[.\-]\d+)?\s*[:：.\-–—]",re.I)
_EHM=r"(?:general|experimental|materials?|catalytic|electrochemical|sample|catalyst|reactor|analytical|theoretical|numerical|statistical|computational|additional|further|detailed|other)\s+"
_EHN=r"(?:abstract|summary|synopsis|highlights?|overview|introduction|background|motivation|related\s+work|literature\s+review|methods?|methodology|materials?|reagents?|chemicals?|experimental(?:\s+(?:section|part|details?|work|design|set-?up|apparatus|methods?|procedures?|protocol|measurements?|results?))?|apparatus|set-?up|equipment|instrumentation|procedures?|protocols?|preparation|synthesis|fabrication|construction|cultivation|characterization(?:\s+techniques?)?|measurements?|test(?:ing|s)?|evaluation|assay|analysis|simulation|modell?ing|process\s+(?:flow|description)|results?|findings|observations|discussion|conclusions?|concluding\s+remarks|outlook|perspectives?|future\s+work|references|bibliography|(?:works?|literature)\s+cited|notes?\s+and\s+references|acknowledge?ments?|funding(?:\s+(?:information|statement|sources?))?|author\s+contributions?|competing\s+interests?|conflicts?\s+of\s+interest|declaration\s+of\s+(?:competing\s+)?interests?|(?:data|code)\s+availability|ethics\s+statement|associated\s+content|supporting\s+information|supplementary\s+(?:information|materials?|data|methods?|figures?|tables?)|figure\s+(?:captions?|legends?)|list\s+of\s+(?:figures|tables)|captions?|appendi(?:x|ces))"
_EHI=r"(?:%s)?%s"%(_EHM,_EHN);_ZHD=r"(?:摘要|引言|绪论|前言|背景|实验(?:部分|方法|材料|装置|系统|流程|步骤|结果|[与和]方法|(?:材料|设计)[与和及]方法)|材料[与和](?:方法|表征)|工艺流程|技术路线|制备(?:[与和]表征|过程|方法)?|(?:表征|测试|分析)(?:方法)?|装置[与和]方法|结果(?:[与和](?:讨论|分析))?|讨论|结论(?:[与和]展望)?|总结|(?:参考|引用)文献|致谢|鸣谢|基金资助|作者贡献|利益冲突|支持信息|补充材料|图表说明|附录\w*)"
_KHEAD=_R(r"^(?:%s(?:\s*(?:,?\s*(?:and|&)|/|,)\s*%s){0,2}|%s)$"%(_EHI,_EHI,_ZHD),re.I);MSEC=_R(r"method|experiment|procedure|prepar|fabricat|test|material|set-?up|apparatus|protocol|synthes|measur|assay|characteriz|reagent|reactor|process\s+(?:flow|description)|table|方法|实验|工艺|材料|装置|流程|测试|制备|测定|表征",re.I);CSEC=_R(r"caption|figure\s+legend|图注|表注",re.I)
RSEC=_R(r"\b(?:results?|findings|abstract|summary|title)\b|结果|摘要",re.I)
REFSEC=_R(r"^(?:(?:\d+(?:\.\d+)*\.?|[IVX]{1,4}\.|[IVX]{2,4}(?=\s+[A-Za-z])|[A-Z]\.|[一二三四五六七八九十]+[、.．\s]+|[（(][一二三四五六七八九十]+[）)]\s*)\s*)?(?:references|bibliography|(?:works?|literature)\s+cited|notes?\s+and\s+references|acknowledge?ments?|funding(?:\s+(?:information|sources?|statement))?|author\s+contributions?|competing\s+interests?|conflicts?\s+of\s+interest|declaration\s+of\s+(?:competing\s+)?interests?|(?:data|code)\s+availability|ethics\s+statement|(?:参考|引用)文献|致谢|鸣谢|基金资助|作者贡献|利益冲突)\s*[:：.]?\s*$",re.I)
_SRST=_R(r"^(?:appendi(?:x|ces)(?:\s+(?:[A-Z]\d*|\d+|S\d+|[IVX]{1,4}))?|(?:supplementary|supporting)\s+(?:information|materials?|methods?|data|text|section|experimental|notes?)(?:\s+[A-Z0-9.\-]+)?|(?:附录|补充材料|支持信息)(?:\s*(?:[A-Z]\d*|\d+|S\d+|[一二三四五六七八九十]+))?)(?:\s*[:：.、\-–—]\s*.*|\s+.*|$)$",re.I)
_APXP=_R(r"^(?:appendix|appendices|supplementary|supporting)\b[^:.\n]*\b(?:shows?|presents?|lists?|contains?|provides?|summarizes?|includes?|describes?|is|are|was|were)\b",re.I);_SUBU=_R(r"^(?:[a-z]|(?:mL|L|g|mg|kg|mm|cm|nm|μm|°C|K|Pa|kPa|MPa|GPa|bar|atm|mol|M|mM|min|h|s|Hz|kHz|MHz|V|mV|kV|A|mA|W|mW|kW|J|kJ|eV|wt%|vol%|%|rpm|sccm)(?:\b|/))")
is_caption_text=lambda t:_F(_CAP.match(_ws(t)));is_caption_section=lambda s:_F(CSEC.search(_C(s or"")))
def section_rank(u,kind=None):
 if _is(u,_A):
  if u.get(_q2)is not None:return _H(u[_q2])
  k,sc,tx=u.get("kind")or kind,_s(u.get(_q10)),_C(u.get("text")or"")
 else:k,sc,tx=kind,_s(u),""
 if k in("data","art"):return 1
 if(sc and(CSEC.search(sc)or is_caption_text(sc)))or(tx and is_caption_text(tx)):return 0
 if sc and REFSEC.match(re.split(r"[/|>]",sc)[-1].strip()):return 9
 if sc and MSEC.search(sc)and not _rm(r"^(?:\d+(?:\.\d+)*\.?\s+)?(?:experimental\s+results?|实验结果)$",sc,re.I):return 0
 return 2 if sc and RSEC.search(sc)else 4
def _dhead(ln,tn=None,ts=None):
 s=_ws(ln)
 if not s or _D(s)>90 or _CAP.match(s):return None
 md=_rm(r"^(?:#{1,6}\s+(.+?)\s*#*|\\(?:sub)*section\*?\{(.+)\})$",s)
 im,s=(1,(md[1]or md[2]).strip())if md else(0,s)
 if not s or _D(s)>90 or _CAP.match(s):return None
 mn=_rm(r"^(\d+)(?:\.(\d+(?:\.\d+)*))?\.?\s+(.+)$",s)
 if mn:mj,sb,bd=mn[1],_F(mn[2]),mn[3].strip()
 else:mr=_rm(r"^(?:[IVX]{1,4}\.|[IVX]{2,4}(?=\s+[A-Z])|S\d+(?:\.\d+)*\.?|[A-Z]\.|[一二三四五六七八九十]+[、.．\s]+|[（(][一二三四五六七八九十]+[）)]\s*|第[\u4e00-\u9fff\d]+[章节部分]\s*)(.+)$",s);mj,sb,bd=None,0,(mr[1].strip()if mr else s)
 cb,lb=bd.rstrip(":：.").strip(),s.rstrip(":：.").strip()
 if cb and _SRST.match(cb)and not _rs(r"[.;?!。；？！]$",s)and _D(s.split())<=14 and not _APXP.match(cb):return(lb,None,lb)
 if cb and _KHEAD.match(cb):return(("%s / %s"%(ts,lb),tn,ts)if(sb and mj and mj==tn and ts)else((lb,tn,ts)if sb else(lb,mj,lb)))
 if im and cb and _D(cb)<=80:return("%s / %s"%(ts,lb),tn,ts)if sb and mj==tn and ts else(lb,mj,lb)
 if sb and mj and mj==tn and ts and not _rs(r"[.,;?!。，；？！]$",s)and". "not in bd and _D(bd.split())<=12 and not _SUBU.match(bd):return("%s / %s"%(ts,lb),tn,ts)
def _shp(rp,st):
 o=[]
 for pa in rp:
  ls=[l.strip()for l in _C(pa or"").splitlines()if l.strip()]
  if not ls:continue
  h0=_dhead(ls[0],st[1],st[2]);tn,ts=(h0[1],h0[2])if h0 else(st[1],st[2]);cs=[[ls[0]]]
  for l in ls[1:]:
   hl=_dhead(l,tn,ts)
   if hl:tn,ts=hl[1],hl[2];cs.append([l])
   else:cs[-1].append(l)
  for cl in cs:
   h=_dhead(cl[0],st[1],st[2])
   if h:st[:]=h;tx="\n".join(cl[1:]).strip()
   else:tx="\n".join(cl)
   if tx:o.append((tx,_q7 if is_caption_text(tx)else st[0]))
 return o
_ABBR=_G("fig figs eq eqs ref refs no vs al etc approx ca dr prof vol pp cf tab sec e.g i.e resp wt conc temp min max sp spp et p s".split());WO_RE=_R(r"work[-_]?order",re.I);paragraphs=lambda t:[p.strip()for p in re.split(r"\n\s*\n",_C(t or"").replace("\r\n","\n"))if p.strip()]
def split_sentences(tx):
 t=_ws(_C(tx or"").replace("\n"," "));ps,st=[],0
 for m in re.finditer(r"([.!?])[\"')\]]*\s+(?=[A-Z0-9\"'(\[\u4e00-\u9fff])|([。！？；])",t):
  if m[1]==".":
   la=re.split(r"[\s(]",t[st:m.start()])[-1].lower().rstrip(".")
   if la in _ABBR or(_D(la)==1 and la.isalpha())or(la.isdigit()and t[m.end():m.end()+1].isdigit()):continue
  s=t[st:m.end()].strip()
  if s:ps.append(s)
  st=m.end()
 if t[st:].strip():ps.append(t[st:].strip())
 mg=[]
 for p in ps:(mg.__setitem__(-1,mg[-1]+" "+p)if mg and _D(p)<12 and not has_cjk(p)else mg.append(p))
 return mg
def flatten(o,p=""):
 if _is(o,_A):
  for k,v in o.items():yield from flatten(v,"%s/%s"%(p,k))
 elif _is(o,_B):
  for i,v in _Z(o):yield from flatten(v,"%s/%d"%(p,i))
 else:yield p,o
_fr=lambda h,r:"; ".join("%s=%s"%(h[i]if h and i<_D(h)and h[i]else"c%d"%(i+1),_s(c))for i,c in _Z(r)if c is not None and _s(c))
def _jr(d):
 o=[]
 def w(x,p):
  if _is(x,_A)and x and all(v is None or _is(v,_SC)for v in x.values()):s="; ".join("%s=%s"%(k,v)for k,v in x.items()if _ok(v));s and o.append((p or"/",s))
  elif _is(x,_A):[w(v,"%s/%s"%(p,k))for k,v in x.items()]
  elif _is(x,_B)and x and all(v is None or _is(v,(_C,_H,_Y))for v in x):
   s=", ".join(_C(v)for v in x if v is not None and _s(v));s and o.append((p or"/",s))
  elif _is(x,_B):[w(v,"%s/%d"%(p,i))for i,v in _Z(x)]
  elif _is(x,_C)and _D(x.strip())>=12:o.append((p,x))
  elif _ok(x):o.append((p,"%s=%s"%(p.rsplit("/",1)[-1],x)))
 w(d,"");return o
def _mr(obj):
 rs,c=[],[0]
 def tb(t,fb):
  rh=next((t[k]for k in("headers","columns",_q13)if _is(t.get(k),_B)and t[k]),None);rr=next((t[k]for k in("rows","body","data")if _is(t.get(k),_B)),None)
  if rr is None or(rh is None and not(rr and _is(rr[0],(_B,_A)))):return 0
  tid=next((_s(t[k])for k in("id","table_id","name",_z1)if _ok(t.get(k))),fb);hs=[_s(h)for h in(rh[-1]if all(_is(x,_B)for x in rh)else rh)]if rh else([_C(k)for k in rr[0]]if rr and _is(rr[0],_A)else[])
  if any(hs):rs.append(("%s#header"%tid," | ".join(filter(None,hs)),_z2))
  for i,rw in _Z(rr[:200],1):
   cs=_fr(hs,rw)if _is(rw,_B)else("; ".join("%s=%s"%(k,v)for k,v in rw.items()if _ok(v))if _is(rw,_A)else _s(rw))
   if cs:rs.append(("%s#r%d"%(tid,i),cs,_z2))
  return 1
 def w(v):
  if _is(v,_A):
   tk=next((v[k]for k in("text","content","paragraph","sentence","body",_q7,_z12)if _is(v.get(k),_C)and v[k].strip()),None);ik=next((_s(v[k])for k in("id","paragraph_id","para_id","pid","anchor","source_id","uid","key")if _ok(v.get(k))),None)
   if tk and ik:rs.append((ik,tk," / ".join(v[k]for k in(_q10,"heading",_z3,"type")if _is(v.get(k),_C))))
   it=tb(v,"t_%d"%(c[0]+1));c[0]+=it
   for k,ch in v.items():
    if not _is(ch,(_A,_B))or(it and k in("headers","columns",_q13,"rows","body","data")):continue
    if _C(k).lower()=="source_data":(_is(ch,_A)and tb(ch,"sd_%d"%(c[0]+1)))or rs.extend(("source_data:%s"%p,t,"source_data")for p,t in _jr(ch)[:200])
    else:w(ch)
  elif _is(v,_B):[w(ch)for ch in v]
 w(obj);return rs
_TALN=_R(r"(?<![A-Za-z0-9_.α-ωΑ-Ω])[A-Za-z0-9α-ωΑ-Ω]+(?:[-_/][A-Za-z0-9α-ωΑ-Ω]+)*(?![A-Za-z0-9_.α-ωΑ-Ω])");_HLD=_R(r"(?=.*[A-Za-zα-ωΑ-Ω])(?=.*\d)")
class Units(object):
 def __init__(s,data=None):
  d=data if _is(data,_A)else{};s.case_id,s.title,s.task_text=d.get(_z7),_C(d.get(_z3)or""),_C(d.get("task_text")or"");ct=d.get("contract");s.contract={_z24:[],_q4:[]}
  if _is(ct,_A):s.contract.update(ct)
  elif _is(ct,_B):s.contract.update(fields=_B(ct),status_words=_B(d.get(_q4)or[]))
  s.workorder=_A(d[_q0])if _is(d.get(_q0),_A)else{}
  for k in(_z26,"artifacts",_z16,_z4,"data_files","warnings"):setattr(s,k,_B(d.get(k)or[]))
  s.units,s._ix,s._nc,s._tc=[],{},None,None
  for r in(d.get("units")if d.get("units")is not None else d.get("items",[]))or():
   if _is(r,_A)and r.get("id"):
    it={"kind":_q1,"text":"",_q10:"","page":None};it.update(r);it[_z27]=it["file"]=it.get(_z27)or it.get("file")or""
    if it.get(_q2)is None:it[_q2]=section_rank(it)
    s.units.append(it);s._ix[_C(it["id"]).lower()]=it
 items=property(lambda s:s.units)
 def add(s,uid,kind,src,tx,parent=None,section=None,page=None,srank=None):
  tx=_ws(tx)
  if not tx:return None
  b=c=_C(uid);n=2
  while c.lower()in s._ix:c,n="%s~%d"%(b,n),n+1
  sc=_C(section or"");rk=section_rank({"kind":kind,_q10:sc,"text":tx})if srank is None else _H(srank);it={"id":c,_z27:_C(src or""),"file":_C(src or""),"kind":_C(kind or _q1),"text":tx,_q10:sc,_q2:rk,"page":page,_q5:parent};s.units.append(it);s._ix[c.lower()]=it;s._nc=s._tc=None;return it
 def add_paragraph(s,uid,kind,src,tx,section=None,page=None):
  p=s.add(uid,kind,src,tx,section=section,page=page);ss=split_sentences(p["text"])if p else[]
  if _D(ss)>1:[s.add("%s.s%d"%(p["id"],i),kind,src,x,p["id"],section,page,p[_q2])for i,x in _Z(ss,1)]
 by_id=get=lambda s,uid:s._ix.get(_uk(uid))if uid else None;all=lambda s:_B(s.units);evidence=lambda s:[u for u in s.units if u.get("kind")in EVIDENCE_KINDS]
 def sentences(s):ps={u[_q5]for u in s.units if u.get(_q5)};return[u for u in s.evidence()if u["id"]not in ps]
 def search(s,w,limit=25):
  q,qr=_gl(w),_lo(w);ps={u[_q5]for u in s.units if u.get(_q5)};return[u for u in _E(s.units,key=lambda x:(x["id"]in ps,x.get(_q2,4)))if qr in _C(u["id"]).lower()or qr in u["text"].lower()or q in _gl(u["text"])][:limit]if q else[]
 def corpus_numbers(s):
  if s._nc is None:s._nc={n for t in[u.get("text","")for u in s.units]+[s.task_text]if t for n in numbers_in(t)}
  return _G(s._nc)
 def corpus_tokens(s):
  if s._tc is None:
   ts=_G(_BCHEM)
   for rw in[u.get("text","")for u in s.units]+[s.task_text]:
    for tk in _TALN.findall(_ngl(_C(rw or"").replace("µ","μ").translate(SUB).translate(SUP).lower())):
     if _HLD.search(tk)or _rm(r"^\d+-\d+-\d+$",tk):ts.add(tk);ts.update(filter(None,tk.split("/")))
   s._tc=ts
  return _G(s._tc)
 deliverable_names=lambda s:_wodel(s)[1];to_dict=dump=lambda s:{k:getattr(s,k)for k in(_z7,_z3,"task_text","contract",_q0,"units",_z26,"artifacts",_z16,_z4,"data_files","warnings")}
 @classmethod
 def load(cls,d):return d if _is(d,cls)else cls(load_json(_C(d),{})if _is(d,(_C,os.PathLike))else(d or{}))
def match_wo_unit(wu,key):
 if _is(wu,_C)and(hasattr(key,"by_id")or _is(key,(_B,_A))):wu,key=key,wu
 kl=_uk(key)
 if not kl or wu is None:return None
 if hasattr(wu,"by_id"):return wu.by_id(key)or next((i for i in wu.units if _C(i.get("id","")).lower().startswith(kl.rstrip("/")+"/")),None)
 if _is(wu,_A):hit=next((v for dk,v in wu.items()if _uk(dk)==kl),None);seq=wu.values()
 elif _is(wu,(_B,tuple)):hit,seq=None,wu
 else:return None
 return hit if hit is not None else(next((i for i in seq if _is(i,_A)and _uk(i.get("id"))==kl),None)or next((i for i in seq if _is(i,_A)and _C(i.get("id","")).lower().startswith(kl.rstrip("/")+"/")),None))
def _spdf(tbs,pw=0.):
 it=[(_Y(b[0]),_Y(b[1]),_Y(b[2]),_Y(b[3]),b)for b in tbs];ky=lambda i:(round(i[1],1),round(i[0],1))
 if _D(it)<2:return _B(tbs)
 pw=_Y(pw or 0.)or max(i[2]for i in it);bp=bsc=None
 for g in(pw*(.35+.02*i)for i in range(16)):
  L,R,S=[i for i in it if i[2]<=g],[i for i in it if i[0]>=g],[i for i in it if i[2]>g and i[0]<g]
  if L and R and max(4.,pw*.012)<=min(i[0]for i in R)-max(i[2]for i in L)<=pw*.25 and max(i[2]-i[0]for i in L)>=pw*.18 and max(i[2]-i[0]for i in R)>=pw*.18 and min(max(i[3]for i in L),max(i[3]for i in R))>max(min(i[1]for i in L),min(i[1]for i in R)):
   sc=(_D(L)+_D(R),-_D(S),-abs(g-.5*pw))
   if bsc is None or sc>bsc:bsc,bp=sc,(L,R,S)
 if not bp:return[i[4]for i in _E(it,key=ky)]
 ls,rs,out,li,ri=_E(bp[0],key=ky),_E(bp[1],key=ky),[],0,0
 for sp in _E(bp[2],key=ky):
  sm=.5*(sp[1]+sp[3])
  while li<_D(ls)and .5*(ls[li][1]+ls[li][3])<sm:out.append(ls[li][4]);li+=1
  while ri<_D(rs)and .5*(rs[ri][1]+rs[ri][3])<sm:out.append(rs[ri][4]);ri+=1
  out.append(sp[4])
 return out+[i[4]for i in ls[li:]+rs[ri:]]
def pdf_pages(p):
 try:
  import fitz
  with fitz.open(_C(p))as d:return["\n\n".join(b[4].strip()for b in _spdf(t,_Y(getattr(pg.rect,"width",0)or 0)))if t else(pg.get_text("text")or"")for pg in d for t in[[b for b in pg.get_text("blocks")or()if _D(b)>4 and _is(b[4],_C)and b[4].strip()and(_D(b)<7 or b[6]==0)]]]
 except Exception:pass
 try:
  r=subprocess.run(["pdftotext","-raw",_C(p),"-"],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=25)
  if r.returncode==0:return r.stdout.decode("utf-8","replace").split("\f")
 except Exception:pass
 return[]
_zr=lambda a,m:None if(not m or a.getinfo(m).file_size>_MXML)else a.read(m);_opx=lambda e:_ws("".join((c.text or"")if _lt(c)=="t"else(" "if _lt(c)in("tab","br","cr")else"")for c in e.iter()))
def _otbl(tb,pf):
 o,hd,rn=[],None,0
 for tr in tb:
  if _lt(tr)!="tr":continue
  cs=[" ".join(filter(None,(_opx(p)for p in tc.iter()if _lt(p)=="p")))for tc in tr if _lt(tc)=="tc"]
  if not any(cs):continue
  rn+=1
  if hd is None and sum(map(_F,cs))>1:hd=cs;o.append((pf+".header"," | ".join(cs)))
  else:o.append(("%s.r%d"%(pf,rn),_fr(hd,cs)if hd else" | ".join(filter(None,cs))))
 return o
def _ooxml(p,ppt=0):
 o,st=[],["",None,None]
 with zipfile.ZipFile(_C(p))as a:
  ms=_E((n for n in a.namelist()if _rm(r"^ppt/slides/slide\d+\.xml$",n,re.I)),key=lambda n:_H(_rs(r"(\d+)\.xml$",n)[1]))if ppt else[{n.lower():n for n in a.namelist()}.get("word/document.xml")]
  for si,m in _Z(ms,1):
   rw=_zr(a,m)
   if not rw:return([],["missing word/document.xml"])if not ppt else(o,[])
   rt=ET.fromstring(rw);pn=tn=0
   if ppt:
    tps=_G()
    for ti,tb in _Z((e for e in rt.iter()if _lt(e)=="tbl"),1):tps.update(x for x in tb.iter()if _lt(x)=="p");o.extend((k,v,_z2)for k,v in _otbl(tb,"s%d.t%d"%(si,ti)))
    for e in rt.iter():
     if _lt(e)=="p"and e not in tps and _opx(e):pn+=1;o.append(("s%d.p%d"%(si,pn),_opx(e),"slide %d"%si))
   else:
    for c in next((e for e in rt if _lt(e)=="body"),rt):
     if _lt(c)=="p"and _opx(c):
      tx=_opx(c);h=_dhead(tx,st[1],st[2])
      if h:st[:]=h
      else:pn+=1;o.append(("p%d"%pn,tx,_q7 if is_caption_text(tx)else st[0]))
     elif _lt(c)=="tbl":tn+=1;o.extend((k,v,_z2)for k,v in _otbl(c,"t%d"%tn))
 return o,[]
def _xmldoc(p):
 if _op.getsize(_C(p))>_MXML:return[]
 rt,o,cn,cl=ET.fromstring(read_text(p)),[],[0,0],lambda e:_ws("".join(e.itertext()))
 def w(e,sc=""):
  t=_lt(e).lower()
  if t in("ref-list","ack"):sc="references"if t=="ref-list"else"acknowledgments"
  elif t in("sec","abstract","table-wrap","fig"):sc=next((cl(c)[:80]for c in e if _lt(c).lower()in(_z3,_z1)and cl(c)),"abstract"if t=="abstract"else(_q7 if t in("fig","table-wrap")else sc))
  if t in("article-title","p",_q7)and cl(e):cn[0]+=1;o.append(("p%d"%cn[0],cl(e),_z3 if t=="article-title"else(_q7 if t==_q7 else sc)))
  elif t==_z2:
   cn[1]+=1;hd,rn=[],0
   for tr in(x for x in e.iter()if _lt(x).lower()=="tr"):
    cs=[x for x in tr if _lt(x).lower()in("th","td")];ds=[cl(x)for x in cs]
    if not any(ds):continue
    if not hd and all(_lt(x).lower()=="th"for x in cs):hd=ds;o.append(("t%d.header"%cn[1]," | ".join(ds),_z2))
    else:rn+=1;o.append(("t%d.r%d"%(cn[1],rn),_fr(hd,ds)if hd else" | ".join(filter(None,ds)),_z2))
  else:[w(c,sc)for c in e]
 w(rt);return o or([("p1",cl(rt),"")]if cl(rt)else[])
def _htmldoc(p):
 if _op.getsize(_C(p))>_MXML:return[]
 s=_ru(r"<(script|style|noscript|svg|head|template)\b[^>]*>[\s\S]*?</\1>"," ",read_text(p),flags=re.I);o,sc=[],""
 for m in re.finditer(r"<(h[1-6]|tr|p|li|figcaption|blockquote|pre|dt|dd)\b[^>]*>([\s\S]*?)</\1>",s,re.I):
  tg,bd=m[1].lower(),m[2]
  if tg=="tr":
   cs=[_ws(_ht.unescape(_ru(_z9," ",c)))for c in _rf(r"<t[hd]\b[^>]*>([\s\S]*?)</t[hd]>",bd,re.I)]
   if any(cs):o.append((" | ".join(filter(None,cs)),_z2))
  else:
   tx=_ws(_ht.unescape(_ru(_z9," ",bd)))
   if not tx:continue
   if tg[0]=="h":sc=tx[:80]
   else:o.append((tx,_q7 if is_caption_text(tx)else sc))
 return o or([(_ws(_ht.unescape(_ru(_z9," ",s))),"")]if _ws(_ru(_z9," ",s))else[])
_xt=lambda n:"".join(""if _lt(c)=="rPh"else((c.text or"")if _lt(c)=="t"else _xt(c))for c in n)
def _xser(rv,k,d04):
 try:fv=_Y(rv)
 except(TypeError,ValueError):return rv
 if not math.isfinite(fv)or(k!="time"and not(1<=fv<=2958465)):return rv
 if k=="time"and 0<=fv<1:h,r=divmod(_H(round(fv*86400))%86400,3600);m,s=divmod(r,60);return"%02d:%02d:%02d"%(h,m,s)if s else"%02d:%02d"%(h,m)
 dy=_H(fv);dt=_dt.datetime(1904 if d04 else 1899,1 if d04 else 12,1 if d04 else(31 if dy<60 else 30))+_dt.timedelta(days=dy,seconds=_H(round((fv-dy)*86400)));return dt.strftime("%Y-%m-%d %H:%M:%S")if fv-dy>1e-6 else dt.date().isoformat()
def _xlsx_det(p):
 out,mt=[],{_z22:0,_z5:[]}
 def rc(rf):
  m=_rm(r"^([A-Za-z]+)(\d*)$",_s(rf));c=0
  if not m:return None,None
  for ch in m[1].upper():c=c*26+ord(ch)-64
  return(_H(m[2])if m[2]else None),c-1
 try:
  with zipfile.ZipFile(_C(p))as a:
   lm={n.lower():n for n in a.namelist()};rs=lambda q:lm.get(_pp.normpath(_s(q).replace("\\","/").lstrip("/")).lower());zr=lambda q:_zr(a,rs(q));sb,stb,wb,rl=zr("xl/sharedStrings.xml"),zr("xl/styles.xml"),zr("xl/workbook.xml"),zr("xl/_rels/workbook.xml.rels");sh=[_xt(i)for i in ET.fromstring(sb)if _lt(i)=="si"]if sb else[];xfd,d04,es={},0,[]
   if stb:
    sr=ET.fromstring(stb);cu={_H(e.get(_z23)):e.get("formatCode")or""for e in sr.iter()if _lt(e)=="numFmt"and _C(e.get(_z23,"")).lstrip("-").isdigit()}
    for xi,xf in _Z(c for c in next((e for e in sr if _lt(e)=="cellXfs"),())if _lt(c)=="xf"):
     if xf.get("applyNumberFormat")!="0"and _C(xf.get(_z23,"0")).isdigit():
      fi=_H(xf.get(_z23,"0"));r=cu.get(fi,"").split(";")[0];cl=_ru(r"\[[^\]]*\]|[_\\].|\"[^\"]*\"","",r).lower()
      dk="time"if fi in(18,19,20,21,45,46,47)else("date"if 14<=fi<=22 or(cl and _rs(r"yy|d|[年月日]",r,re.I))else("time"if cl and _rs(r"h+[:.]?m|m[:.]s|am/pm",cl)and not _rs(r"[#%]|e[+-]",cl)else None))
      if dk:xfd[xi]=dk
   if wb and rl:
    rm={r.get("Id"):r.get("Target","")for r in ET.fromstring(rl)if _lt(r)=="Relationship"}
    for s in ET.fromstring(wb).iter():
     if _lt(s)=="workbookPr":d04=_lo(s.get("date1904"))in("1","true")
     elif _lt(s)=="sheet":
      sn=s.get("name")or"Sheet"
      if _lo(s.get("state"))in(_z5,"veryhidden"):mt[_z5].append(sn);continue
      rt=rm.get(next((v for k,v in s.attrib.items()if k.endswith("}id")or k=="r:id"),None),"").replace("\\","/");mm=rs(rt)if rt.startswith("/")else(rs(_pp.join("xl",rt))or rs(rt))if rt else None
      if mm:es.append((sn,mm))
   if not es and not mt[_z5]:es=[(_op.splitext(_op.basename(n))[0],n)for n in _E(a.namelist())if _rm(r"^xl/worksheets/sheet\d+\.xml$",n,re.I)]
   for sn,mm in es:
    shr=_zr(a,mm)
    if not shr:continue
    rmap,mg,lr={},[],0
    for e in ET.fromstring(shr).iter():
     if _lt(e)=="mergeCell"and":"in(e.get("ref")or""):mg.append(e.get("ref"))
     elif _lt(e)=="row":
      er=_H(e.get("r"))if(e.get("r")or"").isdigit()and _H(e.get("r"))>0 else lr+1;lr,rv=er,[]
      for c in(x for x in e if _lt(x)=="c"):
       _,ci=rc(c.get("r"));ct,sa,vl=c.get("t",""),c.get("s"),""
       if ct=="inlineStr":vl=_xt(c)
       else:
        ve,fe=next((x for x in c if _lt(x)=="v"),None),next((x for x in c if _lt(x)=="f"),None)
        if ve is not None and ve.text not in(None,""):vl=sh[_H(ve.text)]if ct=="s"and ve.text.isdigit()and _H(ve.text)<_D(sh)else(_xser(ve.text,xfd[_H(sa)],d04)if ct in("","n")and sa and sa.isdigit()and _H(sa)in xfd else ve.text)
        elif fe is not None:mt[_z22]+=1
       if ci is not None:rv.extend([""]*max(0,ci+1-_D(rv)));rv[ci]=vl
       else:rv.append(vl)
      if any(_s(v)for v in rv):rmap[er]=rv
    for mr in mg:
     a1,b1=mr.split(":",1);r1,c1=rc(a1);r2,c2=rc(b1);sr_=rmap.get(r1)
     if None in(r1,c1,r2,c2)or r2<r1 or c2<c1 or(r2-r1+1)*(c2-c1+1)>4096 or not sr_ or c1>=_D(sr_)or not _s(sr_[c1]):continue
     for rr in range(r1,r2+1):
      ds=rmap.get(rr)
      if ds is not None:
       ds.extend([""]*max(0,c2+1-_D(ds)))
       for cc in range(c1,c2+1):ds[cc]=ds[cc]if _s(ds[cc])else sr_[c1]
    rows=[(r,rmap[r])for r in _E(rmap)if any(_s(v)for v in rmap[r])]
    if rows:out.append((sn,rows))
 except Exception:return[],mt
 return out,mt
xlsx_sheets=lambda p:[(n,[v for _,v in rs])for n,rs in _xlsx_det(p)[0]]
def load_xlsx_grid(p,sheet=None):
 shs=xlsx_sheets(p)
 if not shs:return None,[]
 return next(((n,g)for n,g in shs if g),shs[0])if sheet is None else(shs[sheet]if _is(sheet,_H)and 0<=sheet<_D(shs)else next(((n,g)for n,g in shs if n.lower()==_C(sheet).lower()),shs[0]))
_EF={k:v for v,ks in((_q12,_q12),(_z7,_z7),(_z8,"sources source_locations"),("uncertainty","uncertainty uncertainties"),("summary","summary result deliverable"),(_q7,"legend_text"),("runtime","environment execution_env"),("human_confirmation","approval approvals confirmation"),("stream_register","streams flow_register edge_register"),("connection_ports","ports"),("content_map","preserved_facts claims"),("exceptions","limitations"),("change_records","provenance_and_changes source_and_change_record"))for k in ks.split()}
_CR=[tuple(x.split(":"))for x in"six_elements:six_element 6_element;runtime:runtime tool_version software_provenance;before_after:visual_diff side_by_side compar diff_imag;caption:caption figure_legend;human_confirmation:sign_off signoff;decisions:decision;stream_register:stream_reg stream_tab stream_list;compliance_checks:export_report quality_report qa_report check audit compliance verif validat;editable_source:svg editable;uncertainty:uncertain confidence;exceptions:exception limitation issue warning;export_artifact:png pdf export render preview raster figure artifact image;content_map:map trace provenance evidence claim fact element content manifest inventory;sources:source citation reference;summary:summary overview deliverable".split(";")]
def canonical_field(nm):
 lo=_ru(r"[\s\-]+","_",_lo(nm));t=_G(filter(None,lo.split("_")))
 if lo in _EF:return _EF[lo]
 if"before"in lo and"after"in lo:return"before_after"
 if"human"in lo and any(k in lo for k in("confirm","review","approv")):return"human_confirmation"
 if t&{"port","ports"}and any(k in lo for k in("connect","map","reg","tab","interface")):return"connection_ports"
 if"editable"not in lo and(any(k in lo for k in("change","revis","edit_log","edit_rec"))or t&{"edit","edits","diff","diffs"}):return"change_records"
 return"exceptions"if t&{"gap","gaps","error","errors"}else(_z26 if t&{_q3,_z26}else next((c for c,ks in _CR if any(k in lo for k in ks.split())),None))
_JT=_G("string number integer boolean array object null path file filepath".split());_PX=_G(".svg .png .pdf .json .md .csv .tsv .txt .tif .tiff .eps .ps .jpg .jpeg .yaml .yml".split());_PD=_R(r"\b(?:file\s*path|filepath|output\s+path|path\s+to|filename)\b|\.(?:svg|png|pdf|tiff?|eps|jpe?g|json|md|csv|ya?ml)\b",re.I)
def parse_contract(case):
 wk=(_z24,_q8,_z10,"outputs",_z21,_q9,"result_json");ct=case["output_contract"]if _is(case,_A)and"output_contract"in case else(case if _is(case,_B)or(_is(case,_A)and any(k in case for k in(_z15,)+wk))else None)
 fs,bn=[],{};isf=lambda o:_is(o,_A)and not _is(o.get(_z15),_A)and((_is(o.get("type"),_C)and o["type"].lower()in _JT)or _is(o.get("type"),_B))
 def add(nm,sp=None,rq=1,fp=0):
  k=_C(nm);f=bn.get(k)or{"name":k,"shape":"path"if fp else _z12,_q8:_F(rq),_z12:None,"text":""}
  if _is(sp,_A):
   rt=sp.get("type");j=_lo(rt)if _is(rt,_C)and rt.strip()else(next((x.lower()for x in rt if _is(x,_C)and x.lower()not in("","null")),None)if _is(rt,_B)else None)
   if j:f["json_type"]=j
   ds,vl=_C(sp.get("description")or""),sp.get(_z12,sp.get("path",sp.get("filename")))
   if fp or"path"in(j or"")or j=="file"or _lo(sp.get("format"))in("path","filepath","file","uri")or _is(sp.get("path"),_C)or(_is(vl,_C)and _op.splitext(vl)[1].lower()in _PX)or(j=="string"and _PD.search(ds)):f["shape"]="path"
   f[_q8]=_F(sp.get(_q8,rq))
   if _is(vl,_C):f[_z12]=vl
   if ds:f["text"]=ds
  elif _is(sp,_C):
   ss=sp.strip();f[_q8]=_F(rq)
   if ss.lower()in _JT:f["json_type"]=ss.lower()
   if fp or(_op.splitext(ss)[1].lower()in _PX and" "not in ss):f.update(shape="path",value=ss)
   else:f["text"]=sp;f["shape"]="path"if _PD.search(sp)else f["shape"]
  if k not in bn:bn[k]=f;fs.append(f)
 ag=lambda xs,r=1,fp=0:[add(i.get("name",i.get("field",i.get("id","field"))),i,r,fp)if _is(i,_A)else add(i,None,r,fp)for i in xs if i is not None]if _is(xs,_B)else([add(k,v,r,fp)for k,v in xs.items()]if _is(xs,_A)else None)
 def pd(o):
  if _is(o.get(_z15),_A):
   rr=o.get(_q8)or o.get(_z10);rs=_G(map(_C,rr))if _is(rr,_B)else None
   [add(k,v,rs is None or _C(k)in rs)for k,v in o[_z15].items()];[add(i)for i in rr or()if _C(i)not in bn];[ag(o.get(k),0)for k in(_z21,_q9)]
  elif any(_is(o.get(k),_B)or(_is(o.get(k),_A)and not isf(o.get(k)))for k in wk):
   rj=o.get("result_json");pd(rj)if _is(rj,_A)and not isf(rj)else(_is(rj,_B)and ag(rj))
   [ag(o[k],k not in(_z21,_q9),k==_z26)for k in(_z24,"outputs",_q8,_z10,_z21,_q9,_z26)if _is(o.get(k),(_B,_A))and not isf(o.get(k))]
  else:[add(k,v)for k,v in o.items()if k not in("$schema","schema","type",_z3,"description","additionalProperties")]
 ag(ct)if _is(ct,_B)else(_is(ct,_A)and pd(ct))
 return[f for f in fs if f["name"].lower()!=_z7]
def status_words(case):
 def w(o,p=""):
  if _is(o,_A):
   ins=_q12 in p.lower()or _q12 in _lo(o.get("name",o.get("id")))
   for k,v in o.items():
    if(ins or _q12 in _C(k).lower())and _C(k).lower()in("enum","values","allowed","status_enum","status_values")and _is(v,_B)and _D(v)>1 and all(_is(s,_C)and _rm(r"^[A-Za-z][\w-]*$",s.strip())for s in v):return[s.strip()for s in v]
    g=w(v,"%s/%s"%(p,k))
    if g:return g
  elif _is(o,_B):
   for i,v in _Z(o):
    g=w(v,"%s/%d"%(p,i))
    if g:return g
  return[]
 return w(case)or next(([x.strip()for x in re.split(r"[|/]",m[1])]for p,v in flatten(case)if _is(v,_C)and _q12 in p.lower()for m in[_rs(r"\b([A-Za-z][\w-]*(?:\s*[|/]\s*[A-Za-z][\w-]*)+)\b",v)]if m),[])
def map_status(raw,ct=None):
 ws=_B(ct)if _is(ct,(_B,tuple))else((_B(ct.get(_q4)or[])or status_words(ct))if _is(ct,_A)else[])
 if not ws:return _C(raw)
 bl,lo={},_C(raw).lower().replace("-","_")
 [bl.setdefault(k,_C(w))for w in ws for k in(_C(w).lower(),_C(w).lower().replace("-","_"))]
 mp={"complete":"complete completed answered done success ok pass passed","partial":"partial partially_complete incomplete needs_review in_progress","blocked":"blocked input_error insufficient_evidence missing_input failed","failed":"failed error failure blocked"}
 return next((bl[w]for w in mp.get(lo,lo).split()if w in bl),bl.get(lo,_C(ws[min(_D(ws)-1,lo!="complete")])))
_MLEAF=_R(r"/(id|name|title|type|figure_type|topic|domain|format|formats(/\d+)?|version|lang|language|kind|schema|case_id|source_svg|input_svg|output_name|dpi|page|width|height|author)$",re.I);is_requirement_leaf=lambda u:_D(_C(u.get("text","")))>8 and not _MLEAF.search(u["id"][3:]if u["id"].startswith("wo:")else u["id"])
def _atbl(u,pf,rel,hd,rows,cap):
 u.add(pf+_q13,"data",rel," | ".join(hd),section="data",srank=1);ad=sk=0
 for rn,rw in rows:
  if ad>=cap:sk+=1;continue
  cs=_fr(hd,rw)
  if cs:u.add("%sr%d"%(pf,rn),"data",rel,cs,section="data",srank=1);ad+=1
 return ad,sk
def index_input(paths):
 paths.ensure();u=Units();ws=u.warnings;rt=paths.input_dir
 if not _op.isdir(rt):ws.append("input not found: %s"%rt);write_json(paths.units_json,u.to_dict());return u,_B(ws)
 files,vis=[],{_op.realpath(rt)}
 for fd,ds,ns in os.walk(rt,followlinks=True):
  ds[:]=[d for d in _E(ds)if not(_op.realpath(_op.join(fd,d))in vis or vis.add(_op.realpath(_op.join(fd,d))))];files.extend((_op.relpath(_op.join(fd,n),rt).replace("\\","/"),_op.join(fd,n))for n in _E(ns)if not n.startswith((".","~$")))
 case=next((load_json(f)for r,f in files if r.lower()=="case.json"),None)
 if not _is(case,_A):ws.append("case.json missing or unreadable")
 else:
  u.case_id,u.title=case.get(_z7,case.get("id")),_C(case.get(_z3)or case.get("name")or"");u.contract={_z24:parse_contract(case),_q4:status_words(case)}
  for p,v in flatten(case):
   if _is(v,_C)and v.strip():
    iw=_F(WO_RE.search(p));u.add(("wo:"if iw else"case:")+p,_q0 if iw else"case","case.json",v)
    if iw:u.workorder[p]=v
 for rel,full in files:
  lo,ext,sn=rel.lower(),_op.splitext(rel.lower())[1],_op.splitext(_op.basename(rel))[0];en={"path":rel,_z0:0,"kind":"other"};u.files.append(en)
  try:
   en[_z0]=_op.getsize(full)
   if en[_z0]<=(64<<20):en["sha256"]=sha256(full)
   if lo=="case.json":en["kind"]="case"
   elif lo=="task.md":en["kind"]="task";u.task_text=read_text(full).strip();[u.add("task:p%d"%i,"task",rel,p,section="task",srank=0)for i,p in _Z(paragraphs(u.task_text),1)]
   elif ext==".json"and WO_RE.search(lo):
    en["kind"]=_q0;wo=load_json(full,{})
    if _is(wo,_A):u.workorder["_file"]=rel;u.workorder.update(wo)
    [u.add("wo:"+p,_q0,rel,v,section=_q0,srank=0)for p,v in flatten(wo)if _ok(v)]
   elif ext==".json":
    d=load_json(full);rs=_mr(d)if d is not None else[]
    if rs:en["kind"]=_q1;[u.add_paragraph(i,_q1,rel,t,section=s or None)for i,t,s in rs]
    elif d is not None:en["kind"]=_q1;jr=_jr(d);_D(jr)>400 and ws.append("json truncated: "+rel);[u.add_paragraph("%s:%s"%(sn,p),_q1,rel,v)for p,v in jr[:400]]
    else:ws.append("unreadable JSON: "+rel)
   elif ext in(".jsonl",".ndjson"):
    en["kind"]=_q1;ad=0
    for ln,rl in _Z(read_text(full).splitlines(),1):
     if not rl.strip()or ad>=600:continue
     try:obj=json.loads(rl)
     except ValueError:continue
     for it in _mr(obj)or[("%s:l%d%s"%(sn,ln,p if p!="/"else""),v,None)for p,v in _jr(obj)]:
      if ad<600:u.add_paragraph(it[0],_q1,rel,it[1],section=it[2]);ad+=1
   elif ext in(".md",".txt",".tex",".rst",".yaml",".yml"):
    en["kind"]="resources"if _op.basename(lo)in("resources.yaml","resources.yml")else"text"
    [u.add_paragraph("%s:p%d"%(sn,i),en["kind"],rel,bd,section=ps or None)for i,(bd,ps)in _Z(_shp(paragraphs(read_text(full)),["",None,None]),1)]
   elif ext in(".docx",".pptx"):en["kind"]="text";bs,ps=_ooxml(full,ext==".pptx");ws.extend("%s: %s"%(rel,x)for x in ps);[u.add_paragraph("%s:%s"%(sn,k),"text",rel,v,section=sc)for k,v,sc in bs]
   elif ext in(".xml",".nxml"):en["kind"]=_q1 if ext==".nxml"else"text";[u.add_paragraph("%s:%s"%(sn,sf),en["kind"],rel,tx,section=sc or None)for sf,tx,sc in _xmldoc(full)]
   elif ext in(".html",".htm"):en["kind"]="text";[u.add_paragraph("%s:p%d"%(sn,i),"text",rel,tx,section=sc or None)for i,(tx,sc)in _Z(_htmldoc(full),1)]
   elif ext==".pdf":
    en["kind"]="pdf";pgs=pdf_pages(full);st=["",None,None];any(p.strip()for p in pgs)or ws.append("no extractable text in PDF: "+rel)
    for pn,pt in _Z(pgs,1):[u.add_paragraph("pdf:%s#p%d.%d"%(sn,pn,i),"pdf",rel,bd,section=ps or None,page=pn)for i,(bd,ps)in _Z(_shp(paragraphs(pt),st),1)]
   elif ext in(".csv",".tsv"):
    en["kind"]="data";u.data_files.append(rel);u.artifacts.append({"path":rel,"kind":"data",_z0:en[_z0]})
    ls=read_text(full).replace("\r\n","\n").split("\n");si=next((i for i,l in _Z(ls)if l.strip()and not l.lstrip().startswith("#")),_D(ls))
    tr="\n".join(ls[si:]);dl="\t"if ext==".tsv"and"\t"in tr[:4096]else(max((tr[:4096].count(c),c)for c in(",",";","\t"))[1]if any(c in tr[:4096]for c in(",",";","\t"))else",")
    pd=[(rn,rw)for rn,rw in _Z(csv.reader(io.StringIO(tr),delimiter=dl),si+1)if any(_s(c)for c in rw)and not _C(rw[0]).lstrip().startswith("#")]
    if pd and _atbl(u,"data:%s#"%sn,rel,[_s(c)for c in pd[0][1]],pd[1:],400)[1]:ws.append("csv truncated: "+rel)
   elif ext==".xlsx":
    en["kind"]="data";u.data_files.append(rel);u.artifacts.append({"path":rel,"kind":"data",_z0:en[_z0]});shs,xm=_xlsx_det(full);rem=1800
    shs or ws.append("no rows from "+rel)
    xm[_z22]and ws.append("%s: %d uncached formula(s)"%(rel,xm[_z22]))
    if xm[_z5]:en["note"]="skipped hidden sheet(s): "+", ".join(xm[_z5][:4])
    for shn,srs in shs:
     tg=_ru(r"[^\w\-]+","_",shn).strip("_")or"sheet";hi=_H(_D(srs)>1 and sum(_F(_s(c))for c in srs[0][1])==1 and sum(_F(_s(c))for c in srs[1][1])>1)
     ad,sk=_atbl(u,"data:%s#%s!"%(sn,tg),rel,[_s(c)for c in srs[hi][1]],srs[hi+1:],min(300,rem));rem-=ad
     if sk:ws.append("xlsx truncated: %s/%s"%(rel,shn))
   elif ext==".svg":
    en["kind"]=_z19;u.supplied_svgs.append(rel);pm=parse_native_svg(read_text(full));en["note"]="supplied SVG: vb=%s; %d texts"%(pm["root"].get("viewBox"),_D(pm[_z25]));u.artifacts.append({"path":rel,"kind":_z19,_z0:en[_z0],"note":en["note"]});u.add("art:"+rel,"art",rel,en["note"],section="artifact",srank=1)
    [u.add("art:%s#t%d"%(rel,i),"art",rel,t,section="artifact",srank=1)for i,t in _Z(pm[_z25][:200],1)]
   elif ext in IMAGE_EXT:en["kind"]=_z14;u.supplied_rasters.append(rel);u.artifacts.append({"path":rel,"kind":_z14,_z0:en[_z0]});u.add("art:"+rel,"art",rel,"supplied raster %s (%d B)"%(rel,en[_z0]),section="artifact",srank=1)
   elif ext in _UNSUP:en["kind"]="unsupported";ws.append("legacy/unsupported binary %s: %s"%(ext,rel))
  except Exception as e:ws.append("read failed %s: %s"%(rel,type(e).__name__))
 write_json(paths.units_json,u.to_dict());return u,_B(ws)
QTY_RE=QUANTITY_RE=_R(r"(?<![\w.\-])(?:10(?:\^[-+]?\d+|[{S}]+)|\d+(?:[.,]\d+)?(?:\s*[x×*]\s*10(?:\^[-+]?\d+|[{S}]+)|e[-+]?\d+)?)\s?(?:(?:[μu]?l|ml|l)/(?:min|h|s)\b|(?:mw|ma|a)/cm(?:\^?2|²)|(?:cells?|cfu|pfu|ng|[μu]g|mg)/(?:ml|[μu]l|l|kg)\b|(?:wt|vol)\s?%|°\s?c|℃|%|k?da\b|k?m?bp\b|m?bar\b|atm\b|[gmk]?pa\b|psi\b|sccm\b|rpm\b|[km]?v\b|[mμ]?a\b|[kmμ]?w\b|[gmk]?hz\b|min\b|hrs?\b|h\b|[mμn]?s\b|k\b|[mμn]?l\b|[μnm]?m\b|cm\b|[mμnkg]?g\b|m?mol\b|ppm\b|ppb\b|ev\b)".replace("{S}",_SUPC),re.I)
DIM_RE=_R(r"(?<![\w.\-])\d+(?:\.\d+)?\s?[x×]\s?\d+(?:\.\d+)?(?:\s?[x×]\s?\d+(?:\.\d+)?)?\s?(?:mm|cm|m|μm|nm)\b",re.I);_PUR=_R(r"purity|pure|grade|reagent|纯度|分析纯",re.I)
_STD,_MOD,_BRN=_R(r"\b(?:ASTM|ISO|IEC|GB/T|DIN)[ -]?[A-Z]?\d{2,6}\b"),_R(r"\b[A-Z][A-Za-z]{1,8}-[A-Z]?\d{2,5}[A-Za-z]{0,3}\b"),_R(r"(?<=[a-z]\s)([A-Z][A-Za-z0-9-]{2,14})\s+(?:[A-Za-z0-9-]{2,12}\s+)?(?:spectrophotometer|spectrometer|chromatograph|microscope|potentiostat|calorimeter|furnace|centrifuge|controller|analyzer)\b")
_EN_EQ={a:tuple(b.split("/"))for a,b in(x.split(":")for x in"spectrophotometer:分光光度计;spectrometer:光谱仪/质谱仪;chromatograph:色谱仪;microscope:显微镜/电镜;centrifuge:离心机;incubator:培养箱;bioreactor:生物反应器/发酵罐;autoclave:高压釜;reactor:反应器/反应釜;furnace:管式炉;condenser:冷凝器;pump:泵;valve:阀;cylinder:气瓶;tank:储罐;column:色谱柱;filter:过滤器;mixer:混合器;separator:分离器;detector:检测器;sensor:传感器;potentiostat:恒电位仪;electrolyzer:电解槽;membrane:膜;laser:激光器;mitochondria:线粒体;nucleus:细胞核;receptor:受体;kinase:激酶".split(";"))}
_ZH_EQ={}
[_ZH_EQ.setdefault(z,[]).append(k)for k,vs in _EN_EQ.items()for z in vs]
_DEQ=tuple(_E(_G(_B(_EN_EQ)+_B(_ZH_EQ)+"HPLC GC-MS LC-MS GC NMR XRD XPS SEM TEM AFM FTIR Raman UV-Vis TGA DSC PCR qPCR ELISA MFC PID".split())))
def quantities_in(tx):
 t=_C(tx or"").replace("µ","μ").replace("Ω","Ω");ms=_B(DIM_RE.finditer(t));sp=[m.span()for m in ms];return[m[0]for m in ms]+[m[0]for m in QTY_RE.finditer(t)if not any(a<=m.start()<b for a,b in sp)]
def _scan(u,vn="",vsq="",un=None):
 no,eo,qd,qp=[],[],[],[];sn,se,sq=_G(),_G(),_G();fl=_F(vn or vsq or un is not None)
 for x in _E((x for x in u.sentences()if x["kind"]in(_q1,"text","pdf","data")and section_rank(x)<9),key=section_rank):
  rt,tn=x["text"],_gl(x["text"])
  for rx in(_STD,_MOD,_BRN):
   for m in rx.finditer(rt):
    k=squeeze(m[0])
    if k and(not fl or k not in vsq)and k not in sn:sn.add(k);no.append("%s (%s)"%(m[0],x["id"]))
  for raw_t in _DEQ:
   tm=norm(raw_t)
   if not tm or tm in se:continue
   if fl and((_tm(tm,vn,1)or any(z in vn for z in _EN_EQ.get(tm,())))if _rs(r"[a-z]",tm)else(tm in vn or any(_tm(e,vn,1)for e in _ZH_EQ.get(tm,())))):continue
   if(_F(_rs(r"(?<![A-Za-z])%s(?![A-Za-z0-9])"%re.escape(raw_t),rt))if raw_t.isupper()and _D(raw_t)<6 else(_tm(tm,tn,1)if _rs(r"[a-z]",tm)else tm in tn)):se.add(tm);eo.append((tm,"%s (%s)"%(raw_t,x["id"])))
  for tk in quantities_in(rt):
   tkn,ns=norm(tk),_G(numbers_in(tk))
   if not ns or(un is not None and ns&un)or tkn in sq:continue
   if tkn.endswith("%")and not _rs(r"(?:wt|vol)\s*%$",tkn):
    ix=rt.find(tk.strip())
    if _rm(r"^99(?:\.9+)?\s*%$",tkn)or _PUR.search(rt[max(0,ix-25):ix+_D(tk)+25]):continue
    sq.add(tkn);qp.append("%s (%s)"%(tk.strip(),x["id"]))
   else:sq.add(tkn);qd.append("%s (%s)"%(tk.strip(),x["id"]))
 return no,eo,qd+qp
def candidate_entities(u,limit=25):
 nm,eq,_=_scan(u);nb=norm(" ".join(nm[:limit]));return(nm[:10]+[s for t,s in eq if t not in nb][:max(0,limit-10)]+nm[10:])[:limit]
_FN=_R(r"\b[\w.\-]+\.(?:csv|tsv|xlsx?|json|svg|png|pdf|tiff?|eps|jpe?g|md|txt|ya?ml)\b",re.I);_CF=_R(r"\b(?:flow|process|gantt)\s*charts?|\bmicroscop\w*|\bmicrographs?|\b(?:fluorescence|confocal)\s+imag\w*|流程图|显微镜|显微成像",re.I)
CHART_TASK_RE=_R(r"\b(?:(?:bar|line|grouped\s+bar|stacked\s+bar|data|quantitative|scatter|box|violin|x-y)\s*(?:chart|plot|graph)s?|heat\s*maps?|histograms?|error[\s\-]*bar\s*(?:chart|plot)s?|plot\s+(?:the\s+)?(?:[a-z0-9\-]+\s+){0,2}(?:data|results|values|curves?|kinetics|time[\s\-]*course|dose[\s\-]*response|calibration|survival|table|series|trends?)|(?:chart|graph)\s+of)\b|柱状图|条形图|折线图|散点图|箱线图|热图|直方图|数据图|定量图|曲线图|统计图表|数据图表|绘制.*(?:曲线|柱状|折线|散点|热图|统计图表|数据图表)",re.I)
_XG=_R(r"\b(?:also\s+(?:generate|create|draw|build)\s+(?:a\s+)?(?:new\s+|second\s+|additional\s+)?(?:figure|diagram|schematic|svg)|(?:second|two)\s+(?:distinct\s+)?(?:figures?|svgs?)|additional\s+(?:figure|diagram|schematic))\b|另绘|同时生成新图|并绘制新图|两张图",re.I)
_NF=_R(r"(?:\.(?:json|md|txt|csv|tsv|ya?ml|log)$|\b(?:before[_\-\s]*after|visual[_\-\s]*diff|diff[_\-\s]*img|comparison|changelog|change[_\-\s]*log|review|report|manifest|metadata|audit|summary|provenance|resources)\b)",re.I);_RXE=_R(r"\.(?:png|pdf|tiff?|eps|jpe?g)$",re.I)
_FD=_R(r"^(?:(?:png|pdf|svg|eps|tiff?|jpe?g)\s*(?:and|&|/|or|,|与|和)\s*)*(?:png|pdf|eps|tiff?|jpe?g)\s*(?:exports?|outputs?|files?|render|preview|导出|输出)?$",re.I);_NR=_R(r"^(?:n/?r|n/?a|nd|n\.d\.|not\s+reported|missing|none|null|nan|—|--|-)$",re.I);_ST=lambda n:_ru(r"[^\w\-]+","_",_op.splitext(_op.basename(_C(n or"")))[0]).strip("_")or"figure"
def _wodel(u):
 gs,od,sn={},[],[]
 for x in u.units:
  if x["kind"]!=_q0:continue
  tx=_s(x.get("text"));m=_rs(r"^(.*?/(?:deliverables|figures|figure_deliverables))/(\d+)(?:/(.+))?$",x["id"],re.I)
  if m and tx:gk=(m[1].lower(),_H(m[2]));gs.setdefault(gk,{})[(m[3]or"_text").lower()]=tx;gk in od or od.append(gk)
  elif tx and _D(tx)<=80 and _rs(r"/(?:output_filename|figure_name|svg_filename|(?:deliverable|figure|output)/(?:name|file|filename|svg|path))$",x["id"],re.I):sn.append(tx)
 fc,nms,svs=0,[],_G()
 for gk in od:
  g=gs[gk];ch=next((g[k]for k in("filename","file","output_file","svg","path","name","stem")if g.get(k)and _D(g[k])<=80 and"\n"not in g[k]),None)
  if ch and ch not in nms:nms.append(ch)
  gt=_lo(g.get("type"))
  if _G(g)=={"_text"}:
   t=g["_text"]
   if not(_FD.match(t)or _NF.search(t)or _RXE.search(t)):t.lower().endswith(".svg")and svs.add(_ST(t).lower());fc+=1
  elif gt not in("report","json","manifest","metadata",_z2,"log","changelog","diff","before_after","comparison","preview","export","raster","pdf","png")and not(ch and _NF.search(ch)):
   if gt in("figure","svg","diagram","schematic","chart","editable_source")or(ch and ch.lower().endswith(".svg")):ch and svs.add(_ST(ch).lower());fc+=1
   elif ch and not _RXE.search(ch):fc+=1
 [nms.append(x)for x in sn if x not in nms]
 return max(fc,_D(svs)),nms
def detect_modes(u):
 wa=" ".join([x["text"]for x in u.units if x["kind"]in(_q0,"task","case")]+[u.task_text]);wt=_CF.sub(" ",_FN.sub(" ",wa));nt=[r for r in u.data_files if any(numbers_in(x.get("text",""))for x in u.units if x["kind"]=="data"and x.get(_z27)==r and not x["id"].endswith(_q13))]
 fc,dl=_wodel(u);wc=_F(nt and CHART_TASK_RE.search(wt));svs=_B(u.supplied_svgs);fdl=[d for d in dl if not _NF.search(d)and not _RXE.search(d)];ec,ms=max(fc,_D({_ST(d).lower()for d in fdl if d.lower().endswith(".svg")})),[]
 svs and ms.append("edit-svg");wc and ms.append("chart")
 if svs:
  if ec>_D(svs)+_H(wc)or(_XG.search(wt)and not(wc and ec<=_D(svs)+1)):ms.append("generate")
 elif not wc or max(fc,_D(fdl))>max(1,_D(nt))or any(k in norm(wt)for k in("apparatus","pathway","mechanism","route","roadmap","装置","通路","技术路线")):ms.append("generate")
 cds=candidate_entities(u,25);ss={_ST(p).lower()for p in svs};cps=[{"name":st,"entities_est":_D(cds),"split":True,"parts":["%s.part1.svg"%st,"%s.part2.svg"%st],"hint":"split %s.part1.svg + %s.part2.svg, <=12KB/160L"%(st,st)}for st in([_ST(d)for d in fdl if _ST(d).lower()not in ss]or["figure"])[:4]]if"generate"in ms and _D(cds)>12 else[]
 return{"modes":ms,"mode_str":" + ".join(ms),_q3:dl,_z16:svs,_z4:_B(u.supplied_rasters),"data_files":_B(u.data_files),"numeric_data_files":nt,"chunk_plans":cps,_q14:cds}
def auto_reqs(u,delivs):
 by=[_C(d)for d in as_list(delivs)if _s(d)];rs=[{"id":"R%d"%i,"from":x["id"],"text":short(x["text"],120),_q12:"met"if by else"partly","by":by[:4]}for i,x in _Z([x for x in u.units if x.get("kind")==_q0 and is_requirement_leaf(x)][:20],1)]
 if rs:return rs
 ts=[x for x in u.units if x.get("kind")=="task"];return[{"id":"R1","from":ts[0]["id"],"text":short(ts[0]["text"],120),_q12:"met"if by else"partly","by":by[:4]}]if ts else[{"id":"R%d"%i,"from":None,"text":"Deliver "+d,_q12:"met","by":[d]}for i,d in _Z(by[:8],1)]
_DSTOP=_G("figure figures diagram schematic chart plot graph draw edit create generate deliver deliverable export output input file files editable source svg png pdf json csv xlsx paper article report table caption label text font color layout style panel section requirement workorder task case status complete partial check review audit trace map content change record exception must should need include show using used based from with into about each both main only also system process method methods study work data result results value unit part step stage flow direction apparatus route pathway mechanism experimental experiment setup procedure material format name title type kind width height that this these those have were been will would could their there where which when than then more most some such other same first second given provided supplied without".split())
def write_source_digest(paths,u,limit_bytes=65536):
 paths.ensure();dp,ca,dm=paths.digest_txt,max(4096,_H(limit_bytes or 65536)),detect_modes(u);out,us=[],[0]
 def add(s,cap=ca):
  rw=s.rstrip()+"\n";sz=_D(rw.encode())
  if us[0]+sz>cap:return 0
  out.append(rw);us[0]+=sz;return 1
 add("# TRACEFIG SOURCE DIGEST (v%s)\ncase_id: %s\nmode: %s"%(VERSION,u.case_id,dm["mode_str"]))
 dm[_q3]and add("deliverable_names: "+", ".join(dm[_q3][:12]))
 cf=(u.contract or{}).get(_z24)or[];add("output_contract: "+(", ".join(f["name"]+("[path=%s]"%(f.get(_z12)or"file")if f.get("shape")=="path"else"")for f in cf)or"(none)"))
 (u.contract or{}).get(_q4)and add("status_words: "+"|".join(u.contract[_q4]))
 u.warnings and add("warnings: "+"; ".join(u.warnings[:6]))
 [add("chunk_plan: %s (%d) -> %s"%(c["name"],c["entities_est"],c["hint"]))for c in dm["chunk_plans"][:4]]
 for hd,kd,sh in(("## TASK","task",min(6000,ca//8)),("## WORKORDER",_q0,min(8000,ca//6))):
  rs=[x for x in u.units if x["kind"]==kd]
  if rs:
   add("\n"+hd);sc=min(ca-1024,us[0]+sh)
   for i,x in _Z(rs):
    if not add("[%s] %s"%(x["id"],x["text"]),sc):add("... (%d more)"%(_D(rs)-i));break
 add("\n## SUPPLIED ARTIFACTS")
 for e in u.files[:40]:
  r,k=e["path"],e.get("kind")
  if k==_z19:add("- SVG: %s (%d B; %s)"%(r,e[_z0],e.get("note","")),ca-1024)
  elif k=="data":
   du=[x for x in u.units if x["kind"]=="data"and x.get(_z27)==r];hd=next((x["text"]for x in du if x["id"].endswith(_q13)),"")
   nrs=[x["id"].split("#",1)[-1]for x in du if any(_NR.match(p.split("=",1)[1].strip())for p in x["text"].split(";")if"="in p)][:5]
   add("- DATA: %s (%d B, %d rows%s%s)"%(r,e[_z0],sum(not x["id"].endswith(_q13)for x in du),"; hdr: "+hd[:120]if hd else"","; N/R: "+",".join(nrs)if nrs else""),ca-1024)
  elif k==_z14:add("- RASTER: %s (%d B; cite art:%s)"%(r,e[_z0],r),ca-1024)
  elif k in(_q1,"text","pdf"):add("- SOURCE (%s): %s (%d B)"%(k,r,e[_z0]),ca-1024)
 dm[_q14]and add("\n## CANDIDATES\nentities: "+"; ".join(dm[_q14][:24]),ca-1024)
 ps={x[_q5]for x in u.units if x.get(_q5)};lv=[x for x in u.units if x["kind"]in(_q1,"text","pdf","data","art")and x["id"]not in ps]
 add("\n## SOURCE UNITS (%d leaf units; cite [UNIT_ID] in data-s)"%_D(lv))
 nr,ro=[],0
 for i,x in _Z(lv):
  sc=x.get(_q10)or((u.by_id(x[_q5])or{}).get(_q10)if x.get(_q5)else"")or"";tx=_ws(x.get("text"));rk=section_rank({"kind":x["kind"],_q10:sc,"text":tx,_q2:x.get(_q2)})
  if rk>=9:ro+=1
  else:nr.append([i,x,sc,tx,rk,5])
 lw=[x[3].lower()for x in nr];tb=" ".join(x["text"]for x in u.units if x["kind"]in("task",_q0));rkw={t.lower().strip("-")for t in _rf(r"[A-Za-z][A-Za-z0-9\-]{3,}",tb)if t.lower().strip("-")not in _DSTOP}|{t for t in _rf(r"[\u4e00-\u9fff]{2,5}",tb)if t not in("实验装置","技术路线","示意图","流程图")};cdf=max(3,_H(.25*_D(lw)))if lw else 0
 kws=[rx for kw in _E(rkw)for rx in(_R(r"(?<![a-z0-9])%s(?![a-z0-9])"%re.escape(kw))if _rs(r"[a-z]",kw)else _R(re.escape(kw)),)if 0<sum(_F(rx.search(t))for t in lw)<=cdf]
 for it in nr:
  _,x,sc,tx,rk,_=it;it[5]=1 if(x["kind"]in("data","art")or is_caption_section(sc)or is_caption_text(tx))else(2 if rk==0 else(3 if kws and any(rx.search(tx.lower())for rx in kws)else(4 if rk==2 else 5)))
 bc=max(us[0]+256,ca-240);fit=us[0]+sum(_D(("[%s] %s\n"%(x[1]["id"],x[3])).encode())+12 for x in nr)<=bc;od=nr if fit else _E(nr,key=lambda x:(x[5],x[5]==1 and x[1]["kind"]=="data"and not x[1]["id"].endswith(_q13),x[0]));dc=_H((bc-us[0])*.3)if not fit and any(x[4]==0 for x in nr)else bc-us[0];sh=lo_=du_=0;ls_=None;df=[]
 for pos,it in _Z(od):
  _,x,sc,tx,_,t_=it;idr=t_==1 and x["kind"]=="data"and not x["id"].endswith(_q13)
  ln,hd="[%s] %s"%(x["id"],tx),("### "+sc if sc and sc!=ls_ else None)
  nd=_D((ln+"\n").encode())+(_D((hd+"\n").encode())if hd else 0)
  if idr and du_+nd>dc:df.append(it);continue
  if us[0]+nd>bc:lo_+=_D(od)-pos;break
  if hd:add(hd,bc);ls_=sc
  add(ln,bc);sh+=1;du_+=nd if idr else 0
 for pos,it in _Z(df):
  if not add("[%s] %s"%(it[1]["id"],it[3]),bc):lo_+=_D(df)-pos;break
  sh+=1
 ro and add("[omitted %d reference/acknowledgment units; inspect with ingest --grep]"%ro,ca)
 lo_ and add("[truncated: omitted %d lower-priority units; inspect with ingest --grep]"%lo_,ca)
 bd="".join(out);write_text(dp,bd);return{"path":dp,_z0:_D(bd.encode()),"shown":sh,"total":_D(lv),"omitted":ro+lo_,"ref_omitted":ro,"low_omitted":lo_,"mode":dm["mode_str"],_q3:dm[_q3]}
_hid=lambda e:_lo(e.get("display"))=="none"or _lo(e.get("visibility"))==_z5 or _F(_rs(r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\b",e.get(_z28)or"",re.I))
def _fspx(el):
 v=_s(el.get("font-size"))or next((m[1]for m in re.finditer(r"(?:^|;)\s*font-size\s*:\s*([^;!\s]+)",el.get(_z28)or"",re.I)),"");m=_rm(r"^(\d+(?:\.\d+)?)(px|pt|)?$",v.lower())if v else None;return _Y(m[1])*(96./72. if m[2]=="pt"else 1.)if m else None
def _nldy(dy):
 m=_rm(r"^\+?(\d+(?:\.\d+)?)(em|px|pt|mm|%)?$",dy.lower())if dy else None;return _F(m and((m[2]=="em"and _Y(m[1])>=.7)or(m[2]=="%"and _Y(m[1])>=70.)or(m[2]=="mm"and _Y(m[1])>=1.5)or((m[2]or"")in("","px","pt")and _Y(m[1])>=5.)))
def _vis_text(el,_top=1):
 ps,pfs,ptsp,psml=([el.text]if el.text else[]),_fspx(el),0,0
 for c in el:
  if _hid(c)or _lt(c)in("desc",_z3,"metadata"):continue
  sb,ist,dy,bs,st=_vis_text(c,0),_lt(c)=="tspan",_s(c.get("dy")),_lo(c.get("baseline-shift")),_lo(c.get(_z28)).replace(" ","");sub,sup=(bs=="sub"or"baseline-shift:sub"in st),(bs in("super","sup")or"baseline-shift:sup"in st or(dy.startswith("-")and c.get("x")is None));nl=(c.get("x")is not None or c.get("y")is not None or _nldy(dy));cfs=_fspx(c)
  sml=sub or sup or _F(pfs and cfs and cfs<.78*pfs and not nl)
  if sb:
   pv="".join(ps)
   if sup and((_rs(r"(?:^|[^\d])10$",pv.rstrip())and _rm(r"^[-+−]?\d+$",sb.strip()))or(_rs(r"[A-Za-zμµΩ]$",pv)and _rm(r"^[-+−]?[1-9]$",sb.strip()))):ps.append("^"+sb.strip().replace("−","-"))
   elif pv and not pv[-1].isspace()and not sb[0].isspace()and not(sub or sup)and(nl or(ptsp and ist and not(sml or psml)and pv[-1].isalnum()and sb[0].isalnum())):ps.append(" "+sb)
   else:ps.append(sb)
  if c.tail:
   tl,pv=c.tail,"".join(ps);ps.append((" "+tl)if(pv and not pv[-1].isspace()and not tl[0].isspace()and not(sub or sup)and _rs(r"(?:^|\s)(?:[1-9]|[12]\d|30)\.(?:[1-9]|[12]\d|30)$",pv)and tl[0].isdigit())else tl);ptsp=psml=0
  elif sb:ptsp,psml=ist,sml
 rw="".join(ps);return _ws(rw)if _top else _ru(r"[\r\n\t]+"," ",rw)
def parse_native_svg(svg_text,units=None):
 rw=_C(svg_text or"");o={"ok":False,"error":None,"root":{},"layers":[],_q6:[],"edges":[],_z25:[],"descs":[],_z18:[],"polygons":0,"arc_cmds":0,_z11:[],"has_xmlns":False,"referenced_markers":_G(),"defined_markers":_G(),"raw_bytes":_D(rw.encode())}
 if not rw.strip():o["error"]="empty SVG";return o
 try:rt=ET.fromstring(rw.encode())
 except Exception as e:
  o["error"]="%s: %s"%(type(e).__name__,_C(e)[:60]);cl=_ru(r"<(defs|style|script)\b[^>]*>[\s\S]*?</\1>"," ",rw,flags=re.I);o[_z25]=[x for m in _rf(r"<text\b[^>]*>([\s\S]*?)</text>",cl,re.I)for x in(_ws(_ru(_z9,"",m)),)if x];o["polygons"]=_D(_rf(r"<polygon\b",rw,re.I));o["has_xmlns"]="http://www.w3.org/2000/svg"in rw[:400];return o
 if _lt(rt)!="svg":o["error"]="root=<%s>"%_lt(rt);return o
 o.update(ok=True,has_xmlns=rt.tag=="{http://www.w3.org/2000/svg}svg",root={k.split("}")[-1]:v for k,v in rt.attrib.items()});sk,eks=_G("defs style script marker clipPath mask pattern symbol".split()),_G(EDGE_KINDS)|_G(_EA);gtx=lambda g:_ws(" ".join(_vis_text(c)for c in g.iter()if _lt(c)=="text"and not _hid(c)));tpos,rbox=[],[]
 def _pf(v):
  try:return _Y(_C(v or"").split()[0])
  except Exception:return None
 def w(e,idf,hd,ly,dp,ine):
  tg,ei,g=_lt(e),e.get("id")or"",e.get;hd=hd or _hid(e);idf=idf or tg in sk
  if tg=="marker"and ei:o["defined_markers"].add(ei)
  if not hd:
   [o["referenced_markers"].update(_rf(r"url\(\s*['\"]?#([^)'\"\s]+)['\"]?\s*\)",g(ak)))for ak in("marker-end","marker-start","marker-mid",_z28)if g(ak)]
   if tg=="polygon":o["polygons"]+=1
   elif tg=="path"and g("d"):o["arc_cmds"]+=_D(_rf(r"[Aa]",g("d")))
   elif tg=="image":[o[_z11].append(h)for ak in("href","{http://www.w3.org/1999/xlink}href")for h in(_s(g(ak)),)if _rm(r"^(?:file|https?|javascript):",h,re.I)and h not in o[_z11]]
  if tg=="desc":dt=_ws("".join(e.itertext()));dt and o["descs"].append(dt);return
  nl=ei if tg=="g"and not idf and ei and(ei.startswith("layer-")or dp==1)else ly
  if nl!=ly and nl not in o["layers"]:o["layers"].append(nl)
  nine=ine
  if not idf and not hd:
   lg=_s(g("data-legend"));lg and lg not in o[_z18]and o[_z18].append(lg)
   df,dt_,dk,di,ds,dst=g("data-from"),g("data-to"),_lo(g("data-kind")),g("data-id"),_s(g("data-s")),g("data-step");mm=_rs(r"marker-end\s*:\s*([^;]+)",g(_z28)or"",re.I);me_=g("marker-end")or(mm[1].strip()if mm else None)
   if df not in(None,"")or dt_ not in(None,"")or(tg in("path","line","polyline")and(dk in eks or(nl in("layer-pipes","layer-edges")and(me_ or ds)))):o["edges"].append({"id":di or ei or"E%02d"%(_D(o["edges"])+1),"from":_s(df)or None,"to":_s(dt_)or None,"kind":_ek(dk)if dk else"sequence","s":ds,_z8:_uids(ds),_z1:_s(g("data-label"))or(gtx(e)if tg=="g"else""),"marker":_lo(g("data-marker"))or None,"marker_end":me_,"open_start":g("data-open-start")=="1","open_end":g("data-open-end")=="1","layer":nl})
   elif tg=="g"and(di not in(None,"")or ds or dst not in(None,"")):
    tx=_s(g("data-label"))or gtx(e);ni=di or ei or"N%02d"%(_D(o[_q6])+1);o[_q6].append({"id":ni,"s":ds,_z8:_uids(ds),"step":_s(dst)or None,"text":tx,_z1:tx or ni,"has_desc":any(_lt(c)=="desc"and _ws("".join(c.itertext()))for c in e),"layer":nl,"kind":dk or None,_z17:_s(g("data-panel"))});nine=1
   elif not ine and nl=="layer-apparatus"and tg in("rect","circle","ellipse")and(di not in(None,"")or ds or dst not in(None,"")):
    ni=di or ei or"N%02d"%(_D(o[_q6])+1);tx=_s(g("data-label"));ent={"id":ni,"s":ds,_z8:_uids(ds),"step":_s(dst)or None,"text":tx,_z1:tx or ni,"has_desc":any(_lt(c)=="desc"and _ws("".join(c.itertext()))for c in e),"layer":nl,"kind":dk or None,_z17:_s(g("data-panel"))};o[_q6].append(ent)
    if tg=="rect"and not tx:
     rx,ry,rw,rh=_pf(g("x")),_pf(g("y")),_pf(g("width")),_pf(g("height"))
     if None not in(rx,ry,rw,rh)and rw>0 and rh>0:rbox.append((ent,rx,ry,rx+rw,ry+rh))
   if tg in("text","flowPara"):
    tx=_vis_text(e)
    if tx:
     o[_z25].append(tx);txx,txy=_pf(g("x")),_pf(g("y"))
     if txx is not None and txy is not None:tpos.append((txx,txy,tx))
     if not idf and not hd and not ine and tg=="text"and di not in(None,"")and ds:o[_q6].append({"id":di,"s":ds,_z8:_uids(ds),"step":_s(dst)or None,"text":tx,_z1:tx,"has_desc":False,"layer":nl,"kind":dk or None,_z17:_s(g("data-panel"))})
    return
  [w(c,idf,hd,nl,dp+1,nine)for c in e]
 w(rt,0,0,"",0,0)
 for ent,x0,y0,x1,y1 in rbox:
  ms=[tx for x,y,tx in tpos if x0-4<=x<=x1+4 and y0-2<=y<=y1+10]
  if ms:ent["text"]=ent[_z1]=_ws(" ".join(ms))
 return o
def extract_svg_text(st):
 if _is(st,(_B,tuple)):v,d=[],[];[(v.extend(a),d.extend(b))for s in st for a,b in[extract_svg_text(s)]];return v,d
 m=parse_native_svg(st);return m[_z25],m["descs"]
_MKC={"":"#0f172a","blue":"#1d4ed8","teal":"#0f766e","red":"#b91c1c","amber":"#b45309","green":"#15803d","purple":"#6d28d9","slate":"#334155","gray":"#64748b","orange":"#c2410c"}
_MKS={"arrow":("10 10",8.5,5,6.5,6.5,"auto-start-reverse",'<path d="M1 1.5L9 5L1 8.5L2.8 5Z" fill="%s"/>'),"tbar":("6 14",3,7,5,10,"auto",'<path d="M2 1H4V13H2Z" fill="%s"/>'),"circle":("10 10",5,5,5.5,5.5,"auto",'<circle cx="5" cy="5" r="3.4" fill="#ffffff" stroke="%s" stroke-width="1.8"/>'),"diamond":("10 10",8,5,6.5,6.5,"auto",'<path d="M1 5L5 1.5L9 5L5 8.5Z" fill="%s"/>')}
_MKR=_R(r"^mk-(arrow|tbar|circle|diamond)(?:-(blue|teal|red|amber|green|purple|slate|gray|orange))?$");_XTOK=_R(r"<!--[\s\S]*?-->|<!\[CDATA\[[\s\S]*?\]\]>|<\?[\s\S]*?\?>|</?[^>]+?>");_ESUB=_C.maketrans("0123456789+-",u"\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089\u208a\u208b")
_ESUP=_C.maketrans("0123456789+-",u"\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207a\u207b")
_ECHEM=re.compile(r"(?<![A-Za-z0-9_/.:-])("+"|".join(_E((re.escape(k)for k in"H2SO4 H2O2 H2O SO2 SO3 O2 O3 N2 CO2 CH4 C2H4 C2H6 C2H2 C3H6 C3H8 H2 NH3 NO2 NO3 N2O H2S H3PO4 HNO3 TiO2 SiO2 Al2O3 Fe2O3 Fe3O4 CeO2 MnO2 Bi2WO6 BiVO4 Bi2O3 WO3 g-C3N4 Cu2O CuO ZnO V2O5 MoS2 CaCO3 Na2CO3 Na2SO4 K2CO3 KHCO3 KH2PO4 K2HPO4 MgSO4 CaCl2 C6H12O6 CH3OH C2H5OH Na2HPO4 NaH2PO4 NH4Cl Ca(OH)2 LiPF6 LiFePO4 OD600 A700 A600 A595 A540 A450 A280".split()),key=_D,reverse=True))+r")(?![A-Za-z0-9_])")
_ESCI=re.compile(r"(?<![A-WYZa-wyz0-9])10\^([-+]?\d+)(?![A-Za-z0-9])");_EDDCT=re.compile(r"(?<![A-Za-z0-9])2\^\s*[-−]\s*(?:ΔΔ|dd)Ct\b");_ESCIE=re.compile(r"(?<![A-Za-z0-9_.])(\d+(?:\.\d+)?)[eE]([+-]?)(\d{1,3})(?![A-Za-z0-9_])");_EUNIT_C=re.compile(r"(?<![A-Za-z0-9_.])(-?\d+(?:\.\d+)?)\s+C(?=$|[\s,;)）\]/])")
_EUNIT_U=re.compile(r"(?<=\d)(\s*)u([gLMm])(?=$|[\s,;)）\]/\-])");_ESP=[tuple(x.split(":"))for x in"Pichia:pastoris Komagataella:phaffii Escherichia:coli Saccharomyces:cerevisiae Bacillus:subtilis Arabidopsis:thaliana Homo:sapiens Mus:musculus Staphylococcus:aureus Pseudomonas:aeruginosa".split()]
_EITL=re.compile(r"(?<![A-Za-z])("+"|".join([g+r"\s+"+s for g,s in _ESP]+[r"%s\.\s?%s"%(g[0],s)for g,s in _ESP]+[r"in\s+vitro",r"in\s+vivo",r"in\s+situ",r"in\s+silico",r"ex\s+vivo",r"de\s+novo",r"operando"])+r")(?![A-Za-z])");_EURL=re.compile(r"https?://|doi:\s*10\.|[\w.-]+\.(?:svg|pdf|png|csv|xlsx|json|md)\b",re.I)
_DESC_TAGS=frozenset(("g","rect","path","circle","ellipse","line","polyline"))
_RED_STK=re.compile(r"(?:stroke\s*[:=]\s*[\"']?\s*(?:#(?:b91c1c|dc2626|ef4444|991b1b|cc0000|c00)|red)\b|\bdata-kind\s*=\s*[\"']inhibit[\"'])",re.I)
def _fmt_svg_text_run(seg,in_italic=False):
 if not seg or not seg.strip()or _EURL.search(seg):return seg
 s=seg.replace("+/-",u"\u00b1");s=_ECHEM.sub(lambda m:re.sub(r"\d+",lambda d:d.group(0).translate(_ESUB),m.group(1)),s);s=_ESCI.sub(lambda m:"10"+m.group(1).translate(_ESUP),s);s=_EDDCT.sub('2<tspan baseline-shift="super" font-size="72%">\u2212\u0394\u0394Ct</tspan>',s)
 s=_ESCIE.sub(lambda m:(m.group(1)+u"\u00d710"+(("-"if m.group(2)=="-"else"")+m.group(3)).translate(_ESUP))if(m.group(2)=="-"or _H(m.group(3))>=2)else m.group(0),s);s=_EUNIT_C.sub(lambda m:(m.group(1)+u" \u00b0C")if(-273.15<=_Y(m.group(1))<=2000.)else m.group(0),s);s=_EUNIT_U.sub(lambda m:m.group(1)+u"\u00b5"+m.group(2),s)
 if not in_italic and _EITL.search(s):s=_EITL.sub(lambda m:'<tspan font-style="italic">%s</tspan>'%m.group(1),s)
 return s
def _norm_svg_root_mm(svg_s):
 sm=_rs(r"<svg\b([^>]*)>",svg_s)
 if not sm:return svg_s
 attrs=sm[1];mv=_rs(r'\bviewBox\s*=\s*["\']\s*[-+]?(?:\d+\.?\d*|\.\d+)[\s,]+[-+]?(?:\d+\.?\d*|\.\d+)[\s,]+(\d+\.?\d*|\.\d+)[\s,]+(\d+\.?\d*|\.\d+)\s*["\']',attrs)
 if not mv:return svg_s
 vw,vh=_Y(mv[1]),_Y(mv[2])
 if vw<=0 or vh<=0:return svg_s
 fmm=lambda px:("%.2f"%(px*25.4/96.)).rstrip("0").rstrip(".")+"mm";wm,hm=fmm(vw),fmm(vh)
 for k,val,exm in(("width",wm,vw*25.4/96.),("height",hm,vh*25.4/96.)):
  mk=_rs(r'(\b%s\s*=\s*)(["\'])([^"\']*)\2'%k,attrs)
  if mk:
   mm_=re.match(r"^\s*(\d+(?:\.\d+)?)\s*mm\s*$",mk[3],re.I)
   if re.match(r"^\s*\d+(?:\.\d+)?\s*(?:px)?\s*$",mk[3],re.I)or(mm_ and exm*.98<=_Y(mm_[1])<exm):attrs=attrs[:mk.start(3)]+val+attrs[mk.end(3):]
  else:
   attrs=' %s="%s"'%(k,val)+attrs
 return svg_s[:sm.start(1)]+attrs+svg_s[sm.end(1):]
def _upgrade_red_tbar(svg_s):
 def _rep(m):
  tg=m.group(0)
  if"mk-tbar"in tg and _RED_STK.search(tg):return re.sub(r"url\(\s*(['\"]?)#mk-tbar\1\s*\)",r"url(\1#mk-tbar-red\1)",tg)
  return tg
 return re.sub(r"<(?:path|line|polyline)\b[^>]*>",_rep,svg_s)
def _lift_compartment_texts(svg_s):
 mc=_rs(r'<g\b[^>]*\bid\s*=\s*["\']layer-compartments["\'][^>]*>',svg_s);mp=_rs(_q11,svg_s)
 if not mc or not mp or mc.start()>mp.start():return svg_s
 dep,tf_stk,t_start,spans,comp_end=1,[],None,[],None
 for m in _XTOK.finditer(svg_s,mc.end()):
  tk=m[0]
  if tk.startswith(("<!--","<![","<?")):continue
  if tk.startswith("</"):
   tn=tk[2:-1].strip().split()[0].split(":")[-1].lower()
   if tn=="text"and t_start is not None:spans.append((t_start,m.end(),svg_s[t_start:m.end()]));t_start=None
   elif tn=="g":
    dep-=1
    if tf_stk:tf_stk.pop()
    if dep==0:comp_end=m.end();break
  elif not tk.endswith("/>"):
   inn=tk[1:-1].strip();tn=re.split(r"[\s/>]",inn,1)[0].split(":")[-1].lower()if inn else""
   if tn=="g":dep+=1;tf_stk.append(_F(_rs(r"\btransform\s*=",inn)))
   elif tn=="text"and t_start is None and not any(tf_stk):t_start=m.start()
 if not spans or comp_end is None:return svg_s
 cleaned=svg_s
 for st_,en_,_ in _E(spans,reverse=True):cleaned=cleaned[:st_]+cleaned[en_:]
 ml=_rs(r'<g\b[^>]*\bid\s*=\s*["\']layer-labels["\'][^>]*>',cleaned);blk='<g id="layer-compartment-labels">\n  '+"\n  ".join(x[2]for x in spans)+'\n</g>\n'
 if ml:return cleaned[:ml.start()]+blk+cleaned[ml.start():]
 mp2=_rs(_q11,cleaned)
 if not mp2:return svg_s
 pd_=1
 for m in _XTOK.finditer(cleaned,mp2.end()):
  tk=m[0]
  if tk.startswith("</"):
   if tk[2:-1].strip().split()[0].split(":")[-1].lower()=="g":
    pd_-=1
    if pd_==0:return cleaned[:m.end()]+"\n"+blk+cleaned[m.end():]
  elif not tk.endswith("/>")and not tk.startswith(("<!--","<![","<?")):
   inn=tk[1:-1].strip()
   if inn and re.split(r"[\s/>]",inn,1)[0].split(":")[-1].lower()=="g":pd_+=1
 return svg_s
def _split_multi_arrow_paths(svg_s):
 def _rep(m):
  tag=m.group(0)
  if"marker-end"not in tag:return tag
  md=re.search(r'\bd\s*=\s*(["\'])([^"\']+)\1',tag)
  if not md or re.search(r"[Zz]",md.group(2)):return tag
  pts=[p.strip()for p in re.split(r"(?=\bM\s*[+-]?(?:\d|\.))",md.group(2).strip())if p.strip()]
  if _D(pts)<2 or any(not p.startswith("M")for p in pts):return tag
  mi=re.search(_z20,tag);out=[]
  for idx,sub in _Z(pts,1):
   nt=tag[:md.start(2)]+sub+tag[md.end(2):]
   if mi and idx>1:nt=re.sub(_z20,lambda x:'id=%s%s-s%d%s'%(x.group(1),x.group(2),idx,x.group(1)),nt,count=1)
   out.append(nt)
  return"\n".join(out)
 return re.sub(r"<path\b[^>]*/>",_rep,svg_s)
def _enrich_svg_typography(svg_s):
 out,pos,stk=[],0,[]
 for m in _XTOK.finditer(svg_s):
  if m.start()>pos:
   seg=svg_s[pos:m.start()];in_t=any(x[0]in("text","tspan")for x in stk)and not any(x[0]in("desc",_z28,_z3,"script")or x[2]for x in stk);in_it=any(x[1]for x in stk);out.append(_fmt_svg_text_run(seg,in_it)if in_t else seg)
  tk=m.group(0);out.append(tk);pos=m.end()
  if tk.startswith(("<!--","<![","<?")):continue
  if tk.startswith("</"):
   tn=tk[2:-1].strip().split()[0].split(":")[-1].lower()
   for i in range(_D(stk)-1,-1,-1):
    if stk[i][0]==tn:del stk[i:];break
  elif not tk.endswith("/>"):
   inn=tk[1:-1].strip();tn=(re.split(r"[\s/>]",inn,1)[0].split(":")[-1].lower())if inn else"";stk.append((tn,_F(re.search(r'font-style\s*[:=]\s*["\']?\s*italic',inn,re.I)),_F(re.search(r'\bdata-raw\s*=',inn,re.I))))
 if pos<_D(svg_s):out.append(svg_s[pos:])
 return"".join(out)
def enrich_native_svg(svg_text,units=None):
 t,inf=_C(svg_text or""),{"injected_markers":[],"injected_descs":0,_z6:[],"injected_xmlns":False}
 if not t.strip():return t,inf
 if not t.lstrip().startswith("<?xml"):t='<?xml version="1.0" encoding="UTF-8"?>\n'+t.lstrip()
 sm=_rs(r"<svg\b([^>]*)>",t)
 if sm and not _rs(r"\bxmlns\s*=",sm[1]):t=t[:sm.start()]+'<svg xmlns="http://www.w3.org/2000/svg"%s>'%sm[1]+t[sm.end():];inf["injected_xmlns"]=True
 t=_norm_svg_root_mm(t);t=_split_multi_arrow_paths(t);t=_enrich_svg_typography(t);t=_lift_compartment_texts(t);t=_upgrade_red_tbar(t);dfn=_G(_rf(r'<marker\b[^>]*\bid\s*=\s*["\']([^"\']+)["\']',t));am=[]
 for mi in _A.fromkeys(_rf(r"url\(\s*['\"]?#(mk-[a-z-]+)['\"]?\s*\)",t)):
  mm=_MKR.match(mi)
  if mm and mi not in dfn:vb,rx,ry,mw,mh,ori,sh=_MKS[mm[1]];am.append('<marker id="%s" viewBox="0 0 %s" refX="%s" refY="%s" markerWidth="%s" markerHeight="%s" orient="%s">%s</marker>'%(mi,vb,rx,ry,mw,mh,ori,sh%_MKC[mm[2]or""]));inf["injected_markers"].append(mi)
 if am:
  bk="\n  "+"\n  ".join(am)+"\n";de=_rs(r"</defs\s*>",t,re.I);ds=None if de else _rs(r"<defs\b[^>]*/>",t,re.I)
  if de:t=t[:de.start()]+bk+t[de.start():]
  elif ds:t=t[:ds.start()]+"<defs>"+bk+"</defs>"+t[ds.end():]
  else:
   s2=_rs(r"<(?:[A-Za-z_][\w.-]*:)?svg\b[^>]*>",t)
   if s2 and not s2[0].endswith("/>"):t=t[:s2.end()]+"\n<defs>"+bk+"</defs>"+t[s2.end():]
 if units and hasattr(units,"by_id"):
  def _mk_desc(raw_ds):
   ps=[]
   for uid in _uids(raw_ds):
    u=units.by_id(uid)
    if u:ps.append("[%s] %s"%(u["id"],short(u["text"],180)))
    elif uid not in inf[_z6]:inf[_z6].append(uid)
   return"<desc>%s</desc>"%_xe(" | ".join(ps[:3]))if ps else None
  ins,stk=[],[]
  for m in _XTOK.finditer(t):
   tk=m[0]
   if tk.startswith(("<!--","<![","<?")):continue
   if tk.startswith("</"):
    tn=tk[2:-1].strip().split()[0].split(":")[-1].lower()
    for i in range(_D(stk)-1,-1,-1):
     if stk[i][0]==tn:
      cl=stk.pop(i);del stk[i:]
      if cl[1]is not None and not cl[3]:
       ds_=_mk_desc(cl[2])
       if ds_:ins.append((cl[1],cl[1],ds_))
      elif cl[0]=="g"and cl[4]and not cl[3]:
       du=_B(_A.fromkeys(cl[4]))[:18];ds_=_mk_desc(",".join(du))
       if ds_:ins.append((cl[5],cl[5],ds_))
      break
    continue
   sc=tk.endswith("/>");inn=tk[1:-2 if sc else -1].strip()
   if not inn:continue
   raw_tn=re.split(r"[\s/>]",inn,1)[0];tn=raw_tn.split(":")[-1].lower()
   if tn=="desc"and stk and stk[-1][0]in _DESC_TAGS:stk[-1][3]=1
   dm=_rs(r'\bdata-s\s*=\s*(["\'])([^"\']+)\1',inn)if tn in _DESC_TAGS or tn=="text"else None
   if tn=="text":
    if dm and dm[2].strip():
     for anc in reversed(stk):
      if anc[0]=="g":anc[4].extend(_uids(dm[2].strip()));break
    if not sc:stk.append([tn,None,None,0,[],m.end()])
    continue
   if sc:
    if dm and dm[2].strip():
     ds_=_mk_desc(dm[2].strip())
     if ds_:ins.append((m.end()-2,m.end(),">%s</%s>"%(ds_,raw_tn)))
   else:
    stk.append([tn,m.end()if dm and dm[2].strip()else None,dm[2].strip()if dm else None,0,[],m.end()])
  for st_,en_,sn in _E(ins,key=lambda x:x[0],reverse=True):t=t[:st_]+sn+t[en_:]
  inf["injected_descs"]=_D(ins)
 return t,inf
_ORD=_R(r"[(（\[](?:[12]\d|30|0?[1-9])[A-Za-z]?[)）\]]|[①-⑳]");_STP=_R(r"(?:(?:^|\s)(?:step|stage|phase|fig(?:ure)?|table|panel|scheme|eq|ref)\.?\s*s?(?:[12]\d|30|0?[1-9])[a-z]?(?=[\s:.)\-,]|$)|(?:^|\s)s(?:[12]\d|30|[1-9])(?=[\s:.)\-,]|$)|第\s*(?:[12]\d|30|0?[1-9])[a-z]?\s*(?:步|阶段|组)|^\s*(?:[12]\d|30|0?[1-9])[a-z]?\.(?=\s+[A-Za-z\u3400-\u9fff]))",re.I)
_MU0=r"^\s*(?:°\s*c|℃|deg\s*c|u/(?:ml|l|mg|g)\b|[gmk]?pa\b|m?bar\b|atm\b|m?torr\b|psi\b|(?:m|[μu]|n|p)l(?:/(?:min|h|s))?\b|l/(?:min|h|s)\b|(?:m|[μu]|n|p)m\b|cm\b|mm\b|min\b|hrs?\b|(?:m|[μu]|n|p)s\b|(?:m|[μu]|n)?mol\b|(?:k|m|[μu]|n|p)g\b|g/(?:ml|l|kg)\b|(?:wt|vol)?\s*%|rpm\b|sccm\b|[kmμ]v\b|[kmμ]w\b|[mμ]a\b|[gmk]?hz\b|ppm\b|ppb\b|k?da\b|k?m?bp\b|cells?\b|cfu\b|pfu\b|od\b|ev\b|k?j\b|kn\b|k?[Ωω])"
_MUA,_MUA_MULTI=_R(_MU0+r"|^\s*[avwklmngsh]\b",re.I),_R(_MU0+r"|^\s+[avwklmngsh]\b",re.I);_DOT3=_R(r"(?<![\w.])(?:[1-9]|[12]\d|30)(?:\.(?:[1-9]|[12]\d|30)){2}[a-z]?(?![a-z0-9/°%])",re.I);_DOT2=_R(r"^(?:[1-9]|[12]\d|30)\.(?:[1-9]|[12]\d|30)$");_MUB=_R(r"(?:^|[\s(])(ph|od|n\s*=|p\s*[<>=])\s*$",re.I)
_BCHEM=_G("h2o h2o2 co co2 o2 n2 h2 ch4 nh3 no no2 so2 so4 h2so4 naoh nacl fe3o4 tio2 sio2 al2o3 atp adp nad nadh nadph p21 p38 p53 p62 s6k1 4e-bp1 cas9 lc3-i lc3-ii mtorc1 mtorc2 ampk pi3k pi3p pip2 pip3 stat1 stat3 jak1 jak2 ulk1 atg5 atg7 bcl-2 cd4 cd8 il-1 il-2 il-6 il-10 tgf-β1 tnf-α nf-kb nf-κb hif-1α erk1 erk2 smad2 smad3 beclin-1 caspase-3 vps34 rab7 lamp1 od600 2d 3d 96-well".split())
_pck=lambda a:{_lo(x)for i in a or()for x in((v for k in("ids","id",_z12,"values","num","token")for v in as_list(i.get(k)))if _is(i,_A)else[i])if _s(x)}
def b04_ungrounded_in_svg(st,units,allowed_nums=None,acks=None):
 stx=_G()
 if _is(st,(_B,tuple)):txs=[_C(x)for x in st if _s(x)]
 else:
  rw=_C(st or"");txs,_=extract_svg_text(rw)
  try:stx={_s(e.get("data-step"))for e in ET.fromstring(rw.encode()).iter()if e.get("data-step")not in(None,"")}
  except Exception:pass
 if not txs:return[]
 cn=corpus_numbers(units)if units else _G()
 for n in allowed_nums or():cn.add(_Y("%.9g"%abs(_Y(n))))if _is(n,(_H,_Y))and not _is(n,_F)and math.isfinite(n)else(n is not None and cn.update(numbers_in(_C(n))))
 ct=units.corpus_tokens()if units and hasattr(units,"corpus_tokens")else _G(_BCHEM);ak,out,sn=_pck(acks),[],_G()
 for rt in txs:
  tc=_ws(rt)
  if not tc or _rm(r"^\s*(?:[12]\d|30|0?[1-9])(?:\.(?:[1-9]|[12]\d|30)){0,2}[a-z]?\s*$",tc,re.I)or tc in stx:continue
  s=_ru(r"(?<=[A-Za-zμµΩ%])\^\s*[-+]?[1-9](?![0-9])","",_DOT3.sub(" ",_STP.sub(" ",_ORD.sub(" ",_ru(r"\b(?:19\d{2}|20[0-3]\d)[-/]\d{1,2}(?:[-/]\d{1,2})?\b"," ",_ngl(normalize_sci(tc).lower()))))));s=_TALN.sub(lambda m:" "if m[0].lower()in ct else m[0],s)
  s=_ru(r"(?<![\dx×*.])10\s*\^\s*[-+]?\d{1,3}(?![\d.])",lambda m:m[0]if _rs(r"\d\s*[x×*]\s*$",s[:m.start()])else" ",s);s=_ru(r"(?<=[\d\s])[x×*](?=\s*\d)"," x ",_ru(r"([\u3400-\u9fff])(?=\d)",r"\1 ",s))
  for m in NUM_RE.finditer(s):
   tr=m[0].strip();fv=to_float(tr)
   if fv is None:continue
   fa=_Y("%.9g"%abs(fv))
   if fa in cn:continue
   af=s[m.end():m.end()+20];isd=_F(_DOT2.match(tr))
   if isd and _rm(r"^[a-z](?![a-z0-9/°%])",af):continue
   if isd and not s[:m.start()].strip()and _rm(r"^\s+[a-z]\s*(?:[\xb7\u2022\-–—:：/、)]|[\u3400-\u9fff])",af):continue
   ua,ub=(_MUA_MULTI if isd else _MUA).match(af),_MUB.search(s[max(0,m.start()-10):m.start()]);us=ua[0].strip()if ua else(ub[1].strip()if ub else None)
   if isd and us is None:continue
   if us is None and fa==_H(fa)and 1990<=_H(fa)<=2035:continue
   vs=_C(_H(fa))if fa==_H(fa)and fa<1e12 else"%.9g"%fa
   if(vs,us or"")in sn:continue
   sn.add((vs,us or""));ia=_F({vs.lower(),tr.lower(),"b04:"+vs.lower()}&ak)or(us is not None and _F({("%s %s"%(vs,us)).lower(),("%s%s"%(vs,us)).lower()}&ak))
   rec={"code":"B04","rule":"B04","level":"INFO"if ia else(_z13 if us else"WARN"),"id":"B04:"+vs,_z12:vs,"num":fa,"unit":us,"text":short(tc,80),"msg":"ungrounded %s in %r"%(("%s %s"%(vs,us)if us else vs),short(tc,48)),"acked":ia}
   if not ia and us is None:rec["hint"]=True
   out.append(rec)
   if _D(out)>=25:return out
 return out
def not_in_svg(st,u,limit=10):
 v,d=extract_svg_text(st);bl=" ".join(v+d);nm,eq,qa=_scan(u,_gl(bl),squeeze(bl),_G(numbers_in(bl)));nc=min(4,limit);nb=norm(" ".join(nm[:nc]));fe=[s for t,s in eq if t not in nb];ne=min(3,max(0,limit-nc));out=nm[:nc]+fe[:ne]+qa[:max(0,limit-nc-min(ne,_D(fe)))]
 [out.append(x)for x in nm[nc:]+fe[ne:]+qa if x not in out and _D(out)<limit]
 return out[:limit]
_DC=(r"\bfrom\b(?P<x>.{2,80}?)\b(?:to|into|through)\b(?P<y>.{2,80})",r"(?P<x>.{2,80}?)\b(?:fed|passed|pumped|transferred|injected|delivered|directed|routed|supplied|flows?|enters?|activates?|inhibits?|represses?|suppresses?|blocks?|phosphorylates?|catalyzes?|degrades?|induces?|binds?\s+to|followed\s+by)\b(?!\s+by\b)(?:\s+(?:in)?to\b)?(?P<y>.{2,80})",r"(?P<x>.{1,36}?)(?:进入|流向|送入|输送至|通入|激活|抑制|阻断|催化|磷酸化|降解|诱导|结合)(?P<y>.{1,36})")
_RC=(r"(?P<y>[^,;]{2,80}?)\b(?:receives?|received)\b[^,;]{0,30}?\bfrom\b(?P<x>[^,;]{2,80})",r"(?P<y>[^,;]{2,80}?)\b(?:is|are|was|were)\s+(?:activated|inhibited|repressed|suppressed|blocked|phosphorylated|degraded|catalyzed|fed|supplied|heated|cooled|driven)\s+(?:by|from)\b(?P<x>[^,;]{2,80})",r"(?P<y>[^,;]{2,60}?)\b(?:after|following)\b(?P<x>[^,;]{2,60})",r"(?P<y>[^,;，；]{1,36}?)(?:受|被)(?P<x>[^,;，；]{1,24}?)(?:抑制|激活|催化|阻断|降解)",r"(?P<y>[^,;，；]{1,36}?)由(?P<x>[^,;，；]{1,36}?)(?:送入|供应|输送|通入|加热|冷却)")
_NEG=_R(r"\b(?:not|never|without|instead\s+of|cannot|neither)\b|未|不(?!锈钢|同|断|仅)|没有|并非",re.I)
_SIG,_MAT,_OPT=_R(r"\b(?:voltage|current|signal|analog|digital|pwm|ttl|telemetry)\b|信号|电压|电流",re.I),_R(r"\b(?:feed|slurry|steam|vapor|liquid|gas|reagent|solvent|effluent|catalyst|product)\b|进料|物料|液体|气体|溶剂",re.I),_R(r"\b(?:confocal|optical|laser|fluorescence|emission|excitation|photon|beam|pmt|photodiode|ccd|cmos|spectrometer|microscope|lens|mirror|detector|camera|imaging|raman|readout)\b|共聚焦|光学|激光|荧光|光路|成像|探测器",re.I)
_NNL=_G("layer-bg layer-background layer-compartments layer-groups layer-legend layer-title".split());_NNK=_G("bilayer compartment membrane zone panel step_ribbon inset note badge legend title".split())
def _md(t,an,bn):
 for p in _RC+_DC:
  for m in re.finditer(p,t):
   if _NEG.search(t[max(0,m.start()-12):m.end()]):continue
   ax,ay,bx,by=_mentions(an,m["x"]),_mentions(an,m["y"]),_mentions(bn,m["x"]),_mentions(bn,m["y"])
   if ax and by and not(bx or ay):return"forward"
   if bx and ay and not(ax or by):return"reversed"
def direction_verdict(sent,an,bn):
 t=norm(sent);cs=[c.strip()for c in re.split(r"[;；]|\b(?:whereas|while|however|but|although)\b",t,flags=re.I)if c.strip()];return next((_md(c,an,bn)for c in cs if _mentions(an,c)and _mentions(bn,c)),None)if _D(cs)>1 else _md(t,an,bn)
def _sk(e):
 rn=e.get("step")if e.get("step")not in(None,"")else e.get("n");m=_rm(r"^(\d+)(?:\.(\d+))?([A-Za-z])?$",_s(rn))if rn not in(None,"")and not _is(rn,_F)else None;return(_H(m[1]),_H(m[2]or 0),(m[3]or"").lower())if m else None
def check_svg_semantics(meta,units=None):
 if not _is(meta,_A):return[]
 res,done=[],_pck(meta.get("acks")or meta.get("ack"));ents=[e for e in(meta[_q6]if meta.get(_q6)is not None else meta.get("nodes")or())if _is(e,_A)];eds=[e for e in meta.get("edges")or()if _is(e,_A)];isb=_lo(meta.get("kind"))in BIO_FIG_KINDS or any(_ek(e.get("kind")or e.get("type"))in BIO_EDGE_KINDS for e in eds)
 fd=lambda c,l,i,m,sn=None,ht=False:res.append({"code":c,"rule":c,"level":l,"id":i,"msg":m,"sentence":sn,**({"hint":True}if ht else{})})
 bp={};[bp.setdefault(u[_q5],[]).append(u["text"])for u in(getattr(units,"units",())if units else())if u.get(_q5)]
 bi,sl={},{};isn=lambda e:_lo(e.get("layer"))in _NNL or _lo(e.get("kind"))in _NNK
 for i,e in _Z(ents,1):
  ei=_C(e.get("id")or"N%02d"%i);bi[ei]=e
  if ei.lower()in done or isn(e):continue
  lb=norm(e.get("text")or e.get(_z1)or"");lk=(lb,_lo(e.get(_z17)))
  if _D(lb)>1:(fd("B28","WARN",ei,"dup label %r (%s)"%(short(lb,32),sl[lk]))if lk in sl else sl.__setitem__(lk,ei))
 for i,e in _Z(eds,1):
  ei,a,b=_C(e.get("id")or"E%02d"%i),e.get("from")or e.get("a"),e.get("to")or e.get("b")
  if ei.lower()in done or not a or not b or _C(a)not in bi or _C(b)not in bi:continue
  a,b,kd=_C(a),_C(b),_ek(e.get("kind")or e.get("type"));ea,eb=bi[a],bi[b];an,bn=[_C(ea[k])for k in(_z1,"text","name")if ea.get(k)],[_C(eb[k])for k in(_z1,"text","name")if eb.get(k)]
  if kd=="sequence"and _C(ea.get(_z17)or"")==_C(eb.get(_z17)or"")and _sk(ea)and _sk(eb)and _sk(ea)>_sk(eb):fd("B26",_z13,ei,"backward step %s->%s"%(a,b))
  es=[s for k in(_z8,"s","s2","src")for rw in as_list(e.get(k))for uid in _uids(rw)for u in((units.by_id(uid),)if units and hasattr(units,"by_id")else())if u for s in bp.get(u["id"],[u["text"]])];el=_C(e.get(_z1)or"")
  if not _OPT.search(" ".join([el]+an[:1]+bn[:1])):
   if kd==_q1 and _SIG.search(" ".join([el]+es[:2]))and not _MAT.search(el):fd("B28","WARN",ei,"material edge %s carries signal"%ei)
   elif kd=="signal"and _MAT.search(el)and not _SIG.search(el):fd("B28","WARN",ei,"signal edge %s carries material"%ei)
  for s in es:
   if _mentions(an,s)and _mentions(bn,s)and direction_verdict(s,an,bn)=="reversed":fd("B09",_z13,ei,"reversed flow %s: %s->%s"%(ei,short(eb.get(_z1,b),24),short(ea.get(_z1,a),24)),short(s,160));break
 if not isb and not meta.get("allow_cycles"):
  fw,cl={},{}
  for i,e in _Z(eds,1):
   a,b,kd=e.get("from")or e.get("a"),e.get("to")or e.get("b"),_ek(e.get("kind")or e.get("type"))
   if a and b and _C(a)!=_C(b)and kd not in("recycle","signal")and kd not in BIO_EDGE_KINDS:fw.setdefault(_C(a),[]).append((_C(e.get("id")or"E%02d"%i),_C(b)))
  for rt in _E(fw):
   if rt in cl:continue
   cl[rt],st="o",[(rt,iter(fw[rt]))]
   while st:
    nx=next(st[-1][1],None)
    if nx is None:cl[st.pop()[0]]="d"
    elif cl.get(nx[1])=="o"and nx[0].lower()not in done:fd("B27",_z13,nx[0],"non-recycle cycle closed by "+nx[0])
    elif nx[1]not in cl:cl[nx[1]]="o";st.append((nx[1],iter(fw.get(nx[1],()))))
 if _D(bi)>1:
  nd,ua,sb,fs=_G(bi),{},{},_G()
  for e in eds:
   a,b=e.get("from")or e.get("a"),e.get("to")or e.get("b")
   if a and b and _C(a)in nd and _C(b)in nd:ua.setdefault(_C(a),_G()).add(_C(b));ua.setdefault(_C(b),_G()).add(_C(a))
  [sb.setdefault(_C(e.get(_z17)or""),[]).append((_sk(e),ni))for ni,e in bi.items()if _sk(e)is not None]
  def lk(ss):
   for x in ss:
    sn_,q={x},[x]
    while q:
     for nb in ua.get(q.pop(),()):
      if nb in ss and nb!=x:return 1
      if nb not in sn_:sn_.add(nb);q.append(nb)
  for _,sl_ in _E(sb.items()):
   if _D(sl_)>1 and not lk({x for _,x in sl_}):
    oi=[x for _,x in _E(sl_)];fs.update(oi)
    if oi[0].lower()not in done:fd("B31",_z13,oi[0],"unlinked data-step: "+", ".join(oi[:8]))
  if eds and any(e.get("from")or e.get("to")or e.get("a")or e.get("b")for e in eds):
   cn={_C(x)for e in eds for x in(e.get("from")or e.get("a"),e.get("to")or e.get("b"))if x and _C(x)in nd}
   [fd("B30","WARN",ni,"isolated entity %s (%r)"%(ni,short(e.get(_z1,ni),30)),ht=True)for ni,e in bi.items()if not isn(e)and ni not in cn and ni not in fs and ni.lower()not in done]
 return res
