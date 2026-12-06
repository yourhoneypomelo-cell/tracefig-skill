# -*- coding: utf-8 -*-
"""TraceFig pure-stdlib SVG chart engine (v0.2.0). Zero matplotlib/polygon/A-arc."""
import sys;sys.dont_write_bytecode=True;import argparse,csv,hashlib,io,json,math,os,re;import xml.etree.ElementTree as ET;_lg,_fl,_cl,_mc,_is=math.log10,math.floor,math.ceil,math.isclose,isinstance;from xml.sax.saxutils import escape as _E,quoteattr as _Q
_A,_B,_C,_D,_F,_G,_H,_I,_q0,_q1,_q2,_q3,_q4,_q5,_q6,_q7=dict,list,str,len,sorted,range,max,min,' fill-opacity="0.92" stroke="#0f172a" stroke-width="0.55"','stacked_bar','plotted_equals_source','series','middle','grouped_bar','missing_point_plotted','column'
_Z,_Y=enumerate,float
try:import tf_ingest as tf_core
except ImportError:tf_core=None
VERSION=CHART_VERSION="0.2.0";PX_PER_MM,PX_PER_PT=96./25.4,96./72.;_PM,_PP=PX_PER_MM,PX_PER_PT;CHART_TYPES=("line","bar",_q5,_q1,"barh","scatter","dual_axis","box");PAGE_WIDTHS_MM={"single":90.,"double":180.,"slide":254.}
PALETTE=_PL=["#0072b2","#c2410c","#0f766e","#9d174d","#6d28d9","#334155","#713f12"]
MARKERS,DASHES=_MK,_DS=["o","s","^","D","v"],["","6 3","2 2.5","6 2.5 2 2.5"]
_K0,_K1,_K2,_K3,_KE,_KW="#0f172a","#334155","#64748b","#475569","#1e293b","#ffffff"
_SUPC=u"\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207b\u207a";_SUP,_SUB=_C.maketrans("0123456789-+",_SUPC),_C.maketrans("0123456789-+",u"\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089\u208b\u208a")
_SMAP,_DMAP=_A(zip((ord(c)for c in _SUPC),"0123456789-+")),{ord(c):"-"for c in u"\u2212\u2010\u2011\u2012\u2013\u2014\ufe63\uff0d"}
_BP=[tuple(x.split(":"))for x in"Pichia:pastoris Komagataella:phaffii Escherichia:coli Saccharomyces:cerevisiae Bacillus:subtilis Arabidopsis:thaliana Drosophila:melanogaster Caenorhabditis:elegans Homo:sapiens Mus:musculus Staphylococcus:aureus Pseudomonas:aeruginosa".split()]
_IT_L=re.compile(r"(?<![A-Za-z])(in vitro|in vivo|in situ|in silico|ex vivo|de novo)(?![A-Za-z])",re.I);_IT_B=re.compile(r"(?<![A-Za-z])("+"|".join([g+" "+s for g,s in _BP]+[r"%s\.\s?%s"%(g[0],s)for g,s in _BP])+r")(?![A-Za-z])")
_IT_F=re.compile(r"\b(?:in\s+(?:vitro|vivo|situ|silico)|ex\s+vivo|de\s+novo|[EKSMBAPDCH]\.\s?(?:"+"|".join(s for _,s in _BP)+")|"+"|".join(g for g,_ in _BP)+r")\b",re.I)
_CHEM_R=re.compile(r"(?<![A-Za-z0-9])("+"|".join(_F((re.escape(k)for k in"H2SO4 H2O2 H2O SO2 SO3 O2 O3 N2 CO2 CH4 C2H4 C2H6 C2H2 C3H6 C3H8 H2 NH3 NO2 NO3 N2O H2S H3PO4 HNO3 TiO2 SiO2 Al2O3 Fe2O3 Fe3O4 CeO2 MnO2 CaCO3 Na2CO3 Na2SO4 K2CO3 KH2PO4 K2HPO4 MgSO4 CaCl2 C6H12O6 OD600 IC50 EC50 LD50 CH3OH C2H5OH Na2HPO4 NaH2PO4 NH4Cl Ca(OH)2 (NH4)2SO4 LiPF6 LiFePO4 MoS2 g-C3N4 Cu2O D2O CDCl3 Cl2 Br2 I2 NaBH4".split()),key=_D,reverse=True))+r"|OD\d{3})(?![A-Za-z0-9])")
_IONS={k:(b,c)for t in"Fe:2+ Fe:3+ Cu:2+ Ca:2+ Mg:2+ Zn:2+ Al:3+ Mn:2+ Ni:2+ H:+ Na:+ K:+ Li:+ NH4:+ OH:- Cl:- NO3:- SO4:2- CO3:2- PO4:3-".split()for b,c in(t.split(":"),)for k in(b+c,b+"^"+c)}
_ION_R=re.compile(r"(?<![A-Za-z0-9])("+"|".join(_F((re.escape(k)for k in _IONS),key=_D,reverse=True))+r")(?![A-Za-z0-9])");_SCI_R=re.compile(r"(?<![A-Za-z0-9])10\^([-+]?\d+)(?![A-Za-z0-9])")
_UNI_R=re.compile(u"(?<![A-Za-z0-9])(cm|mm|nm|mL|ml|\u00b5L|\u03bcL|uL|mg|\u00b5g|\u03bcg|ug|kg|mol|min|kJ|Pa|atm|bar|m|s|h|L|g|J|W|K)(\\^?)(-?[123])(?![A-Za-z0-9])");FONT_STACK="Arial, Helvetica, 'Liberation Sans', 'Noto Sans', 'Microsoft YaHei', 'Noto Sans CJK SC', 'SimHei', 'WenQuanYi Micro Hei', 'DejaVu Sans', sans-serif"
MISSING_TOKENS=_MT=frozenset(("","n/r","nr","na","n/a","null","none","-",u"\u2014",u"\u2013",u"\u2212","nan"));_SP10,_NUM_R=re.compile(u"(?<!\\d)10([%s]+)"%_SUPC),r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?"
_CJK=re.compile(u"[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af]");_rtxt=lambda p:tf_core.read_text(p)if(tf_core and hasattr(tf_core,"read_text"))else open(p,"r",encoding="utf-8-sig",errors="replace").read()
def _wtxt(p,s):
 s=s.replace("\r\n","\n")
 if tf_core and hasattr(tf_core,"write_text"):tf_core.write_text(p,s);return
 if os.path.dirname(p):os.makedirs(os.path.dirname(p),exist_ok=True)
 t="%s.tmp%d"%(p,os.getpid());open(t,"w",encoding="utf-8",newline="\n").write(s);os.replace(t,p)
_sha=lambda p:hashlib.sha256(open(p,'rb').read()).hexdigest();_cjk=lambda t:tf_core.has_cjk(t)if(tf_core and hasattr(tf_core,"has_cjk"))else bool(_CJK.search(_C(t or"")))
_fmt=lambda v:"0"if abs(v)<1e-12 else("%.2f"%v).rstrip("0").rstrip(".");_npm=lambda t:_C(t or"").replace("+/-",u"\u00b1");_subu=lambda k:re.sub(r"\d+",lambda m:m.group(0).translate(_SUB),k)
_tw=lambda t,fp:sum(1.05 if _CJK.match(c)else(.34 if c in" .,;:|!ilI1"else .58)for c in _C(t or""))*fp;_sn=lambda s:_SP10.sub(lambda x:"10^"+x.group(1).translate(_SMAP),s);_isint=lambda v:_is(v,int)and not _is(v,bool)
_y2c=lambda pal,ns:next((c for c in pal if c not in{pal[i%_D(pal)]for i in _G(ns)}),"#166534"if"#166534"not in{pal[i%_D(pal)]for i in _G(ns)}else pal[(ns+1)%_D(pal)])
def _fru(text):
 s=_npm(text)
 if not s or not re.search(r"[\d\^+\-]",s):return s
 def _u(g,pc=" "):
  if not g or not re.search(r"\d",g):return g
  o,p=[],0
  for m in _UNI_R.finditer(g):
   un,ca,ex=m.groups();bf=g[m.start()-1]if m.start()else pc
   if bf not in u" /(=\u00b7\u2022\u00d7":continue
   if not ca:
    af=g[m.end()]if m.end()<_D(g)else""
    if not(ex[0]=="-"or(un in("cm","mm")and ex in"23")or(un=="m"and ex in"23"and(bf in u"/\u00b7\u2022\u00d7"or af in u"/\u00b7\u2022"))or(bf=="/"and un=="s"and ex=="2")):continue
   o.append(g[p:m.start()]+un+ex.translate(_SUP));p=m.end()
  return"".join(o)+g[p:]
 def _c(g,pc=" "):
  o,p=[],0;_sc=lambda z,q:_u(_SCI_R.sub(lambda m:"10"+m.group(1).translate(_SUP),z),q)
  for m in _CHEM_R.finditer(g):
   if m.start()>p:o.append(_sc(g[p:m.start()],g[p-1]if p else pc))
   o.append(_subu(m.group(1)));p=m.end()
  return"".join(o)+(_sc(g[p:],g[p-1]if p else pc)if p<_D(g)else"")
 o,p=[],0
 for m in _ION_R.finditer(s):
  if m.start()>p:o.append(_c(s[p:m.start()],s[p-1]if p else" "))
  b,ch=_IONS[m.group(1)];o.append(_subu(b)+ch.translate(_SUP));p=m.end()
 return"".join(o)+(_c(s[p:],s[p-1]if p else" ")if p<_D(s)else"")
def _ital(c):
 if not c or not _IT_F.search(c):return c
 o,p=[],0
 for st,en,tk in _F(((m.start(),m.end(),m.group(1))for pt in(_IT_L,_IT_B)for m in pt.finditer(c)),key=lambda x:(x[0],x[0]-x[1])):
  if st>=p:o.append(c[p:st]+'<tspan font-style="italic">%s</tspan>'%tk);p=en
 return"".join(o)+c[p:]
_resc=lambda t:_ital(_E(_C(t or"")))
def _ftk(v):
 if abs(v)<1e-12:return"0"
 av=abs(v)
 if av>=1e5 or av<1e-3:
  e=int(_fl(_lg(av)));m=v/(10.**e);return("%s10%s"%("-"if v<0 else"",_C(e).translate(_SUP)))if abs(abs(m)-1.)<1e-6 else(u"%g\u00d710%s"%(round(m,4),_C(e).translate(_SUP)))
 return("%d"%int(round(v)))if abs(v-round(v))<1e-9 else("0"if("%.6g"%v)in("-0","-0.0")else"%.6g"%v)
