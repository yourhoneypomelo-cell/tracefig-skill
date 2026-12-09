# -*- coding: utf-8 -*-
"""TraceFig-Forge pure-stdlib scientific chart engine (v1.0.0).
Zero matplotlib/polygon/A-arc/gradients/feDropShadow. Python 3.8+ stdlib only."""
import sys;sys.dont_write_bytecode=True
import argparse,csv,hashlib,io,json,math,os,posixpath as _pp,re,zipfile,xml.etree.ElementTree as ET
from xml.sax.saxutils import escape as _E,quoteattr as _Q
try:import tf_ingest as _tfi
except ImportError:_tfi=None

VERSION=CHART_VERSION="1.0.5";PX_PER_MM,PX_PER_PT=96./25.4,96./72.
CHART_TYPES=("bar","grouped_bar","stacked_bar","barh","line","scatter","dual_axis","box","heatmap","subplots")
PAGE_WIDTHS_MM={"single":85.,"double":180.,"slide":254.}
PALETTE=["#0072b2","#c2410c","#0f766e","#9d174d","#6d28d9","#b45309","#334155"]
FOCAL_COLOR,FOCAL_STROKE,MUTED_BAR_COLOR,MUTED_BAR_STROKE,NR_COLOR="#c2410c","#7c2d12","#5b7fa6","#1e3a5f","#9a3412"
MARKERS,DASHES=["o","s","^","D","v"],["","6 3","2 2.5","6 2.5 2 2.5","9 3 2 3"]
_KI,_KA,_KS,_KM,_KG,_KD,_KW,_KB="#0f172a","#334155","#475569","#64748b","#e2e8f0","#1e293b","#ffffff","#f8fafc"
FONT_STACK="Arial, Helvetica, 'Liberation Sans', 'Noto Sans', 'Microsoft YaHei', 'Noto Sans CJK SC', 'DejaVu Sans', sans-serif"
_HSEQ=[(0.,(247,251,255)),(.25,(198,219,239)),(.5,(107,174,214)),(.75,(33,113,181)),(1.,(8,48,107))]
_HDIV=[(0.,(0,114,178)),(.25,(116,173,209)),(.5,(248,250,252)),(.75,(234,138,92)),(1.,(194,65,12))]
MISSING_TOKENS=frozenset(("","n/r","nr","na","n/a","null","none","-",u"\u2014",u"\u2013",u"\u2212","nan","nd","n.d.","not reported"))
_SUPC=u"\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207b\u207a"
_SUP,_SUB=str.maketrans("0123456789-+",_SUPC),str.maketrans("0123456789-+",u"\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089\u208b\u208a")
_SASC,_DASH=dict(zip((ord(c)for c in _SUPC),"0123456789-+")),{ord(c):"-"for c in u"\u2212\u2010\u2011\u2012\u2013\u2014\ufe63\uff0d"}
_SP10,_NPAT,_CJK=re.compile(u"(?<!\\d)10([%s]+)"%_SUPC),r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?",re.compile(u"[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af]")
_NRE,_WTOK=re.compile(_NPAT),re.compile(u"[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af\uff00-\uffef\u3000-\u303f]\\s*|[^\\s\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af\uff00-\uffef\u3000-\u303f]+\\s*")
_SPP=[tuple(x.split(":"))for x in"Pichia:pastoris Komagataella:phaffii Escherichia:coli Saccharomyces:cerevisiae Bacillus:subtilis Arabidopsis:thaliana Homo:sapiens Mus:musculus Staphylococcus:aureus Pseudomonas:aeruginosa".split()]
_ITL=re.compile(r"(?<![A-Za-z])(in vitro|in vivo|in situ|in silico|ex vivo|de novo|operando|et al\.)(?![A-Za-z])",re.I)
_ITB=re.compile(r"(?<![A-Za-z])("+"|".join([g+" "+s for g,s in _SPP]+[r"%s\.\s?%s"%(g[0],s)for g,s in _SPP])+r")(?![A-Za-z])")
_ITS=re.compile(u"(?<![A-Za-z0-9_])([np])(?=\\s*(?:[=<>\\u2264\\u2265]|&lt;|&gt;)\\s*\\d)")
_CHEM=re.compile(r"(?<![A-Za-z0-9_])("+"|".join(sorted((re.escape(k)for k in"H2SO4 H2O2 H2O SO2 SO3 O2 O3 N2 CO2 CH4 C2H4 C2H6 C3H6 C3H8 C4H8 C4H10 H2 NH3 NO2 NO3 N2O NOx SOx H2S H3PO4 HNO3 NaOH CeO2 MnO2 TiO2 SiO2 Al2O3 Fe2O3 Fe3O4 CaCO3 Na2SO4 KH2PO4 K2HPO4 MgSO4 CaCl2 C6H12O6 OD600 IC50 EC50 BiVO4 FeOOH NaCl KCl HCl NaHCO3 NH4Cl CH3OH C2H5OH Ca(OH)2 (NH4)2SO4 LiPF6 LiFePO4 MoS2 g-C3N4 Cu2O ZnO WO3 KHCO3 HCOOH Cl2 NaBH4 D2O CO2RR N2RR NO3RR".split()),key=len,reverse=True))+r"|OD\d{3})(?![A-Za-z0-9_])")
_IONS={k:(b,c)for t in"Fe:2+ Fe:3+ Cu:2+ Ca:2+ Mg:2+ Zn:2+ Al:3+ Mn:2+ Ni:2+ Co:2+ Ce:3+ Ce:4+ H:+ Na:+ K:+ Li:+ NH4:+ OH:- Cl:- NO3:- HCO3:- SO4:2- CO3:2- PO4:3-".split()for b,c in(t.split(":"),)for k in((b+c,b+"^"+c)if len(c)>1 else(b+c,))}
_ION=re.compile(r"(?<![A-Za-z0-9_])("+"|".join(sorted((re.escape(k)for k in _IONS),key=len,reverse=True))+r")(?![A-Za-z0-9_\-])")
_SCI,_R2R=re.compile(r"(?<![A-Za-z0-9_])10\^([-+]?\d+)(?![A-Za-z0-9_])"),re.compile(r"(?<![A-Za-z0-9_])R\^2(?![A-Za-z0-9_])")
_UNI=re.compile(u"(?<![A-Za-z0-9_])(cm|mm|nm|mL|ml|\u00b5L|\u03bcL|uL|mg|\u00b5g|\u03bcg|ug|kg|mol|min|kJ|Pa|atm|bar|m|s|h|L|g|J|W|K)(\\^?)(-?[123])(?![A-Za-z0-9_])")
_AMU,_EXC,_EXD,_DEC=re.compile(r"(?:(?<=\d)|(?<=[\s(/]))u(mol|m|L|g|M|A|V|W)(?![A-Za-z0-9_])"),re.compile(r"\(\s*C\s*\)"),re.compile(r"\bdeg\s*C\b",re.I),re.compile(r"(?<=\d)\s*C(?=$|[\s,;.:：)/\]，；。）])")

def _rtxt(p):
 if _tfi and hasattr(_tfi,"read_text"):return _tfi.read_text(p)
 b=open(p,"rb").read()
 for e in(("utf-16",)if b[:2]in(b"\xff\xfe",b"\xfe\xff")else("utf-8-sig","gb18030","cp1252")):
  try:return b.decode(e)
  except UnicodeError:pass
 return b.decode("latin-1",errors="replace")

def _wtxt(p,s):
 s=s.replace("\r\n","\n").replace("\r","\n")
 if _tfi and hasattr(_tfi,"write_text"):_tfi.write_text(p,s);return
 if os.path.dirname(p):os.makedirs(os.path.dirname(p),exist_ok=True)
 t="%s.tmp%d"%(p,os.getpid());open(t,"w",encoding="utf-8",newline="\n").write(s);os.replace(t,p)

_shab=lambda b:hashlib.sha256(b).hexdigest();_shaf=lambda p:_tfi.sha256(p)if(_tfi and hasattr(_tfi,"sha256"))else _shab(open(p,"rb").read())
_cjk=lambda t:bool(_CJK.search(str(t or"")));_npm=lambda t:str(t or"").replace("+/-",u"\u00b1");_subd=lambda k:re.sub(r"\d+",lambda m:m.group(0).translate(_SUB),k)
_fmt=lambda v:"0"if abs(v)<1e-12 else(lambda s:"0"if s in("","-0")else s)(("%.2f"%v).rstrip("0").rstrip("."))
_isint=lambda v:isinstance(v,int)and not isinstance(v,bool);_ltag=lambda e:e.tag.split("}")[-1]if isinstance(e.tag,str)else""
_tw=lambda t,fp:sum(1.04 if _CJK.match(c)else(.34 if c in" .,;:|!ilI1'`"else(.76 if c in"mwMW@#%"else(.65 if c.isupper()else .56)))for c in str(t or""))*fp
_fl,_cl,_mc,_lg=math.floor,math.ceil,math.isclose,math.log10

def format_rich_unicode(text):
 """Normalize explicit units/formulas/+/-; NEVER corrupt single-letter cols (wt_A, group_C)."""
 s=_AMU.sub(u"\u00b5\\1",_DEC.sub(u" \u00b0C",_EXD.sub(u"\u00b0C",_EXC.sub(u"(\u00b0C)",_npm(text)))))
 if not s or not re.search(r"[\d\^+\-]",s):return s
 def _u(g,pc=" "):
  o,p=[],0
  for m in _UNI.finditer(g):
   u,ca,ex=m.groups();bf=g[m.start()-1]if m.start()else pc;af=g[m.end()]if m.end()<len(g)else""
   if bf not in u" /(=\u00b7\u2022\u00d7":continue
   if not ca and not(ex[0]=="-"or(u in("cm","mm")and ex in"23")or(u=="m"and ex in"23"and(bf in u"/\u00b7\u2022\u00d7"or af in u"/\u00b7\u2022"))or(bf=="/"and u=="s"and ex=="2")):continue
   o.append(g[p:m.start()]+u+ex.translate(_SUP));p=m.end()
  return"".join(o)+g[p:]
 def _c(g,pc=" "):
  o,p=[],0;_sc=lambda z,q:_u(_R2R.sub(u"R\u00b2",_SCI.sub(lambda m:"10"+m.group(1).translate(_SUP),z)),q)
  for m in _CHEM.finditer(g):o.append(_sc(g[p:m.start()],g[p-1]if p else pc)+_subd(m.group(1)));p=m.end()
  return"".join(o)+_sc(g[p:],g[p-1]if p else pc)
 o,p=[],0
 for m in _ION.finditer(s):b,ch=_IONS[m.group(1)];o.append(_c(s[p:m.start()],s[p-1]if p else" ")+_subd(b)+ch.translate(_SUP));p=m.end()
 return"".join(o)+_c(s[p:],s[p-1]if p else" ")

def _R(t):
 esc=_E(str(t or""));sp=sorted(((m.start(),m.end(),m.group(1))for pt in(_ITL,_ITB,_ITS)for m in pt.finditer(esc)),key=lambda x:(x[0],x[0]-x[1]))
 if not sp:return esc
 o,p=[],0
 for st,en,tk in sp:
  if st>=p:o.append(esc[p:st]+'<tspan font-style="italic">%s</tspan>'%tk);p=en
 return"".join(o)+esc[p:]

def _ftk(v):
 if abs(v)<1e-12:return"0"
 a=abs(v)
 if a>=1e5 or a<1e-3:e=int(_fl(_lg(a)));m=v/(10.**e);return("%s10%s"%("-"if v<0 else"",str(e).translate(_SUP)))if abs(abs(m)-1.)<1e-6 else(u"%g\u00d710%s"%(round(m,4),str(e).translate(_SUP)))
 return("%d"%int(round(v)))if abs(v-round(v))<1e-9 else("0"if("%.6g"%v)in("-0","-0.0")else"%.6g"%v)

def _fdv(val,raw=None):
 if val is None:return None
 if isinstance(raw,str):
  s=raw.replace(u"\u00a0"," ").translate(_DASH).strip()
  if s and not re.match(u"^\\([^)]+\\)\\s*[xX\u00d7*]\\s*10",s):
   hd=re.split(u"\\s*(?:\u00b1|\\+/-)\\s*",s,1)[0].strip();pct=hd.endswith("%")or s.endswith("%");nh=hd.rstrip("%").strip()
   pl=nh.replace(",","")if re.match(r"^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?$",nh)else nh;m=re.match(r"^([+-]?\d+)(?:\.(\d+))?$",pl)
   if m and len(m.group(2)or"")<=8:
    try:
     fv=float(pl)
     if _mc(fv,float(val),rel_tol=1e-12,abs_tol=1e-12):return("0"if(abs(fv)<1e-12 and pl[0]=="-")else pl)+("%"if pct else"")
    except(ValueError,OverflowError):pass
 v=float(val)
 if abs(v)<1e-12:return"0"
 if abs(v-round(v))<1e-9 and abs(v)<1e12:return"%d"%int(round(v))
 cl=float("%.12g"%v);o=("%.10f"%cl).rstrip("0").rstrip(".")if 1e-4<=abs(cl)<1e6 else("%.10g"%cl);return"0"if o in("","-0","-0.0")else o

def _fve(v,e,rv=None,re_=None):
 if v is None:return None
 if isinstance(rv,str)and(u"\u00b1"in rv or"+/-"in rv):
  ps=re.split(u"\\s*\u00b1\\s*",_npm(rv.replace(u"\u00a0"," ").strip()),1)
  if len(ps)==2 and ps[0].strip()and ps[1].strip():return u"%s \u00b1 %s"%(ps[0].strip(),ps[1].strip())
 vs=_fdv(v,rv);return(u"%s \u00b1 %s%s"%(vs[:-1]if vs.endswith("%")else vs,(_fdv(e,re_)or"").rstrip("%"),"%"if vs.endswith("%")else""))if(e is not None and e>0)else vs

def _wrap(txt,mx,fp,bal=False):
 t=str(txt or"").strip()
 if not t or _tw(t,fp)<=mx:return[t]if t else[]
 tks=(_WTOK.findall(t)or list(t))if _cjk(t)else[w+" "for w in t.split()];ls,cur=[],""
 for tk in tks:
  if cur and _tw((cur+tk).strip(),fp)>mx:
   if tk.strip()and tk.strip()[0]in",.;:)]}、，；。！？）》」】":ls.append((cur+tk).strip());cur=""
   else:ls.append(cur.strip());cur=tk
  else:cur+=tk
 if cur.strip():ls.append(cur.strip())
 fx=[]
 for ln in(ls or[t]):
  if _tw(ln,fp)<=mx*1.05 or len(ln)<=6:fx.append(ln)
  else:
   ac=""
   for ch in ln:
    if ac and _tw(ac+ch,fp)>mx:fx.append(ac);ac=ch
    else:ac+=ch
   if ac:fx.append(ac)
 if bal and len(fx)==2 and len(tks)>=3:
  best=min(((1 if(len(l2.split())==1 and len(l2)<=10 and not _cjk(l2))else 0,abs(_tw(l1,fp)-_tw(l2,fp)),max(_tw(l1,fp),_tw(l2,fp)),[l1,l2])for k in range(1,len(tks))for l1,l2 in(("".join(tks[:k]).strip(),"".join(tks[k:]).strip()),)if l1 and l2 and _tw(l1,fp)<=mx and _tw(l2,fp)<=mx),default=None)
  if best:return best[3]
 return fx