def _fdv(val,raw_cell=None):
 if val is None:return None
 if _is(raw_cell,_C):
  s=raw_cell.replace(u"\u00a0"," ").translate(_DMAP).strip()
  if s and not re.match(u"^\\([^)]+\\)\\s*[xX\u00d7*]\\s*10",s):
   hd=re.split(u"\\s*(?:\u00b1|\\+/-)\\s*",s,maxsplit=1)[0].strip();pct,nh=(hd.endswith("%")or s.endswith("%")),hd.rstrip("%").strip();pl=nh.replace(",","")if re.match(r"^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?$",nh)else nh;m=re.match(r"^([+-]?\d+)(?:\.(\d+))?$",pl)
   if m and _D(m.group(2)or"")<=8:
    try:
     fv=_Y(pl)
     if _mc(fv,_Y(val),rel_tol=1e-12,abs_tol=1e-12):return("0"if(abs(fv)<1e-12 and pl[0]=="-")else pl)+("%"if pct else"")
    except(ValueError,OverflowError):pass
 v=_Y(val)
 if abs(v)<1e-12:return"0"
 if abs(v-round(v))<1e-9 and abs(v)<1e12:return"%d"%int(round(v))
 cl=_Y("%.12g"%v);o=("%.10f"%cl).rstrip("0").rstrip(".")if 1e-4<=abs(cl)<1e6 else("%.10g"%cl);return"0"if o in("","-0","-0.0")else o
def _wrap(text,mpx,fpx):
 t=_C(text or"").strip()
 if not t or _tw(t,fpx)<=mpx:return[t]if t else[]
 ws,sep=(_B(t),"")if(_cjk(t)and" "not in t)else(t.split()," ");ls,cur=[],""
 for w in ws:
  c=(cur+sep+w)if cur else w
  if cur and _tw(c,fpx)>mpx:ls.append(cur);cur=w
  else:cur=c
 return(ls+[cur])if cur else(ls or[t])
def _pf_(tok):
 if tok is None or _is(tok,bool):return None
 if _is(tok,(int,_Y)):v=_Y(tok);return v if math.isfinite(v)else None
 s=_sn(_C(tok).replace(u"\u00a0"," ").strip()).translate(_DMAP).strip().rstrip("%").strip()
 if not s or s.lower()in _MT:return None
 m=re.match(r"^([+-]?)10\s*\^\s*([+-]?\d+)$",s)
 if m:e=int(m.group(2));return((-1. if m.group(1)=="-"else 1.)*(10.**e))if abs(e)<=308 else None
 m=re.match(u"^([+-]?(?:\\d{1,3}(?:,\\d{3})+|\\d+(?:\\.\\d*)?|\\.\\d+))\\s*[xX\u00d7*\u00b7]\\s*10\\s*\\^\\s*([+-]?\\d+)$",s)
 if m:
  e=int(m.group(2))
  try:v=_Y(m.group(1).replace(",",""))*(10.**e)if abs(e)<=308 else None;return v if(v is not None and math.isfinite(v))else None
  except(ValueError,OverflowError):return None
 if re.match(r"^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?:[eE][+-]?\d+)?$",s):s=s.replace(",","")
 try:v=_Y(s)if re.match(r"^%s$"%_NUM_R,s)else None;return v if(v is not None and math.isfinite(v))else None
 except(ValueError,OverflowError):return None
def _pve(val):
 if val is None or _is(val,bool):return None,None
 if _is(val,(int,_Y)):v=_Y(val);return(v if math.isfinite(v)else None),None
 s=_sn(_C(val).replace(u"\u00a0"," ").strip())
 if not s or s.lower()in _MT:return None,None
 sc,mg=1.,re.match(u"^\\(([^)]+)\\)\\s*[xX\u00d7*]\\s*10\\s*\\^\\s*([+-]?\\d+)$",s.translate(_DMAP))
 if mg:
  e=int(mg.group(2))
  if abs(e)>308:return None,None
  s,sc=mg.group(1).strip(),10.**e
 ps=re.split(u"\\s*(?:\u00b1|\\+/-)\\s*",s,maxsplit=1)
 if _D(ps)==2 and ps[0].strip()and ps[1].strip():
  v,e=_pf_(ps[0]),_pf_(ps[1]);return(None,None)if v is None else(v*sc,abs(e*sc)if e is not None else None)
 return _pf_(s),None
def parse_float(val,part="value"):v,e=_pve(val);return e if part=="err"else v
def _clean(val,miss=None):
 if val is None or _is(val,bool):return None
 if _is(val,(int,_Y)):return val if math.isfinite(_Y(val))else None
 s=_C(val).strip()
 if s.lower()in _MT:
  if s and miss is not None:miss[s]=miss.get(s,0)+1
  return None
 return s
def _grw(grid,warns,miss):
 if not grid:return[],[]
 hs,cnt=[],{}
 for i,c in _Z(grid[0]):
  b=_C(c or"").strip()or("col_%d"%(i+1));n=cnt.get(b,0)+1;cnt[b]=n;nm=("%s_%d"%(b,n))if n>1 else b
  if n>1:warns.append("dup %r->%r"%(b,nm))
  hs.append(nm)
 return hs,[{h:_clean(raw[i]if i<_D(raw)else"",miss)for i,h in _Z(hs)}for raw in grid[1:]]
def load_table(path,sheet=None,json_path=None):
 if not path or not os.path.isfile(path):raise ValueError("table not found: %r"%path)
 ap,ext=os.path.abspath(path),os.path.splitext(path.lower())[1];dig,warns,miss,sh,hs,rows,rnums=_sha(ap),[],{},None,[],[],None
 if ext in(".csv",".tsv"):
  ls=_rtxt(ap).splitlines();i=0
  while i<_D(ls)and(not ls[i].strip()or ls[i].lstrip().startswith("#")):i+=1
  body,fst,dl="\n".join(ls[i:]),next((l for l in ls[i:]if l.strip()),""),("\t"if ext==".tsv"else None)
  if dl is None:
   try:
    d=csv.Sniffer().sniff(body[:4096],delimiters=",;\t").delimiter
    if d in",;\t"and d in fst:dl=d
   except csv.Error:pass
  dl=dl or(_H("\t;,",key=lambda d:fst.count(d))if any(d in fst for d in",;\t")else",");pd=[(rn,r)for rn,r in _Z(csv.reader(io.StringIO(body),delimiter=dl),i+1)if any(_C(x).strip()for x in r)];hs,rows=_grw([r for _,r in pd],warns,miss);rnums=[rn for rn,_ in pd[1:]]
 elif ext==".xlsx":
  xd,xf=getattr(tf_core,"_xlsx_det",None),getattr(tf_core,"xlsx_sheets",None)or getattr(tf_core,"load_xlsx_grid",None);dshs=(xd(ap)[0]if xd else[(n,_B(_Z(g,1)))for n,g in(xf(ap)if xf else())])
  if not dshs:raise ValueError("no sheets in %r"%path)
  if sheet is None:sh,ng=next(((n,g)for n,g in dshs if g),dshs[0])
  elif _is(sheet,int):sh,ng=dshs[sheet]
  else:
   w=_C(sheet).strip();m=next(((n,g)for n,g in dshs if n==w),None)or next(((n,g)for n,g in dshs if n.strip().lower()==w.lower()),None)
   if not m:raise ValueError("sheet %r not found"%(sheet,))
   sh,ng=m
  ne=[(rn,r)for rn,r in ng if any(_C(x).strip()for x in r)]
  while _D(ne)>=2 and sum(1 for c in ne[0][1]if _C(c).strip())==1 and sum(1 for c in ne[1][1]if _C(c).strip())>=2:warns.append("banner: %s"%next(_C(c).strip()for c in ne[0][1]if _C(c).strip())[:80]);ne=ne[1:]
  hs,rows=_grw([r for _,r in ne],warns,miss);rnums=[rn for rn,_ in ne[1:]]
 elif ext==".json":
  cur=json.loads(_rtxt(ap))
  for sg in(s.replace("~1","/").replace("~0","~")for s in(_C(json_path or"").strip().strip("/").split("/")if json_path else())if s):
   if _is(cur,_A)and sg in cur:cur=cur[sg]
   elif _is(cur,_B):cur=cur[int(sg)]
   else:raise ValueError("json_path %r"%sg)
  if _is(cur,_B)and all(_is(r,_A)for r in cur):hs=_B(_A.fromkeys(_C(k)for r in cur for k in r.keys()));rows=[{h:_clean(r.get(h),miss)for h in hs}for r in cur]
  elif _is(cur,_A)and cur and all(_is(v,_B)for v in cur.values())and _D({_D(v)for v in cur.values()})==1:
   hs=[_C(k)for k in cur.keys()];rows=[{h:_clean(cur[h][i],miss)for h in hs}for i in _G(_D(next(iter(cur.values()))))]
  else:raise ValueError("invalid JSON table")
 else:raise ValueError("unsupported format: %r"%ext)
 if miss:warns.append("missing->None: %s"%", ".join("%r x%d"%(t,miss[t])for t in _F(miss)))
 return{"path":ap,"sha256":dig,"sheet":sh,"json_path":json_path,"headers":hs,"rows":rows,"row_nums":rnums,"raw_count":_D(rows),"warnings":warns}
def _rdp(rel,in_dir):
 raw=_C(rel or"").strip()
 if not raw or os.path.isabs(raw)or".."in re.split(r"[/\\]+",raw):raise ValueError("invalid fig['data']: %r"%raw)
 base,cand=os.path.realpath(os.path.abspath(in_dir)),os.path.realpath(os.path.join(os.path.abspath(in_dir),raw))
 try:ok=os.path.commonpath([base,cand])==base and cand!=base
 except ValueError:ok=False
 if not ok or not os.path.isfile(cand):raise ValueError("data not found: %r"%raw)
 return cand,os.path.relpath(cand,base).replace("\\","/")
def _page_mm(fig):
 pg,w,h=fig.get("page","double"),_Y(fig.get("w_mm")or fig.get("width_mm")or 180.),(_Y(fig["h_mm"])if fig.get("h_mm")is not None else None)
 if _is(pg,(int,_Y))and not _is(pg,bool)and pg>0:w=_Y(pg)
 elif _is(pg,(_B,tuple))and _D(pg)==2:w,h=_Y(pg[0]),_Y(pg[1])
 elif _is(pg,_C):
  k=pg.strip().lower()
  if k in PAGE_WIDTHS_MM and not(fig.get("w_mm")or fig.get("width_mm")):w=PAGE_WIDTHS_MM[k]
  else:
   m1,m2=re.match(u"^\\s*(\\d+(?:\\.\\d+)?)\\s*[xX\u00d7]\\s*(\\d+(?:\\.\\d+)?)\\s*(?:mm)?\\s*$",k),re.match(r"^\s*(\d+(?:\.\d+)?)\s*(?:mm)?\s*$",k)
   if m1:w,h=_Y(m1.group(1)),_Y(m1.group(2))
   elif m2:w=_Y(m2.group(1))
 w=round(_H(50.,_I(420.,w)),2);rh=fig.get("height_mm");return[w,round(_H(60.,_I(220.,_Y(rh)if rh is not None else(h if h is not None else .58*w))),2)]
_sdisp=lambda k,i,sl:_C(sl[k])if(_is(sl,_A)and k in sl)else(_C(sl[i])if(_is(sl,_B)and i<_D(sl)and sl[i]is not None)else _C(k))
def _pcl(raw):
 if raw is None or _is(raw,bool):return[]
 if _is(raw,(_B,tuple)):return[v for v in(parse_float(x)for x in raw)if v is not None]
 if _is(raw,(int,_Y)):fv=parse_float(raw);return[fv]if fv is not None else[]
 s=_C(raw).strip();return[]if(not s or s.lower()in _MT)else[v for v in(parse_float(t)for t in re.split(r"[;|,\s]+",s.strip("[]()"))if t)if v is not None]
def _rjf(sk,ci,ri,nr):
 return 0. if nr<=1 else round(((ri+.15+.7*(int(hashlib.sha256(("%s|%d|%d|%d"%(sk,ci,ri,nr)).encode()).hexdigest()[:8],16)/4294967295.))/_Y(nr)*2.-1.)*.68,6)
def _ols(xs,ys):
 pts=[(_Y(x),_Y(y))for x,y in zip(xs,ys)if x is not None and y is not None and math.isfinite(_Y(x))and math.isfinite(_Y(y))];n=_D(pts)
 if n<2:return None
 mx,my=sum(q[0]for q in pts)/_Y(n),sum(q[1]for q in pts)/_Y(n);sxx=sum((q[0]-mx)**2 for q in pts)
 if sxx<=0.:return None
 syy,sxy=sum((q[1]-my)**2 for q in pts),sum((q[0]-mx)*(q[1]-my)for q in pts);sl,ic=sxy/sxx,my-(sxy/sxx)*mx;ssr=sum((q[1]-(sl*q[0]+ic))**2 for q in pts);r2=(1. if ssr<=1e-24 else 0.)if syy==0. else _H(0.,_I(1.,1.-ssr/syy));x0,x1=_I(q[0]for q in pts),_H(q[0]for q in pts)
 return{"n":n,"slope":sl,"intercept":ic,"r2":r2,"x0":x0,"x1":x1,"y0":sl*x0+ic,"y1":sl*x1+ic}
def _rsg(fig,prep,sv,warns):
 rsb=fig.get("sig_brackets")
 if not _is(rsb,_B)or not rsb:return[],None
 ct,xr,xv,xn,ds=prep["_et"],prep["_xr"],prep["_xv"],prep["_xn"],prep[_q3];nx,ns,bh=_D(xr),_D(ds),ct=="barh";lg,grp=bool(prep["log_x"]if bh else prep["log_y"]),(ct==_q5)or(bh and ns>1);bw=(.72/_H(1,ns))if grp else 0.
 def pos(tok,sr):
  if tok is None:return None
  st=_C(tok).strip()
  if xn:fv=parse_float(tok);return fv if fv is not None else next((_Y(xv[i])for i,x in _Z(xr)if x.strip()==st and xv[i]is not None),None)
  ix=tok if(_isint(tok)and 0<=tok<nx)else next((i for i,x in _Z(xr)if x.strip()==st),next((i for i,x in _Z(xr)if x.strip().lower()==st.lower()),None))
  if ix is None:return None
  si=(sr if(_isint(sr)and 0<=sr<ns)else next((i for i,s in _Z(ds)if _C(sr).strip().lower()in(_C(s["key"]).lower(),_C(s[_q7]).lower(),_C(s["label"]).lower())),None))if(grp and sr is not None)else None;return _Y(ix)+(((si-(ns-1)/2.)*bw)if si is not None else 0.)
 env=[(_Y(j),sum(v for s in ds for v in(s["_v"][j],)if v is not None and v>0))for j in _G(nx)]if ct==_q1 else[
 (_Y(xv[j])if(xn and xv[j]is not None)else(_Y(j)+(((si-(ns-1)/2.)*bw)if grp else 0.)),_H([v+(e or 0.)]+(s["_rp"][j]or[])))
 for si,s in _Z(ds)for j,(v,e)in _Z(zip(s["_v"],s["_e"]))if v is not None]
 av=[h for _,h in env]+[v for s in ds for v in s["_v"]if v is not None]
 if not av:return[],None
 ps=[]
 for bi,it in _Z(rsb):
  if not _is(it,_A):continue
  pa,pb=pos(it.get("a"),it.get("a_series",it.get(_q3))),pos(it.get("b"),it.get("b_series",it.get(_q3)))
  if pa is None or pb is None or abs(pb-pa)<1e-9:warns.append("sig[%d] skipped"%bi);continue
  yo=it.get("x")if(bh and it.get("x")is not None)else it.get("y");ps.append((abs(pb-pa),_I(pa,pb),bi,pa,pb,_fru(_C(it.get("label")or"").strip()),parse_float(yo)if yo is not None else None))
 if not ps:return[],None
 ps.sort();tf,inv=(_lg,lambda u:10.**u)if lg else(lambda u:u,lambda u:u);tv=[tf(v)for v in av if(not lg or v>0)]or[0.];tlo,thi=(_I(0.,_I(tv)),_H(0.,_H(tv)))if(prep["_bz"]and not lg)else(_I(tv),_H(tv));sp=_H(thi-tlo,.35 if lg else _H(abs(thi)*.2,1.))
 bg,lh,sh,hg=sp*((.18 if bh else .14)if sv else .058),sp*.032,sp*(.12 if bh else .095),sp*(.14 if bh else .105);tol=_H(.15,(_H(q[0]for q in env)-_I(q[0]for q in env))*.02)if xn else .14;pl,out,mtop=[],[],None
 for _,_,_,pa,pb,lbl,yo in ps:
  plo,phi=_I(pa,pb),_H(pa,pb);shi=_H([tf(h)for px,h in env if plo-.38<=px<=phi+.38 and(not lg or h>0)]or[thi])
  if yo is not None and(not lg or yo>0):yt,yb=tf(yo),tf(yo)-lh
  else:yb=_H([shi+bg]+[pyt+sh for q0,q1,pyt in pl if not(phi+tol<q0 or plo-tol>q1)]);yt=yb+lh
  pl.append((plo,phi,yt));out.append({"a":pa,"b":pb,"yb":inv(yb),"yt":inv(yt),"lb":lbl});cv=inv(yt+hg);mtop=cv if mtop is None else _H(mtop,cv)
 return out,mtop