def _pnum(tok):
 if tok is None or isinstance(tok,bool):return None
 if isinstance(tok,(int,float)):v=float(tok);return v if math.isfinite(v)else None
 s=_SP10.sub(lambda m:"10^"+m.group(1).translate(_SASC),str(tok).replace(u"\u00a0"," ").strip()).translate(_DASH).strip().rstrip("%").strip()
 if not s or s.lower()in MISSING_TOKENS:return None
 m=re.match(u"^([+-]?(?:\\d{1,3}(?:,\\d{3})+|\\d+(?:\\.\\d*)?|\\.\\d+)?)\\s*(?:[xX\u00d7*\u00b7]\\s*)?10\\s*\\^\\s*([+-]?\\d+)$",s)
 if m:
  e=int(m.group(2));c=m.group(1)or"1";c="-1"if c=="-"else("1"if c=="+"else c)
  try:v=float(c.replace(",",""))*(10.**e)if abs(e)<=308 else None;return v if(v is not None and math.isfinite(v))else None
  except(ValueError,OverflowError):return None
 if re.match(r"^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?:[eE][+-]?\d+)?$",s):s=s.replace(",","")
 try:v=float(s)if re.match(r"^%s$"%_NPAT,s)else None;return v if(v is not None and math.isfinite(v))else None
 except(ValueError,OverflowError):return None

def _pve(val):
 if val is None or isinstance(val,bool):return None,None
 if isinstance(val,(int,float)):v=float(val);return(v if math.isfinite(v)else None),None
 s=_SP10.sub(lambda m:"10^"+m.group(1).translate(_SASC),str(val).replace(u"\u00a0"," ").strip())
 if not s or s.lower()in MISSING_TOKENS:return None,None
 sc,mg=1.,re.match(u"^\\(([^)]+)\\)\\s*[xX\u00d7*]\\s*10\\s*\\^\\s*([+-]?\\d+)$",s.translate(_DASH))
 if mg:
  if abs(int(mg.group(2)))>308:return None,None
  s,sc=mg.group(1).strip(),10.**int(mg.group(2))
 ps=re.split(u"\\s*(?:\u00b1|\\+/-)\\s*",s,1)
 if len(ps)==2 and ps[0].strip()and ps[1].strip():v,e=_pnum(ps[0]),_pnum(ps[1]);return(None,None)if v is None else(v*sc,abs(e*sc)if e is not None else None)
 return _pnum(s),None

parse_float=lambda v,part="value":_pve(v)[1 if part=="err"else 0]
_preps=lambda r:[]if(r is None or isinstance(r,bool))else([v for v in(parse_float(x)for x in r)if v is not None]if isinstance(r,(list,tuple))else([v for v in(parse_float(r),)if v is not None]if isinstance(r,(int,float))else([]if str(r).strip().lower()in MISSING_TOKENS else[v for v in(parse_float(t)for t in re.split(r"[;|,\s]+",str(r).strip().strip("[]()"))if t)if v is not None])))

# --- Pure-stdlib CSV/TSV/XLSX (skip hidden)/JSON reader ---
_xt=lambda n:"".join(""if _ltag(c)=="rPh"else((c.text or"")if _ltag(c)=="t"else _xt(c))for c in n)
def read_xlsx_sheets(path):
 if _tfi and hasattr(_tfi,"_xlsx_detailed"):o,m=_tfi._xlsx_detailed(path);return o,{"hidden_sheets":list(m.get("hidden")or[]),"uncached_formulas":int(m.get("uncached")or 0)}
 out,meta=[],{"hidden_sheets":[],"uncached_formulas":0}
 def _rc(rf):
  m=re.match(r"^([A-Za-z]+)(\d*)$",str(rf or"").strip());c=0
  if not m:return None,None
  for ch in m.group(1).upper():c=c*26+ord(ch)-64
  return(int(m.group(2))if m.group(2)else None),c-1
 with zipfile.ZipFile(path,"r")as zf:
  lm={n.lower():n for n in zf.namelist()};rs=lambda q:lm.get(_pp.normpath(str(q or"").replace("\\","/").lstrip("/")).lower())
  zr=lambda q:(lambda m:zf.read(m)if(m and zf.getinfo(m).file_size<=(30<<20))else None)(rs(q))
  sb,wb,rl=zr("xl/sharedStrings.xml"),zr("xl/workbook.xml"),zr("xl/_rels/workbook.xml.rels")
  sh=[_xt(i)for i in ET.fromstring(sb)if _ltag(i)=="si"]if sb else[];ent=[]
  if wb and rl:
   rm={r.get("Id"):r.get("Target","")for r in ET.fromstring(rl)if _ltag(r)=="Relationship"}
   for el in ET.fromstring(wb).iter():
    if _ltag(el)=="sheet":
     sn=el.get("name")or"Sheet"
     if str(el.get("state")or"").strip().lower()in("hidden","veryhidden"):meta["hidden_sheets"].append(sn);continue
     rt=(rm.get(next((v for k,v in el.attrib.items()if k.endswith("}id")or k=="r:id"),None))or"").replace("\\","/")
     mm=rs(rt)if rt.startswith("/")else(rs(_pp.join("xl",rt))or rs(rt))if rt else None
     if mm:ent.append((sn,mm))
  if not ent and not meta["hidden_sheets"]:ent=[(os.path.splitext(os.path.basename(n))[0],n)for n in sorted(zf.namelist())if re.match(r"^xl/worksheets/sheet\d+\.xml$",n,re.I)]
  for sn,mm in ent:
   sb_=zf.read(mm)if zf.getinfo(mm).file_size<=(30<<20)else None
   if not sb_:continue
   rmap,lr={},0
   for el in ET.fromstring(sb_).iter():
    if _ltag(el)=="row":
     ra=el.get("r")or"";er=int(ra)if ra.isdigit()and int(ra)>0 else lr+1;lr,rv=er,[]
     for c in(x for x in el if _ltag(x)=="c"):
      _,ci=_rc(c.get("r"));ct=c.get("t","");ve=next((x for x in c if _ltag(x)=="v"),None)
      vl=_xt(c)if ct=="inlineStr"else((sh[int(ve.text)]if ct=="s"and ve.text.isdigit()and int(ve.text)<len(sh)else(("TRUE"if ve.text=="1"else"FALSE")if ct=="b"else ve.text))if(ve is not None and ve.text not in(None,""))else"")
      if ci is not None:rv.extend([""]*max(0,ci+1-len(rv)));rv[ci]=vl
      else:rv.append(vl)
     if any(str(v).strip()for v in rv):rmap[er]=rv
   rows=[(r,rmap[r])for r in sorted(rmap)]
   if rows:out.append((sn,rows))
 return out,meta