def _xs(tbl,fig,rec_w=True):
 hs,rows=tbl["headers"],tbl["rows"]
 if not hs or not rows:raise ValueError("source table is empty")
 warns,ct=[],_C(fig.get("chart_type")or"line").strip().lower()
 if ct not in CHART_TYPES:raise ValueError("unsupported chart_type: %r"%ct)
 xc=fig.get("x")or hs[0]
 if not fig.get("x"):warns.append("x defaulted to %r"%xc)
 ry=fig.get("y");ycs=[ry]if _is(ry,_C)else _B(ry or[])
 if not ycs:raise ValueError("fig['y'] is required")
 if ct=="dual_axis":
  if not fig.get("y2")and _D(ycs)>=2:fig=_A(fig,y2=ycs[1]);ycs=[ycs[0]]
  ct="line"
 re_=next((fig[k]for k in("err","y_err","errors")if fig.get(k)is not None),None);ecs=(([re_]if _is(re_,_C)else[c or None for c in _B(re_ or())])+[None]*_D(ycs))[:_D(ycs)];ry2=fig.get("y2")
 if _is(ry2,_A):
  y2c=ry2.get("col")or ry2.get(_q7)or ry2.get("y")or None;y2e=next((ry2[k]for k in("err","errors","y_err","y2_err")if ry2.get(k)),None)or(fig.get("y2_err")or None);y2lb=_C(ry2.get("label")or ry2.get("name")).strip()if(ry2.get("label")or ry2.get("name"))else None
 else:y2c,y2e,y2lb=(ry2 or None),(fig.get("y2_err")or None),None
 gb=fig.get("group_by")or None
 for c,lb in[(xc,"x")]+[(y,"y")for y in ycs]+[(e,"err")for e in ecs if e]+[(c,k)for c,k in((y2c,"y2"),(y2e,"y2_err"),(gb,"group_by"))if c]:
  if c not in hs:raise ValueError("%s col %r missing"%(lb,c))
 if y2c and gb:warns.append("y2 ignored with group_by")
 lx,ly,ib=bool(fig.get("log_x",False)),bool(fig.get("log_y",False)),ct in("bar",_q5,_q1,"barh","box");bz=ib if fig.get("baseline_zero")is None else bool(fig.get("baseline_zero"))
 if(lx if ct=="barh"else ly)and bz:bz=False;warns.append("baseline_zero off for log")
 rs=fig.get("replicates")if fig.get("replicates")is not None else fig.get("rep_cols");agg,stem,sl=((rs is True)or ct=="box")and ib and(ct!=_q1),os.path.splitext(os.path.basename(tbl["path"]))[0],fig.get("series_labels")
 sh_=tbl.get("sheet");rpfx=("data:%s#%s!"%(stem,re.sub(r"[^\w\-]+","_",_C(sh_)).strip("_")or"sheet"))if sh_ else("data:%s#"%stem)
 rns=tbl.get("row_nums");rn_=lambda idx:rns[idx]if(_is(rns,_B)and idx<_D(rns))else(idx+2)
 def crec(row,yc,ec,ri,wb=False):
  rc=row.get(yc);yv,ie=_pve(rc)
  if wb and rc is not None and yv is None:warns.append("r%d %r non-num %r"%(ri,yc,rc))
  ev=parse_float(row.get(ec))if ec else ie;return(yv,abs(ev)if ev is not None else None,ri,_fdv(yv,rc))
 def mk(k,i,yc,ec,bkts,df,ax="y1"):
  vs,es,rf,rl,ro=[],[],[],[],[]
  for bkt in bkts:
   if df:
    fv=[x[0]for x in bkt if x[0]is not None]
    if not fv:mv=ee=rlb=None
    else:
     mv=sum(fv)/_Y(_D(fv));evs=[x[1]for x in bkt if x[1]is not None];ee=evs[0]if evs else(math.sqrt(sum((v-mv)**2 for v in fv)/_Y(_D(fv)-1))if _D(fv)>=2 else None);rlb=bkt[0][3]if _D(fv)==1 else _fdv(mv);rf.extend("%sr%d"%(rpfx,x[2])for x in bkt if x[0]is not None)
   else:
    mv,ee,rlb,fv=(bkt[0][0],bkt[0][1],bkt[0][3],[])if bkt else(None,None,None,[])
    if bkt and bkt[0][0]is not None:rf.append("%sr%d"%(rpfx,bkt[0][2]))
   vs.append(mv);es.append(ee);rl.append(rlb);ro.append(fv)
  return{"key":k,"label":_sdisp(k,i,sl),_q7:yc,"err_column":ec,"_v":vs,"_e":es,"_rl":rl,"_rp":ro,"refs":rf,"axis":ax}
 if gb:
  yc,ec,xkl,gkl,cells=ycs[0],ecs[0],[],[],{}
  for idx_,row in _Z(rows):
   ri=rn_(idx_);xv_,gv_=row.get(xc),row.get(gb)
   if xv_ is None or gv_ is None:continue
   xk,gk=_C(xv_),_C(gv_)
   if xk not in xkl:xkl.append(xk)
   if gk not in gkl:gkl.append(gk)
   rec=crec(row,yc,ec,ri)
   if agg:cells.setdefault((xk,gk),[]).append(rec)
   else:
    if(xk,gk)in cells:warns.append("dup (%s,%s) r%d"%(xk,gk,ri))
    cells[(xk,gk)]=[rec]
  xr,slist=_B(xkl),[mk(gk,gi,yc,ec,[cells.get((xk,gk))or[]for xk in xkl],agg)for gi,gk in _Z(gkl)]
 else:
  rxa=[(""if r.get(xc)is None else _C(r.get(xc)))for r in rows];dupx=agg and(_D(set(rxa))<_D(rxa));xr=_B(_A.fromkeys(rxa))if dupx else rxa;xb={}
  if dupx:
   for ri,xk in _Z(rxa):xb.setdefault(xk,[]).append(ri)
  slist=[mk(yc,si,yc,ecs[si],[[crec(rows[ri],yc,ecs[si],rn_(ri))for ri in xb[xk]]for xk in xr]if dupx else[[crec(r,yc,ecs[si],rn_(idx_),True)]for idx_,r in _Z(rows)],dupx)for si,yc in _Z(ycs)]
 if rs and not _is(rs,bool)and ib and ct!=_q1:
  rvals=lambda r,cs:[v for c in cs if c in hs for v in _pcl(r.get(c))]
  def bc(ca):
   cs=[ca]if _is(ca,_C)else _B(ca or[]);warns.extend("rep col %r missing"%c for c in cs if c not in hs);return[rvals(r,cs)for r in rows]
  if _is(rs,(_C,_B,tuple)):
   if gb:
    cs=[rs]if _is(rs,_C)else[c for c in rs if _is(c,_C)];rm={(_C(r.get(xc)),_C(r.get(gb))):rvals(r,cs)for r in rows}
    for s in slist:s["_rp"]=[rm.get((xk,s["key"]),[])for xk in xr]
   elif _is(rs,(_B,tuple))and _D(rs)==_D(slist)and all(_is(it,(_B,tuple))for it in rs):
    for si,sub in _Z(rs):slist[si]["_rp"]=bc(sub)
   elif slist:slist[0]["_rp"]=bc(rs)
  elif _is(rs,_A):
   for s in slist:
    ent=rs.get(s["key"],rs.get(s[_q7],rs.get(s["label"])))
    if not gb and(_is(ent,_C)or(_is(ent,_B)and ent and all(_is(it,_C)for it in ent))):s["_rp"]=bc(ent)
    elif _is(ent,_B)and _D(ent)==_D(xr):s["_rp"]=[_pcl(it)for it in ent]
 y2s=mk(y2c,_D(slist),y2c,y2e,[[crec(r,y2c,y2e,rn_(idx_),True)]for idx_,r in _Z(rows)],False,"y2")if(y2c and not gb)else None
 if y2s and y2lb:y2s["label"]=y2lb
 xp=[parse_float(x)for x in xr];xn=(not ib)and bool(xr)and all(v is not None for v in xp);xv=_B(xp)if xn else _B(_G(_D(xr)))
 if lx and xn:
  bx=[i for i,v in _Z(xv)if v is not None and v<=0]
  if bx:warns.append("log_x skipped %d non-pos"%_D(bx));[xv.__setitem__(i,None)for i in bx]
 alls=slist+([y2s]if y2s else[])
 for s in alls:
  if(lx if ct=="barh"else ly)and s["axis"]=="y1":
   bad=[i for i,v in _Z(s["_v"])if v is not None and v<=0]
   if bad:
    warns.append("%r: log omitted %d non-pos"%(s["label"],_D(bad)))
    for i in bad:s["_v"][i]=s["_e"][i]=s["_rl"][i]=None
  mx=[xr[i]or("r%d"%(i+2))for i,v in _Z(s["_v"])if v is None]
  if mx:warns.append("%r: %d missing at x=[%s] (gap, not 0)"%(s["label"],_D(mx),", ".join(mx[:5])+(" ..."if _D(mx)>5 else"")))
 if not any(v is not None for s in alls for v in s["_v"]):raise ValueError("no finite numeric values")
 return{"chart_type":ct,"_et":_q5 if(ct=="bar"and _D(slist)>1)else ct,"x_col":xc,"y_cols":ycs,"err_cols":[c for c in ecs if c],"y2_col":y2c,"y2_err_col":y2e,"y2_label":y2lb,"group_by":gb,"_xr":xr,"_xv":xv,"_xn":xn,_q3:slist,"y2":y2s,"log_x":lx,"log_y":ly,"_bz":bz,"_w":warns if rec_w else[]}
_vclose=lambda a,b:_D(a)==_D(b)and all((va is vb)if(va is None or vb is None)else _mc(_Y(va),_Y(vb),rel_tol=1e-12,abs_tol=0.)for va,vb in zip(a,b))
def _vsr(dp,rel,fig,tbl,prep):
 fr=load_table(dp,sheet=fig.get("sheet"),json_path=fig.get("json_path"));fp=_xs(fr,fig,False);ca,ra=prep[_q3]+([prep["y2"]]if prep["y2"]else[]),fp[_q3]+([fp["y2"]]if fp["y2"]else[]);st,ok,ea=[],(fr["sha256"]==tbl["sha256"])and(_D(ca)==_D(ra)),[]
 for i,s in _Z(ca):
  vs=s["_v"];fin=[_Y(v)for v in vs if v is not None];m=i<_D(ra)and _vclose(vs,ra[i]["_v"])and _vclose(s["_e"],ra[i]["_e"]);ok=ok and m
  if i<_D(ra):ea.extend(abs(_Y(a)-_Y(b))for a,b in zip(vs,ra[i]["_v"])if a is not None and b is not None)
  sh=hashlib.sha256(json.dumps([None if v is None else repr(_Y(v))for v in vs],separators=(",",":")).encode()).hexdigest()
  st.append({"name":s["label"],_q7:s[_q7],"axis":s["axis"],"n":_D(fin),"n_missing":_D(vs)-_D(fin),"min":_I(fin)if fin else None,"max":_H(fin)if fin else None,"first":fin[0]if fin else None,"last":fin[-1]if fin else None,"values_sha256":sh,"refs":_B(_A.fromkeys(s.get("refs")or())),_q2:m,_q6:False})
 return{"source_file":rel,"source_sha256":tbl["sha256"],"sheet":tbl["sheet"],"json_path":tbl["json_path"],"rows_total":tbl["raw_count"],"x_column":prep["x_col"],"y_columns":_B(prep["y_cols"]),"err_columns":_B(prep["err_cols"]),"y2_column":prep["y2_col"],"group_by":prep["group_by"],"chart_type":prep["chart_type"],"baseline_zero":prep["_bz"],"log_x":prep["log_x"],"log_y":prep["log_y"],_q2:ok,"r":(1.0 if ok else None),"err":(round(_H(ea),12)if ea else 0.0),_q6:False,_q3:st}
def _ntk(vmin,vmax,mt=6,bz=False):
 if bz:vmin,vmax=_I(0.,vmin),_H(0.,vmax)
 if vmin==vmax:
  p=abs(vmin)*.15 if vmin else 1.;vmin,vmax=(0. if(bz and vmin>=0)else vmin-p),(0. if(bz and vmax<0)else vmax+p)
 raw=(vmax-vmin)/_H(1,mt-1);base=10.**_fl(_lg(raw));st=next((f for f in(1.,2.,2.5,5.,10.)if raw/base<=f+1e-9),10.)*base;lo,hi=(0. if(bz and vmin>=0)else _fl(vmin/st+1e-9)*st),(0. if(bz and vmax<=0)else _cl(vmax/st-1e-9)*st);tks,c=[],lo
 while c<=hi+st*1e-6 and _D(tks)<32:tks.append(0. if abs(c)<st*1e-9 else round(c,12));c+=st
 return lo,hi,tks,st