_FTRE=re.compile(r"^(?:\*+|\u2020|\u2021|\u00a7|notes?\s*:|source\s*:|footnote|n/r\s*[=:]|\u6ce8[\uff1a:]|\u8bf4\u660e[\uff1a:])",re.I)
_URRE=re.compile(r"^(?:\([^)]{1,18}\)|\[[^\]]{1,18}\]|%|ppm|ppb|wt%|deg\s*c|\u00b0c|k|h|min|s|m[gl]|ug|\u00b5g|g/l|mg/l|ma/cm2|mv|v|bar|kpa|mpa|nm|\u00b5m|um|cm|mm|mmol|mol|rpm|sccm|sd|sem|mean|unit)$",re.I)
_is_foot=lambda r:(lambda ne:(not ne)or(len(ne)==1 and ne[0][0]==0 and(_FTRE.match(ne[0][1])or(len(ne[0][1])>=36 and parse_float(ne[0][1])is None)))or all(re.match(r"^[-=_*~\s]+$",t)for _,t in ne))([(i,str(c or"").strip())for i,c in enumerate(r)if str(c or"").strip()])
_is_uhdr=lambda r1,r2:(lambda ne:bool(ne)and not any(_pve(c)[0]is not None for c in ne)and any(_pve(str(c or"").strip())[0]is not None for c in r2 if str(c or"").strip())and sum(1 for c in ne if _URRE.match(c)or(c.startswith("(")and c.endswith(")")))>=max(1,(len(ne)+1)//2))([str(c or"").strip()for c in r1 if str(c or"").strip()])

def _ccell(v,miss=None):
 if v is None or isinstance(v,bool):return None
 if isinstance(v,(int,float)):return v if math.isfinite(float(v))else None
 s=str(v).strip()
 if s.lower()in MISSING_TOKENS:
  if s and miss is not None:miss[s]=miss.get(s,0)+1
  return None
 return s

def _grid_rows(ng,warns,miss,foots):
 ne=[(rn,r)for rn,r in ng if any(str(c or"").strip()for c in r)]
 while len(ne)>=2 and sum(1 for c in ne[0][1]if str(c or"").strip())==1 and sum(1 for c in ne[1][1]if str(c or"").strip())>=2:warns.append("banner");ne=ne[1:]
 while len(ne)>=2 and _is_foot(ne[-1][1]):
  ft=" ".join(str(c or"").strip()for c in ne[-1][1]if str(c or"").strip())
  if ft and not re.match(r"^[-=_*~\s]+$",ft):foots.insert(0,ft)
  ne=ne[:-1]
 if not ne:return[],[],[]
 hdr,ds=list(ne[0][1]),1
 if len(ne)>=3 and _is_uhdr(ne[1][1],ne[2][1]):
  sub=list(ne[1][1]);w=max(len(hdr),len(sub));hdr+=[""]*(w-len(hdr));sub+=[""]*(w-len(sub))
  hdr=[("%s %s"%(a,b)if(b.startswith("(")and b.endswith(")"))else"%s (%s)"%(a,b))if(a and b and b.lower()!=a.lower())else(a or b)for a,b in((str(x or"").strip(),str(y or"").strip())for x,y in zip(hdr,sub))];ds=2
 hs,cnt=[],{}
 for i,c in enumerate(hdr):b=str(c or"").strip()or("col_%d"%(i+1));n=cnt.get(b,0)+1;cnt[b]=n;hs.append(("%s_%d"%(b,n))if n>1 else b)
 rows,rns=[],[]
 for rn,raw in ne[ds:]:
  if _is_foot(raw):
   ft=" ".join(str(c or"").strip()for c in raw if str(c or"").strip())
   if ft:foots.append(ft)
   continue
  rows.append({h:_ccell(raw[i]if i<len(raw)else"",miss)for i,h in enumerate(hs)});rns.append(rn)
 return hs,rows,rns

def _j2tbl(cur,miss):
 if isinstance(cur,list)and all(isinstance(r,dict)for r in cur):hs=list(dict.fromkeys(str(k)for r in cur for k in r.keys()));return hs,[{h:_ccell(r.get(h),miss)for h in hs}for r in cur]
 if isinstance(cur,dict)and cur and all(isinstance(v,list)for v in cur.values())and len({len(v)for v in cur.values()})==1:hs=[str(k)for k in cur.keys()];return hs,[{h:_ccell(cur[h][i],miss)for h in hs}for i in range(len(next(iter(cur.values()))))]
 raise ValueError("invalid JSON table")

def load_table(path,sheet=None,json_path=None):
 if not path or not os.path.isfile(path):raise ValueError("table not found: %r"%(path,))
 ap,ext=os.path.abspath(path),os.path.splitext(path.lower())[1];dig,warns,miss,foots,sh=_shaf(ap),[],{},[],None
 if ext in(".csv",".tsv"):
  ls=_rtxt(ap).splitlines();i=0
  while i<len(ls)and(not ls[i].strip()or ls[i].lstrip().startswith("#")):i+=1
  body,fst,dl="\n".join(ls[i:]),next((l for l in ls[i:]if l.strip()),""),("\t"if ext==".tsv"else None)
  if dl is None:
   try:d=csv.Sniffer().sniff(body[:4096],delimiters=",;\t").delimiter;dl=d if(d in",;\t"and d in fst)else None
   except csv.Error:pass
  dl=dl or(max("\t;,",key=lambda d:fst.count(d))if any(d in fst for d in",;\t")else",")
  hs,rows,rns=_grid_rows([(rn,r)for rn,r in enumerate(csv.reader(io.StringIO(body),delimiter=dl),i+1)],warns,miss,foots)
 elif ext==".xlsx":
  dshs,meta=read_xlsx_sheets(ap)
  if meta.get("hidden_sheets"):warns.append("skipped_hidden_sheets: %s"%", ".join(meta["hidden_sheets"]))
  if not dshs:raise ValueError("no visible sheets in %r"%(path,))
  sh,ng=next(((n,g)for n,g in dshs if g),dshs[0])if sheet is None else(dshs[sheet]if _isint(sheet)else(next(((n,g)for n,g in dshs if n==str(sheet).strip()),None)or next(((n,g)for n,g in dshs if n.strip().lower()==str(sheet).strip().lower()),(None,None))))
  if sh is None:raise ValueError("sheet %r not found"%(sheet,))
  hs,rows,rns=_grid_rows(ng,warns,miss,foots)
 elif ext==".json":
  cur=json.loads(_rtxt(ap))
  for sg in(s.replace("~1","/").replace("~0","~")for s in(str(json_path or"").strip().strip("/").split("/")if json_path else())if s):cur=cur[sg]if(isinstance(cur,dict)and sg in cur)else cur[int(sg)]
  hs,rows=_j2tbl(cur,miss);rns=list(range(1,len(rows)+1))
 else:raise ValueError("unsupported format: %r"%ext)
 if miss:warns.append("missing->None: %s"%", ".join("%r x%d"%(t,miss[t])for t in sorted(miss)))
 return{"path":ap,"sha256":dig,"sheet":sh,"json_path":json_path,"headers":hs,"rows":rows,"row_nums":rns,"raw_count":len(rows),"footnotes":foots,"warnings":warns}

def _rdp(rel,idir):
 raw=str(rel or"").strip()
 if not raw:raise ValueError("spec['data'] required")
 if os.path.isabs(raw)and os.path.isfile(raw):return os.path.abspath(raw),os.path.basename(raw)
 if".."in re.split(r"[/\\]+",raw):raise ValueError("invalid data path: %r"%raw)
 base=os.path.realpath(os.path.abspath(idir or"."));cand=os.path.realpath(os.path.join(base,raw))
 try:ok=os.path.commonpath([base,cand])==base and cand!=base
 except ValueError:ok=False
 if not ok or not os.path.isfile(cand):raise ValueError("data not found: %r"%raw)
 return cand,os.path.relpath(cand,base).replace("\\","/")

# --- Scales, OLS, sig brackets, extraction & panel prep ---
def _pmm(sp):
 pg,w=sp.get("page","double"),float(sp.get("w_mm")or sp.get("width_mm")or 180.);h=float(sp["h_mm"])if sp.get("h_mm")is not None else None
 if isinstance(pg,(int,float))and not isinstance(pg,bool)and pg>0:w=float(pg)
 elif isinstance(pg,(list,tuple))and len(pg)==2:w,h=float(pg[0]),float(pg[1])
 elif isinstance(pg,str):
  k=pg.strip().lower()
  if k in PAGE_WIDTHS_MM and not(sp.get("w_mm")or sp.get("width_mm")):w=PAGE_WIDTHS_MM[k]
  else:
   m1,m2=re.match(u"^\\s*(\\d+(?:\\.\\d+)?)\\s*[xX\u00d7]\\s*(\\d+(?:\\.\\d+)?)\\s*(?:mm)?\\s*$",k),re.match(r"^\s*(\d+(?:\.\d+)?)\s*(?:mm)?\s*$",k)
   if m1:w,h=float(m1.group(1)),float(m1.group(2))
   elif m2:w=float(m2.group(1))
 w=round(max(50.,min(420.,w)),2);rh=sp.get("height_mm")
 return[w,round(max(55.,min(260.,float(rh)if rh is not None else(h if h is not None else(.62*w if w<=100. else .58*w)))),2)]

def _ntks(lo,hi,mt=6,bz=False):
 if bz:lo,hi=min(0.,lo),max(0.,hi)
 if abs(hi-lo)<1e-12:p=abs(lo)*.15 if lo else 1.;lo,hi=(0. if(bz and lo>=0)else lo-p),(0. if(bz and hi<0)else hi+p)
 raw=(hi-lo)/max(1,mt-1);b=10.**_fl(_lg(raw));st=next((f for f in(1.,2.,2.5,5.,10.)if raw/b<=f+1e-9),10.)*b
 a=0. if(bz and lo>=0)else _fl(lo/st+1e-9)*st;z=0. if(bz and hi<=0)else _cl(hi/st-1e-9)*st;tks,c=[],a
 while c<=z+st*1e-6 and len(tks)<32:tks.append(0. if abs(c)<st*1e-9 else round(c,12));c+=st
 return a,z,tks,st

def _ltks(lo,hi):
 lv,hv=sorted((max(float(lo),1e-300),max(float(hi),1e-300)));e0,e1=int(_fl(_lg(lv))),int(_cl(_lg(hv)));e1+=1 if e0==e1 else 0
 tks=[10.**e for e in range(e0,e1+1)]+([m*(10.**e0)for m in(2.,3.,5.)]if e1-e0<=1 else([m*(10.**e)for e in range(e0,e1)for m in(2.,5.)]if _lg(hv)-_lg(lv)<1.2 else[]))
 return 10.**e0,10.**e1,sorted(set(tks))

def _clip(lo,hi,tks,lim,lg,stop=None,keep=False):
 if not(isinstance(lim,(list,tuple))and len(lim)==2):return lo,hi,tks
 a,z=(lo if lim[0]is None else float(lim[0])),max(hi if lim[1]is None else float(lim[1]),stop if stop is not None else-1e300)
 if(not lg or(a>0 and z>0))and z>a:
  if not keep:tks=_ltks(a,z)[2]if lg else _ntks(a,z,6,False)[2]
  tl,th=(a*(1-1e-9),z*(1+1e-9))if lg else(a-1e-9,z+1e-9);return a,z,([t for t in tks if tl<=t<=th]or[a,z])
 return lo,hi,tks

def _ols(xs,ys):
 pts=[(float(x),float(y))for x,y in zip(xs,ys)if x is not None and y is not None and math.isfinite(float(x))and math.isfinite(float(y))];n=len(pts)
 if n<2:return None
 mx,my=sum(p[0]for p in pts)/n,sum(p[1]for p in pts)/n;sxx=sum((p[0]-mx)**2 for p in pts)
 if sxx<=0:return None
 syy,sxy=sum((p[1]-my)**2 for p in pts),sum((p[0]-mx)*(p[1]-my)for p in pts);sl,ic=sxy/sxx,my-(sxy/sxx)*mx
 ssr=sum((p[1]-(sl*p[0]+ic))**2 for p in pts);x0,x1=min(p[0]for p in pts),max(p[0]for p in pts)
 return{"n":n,"slope":sl,"intercept":ic,"r2":(1. if ssr<=1e-24 else 0.)if syy==0 else max(0.,min(1.,1.-ssr/syy)),"x0":x0,"x1":x1,"y0":sl*x0+ic,"y1":sl*x1+ic}

_jit=lambda k,ci,ri,nr:0. if nr<=1 else round(((ri+.15+.7*(int(hashlib.sha256(("%s|%d|%d|%d"%(k,ci,ri,nr)).encode()).hexdigest()[:8],16)/4294967295.))/nr*2.-1.)*.68,6)
_qtl=lambda sv,q:(lambda i,f:sv[i]+(sv[min(len(sv)-1,i+1)]-sv[i])*f)(int(_fl((len(sv)-1)*q)),(len(sv)-1)*q-_fl((len(sv)-1)*q))
def _hcol(k):
 s=str(k or"").strip()
 if re.match(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)+$",s):
  ps=s.split("_");su={"pct":"(%)","percent":"(%)","c":"(°C)","degc":"(°C)","min":"(min)","h":"(h)","hr":"(h)","s":"(s)","mm":"(mm)","nm":"(nm)","mg":"(mg)","ml":"(mL)","ul":"(μL)","mv":"(mV)","v":"(V)","bar":"(bar)","mpa":"(MPa)","kpa":"(kPa)"}
  u=su.get(ps[-1]);ps=ps[:-1]if(u and len(ps)>=2)else ps
  return(" ".join(p.capitalize()for p in ps)+(" "+u if u else "")).strip()
 if re.match(r"^[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+$",s):
  ps=s.split("_");lo=[p.lower()for p in ps]
  c2={"u_ml":"(U/mL)","mg_l":"(mg/L)","g_l":"(g/L)","ma_cm2":"(mA/cm²)","mg_ml":"(mg/mL)"}
  s1={"pct":"(%)","percent":"(%)","degc":"(°C)","min":"(min)","hr":"(h)","mm":"(mm)","nm":"(nm)","mg":"(mg)","ml":"(mL)","ul":"(μL)","mv":"(mV)","bar":"(bar)","mpa":"(MPa)","kpa":"(kPa)","sccm":"(sccm)"}
  if len(ps)>=3 and(lo[-2]+"_"+lo[-1])in c2:u=c2[lo[-2]+"_"+lo[-1]];ps=ps[:-2]
  elif len(ps)>=2 and lo[-1]in s1:u=s1[lo[-1]];ps=ps[:-1]
  else:return s
  return(" ".join((p if any(c.isupper()for c in p)else p.capitalize())for p in ps)+" "+u).strip()
 return s
_sdl=lambda k,i,sl:str(sl[k])if(isinstance(sl,dict)and k in sl)else(str(sl[i])if(isinstance(sl,list)and i<len(sl)and sl[i]is not None)else _hcol(k))
_y2c=lambda pal,ns:next((c for c in pal if c not in{pal[i%len(pal)]for i in range(ns)}),"#166534")
_mpos=lambda v,lo,hi,p0,sp,lg:p0+(((_lg(v)-_lg(lo))/max(1e-12,_lg(hi)-_lg(lo)))if lg else((v-lo)/max(1e-12,hi-lo)))*sp

def _prefs(sp):
 out=[dict({"lb":format_rich_unicode(str(r.get("label")or"").strip()),"color":r.get("color")or _KM,"dash":r.get("dash")or"4 3","s":r.get("s")},**{ax:parse_float(r[ax])for ax in("y","x")if r.get(ax)is not None and parse_float(r[ax])is not None})for r in(sp.get("ref_lines")or[])if isinstance(r,dict)and any(r.get(ax)is not None and parse_float(r[ax])is not None for ax in("y","x"))]
 for k,ax in(("hline","y"),("hlines","y"),("vline","x"),("vlines","x")):
  raw=sp.get(k)
  for it in([]if raw is None else(raw if isinstance(raw,list)else[raw])):
   v=parse_float(it.get(ax,it.get("value")))if isinstance(it,dict)else parse_float(it)
   if v is not None:out.append({ax:v,"lb":format_rich_unicode(str(it.get("label")or"").strip())if isinstance(it,dict)else"","color":(it.get("color")if isinstance(it,dict)else None)or _KM,"dash":(it.get("dash")if isinstance(it,dict)else None)or"4 3","s":it.get("s")if isinstance(it,dict)else None})
 return out

def _rsig(sp,pr,sv):
 rsb=sp.get("sig_brackets")
 if not isinstance(rsb,list)or not rsb:return[],None
 ct,xr,xv,xn,ds=pr["et"],pr["xr"],pr["xv"],pr["xn"],pr["ss"];nx,ns,bh=len(xr),len(ds),(ct=="barh")
 lg=bool(pr["lx"]if bh else pr["ly"]);grp=(ct=="grouped_bar")or(bh and ns>1);bw=(.72/max(1,ns))if grp else 0.
 def pos(tok,sr):
  if tok is None:return None
  st=str(tok).strip()
  if xn:fv=parse_float(tok);return fv if fv is not None else next((float(xv[i])for i,x in enumerate(xr)if x.strip()==st and xv[i]is not None),None)
  ix=tok if(_isint(tok)and 0<=tok<nx)else next((i for i,x in enumerate(xr)if x.strip().lower()==st.lower()),None)
  if ix is None:return None
  si=(sr if(_isint(sr)and 0<=sr<ns)else next((i for i,s in enumerate(ds)if str(sr).strip().lower()in(str(s["key"]).lower(),str(s["col"]).lower(),str(s["lb"]).lower())),None))if(grp and sr is not None)else None
  return float(ix)+(((si-(ns-1)/2.)*bw)if si is not None else 0.)
 env=[(float(j),sum(v for s in ds for v in(s["v"][j],)if v is not None and v>0))for j in range(nx)]if ct=="stacked_bar"else[(float(xv[j])if(xn and xv[j]is not None)else(float(j)+(((si-(ns-1)/2.)*bw)if grp else 0.)),max([v+(e or 0.)]+[r[0]for r in(s["rp"][j]if j<len(s["rp"])else())]))for si,s in enumerate(ds)for j,(v,e)in enumerate(zip(s["v"],s["e"]))if v is not None]
 av=[h for _,h in env]+[v for s in ds for v in s["v"]if v is not None]
 ps=sorted((abs(pb-pa),min(pa,pb),bi,pa,pb,format_rich_unicode(str(it.get("label")or"").strip()),parse_float(yo)if yo is not None else None)for bi,it in enumerate(rsb)if isinstance(it,dict)for pa,pb,yo in((pos(it.get("a"),it.get("a_series",it.get("series"))),pos(it.get("b"),it.get("b_series",it.get("series"))),it.get("x")if(bh and it.get("x")is not None)else it.get("y")),)if pa is not None and pb is not None and abs(pb-pa)>=1e-9)if av else[]
 if not ps:return[],None
 tf,inv=(_lg,lambda u:10.**u)if lg else(lambda u:u,lambda u:u);tv=[tf(v)for v in av if(not lg or v>0)]or[0.]
 tlo,thi=(min(0.,min(tv)),max(0.,max(tv)))if(pr["bz"]and not lg)else(min(tv),max(tv));spn=max(thi-tlo,.35 if lg else max(abs(thi)*.2,1.))
 bg,lh,sh,hg=spn*((.2 if bh else .16)if sv else .065),spn*.034,spn*(.13 if bh else .105),spn*(.15 if bh else .115)
 tol=max(.15,(max(q[0]for q in env)-min(q[0]for q in env))*.02)if xn else .14;pl,out,mtop=[],[],None
 for _,_,_,pa,pb,lbl,yo in ps:
  a0,b0=min(pa,pb),max(pa,pb);shi=max([tf(h)for px,h in env if a0-.38<=px<=b0+.38 and(not lg or h>0)]or[thi])
  yt,yb=(tf(yo),tf(yo)-lh)if(yo is not None and(not lg or yo>0))else(lambda yb_:(yb_+lh,yb_))(max([shi+bg]+[pyt+sh for q0,q1,pyt in pl if not(b0+tol<q0 or a0-tol>q1)]))
  pl.append((a0,b0,yt));out.append({"a":pa,"b":pb,"yb":inv(yb),"yt":inv(yt),"lb":lbl});cv=inv(yt+hg);mtop=cv if mtop is None else max(mtop,cv)
 return out,mtop

def _ex_prep(tbl,sp,W,H):
 hs,rows=tbl["headers"],tbl["rows"]
 if not hs or not rows:raise ValueError("source table is empty")
 warns,ct=[],str(sp.get("chart_type")or"bar").strip().lower()
 if ct not in CHART_TYPES or ct=="subplots":raise ValueError("unsupported chart_type: %r"%ct)
 xc=sp.get("x")or hs[0]
 if ct=="heatmap":
  zc,ry=sp.get("z")or sp.get("value")or sp.get("val"),sp.get("y")
  if zc and isinstance(ry,str)and all(c in hs for c in(xc,ry,zc)):
   cols=list(dict.fromkeys(str(r[xc])for r in rows if r.get(xc)is not None and r.get(ry)is not None));rcs=list(dict.fromkeys(str(r[ry])for r in rows if r.get(xc)is not None and r.get(ry)is not None))
   gm={(str(r[ry]),str(r[xc])):(parse_float(r.get(zc)),_fdv(parse_float(r.get(zc)),r.get(zc)))for r in rows if r.get(xc)is not None and r.get(ry)is not None}
   mat=[[gm.get((rk,ck),(None,None))[0]for ck in cols]for rk in rcs];rmat=[[gm.get((rk,ck),(None,None))[1]for ck in cols]for rk in rcs];ycs=[zc]
  else:
   if xc not in hs:raise ValueError("heatmap x col %r missing"%xc)
   cols=[h for h in hs if h!=xc]if ry is None else([ry]if isinstance(ry,str)else list(ry))
   if any(c not in hs for c in cols):raise ValueError("heatmap col missing")
   rcs=[str(r.get(xc)or("r%d"%(i+1)))for i,r in enumerate(rows)];mat=[[parse_float(r.get(c))for c in cols]for r in rows];rmat=[[_fdv(mat[ri][ci],r.get(c))for ci,c in enumerate(cols)]for ri,r in enumerate(rows)];ycs=list(cols)
  if not any(v is not None for r in mat for v in r):raise ValueError("heatmap has no finite values")
  ss=[{"key":rk,"lb":format_rich_unicode(rk),"name":rk,"col":rk,"v":mat[ri],"e":[None]*len(cols),"ve":rmat[ri],"rp":[[]for _ in cols],"rf":[],"ax":"y1"}for ri,rk in enumerate(rcs)]
  pr={"ct":"heatmap","et":"heatmap","xc":xc,"ycs":ycs,"y2c":None,"xr":cols,"xv":list(range(len(cols))),"xn":False,"ss":ss,"y2":None,"lx":False,"ly":False,"ix":bool(sp.get("invert_x",False)),"bz":False,"rc":[format_rich_unicode(r)for r in rcs],"mat":mat,"rmat":rmat,"warns":warns}
 else:
  ry=sp.get("y");ycs=[ry]if isinstance(ry,str)else list(ry or[])
  if not ycs:raise ValueError("spec['y'] is required")
  is_d=(ct=="dual_axis")
  if is_d and not sp.get("y2")and len(ycs)>=2:sp=dict(sp,y2=ycs[1]);ycs=[ycs[0]]
  ect="line"if is_d else ct;re_=next((sp[k]for k in("err","y_err","errors")if sp.get(k)is not None),None)
  ecs=(([re_]if isinstance(re_,str)else[c or None for c in list(re_ or())])+[None]*len(ycs))[:len(ycs)];ry2=sp.get("y2")
  y2c,y2e,y2lb=(ry2.get("col")or ry2.get("column")or ry2.get("y"),next((ry2[k]for k in("err","errors","y_err","y2_err")if ry2.get(k)),None)or sp.get("y2_err"),str(ry2.get("label")or ry2.get("name")or"").strip()or None)if isinstance(ry2,dict)else(ry2 or None,sp.get("y2_err")or None,None)
  gb=sp.get("group_by")or None
  for c in[xc]+ycs+[e for e in ecs if e]+[x for x in(y2c,y2e,gb)if x]:
   if c not in hs:raise ValueError("col %r missing"%c)
  lx,ly,ix=bool(sp.get("log_x",False)),bool(sp.get("log_y",False)),bool(sp.get("invert_x",False))
  ib=ect in("bar","grouped_bar","stacked_bar","barh","box");bz=ib if sp.get("baseline_zero")is None else bool(sp.get("baseline_zero"))
  if(lx if ect=="barh"else ly)and bz:bz=False;warns.append("baseline_zero off for log")
  rs=sp.get("replicates")if sp.get("replicates")is not None else sp.get("rep_cols");agg=((rs is True)or ect=="box")and ib and(ect!="stacked_bar")
  stm,sl,sh_=os.path.splitext(os.path.basename(tbl["path"]))[0],sp.get("series_labels"),tbl.get("sheet")
  rpfx=("data:%s#%s!"%(stm,re.sub(r"[^\w\-]+","_",str(sh_)).strip("_")or"sheet"))if sh_ else("data:%s#"%stm)
  rns=tbl.get("row_nums")or[];rn_=lambda i:rns[i]if i<len(rns)else(i+2)
  def cr(r,yc,ec,ri):
   rc=r.get(yc);yv,ie=_pve(rc);erc=r.get(ec)if ec else None;ev=parse_float(erc)if ec else ie;ev=abs(ev)if ev is not None else None
   return(yv,ev,ri,_fdv(yv,rc),_fve(yv,ev,rc,erc))
  def mk(k,i,yc,ec,bkts,df,ax="y1"):
   vs,es,rf,rve,ro=[],[],[],[],[]
   for b in bkts:
    if df:
     fv=[x[0]for x in b if x[0]is not None]
     if not fv:mv=ee=rveb=None
     else:
      mv=sum(fv)/len(fv);evs=[x[1]for x in b if x[1]is not None];ee=evs[0]if evs else(math.sqrt(sum((v-mv)**2 for v in fv)/(len(fv)-1))if len(fv)>=2 else None)
      rveb=b[0][4]if len(fv)==1 else _fve(mv,ee);rf.extend("%sr%d"%(rpfx,x[2])for x in b if x[0]is not None)
    else:
     mv,ee,rveb,fv=(b[0][0],b[0][1],b[0][4],[])if b else(None,None,None,[])
     if b and b[0][0]is not None:rf.append("%sr%d"%(rpfx,b[0][2]))
    vs.append(mv);es.append(ee);rve.append(rveb);ro.append(fv)
   nm=_sdl(k,i,sl);return{"key":k,"name":nm,"lb":format_rich_unicode(nm),"col":yc,"v":vs,"e":es,"ve":rve,"reps":ro,"rf":rf,"ax":ax}
  if gb:
   yc,ec,xkl,gkl,cls=ycs[0],ecs[0],[],[],{}
   for i,r in enumerate(rows):
    if r.get(xc)is None or r.get(gb)is None:continue
    xk,gk=str(r[xc]),str(r[gb]);(xkl.append(xk)if xk not in xkl else None);(gkl.append(gk)if gk not in gkl else None)
    rec=cr(r,yc,ec,rn_(i));(cls.setdefault((xk,gk),[]).append(rec)if agg else cls.__setitem__((xk,gk),[rec]))
   xr,ss=xkl,[mk(gk,gi,yc,ec,[cls.get((xk,gk))or[]for xk in xkl],agg)for gi,gk in enumerate(gkl)]
  else:
   rxa=[""if r.get(xc)is None else str(r[xc])for r in rows];dx=agg and(len(set(rxa))<len(rxa));xr=list(dict.fromkeys(rxa))if dx else rxa;xb={}
   if dx:[xb.setdefault(xk,[]).append(ri)for ri,xk in enumerate(rxa)]
   ss=[mk(yc,si,yc,ecs[si],[[cr(rows[ri],yc,ecs[si],rn_(ri))for ri in xb[xk]]for xk in xr]if dx else[[cr(r,yc,ecs[si],rn_(i))]for i,r in enumerate(rows)],dx)for si,yc in enumerate(ycs)]
  if rs and not isinstance(rs,bool)and ib and ect!="stacked_bar":
   rvl=lambda r,cs:[v for c in cs if c in hs for v in _preps(r.get(c))];bc=lambda ca:[rvl(r,[ca]if isinstance(ca,str)else list(ca or[]))for r in rows]
   if isinstance(rs,dict):
    for s in ss:
     ent=rs.get(s["key"],rs.get(s["col"],s["name"]))
     if not gb and(isinstance(ent,str)or(isinstance(ent,list)and ent and all(isinstance(it,str)for it in ent))):s["reps"]=bc(ent)
     elif isinstance(ent,list)and len(ent)==len(xr):s["reps"]=[_preps(it)for it in ent]
   elif gb:rm={(str(r.get(xc)),str(r.get(gb))):rvl(r,[rs]if isinstance(rs,str)else[c for c in rs if isinstance(c,str)])for r in rows};[s.__setitem__("reps",[rm.get((xk,s["key"]),[])for xk in xr])for s in ss]
   elif isinstance(rs,(list,tuple))and len(rs)==len(ss)and all(isinstance(it,(list,tuple))for it in rs):[ss[si].__setitem__("reps",bc(sub))for si,sub in enumerate(rs)]
   elif ss:ss[0]["reps"]=bc(rs)
  if ect=="box":
   for s in ss:
    for j,rl in enumerate(s["reps"]):
     if len(rl)>=3 and s["v"][j]is None:med=_qtl(sorted(rl),.5);s["v"][j]=med;s["ve"][j]=_fdv(med)
  y2s=mk(y2c,len(ss),y2c,y2e,[[cr(r,y2c,y2e,rn_(i))]for i,r in enumerate(rows)],False,"y2")if(y2c and not gb)else None
  if y2s and y2lb:y2s["name"],y2s["lb"]=y2lb,format_rich_unicode(y2lb)
  xp=[parse_float(x)for x in xr];xn=(not ib)and bool(xr)and all(v is not None for v in xp);xv=[None if(lx and xn and v is not None and v<=0)else v for v in(xp if xn else range(len(xr)))]
  alls=ss+([y2s]if y2s else[])
  for s in alls:
   s["rp"]=[[[rv,_jit(s["key"],j,ri,len(rvl))]for ri,rv in enumerate(rvl)]for j,rvl in enumerate(s["reps"])]
   if(lx if ect=="barh"else ly)and s["ax"]=="y1":
    for i,v in enumerate(s["v"]):
     if v is not None and v<=0:s["v"][i]=s["e"][i]=s["ve"][i]=None
   mx=[xr[i]or("r%d"%(i+2))for i,v in enumerate(s["v"])if v is None]
   if mx:warns.append("%r: %d missing at x=[%s] (gap, not 0)"%(s["name"],len(mx),", ".join(mx[:5])+(" ..."if len(mx)>5 else"")))
  if not any(v is not None for s in alls for v in s["v"]):raise ValueError("no finite numeric values")
  pr={"ct":"dual_axis"if is_d else ct,"et":"grouped_bar"if(ect=="bar"and len(ss)>1)else ect,"xc":xc,"ycs":ycs,"y2c":y2c,"y2lb":y2lb,"xr":xr,"xv":xv,"xn":xn,"ss":ss,"y2":y2s,"lx":lx,"ly":ly,"ix":ix,"bz":bz,"warns":warns}
 et,xr,xv,xn,ss=pr["et"],pr["xr"],pr["xv"],pr["xn"],pr["ss"];nx=len(xr)
 rxl,ryl,ry2l=(sp.get(a)if sp.get(a)is not None else sp.get(b)for a,b in(("xlabel","x_label"),("ylabel","y_label"),("y2label","y2_label")))
 dyl=pr["ycs"][0]if len(pr["ycs"])==1 else""
 xl,yl=(str(dyl if rxl is None else rxl).strip(),str(pr["xc"]if ryl is None else ryl).strip())if et=="barh"else(str((""if et=="heatmap"else pr["xc"])if rxl is None else rxl).strip(),str((pr["xc"]if et=="heatmap"else dyl)if ryl is None else ryl).strip())
 y2l=str((pr.get("y2lb")or pr.get("y2c")or"")if ry2l is None else ry2l).strip()
 plim=lambda k:(lambda rl:None if not(isinstance(rl,(list,tuple))and len(rl)==2)else(lambda a,z:None if((a is None and z is None)or(a is not None and z is not None and z<=a))else[a,z])(None if rl[0]is None else parse_float(rl[0]),None if rl[1]is None else parse_float(rl[1])))(sp.get(k))
 xlim,ylim,rxt=plim("xlim"),plim("ylim"),sp.get("xticks")
 td,subd,xld,yld,y2ld=(format_rich_unicode(s)for s in(str(sp.get("title")or"").strip(),str(sp.get("subtitle")or"").strip(),xl,yl,y2l))
 xrd=list(xr)if xn else[format_rich_unicode(x)for x in xr];nxt,cxt,cxa=None,list(range(nx)),list(xrd)
 if isinstance(rxt,(list,tuple))and rxt:
  if xn:pxt=[parse_float(v)for v in rxt];nxt=([float(v)for v in pxt if(not pr["lx"]or v>0)]or None)if all(v is not None for v in pxt)else None
  elif all(_isint(t)and 0<=t<nx for t in rxt)and len(rxt)!=nx:cxt=list(rxt)
  elif len(rxt)==nx:cxa=[format_rich_unicode(str(t))for t in rxt]
 if nxt is None and xn and not pr["lx"]and et!="barh":
  ux=sorted({float(v)for v in xv if v is not None})
  if 3<=len(ux)<=10 and ux[1]>ux[0]and all(abs((ux[i+1]-ux[i])-(ux[1]-ux[0]))<=max(1e-9,abs(ux[1]-ux[0])*1e-4)for i in range(len(ux)-1))and(xlim is None or((xlim[0]is None or ux[0]>=xlim[0]-1e-9)and(xlim[1]is None or ux[-1]<=xlim[1]+1e-9))):nxt=ux
 svf=(et in("bar","barh")and len(ss)==1 and nx<=8)if sp.get("show_values")is None else bool(sp.get("show_values"))
 gaps=[]
 if et=="line":
  for si,s in enumerate(ss):
   vd=[j for j in range(nx)if xv[j]is not None and s["v"][j]is not None]
   for j in range(nx):
    if xv[j]is None or s["v"][j]is not None:continue
    xg=float(xv[j]);lk,rk=[k for k in vd if k<j],[k for k in vd if k>j]
    if lk and rk:
     il,ir=max(lk),min(rk);xl_,xr_,yl_,yr_=float(xv[il]),float(xv[ir]),float(s["v"][il]),float(s["v"][ir])
     fr=((_lg(xg)-_lg(xl_))/(_lg(xr_)-_lg(xl_)))if(pr["lx"]and xg>0 and xl_>0 and xr_>0 and xr_!=xl_)else((xg-xl_)/(xr_-xl_)if xr_!=xl_ else .5)
     ym=(10.**(_lg(yl_)+fr*(_lg(yr_)-_lg(yl_))))if(pr["ly"]and yl_>0 and yr_>0)else(yl_+fr*(yr_-yl_))
    else:ym=float(s["v"][max(lk)])if lk else(float(s["v"][min(rk)])if rk else None)
    gaps.append({"si":si,"idx":j,"x":xg,"y":ym,"series":s["lb"]})
 spv,snv=[sum(v for s in ss for v in(s["v"][j],)if v is not None and v>=0)for j in range(nx)],[sum(v for s in ss for v in(s["v"][j],)if v is not None and v<0)for j in range(nx)]
 fr_=sp.get("fit");fm=("linear"if fr_ is True else(str(fr_.get("type")or"linear")if isinstance(fr_,dict)else str(fr_ or""))).strip().lower();fits,fmeta,fc=[],[],"TL"
 if fm=="linear"and et in("scatter","line")and xn and not pr["lx"]and not pr["ly"]:
  axy=[]
  for si,s in enumerate(ss):
   o=_ols(xv,s["v"])
   if o:fits.append({"si":si,"x0":o["x0"],"x1":o["x1"],"y0":o["y0"],"y1":o["y1"],"t":(u"R\u00b2 = %.3f"%o["r2"])if len(ss)==1 else(u"%s: R\u00b2 = %.3f"%(s["lb"],o["r2"]))});fmeta.append(dict(o,series=s["lb"],column=s["col"],method="ols_linear",derived=True));axy.extend((float(x),float(y))for x,y in zip(xv,s["v"])if x is not None and y is not None)
  if fits and axy:
   xs_,ys_=[q[0]for q in axy],[q[1]for q in axy];dx_,dy_=max(max(xs_)-min(xs_),1e-12),max(max(ys_)-min(ys_),1e-12)
   np_=[((px-min(xs_))/dx_,(py-min(ys_))/dy_)for px,py in axy];oc=("TL","BR","TR","BL")if fmeta[0]["slope"]>=0 else("TR","BL","TL","BR")
   bc={"TL":(0,.38,.72,1),"TR":(.62,1,.72,1),"BL":(0,.38,0,.28),"BR":(.62,1,0,.28)};fc=min(oc,key=lambda c:(sum(1 for a,b in np_ if bc[c][0]<=a<=bc[c][1]and bc[c][2]<=b<=bc[c][3]),oc.index(c)))
 sb,stop=_rsig(sp,pr,svf)if et!="heatmap"else([],None)
 ft,fsub,fn=(8.8 if W<360 else 9.6)*PX_PER_PT,7.2*PX_PER_PT,6.5*PX_PER_PT;rn=sp.get("notes")
 gn="  |  ".join(str(n).strip()for n in rn if str(n).strip())if isinstance(rn,list)else str(rn or"").strip()
 foot=[(ln,col)for txt,col in((format_rich_unicode(str(sp.get("source_note")or"").strip()),_KS),(format_rich_unicode(str(sp.get("conflict_note")or"").strip()),NR_COLOR),(format_rich_unicode(gn),_KS))if txt for ln in _wrap(txt,max(60.,W-26.),fn)]
 pr.update({"xrd":xrd,"y2c_col":_y2c(PALETTE,len(ss)),"t":td,"tl":_wrap(td,max(60.,W-28.),ft,True),"subl":_wrap(subd,max(60.,W-28.),fsub),"xl":xld,"yl":yld,"y2l":y2ld,"sv":svf,"rf":_prefs(sp),"fits":fits,"fit_meta":fmeta,"fc":fc,"sb":sb,"st":stop,"footer":foot,"xlm":xlim,"ylm":ylim,"nxt":nxt,"cxt":cxt,"cxa":cxa,"spv":spv,"snv":snv,"gaps":gaps,"hl":sp.get("highlight"),"cmap":str(sp.get("cmap")or"sequential").strip().lower(),"vmin":parse_float(sp.get("vmin"))if sp.get("vmin")is not None else None,"vmax":parse_float(sp.get("vmax"))if sp.get("vmax")is not None else None,"panel_label":sp.get("panel_label"),"ft":ft,"fsub":fsub,"fn":fn})
 return pr

# --- SVG helpers & panel renderers ---
def _ramp(t,rmp):
 t=max(0.,min(1.,float(t)))
 for(t0,c0),(t1,c1)in zip(rmp,rmp[1:]):
  if t0<=t<=t1:f=0. if abs(t1-t0)<1e-12 else(t-t0)/(t1-t0);return"#%02x%02x%02x"%tuple(int(round(c0[k]+f*(c1[k]-c0[k])))for k in range(3))
 return"#%02x%02x%02x"%rmp[-1][1]

_fg=lambda hx:_KW if sum(w*(v/12.92 if v<=.03928 else((v+.055)/1.055)**2.4)for w,v in zip((.2126,.7152,.0722),(int(hx.lstrip("#")[i:i+2],16)/255. for i in(0,2,4))))<.36 else _KI
_mhl=lambda h,k,i,lb="":h is not None and any((_isint(it)and it==i)or(str(it).strip().lower()in(str(k).strip().lower(),str(lb or"").strip().lower())and str(it).strip()!="")for it in(h if isinstance(h,(list,tuple,set))else[h]))
_da=lambda rl,s,j,v=None,ex="":' data-role="%s" data-series=%s data-index="%d"%s%s'%(rl,_Q(s),j,(' data-value="%s"'%repr(float(v)))if v is not None else"",ex)

def _mk(k,cx,cy,r,fl,ex=""):
 f,st=_fmt,'fill="%s" stroke="%s" stroke-width="0.75"%s'%(fl,_KW,ex)
 if k=="s":return'<rect x="%s" y="%s" width="%s" height="%s" %s/>'%(f(cx-r),f(cy-r),f(2*r),f(2*r),st)
 if k in("^","v"):sg=-1. if k=="^"else 1.;return'<path d="M %s,%s L %s,%s L %s,%s Z" %s/>'%(f(cx),f(cy+sg*r*1.18),f(cx+r*1.08),f(cy-sg*r*.85),f(cx-r*1.08),f(cy-sg*r*.85),st)
 if k=="D":d=r*1.18;return'<path d="M %s,%s L %s,%s L %s,%s L %s,%s Z" %s/>'%(f(cx),f(cy-d),f(cx+d),f(cy),f(cx),f(cy+d),f(cx-d),f(cy),st)
 return'<circle cx="%s" cy="%s" r="%s" %s/>'%(f(cx),f(cy),f(r),st)

def _sctx(out,pfx,sa):
 f,A=_fmt,out.append;pid=lambda n:"%s%s"%(pfx,n)
 lay=lambda n,ex="":A('<g id="layer-%s" inkscape:groupmode="layer" inkscape:label="%s"%s>'%(n,n,ex)if sa else'<g id="%s"%s>'%(pid("layer-"+n),ex))
 rc=lambda x,y,w,h,fl,ex="":A('<rect x="%s" y="%s" width="%s" height="%s" fill="%s"%s/>'%(f(x),f(y),f(w),f(h),fl,ex))
 ln=lambda x1,y1,x2,y2,c=_KA,sw="0.9",da="",ex="":A('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s"%s%s/>'%(f(x1),f(y1),f(x2),f(y2),c,sw,(' stroke-dasharray="%s"'%da)if da else"",ex))
 tx=lambda x,y,fs,an,xm,fl=_KI,tr="",fw="",fst="",hl=0,ex="":A('<text x="%s" y="%s" font-size="%s"%s%s text-anchor="%s" fill="%s"%s%s%s>%s</text>'%(f(x),f(y),f(fs),(' font-weight="%s"'%fw)if fw else"",(' font-style="%s"'%fst)if fst else"",an,fl,' paint-order="stroke" stroke="#ffffff" stroke-width="2.8" stroke-linejoin="round"'if hl else"",(' transform="%s"'%tr)if tr else"",ex,xm))
 return pid,lay,rc,ln,tx

def _title_g(p,ox,oy,lay,tx):
 ft,fsub=p["ft"],p["fsub"];lay("title");xl,pl=ox+12.,p.get("panel_label");cy=oy+8.+ft*.95
 if pl:tx(xl,cy,ft*1.12,"start",_E(str(pl)),_KI,fw="bold");xl+=max(14.,_tw(str(pl),ft*1.12)+5.)
 for i,t_ in enumerate(p["tl"]):tx(xl if i==0 else ox+12.,cy,ft,"start",_R(t_),_KI,fw="bold");cy+=ft*1.24
 if p["subl"]:
  cy-=ft*.16 if p["tl"]else 0.
  for s_ in p["subl"]:tx(ox+12.,cy,fsub,"start",_R(s_),_KS);cy+=fsub*1.25
 return"</g>"

def _foot_tx(p,ox,oy,H,tx):
 if p["footer"]:fn=p["fn"];fy0=oy+H-5.-(len(p["footer"])-1)*(fn*1.28);[tx(ox+12.,fy0+i*fn*1.28,fn,"start",_R(t_),c_)for i,(t_,c_)in enumerate(p["footer"])]

def _rheat(p,ox,oy,W,H,pfx,sa,hh,fh,fa,fk):
 f,out=_fmt,[];A=out.append;_,lay,rc,_,tx=_sctx(out,pfx,sa);cols,rows_,mat,rmat=p["cxa"],p["rc"],p["mat"],p["rmat"];nc,nr=len(cols),len(rows_)
 fin=[v for r in mat for v in r if v is not None];v0=p["vmin"]if p["vmin"]is not None else min(fin);v1=p["vmax"]if p["vmax"]is not None else max(fin);v1=v0+1. if abs(v1-v0)<1e-12 else v1
 rmp=_HDIV if("div"in p["cmap"]or(v0<0<v1 and p["cmap"]=="auto"))else _HSEQ
 lm=max(42.,min(W*.34,max([_tw(r,fk)for r in rows_]or[28.]))+(22. if p["yl"]else 12.));cbw=12.
 rm=cbw+max(_tw(_ftk(v0),fk),_tw(_ftk(v1),fk),24.)+22.;rx=sum(_tw(c,fk)+8. for c in cols)>max(60.,W-lm-rm)*.9
 xh=min(76.,H*.28,max([_tw(c,fk)for c in cols]or[12.])*math.sin(math.radians(28.))+fk+8.)if rx else(fk+8.)
 tm,bm=16.+hh,10.+xh+(fa+8. if p["xl"]else 4.)+fh;px0,py0,pw,ph=ox+lm,oy+tm,max(48.,W-lm-rm),max(48.,H-tm-bm);px1,py1=px0+pw,py0+ph;cw,ch=pw/max(1,nc),ph/max(1,nr)
 if sa:lay("bg");rc(ox,oy,W,H,_KW);A("</g>")
 lay("axes")
 for ci,c in enumerate(cols):cx=px0+(ci+.5)*cw;tx(cx,py1+(7.5 if rx else fk+5.),fk,"end"if rx else"middle",_R(c),_KI,("rotate(-28 %s %s)"%(f(cx),f(py1+7.5)))if rx else"")
 for ri,r in enumerate(rows_):tx(px0-6.,py0+(ri+.5)*ch+fk*.34,fk,"end",_R(r))
 if p["xl"]:tx((px0+px1)/2.,py1+xh+fa+2.,fa,"middle",_R(p["xl"]))
 if p["yl"]:tx(ox+12.,(py0+py1)/2.,fa,"middle",_R(p["yl"]),_KI,"rotate(-90 %s %s)"%(f(ox+12.),f((py0+py1)/2.)))
 A("</g>");lay("data",' data-chart-type="heatmap" data-plot-box="%s,%s,%s,%s" data-val-range="%s,%s"'%(f(px0),f(py0),f(pw),f(ph),repr(float(v0)),repr(float(v1))))
 cfs=max(6.2*PX_PER_PT,min(fk,ch*.42,cw*.28))
 for ri in range(nr):
  for ci in range(nc):
   val,x_,y_=mat[ri][ci],px0+ci*cw,py0+ri*ch
   if val is None:rc(x_,y_,cw,ch,"#f1f5f9",' stroke="#cbd5e1" stroke-width="0.7" stroke-dasharray="3 2" data-missing="true"'+_da("cell-missing",rows_[ri],ci));tx(x_+cw*.5,y_+ch*.5+cfs*.34,cfs,"middle","N/R",NR_COLOR,fst="italic",ex=' data-nr="true" data-series=%s data-index="%d"'%(_Q(rows_[ri]),ci))
   else:
    bg=_ramp((val-v0)/(v1-v0),rmp);rc(x_,y_,cw,ch,bg,' stroke="#ffffff" stroke-width="0.9"'+_da("cell",rows_[ri],ci,val));lb=rmat[ri][ci]or _fdv(val)
    if lb and cw>=18. and ch>=12.:tx(x_+cw*.5,y_+ch*.5+cfs*.34,cfs,"middle",_E(lb),_fg(bg))
 rc(px0,py0,pw,ph,"none",' stroke="%s" stroke-width="0.9"'%_KA);A("</g>");lay("annotations");_foot_tx(p,ox,oy,H,tx);A("</g>");lay("legend")
 cbx,nst=px1+10.,20;sh_=ph/nst;[rc(cbx,py0+k*sh_,cbw,sh_+.3,_ramp(1.-(k+.5)/nst,rmp),' stroke="none"')for k in range(nst)]
 rc(cbx,py0,cbw,ph,"none",' stroke="%s" stroke-width="0.7"'%_KA);[tx(cbx+cbw+4.,py0+fr*ph+fk*.34,fk,"start",_E(_ftk(tv)))for fr,tv in((0.,v1),(.5,.5*(v0+v1)),(1.,v0))]
 A("</g>");A(_title_g(p,ox,oy,lay,tx));return out

def _rpanel(p,ox,oy,W,H,pfx="",sa=True):
 f=_fmt;ft,fsub,fn=p["ft"],p["fsub"],p["fn"];fa,fk=(7.6 if W<360 else 8.2)*PX_PER_PT,(6.6 if W<360 else 7.2)*PX_PER_PT
 ct,xr,xv,xn,ss,y2=p["et"],p["xrd"],p["xv"],p["xn"],p["ss"],p["y2"]
 lx,ly,ix,bz,sv,refs,fits,sbl,stop=p["lx"],p["ly"],p["ix"],p["bz"],p["sv"],p["rf"],p["fits"],p["sb"],p["st"]
 nx,ns,bh=len(xr),len(ss),(ct=="barh");lgv=lx if bh else ly;hls=p.get("hl")
 hh=(len(p["tl"])*ft*1.24+2. if p["tl"]else 0.)+(len(p["subl"])*fsub*1.25+3. if p["subl"]else 0.)+(4. if(p.get("panel_label")and not p["tl"]and not p["subl"])else 0.)
 fh=(len(p["footer"])*fn*1.28+6.)if p["footer"]else 0.
 if ct=="heatmap":return _rheat(p,ox,oy,W,H,pfx,sa,hh,fh,fa,fk)
 out=[];A=out.append;pid,lay,rc,ln,tx=_sctx(out,pfx,sa)
 hsh=(hls is not None)and(ns>1)and any(_mhl(hls,s["key"],i,s["lb"])for i,s in enumerate(ss))
 hch=(hls is not None)and(ns==1)and ct in("bar","barh")
 scol=lambda i,s:(FOCAL_COLOR if _mhl(hls,s["key"],i,s["lb"])else[MUTED_BAR_COLOR,"#0072b2","#0f766e","#64748b","#6d28d9"][i%5])if hsh else PALETTE[i%len(PALETTE)]
 bcol=lambda si,s,ci:((FOCAL_COLOR,FOCAL_STROKE)if _mhl(hls,xr[ci],ci,p["cxa"][ci]if ci<len(p["cxa"])else xr[ci])else(MUTED_BAR_COLOR,MUTED_BAR_STROKE))if hch else(scol(si,s),FOCAL_STROKE if scol(si,s)==FOCAL_COLOR else _KI)
 yp=((list(p["spv"])+list(p["snv"]))if ct=="stacked_bar"else([q for s in ss for v,e in zip(s["v"],s["e"])if v is not None for q in(v,v-(e or 0.),v+(e or 0.))]+[rv for s in ss for rl in s["rp"]for rv,_ in rl]))+[q for z in fits for q in(z["y0"],z["y1"])]+[float(rl["x"if bh else"y"])for rl in refs if rl.get("x"if bh else"y")is not None]or[0.,1.]
 if lgv:pos=[v for v in yp if v>0]or[1.];a0,z0=min(pos),max(pos);z0*=max(1.22,(z0/max(a0,1e-300))**.16)if sv else 1.;ylo,yhi,ytks=_ltks(a0,max(z0,stop)if stop is not None else z0)
 else:
  a0,z0=min(yp),max(yp);spn=max(z0-a0,abs(z0)*.12,abs(a0)*.12,1e-6)
  if sv:z0=1. if(z0==0 and a0==0)else(z0+((z0*(.24 if bh else .15))if bz else max(z0*.12,spn*(.24 if bh else .17)))if z0>0 else z0+spn*.14);a0-=max(abs(a0)*.16,spn*.18)if a0<0 else 0.
  ylo,yhi,ytks,_=_ntks(a0,max(z0,stop)if stop is not None else z0,6,bz)
 ylo,yhi,ytks=_clip(ylo,yhi,ytks,p["xlm"]if bh else p["ylm"],lgv,stop);yhi=max(yhi,stop)if stop is not None else yhi
 y2lo=y2hi=0.;y2tks,y2c=[],p["y2c_col"]
 if y2:v2=[q for v,e in zip(y2["v"],y2["e"])if v is not None for q in(v-(e or 0.),v+(e or 0.))]or[0.,1.];y2lo,y2hi,y2tks,_=_ntks(min(v2),max(v2),5,False)
 xd=p["cxa"]
 if xn:
  xvf=[v for v in xv if v is not None]+[float(rl["x"])for rl in refs if rl.get("x")is not None]
  if lx:xp_=[v for v in xvf if v>0]or[1.];xlo,xhi,xtks=_ltks(min(xp_),max(xp_))
  elif p["nxt"]:x0_,x1_=min(min(xvf),min(p["nxt"])),max(max(xvf),max(p["nxt"]));pd=max(x1_-x0_,1.)*.04;xlo,xhi,xtks=x0_-pd,x1_+pd,list(p["nxt"])
  else:xlo,xhi,xtks,_=_ntks(min(xvf),max(xvf),6,False);pd=(xhi-xlo)*.035;xlo-=pd;xhi+=pd
  if lx and p["nxt"]:xtks,xlo,xhi=list(p["nxt"]),min(xlo,min(p["nxt"])),max(xhi,max(p["nxt"]))
  xlo,xhi,xtks=_clip(xlo,xhi,xtks,p["xlm"],lx,keep=bool(p["nxt"]))
 else:xlo,xhi,xtks=-.5,max(.5,nx-.5),p["cxt"]
 li=[(s["lb"],scol(i,s),MARKERS[i%len(MARKERS)],DASHES[i%len(DASHES)],ct in("bar","grouped_bar","stacked_bar","barh","box"))for i,s in enumerate(ss)]+([(y2["lb"],y2c,MARKERS[ns%len(MARKERS)],"4 2.5",False)]if(y2 and not bh)else[])
 lrs=[]
 if len(li)>1:
  cr,cw,mlw=[],0.,max(60.,W-34.)
  for it in li:
   iw=(28. if it[4]else 40.)+_tw(it[0],fk)
   if cr and cw+iw>mlw:lrs.append((cr,cw-12.));cr,cw=[(it,iw)],iw
   else:cr.append((it,iw));cw+=iw
  if cr:lrs.append((cr,cw-12.))
 if bh and p["ylm"]:xlo,xhi=(float(p["ylm"][0])if p["ylm"][0]is not None else xlo),(float(p["ylm"][1])if p["ylm"][1]is not None else xhi)
 myw=min(W*.38,max([_tw(lb,fk)for lb in xd]or[24.]))if bh else max([_tw(_ftk(t),fk)for t in ytks]or[20.])
 lm=max(38.,myw+(24. if p["yl"]else 13.))
 rm=max(38.,max([_tw(_ftk(t),fk)for t in y2tks]or[20.])+25.)if(y2 and not bh)else(max(24.,min(W*.25,max([_tw(ve or"",fk)for s in ss for ve in s["ve"]if ve]or[24.])+10.))if(bh and sv)else(26. if(bh and sbl)else 16.))
 tm=8.+hh+((len(lrs)*fk*1.48+12.)if lrs else 5.);sxl=[xd[int(t)]for t in xtks]if(not xn and not bh and xtks)else[]
 rx=(not xn)and(not bh)and sum(_tw(lb,fk)+8. for lb in sxl)>max(60.,W-lm-rm)*.88
 if rx and nx>0:c28=math.cos(math.radians(28.));lm=max(lm,min(W*.4,max([lm]+[(8.+_tw(xd[int(ti)],fk)*c28-((1.-(float(ti)-xlo)/max(1e-12,xhi-xlo))if ix else((float(ti)-xlo)/max(1e-12,xhi-xlo)))*(W-rm))/max(.25,1.-((float(ti)-xlo)/max(1e-12,xhi-xlo)))for ti in xtks[:3]])))
 xh=min(84.,H*.3,max([_tw(lb,fk)for lb in sxl]or[10.])*math.sin(math.radians(28.))+fk+9.)if rx else(fk+8.)
 bm=9.+xh+(fa+8. if p["xl"]else 4.)+fh;px0,py0,pw,ph=ox+lm,oy+tm,max(44.,W-lm-rm),max(44.,H-tm-bm);px1,py1=px0+pw,py0+ph
 sx=lambda v:_mpos(v,xlo,xhi,px1,-pw,xn and lx)if ix else _mpos(v,xlo,xhi,px0,pw,xn and lx);sy=lambda v:_mpos(v,ylo,yhi,py1,-ph,ly)
 svh=lambda v:_mpos(v,ylo,yhi,px1,-pw,lgv)if ix else _mpos(v,ylo,yhi,px0,pw,lgv);sch,sy2=(lambda v:_mpos(v,xlo,xhi,py0,ph,False)),(lambda v:_mpos(v,y2lo,y2hi,py1,-ph,False))
 mv,mc=(svh,sch)if bh else(sy,sx)
 if sa:lay("bg");rc(ox,oy,W,H,_KW);A("</g>")
 lay("axes");y1s,y1l=(PALETTE[0],PALETTE[0])if(y2 and ns==1 and not bh)else(_KA,_KI)
 for t in ytks:
  q=mv(t)
  if bh and px0-.5<=q<=px1+.5:(ln(q,py0,q,py1,_KG,"0.7","3 2.5")if abs(q-px0)>.75 else None);ln(q,py1,q,py1+3.6);tx(q,py1+fk+5.5,fk,"middle",_E(_ftk(t)))
  elif not bh and py0-.5<=q<=py1+.5:(ln(px0,q,px1,q,_KG,"0.7","3 2.5")if abs(q-py1)>.75 else None);ln(px0-3.6,q,px0,q,y1s);tx(px0-6.,q+fk*.34,fk,"end",_E(_ftk(t)),y1l)
 for t in xtks:
  q=mc(t)
  if bh and py0-.5<=q<=py1+.5:ln(px0-3.6,q,px0,q);tx(px0-6.,q+fk*.34,fk,"end",_R(xd[int(t)]))
  elif not bh and px0-.5<=q<=px1+.5:ln(q,py1,q,py1+3.6);tx(q,py1+(7.5 if rx else fk+5.5),fk,"end"if rx else"middle",_E(_ftk(t))if xn else _R(xd[int(t)]),_KI,("rotate(-28 %s %s)"%(f(q),f(py1+7.5)))if rx else"")
 if not lgv and ylo<0<yhi:z0=mv(0.);ln(*(z0,py0,z0,py1)if bh else(px0,z0,px1,z0),_KM,"0.85")
 if y2 and not bh:
  ln(px1,py0,px1,py1,y2c,"1.0");[(ln(px1,sy2(t),px1+3.6,sy2(t),y2c),tx(px1+6.,sy2(t)+fk*.34,fk,"start",_E(_ftk(t)),y2c))for t in y2tks]
  tx(ox+W-11.,(py0+py1)/2.,fa,"middle",_R(p["y2l"]or y2["lb"]),y2c,"rotate(90 %s %s)"%(f(ox+W-11.),f((py0+py1)/2.)))
 ln(px0,py0,px0,py1,_KA if bh else y1s,"1.0");ln(px0,py1,px1,py1,_KA,"1.0")
 if p["xl"]:tx((px0+px1)/2.,py1+xh+fa+3.,fa,"middle",_R(p["xl"]))
 if p["yl"]:tx(ox+12.,(py0+py1)/2.,fa,"middle",_R(p["yl"]),y1l,"rotate(-90 %s %s)"%(f(ox+12.),f((py0+py1)/2.)))
 A("</g>");bpx=mv(ylo if lgv else max(ylo,min(yhi,0.)))
 cal=' data-chart-type=%s data-plot-box="%s,%s,%s,%s" data-val-range="%s,%s" data-x-range="%s,%s" data-log-val="%d" data-log-x="%d" data-invert-x="%d" data-horiz="%d" data-baseline-px="%s"'%(_Q(ct),f(px0),f(py0),f(pw),f(ph),repr(float(ylo)),repr(float(yhi)),repr(float(xlo)),repr(float(xhi)),1 if lgv else 0,1 if(xn and lx)else 0,1 if ix else 0,1 if bh else 0,f(bpx))
 lay("data",cal+(' data-y2-range="%s,%s"'%(repr(float(y2lo)),repr(float(y2hi)))if(y2 and not bh)else""))
 sg_=lambda sid,s,ax="y1":A('<g id="%s" data-series=%s data-axis="%s"><desc>%s</desc>'%(pid(sid),_Q(s["lb"]),ax,_E(", ".join(s["rf"][:20]))))
 def vtx(x_,y_,an,txt):
  rw_=_tw(txt,fk)+4.;rx_=(x_-rw_/2.)if an=="middle"else((x_-2.)if an=="start"else(x_-rw_+2.))
  rc(rx_,y_-fk*.88,rw_,fk*1.12,_KW,' rx="1.2" fill-opacity="0.88" stroke="none" data-role="value-bg"');tx(x_,y_,fk,an,_E(txt),_KD,hl=1,ex=' data-role="value-label"')
 def eb_(c_,yv,ev,col,my=sy,lg=ly,fl=ylo,hz=False):
  if not ev or ev<=0:return
  cl=lg and((yv-ev)<=0 or(yv-ev)<fl*(1-1e-9));a,b,d=my(yv+ev),my(fl if cl else(yv-ev)),(2.6 if hz else 2.8)
  for q in(((b,c_,a,c_),(a,c_-d,a,c_+d))+(()if cl else((b,c_-d,b,c_+d),))if hz else((c_,a,c_,b),(c_-d,a,c_+d,a))+(()if cl else((c_-d,b,c_+d,b),))):ln(*q,col,"0.95")
 vpl_=[]
 def dls(sid,s,col,mk,dsh,sw,mr,my,lg,fl,wl,sv_,ax="y1"):
  sg_(sid,s,ax)
  if wl:
   segs,cur=[],[]
   for xi,yi in zip(xv,s["v"]):
    if xi is None or yi is None:(segs.append(list(cur)),cur.clear())if cur else None
    else:cur.append((sx(xi),my(yi)))
   if cur:segs.append(list(cur))
   for sg in segs:
    if len(sg)>=2:A('<path d="M %s" fill="none" stroke="%s" stroke-width="%s" stroke-linejoin="round" data-role="line-seg"%s/>'%(" L ".join("%s,%s"%(f(a),f(b))for a,b in sg),col,sw,(' stroke-dasharray="%s"'%dsh)if dsh else""))
  for j,(xi,yi,ei,vel)in enumerate(zip(xv,s["v"],s["e"],s["ve"])):
   if xi is None or yi is None:continue
   cx,cy=sx(xi),my(yi);eb_(cx,yi,ei,col,my,lg,fl);A(_mk(mk,cx,cy,mr,col,_da("point",s["lb"],j,yi,' data-axis="%s"'%ax)))
   if sv_ and vel:
    ly_=my(yi+(ei or 0.))-5.
    if any(abs(cx-px_)<36. and abs(ly_-py_)<12. for px_,py_ in vpl_):ly_=my(yi-(ei or 0.))+fk+4.5
    vpl_.append((cx,ly_));vtx(cx,ly_,"middle",vel)
  A("</g>")
 nrc=[]
 if ct in("line","scatter"):
  for i,s in enumerate(ss):c=scol(i,s);dls("series-%d"%(i+1),s,c,MARKERS[i%len(MARKERS)],DASHES[i%len(DASHES)],"2.1"if(hsh and c==FOCAL_COLOR)else"1.65",3.2 if ct=="line"else 3.5,sy,ly,ylo,ct=="line",sv)
  if ct=="scatter":nrc.extend((sx(xi),py1-6.,s["lb"],j,"middle")for s in ss for j,(xi,yi)in enumerate(zip(xv,s["v"]))if xi is not None and yi is None)
 elif ct in("bar","grouped_bar","barh"):
  bw=((ph if bh else pw)/max(1,nx))*(.74 if ns>1 else .56)/max(1,ns)
  for i,s in enumerate(ss):
   rps=s["rp"];sg_("series-%d"%(i+1),s)
   for j,(yi,ei,vel)in enumerate(zip(s["v"],s["e"],s["ve"])):
    c=mc(j)+(i-(ns-1)/2.)*bw
    if yi is not None:
     vp=mv(yi);lp,ln_=min(vp,bpx),max(.5,abs(vp-bpx));fc_,sc_=bcol(i,s,j)
     rc(*((lp,c-bw*.45,ln_,bw*.9)if bh else(c-bw*.45,lp,bw*.9,ln_)),fc_,' fill-opacity="0.93" stroke="%s" stroke-width="0.65"'%sc_+_da("bar",s["lb"],j,yi,(' data-err="%s"'%repr(float(ei)))if ei is not None else""));eb_(c,yi,ei,_KI,mv,lgv,ylo,bh)
    else:nrc.append((bpx+5.,c+fk*.34,s["lb"],j,"start")if bh else(c,bpx-4.5,s["lb"],j,"middle"))
    for rv,jf in(rps[j]if j<len(rps)else()):
     if(not lgv)or rv>0:pr_,qr_=(mv(rv),c+jf*bw*.42)if bh else(c+jf*bw*.42,mv(rv));A('<circle cx="%s" cy="%s" r="2.0" fill="%s" fill-opacity="0.86" stroke="%s" stroke-width="0.75" data-role="replicate"/>'%(f(pr_),f(qr_),_KW,_KI))
    if sv and yi is not None and vel:
     tv=max([yi+(ei or 0.)]+[r[0]for r in(rps[j]if j<len(rps)else())])if yi>=0 else(yi-(ei or 0.))
     vtx(*((mv(tv)+(4.5 if yi>=0 else-4.5),c+fk*.34,"start"if yi>=0 else"end")if bh else(c,mv(tv)-4. if yi>=0 else mv(tv)+fk+2.,"middle")),vel)
   A("</g>")
 elif ct=="box":
  bw=(pw/max(1,nx))*(.68 if ns>1 else .46)/max(1,ns)
  for i,s in enumerate(ss):
   col,rps=scol(i,s),s["rp"];sg_("series-%d"%(i+1),s)
   for j,(yi,ei,vel)in enumerate(zip(s["v"],s["e"],s["ve"])):
    c=sx(j)+(i-(ns-1)/2.)*bw;vs_=sorted(r[0]for r in(rps[j]if j<len(rps)else()))
    if len(vs_)>=3:
     q1,med,q3,vl_,vh_=(_qtl(vs_,q)for q in(.25,.5,.75,0.,1.));y1_,y3_,ym_,yl_,yh_=sy(q1),sy(q3),sy(med),sy(vl_),sy(vh_)
     [ln(*q_,_KI,"0.95")for q_ in((c,yh_,c,y3_),(c,y1_,c,yl_),(c-bw*.24,yh_,c+bw*.24,yh_),(c-bw*.24,yl_,c+bw*.24,yl_))]
     rc(c-bw*.42,min(y1_,y3_),bw*.84,max(1.,abs(y1_-y3_)),col,' fill-opacity="0.34" stroke="%s" stroke-width="1.05"'%col+_da("box",s["lb"],j,med))
     ln(c-bw*.42,ym_,c+bw*.42,ym_,_KI,"1.6",ex=_da("box-median",s["lb"],j,med))
     [A('<circle cx="%s" cy="%s" r="2.0" fill="%s" stroke="%s" stroke-width="0.7" data-role="replicate"/>'%(f(c+jf*bw*.3),f(sy(rv)),col,_KW))for rv,jf in rps[j]]
    elif yi is not None:eb_(c,yi,ei,_KI,sy,ly,ylo,False);A(_mk(MARKERS[i%len(MARKERS)],c,sy(yi),3.4,col,_da("point",s["lb"],j,yi,' data-axis="y1"')))
    else:nrc.append((c,py1-5.5,s["lb"],j,"middle"))
    if sv and yi is not None and vel:vtx(c,sy(max(vs_)if vs_ else(yi+(ei or 0.)))-4.,"middle",vel)
   A("</g>")
 elif ct=="stacked_bar":
  bw,pb,nb,ap=(pw/max(1,nx))*.56,[0.]*nx,[0.]*nx,[False]*nx
  for i,s in enumerate(ss):
   sg_("series-%d"%(i+1),s)
   for j,yi in enumerate(s["v"]):
    if yi is None:continue
    ap[j]=True;b0=pb[j]if yi>=0 else nb[j];b1=b0+yi;(pb if yi>=0 else nb).__setitem__(j,b1);y0p,y1p=sy(b0),sy(b1)
    rc(sx(j)-bw/2.,min(y0p,y1p),bw,max(.5,abs(y0p-y1p)),scol(i,s),' fill-opacity="0.93" stroke="%s" stroke-width="0.6"'%_KI+_da("bar-stack",s["lb"],j,yi,' data-base="%s"'%repr(float(b0))))
   A("</g>")
  nrc.extend((sx(j),bpx-4.5,ss[0]["lb"]if ss else"",j,"middle")for j in range(nx)if not ap[j])
  if sv:
   for j in range(nx):
    if pb[j]>0:vtx(sx(j),sy(pb[j])-4.,"middle",_fdv(pb[j]))
    if nb[j]<0:vtx(sx(j),sy(nb[j])+fk+2.,"middle",_fdv(nb[j]))
 [ln(sx(z["x0"]),sy(z["y0"]),sx(z["x1"]),sy(z["y1"]),PALETTE[z["si"]%len(PALETTE)],"1.25","5 3")for z in fits]
 if y2 and not bh:dls("series-y2",y2,y2c,MARKERS[ns%len(MARKERS)],"4 2.5","1.55",3.,sy2,False,y2lo,True,False,"y2")
 A("</g>");lay("annotations")
 for nx_,ny_,slb,ji,anc in nrc:tx(nx_,ny_,max(6.2*PX_PER_PT,fk*.94),anc,"N/R",NR_COLOR,fst="italic",hl=1,ex=' data-nr="true" data-series=%s data-index="%d"'%(_Q(slb),ji))
 if ct=="line"and p.get("gaps")and not bh:
  fg=max(6.4*PX_PER_PT,fk*.96);hw_,hh_,pl=max(14.,_tw("N/R",fg)*.6+4.),max(8.,fg*.68+3.),[]
  for gp in p["gaps"]:
   if xn and lx and gp["x"]<=0:continue
   gx_=sx(gp["x"]);gy0=sy(gp["y"])if(gp["y"]is not None and(not ly or gp["y"]>0))else(py0+ph*.5)
   cy_=next((cd for dy_ in(0.,-ph*.08,ph*.08,-ph*.16,ph*.16)for cd in(max(py0+hh_+3.,min(py1-hh_-3.,gy0+dy_)),)if not any(abs(px_-gx_)<2*hw_ and abs(py_-cd)<2*hh_ for px_,py_ in pl)),max(py0+hh_+3.,min(py1-hh_-3.,gy0)))
   tx(gx_,cy_+fg*.34,fg,"middle","N/R",NR_COLOR,fst="italic",hl=1,ex=' data-nr="true" data-series=%s data-index="%d"'%(_Q(gp["series"]),gp["idx"]));pl.append((gx_,cy_))
 if fits:
  ff,fls=6.8*PX_PER_PT,[z["t"]for z in fits];fw_,fh_,fc=max(_tw(fl,ff)for fl in fls)+10.,len(fls)*ff*1.28+6.,p["fc"]
  bx_,by_=(px0+6. if"L"in fc else px1-fw_-6.),(py0+5. if"T"in fc else py1-fh_-5.)
  A('<g id="%s">'%pid("fit-stats"));rc(bx_,by_,fw_,fh_,_KW,' rx="2" fill-opacity="0.90" stroke="#cbd5e1" stroke-width="0.7"')
  [tx(bx_+5.,by_+3.+ff*(.94+fi*1.28),ff,"start",_R(fl))for fi,fl in enumerate(fls)];A("</g>")
 for bi,sb in enumerate(sbl,1):
  a_,b_,yb_,yt_=mc(sb["a"]),mc(sb["b"]),mv(sb["yb"]),mv(sb["yt"]);pb_=(yb_,a_,yt_,a_,yt_,b_,yb_,b_)if bh else(a_,yb_,a_,yt_,b_,yt_,b_,yb_)
  A('<g id="%s"><path d="M %s,%s L %s,%s L %s,%s L %s,%s" fill="none" stroke="%s" stroke-width="0.95"/>'%((pid("sig-bracket-%d"%bi),)+tuple(f(v)for v in pb_)+(_KD,)))
  if sb.get("lb"):tx(*((yt_+4.,(a_+b_)*.5+fk*.34,fk,"start")if bh else((a_+b_)*.5,yt_-2.8,fk,"middle")),_R(sb["lb"]))
  A("</g>")
 for ir,rl in enumerate(refs,1):
  ct_,rcol,rdsh=("<desc>%s</desc>"%_E(str(rl["s"])))if rl.get("s")else"",rl.get("color")or _KM,rl.get("dash")or"4 3"
  if rl.get("y")is not None and not bh:yy=sy(float(rl["y"]));A('<g id="%s">%s'%(pid("ref-y-%d"%ir),ct_));ln(px0,yy,px1,yy,rcol,"1.0",rdsh);(tx(px1-3.,yy-3.5,fk,"end",_R(rl["lb"]),rcol,hl=1)if rl.get("lb")else None);A("</g>")
  if rl.get("x")is not None and(bh or xn):xx=(svh if bh else sx)(float(rl["x"]));A('<g id="%s">%s'%(pid("ref-x-%d"%ir),ct_));ln(xx,py0,xx,py1,rcol,"1.0",rdsh);(tx(xx+3.5,py0+fk+2.,fk,"start",_R(rl["lb"]),rcol,hl=1)if rl.get("lb")else None);A("</g>")
 _foot_tx(p,ox,oy,H,tx);A("</g>");lay("legend")
 if lrs:
  mrw=max(rw for _,rw in lrs);lbw=min(W-18.,mrw+18.);lbx,lby,lbh=ox+(W-lbw)/2.,oy+8.+hh+1.5,len(lrs)*fk*1.48+6.
  rc(lbx,lby,lbw,lbh,_KB,' rx="4" stroke="#e2e8f0" stroke-width="0.8"');ly0=lby+3.2+fk*.9
  for ri,(rit,rw)in enumerate(lrs):
   cx_,cy_=max(lbx+8.,ox+(W-rw)/2.),ly0+ri*fk*1.48
   for(lb,col,mk,dsh,sw_),iw in rit:
    if sw_:rc(cx_,cy_-6.,11.,7.2,col,' fill-opacity="0.93" stroke="%s" stroke-width="0.6"'%_KI)
    else:ln(cx_,cy_-2.4,cx_+22.,cy_-2.4,col,"1.6",dsh);A(_mk(mk,cx_+11.,cy_-2.4,2.7,col))
    tx(cx_+(15. if sw_ else 26.),cy_+.5,fk,"start",_R(lb));cx_+=iw
 A("</g>");A(_title_g(p,ox,oy,lay,tx));return out

# --- Genuine SVG-parsed verification ---
def _gval(el,cal):
 tg,rl=_ltag(el),el.get("data-role")or"";bx,by,bw,bh=[float(x)for x in cal["plot_box"].split(",")];vlo,vhi=[float(x)for x in cal["val_range"].split(",")]
 lg,hz,ix,bp=cal.get("log_val")=="1",cal.get("horiz")=="1",cal.get("invert_x")=="1",float(cal.get("baseline_px",by+bh))
 inv=lambda px,p0,sp,lo,hi,il:lo if abs(sp)<1e-12 else(10.**(_lg(lo)+((px-p0)/sp)*(_lg(hi)-_lg(lo)))if il else lo+((px-p0)/sp)*(hi-lo))
 if rl=="bar"and tg=="rect":
  x,y,w,h=(float(el.get(a)or 0.)for a in("x","y","width","height"))
  return inv((x+w)if abs((x+w)-bp)>=abs(x-bp)else x,bx+bw if ix else bx,-bw if ix else bw,vlo,vhi,lg)if hz else inv(y if abs(y-bp)>=abs((y+h)-bp)else(y+h),by+bh,-bh,vlo,vhi,lg)
 if rl=="bar-stack"and tg=="rect":dv=(float(el.get("height")or 0.)/max(1e-12,bh))*(vhi-vlo);return dv if float(el.get("data-base")or 0.)>=0 else-dv
 if rl=="point":
  ax=el.get("data-axis")or"y1";lo_,hi_,lg_=([float(x)for x in cal["y2_range"].split(",")]+[False])if(ax=="y2"and cal.get("y2_range"))else(vlo,vhi,lg)
  cy=float(el.get("cy")or 0.)if tg=="circle"else(float(el.get("y")or 0.)+.5*float(el.get("height")or 0.)if tg=="rect"else((lambda ys:.5*(min(ys)+max(ys))if ys else None)([float(n)for n in _NRE.findall(el.get("d")or"")][1::2])if tg=="path"else None))
  return inv(cy,by+bh,-bh,lo_,hi_,lg_)if cy is not None else None
 return inv(float(el.get("y1")or 0.),by+bh,-bh,vlo,vhi,lg)if(rl=="box-median"and tg=="line")else None

def verify_chart_svg(svg_path,spec,parsed_series):
 """Re-parse SVG XML; verify visible labels, plotted data-value & actual geometry, N/R gaps, and hygiene."""
 root=ET.fromstring(svg_path.encode("utf-8"))if(isinstance(svg_path,str)and svg_path.lstrip().startswith("<"))else ET.parse(svg_path).getroot()
 errs,mlabs,hyg,seen,texts,nrs=[],[],True,set(),[],[]
 for el in root.iter():
  t,eid=_ltag(el),el.get("id")
  if t in("polygon","linearGradient","radialGradient","feDropShadow"):errs.append("forbidden <%s>"%t);hyg=False
  if t=="path"and re.search(r"[Aa]\s*[-+\d.]",el.get("d")or""):errs.append("forbidden A/a arc");hyg=False
  if eid:
   if eid in seen:errs.append("duplicate id %r"%eid);hyg=False
   seen.add(eid)
  if t=="text":
   s=re.sub(r"\s+"," ","".join(el.itertext())).strip()
   if s:texts.append(s)
   if el.get("data-nr")=="true"or s=="N/R":nrs.append((el.get("data-series"),el.get("data-index"),s))
 blob=" || ".join(texts);panels=parsed_series["panels"]if(isinstance(parsed_series,dict)and"panels"in parsed_series)else(parsed_series if(isinstance(parsed_series,list)and parsed_series and isinstance(parsed_series[0],dict)and"series"in parsed_series[0])else[{"spec":spec or{},"series":parsed_series or[]}])
 dls=[el for el in root.iter()if el.get("data-chart-type")is not None]
 if not dls:return{"plotted_equals_source":False,"verified_points":0,"nr_gaps_verified":0,"hygiene_ok":hyg,"missing_labels":mlabs,"errors":errs+["no layer-data found"]}
 vpts=ngaps=0
 for pi,pi_ in enumerate(panels):
  if pi>=len(dls):errs.append("panel %d missing"%pi);continue
  dl=dls[pi];ct=dl.get("data-chart-type")or""
  cal={k:dl.get("data-"+k.replace("_","-"))for k in("plot_box","val_range","x_range","y2_range","log_val","log_x","horiz","invert_x","baseline_px")}
  cal["plot_box"],cal["val_range"],cal["x_range"]=cal["plot_box"]or"0,0,100,100",cal["val_range"]or"0,1",cal["x_range"]or"0,1"
  vlo,vhi=[float(x)for x in cal["val_range"].split(",")];gtol=max(1e-3,max(abs(vhi-vlo),1e-6)*.025);pld,bms,utg={},{},[]
  for el in dl.iter():
   tg,rl=_ltag(el),el.get("data-role")or"";sk,ix=el.get("data-series")or"",el.get("data-index")
   if rl in("bar","bar-stack","point","cell")and ix and ix.isdigit():pld[(sk,int(ix))]=el
   elif rl=="box-median"and ix and ix.isdigit():bms[(sk,int(ix))]=el
   elif rl=="box"and ix and ix.isdigit():pld.setdefault((sk,int(ix)),el)
   elif tg=="rect"and rl not in("cell-missing","value-label","value-bg",""):utg.append(el)
  for sg in dl:
   if _ltag(sg)=="g"and sg.get("data-series")is not None:utg.extend(ch for ch in sg if _ltag(ch)=="rect"and not ch.get("data-role"))
  if utg:errs.append("untagged <rect> in data series")
  bx,_,bw,_=[float(x)for x in cal["plot_box"].split(",")];xlo,xhi=[float(x)for x in cal["x_range"].split(",")];lpts={}
  if ct=="line":
   for sg in dl:
    if _ltag(sg)=="g"and sg.get("data-series")is not None:lpts[sg.get("data-series")]=[p for ch in sg if _ltag(ch)=="path"and ch.get("data-role")=="line-seg"for ns_ in([float(n)for n in _NRE.findall(ch.get("d")or"")],)for p in zip(ns_[0::2],ns_[1::2])]
  esx=lambda v:_mpos(v,xlo,xhi,bx+bw,-bw,cal["log_x"]=="1")if cal["invert_x"]=="1"else _mpos(v,xlo,xhi,bx,bw,cal["log_x"]=="1");xvs=pi_.get("x_vals")
  for s in(pi_.get("series")or[]):
   slb=format_rich_unicode(s.get("label")or s.get("name")or s.get("lb")or s.get("key")or"")
   vals=s.get("values")if"values"in s else s.get("v",[]);reps=s.get("replicates")if"replicates"in s else s.get("reps",s.get("rp",[]))
   for j,ev in enumerate(vals):
    if ev is None:
     if(slb,j)in pld or(slb,j)in bms:errs.append("missing_point_plotted:(%s,%d)"%(slb,j));continue
     if ct=="line"and xvs and j<len(xvs)and xvs[j]is not None and any(abs(px_-esx(float(xvs[j])))<=1.2 for px_,_ in lpts.get(slb,())):errs.append("missing_point_plotted:line(%s,%d)"%(slb,j));continue
     if ct!="stacked_bar"and not(any((ns==slb and ni==str(j))for ns,ni,_ in nrs)or any(t=="N/R"for _,_,t in nrs)):errs.append("missing_nr_annotation:(%s,%d)"%(slb,j))
     else:ngaps+=1
     continue
    el=pld.get((slb,j))
    if el is None:errs.append("missing_plotted_point:(%s,%d)"%(slb,j));continue
    try:dvn=float(el.get("data-value"))
    except(TypeError,ValueError):errs.append("bad data-value:(%s,%d)"%(slb,j));continue
    tgt=float(ev)
    if ct=="box"and j<len(reps):
     rn=[r[0]if isinstance(r,(list,tuple))else r for r in(reps[j]or[])]
     if len(rn)>=3:tgt=_qtl(sorted(rn),.5)
    if not _mc(dvn,tgt,rel_tol=1e-5,abs_tol=1e-6):errs.append("value_mismatch:(%s,%d)%g!=%g"%(slb,j,dvn,tgt));continue
    if ct!="heatmap":
     gv=_gval(bms.get((slb,j),el)if ct=="box"else el,cal)
     if gv is not None and abs(gv-tgt)>(max(gtol,abs(tgt)*.035)if cal["log_val"]=="1"else gtol):errs.append("geometry_mismatch:(%s,%d)%g!=%g"%(slb,j,gv,tgt));continue
    vpts+=1
  ps=pi_.get("spec")or{}
  for k in("title","xlabel","ylabel"):
   v=format_rich_unicode(str(ps.get(k)or"").strip())
   if v and v not in blob and v[:14]not in blob:
    ws=[w for w in v.split()if len(w)>=3]
    if not ws or not all(w in blob for w in ws[:3]):mlabs.append("%s:%s"%(k,v))
  if pi_.get("x_raw")and not pi_.get("x_num"):mlabs.extend("cat:%s"%cf for cat in pi_["x_raw"]for cf in(format_rich_unicode(str(cat)),)if cf and cf not in blob)
 if mlabs:errs.append("missing_labels: %s"%", ".join(mlabs[:8]))
 return{"plotted_equals_source":not errs,"verified_points":vpts,"nr_gaps_verified":ngaps,"hygiene_ok":hyg,"missing_labels":mlabs,"errors":errs}

# --- Public API: render_chart(spec_dict, input_dir, out_svg_path) ---
def _ltbl(sp,idir):
 if sp.get("rows")is not None or isinstance(sp.get("data"),(list,dict)):
  obj=sp.get("rows")if sp.get("rows")is not None else sp.get("data");hs,rows=_j2tbl(obj,{})
  return{"path":"<inline>","sha256":_shab(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()),"sheet":None,"json_path":None,"headers":hs,"rows":rows,"row_nums":list(range(1,len(rows)+1)),"raw_count":len(rows),"footnotes":[],"warnings":[]},"<inline>"
 rd,sh=sp.get("data"),sp.get("sheet")
 if isinstance(rd,str)and"#"in rd and rd.split("#",1)[0].lower().endswith((".xlsx",".xls",".xlsm")):rd,sh_=rd.split("#",1);sh=sh or(sh_.strip()or None)
 dp,rel=_rdp(rd,idir);return load_table(dp,sheet=sh,json_path=sp.get("json_path")),rel

_opath=lambda out,sp:None if out is None else(os.path.abspath(str(out))if str(out).lower().endswith(".svg")else os.path.abspath(os.path.join(str(out),(re.sub(r"[^\w.\-]+","_",os.path.basename(str(sp.get("name")or sp.get("id")or"chart"))).strip("_.")or"chart")+".svg")))
def _dm(rel,tbl,pr):
 alls=pr["ss"]+([pr["y2"]]if pr.get("y2")else[])
 return{"source_file":rel,"source_sha256":tbl["sha256"],"sheet":tbl.get("sheet"),"rows_total":tbl["raw_count"],"x_column":pr["xc"],"y_columns":list(pr["ycs"]),"chart_type":pr["ct"],"series":[{"name":s["name"],"column":s["col"],"axis":s["ax"],"n":sum(1 for v in s["v"]if v is not None),"n_missing":sum(1 for v in s["v"]if v is None),"values_sha256":_shab(json.dumps([None if v is None else repr(float(v))for v in s["v"]],separators=(",",":")).encode()),"refs":list(dict.fromkeys(s.get("rf")or()))}for s in alls]}

def _emit(pmm,W,H,fid,title,desc,body,out,sp,ir,audit,dm,warns,cnts):
 svg="\n".join(['<?xml version="1.0" encoding="UTF-8"?>','<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="%.2fmm" height="%.2fmm" viewBox="0 0 %s %s" font-family=%s data-tracefig="%s" data-fig=%s>'%(pmm[0],pmm[1],_fmt(W),_fmt(H),_Q(FONT_STACK),CHART_VERSION,_Q(fid)),"<title>%s</title>"%_E(title or fid),"<desc>%s</desc>"%_E(desc)]+body+["</svg>"])+"\n"
 op=_opath(out,sp)
 if op:_wtxt(op,svg)
 return{"svg_path":op,"svg":svg,"ir":ir,"chart_audit":audit,"width_mm":pmm[0],"height_mm":pmm[1],"page_mm":pmm,"fig":fid,"name":str(sp.get("name")or fid),"title":title,"renderer":"forge_stdlib_svg","plotted_equals_source":audit["plotted_equals_source"],"data_mapping":dm,"warnings":warns,"counts":cnts}

def render_chart(spec_dict,input_dir,out_svg_path=None,tools=None,timeout=30.0):
 del tools,timeout
 if not isinstance(spec_dict,dict):raise ValueError("spec_dict must be a dict")
 if str(spec_dict.get("chart_type")or"bar").strip().lower()=="subplots":return _render_subplots(spec_dict,input_dir,out_svg_path)
 tbl,rel=_ltbl(spec_dict,input_dir);pmm=_pmm(spec_dict);W,H=pmm[0]*PX_PER_MM,pmm[1]*PX_PER_MM;fid=str(spec_dict.get("id")or spec_dict.get("name")or"fig1")
 pr=_ex_prep(tbl,spec_dict,W,H);hgw=any("(gap, not 0)"in str(w)for w in pr["warns"]);warns=[w for w in tbl["warnings"]if not(hgw and str(w).startswith("missing->None:"))]+list(pr["warns"])
 body=_rpanel(pr,0.,0.,W,H,"",True);alls=pr["ss"]+([pr["y2"]]if pr.get("y2")else[])
 dm=_dm(rel,tbl,pr)
 if pr["fit_meta"]:dm["fit"]=pr["fit_meta"]
 ir={"chart_type":pr["ct"],"eff_type":pr["et"],"title":pr["t"],"subtitle":str(spec_dict.get("subtitle")or"").strip(),"xlabel":pr["xl"],"ylabel":pr["yl"],"y2label":pr["y2l"],"x_raw":list(pr["xr"]),"series":[{"name":s["name"],"column":s["col"],"axis":s["ax"],"values":s["v"],"errors":s["e"]}for s in alls],"source_file":rel,"source_sha256":tbl["sha256"],"footnotes":tbl.get("footnotes")or[],"width_mm":pmm[0],"height_mm":pmm[1]}
 cnts={"series":len(alls),"points":sum(1 for s in alls for v in s["v"]if v is not None),"missing_points":sum(1 for s in alls for v in s["v"]if v is None)}
 res=_emit(pmm,W,H,fid,pr["t"],"source=%s | sha256=%s | rows=%d | renderer=forge_stdlib_svg"%(rel,tbl["sha256"],tbl["raw_count"]),body,out_svg_path,spec_dict,ir,{"plotted_equals_source":False},dm,warns,cnts)
 audit=verify_chart_svg(res["svg_path"]or res["svg"],spec_dict,[{"spec":spec_dict,"series":alls,"x_raw":pr["xr"],"x_vals":pr["xv"],"x_num":pr["xn"]}])
 res["chart_audit"]=audit;res["plotted_equals_source"]=res["data_mapping"]["plotted_equals_source"]=audit["plotted_equals_source"];return res

def _render_subplots(sp,idir,out):
 panels=sp.get("panels")or[]
 if not isinstance(panels,list)or not panels:raise ValueError("subplots requires non-empty 'panels'")
 m=re.match(r"^(\d+)\s*[xX\u00d7]\s*(\d+)$",str(sp.get("layout")or"").strip().lower())
 nr,nc=(max(1,int(m.group(1))),max(1,int(m.group(2))))if m else((max(1,int(sp.get("rows")or 1)),max(1,int(sp.get("cols")or math.ceil(len(panels)/max(1,int(sp.get("rows")or 1))))))if(sp.get("rows")or sp.get("cols"))else(int(math.ceil(len(panels)/(2 if len(panels)>=2 else 1))),2 if len(panels)>=2 else 1))
 sc=dict(sp)
 if not any(k in sc for k in("page","w_mm","width_mm")):sc["page"]="double"if nc>=2 else"single"
 if not any(k in sc for k in("h_mm","height_mm"))and nr>=2:sc["height_mm"]=round(min(240.,78.*nr+22.),2)
 pmm=_pmm(sc);W,H=pmm[0]*PX_PER_MM,pmm[1]*PX_PER_MM;fid=str(sp.get("id")or sp.get("name")or"fig1")
 st,ss_=format_rich_unicode(str(sp.get("title")or"").strip()),format_rich_unicode(str(sp.get("subtitle")or"").strip())
 ft,fsub,fn=10.2*PX_PER_PT,7.4*PX_PER_PT,6.5*PX_PER_PT;tl,subl=_wrap(st,max(60.,W-24.),ft,True),_wrap(ss_,max(60.,W-24.),fsub)
 th=(len(tl)*ft*1.24+4. if tl else 0.)+(len(subl)*fsub*1.25+4. if subl else 0.);th+=6. if th>0 else 0.
 foot=[(ln,col)for txt,col in((format_rich_unicode(str(sp.get("source_note")or"").strip()),_KS),(format_rich_unicode(str(sp.get("conflict_note")or"").strip()),NR_COLOR))if txt for ln in _wrap(txt,max(60.,W-24.),fn)]
 bh=(len(foot)*fn*1.28+8.)if foot else 0.;cw,ch=(W-8.*(nc-1))/nc,(H-th-bh-8.*(nr-1))/nr
 body=[];_,lay,rc,_,tx=_sctx(body,"",True);lay("bg");rc(0,0,W,H,_KW);body.append("</g>");warns,vp,irp,dmp,shas,ts,tp,tm=[],[],[],[],[],0,0,0
 for idx,ps0 in enumerate(panels):
  ps=dict(ps0);ps.setdefault("panel_label",chr(ord("a")+idx))
  if not ps.get("data")and ps.get("rows")is None and sp.get("data"):ps["data"]=sp["data"]
  if not ps.get("sheet")and sp.get("sheet"):ps["sheet"]=sp["sheet"]
  tbl,rel=_ltbl(ps,idir);pr=_ex_prep(tbl,ps,cw,ch);shas.append("%s:%s"%(rel,tbl["sha256"][:12]));warns.extend("[%s] %s"%(ps["panel_label"],w)for w in(tbl["warnings"]+pr["warns"]))
  ri,ci=divmod(idx,nc);ox,oy=ci*(cw+8.),th+ri*(ch+8.)
  body.append('<g id="panel-%d" data-panel=%s>'%(idx,_Q(str(ps["panel_label"]))));body.extend(_rpanel(pr,ox,oy,cw,ch,"p%d-"%idx,False));body.append("</g>")
  alls=pr["ss"]+([pr["y2"]]if pr.get("y2")else[]);vp.append({"spec":ps,"series":alls,"x_raw":pr["xr"],"x_vals":pr["xv"],"x_num":pr["xn"]})
  dmp.append(_dm(rel,tbl,pr));irp.append({"panel_label":ps["panel_label"],"chart_type":pr["ct"],"title":pr["t"],"series":[{"name":s["name"],"values":s["v"],"errors":s["e"]}for s in alls]})
  ts+=len(alls);tp+=sum(1 for s in alls for v in s["v"]if v is not None);tm+=sum(1 for s in alls for v in s["v"]if v is None)
 if tl or subl:body.append(_title_g({"ft":ft,"fsub":fsub,"tl":tl,"subl":subl},0.,0.,lay,tx))
 if foot:lay("footer");_foot_tx({"fn":fn,"footer":foot},0.,0.,H,tx);body.append("</g>")
 res=_emit(pmm,W,H,fid,st,"subplots=%dx%d | sources=%s | renderer=forge_stdlib_svg"%(nr,nc,";".join(shas)),body,out,sp,{"chart_type":"subplots","layout":"%dx%d"%(nr,nc),"title":st,"panels":irp,"width_mm":pmm[0],"height_mm":pmm[1]},{"plotted_equals_source":False},{"chart_type":"subplots","panels":dmp},warns,{"series":ts,"points":tp,"missing_points":tm})
 audit=verify_chart_svg(res["svg_path"]or res["svg"],sp,{"panels":vp});res["chart_audit"]=audit;res["plotted_equals_source"]=res["data_mapping"]["plotted_equals_source"]=audit["plotted_equals_source"];return res

def main(argv=None):
 ap=argparse.ArgumentParser(description="TraceFig-Forge stdlib chart v"+CHART_VERSION)
 ap.add_argument("spec");ap.add_argument("--out",default=None);ap.add_argument("--out-dir",default=None);ap.add_argument("--input-dir",default=None)
 a=ap.parse_args(argv);sp=os.path.abspath(a.spec);id_=os.path.abspath(a.input_dir or os.path.dirname(sp)or".");ot=a.out or a.out_dir or os.path.dirname(sp)or"."
 raw=json.loads(_rtxt(sp));fs=(raw["figs"]if isinstance(raw.get("figs"),list)else[raw])if isinstance(raw,dict)else(raw if isinstance(raw,list)else[])
 if not fs:raise ValueError("empty chart spec")
 for fg in fs:
  r=render_chart(fg,id_,ot);au=r["chart_audit"]
  print("CHART_OK path=%s verified=%s points=%d nr_gaps=%d errors=%d"%(r["svg_path"],au["plotted_equals_source"],au["verified_points"],au["nr_gaps_verified"],len(au["errors"])))
  if not au["plotted_equals_source"]:
   for err in au["errors"]:sys.stderr.write("  AUDIT_ERR: %s\n"%err)
   return 2
 return 0

_format_rich_unicode=format_rich_unicode
if __name__=="__main__":
 try:sys.exit(main())
 except Exception as _e:sys.stderr.write("CHART_ERR: %s\n"%_e);sys.exit(1)