def _ltk(vmin,vmax):
 lv,hv=_F((_H(_Y(vmin),1e-300),_H(_Y(vmax),1e-300)));e0,e1=int(_fl(_lg(lv))),int(_cl(_lg(hv)))
 if e0==e1:e1+=1
 sd=_lg(hv)-_lg(lv)
 if sd<.45 and hv>lv:
  cs=_F({m*(10.**e)for e in _G(e0-1,e1+1)for m in(1.,1.5,2.,2.5,3.,4.,5.,6.,7.,8.)});lt,ht=_H([c for c in cs if c<=lv*(1.+1e-9)]or[10.**e0]),_I([c for c in cs if c>=hv*(1.-1e-9)]or[10.**e1])
  if ht<=lt:ht=cs[_I(_D(cs)-1,(cs.index(lt)if lt in cs else 0)+2)]
  sub=[c for c in cs if lt*(1.-1e-9)<=c<=ht*(1.+1e-9)]
  if _D(sub)>6:sub=_F(set([sub[0],sub[-1]]+sub[::_H(1,(_D(sub)-1)//4)]))
  if _D(sub)>=3:return lt,ht,sub
 tks=[10.**e for e in _G(e0,e1+1)]
 if e1-e0<=1:tks=_F(set(tks+[m*(10.**e0)for m in(2.,3.,5.)]))
 elif sd<1.2:tks=_F(set(tks+[m*(10.**e)for e in _G(e0,e1)for m in(2.,5.)]))
 return 10.**e0,10.**e1,tks
def _si(svg_text,pmm):
 rt=ET.fromstring(svg_text.encode("utf-8"));vb=re.findall(_NUM_R,rt.get("viewBox")or"");mpu=(pmm[0]/_Y(vb[2]))if(_D(vb)==4 and _Y(vb[2])>0)else(25.4/96.);tx,ids,lay,pts=[],[],[],[]
 for e in rt.iter():
  t,eid=e.tag.split("}")[-1],e.get("id")
  if eid:ids.append(eid);(lay.append(eid[6:])if eid.startswith("layer-")else None)
  if t=="text":
   s=re.sub(r"\s+"," ","".join(e.itertext())).strip()
   if s:
    tx.append(s);fs=_pf_(e.get("font-size"))
    if fs and fs>0:pts.append(fs*mpu*72./25.4)
 return{"texts":tx,"ids":ids,"layers":lay,"smallest_text_pt":round(_I(pts),2)if pts else None}
def _msv(k,cx,cy,r,fill):
 f,s=_fmt,'fill="%s" stroke="%s" stroke-width="0.7"'%(fill,_KW)
 if k=="s":return'<rect x="%s" y="%s" width="%s" height="%s" %s/>'%(f(cx-r),f(cy-r),f(2*r),f(2*r),s)
 if k in("^","v"):sg=-1. if k=="^"else 1.;return'<path d="M %s,%s L %s,%s L %s,%s Z" %s/>'%(f(cx),f(cy+sg*r*1.15),f(cx+r*1.05),f(cy-sg*r*.85),f(cx-r*1.05),f(cy-sg*r*.85),s)
 if k=="D":d=r*1.18;return'<path d="M %s,%s L %s,%s L %s,%s L %s,%s Z" %s/>'%(f(cx),f(cy-d),f(cx+d),f(cy),f(cx),f(cy+d),f(cx-d),f(cy),s)
 return'<circle cx="%s" cy="%s" r="%s" %s/>'%(f(cx),f(cy),f(r),s)
def _clp(lo,hi,tks,lim,lg,stop=None,keep=False):
 if not(_is(lim,_B)and _D(lim)==2):return lo,hi,tks
 clo,chi=(lo if lim[0]is None else _Y(lim[0])),_H(hi if lim[1]is None else _Y(lim[1]),stop if stop is not None else-1e300)
 if(not lg or(clo>0 and chi>0))and chi>clo:
  if not keep:tks=_ltk(clo,chi)[2]if lg else _ntk(clo,chi,6,False)[2]
  tl,th=(clo*(1.-1e-9),chi*(1.+1e-9))if lg else(clo-1e-9,chi+1e-9);return clo,chi,([t for t in tks if tl<=t<=th]or[clo,chi])
 return lo,hi,tks
def _rsvg(p,fid,rd,sha,rt):
 f,E,R,Q=_fmt,_E,_resc,_Q;wm,hm=p["pm"];W,H=wm*_PM,hm*_PM;ft,fa,fk,fn=9.2*_PP,8.*_PP,7.*_PP,6.5*_PP;ct,xr,xv,xn,ss,y2=p["ct"],p["xr"],p["xv"],p["xn"],p["ss"],p["y2"];lx,ly,bz,sv,refs,fits,sb_l,stop=p["lx"],p["ly"],p["bz"],p["sv"],p["rf"],p["ft"],p["sb"],p["st"];nx,ns,bh=_D(xr),_D(ss),ct=="barh";lgv=lx if bh else ly
 yp=(p["spv"]+p["snv"])if ct==_q1 else([q for s in ss for v,e in zip(s["v"],s["e"])if v is not None for q in(v,v-(e or 0.),v+(e or 0.))]+[rv for s in ss for rl_ in s["rp"]for rv,_ in rl_]);yp+=[q for z in fits for q in(z["y0"],z["y1"])]+[_Y(rl["x"if bh else"y"])for rl in refs if rl.get("x"if bh else"y")is not None]
 if lgv:
  pos=[v for v in yp if v>0]or[1.];yl,yh=_I(pos),_H(pos)
  if sv:yh*=_H(1.18,(yh/_H(yl,1e-300))**.14)
  ylo,yhi,ytks=_ltk(yl,_H(yh,stop)if stop is not None else yh)
 else:
  rlo,rhi=_I(yp),_H(yp);sp=_H(rhi-rlo,abs(rhi)*.12,abs(rlo)*.12,1e-6)
  if sv:
   rhi=1. if(rhi==0 and rlo==0)else(rhi+((rhi*(.18 if bh else .12))if bz else _H(rhi*.1,sp*(.2 if bh else .15)))if rhi>0 else rhi+sp*.12)
   if rlo<0:rlo-=_H(abs(rlo)*.14,sp*.16)
  ylo,yhi,ytks,_=_ntk(rlo,_H(rhi,stop)if stop is not None else rhi,6,bz)
 ylo,yhi,ytks=_clp(ylo,yhi,ytks,p["xlm"]if bh else p["ylm"],lgv,stop)
 if stop is not None and stop>yhi:yhi=stop
 y2lo=y2hi=0.;y2tks,y2c=[],p["y2c"]
 if y2:
  v2=[q for v,e in zip(y2["v"],y2["e"])if v is not None for q in(v-(e or 0.),v+(e or 0.))]or[0.,1.];y2lo,y2hi,y2tks,_=_ntk(_I(v2),_H(v2),5,False)
 xd=p["cxa"]
 if xn:
  xvf=[v for v in xv if v is not None]+[_Y(rl["x"])for rl in refs if rl.get("x")is not None]
  if lx:xp_=[v for v in xvf if v>0]or[1.];xlo,xhi,xtks=_ltk(_I(xp_),_H(xp_))
  elif p["nxt"]:
   x0_,x1_=_I(_I(xvf),_I(p["nxt"])),_H(_H(xvf),_H(p["nxt"]));pad=_H(x1_-x0_,1.)*.03;xlo,xhi,xtks=x0_-pad,x1_+pad,_B(p["nxt"])
  else:xlo,xhi,xtks,_=_ntk(_I(xvf),_H(xvf),6,False);pad=(xhi-xlo)*.03;xlo-=pad;xhi+=pad
  if lx and p["nxt"]:xtks,xlo,xhi=p["nxt"],_I(xlo,_I(p["nxt"])),_H(xhi,_H(p["nxt"]))
  xlo,xhi,xtks=_clp(xlo,xhi,xtks,p["xlm"],lx,keep=bool(p["nxt"]))
 else:xlo,xhi,xtks=-.5,_H(.5,nx-.5),p["cxt"]
 tl,nl=p["tl"],p["nl"];li=[(s["lb"],_PL[i%_D(_PL)],_MK[i%_D(_MK)],_DS[i%_D(_DS)],ct in("bar",_q5,_q1,"barh","box"))for i,s in _Z(ss)]
 if y2 and not bh:li.append((y2["lb"],y2c,_MK[ns%_D(_MK)],"4 2.5",False))
 lrs=[]
 if _D(li)>1:
  cr,cw,mlw=[],0.,_H(60.,W-36.)
  for it in li:
   iw=(28. if it[4]else 40.)+_tw(it[0],fk)
   if cr and cw+iw>mlw:lrs.append((cr,cw-14.));cr,cw=[(it,iw)],iw
   else:cr.append((it,iw));cw+=iw
  if cr:lrs.append((cr,cw-14.))
 if bh:
  if p["ylm"]:xlo,xhi=(_Y(p["ylm"][0])if p["ylm"][0]is not None else xlo),(_Y(p["ylm"][1])if p["ylm"][1]is not None else xhi)
  myw=_I(W*.4,_H([_tw(lb,fk)for lb in xd]or[24.]))
 else:myw=_H([_tw(_ftk(t),fk)for t in ytks]or[20.])
 lm=_H(36.,myw+(25. if p["yl"]else 13.));rm=_H(36.,_H([_tw(_ftk(t),fk)for t in y2tks]or[20.])+25.)if(y2 and not bh)else(20. if(bh and(sb_l or sv))else 14.)
 tbh=(_D(tl)*(ft*1.24)+3.)if tl else 0.;tm=8.+tbh+((_D(lrs)*(fk*1.46)+12.)if lrs else 3.);sxl=[xd[int(t)]for t in xtks]if(not xn and not bh and xtks)else[];rotx=(not xn)and(not bh)and sum(_tw(lb,fk)+8. for lb in sxl)>_H(60.,W-lm-rm)*.88
 if rotx and nx>0:
  c28=math.cos(math.radians(28.));lm=_H(lm,_I(W*.42,_H([lm]+[(8.+_tw(xd[int(ti)],fk)*c28-((_Y(ti)-xlo)/_H(1e-12,xhi-xlo))*(W-rm))/_H(.25,1.-(_Y(ti)-xlo)/_H(1e-12,xhi-xlo))for ti in xtks[:3]])))
 xth=_I(84.,H*.32,_H([_tw(lb,fk)for lb in sxl]or[10.])*math.sin(math.radians(28.))+fk+9.)if rotx else(fk+8.);bm=9.+xth+(fa+7. if p["xl"]else 3.)+((_D(nl)*(fn*1.24)+5.)if nl else 0.)
 px0,py0,pw,ph=lm,tm,_H(40.,W-lm-rm),_H(40.,H-tm-bm);px1,py1=px0+pw,py0+ph;mp=lambda v,lo,hi,p0,sp_,lg:p0+((_lg(v)-_lg(lo))/_H(1e-12,_lg(hi)-_lg(lo))if lg else(v-lo)/_H(1e-12,hi-lo))*sp_
 sx,sy,svh,sch,sy2=(lambda v:mp(v,xlo,xhi,px0,pw,xn and lx)),(lambda v:mp(v,ylo,yhi,py1,-ph,ly)),(lambda v:mp(v,ylo,yhi,px0,pw,lgv)),(lambda v:mp(v,xlo,xhi,py0,ph,False)),(lambda v:mp(v,y2lo,y2hi,py1,-ph,False));mv,mc=(svh,sch)if bh else(sy,sx)
 out=['<?xml version="1.0" encoding="UTF-8"?>','<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="%.2fmm" height="%.2fmm" viewBox="0 0 %s %s" font-family=%s data-tracefig="%s" data-fig=%s>'%(wm,hm,f(W),f(H),Q(FONT_STACK),CHART_VERSION,Q(_C(fid))),"<title>%s</title>"%E(_C(p["t"]or fid)),"<desc>%s</desc>"%E("source=%s | sha256=%s | rows=%d | renderer=stdlib_svg"%(rd,sha,rt))]
 A=out.append;ly_=lambda n:A('<g id="layer-%s" inkscape:groupmode="layer" inkscape:label="%s">'%(n,n));sg_=lambda sid,s:A('<g id="%s" data-series=%s><desc>%s</desc>'%(sid,Q(s["lb"]),E(", ".join(s["rf"][:20]))));rc=lambda x_,y_,w_,h_,fl,ex="":A('<rect x="%s" y="%s" width="%s" height="%s" fill="%s"%s/>'%(f(x_),f(y_),f(w_),f(h_),fl,ex))
 ln=lambda x1,y1,x2,y2_,c=_K1,sw="0.9",da="":A('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s"%s/>'%(f(x1),f(y1),f(x2),f(y2_),c,sw,(' stroke-dasharray="%s"'%da)if da else""))
 tx=lambda x_,y_,fs,an,xm,fl=_K0,tr="",fw="",hl=0:A('<text x="%s" y="%s" font-size="%s"%s text-anchor="%s" fill="%s"%s%s>%s</text>'%(f(x_),f(y_),f(fs),(' font-weight="%s"'%fw)if fw else"",an,fl,(' paint-order="stroke" stroke="#ffffff" stroke-width="2.8" stroke-linejoin="round"'if hl else""),(' transform="%s"'%tr)if tr else"",xm))
 ly_("background");rc(0,0,W,H,_KW);A("</g>");ly_("axes");y1s,y1l=(_PL[0],_PL[0])if(y2 and ns==1 and not bh)else(_K1,_K0)
 for t in ytks:
  q=mv(t)
  if bh:
   if px0-.5<=q<=px1+.5:
    if abs(q-px0)>.75:ln(q,py0,q,py1,"#e2e8f0","0.7","3 2.5")
    ln(q,py1,q,py1+3.6);tx(q,py1+fk+5.5,fk,_q4,E(_ftk(t)))
  else:
   if abs(q-py1)>.75:ln(px0,q,px1,q,"#e2e8f0","0.7","3 2.5")
   ln(px0-3.6,q,px0,q,y1s);tx(px0-6.,q+fk*.34,fk,"end",E(_ftk(t)),y1l)
 for t in xtks:
  q=mc(t)
  if bh:
   if py0-.5<=q<=py1+.5:ln(px0-3.6,q,px0,q);tx(px0-6.,q+fk*.34,fk,"end",R(xd[int(t)]))
  elif px0-.5<=q<=px1+.5:
   ln(q,py1,q,py1+3.6);lx_=E(_ftk(t))if xn else R(xd[int(t)]);tx(q,py1+(7.5 if rotx else fk+5.5),fk,"end"if rotx else _q4,lx_,_K0,("rotate(-28 %s %s)"%(f(q),f(py1+7.5)))if rotx else"")
 if not lgv and ylo<0<yhi:z0=mv(0.);ln(*(z0,py0,z0,py1)if bh else(px0,z0,px1,z0),_K2,"0.8")
 if y2 and not bh:
  ln(px1,py0,px1,py1,y2c,"1.0")
  for t in y2tks:yy=sy2(t);ln(px1,yy,px1+3.6,yy,y2c);tx(px1+6.,yy+fk*.34,fk,"start",E(_ftk(t)),y2c)
  tx(W-11.,(py0+py1)/2.,fa,_q4,R(p["y2l"]or y2["lb"]),y2c,"rotate(90 %s %s)"%(f(W-11.),f((py0+py1)/2.)))
 ln(px0,py0,px0,py1,_K1 if bh else y1s,"1.0");ln(px0,py1,px1,py1,_K1,"1.0")
 if p["xl"]:tx((px0+px1)/2.,py1+xth+fa+3.,fa,_q4,R(p["xl"]))
 if p["yl"]:tx(12.,(py0+py1)/2.,fa,_q4,R(p["yl"]),y1l,"rotate(-90 12 %s)"%f((py0+py1)/2.))
 A("</g>");ly_("data")
 def eb_(c_,yv,ev,col,my=sy,lg=ly,fl=ylo,hz=False):
  if not ev or ev<=0:return
  cl=lg and((yv-ev)<=0. or(yv-ev)<fl*(1.-1e-9));a,b,d=my(yv+ev),my(fl if cl else(yv-ev)),(2.6 if hz else 2.8)
  for q in(((b,c_,a,c_),(a,c_-d,a,c_+d))+(()if cl else((b,c_-d,b,c_+d),))if hz else((c_,a,c_,b),(c_-d,a,c_+d,a))+(()if cl else((c_-d,b,c_+d,b),))):ln(q[0],q[1],q[2],q[3],col,"0.95")
 def dls(sid,s,col,mk,dsh,sw,mr,my,lg,fl,wl,sv_):
  sg_(sid,s)
  if wl:
   segs,cur=[],[]
   for xi,yi in zip(xv,s["v"]):
    if xi is None or yi is None:
     if cur:segs.append(cur);cur=[]
    else:cur.append((sx(xi),my(yi)))
   if cur:segs.append(cur)
   for sg in segs:
    if _D(sg)>=2:A('<path d="M %s" fill="none" stroke="%s" stroke-width="%s" stroke-linejoin="round"%s/>'%(" L ".join("%s,%s"%(f(a),f(b))for a,b in sg),col,sw,(' stroke-dasharray="%s"'%dsh)if dsh else""))
  for xi,yi,ei,rl in zip(xv,s["v"],s["e"],s["rl"]):
   if xi is None or yi is None:continue
   cx,cy=sx(xi),my(yi);eb_(cx,yi,ei,col,my,lg,fl);A(_msv(mk,cx,cy,mr,col))
   if sv_:tx(cx,my(yi+(ei or 0.))-4.5,fk,_q4,E(rl),_KE,hl=1)
  A("</g>")
 def vtx(x_,y_,an,txt):
  tw_=_tw(txt,fk);rw_,rh_=tw_+4.,fk*1.08;rx_=(x_-rw_/2.)if an==_q4 else((x_-2.)if an=="start"else(x_-rw_+2.));rc(rx_,y_-fk*.88,rw_,rh_,_KW,' rx="1.2" fill-opacity="0.88" stroke="none"');tx(x_,y_,fk,an,E(txt),_KE,hl=1)
 if ct in("line","scatter"):
  for i,s in _Z(ss):dls("series-%d"%(i+1),s,_PL[i%_D(_PL)],_MK[i%_D(_MK)],_DS[i%_D(_DS)],"1.65",3.2 if ct=="line"else 3.4,sy,ly,ylo,ct=="line",sv)
 elif ct in("bar",_q5,"barh"):
  bw,bp_=((ph if bh else pw)/_H(1,nx))*(.74 if ns>1 else .56)/_H(1,ns),mv(ylo if lgv else _H(ylo,_I(yhi,0.)))
  for i,s in _Z(ss):
   col,rps=_PL[i%_D(_PL)],s["rp"];sg_("series-%d"%(i+1),s)
   for j,(yi,ei,rl)in _Z(zip(s["v"],s["e"],s["rl"])):
    c=mc(j)+(i-(ns-1)/2.)*bw
    if yi is not None:
     vp=mv(yi);lp,ln_=_I(vp,bp_),_H(.5,abs(vp-bp_))
     rc(*((lp,c-bw*.46,ln_,bw*.92)if bh else(c-bw*.46,lp,bw*.92,ln_)),col,_q0)
     eb_(c,yi,ei,_K0,mv,lgv,ylo,bh)
    for rv,jf in(rps[j]if j<_D(rps)else()):
     if(not lgv)or rv>0:
      pr,qr=(mv(rv),c+jf*bw*.44)if bh else(c+jf*bw*.44,mv(rv));A('<circle cx="%s" cy="%s" r="2.0" fill="%s" fill-opacity="0.82" stroke="%s" stroke-width="0.75"/>'%(f(pr),f(qr),_KW,_K0))
    if sv and yi is not None:
     rf=_H([yi+(ei or 0.)]+[r[0]for r in(rps[j]if j<_D(rps)else())])if yi>=0 else(yi-(ei or 0.));vtx(*((mv(rf)+(4. if yi>=0 else-4.),c+fk*.34,"start"if yi>=0 else"end")if bh else(c,mv(rf)-3.5 if yi>=0 else mv(rf)+fk+1.5,_q4)),rl)
   A("</g>")
 elif ct=="box":
  qt=lambda v,q:v[int(_fl((_D(v)-1)*q))]+(v[_I(_D(v)-1,int(_fl((_D(v)-1)*q))+1)]-v[int(_fl((_D(v)-1)*q))])*((_D(v)-1)*q-_fl((_D(v)-1)*q));bw=(pw/_H(1,nx))*(.68 if ns>1 else .46)/_H(1,ns)
  for i,s in _Z(ss):
   col,rps=_PL[i%_D(_PL)],s["rp"];sg_("series-%d"%(i+1),s)
   for j,(yi,ei,rl)in _Z(zip(s["v"],s["e"],s["rl"])):
    c=sx(j)+(i-(ns-1)/2.)*bw;vs_=_F(r[0]for r in(rps[j]if j<_D(rps)else()))
    if _D(vs_)>=3:
     y1_,y3_,ym_,yl_,yh_=(sy(qt(vs_,q))for q in(.25,.75,.5,0.,1.))
     for q_ in((c,yh_,c,y3_),(c,y1_,c,yl_),(c-bw*.24,yh_,c+bw*.24,yh_),(c-bw*.24,yl_,c+bw*.24,yl_)):ln(*q_,_K0,"0.95")
     rc(c-bw*.42,_I(y1_,y3_),bw*.84,_H(1.,abs(y1_-y3_)),col,' fill-opacity="0.32" stroke="%s" stroke-width="1"'%col);ln(c-bw*.42,ym_,c+bw*.42,ym_,_K0,"1.5")
     for rv,jf in rps[j]:A('<circle cx="%s" cy="%s" r="2" fill="%s" stroke="%s" stroke-width="0.7"/>'%(f(c+jf*bw*.32),f(sy(rv)),col,_KW))
    elif yi is not None:eb_(c,yi,ei,_K0,sy,ly,ylo,False);A(_msv(_MK[i%_D(_MK)],c,sy(yi),3.4,col))
    if sv and yi is not None:vtx(c,sy(_H(vs_)if vs_ else(yi+(ei or 0.)))-3.5,_q4,rl)
   A("</g>")
 elif ct==_q1:
  bw,pb,nb=(pw/_H(1,nx))*.56,[0.]*nx,[0.]*nx
  for i,s in _Z(ss):
   sg_("series-%d"%(i+1),s)
   for j,yi in _Z(s["v"]):
    if yi is None:continue
    b0=pb[j]if yi>=0 else nb[j];b1=b0+yi;(pb if yi>=0 else nb).__setitem__(j,b1)
    y0p,y1p=sy(b0),sy(b1);rc(sx(j)-bw/2.,_I(y0p,y1p),bw,_H(.5,abs(y0p-y1p)),_PL[i%_D(_PL)],_q0)
   A("</g>")
  if sv:
   for j,(pl,nl_)in _Z(zip(p["spl"],p["snl"])):
    if pb[j]>0:vtx(sx(j),sy(pb[j])-3.5,_q4,pl)
    if nb[j]<0:vtx(sx(j),sy(nb[j])+fk+1.5,_q4,nl_)
 for z in fits:ln(sx(z["x0"]),sy(z["y0"]),sx(z["x1"]),sy(z["y1"]),_PL[z["si"]%_D(_PL)],"1.2","5 3")
 if y2 and not bh:dls("series-y2",y2,y2c,_MK[ns%_D(_MK)],"4 2.5","1.45",3.0,sy2,False,y2lo,True,False)
 A("</g>");ly_("annotations")
 if ct=="line"and p.get("gaps")and not bh:
  fg=7.5*_PP;hw_,hh_=_H(18.,_tw("N/R",fg)*.62+5.),_H(10.,fg*.72+4.);obs_p,obs_s,placed=[],[],[]
  for s,my_,isy1 in[(s,sy,1)for s in ss]+([(y2,sy2,0)]if y2 else[]):
   prev=None
   for xi,yi,ei in zip(xv,s["v"],s["e"]):
    if xi is None or yi is None or(xn and lx and xi<=0)or(isy1 and ly and yi<=0):prev=None;continue
    px_,py_=sx(xi),my_(yi);ylo_=my_(ylo)if(isy1 and ly and(yi-(ei or 0.))<=0)else my_(yi-(ei or 0.));yhi_=my_(yi+(ei or 0.));obs_p.append((px_,_I(ylo_,yhi_)-(fg+4. if(isy1 and sv)else 0.),_H(ylo_,yhi_)))
    if prev is not None:obs_s.append((prev,(px_,py_)))
    prev=(px_,py_)
  for z in fits:obs_s.append(((sx(z["x0"]),sy(z["y0"])),(sx(z["x1"]),sy(z["y1"]))))
  def _sgok(gx_,gy_):
   if not(px0+hw_+4.<=gx_<=px1-hw_-4. and py0+hh_+4.<=gy_<=py1-hh_-4.):return False
   if any(abs(ox-gx_)<hw_+4. and(oy0-hh_-3.)<=gy_<=(oy1+hh_+3.)for ox,oy0,oy1 in obs_p):return False
   for(ax_,ay_),(bx_,by_)in obs_s:
    if _I(ax_,bx_)-hw_<=gx_<=_H(ax_,bx_)+hw_:
     t_=0. if abs(bx_-ax_)<1e-12 else _H(0.,_I(1.,(gx_-ax_)/(bx_-ax_)))
     if abs(ay_+t_*(by_-ay_)-gy_)<hh_+4.:return False
   for rl in refs:
    if rl.get("y")is not None and abs(sy(_Y(rl["y"]))-gy_)<hh_+3.:return False
    if rl.get("x")is not None and abs(sx(_Y(rl["x"]))-gx_)<hw_+3.:return False
   return not any(abs(px_-gx_)<2.*hw_+4. and abs(py_-gy_)<2.*hh_+4. for px_,py_ in placed)
  for gp in p["gaps"]:
   if(xn and lx and gp["x"]<=0)or(ly and gp["y"]<=0):continue
   gx_,gy0_=sx(gp["x"]),sy(gp["y"])
   for dy_ in(0.,-ph*.06,ph*.06):
    gy_=gy0_+dy_
    if _sgok(gx_,gy_):
     A('<text x="%s" y="%s" font-size="%s" font-style="italic" text-anchor="middle" fill="%s">N/R</text>'%(f(gx_),f(gy_+fg*.34),f(fg),_K2));placed.append((gx_,gy_));break
 if fits:
  ff,fls=6.8*_PP,[z["t"]for z in fits];fw,fh,fc=_H(_tw(fl,ff)for fl in fls)+8.,_D(fls)*(ff*1.25)+5.,p["fc"];bx,by=(px0+6. if"L"in fc else px1-fw-6.),(py0+5. if"T"in fc else py1-fh-5.)
  A('<g id="fit-stats">');rc(bx,by,fw,fh,_KW,' rx="2" fill-opacity="0.86" stroke="#cbd5e1" stroke-width="0.6"')
  for fi,fl in _Z(fls):tx(bx+4.,by+3.+ff*(.92+fi*1.25),ff,"start",R(fl))
  A("</g>")
 for bi,sb in _Z(sb_l,1):
  a_,b_,yb_,yt_=mc(sb["a"]),mc(sb["b"]),mv(sb["yb"]),mv(sb["yt"]);pb_=(yb_,a_,yt_,a_,yt_,b_,yb_,b_)if bh else(a_,yb_,a_,yt_,b_,yt_,b_,yb_);A('<g id="sig-bracket-%d"><path d="M %s,%s L %s,%s L %s,%s L %s,%s" fill="none" stroke="%s" stroke-width="0.9"/>'%((bi,)+tuple(f(v)for v in pb_)+(_KE,)))
  if sb.get("lb"):tx(*((yt_+3.5,(a_+b_)*.5+fk*.34,fk,"start")if bh else((a_+b_)*.5,yt_-2.6,fk,_q4)),R(sb["lb"]))
  A("</g>")
 for ir,rl in _Z(refs,1):
  ct_=("<desc>%s</desc>"%E(_C(rl["s"])))if rl.get("s")else""
  if rl.get("y")is not None and not bh:
   yy=sy(_Y(rl["y"]));A('<g id="ref-y-%d">%s'%(ir,ct_));ln(px0,yy,px1,yy,_K2,"0.95","4 3")
   if rl.get("lb"):tx(px1-3.,yy-3.,fk,"end",R(rl["lb"]),_K3)
   A("</g>")
  if rl.get("x")is not None and(bh or xn):
   xx=(svh if bh else sx)(_Y(rl["x"]));A('<g id="ref-x-%d">%s'%(ir,ct_));ln(xx,py0,xx,py1,_K2,"0.95","4 3")
   if rl.get("lb"):tx(xx+3.,py0+fk+1.,fk,"start",R(rl["lb"]),_K3)
   A("</g>")
 if nl:
  ny0=H-5.-(_D(nl)-1)*(fn*1.24)
  for ni,n_ in _Z(nl):tx(11.,ny0+ni*(fn*1.24),fn,"start",R(n_),_K3)
 A("</g>");ly_("legend")
 if lrs:
  mrw=_H(rw for _,rw in lrs);lbw=_I(W-16.,mrw+18.);lbx,lby,lbh=(W-lbw)/2.,8.+tbh+1.5,_D(lrs)*(fk*1.46)+5.5
  rc(lbx,lby,lbw,lbh,"#f8fafc",' rx="4.5" stroke="#e2e8f0" stroke-width="0.8"')
  ly0=lby+3.2+fk*.88
  for ri,(rit,rw)in _Z(lrs):
   cx,cy=_H(lbx+8.,(W-rw)/2.),ly0+ri*(fk*1.46)
   for(lb,col,mk,dsh,sw_),iw in rit:
    if sw_:rc(cx,cy-5.8,11,7,col,_q0)
    else:ln(cx,cy-2.4,cx+22.,cy-2.4,col,"1.5",dsh);A(_msv(mk,cx+11.,cy-2.4,2.7,col))
    tx(cx+(15. if sw_ else 26.),cy+.5,fk,"start",R(lb));cx+=iw
 A("</g>");ly_("title")
 for ti,t_ in _Z(tl):tx(W/2.,7.5+ft*(.95+ti*1.24),ft,_q4,R(t_),_K0,"","bold")
 A("</g>");A("</svg>");return"\n".join(out)+"\n"
def render_chart(fig,input_dir,work_dir,tools=None,timeout=30.0):
 if not _is(fig,_A):raise ValueError("fig must be a dict")
 rdata,sh=fig.get("data"),fig.get("sheet")
 if _is(rdata,_C)and"#"in rdata and rdata.split("#",1)[0].lower().endswith((".xlsx",".xls",".xlsm")):rdata,sh_=rdata.split("#",1);sh=sh or(sh_.strip()or None)
 dp,rel=_rdp(rdata,input_dir);tbl=load_table(dp,sheet=sh,json_path=fig.get("json_path"));prep=_xs(tbl,fig);has_gap_w=any("(gap, not 0)"in _C(w)for w in prep["_w"]);warns=[w for w in tbl["warnings"]if not(has_gap_w and _C(w).startswith("missing->None:"))]+_B(prep["_w"]);pmm,fid,ttl=_page_mm(fig),_C(fig.get("id")or"fig1"),_C(fig.get("title")or"").strip()
 rxl,ryl,ry2l=(fig.get(a)if fig.get(a)is not None else fig.get(b)for a,b in(("xlabel","x_label"),("ylabel","y_label"),("y2label","y2_label")));dyl=prep["y_cols"][0]if _D(prep["y_cols"])==1 else""
 xl,yl=(_C(dyl if rxl is None else rxl).strip(),_C(prep["x_col"]if ryl is None else ryl).strip())if prep["_et"]=="barh"else(_C(prep["x_col"]if rxl is None else rxl).strip(),_C(dyl if ryl is None else ryl).strip())
 y2l,rn=_C((prep.get("y2_label")or prep["y2_col"]or"")if ry2l is None else ry2l).strip(),fig.get("notes");ntxt="  |  ".join(_C(n).strip()for n in rn if _C(n).strip())if _is(rn,_B)else _C(rn or"").strip()
 refs=[it for rl in(fig.get("ref_lines")or[])if _is(rl,_A)for it in[_A({"lb":_C(rl.get("label")or"").strip(),"s":rl.get("s")},**{k:v for k in("y","x")if rl.get(k)is not None for v in(parse_float(rl[k]),)if v is not None})]if"y"in it or"x"in it]
 def plim(k):
  rl=fig.get(k)
  if rl is None:return None
  if _is(rl,(_B,tuple))and _D(rl)==2:
   lo,hi=(None if rl[0]is None else parse_float(rl[0])),(None if rl[1]is None else parse_float(rl[1]))
   if lo is not None and hi is not None and hi<=lo:warns.append("invalid %s"%k);return None
   return None if(lo is None and hi is None)else[lo,hi]
  warns.append("invalid %s"%k);return None
 xlim,ylim,rxt=plim("xlim"),plim("ylim"),fig.get("xticks");td,xld,yld,y2ld,nd=(_fru(s)for s in(ttl,xl,yl,y2l,ntxt));xrd=_B(prep["_xr"])if prep["_xn"]else[_fru(x)for x in prep["_xr"]];nx,nxt,cxt,cxa=_D(xrd),None,_B(_G(_D(xrd))),_B(xrd)
 if _is(rxt,(_B,tuple))and rxt:
  if prep["_xn"]:
   pxt=[parse_float(v)for v in rxt]
   if all(v is not None for v in pxt):nxt=[_Y(v)for v in pxt if(not prep["log_x"]or v>0)]or None
   else:warns.append("ignored non-numeric xticks")
  elif _D(rxt)==nx and not all(_isint(t)for t in rxt):cxa=[_fru(_C(t))for t in rxt]
  elif all(_isint(t)and 0<=t<nx for t in rxt):cxt=_B(rxt)
  elif _D(rxt)==nx:cxa=[_fru(_C(t))for t in rxt]
 if nxt is None and prep["_xn"]and not prep["log_x"]and prep["_et"]!="barh":
  ux=_F({_Y(v)for v in prep["_xv"]if v is not None})
  if 3<=_D(ux)<=10:
   ds_=[ux[i+1]-ux[i]for i in _G(_D(ux)-1)];d0=ds_[0]
   if d0>0 and all(abs(d-d0)<=_H(1e-9,abs(d0)*1e-4)for d in ds_):
    if xlim is None or((xlim[0]is None or ux[0]>=xlim[0]-1e-9)and(xlim[1]is None or ux[-1]<=xlim[1]+1e-9)):nxt=ux
 pack=lambda s:{"lb":_fru(s["label"]),"v":s["_v"],"e":s["_e"],"rl":s["_rl"],"rf":s["refs"],"rp":[[[rv,_rjf(s["key"],j,ri,_D(rvl))]for ri,rv in _Z(rvl)]for j,rvl in _Z(s["_rp"])]}
 ds,dy2,drefs,svf=[pack(s)for s in prep[_q3]],(pack(prep["y2"])if prep["y2"]else None),[_A(r,lb=_fru(r["lb"]))for r in refs],bool(fig.get("show_values",False));gaps=[]
 if prep["_et"]=="line":
  for si,s in _Z(ds):
   vs=s["v"];valid=[j for j in _G(nx)if prep["_xv"][j]is not None and vs[j]is not None]
   if _D(valid)<2:continue
   v0,v1=valid[0],valid[-1];miss_in=[j for j in _G(v0+1,v1)if prep["_xv"][j]is not None and vs[j]is None]
   if 1<=_D(miss_in)<=2:
    for j in miss_in:
     il,ir=_H(k for k in valid if k<j),_I(k for k in valid if k>j);xl_,xr_,xg=_Y(prep["_xv"][il]),_Y(prep["_xv"][ir]),_Y(prep["_xv"][j]);yl_,yr_=_Y(vs[il]),_Y(vs[ir]);fr=((_lg(xg)-_lg(xl_))/(_lg(xr_)-_lg(xl_)))if(prep["log_x"]and xg>0 and xl_>0 and xr_>0 and xr_!=xl_)else((xg-xl_)/(xr_-xl_)if xr_!=xl_ else .5)
     ym=(10.**(_lg(yl_)+fr*(_lg(yr_)-_lg(yl_))))if(prep["log_y"]and yl_>0 and yr_>0)else(yl_+fr*(yr_-yl_));gaps.append({"si":si,"x":xg,"y":ym})
 spv,snv=[0.]*nx,[0.]*nx
 if prep["_et"]==_q1:
  for s in ds:
   for j,v in _Z(s["v"]):
    if v is not None:(spv if v>=0 else snv).__setitem__(j,(spv if v>=0 else snv)[j]+v)
 fm_,fp_,fmeta,fc=_C(fig.get("fit")or"").strip().lower(),[],[],"TL"
 if fm_=="linear":
  if prep["_et"]not in("scatter","line")or not prep["_xn"]or prep["log_x"]or prep["log_y"]:warns.append("fit='linear' skipped")
  else:
   axy=[]
   for si,s in _Z(prep[_q3]):
    ols=_ols(prep["_xv"],s["_v"])
    if ols is None:warns.append("fit skipped for %r"%s["label"]);continue
    lb_=_fru(s["label"]);fp_.append({"si":si,"x0":ols["x0"],"x1":ols["x1"],"y0":ols["y0"],"y1":ols["y1"],"t":(u"R\u00b2 = %.3f"%ols["r2"])if _D(ds)==1 else(u"%s: R\u00b2 = %.3f"%(lb_,ols["r2"]))});fmeta.append(_A(ols,series=lb_,column=s[_q7],method="ols_linear",derived=True,x_range=[ols["x0"],ols["x1"]]))
    axy.extend((_Y(x),_Y(y))for x,y in zip(prep["_xv"],s["_v"])if x is not None and y is not None)
   if fp_ and axy:
    xs_,ys_=[q[0]for q in axy],[q[1]for q in axy];dx_,dy_=_H(_H(xs_)-_I(xs_),1e-12),_H(_H(ys_)-_I(ys_),1e-12);npts=[((px-_I(xs_))/dx_,(py-_I(ys_))/dy_)for px,py in axy];oc=("TL","BR","TR","BL")if fmeta[0]["slope"]>=0 else("TR","BL","TL","BR");bc={"TL":(0,.38,.74,1),"TR":(.62,1,.74,1),"BL":(0,.38,0,.26),"BR":(.62,1,0,.26)}
    fc=_I(oc,key=lambda c:(sum(1 for a,b in npts if bc[c][0]<=a<=bc[c][1]and bc[c][2]<=b<=bc[c][3]),oc.index(c)))
 elif fm_:warns.append("unsupported fit=%r"%fm_)
 sb,stop=_rsg(fig,prep,svf,warns);wpx=pmm[0]*_PM;tl,nl=_wrap(td,_H(60.,wpx-24.),9.2*_PP),_wrap(nd,_H(60.,wpx-22.),6.5*_PP);del tools,timeout
 pl={"pm":pmm,"ct":prep["_et"],"xr":xrd,"xv":prep["_xv"],"xn":prep["_xn"],"ss":ds,"y2":dy2,"y2c":_y2c(_PL,_D(ds)),"lx":prep["log_x"],"ly":prep["log_y"],"bz":prep["_bz"],"t":td,"tl":tl,"xl":xld,"yl":yld,"y2l":y2ld,"sv":svf,"rf":drefs,"ft":fp_,"fc":fc,"sb":sb,"st":stop,"nl":nl,"xlm":xlim,"ylm":ylim,"nxt":nxt,"cxt":cxt,"cxa":cxa,"spv":spv,"snv":snv,"spl":[_fdv(v)for v in spv],"snl":[_fdv(v)for v in snv],"gaps":gaps}
 svg=_rsvg(pl,fid,rel,tbl["sha256"],tbl["raw_count"]);dm=_vsr(dp,rel,fig,tbl,prep)
 if fmeta:dm["fit"]=fmeta
 fa=_si(svg,pmm);alls=prep[_q3]+([prep["y2"]]if prep["y2"]else[]);exp=[_npm(t)for t in(ttl,xl,yl)if t]+([_npm(y2l)]if prep["y2"]and y2l else[])+([_npm(s["label"])for s in alls if s["label"]]if _D(alls)>1 else[])+[_npm(r["lb"])for r in refs if r["lb"]]
 nm=_C(fig.get("name")or fid);sn=re.sub(r"[^\w.\-]+","_",os.path.basename(nm)).strip("_.")or"chart";so=os.path.abspath(os.path.join(work_dir,sn+".svg"))if work_dir else None
 if so:_wtxt(so,svg)
 stm=os.path.splitext(os.path.basename(rel))[0];excs=[{"type":"missing_data","detail":"missing data (%d N/R) in %s col %r kept as gap (not 0)"%(x["n_missing"],rel,x.get(_q7)or x.get("name")),"s":"data:%s"%stm,"action":"kept_as_gap",_q6:False}for x in dm[_q3]if x.get("n_missing",0)>0]
 np_=sum(1 for s in alls for v in s["_v"]if v is not None);nm_=sum(1 for s in alls for v in s["_v"]if v is None)
 return{"svg_path":so,"svg":svg,"fig":fid,"name":nm,"page_mm":pmm,"title":ttl,"layers":fa["layers"],"text_elements":_D(fa["texts"]),"element_ids":_D(fa["ids"]),"smallest_text_pt":fa["smallest_text_pt"],"renderer":"stdlib_svg",_q2:dm[_q2],"data_mapping":dm,"exceptions":excs,"expected_labels":exp,"labels":exp,"raw_labels":[r for s in alls for r in s["_rl"]if r is not None],"series_count":_D(alls),"point_count":np_,"warnings":warns,"counts":{_q3:_D(alls),"points":np_,"missing_points":nm_}}
def main(argv=None):
 ap=argparse.ArgumentParser(description="TraceFig stdlib chart v"+CHART_VERSION);ap.add_argument("spec");ap.add_argument("--out-dir",required=True);ap.add_argument("--input-dir",default=None);ap.add_argument("--no-mpl",action="store_true")
 a=ap.parse_args(argv);sp=os.path.abspath(a.spec);id_,od=os.path.abspath(a.input_dir or os.path.dirname(sp)or"."),os.path.abspath(a.out_dir);os.makedirs(od,exist_ok=True);raw=json.loads(_rtxt(sp));fs=(raw["figs"]if _is(raw.get("figs"),_B)else[raw])if _is(raw,_A)else([r for r in raw if _is(r,_A)and r.get("data")]if _is(raw,_B)else[])
 if not fs:raise ValueError("empty chart spec")
 for i,fg in _Z(fs,1):
  r=render_chart(fg,id_,od);sf=re.sub(r"[^\w.\-]+","_",os.path.basename(r["name"])).strip("_.")or("chart_%d"%i);_wtxt(os.path.join(od,sf+".chart-meta.json"),json.dumps({k:v for k,v in r.items()if k!="svg"},ensure_ascii=False,indent=2)+"\n")
  c=r["counts"];print("CHART_OK path=%s renderer=stdlib_svg verified=%s series=%d points=%d missing=%d"%(r["svg_path"],r[_q2],c[_q3],c["points"],c["missing_points"]))
 return 0
_render_stdlib_svg=_rsvg;_format_rich_unicode=_fru
if __name__=="__main__":
 try:sys.exit(main())
 except Exception as _e:sys.stderr.write("CHART_ERR: %s\n"%_e);sys.exit(1)
