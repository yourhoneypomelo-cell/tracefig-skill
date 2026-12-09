# -*- coding: utf-8 -*-
"""TraceFig-Forge byte-preserving SVG editor & annotated diff generator (v1.0.0).
Python 3.8+ stdlib only; optional Pillow ONLY for annotated `make_before_after_png`."""
import sys;sys.dont_write_bytecode=True
import colorsys,html,html.entities,math,os,re,xml.parsers.expat
try:import tf_ingest as _tfi
except ImportError:_tfi=None

VERSION=EDIT_VERSION="1.0.0"
CSS_PRESENTATION_PROPS=frozenset("fill fill-opacity fill-rule stroke stroke-width stroke-dasharray stroke-dashoffset stroke-linecap stroke-linejoin stroke-miterlimit stroke-opacity opacity visibility display marker marker-start marker-mid marker-end font-family font-size font-weight font-style text-anchor dominant-baseline letter-spacing word-spacing".split())
_MPR,_CPR,_LGM=frozenset("marker marker-start marker-mid marker-end".split()),frozenset("fill stroke stop-color flood-color lighting-color color".split()),frozenset("d points x1 y1 x2 y2 transform".split())
_SKC,_TXT,_BAD,_ADD=frozenset("defs marker clipPath mask pattern symbol linearGradient radialGradient".split()),frozenset("text tspan title desc flowPara flowSpan".split()),frozenset("script foreignobject iframe object embed applet handler listener".split()),frozenset("g rect circle ellipse line polyline path text tspan title desc use marker defs clipPath".split())
_NCN=re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*$")
_RENT=re.compile(r"&#(?:x[0-9a-fA-F]+|\d+);|&(?:amp|lt|gt|quot|apos|nbsp|deg|mu|times|ndash|mdash|pm|plusmn|micro|middot|alpha|beta|gamma|delta|lambda|Omega|omega);")
_HENT,_XSTD=re.compile(r"&([A-Za-z][A-Za-z0-9]+);"),frozenset("amp lt gt quot apos".split())
_NRE,_ERE=re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"),re.compile(r'encoding\s*=\s*["\']([^"\']+)["\']',re.I)
_NCOL=dict(p.split(":")for p in"black:#000000 white:#ffffff red:#ff0000 green:#008000 blue:#0000ff yellow:#ffff00 cyan:#00ffff magenta:#ff00ff gray:#808080 grey:#808080 silver:#c0c0c0 maroon:#800000 olive:#808000 lime:#00ff00 aqua:#00ffff teal:#008080 navy:#000080 fuchsia:#ff00ff purple:#800080 orange:#ffa500 brown:#a52a2a pink:#ffc0cb gold:#ffd700 indigo:#4b0082 violet:#ee82ee coral:#ff7f50 crimson:#dc143c darkgreen:#006400 darkblue:#00008b darkred:#8b0000 darkgray:#a9a9a9 darkgrey:#a9a9a9 lightgray:#d3d3d3 lightgrey:#d3d3d3 steelblue:#4682b4 slategray:#708090 transparent:transparent none:none currentcolor:currentcolor".split())

# --- Numeric & 2D affine transforms ---
number_list=lambda t:[float(x)for x in _NRE.findall(str(t or""))]
_fn=lambda t,d=0.:(lambda ns:ns[0]if ns else d)(number_list(t))
_fnum=lambda v:"0"if abs(v)<1e-9 else(lambda s:"0"if s in("","-0")else s)(("%.4f"%v).rstrip("0").rstrip("."))
_fpt=lambda p:"%s,%s"%(_fnum(p[0]),_fnum(p[1]))
_dist=lambda a,b:math.hypot(a[0]-b[0],a[1]-b[1])
_am=lambda m,p:(m[0]*p[0]+m[2]*p[1]+m[4],m[1]*p[0]+m[3]*p[1]+m[5])
_alin=lambda m,v:(m[0]*v[0]+m[2]*v[1],m[1]*v[0]+m[3]*v[1])
_uv=lambda dx,dy:(lambda d:(dx/d,dy/d)if d>1e-9 else None)(math.hypot(dx,dy))
_mmul=lambda a,b:(a[0]*b[0]+a[2]*b[1],a[1]*b[0]+a[3]*b[1],a[0]*b[2]+a[2]*b[3],a[1]*b[2]+a[3]*b[3],a[0]*b[4]+a[2]*b[5]+a[4],a[1]*b[4]+a[3]*b[5]+a[5])
_IDM=(1.,0.,0.,1.,0.,0.)

def _minv(m):
 a,b,c,d,e,f=m;dt=a*d-b*c
 if abs(dt)<1e-12:return None
 k=1./dt;return(d*k,-b*k,-c*k,a*k,(c*f-d*e)*k,(b*e-a*f)*k)

def parse_transform(text):
 mat=_IDM
 for fn,ag in re.findall(r"([a-zA-Z]+)\s*\(([^)]*)\)",str(text or"")):
  fn,v=fn.lower(),number_list(ag)
  if not v:continue
  if fn=="translate":cur=(1.,0.,0.,1.,v[0],v[1]if len(v)>1 else 0.)
  elif fn=="scale":cur=(v[0],0.,0.,v[1]if len(v)>1 else v[0],0.,0.)
  elif fn=="rotate":
   r=math.radians(v[0]);cs,sn=math.cos(r),math.sin(r);cur=(cs,sn,-sn,cs,0.,0.)
   if len(v)>=3:cur=_mmul(_mmul((1.,0.,0.,1.,v[1],v[2]),cur),(1.,0.,0.,1.,-v[1],-v[2]))
  elif fn=="skewx":cur=(1.,0.,math.tan(math.radians(v[0])),1.,0.,0.)
  elif fn=="skewy":cur=(1.,math.tan(math.radians(v[0])),0.,1.,0.,0.)
  elif fn=="matrix"and len(v)>=6:cur=tuple(v[:6])
  else:continue
  mat=_mmul(mat,cur)
 return mat

def element_transforms(els):
 ms=[_IDM]*len(els)
 for e in els:pm=ms[e["parent"]]if e["parent"]is not None else _IDM;t=e["attrs"].get("transform");ms[e["index"]]=_mmul(pm,parse_transform(t))if t else pm
 return ms

# --- CSS cascade v2 (!important, rgb/hsl, compound selectors) ---
def _sp_imp(v):
 s=str(v or"").strip();m=re.search(r"\s*!\s*important\s*$",s,re.I);return(s[:m.start()].strip(),True)if m else(s,False)
_cnum=lambda t,mx:max(0.,min(mx,float(t.strip()[:-1])*mx/100. if t.strip().endswith("%")else float(t.strip())))
def _hue(tok):
 t=tok.strip().lower()
 for sf,m in(("grad",.9),("turn",360.),("deg",1.)):
  if t.endswith(sf):return float(t[:-len(sf)])*m
 return math.degrees(float(t[:-3]))if t.endswith("rad")else float(t)
def _frgba(r,g,b,a=None):
 ri,gi,bi=(int(round(max(0.,min(255.,x))))for x in(r,g,b))
 return"#%02x%02x%02x"%(ri,gi,bi)if(a is None or abs(a-1.)<1e-4)else"rgba(%d,%d,%d,%s)"%(ri,gi,bi,_fnum(round(max(0.,min(1.,a)),4)))

def normalize_css_color(val):
 raw=_sp_imp(val)[0].strip().lower()
 if not raw:return""
 if raw in _NCOL:return _NCOL[raw]
 m=re.match(r"^#([0-9a-f]{3}|[0-9a-f]{4}|[0-9a-f]{6}|[0-9a-f]{8})$",raw)
 if m:
  h=m.group(1)
  if len(h)==3:return"#"+"".join(c*2 for c in h)
  if len(h)==6:return"#"+h
  return _frgba(*(int(c*2,16)for c in h[:3]),int(h[3]*2,16)/255.)if len(h)==4 else _frgba(int(h[0:2],16),int(h[2:4],16),int(h[4:6],16),int(h[6:8],16)/255.)
 m=re.match(r"^(rgba?|hsla?)\(([^)]+)\)$",raw)
 if m:
  try:
   s=m.group(2).strip()
   if"/"in s:a_,b_=s.split("/",1);ps,at=[p for p in re.split(r"[\s,]+",a_.strip())if p],b_.strip()
   else:ps=[p.strip()for p in(s.split(",")if","in s else re.split(r"\s+",s))if p.strip()];ps,at=(ps[:3],ps[3])if len(ps)==4 else(ps,None)
   if len(ps)==3:
    a=_cnum(at,1.)if at else None
    if m.group(1).startswith("rgb"):return _frgba(_cnum(ps[0],255.),_cnum(ps[1],255.),_cnum(ps[2],255.),a)
    r,g,b=colorsys.hls_to_rgb((_hue(ps[0])%360.)/360.,_cnum(ps[2],100.)/100.,_cnum(ps[1],100.)/100.);return _frgba(r*255.,g*255.,b*255.,a)
  except ValueError:pass
 return re.sub(r"\s+"," ",raw)

def normalize_css_value(prop,val):
 if val is None:return""
 pl,cl=str(prop or"").strip().lower(),_sp_imp(val)[0].strip()
 if not cl:return""
 if pl in _CPR:return normalize_css_color(cl)
 if pl in _MPR:m=re.match(r"^url\(\s*['\"]?([^'\")]+)['\"]?\s*\)$",cl,re.I);return"none"if cl.lower()=="none"else(("url(%s)"%m.group(1).strip())if m else cl)
 if pl=="stroke-dasharray":ns=number_list(cl);return"none"if cl.lower()=="none"else(" ".join(_fnum(x)for x in ns)if ns else re.sub(r"[\s,]+"," ",cl).lower())
 if pl in("stroke-width","font-size","opacity","fill-opacity","stroke-opacity","stroke-dashoffset"):
  m=re.match(r"^([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)\s*(?:px)?$",cl,re.I)
  if m:return _fnum(float(m.group(1)))
 return re.sub(r"\s+"," ",cl).lower()

def parse_style(s):
 ps,cur,d,q=[],[],0,None
 for ch in(str(s)+";"if s else""):
  if q:cur.append(ch);q=None if ch==q else q
  elif ch in"'\"":q=ch;cur.append(ch)
  elif ch in"()":d+=1 if ch=="("else-1 if d>0 else 0;cur.append(ch)
  elif ch==";"and d==0:
   p="".join(cur).strip();cur=[]
   if":"in p:k,v=p.split(":",1);k=k.strip().lower();(ps.append((k,v.strip()))if k else None)
  else:cur.append(ch)
 return ps

def style_dict(s):
 res,imp={},{}
 for k,v in parse_style(s):
  ii=_sp_imp(v)[1]
  if k not in res or ii or not imp.get(k):res[k],imp[k]=v,ii
 return res

def format_style(pairs,updates):
 ord_,um=[],{}
 for k,v in updates:kl=str(k).strip().lower();(ord_.append(kl)if kl not in um else None);um[kl]=str(v).strip()
 out,done=[],set()
 for k,v in pairs:
  if k in um:
   if k not in done:out.append((k,um[k]));done.add(k)
  else:out.append((k,v))
 out.extend((kl,um[kl])for kl in ord_ if kl not in done);return";".join("%s:%s"%kv for kv in out)

def _psel(sel):
 s=sel.strip()
 if not s or":"in s:return None
 tks=re.findall(r"[>+~]|(?:[^\s>+~\[]|\[[^\]]*\])+",s)
 if not tks:return None
 ch,cb,si,sc,st=[],None,0,0,0
 for tk in tks:
  if tk in">+~":
   if tk in"+~":return None
   cb=tk;continue
  if ch and cb is None:cb=" "
  tg=eid=None;cls,ats,pos=[],[],0
  while pos<len(tk):
   m=re.match(r"\*|#([A-Za-z0-9_-]+)|\.([A-Za-z0-9_-]+)|\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_-]*)",tk[pos:])
   if not m:return None
   pos+=len(m.group(0))
   if m.group(1):eid=m.group(1);si+=1
   elif m.group(2):cls.append(m.group(2));sc+=1
   elif m.group(3):b=m.group(3).strip();ats.append((b.split("=",1)[0].strip(),b.split("=",1)[1].strip().strip("'\""))if"="in b else(b,None));sc+=1
   elif m.group(4):tg=m.group(4).lower();st+=1
  ch.append((cb,tg,eid,tuple(cls),tuple(ats)));cb=None
 return(ch,(si,sc,st))if ch else None

def parse_svg_css(els):
 rules,od=[],0
 for e in els:
  if e["tag"]!="style"or not e.get("text"):continue
  css=re.sub(r"@[A-Za-z-]+[^{;]*;"," ",re.sub(r"/\*.*?\*/"," ",e["text"],flags=re.S))
  while True:
   m=re.search(r"@[A-Za-z-]+[^{]*\{",css)
   if not m:break
   d,k=1,m.end()
   while k<len(css)and d>0:d+=(1 if css[k]=="{"else(-1 if css[k]=="}"else 0));k+=1
   css=css[:m.start()]+" "+css[k:]
  for m in re.finditer(r"([^{}]+)\{([^{}]*)\}",css):
   dc={}
   for k,v in parse_style(m.group(2)):
    cv,ii=_sp_imp(v)
    if k not in dc or ii or not dc[k][1]:dc[k]=(cv,ii)
   if dc:
    for sl in m.group(1).split(","):
     p=_psel(sl)
     if p:rules.append({"chain":p[0],"spec":p[1],"order":od,"decls":dc});od+=1
 return rules

_msimp=lambda el,sp:(not sp[1]or el["tag"].lower()==sp[1])and(not sp[2]or el["attrs"].get("id")==sp[2])and(not sp[3]or all(c in(el["attrs"].get("class")or"").split()for c in sp[3]))and all(ak in el["attrs"]and(av is None or el["attrs"].get(ak)==av)for ak,av in sp[4])
def _mchain(el,ch,els):
 if not _msimp(el,ch[-1]):return False
 if len(ch)==1:return True
 if els is None:return False
 def rec(ci,ix):
  if ci<0:return True
  p=els[ix]["parent"]
  if p is None:return False
  if ch[ci+1][0]==">":return _msimp(els[p],ch[ci])and rec(ci-1,p)
  while p is not None:
   if _msimp(els[p],ch[ci])and rec(ci-1,p):return True
   p=els[p]["parent"]
  return False
 return rec(len(ch)-2,el["index"])

def css_meta_for(el,rules,els=None):
 best={}
 for r in(rules or()):
  if _mchain(el,r["chain"],els):
   for k,(cv,ii)in r["decls"].items():
    ky=(1 if ii else 0,r["spec"],r["order"])
    if k not in best or ky>=best[k][0]:best[k]=(ky,cv,ii)
 return{k:(v[1],v[2])for k,v in best.items()}

css_props_for=lambda el,rules,els=None:{k:v[0]for k,v in css_meta_for(el,rules,els).items()}
def _eff_css(el,prop,imap=None,cm=None):
 pl=prop.lower();im=imap if imap is not None else style_dict(el["attrs"].get("style"));c=cm or{}
 iv,ii=_sp_imp(im[pl])if pl in im else(None,False);cv,ci=c[pl]if pl in c else(None,False)
 return cv if(ci and not ii)else(iv if iv is not None else(cv if cv is not None else el["attrs"].get(prop)))
def _eff_mk(el,prop,rules=None,els=None,cm=None):
 im=style_dict(el["attrs"].get("style"));c=cm if cm is not None else(css_meta_for(el,rules,els)if rules else{})
 return next((str(v).strip()for p in(prop,"marker")for v in(_eff_css(el,p,im,c),)if v is not None and str(v).strip()!=""),"")
effective_markers=lambda el,rules=None,els=None:(lambda c:[p for p in("marker-start","marker-end")if"url("in _eff_mk(el,p,cm=c).lower()])(css_meta_for(el,rules,els)if rules else{})

# --- Path parsing, exact Bezier/path bboxes, reversal & tangents ---
def _parc(s):
 out,s,i=[],str(s or""),0;n=len(s)
 def rd(fl=0):
  nonlocal i
  while i<n and s[i]in" \t\r\n,":i+=1
  if fl:
   if i<n and s[i]in"01":v=float(s[i]);i+=1;return v
   return None
  m=_NRE.match(s,i)
  if not m:return None
  i=m.end();return float(m.group(0))
 while i<n:
  vs=[rd(f)for f in(0,0,0,1,1,0,0)]
  if any(v is None for v in vs):break
  out.append(vs)
 return out

def normalize_path_segments(d_str):
 segs,x,y,sx,sy,lc2,lq,pc=[],0.,0.,0.,0.,None,None,""
 sz={"M":2,"L":2,"H":1,"V":1,"C":6,"S":4,"Q":4,"T":2,"A":7,"Z":0}
 for cmd,args in re.findall(r"([MmLlHhVvCcSsQqTtAaZz])([^MmLlHhVvCcSsQqTtAaZz]*)",str(d_str or"")):
  up,rel=cmd.upper(),cmd.islower();pt=lambda a,b:(x+a,y+b)if rel else(a,b)
  if up=="Z":segs.append(("Z",(x,y),(sx,sy)));x,y,lc2,lq,pc=sx,sy,None,None,"Z";continue
  if up=="A":
   for rx,ry,rot,la,sw,ex,ey in _parc(args):nx,ny=pt(ex,ey);segs.append(("A",(x,y),abs(rx),abs(ry),rot,int(la!=0),int(sw!=0),(nx,ny)));x,y=nx,ny
   lc2=lq=None;pc="A";continue
  vs,st=number_list(args),sz[up]
  for i in range(0,max(len(vs)-st+1,0),st):
   c=vs[i:i+st]
   if up in("M","L"):
    nx,ny=pt(c[0],c[1])
    if up=="M"and i==0:sx,sy=nx,ny;segs.append(("M",(nx,ny)))
    else:segs.append(("L",(x,y),(nx,ny)))
    x,y,lc2,lq=nx,ny,None,None
   elif up=="H":nx=x+c[0]if rel else c[0];segs.append(("L",(x,y),(nx,y)));x,lc2,lq=nx,None,None
   elif up=="V":ny=y+c[0]if rel else c[0];segs.append(("L",(x,y),(x,ny)));y,lc2,lq=ny,None,None
   elif up in("C","S"):c1,c2,en=(pt(c[0],c[1]),pt(c[2],c[3]),pt(c[4],c[5]))if up=="C"else(((2*x-lc2[0],2*y-lc2[1])if(pc in("C","S")and lc2)else(x,y)),pt(c[0],c[1]),pt(c[2],c[3]));segs.append(("C",(x,y),c1,c2,en));x,y,lc2,lq=en[0],en[1],c2,None
   elif up in("Q","T"):c1,en=(pt(c[0],c[1]),pt(c[2],c[3]))if up=="Q"else(((2*x-lq[0],2*y-lq[1])if(pc in("Q","T")and lq)else(x,y)),pt(c[0],c[1]));segs.append(("Q",(x,y),c1,en));x,y,lq,lc2=en[0],en[1],c1,None
   pc=up
 return segs

def _cext(p0,p1,p2,p3):
 a,b,c=-p0+3*p1-3*p2+p3,2*(p0-2*p1+p2),p1-p0
 ts=([-c/b]if abs(b)>1e-12 else[])if abs(a)<1e-12 else((lambda d:[(-b+math.sqrt(d))/(2*a),(-b-math.sqrt(d))/(2*a)]if d>=0 else[])(b*b-4*a*c))
 return[p0,p3]+[(1-t)**3*p0+3*(1-t)**2*t*p1+3*(1-t)*t*t*p2+t**3*p3 for t in ts if 0.<t<1.]

def _qext(p0,p1,p2):
 d=p0-2*p1+p2;t=(p0-p1)/d if abs(d)>1e-12 else-1.;return[p0,p2]+([(1-t)**2*p0+2*(1-t)*t*p1+t*t*p2]if 0.<t<1. else[])

def _path_bbox(d_str,mat=None):
 segs=normalize_path_segments(d_str)
 if not segs:return None
 xf=(lambda p:_am(mat,p))if mat is not None else(lambda p:p);xs,ys=[],[]
 for s in segs:
  k=s[0]
  if k=="M":p=xf(s[1]);xs.append(p[0]);ys.append(p[1])
  elif k in("L","Z"):a,b=xf(s[1]),xf(s[2]);xs.extend((a[0],b[0]));ys.extend((a[1],b[1]))
  elif k=="C":p0,c1,c2,p1=xf(s[1]),xf(s[2]),xf(s[3]),xf(s[4]);xs.extend(_cext(p0[0],c1[0],c2[0],p1[0]));ys.extend(_cext(p0[1],c1[1],c2[1],p1[1]))
  elif k=="Q":p0,c1,p1=xf(s[1]),xf(s[2]),xf(s[3]);xs.extend(_qext(p0[0],c1[0],p1[0]));ys.extend(_qext(p0[1],c1[1],p1[1]))
  elif k=="A":
   p0,rx,ry,p1=s[1],s[2],s[3],s[7];a,b=xf(p0),xf(p1);xs.extend((a[0],b[0]));ys.extend((a[1],b[1]))
   if rx>0 and ry>0:mx,my=.5*(p0[0]+p1[0]),.5*(p0[1]+p1[1]);[(xs.append(gp[0]),ys.append(gp[1]))for d_ in((rx,0),(-rx,0),(0,ry),(0,-ry))for gp in(xf((mx+d_[0],my+d_[1])),)]
 return(min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys))if xs else None

_ser_segs=lambda segs:" ".join("M "+_fpt(s[1])if s[0]=="M"else("L "+_fpt(s[2])if s[0]=="L"else("C %s %s %s"%(_fpt(s[2]),_fpt(s[3]),_fpt(s[4]))if s[0]=="C"else("Q %s %s"%(_fpt(s[2]),_fpt(s[3]))if s[0]=="Q"else("A %s,%s %s %d %d %s"%(_fnum(s[2]),_fnum(s[3]),_fnum(s[4]),s[5],s[6],_fpt(s[7]))if s[0]=="A"else"Z"))))for s in segs)
def _split_sub(segs):
 subs,cur=[],[]
 for s in segs:
  if s[0]=="M"and cur:subs.append(cur);cur=[s]
  else:cur.append(s)
 return subs+([cur]if cur else[])

def reverse_path_d(d_str):
 subs=_split_sub(normalize_path_segments(d_str))
 if not subs:return None
 out=[]
 for sp in subs:
  cl,dr=any(s[0]=="Z"for s in sp),[s for s in sp if s[0]in("L","C","Q","A")]
  if not dr:out.extend(sp);continue
  st=dr[-1][-1]
  if cl and _dist(st,dr[0][1])>1e-6:dr.append(("L",st,dr[0][1]));st=dr[-1][-1]
  out.append(("M",st))
  for s in reversed(dr):k=s[0];out.append(("L",s[2],s[1])if k=="L"else(("C",s[4],s[3],s[2],s[1])if k=="C"else(("Q",s[3],s[2],s[1])if k=="Q"else("A",s[7],s[2],s[3],s[4],s[5],1-s[6],s[1]))))
  if cl:out.append(("Z",dr[0][1],st))
 return _ser_segs(out)

reverse_polyline_points=lambda ps:(lambda pts:" ".join(_fpt(p)for p in reversed(pts))if len(pts)>=2 else ps)(list(zip(number_list(ps)[0::2],number_list(ps)[1::2])))
def _stan(s,ae):
 k=s[0]
 if k=="L":return _uv(s[2][0]-s[1][0],s[2][1]-s[1][1])
 if k=="C":p0,c1,c2,p1=s[1],s[2],s[3],s[4];return next((u for a,b in(((p1,c2),(p1,c1),(p1,p0))if ae else((c1,p0),(c2,p0),(p1,p0)))for u in(_uv(a[0]-b[0],a[1]-b[1]),)if u),None)
 if k=="Q":p0,c1,p1=s[1],s[2],s[3];return(_uv(p1[0]-c1[0],p1[1]-c1[1])if ae else _uv(c1[0]-p0[0],c1[1]-p0[1]))or _uv(p1[0]-p0[0],p1[1]-p0[1])
 return _uv(s[7][0]-s[1][0],s[7][1]-s[1][1])if k=="A"else None
_out_u=lambda pts,ae:None if len(pts)<2 else next((u for a,b in(((pts[-1],p)for p in reversed(pts[:-1]))if ae else((pts[0],p)for p in pts[1:]))for u in(_uv(a[0]-b[0],a[1]-b[1]),)if u),None)

def line_points(el,mat=None):
 tg,at=el["tag"],el["attrs"]
 pts=[(_fn(at.get("x1")),_fn(at.get("y1"))),(_fn(at.get("x2")),_fn(at.get("y2")))]if tg=="line"else(list(zip(number_list(at.get("points"))[0::2],number_list(at.get("points"))[1::2]))if tg in("polyline","polygon")else([s[1]if s[0]=="M"else(s[2]if s[0]=="Z"else s[-1])for s in normalize_path_segments(at.get("d",""))]if tg=="path"else[]))
 return[_am(mat,p)for p in pts]if(mat is not None and pts)else pts

def path_end_tangents(el,mat=None):
 if el["tag"]=="path":
  dr=[s for s in normalize_path_segments(el["attrs"].get("d",""))if s[0]in("L","C","Q","A")]
  if not dr:return None
  p0,p1=dr[0][1],dr[-1][-1];t0,t1=_stan(dr[0],False),_stan(dr[-1],True)
  u0,u1=((-t0[0],-t0[1])if t0 else _uv(p0[0]-p1[0],p0[1]-p1[1])),(t1 or _uv(p1[0]-p0[0],p1[1]-p0[1]))
  if mat is not None:p0,p1=_am(mat,p0),_am(mat,p1);u0=_uv(*_alin(mat,u0))if u0 else None;u1=_uv(*_alin(mat,u1))if u1 else None
  return(p0,u0,p1,u1)
 pts=line_points(el,mat);return(pts[0],_out_u(pts,False),pts[-1],_out_u(pts,True))if len(pts)>=2 else None

def _sample_segs(el,mat=None):
 if el["tag"]in("line","polyline"):pts=line_points(el,mat);return list(zip(pts[:-1],pts[1:]))
 if el["tag"]!="path":return[]
 out=[]
 for s in normalize_path_segments(el["attrs"].get("d","")):
  k=s[0]
  if k in("L","A"):out.append((s[1],s[2]if k=="L"else s[7]))
  elif k in("C","Q"):
   n,pv=(8 if k=="C"else 6),s[1]
   for i in range(1,n+1):t=i/float(n);mt=1.-t;pt=tuple((mt**3*s[1][j]+3*mt*mt*t*s[2][j]+3*mt*t*t*s[3][j]+t**3*s[4][j])if k=="C"else(mt*mt*s[1][j]+2*mt*t*s[2][j]+t*t*s[3][j])for j in(0,1));out.append((pv,pt));pv=pt
 return[(_am(mat,a),_am(mat,b))for a,b in out]if mat is not None else out

def _seg_hits_aabb(p0,p1,bx,by,bw,bh):
 dx,dy,t0,t1=p1[0]-p0[0],p1[1]-p0[1],0.,1.
 for p,q in((-dx,p0[0]-bx),(dx,bx+bw-p0[0]),(-dy,p0[1]-by),(dy,by+bh-p0[1])):
  if abs(p)<1e-12:
   if q<0.:return False
  else:
   r=q/p
   if p<0.:
    if r>t1:return False
    t0=max(t0,r)
   elif r<t0:return False
   else:t1=min(t1,r)
 return t0<=t1

def _in_defs(els):
 s=set()
 for e in els:
  if e["tag"]in _SKC or(e["parent"]is not None and e["parent"]in s):s.add(e["index"])
 return s

def _desc(els,ri):
 o,st={ri},list(els[ri]["children"])
 while st:c=st.pop();(o.add(c),st.extend(els[c]["children"]))if c not in o else None
 return o

# --- Arrowheads + Unified `_el_bbox` (rect/circle/ellipse/polygon/path/use/g/text) ---
_is_rq=lambda pts:len(pts)==4 and all(v1 and v2 and abs(v1[0]*v2[0]+v1[1]*v2[1])<=.12 for i in range(4)for v1,v2 in((_uv(pts[(i-1)%4][0]-pts[i][0],pts[(i-1)%4][1]-pts[i][1]),_uv(pts[(i+1)%4][0]-pts[i][0],pts[(i+1)%4][1]-pts[i][1])),))
def _detect_tip(pts):
 n=len(pts)
 if n==3:
  d01,d12,d20=_dist(pts[0],pts[1]),_dist(pts[1],pts[2]),_dist(pts[2],pts[0])
  if max(d01,d12,d20)-min(d01,d12,d20)<=1e-3:return None,None,None
  c=sorted((abs(s1-s2),-_dist(pts[ti],bm),pts[ti],bm)for ti,b1,b2,s1,s2 in((0,1,2,d01,d20),(1,0,2,d01,d12),(2,0,1,d12,d20))for bm in((.5*(pts[b1][0]+pts[b2][0]),.5*(pts[b1][1]+pts[b2][1])),))
  return c[0][2],c[0][3],c[0][3]
 if n==4 and not _is_rq(pts):
  cr=[(pts[i][0]-pts[(i-1)%4][0])*(pts[(i+1)%4][1]-pts[i][1])-(pts[i][1]-pts[(i-1)%4][1])*(pts[(i+1)%4][0]-pts[i][0])for i in range(4)]
  pos,neg=[i for i,v in enumerate(cr)if v>1e-6],[i for i,v in enumerate(cr)if v<-1e-6]
  if len(pos)==1 or len(neg)==1:ni=pos[0]if len(pos)==1 else neg[0];w1,w2=pts[(ni+1)%4],pts[(ni+3)%4];return pts[(ni+2)%4],(.5*(w1[0]+w2[0]),.5*(w1[1]+w2[1])),pts[ni]
  c=sorted((abs(_dist(pts[ti],pts[(ti-1)%4])-_dist(pts[ti],pts[(ti+1)%4])),-_dist(pts[ti],bm),pts[ti],bm,pts[(ti+2)%4])for ti in range(4)for bm in((.5*(pts[(ti-1)%4][0]+pts[(ti+1)%4][0]),.5*(pts[(ti-1)%4][1]+pts[(ti+1)%4][1])),))
  return c[0][2],c[0][3],c[0][4]
 return None,None,None

def _clin(el):
 sg=normalize_path_segments(el["attrs"].get("d",""));return([s[1]if s[0]=="M"else s[2]for s in sg if s[0]in("M","L")]or None)if(sg and any(s[0]=="Z"for s in sg)and not any(s[0]in("C","Q","A")for s in sg))else None

def _poly_heads(els,ms,ind,rules=None):
 hds=[]
 for e in els:
  if e["index"]in ind:continue
  if e["tag"]=="polygon":pts=line_points(e,ms[e["index"]])
  elif e["tag"]=="path":
   raw=_clin(e)
   if not raw or(_eff_css(e,"fill",cm=css_meta_for(e,rules,els)if rules else{})or"").strip().lower()=="none":continue
   pts=[_am(ms[e["index"]],p)for p in raw]
  else:continue
  if len(pts)>=2 and _dist(pts[0],pts[-1])<1e-6:pts=pts[:-1]
  if len(pts)not in(3,4):continue
  xs,ys=[p[0]for p in pts],[p[1]for p in pts];w,h=max(xs)-min(xs),max(ys)-min(ys)
  if w>28. or h>28. or max(w,h)<2.5 or w*h>450. or(len(pts)==4 and _is_rq(pts)):continue
  tip,bm,nt=_detect_tip(pts);hds.append({"index":e["index"],"id":e["attrs"].get("id"),"tag":e["tag"],"pts":pts,"center":(sum(xs)/len(pts),sum(ys)/len(pts)),"tip":tip,"base_mid":bm,"notch":nt})
 return hds

_dpoly=lambda pt,ph:min(_dist(pt,r)for r in([ph["center"]]+list(ph["pts"])+[x for x in(ph["base_mid"],ph.get("notch"))if x]))
def _lpm(pts,phs,tgs=None):
 if len(pts)<2 or not phs:return[]
 p0,p1=pts[0],pts[-1];u0,u1=(tgs[1]if(tgs and tgs[1])else _out_u(pts,False)),(tgs[3]if(tgs and tgs[3])else _out_u(pts,True));out=[]
 for ph in phs:
  ds,de=_dpoly(p0,ph),_dpoly(p1,ph)
  for kd,d1,d2,u in(("polygon-start",ds,de,u0),("polygon-end",de,ds,u1)):
   if d1<=12. and d1<d2:
    if ph["tip"]and ph["base_mid"]and u:
     v=_uv(ph["tip"][0]-ph["base_mid"][0],ph["tip"][1]-ph["base_mid"][1])
     if v and v[0]*u[0]+v[1]*u[1]<.25:continue
    out.append((kd,ph));break
 return out

def _is_pbox(el,rules=None,els=None):
 if el["tag"]!="path":return False
 sg=normalize_path_segments(el["attrs"].get("d")or"")
 if any(s[0]=="Z"for s in sg):return True
 fl=(_eff_css(el,"fill",cm=css_meta_for(el,rules,els)if rules else{})or"").strip().lower()
 if sg and fl and fl not in("none","transparent"):pts=[s[1]if s[0]=="M"else s[-1]for s in sg if s[0]in("M","L","C","Q","A")];return len(pts)>=3 and _dist(pts[0],pts[-1])<=2.5
 return False

_rbb=lambda m,x,y,w,h:(lambda gp:(min(p[0]for p in gp),min(p[1]for p in gp),max(p[0]for p in gp)-min(p[0]for p in gp),max(p[1]for p in gp)-min(p[1]for p in gp)))([_am(m,p)for p in((x,y),(x+w,y),(x+w,y+h),(x,y+h))])
def _sbb(el,mat,api=None,rules=None,els=None,inc=False):
 tg,at,ap=el["tag"],el["attrs"],(api or())
 if tg=="rect":x,y,w,h=(_fn(at.get(k))for k in("x","y","width","height"));return _rbb(mat,x,y,w,h)if(w>0 and h>0)else None
 if tg in("circle","ellipse"):
  cx,cy=_fn(at.get("cx")),_fn(at.get("cy"));rx,ry=(_fn(at.get("r")),_fn(at.get("r")))if tg=="circle"else(_fn(at.get("rx")),_fn(at.get("ry")))
  if rx<=0 or ry<=0:return None
  ux,uy=_alin(mat,(rx,0.));vx,vy=_alin(mat,(0.,ry));gx,gy=_am(mat,(cx,cy));hx,hy=math.hypot(ux,vx),math.hypot(uy,vy);return(gx-hx,gy-hy,2*hx,2*hy)
 if tg=="polygon"and el["index"]not in ap:
  pts=line_points(el,mat)
  if len(pts)>=3:xs,ys=[p[0]for p in pts],[p[1]for p in pts];bw,bh=max(xs)-min(xs),max(ys)-min(ys);return None if(bw<=0 or bh<=0 or(not inc and bw*bh<200.))else(min(xs),min(ys),bw,bh)
 if tg=="path"and el["index"]not in ap and(inc or _is_pbox(el,rules,els)):
  bb=_path_bbox(at.get("d",""),mat);return None if(bb is None or(not inc and(bb[2]<=1. or bb[3]<=1. or bb[2]*bb[3]<100.)))else bb
 if inc and tg in("line","polyline"):
  pts=line_points(el,mat)
  if pts:xs,ys=[p[0]for p in pts],[p[1]for p in pts];return(min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys))
 return None

def _el_bbox(els,el,ms=None,api=None,rules=None,include_all=True,_seen=None):
 """Exact global bounding box (x,y,w,h) for rect/circle/ellipse/polygon/path/use/g/text under ancestor transforms."""
 ms=ms if ms is not None else element_transforms(els);mat=ms[el["index"]];ap=api or set()
 bb=_sbb(el,mat,ap,rules,els,include_all)
 if bb is not None:return bb
 tg,at=el["tag"],el["attrs"]
 if tg=="use":
  x,y,w,h=(_fn(at.get(k))for k in("x","y","width","height"))
  if w>0 and h>0:return _rbb(mat,x,y,w,h)
  hr=(at.get("href")or at.get("xlink:href")or"").strip();rid=hr[1:]if hr.startswith("#")else"";sn=set(_seen or())
  if rid and rid not in sn:
   sn.add(rid);ref=next((e for e in els if e["attrs"].get("id")==rid),None)
   if ref is not None:
    um=_mmul(mat,(1.,0.,0.,1.,x,y));bs,st=[],[(ref["index"],um)]
    while st:
     ci,pm=st.pop();ch=els[ci];cm=_mmul(pm,parse_transform(ch["attrs"].get("transform")))
     if ch["tag"]=="use"and ci!=el["index"]:
      ux,uy,uw,uh=(_fn(ch["attrs"].get(k))for k in("x","y","width","height"))
      if uw>0 and uh>0:bs.append(_rbb(cm,ux,uy,uw,uh))
      else:
       nh=(ch["attrs"].get("href")or ch["attrs"].get("xlink:href")or"").strip();nid=nh[1:]if nh.startswith("#")else""
       if nid and nid not in sn:sn.add(nid);nr=next((e for e in els if e["attrs"].get("id")==nid),None);(st.append((nr["index"],_mmul(cm,(1.,0.,0.,1.,ux,uy))))if nr else None)
     else:cb=_sbb(ch,cm,ap,rules,els,True);(bs.append(cb)if cb else None)
     st.extend((sub,cm)for sub in ch["children"])
    if bs:x0,y0=min(b[0]for b in bs),min(b[1]for b in bs);return(x0,y0,max(b[0]+b[2]for b in bs)-x0,max(b[1]+b[3]for b in bs)-y0)
    if ref["tag"]=="symbol":vb=number_list(ref["attrs"].get("viewBox"));return _rbb(um,vb[0],vb[1],vb[2],vb[3])if(len(vb)>=4 and vb[2]>0 and vb[3]>0)else None
  return None
 if tg in("text","tspan")and include_all:
  xs,ys=number_list(at.get("x")),number_list(at.get("y"))
  for ci in([]if(xs and ys)else el["children"]):
   if els[ci]["tag"]=="tspan":xs,ys=xs or number_list(els[ci]["attrs"].get("x")),ys or number_list(els[ci]["attrs"].get("y"))
  if not(xs and ys)and el["parent"]is not None:xs,ys=xs or number_list(els[el["parent"]]["attrs"].get("x")),ys or number_list(els[el["parent"]]["attrs"].get("y"))
  if xs and ys:
   cm=css_meta_for(el,rules,els)if rules else{};fs=_fn(_eff_css(el,"font-size",cm=cm),12.)or 12.;anc=(_eff_css(el,"text-anchor",cm=cm)or"start").strip().lower();tw=max(fs*.8,len(el["text"]or"")*fs*.56)
   lx=xs[0]-(tw*.5 if anc=="middle"else(tw if anc=="end"else 0.));nl=max(1,len([c for c in el["children"]if els[c]["tag"]=="tspan"and els[c]["attrs"].get("dy")not in(None,"","0")]))
   return _rbb(mat,lx,ys[0]-fs*.85,tw,max(fs*1.15,fs*1.2*nl))
 bs=[cb for ci in _desc(els,el["index"])if ci!=el["index"]for cb in(_el_bbox(els,els[ci],ms,ap,rules,include_all,_seen)if els[ci]["tag"]=="use"else _sbb(els[ci],ms[ci],ap,rules,els,include_all),)if cb]
 return(min(b[0]for b in bs),min(b[1]for b in bs),max(b[0]+b[2]for b in bs)-min(b[0]for b in bs),max(b[1]+b[3]for b in bs)-min(b[1]for b in bs))if bs else None

_el_gbb=lambda els,el,ms,ap,cr=None:_el_bbox(els,el,ms,ap,cr,False)or _el_bbox(els,el,ms,ap,cr,True)
def _svg_vb(els):
 if not els:return None
 ra=els[0]["attrs"];vb=number_list(ra.get("viewBox"))
 if len(vb)>=4 and vb[2]>0 and vb[3]>0:return(vb[0],vb[1],vb[2],vb[3])
 rws,rhs=str(ra.get("width")or"").strip().lower(),str(ra.get("height")or"").strip().lower();rw,rh=_fn(rws),_fn(rhs)
 return(0.,0.,rw*(96./25.4 if rws.endswith("mm")else 1.),rh*(96./25.4 if rhs.endswith("mm")else 1.))if(rw>0 and rh>0 and"%"not in rws+rhs)else None

def _obstacles(els,ms,ind,ap,cr):
 vb=_svg_vb(els);pa=(vb[2]*vb[3])if vb else None
 return[(e,bb)for e in els if e["index"]not in ind for bb in(_el_bbox(els,e,ms,ap,cr,True)if e["tag"]=="use"else _sbb(e,ms[e["index"]],ap,cr,els,False),)if bb and 0<bb[2]*bb[3]<=250000 and not(pa and bb[2]*bb[3]>=.8*pa)]

def line_facts(els):
 if isinstance(els,(bytes,bytearray,str)):els=svg_elements(els)
 if not els:return{}
 ind,ms,cr=_in_defs(els),element_transforms(els),parse_svg_css(els);phs=_poly_heads(els,ms,ind,cr);ap={p["index"]for p in phs}
 def bid(el):
  c=el["index"]
  while c is not None:
   if els[c]["attrs"].get("id")and(c==el["index"]or els[c]["parent"]is not None):return els[c]["attrs"]["id"]
   c=els[c]["parent"]
  return"a box"
 boxes=[(e,bb,bid(e))for e,bb in _obstacles(els,ms,ind,ap,cr)];texts=[]
 for e in els:
  if e["index"]in ind or e["tag"]!="text"or not e["text"]:continue
  xs,ys=number_list(e["attrs"].get("x")),number_list(e["attrs"].get("y"))
  for ci in([]if(xs and ys)else e["children"]):
   if els[ci]["tag"]=="tspan":xs,ys=xs or number_list(els[ci]["attrs"].get("x")),ys or number_list(els[ci]["attrs"].get("y"))
  if xs and ys:texts.append(_am(ms[e["index"]],(xs[0],ys[0]))+(e["text"],))
 def owner(pt):
  best=min(((0 if(d==0. and min(pt[0]-bx,bx+bw-pt[0],pt[1]-by,by+bh-pt[1])<=1.5)else 1,bw*bh,d,(bx,by,bw,bh),bn)for _,(bx,by,bw,bh),bn in boxes for d in(max(max(bx-pt[0],0.,pt[0]-bx-bw),max(by-pt[1],0.,pt[1]-by-bh)),)if d<=10.),default=None)
  if best is None:return"(%g,%g)"%pt
  (bx,by,bw,bh),bn=best[3],best[4];ins=[t for x,y,t in texts if bx<=x<=bx+bw and by<=y<=by+bh]
  return"%s%s (%g,%g)"%(bn,(' "%s"'%ins[0][:30])if ins else"",pt[0],pt[1])
 fx={}
 for e in els:
  if e["index"]in ind or e["tag"]not in("path","line","polyline")or e["index"]in ap or(e["tag"]=="path"and _is_pbox(e,cr,els)):continue
  pts=line_points(e,ms[e["index"]])
  if len(pts)<2:continue
  mks=effective_markers(e,cr,els);hds=["at the %s end (%s)"%("from"if m=="marker-start"else"to",m)for m in mks]
  for kd,ph in _lpm(pts,phs,path_end_tangents(e,ms[e["index"]])):
   if("marker-start"if kd=="polygon-start"else"marker-end")not in mks:hds.append("at the %s end (polygon%s)"%("from"if kd=="polygon-start"else"to",(" "+ph["id"])if ph["id"]else""))
  fx[e["index"]]="from %s to %s; arrowhead %s"%(owner(pts[0]),owner(pts[-1])," and ".join(hds)if hds else"none")
 return fx

# --- Expat byte-offset indexing & deterministic addressing ---
def _norm_svg(raw):
 enc="utf-8"
 if raw.startswith(b"\xef\xbb\xbf"):raw=raw[3:]
 elif raw.startswith((b"\xff\xfe",b"\xfe\xff")):enc,raw=("utf-16-le"if raw[0]==255 else"utf-16-be"),raw[2:]
 else:m=_ERE.search(raw[:256].decode("latin-1",errors="ignore"));enc=m.group(1).strip()if m else enc
 txt=""
 for cd in(enc,"utf-8","gb18030","cp1252","latin-1"):
  try:txt=raw.decode(cd);break
  except(LookupError,UnicodeDecodeError):pass
 txt=re.sub(r'(<\?xml\b[^>]*?\bencoding\s*=\s*)(["\'])([^"\']+)(\2)',lambda m:m.group(1)+m.group(2)+"UTF-8"+m.group(4),txt,1,re.I)
 return _HENT.sub(lambda m:m.group(0)if m.group(1)in _XSTD else("&#%d;"%html.entities.name2codepoint[m.group(1)]if m.group(1)in html.entities.name2codepoint else m.group(0)),txt).encode("utf-8")

def tag_end(data,i):
 n,q=len(data),0
 while i<n:
  b=data[i]
  if q:q=0 if b==q else q
  elif b in(34,39):q=b
  elif b==62:return i+1
  i+=1
 return n

def _parse_svg(data):
 els,st,p=[],[],xml.parsers.expat.ParserCreate()
 def on_s(name,attrs):
  s,ix,par=p.CurrentByteIndex,len(els),(st[-1]["index"]if st else None)
  el={"index":ix,"tag":name.split(":",1)[-1],"raw_tag":name,"attrs":dict(attrs),"start":s,"start_end":tag_end(data,s),"end_begin":None,"end":None,"parent":par,"children":[],"chunks":[],"direct_chunks":[]}
  els.append(el);(els[par]["children"].append(ix)if par is not None else None);st.append(el)
 def on_t(ch):
  if st:st[-1]["direct_chunks"].append(ch)
  for a in st:a["chunks"].append(ch)
 def on_e(name):
  del name;el=st.pop();pos=p.CurrentByteIndex
  el["end_begin"],el["end"]=(el["start_end"],el["start_end"])if pos==el["start"]else(pos,tag_end(data,pos))
  el["text"],el["direct_text"]=re.sub(r"\s+"," ","".join(el["chunks"])).strip(),"".join(el["direct_chunks"])
 p.StartElementHandler,p.CharacterDataHandler,p.EndElementHandler=on_s,on_t,on_e;p.Parse(data,True);return els

def prepare_svg_bytes(data):
 raw=data.encode("utf-8")if isinstance(data,str)else bytes(data)
 m=_ERE.search(raw[:256].decode("latin-1",errors="ignore"))
 if raw.startswith((b"\xef\xbb\xbf",b"\xff\xfe",b"\xfe\xff"))or(m and m.group(1).strip().lower()not in("utf-8","utf8")):n=_norm_svg(raw);return n,_parse_svg(n)
 try:return raw,_parse_svg(raw)
 except xml.parsers.expat.ExpatError:n=_norm_svg(raw);return n,_parse_svg(n)

svg_elements=lambda d:prepare_svg_bytes(d)[1]
xml_text=lambda v:str(v).replace("&","&amp;").replace("<","&lt;").replace(">","&gt;")
xml_attr=lambda v:xml_text(v).replace('"',"&quot;").replace("'","&apos;")
_el_lbl=lambda e:e["attrs"].get("id")or("idx:%d"%e["index"])

def attr_range(data,el,an):
 tag,i,want,ws=data[el["start"]:el["start_end"]],1,an.encode("utf-8"),b" \t\r\n";n=len(tag)
 while i<n and tag[i]not in b" \t\r\n/>":i+=1
 while i<n:
  while i<n and tag[i]in ws:i+=1
  if i>=n or tag[i]in b"/>":return None
  ns=i
  while i<n and tag[i]not in b"= \t\r\n/>":i+=1
  fd=tag[ns:i]
  while i<n and tag[i]in ws:i+=1
  if i>=n or tag[i]!=61:continue
  i+=1
  while i<n and tag[i]in ws:i+=1
  if i>=n or tag[i]not in(34,39):return None
  vs=i+1;ve=tag.find(bytes([tag[i]]),vs)
  if ve<0:return None
  if fd==want:return(el["start"]+vs,el["start"]+ve)
  i=ve+1
 return None

def _dom_path(els,ps):
 s=str(ps or"").strip();s=s[5:].strip()if s.startswith("path:")else s
 if not s:return None
 cur,sgs=els[0],[x for x in s.split("/")if x]
 if sgs and sgs[0].split("#",1)[0].split("[",1)[0].lower()==cur["tag"].lower():sgs=sgs[1:]
 for sg in sgs:
  m=re.match(r"^([A-Za-z_*][A-Za-z0-9_:-]*)(?:#([A-Za-z0-9_.-]+))?(?:\[(\d+)\])?$",sg)
  if not m:return None
  cs=[els[ci]for ci in cur["children"]if(m.group(1)=="*"or els[ci]["tag"]==m.group(1))and(m.group(2)is None or els[ci]["attrs"].get("id")==m.group(2))]
  ix=int(m.group(3))if m.group(3)else 0
  if not(0<=ix<len(cs)):return None
  cur=cs[ix]
 return cur

def _el_gxy(els,el,ms):
 bb=_el_bbox(els,el,ms,include_all=True)
 if bb is not None:return(bb[0]+.5*bb[2],bb[1]+.5*bb[3])
 xs,ys=number_list(el["attrs"].get("x")),number_list(el["attrs"].get("y"))
 if xs and ys:return _am(ms[el["index"]],(xs[0],ys[0]))
 pts=line_points(el,ms[el["index"]]);return(sum(p[0]for p in pts)/len(pts),sum(p[1]for p in pts)/len(pts))if pts else None

def _ntxt(els,el):
 if el["children"]:
  ps=([re.sub(r"\s+"," ",el.get("direct_text")or"").strip()]if(el.get("direct_text")or"").strip()else[])+[ct for ci in el["children"]for ct in(_ntxt(els,els[ci]),)if ct]
  if ps:return re.sub(r"\s+"," "," ".join(ps)).strip()
 return el["text"]

_tmatch=lambda els,el,w:el["text"]==w or _ntxt(els,el)==w
def _st_val(op):
 for k in("to","new","value"):
  if op.get(k)is not None:return str(op[k]),None
 rt=str(op.get("target")or"").strip()
 if rt and op.get("text")is not None and(rt.lower()not in("text","tspan")or str(op.get("old")or"").strip()!=""):return str(op["text"]),None
 return None,"set_text requires 'to'/'value'"

def _pxy(val,fld):
 if isinstance(val,(list,tuple))and len(val)==2:
  try:
   x,y=float(val[0]),float(val[1])
   if math.isfinite(x)and math.isfinite(y):return(x,y),None
  except(TypeError,ValueError):pass
 elif isinstance(val,str):
  ns=number_list(val)
  if len(ns)==2 and all(math.isfinite(v)for v in ns):return(ns[0],ns[1]),None
 return None,"%s must be [x,y]"%fld

def _find_target_err(els,op):
 rt,st=op.get("target"),None
 if rt is not None and str(rt).strip()!="":
  ts=str(rt).strip()
  if ts.startswith("idx:"):
   try:
    ix=int(ts[4:])
    if 0<=ix<len(els):return els[ix],None
   except ValueError:pass
   return None,"invalid index %r"%ts
  if ts.startswith("path:"):el=_dom_path(els,ts);return(el,None)if el else(None,"no match for %r"%ts)
  if ts.startswith("text:"):st=ts[5:].strip()
  else:
   hits=[e for e in els if e["attrs"].get("id")==ts]
   if hits:return hits[0],None
   if ts.lower()in("text","tspan"):st=str(op["old"])if str(op.get("old")or"").strip()!=""else(str(op["text"])if str(op.get("text")or"").strip()!=""else None)
   if st is None:
    w=re.sub(r"\s+"," ",ts).strip()
    if w:
     th=[e for e in els if e["text"]==w and not e["children"]and e["tag"]in _TXT]
     if not th:ta=[e for e in els if e["tag"]in _TXT and _tmatch(els,e,w)];th=[e for e in ta if not any(_tmatch(els,els[c],w)for c in e["children"])]or ta
     if len(th)==1:return th[0],None
     if len(th)>1:
      if any(op.get(k)is not None for k in("nth","occurrence","near","near_id","group_id","in_group")):st=ts
      else:return None,"ambiguous text %r (%d matches); use id/idx/nth/near_id/group_id"%(ts,len(th))
    if st is None:return None,"no element %r"%ts
 if st is None and str(op.get("text")or"").strip()!="":st=str(op["text"])
 if st is not None and str(st).strip()!="":
  w=re.sub(r"\s+"," ",str(st)).strip();hits=[e for e in els if e["tag"]in _TXT and _tmatch(els,e,w)]
  cs=[e for e in hits if not any(_tmatch(els,els[c],w)for c in e["children"])]or hits
  gid=op.get("group_id")or op.get("in_group")
  if gid:
   g=next((e for e in els if e["attrs"].get("id")==str(gid)),None)
   if g is None:return None,"group_id %r not found"%gid
   cs=[e for e in cs if e["index"]in _desc(els,g["index"])]
  if not cs:return None,"no element with text %r"%w
  nr=op.get("nth")if op.get("nth")is not None else op.get("occurrence")
  if nr is not None:
   try:nth=int(nr)
   except(TypeError,ValueError):return None,"nth must be int"
   return(cs[nth-1],None)if 1<=nth<=len(cs)else(None,"nth=%d out of 1..%d"%(nth,len(cs)))
  if len(cs)>1 and(str(op.get("near_id")or"").strip()!=""or op.get("near")is not None):
   ms=element_transforms(els)
   if str(op.get("near_id")or"").strip()!="":
    ref=next((e for e in els if e["attrs"].get("id")==str(op["near_id"]).strip()),None)
    if ref is None:return None,"near_id %r not found"%op["near_id"]
    pt=_el_gxy(els,ref,ms)
    if pt is None:return None,"near_id %r has no coords"%op["near_id"]
   else:
    pt,err=_pxy(op["near"],"near")
    if err:return None,err
   sc=sorted(((_dist(xy,pt),e)for e in cs for xy in(_el_gxy(els,e,ms),)if xy),key=lambda x:x[0])
   if sc:return sc[0][1],None
  if len(cs)>1 and len({e["parent"]for e in cs})>1:return None,"ambiguous text %r (%d matches); use nth/near_id/group_id"%(w,len(cs))
  cs.sort(key=lambda e:(len(e["children"]),-e["index"]));return cs[0],None
 return None,"needs target or text"

find_target=lambda els,op:_find_target_err(els,op)[0]
_rent=lambda oid,t:(lambda m:"%s: raw XML entity %r; use literal %r"%(oid,m.group(0),html.unescape(m.group(0)))if m else None)(_RENT.search(t))
_cattr=lambda nm,v:("event attr %r forbidden"%nm)if str(nm or"").strip().lower().startswith("on")else(("javascript: URL forbidden")if re.search(r"javascript\s*:",str(v or""),re.I)else None)

# --- Subscript-safe & multi-<tspan> set_text builder ---
def _set_text_inner(wd,els,tg,tt):
 ttn=tt.replace("\r\n","\n").replace("\r","\n");chs=[els[ci]for ci in tg["children"]];tsp=[c for c in chs if c["tag"]in("tspan","flowSpan")]
 if not chs:
  if"\n"not in ttn:return tg,xml_text(ttn)
  ox=tg["attrs"].get("x")or(els[tg["parent"]]["attrs"].get("x")if tg["parent"]is not None else None);xa=(' x="%s"'%xml_attr(str(ox)))if ox not in(None,"")else' x="0"'
  return tg,"".join('<tspan%s dy="%s">%s</tspan>'%(xa,"0"if i==0 else"1.2em",xml_text(ln))for i,ln in enumerate(ttn.split("\n")))
 if len(chs)==1 and len(tsp)==1 and not tsp[0]["children"]and not(tg.get("direct_text")or"").strip():return _set_text_inner(wd,els,tsp[0],ttn)
 if len(tsp)==len(chs)and all(not c["children"]for c in tsp):
  if"\n"in ttn:
   lns=ttn.split("\n")
   if len(lns)==len(tsp)and not(tg.get("direct_text")or"").strip():
    ps,pos=[],tg["start_end"]
    for ts,ln in zip(tsp,lns):ps.extend((wd[pos:ts["start_end"]].decode("utf-8",errors="replace"),xml_text(ln),wd[ts["end_begin"]:ts["end"]].decode("utf-8",errors="replace")));pos=ts["end"]
    return tg,"".join(ps)+wd[pos:tg["end_begin"]].decode("utf-8",errors="replace")
  if"\n"not in ttn and any((c["attrs"].get("baseline-shift")or"").strip().lower()in("sub","super")or"baseline-shift"in(c["attrs"].get("style")or"").lower()or(c["attrs"].get("dy")not in(None,"","0","0px","0em")and len(tsp)<=3 and(tg.get("direct_text")or"").strip())for c in tsp):
   sgs,pos=[],tg["start_end"]
   for ts in tsp:
    if ts["start"]>pos:sgs.append((0,"",html.unescape(wd[pos:ts["start"]].decode("utf-8",errors="replace")),""))
    sgs.append((1,wd[ts["start"]:ts["start_end"]].decode("utf-8",errors="replace"),ts["text"],wd[ts["end_begin"]:ts["end"]].decode("utf-8",errors="replace")));pos=ts["end"]
   if pos<tg["end_begin"]:sgs.append((0,"",html.unescape(wd[pos:tg["end_begin"]].decode("utf-8",errors="replace")),""))
   tks,sp,ms_=[(i,s[2])for i,s in enumerate(sgs)if s[0]and s[2]],0,[];ok=bool(tks)
   for i,tk in tks:
    fd=ttn.find(tk,sp)
    if fd<0:ok=False;break
    ms_.append((i,fd,fd+len(tk)));sp=fd+len(tk)
   if ok:
    ox,ci=[],0
    for i,m0,m1 in ms_:ox.append((xml_text(ttn[ci:m0])if m0>ci else"")+sgs[i][1]+xml_text(sgs[i][2])+sgs[i][3]);ci=m1
    return tg,"".join(ox)+(xml_text(ttn[ci:])if ci<len(ttn)else"")
  fa=tsp[0]["attrs"];ta="".join(' %s="%s"'%(k,xml_attr(fa[k]))for k in("style","class","fill","font-size","font-family","font-weight","text-anchor")if fa.get(k)not in(None,"")and k not in tg["attrs"])
  if"\n"in ttn:
   ox=tg["attrs"].get("x")or next((c["attrs"].get("x")for c in tsp if c["attrs"].get("x")not in(None,"")),None)or(els[tg["parent"]]["attrs"].get("x")if tg["parent"]is not None else None)
   xa=(' x="%s"'%xml_attr(str(ox)))if ox not in(None,"")else' x="0"';oy=fa.get("y")if tg["attrs"].get("y")in(None,"")else None;lns=ttn.split("\n");dy0="0"if oy not in(None,"")else("%gem"%round(-.5*(len(lns)-1),2))
   return tg,"".join('<tspan%s%s dy="%s"%s>%s</tspan>'%(xa,(' y="%s"'%xml_attr(str(oy)))if(i==0 and oy not in(None,""))else"",dy0 if i==0 else"1.2em",ta,xml_text(ln))for i,ln in enumerate(lns))
  if ta or any(tg["attrs"].get(k)in(None,"")and fa.get(k)not in(None,"")for k in("x","y")):
   xy="".join(' %s="%s"'%(k,xml_attr(fa[k]))for k in("x","y")if fa.get(k)not in(None,"")and tg["attrs"].get(k)in(None,""))
   return tg,"<tspan%s%s>%s</tspan>"%(xy,ta,xml_text(ttn))
  return tg,xml_text(ttn)
 return None,None

# --- Element builder, markers, ports, rewire & move helpers ---
def build_elem_fragment(op):
 tg=str(op.get("tag")or"").strip();tl=tg.lower()
 if not tg or tl=="polygon"or tl in _BAD or(tg not in _ADD and tl not in _ADD):raise ValueError("add_elem forbids <%s>"%tg)
 ats=dict(op.get("attrs")or{})
 if op.get("new_id"):ats["id"]=str(op["new_id"])
 ap=[]
 for k,v in ats.items():
  ks,vs=str(k).strip(),(""if v is None else str(v))
  if not re.match(r"^[A-Za-z_][A-Za-z0-9_.:-]*$",ks):raise ValueError("invalid attr %r"%k)
  er=_cattr(ks,vs)
  if er:raise ValueError(er)
  if ks=="id"and not _NCN.match(vs):raise ValueError("invalid id %r"%vs)
  ap.append(' %s="%s"'%(ks,xml_attr(vs)))
 ts=""if op.get("text")is None else str(op["text"]);ee=_rent("add_elem",ts)if ts else None
 if ee:raise ValueError(ee)
 cx="".join(build_elem_fragment(ch)for ch in(op.get("children")or()))
 return"<%s%s/>"%(tg,"".join(ap))if not(ts or cx)else"<%s%s>%s%s</%s>"%(tg,"".join(ap),xml_text(ts),cx,tg)

def _val_frag(oid,frag,rem,bat):
 try:els=_parse_svg(('<g xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">%s</g>'%frag).encode("utf-8"))
 except Exception as e:return None,"%s: invalid XML (%s)"%(oid,str(e)[:80])
 nids=set()
 for e in els[1:]:
  if e["tag"].lower()=="polygon"or e["tag"].lower()in _BAD:return None,"%s: forbids <%s>"%(oid,e["tag"])
  for ak,av in e["attrs"].items():
   er=_cattr(ak,av)
   if er:return None,"%s: %s"%(oid,er)
  eid=e["attrs"].get("id")
  if eid:
   if not _NCN.match(eid)or eid in rem or eid in bat or eid in nids:return None,"%s: bad/dup id %r"%(oid,eid)
   nids.add(eid)
 return nids,None

_mk_id=lambda v:(lambda m:m.group(1)if m else None)(re.search(r"url\(\s*['\"]?#([^'\")\s]+)['\"]?\s*\)",str(v or""),re.I))
def _mk_orient(mel):
 if mel is None:return"auto",None
 r=(mel["attrs"].get("orient")or"").strip().lower()
 if r in("auto","auto-start-reverse"):return r,None
 try:return"angle",_hue(r)if r else 0.
 except ValueError:return"angle",0.

def _mk_dir(mel,els):
 if mel is None:return None
 st=[(c,_IDM)for c in reversed(mel["children"])]
 while st:
  ci,pm=st.pop();ch=els[ci];cm=_mmul(pm,parse_transform(ch["attrs"].get("transform")));t=ch["tag"]
  if t=="g":st.extend((g,cm)for g in reversed(ch["children"]));continue
  pts,ov=(line_points(ch),False)if t=="polygon"else((line_points(ch),True)if t=="polyline"else((_clin(ch),False)if t=="path"else(None,False)))
  if t=="path"and not pts:pts,ov=line_points(ch),True
  if not pts:continue
  tp=[_am(cm,p)for p in pts]
  if len(tp)>=2 and _dist(tp[0],tp[-1])<1e-6:tp,ov=tp[:-1],False
  if ov and len(tp)==3:
   d1,d2=_dist(tp[1],tp[0]),_dist(tp[1],tp[2])
   if max(d1,d2)>1e-6 and abs(d1-d2)<=.25*max(d1,d2):
    u=_uv(tp[1][0]-.5*(tp[0][0]+tp[2][0]),tp[1][1]-.5*(tp[0][1]+tp[2][1]))
    if u:return u
   continue
  if len(tp)in(3,4):
   xs,ys=[p[0]for p in tp],[p[1]for p in tp];sp=max(max(xs)-min(xs),max(ys)-min(ys))
   if sp<=1e-9:continue
   sc=(10./sp)if sp<2. else 1.;tip,bm,_=_detect_tip([(p[0]*sc,p[1]*sc)for p in tp])
   if tip and bm and _uv(tip[0]-bm[0],tip[1]-bm[1]):return _uv(tip[0]-bm[0],tip[1]-bm[1])
   if len(tp)==3:
    for ti,b1,b2 in((0,1,2),(1,0,2),(2,0,1)):
     if abs(tp[b1][0]-tp[b2][0])<=1e-3*sp and abs(tp[ti][0]-tp[b1][0])>1e-3*sp:
      u=_uv(tp[ti][0]-.5*(tp[b1][0]+tp[b2][0]),tp[ti][1]-.5*(tp[b1][1]+tp[b2][1]))
      if u:return u
 return None

_mk_back=lambda mel,els:(lambda d:bool(d and d[0]<-.25))(_mk_dir(mel,els))
def _alloc_id(base,rem,bat):
 st=base if _NCN.match(base)else"marker-rev";cd,n=st,2
 while cd in rem or cd in bat:cd,n="%s%d"%(st,n),n+1
 bat.add(cd);return cd

def _clone_mk(wd,els,mel,cid,nos,rem,bat):
 bs=mel["start"];mb=wd[bs:mel["end"]];lps=[];cr=(mel["start_end"]-bs)-(2 if wd[mel["start_end"]-2:mel["start_end"]]==b"/>"else 1)
 for an,av in(("id",cid),("orient",nos)):sp=attr_range(wd,mel,an);lps.append((sp[0]-bs,sp[1]-bs,xml_attr(av).encode("utf-8"))if sp else(cr,cr,(' %s="%s"'%(an,xml_attr(av))).encode("utf-8")))
 for di in sorted(_desc(els,mel["index"])):
  if di!=mel["index"]and els[di]["attrs"].get("id"):
   sp=attr_range(wd,els[di],"id")
   if sp:lps.append((sp[0]-bs,sp[1]-bs,xml_attr(_alloc_id(els[di]["attrs"]["id"]+"-rev",rem,bat)).encode("utf-8")))
 lps.sort();out,pos=bytearray(),0
 for b,e,r in lps:out+=mb[pos:b]+r;pos=e
 return bytes(out+mb[pos:])

_encloses=lambda bb,p0,p1,tol=2.:bool(p0 and p1 and bb[2]>7. and bb[3]>7. and bb[0]-tol<=p0[0]<=bb[0]+bb[2]+tol and bb[1]-tol<=p0[1]<=bb[1]+bb[3]+tol and bb[0]-tol<=p1[0]<=bb[0]+bb[2]+tol and bb[1]-tol<=p1[1]<=bb[1]+bb[3]+tol and bb[0]+1.<=.5*(p0[0]+p1[0])<=bb[0]+bb[2]-1. and bb[1]+1.<=.5*(p0[1]+p1[1])<=bb[1]+bb[3]-1.)
def _htb(hi,fb=None):
 if hi["tip"]and hi["base_mid"]:return hi["tip"],hi["base_mid"],(hi.get("notch")or hi["base_mid"])
 pts,(cx,cy)=hi["pts"],hi["center"];ti=max(range(len(pts)),key=lambda i:(pts[i][0]-cx)*fb[0]+(pts[i][1]-cy)*fb[1])if fb else 0
 ot=[pts[i]for i in range(len(pts))if i!=ti];bm=(sum(p[0]for p in ot)/len(ot),sum(p[1]for p in ot)/len(ot));return pts[ti],bm,bm

def _xfhead(hel,hi,ttip,tdir,hm,fb=None):
 inv=_minv(hm)
 if inv is None:return None,None,"singular transform"
 ot,ob,_=_htb(hi,fb);od,nd=_uv(ot[0]-ob[0],ot[1]-ob[1]),_uv(tdir[0],tdir[1])
 if not od or not nd:return None,None,"degenerate direction"
 cs,sn=od[0]*nd[0]+od[1]*nd[1],od[0]*nd[1]-od[1]*nd[0]
 nl=[_am(inv,(ttip[0]+cs*(x-ot[0])-sn*(y-ot[1]),ttip[1]+sn*(x-ot[0])+cs*(y-ot[1])))for x,y in hi["pts"]]
 return("points"," ".join(_fpt(p)for p in nl),None)if hel["tag"]=="polygon"else("d"," ".join(["M"+_fpt(nl[0])]+["L"+_fpt(p)for p in nl[1:]]+["Z"]),None)

def _rport(bb,ps,oth=None):
 bx,by,bw,bh=bb
 if ps is None or str(ps).strip()=="":
  if oth is not None:sd,pt=min((("left",(bx,by+.5*bh)),("right",(bx+bw,by+.5*bh)),("top",(bx+.5*bw,by)),("bottom",(bx+.5*bw,by+bh))),key=lambda it:_dist(it[1],oth));return pt,sd,None
  return(bx+.5*bw,by+.5*bh),"center",None
 s,fr=str(ps).strip().lower(),.5
 if":"in s:
  bs,fs=s.split(":",1);bs=bs.strip()
  try:fr=float(fs.strip())
  except ValueError:return None,None,"invalid port fraction %r"%ps
  if not(math.isfinite(fr)and 0.<=fr<=1.):return None,None,"port fraction out of 0..1"
 else:bs=s
 bs={"n":"top","s":"bottom","e":"right","w":"left","in":"left","inlet":"left","out":"right","outlet":"right"}.get(bs,bs)
 pt={"left":(bx,by+bh*fr),"right":(bx+bw,by+bh*fr),"top":(bx+bw*fr,by),"bottom":(bx+bw*fr,by+bh),"center":(bx+.5*bw,by+.5*bh)}.get(bs)
 return(pt,bs,None)if pt is not None else(None,None,"unknown port %r"%ps)

def _shift_ends(segs,np0,np1,ortho=False,ac=True):
 di=[i for i,s in enumerate(segs)if s[0]in("L","C","Q","A")]
 if not di:return False
 ch,sq=False,(len(di)==1 and segs[di[0]][0]=="Q"and np0 is not None and np1 is not None)
 dx0,dy0=((np0[0]-segs[di[0]][1][0]),(np0[1]-segs[di[0]][1][1]))if np0 is not None else(0.,0.)
 if np0 is not None:
  fi=di[0];s0=segs[fi];ok=False
  if s0[0]=="L":
   if ortho and len(di)>=2 and segs[di[1]][0]=="L":sh,sv=abs(s0[1][1]-s0[2][1])<=1.5,abs(s0[1][0]-s0[2][0])<=1.5;s0[2]=segs[di[1]][1]=(s0[2][0],np0[1])if(sh and not sv)else((np0[0],s0[2][1])if(sv and not sh)else s0[2])
   s0[1],ok=np0,True
  elif ac:
   if s0[0]=="C":s0[1],s0[2],ok=np0,(s0[2][0]+dx0,s0[2][1]+dy0),True
   elif s0[0]=="Q":s0[1],ok=np0,True;(s0.__setitem__(2,(s0[2][0]+dx0,s0[2][1]+dy0))if(not sq)and(ortho or len(di)>=2)else None)
   elif s0[0]=="A":s0[1],ok=np0,True
  if ok:ch=True;(segs[fi-1].__setitem__(1,np0)if fi>0 and segs[fi-1][0]=="M"else None)
 if np1 is not None:
  sn=segs[di[-1]]
  if sn[0]=="L":
   if ortho and len(di)>=2 and segs[di[-2]][0]=="L":eh,ev=abs(sn[1][1]-sn[2][1])<=1.5,abs(sn[1][0]-sn[2][0])<=1.5;sn[1]=segs[di[-2]][2]=(sn[1][0],np1[1])if(eh and not ev)else((np1[0],sn[1][1])if(ev and not eh)else sn[1])
   sn[2],ch=np1,True
  elif ac:
   dx1,dy1=np1[0]-sn[-1][0],np1[1]-sn[-1][1]
   if sn[0]=="C":sn[3],sn[4],ch=(sn[3][0]+dx1,sn[3][1]+dy1),np1,True
   elif sn[0]=="Q":(sn.__setitem__(2,(sn[2][0]+(.5*(dx0+dx1)if sq else dx1),sn[2][1]+(.5*(dy0+dy1)if sq else dy1)))if sq or ortho or len(di)>=2 else None);sn[3],ch=np1,True
   elif sn[0]=="A":sn[7],ch=np1,True
 return ch

def _rw_local(tg,nf,nt,mf,mt,km):
 t=tg["tag"]
 if t=="line":
  p0,p1=(nf if mf else(_fn(tg["attrs"].get("x1")),_fn(tg["attrs"].get("y1")))),(nt if mt else(_fn(tg["attrs"].get("x2")),_fn(tg["attrs"].get("y2"))));up={}
  if mf:up["x1"],up["y1"]=_fnum(p0[0]),_fnum(p0[1])
  if mt:up["x2"],up["y2"]=_fnum(p1[0]),_fnum(p1[1])
  return up,(p0,_uv(p0[0]-p1[0],p0[1]-p1[1]),p1,_uv(p1[0]-p0[0],p1[1]-p0[1])),None
 if t=="polyline":
  og=line_points(tg)
  if len(og)<2:return None,None,"polyline <2 pts"
  p0,p1=(nf if mf else og[0]),(nt if mt else og[-1]);pts=[p0,p1]if(not km or len(og)==2)else list(og)
  if km and len(og)>2:
   if mf:sh,sv=abs(og[0][1]-og[1][1])<=1.5,abs(og[0][0]-og[1][0])<=1.5;pts[1],pts[0]=((pts[1][0],p0[1])if(sh and not sv)else((p0[0],pts[1][1])if(sv and not sh)else pts[1])),p0
   if mt:eh,ev=abs(og[-1][1]-og[-2][1])<=1.5,abs(og[-1][0]-og[-2][0])<=1.5;pts[-2],pts[-1]=((pts[-2][0],p1[1])if(eh and not ev)else((p1[0],pts[-2][1])if(ev and not eh)else pts[-2])),p1
  return{"points":" ".join(_fpt(p)for p in pts)},(pts[0],_out_u(pts,False),pts[-1],_out_u(pts,True)),None
 if t=="path":
  subs=_split_sub(normalize_path_segments(tg["attrs"].get("d","")))
  if len(subs)!=1 or any(s[0]=="Z"for s in subs[0]):return None,None,"rewire requires single open <path>"
  segs=[list(s)for s in subs[0]];dr=[s for s in segs if s[0]in("L","C","Q","A")]
  if not dr:return None,None,"path has no drawable segments"
  nd=_ser_segs([("M",nf if mf else dr[0][1]),("L",nf if mf else dr[0][1],nt if mt else dr[-1][-1])])if not km else(_shift_ends(segs,nf if mf else None,nt if mt else None,True,True)and _ser_segs([tuple(s)for s in segs]))
  return{"d":nd},path_end_tangents({"tag":"path","attrs":{"d":nd}}),None
 return None,None,"cannot rewire <%s>"%t

_is_str=lambda tg,ae:True if tg["tag"]in("line","polyline")else bool(tg["tag"]=="path"and(lambda sg:sg and(sg[-1]if ae else sg[0])[0]=="L")([s for s in normalize_path_segments(tg["attrs"].get("d",""))if s[0]in("L","C","Q","A")]))
def _rep_ends(tg,np0,np1,ac=False):
 t=tg["tag"]
 if t=="line":
  o={}
  if np0 is not None:o["x1"],o["y1"]=_fnum(np0[0]),_fnum(np0[1])
  if np1 is not None:o["x2"],o["y2"]=_fnum(np1[0]),_fnum(np1[1])
  return o
 if t=="polyline":pts=list(line_points(tg));return{}if len(pts)<2 else{"points":" ".join(_fpt(p)for p in([(np0 if np0 is not None else pts[0])]+pts[1:-1]+[(np1 if np1 is not None else pts[-1])]))}
 if t=="path":segs=[list(s)for s in normalize_path_segments(tg["attrs"].get("d",""))];return{"d":_ser_segs([tuple(s)for s in segs])}if _shift_ends(segs,np0,np1,False,ac)else{}
 return{}

def _cmove(cur,dx,dy):
 if not cur:return"translate(%s %s)"%(_fnum(dx),_fnum(dy))
 m=re.match(r"^\s*translate\(\s*([^)]+)\)\s*(.*)$",cur.strip())
 if m and number_list(m.group(1)):ns=number_list(m.group(1));rs=m.group(2).strip();return("translate(%s %s)"%(_fnum(ns[0]+dx),_fnum((ns[1]if len(ns)>1 else 0.)+dy)))+((" "+rs)if rs else"")
 return("translate(%s %s) "%(_fnum(dx),_fnum(dy)))+cur.strip()

# --- Wave-based byte-preserving CAS engine ---
def _upd_kept(kept,ps):
 if not ps:return kept
 out=[]
 for cs,ce,os_ in kept:
  cc,co=cs,os_
  for b,e,_ in ps:
   if e<=cc:continue
   if b>=ce:break
   if b>cc:out.append((cc,b,co))
   if e>=ce:cc=ce;break
   co+=(e-cc);cc=e
  if cc<ce:out.append((cc,ce,co))
 return[(cs+sum(len(r)-(e-b)for b,e,r in ps if e<=cs),ce+sum(len(r)-(e-b)for b,e,r in ps if e<=cs),os_)for cs,ce,os_ in out]

def _apply_wave(wd,ops_wave):
 try:els=_parse_svg(wd)
 except Exception as e:return wd,[],["SVG parse error (%s)"%str(e)[:120]],[]
 if not els:return wd,[],["SVG has no elements"],[]
 cr,ind,ms=parse_svg_css(els),_in_defs(els),element_transforms(els);phs=_poly_heads(els,ms,ind,cr);pby={p["index"]:p for p in phs};ap=set(pby)
 oic,del_ix={},set()
 for e in els:
  if e["attrs"].get("id"):oic[e["attrs"]["id"]]=oic.get(e["attrs"]["id"],0)+1
 for op in ops_wave:
  if str(op.get("do")or op.get("op")or"").lower()=="delete":
   dt,de=_find_target_err(els,op)
   if dt is not None and de is None and dt["parent"]is not None:del_ix.update(_desc(els,dt["index"]))
 dic={}
 for di in del_ix:
  if els[di]["attrs"].get("id"):dic[els[di]["attrs"]["id"]]=dic.get(els[di]["attrs"]["id"],0)+1
 rem_ids,bat_ids,ref_defs={k for k,c in oic.items()if c-dic.get(k,0)>0},set(),set()
 for e in els:
  if e["index"]in del_ix:continue
  for ak,av in e["attrs"].items():
   s=str(av or"")
   if ak in("href","xlink:href")and s.startswith("#"):ref_defs.add(s[1:])
   ref_defs.update(m.group(1)for m in re.finditer(r"url\(\s*['\"]?#([^'\")\s]+)['\"]?\s*\)",s,re.I))
 patches,chgs,probs,chg_els=[],[],[],[];mkt,ptch,prev_s,cl_mk,rwc,sed,sc_i,tat={},{},set(),{},[],{},{},set()
 def est(el):
  ix=el["index"]
  if ix not in sed:sed[ix]={"el":el,"bp":parse_style(el["attrs"].get("style")),"up":[],"er":None,"ec":0}
  return sed[ix]
 def qxml(el,an,av,oid,lbl):
  k=(el["index"],an)
  if k in tat:probs.append("%s: duplicate attr %r on %r"%(oid,an,lbl));return False
  tat.add(k);sp=attr_range(wd,el,an)
  if sp:patches.append((sp[0],sp[1],xml_attr(av).encode("utf-8")))
  else:cl=el["start_end"]-(2 if wd[el["start_end"]-2:el["start_end"]]==b"/>"else 1);patches.append((cl,cl,(' %s="%s"'%(an,xml_attr(av))).encode("utf-8")))
  return True
 def qcss(el,an,av,oid,lbl,im,cm,ohm,fs=False,fi=False):
  nl=an.lower();icp=nl in CSS_PRESENTATION_PROPS;ci=bool(cm.get(nl)and cm[nl][1])if icp else False
  if icp and(fs or nl in im or nl in cm or(nl in _MPR and ohm)or el["index"]in sed):
   cv,ui=_sp_imp(av);cv=cv+"px"if(nl=="font-size"and re.match(r"^\d+(?:\.\d+)?$",cv))else cv
   ni=(ci or fi)and not ui and cv!="";st=est(el);st["up"].append((nl,(cv+" !important")if(ni or ui)else cv));st["er"]=None
   sp=attr_range(wd,el,an)
   if sp:
    k=(el["index"],an)
    if k in tat:probs.append("%s: duplicate attr %r on %r"%(oid,an,lbl));return False,False
    tat.add(k);patches.append((sp[0],sp[1],xml_attr(cv).encode("utf-8")))
   return True,ni or ui
  return qxml(el,an,_sp_imp(av)[0]if icp else av,oid,lbl),False
 fmk=lambda mid:next((e for e in els if e["tag"]=="marker"and e["attrs"].get("id")==mid),None)if mid else None
 def eclone(mid,nos):
  ky=(mid,nos)
  if ky in cl_mk:return cl_mk[ky]
  mel=fmk(mid)
  if mel is None:return None
  cid=_alloc_id(mid+"-rev",rem_ids,bat_ids);patches.append((mel["end"],mel["end"],b"\n"+_clone_mk(wd,els,mel,cid,nos,rem_ids,bat_ids)));cl_mk[ky]=cid;return cid
 rmk=lambda ix,oid,fm=False,ir=False:mkt.setdefault(ix,[]).append((oid,bool(fm),bool(ir)))
 def rchg(eo,eid,chg,bef,aft,why,**kw):
  bb=_el_bbox(els,eo,ms,ap,cr,True)if eo is not None else None
  chgs.append(dict(element=eid,change=chg,before=bef,after=aft,reason=why,before_bbox=bb,after_bbox=bb,**kw));chg_els.append((len(chgs)-1,eo))

 for op in ops_wave:
  oid,do,why=op.get("id")or"svgop",str(op.get("do")or op.get("op")or"").lower(),op.get("why");err=lambda m:probs.append("%s: %s"%(oid,m))
  if do=="replace_map":
   rm=op.get("map")if op.get("map")is not None else(op.get("mapping")if op.get("mapping")is not None else op.get("replacements"))
   pairs=[(str(k),str(v))for k,v in rm.items()if str(k)]if isinstance(rm,dict)else([(str(it[0]),str(it[1]))if isinstance(it,(list,tuple))and len(it)==2 else(str(it.get("from")or it.get("old")),str(it.get("to")if it.get("to")is not None else(it.get("new")or"")))for it in rm if isinstance(it,(list,tuple,dict))]if isinstance(rm,list)else[])
   if not pairs:err("replace_map needs non-empty 'map'");continue
   if any(ee for _,nv in pairs for ee in(_rent(oid,nv),)if ee):probs.append(next(ee for _,nv in pairs for ee in(_rent(oid,nv),)if ee));continue
   pairs.sort(key=lambda kv:-len(kv[0]));csf,whl,gid=bool(op.get("case_sensitive",True)),bool(op.get("whole_text",False)),op.get("group_id")or op.get("in_group");sc_s=None
   if gid:
    g=next((e for e in els if e["attrs"].get("id")==str(gid)),None)
    if g is None:err("group_id %r not found"%gid);continue
    sc_s=_desc(els,g["index"])
   def _rmap(s):
    c=s
    for ok_,nv_ in pairs:
     if whl:
      if(c.strip()==ok_)if csf else(c.strip().lower()==ok_.lower()):return nv_
     else:c=c.replace(ok_,nv_)if csf else re.sub(re.escape(ok_),lambda _m,_r=nv_:_r,c,flags=re.I)
    return c
   cov,hts=set(),0
   for e in els:
    if e["index"]in ind or e["tag"]not in("text","tspan","flowSpan","flowPara")or e["children"]or(sc_s is not None and e["index"]not in sc_s):continue
    ri=html.unescape(wd[e["start_end"]:e["end_begin"]].decode("utf-8",errors="replace"))if e["end_begin"]>e["start_end"]else"";ni=_rmap(ri)
    if ni!=ri:patches.append((e["start_end"],e["end_begin"],xml_text(ni).encode("utf-8")));rchg(e,_el_lbl(e),"replace_map",ri.strip(),ni.strip(),why);hts+=1;(cov.add(e["parent"])if e["parent"]is not None else None)
   for e in els:
    if e["index"]in ind or e["tag"]!="text"or not e["children"]or e["index"]in cov or(sc_s is not None and e["index"]not in sc_s):continue
    cf=_ntxt(els,e);nf=_rmap(cf)
    if nf!=cf:
     tgt,inn=_set_text_inner(wd,els,e,nf)
     if tgt is not None:patches.append((tgt["start_end"],tgt["end_begin"],inn.encode("utf-8")));rchg(tgt,_el_lbl(tgt),"replace_map",cf,nf,why);hts+=1
   if hts==0 and op.get("strict"):err("replace_map matched 0 elements")
   continue

  is_i=do in("insert","insert_before","add_elem");tg,te=(els[0],None)if do=="resize_canvas"else((None,None)if is_i else _find_target_err(els,op));lbl=op.get("target")or op.get("text")or"root"
  if not is_i and tg is None:err(te or"no element %r"%lbl);continue
  old=op.get("old")

  if do=="set_text":
   if tg["tag"]not in _TXT:err("set_text invalid tag <%s>"%tg["tag"]);continue
   ct=_ntxt(els,tg)if tg["children"]else tg["text"]
   if old is not None and re.sub(r"\s+"," ",str(old)).strip()not in(tg["text"],ct):err("text %r != old %r"%(ct,old));continue
   tt,terr=_st_val(op)
   if terr:err(terr);continue
   ee=_rent(oid,tt)
   if ee:probs.append(ee);continue
   tgt,inn=_set_text_inner(wd,els,tg,tt)
   if tgt is None:err("%r unsupported nested child structure"%lbl);continue
   if tgt["end_begin"]==tgt["start_end"]and wd[tgt["start_end"]-2:tgt["start_end"]]==b"/>":patches.append((tgt["start_end"]-2,tgt["start_end"],(">"+inn+"</"+(tgt.get("raw_tag")or tgt["tag"])+">").encode("utf-8")))
   else:patches.append((tgt["start_end"],tgt["end_begin"],inn.encode("utf-8")))
   rchg(tgt,_el_lbl(tgt),"text",ct,tt,why)

  elif do in("set_attr","set_style","resize_canvas"):
   fmr=op.get("force_marker");fmn=isinstance(fmr,str)and fmr.strip().lower()=="none";fm=bool(fmr)
   val_k=op["to"]if"to"in op else(op["value"]if"value"in op else None)
   if do=="set_style":
    sets=next((op[k]for k in("styles","props","attrs","style")if isinstance(op.get(k),dict)),None)
    if sets is None:
     if isinstance(op.get("style"),str)and":"in op["style"]:sets=dict(parse_style(op["style"]))
     elif op.get("prop")or op.get("attr"):sets={op.get("prop")or op.get("attr"):(""if val_k is None else val_k)}
     elif isinstance(val_k,str)and":"in val_k:sets=dict(parse_style(val_k))
     elif fmn:sets={}
     else:err("set_style needs prop/to/value");continue
   elif isinstance(op.get("attrs"),dict):sets=dict(op["attrs"])
   elif op.get("attr")and("to"in op or"value"in op):sets={op["attr"]:val_k}
   elif fmn:sets={}
   else:err("%s needs attr and to/value"%do);continue
   im,cm=style_dict(tg["attrs"].get("style")),css_meta_for(tg,cr,els);ohm,fimp=any(m in im for m in _MPR),bool(op.get("important"))
   if fmn and not any(k.lower()in _MPR for k in sets):
    for mp in(effective_markers(tg,cr,els)or["marker-end"]):sets[mp]="none"
    if _eff_css(tg,"marker",im,cm):sets["marker"]="none"
   for nm,val in sets.items():
    if not nm:err("empty attr");continue
    ns,nl,vs=str(nm),str(nm).lower(),(""if val is None else str(val));se=_cattr(ns,vs)
    if se:err(se);continue
    if nl=="style"and do!="set_style":
     cur=tg["attrs"].get("style")
     if old is not None and len(sets)==1 and str(old)!=str(cur)and not(cur is None and str(old)==""):err("style %r != old %r"%(cur,old));continue
     st=est(tg);st["ec"]+=1
     if st["ec"]>1:err("duplicate style on %r"%lbl);continue
     st["bp"],st["up"],st["er"]=parse_style(vs),[],vs
     if effective_markers(tg,cr,els)or"marker-"in vs.lower():rmk(tg["index"],oid,fm)
     rchg(tg,_el_lbl(tg),"attribute style",cur,vs,why);continue
    icp=nl in CSS_PRESENTATION_PROPS
    ef=(_eff_mk(tg,nl,cm=cm)or tg["attrs"].get(ns))if nl in("marker-start","marker-mid","marker-end")else(_eff_css(tg,ns,im,cm)if icp else tg["attrs"].get(ns))
    if old is not None and len(sets)==1:
     oko=(any(c is not None and normalize_css_value(nl,c)==normalize_css_value(nl,old)for c in(ef,im.get(nl),cm.get(nl,(None,))[0],tg["attrs"].get(ns)))or(ef is None and str(old).strip()==""))if icp else(str(old)==str(ef)or(ef is None and str(old)==""))
     if not oko:err("%s of %r is %r != %r"%(ns,lbl,ef,old));continue
    if nl in _MPR:rmk(tg["index"],oid,fm)
    if nl in _LGM and tg["index"]in ap:ptch[tg["index"]]=oid
    okq,ui=qcss(tg,ns,vs,oid,lbl,im,cm,ohm,fs=(do=="set_style"),fi=fimp)
    if okq:rchg(tg,_el_lbl(tg),("style "if do=="set_style"else"attribute ")+ns+(" (!important)"if ui else""),ef,vs,why)

  elif do=="move":
   try:dx,dy=float(op.get("dx",0)),float(op.get("dy",0));okm=math.isfinite(dx)and math.isfinite(dy)
   except(TypeError,ValueError):okm=False
   if not okm:err("invalid dx/dy");continue
   cur=tg["attrs"].get("transform");val=_cmove(cur,dx,dy)
   if qxml(tg,"transform",val,oid,lbl):
    if tg["index"]in ap:ptch[tg["index"]]=oid
    rchg(tg,_el_lbl(tg),"moved",cur,val,why)

  elif do=="delete":
   if tg["parent"]is None:err("cannot delete root");continue
   eid=tg["attrs"].get("id")
   if tg["index"]in ind and eid and eid in ref_defs and not op.get("force"):err("cannot delete referenced <%s id=%r>"%(tg["tag"],eid));continue
   patches.append((tg["start"],tg["end"],b""));rchg(tg,_el_lbl(tg),"deleted",tg["tag"],None,why)

  elif is_i:
   try:frag=build_elem_fragment(op)if do=="add_elem"else str(op.get("svg")or"")
   except ValueError as e:err(str(e));continue
   if not frag.strip():err("%s needs svg"%do);continue
   fids,fe=_val_frag(oid,frag,rem_ids,bat_ids)
   if fe:probs.append(fe);continue
   ar=op.get("into")or op.get("parent")or op.get("before")or op.get("after")
   anc,ae=(_find_target_err(els,{"target":ar})if ar else(els[0],None))
   if anc is None and str(ar or"").strip().lower()in("svg","root"):anc,ae=els[0],None
   if anc is None:err("anchor %r not found (%s)"%(ar,ae));continue
   fb=frag.encode("utf-8")
   if do=="insert_before"or op.get("before"):patches.append((anc["start"],anc["start"],fb))
   elif op.get("after"):patches.append((anc["end"],anc["end"],fb))
   elif anc["end_begin"]==anc["start_end"]and wd[anc["start_end"]-2:anc["start_end"]]==b"/>":sc_i.setdefault(anc["index"],[]).append(fb)
   else:patches.append((anc["end_begin"],anc["end_begin"],fb))
   bat_ids.update(fids);rchg(None,sorted(fids)[0]if fids else(op.get("new_id")or ar or"root"),"inserted"if do=="insert"else do,None,frag[:120],why)

  elif do=="reverse_arrow":
   if tg["index"]in pby:
    ow=next((c for c in els if c["index"]not in ind and c["tag"]in("line","polyline","path")and c["index"]not in ap and any(ph["index"]==tg["index"]for _,ph in _lpm(line_points(c,ms[c["index"]]),[pby[tg["index"]]],path_end_tangents(c,ms[c["index"]])))),None)
    if ow is None:err("arrowhead %r unattached"%lbl);continue
    tg,lbl=ow,_el_lbl(ow)
   if tg["tag"]not in("line","polyline","path"):err("reverse_arrow requires line/polyline/path");continue
   im,cm=style_dict(tg["attrs"].get("style")),css_meta_for(tg,cr,els);ohm=any(m in im for m in _MPR)
   msv,mev=_eff_mk(tg,"marker-start",cm=cm),_eff_mk(tg,"marker-end",cm=cm);hs,he="url("in msv.lower(),"url("in mev.lower()
   lm=ms[tg["index"]];tgs=path_end_tangents(tg,lm);pms=_lpm(line_points(tg,lm),phs,tgs)
   if hs or he:
    if hs and he:err("%r has both markers"%lbl);continue
    sp_,dp_,mv=("marker-end","marker-start",mev)if he else("marker-start","marker-end",msv);mid=_mk_id(mv);mel=fmk(mid);ok,oa=_mk_orient(mel);bk=_mk_back(mel,els)if mel else False
    if(ok=="auto-start-reverse"and not bk)or(ok=="auto"and((hs and not bk)or(he and bk))):
     if qcss(tg,sp_,"none",oid,lbl,im,cm,ohm)[0]and qcss(tg,dp_,mv,oid,lbl,im,cm,ohm)[0]:rmk(tg["index"],oid,False,True);rchg(tg,_el_lbl(tg),"reverse_arrow (%s->%s)"%(sp_,dp_),mv,dp_+":"+mv,why)
    elif ok=="angle"and oa is not None:
     tu=(tgs[1]if dp_=="marker-start"else tgs[3])if tgs else None;ld=_mk_dir(mel,els)or(1.,0.)
     nd=(math.degrees(math.atan2(tu[1],tu[0]))-math.degrees(math.atan2(ld[1],ld[0])))%360. if tu else(oa+180.)%360.
     cid=eclone(mid,_fnum(nd));nmv=("url(#%s)"%cid)if cid else mv
     if qcss(tg,sp_,"none",oid,lbl,im,cm,ohm)[0]and qcss(tg,dp_,nmv,oid,lbl,im,cm,ohm)[0]:rmk(tg["index"],oid,False,True);rchg(tg,_el_lbl(tg),"reverse_arrow (clone %s)"%nmv,mv,nmv,why)
    else:
     a=tg["attrs"]
     okg=all(qxml(tg,k,a.get(s,"0"),oid,lbl)for k,s in(("x1","x2"),("y1","y2"),("x2","x1"),("y2","y1")))if tg["tag"]=="line"else(qxml(tg,"points",reverse_polyline_points(a.get("points","")),oid,lbl)if tg["tag"]=="polyline"else(lambda rd:qxml(tg,"d",rd,oid,lbl)if rd else False)(reverse_path_d(a.get("d",""))))
     if not okg:err("could not reverse %r"%lbl);continue
     rmk(tg["index"],oid,False,True);rchg(tg,_el_lbl(tg),"reverse_arrow (geometry)",sp_,"reversed",why)
   elif pms:
    kd,ph=pms[0];hel=els[ph["index"]];hm=ms[hel["index"]]
    if tgs is None or None in tgs:err("no tangents on %r"%lbl);continue
    p0,u0,p1,u1=tgs;oe=(kd=="polygon-end");ot,ob,_=_htb(ph,u1 if oe else u0);an,av,er=_xfhead(hel,ph,p0 if oe else p1,u0 if oe else u1,hm,u1 if oe else u0)
    if er:err(er);continue
    if not qxml(hel,an,av,oid,_el_lbl(hel)):continue
    ptch[hel["index"]]=oid;prev_s.add(hel["index"]);hl,inv_l=_dist(ot,ob),_minv(lm)
    if inv_l is not None and hl>.5:
     tr,vg=min(.35*hl,3.),_dist(p1 if oe else p0,ot)
     nl0=_am(inv_l,(p0[0]-u0[0]*tr,p0[1]-u0[1]*tr))if(oe and _is_str(tg,False))else(_am(inv_l,ot)if((not oe)and vg>=1.)else None)
     nl1=_am(inv_l,ot)if(oe and vg>=1.)else(_am(inv_l,(p1[0]-u1[0]*tr,p1[1]-u1[1]*tr))if((not oe)and _is_str(tg,True))else None)
     for uk,uv_ in _rep_ends(tg,nl0,nl1,True).items():qxml(tg,uk,uv_,oid,lbl)
    rchg(tg,_el_lbl(tg),"reverse_arrow (manual head %s)"%_el_lbl(hel),kd,"polygon-start"if oe else"polygon-end",why)
   else:err("%r has no detectable arrowhead"%lbl)

  elif do=="rewire":
   if tg["tag"]not in("line","polyline","path"):err("rewire requires line/polyline/path");continue
   lm=ms[tg["index"]];inv_l=_minv(lm);tgs=path_end_tangents(tg,lm)
   if inv_l is None or tgs is None:err("cannot inspect %r"%lbl);continue
   op0,ou0,op1,ou1=tgs;mf=mt=False;nfg,ntg,skb=op0,op1,set();pms=_lpm(line_points(tg,lm),phs,tgs)
   def _end(bk,pk,xk,opp):
    if op.get(xk)is not None:return _pxy(op[xk],xk)
    bv=op.get(bk)or op.get(bk.replace("_box","_target"));bx,_=_find_target_err(els,{"target":bv})
    if bx is None:return None,"%s %r not found"%(bk,bv)
    skb.update(_desc(els,bx["index"]));bb=_el_gbb(els,bx,ms,ap,cr);return(None,"no bbox for %r"%bv)if bb is None else _rport(bb,op.get(pk),opp)[0::2]
   if op.get("from_box")or op.get("from_target")or op.get("from_xy")is not None:
    mf=True;nfg,pe=_end("from_box","from_port","from_xy",op1)
    if pe:err(pe);continue
   if op.get("to_box")or op.get("to_target")or op.get("to_xy")is not None:
    mt=True;ntg,pe=_end("to_box","to_port","to_xy",nfg if mf else op0)
    if pe:err(pe);continue
   if not(mf or mt):err("rewire needs to_box/to_xy or from_box/from_xy");continue
   up,ntgs,re_=_rw_local(tg,_am(inv_l,nfg),_am(inv_l,ntg),mf,mt,bool(op.get("keep_midpoints",True)))
   if re_:err(re_);continue
   if not all(qxml(tg,uk,uv_,oid,lbl)for uk,uv_ in up.items()):continue
   af,at_=(_am(lm,ntgs[0]),_am(lm,ntgs[2]))if ntgs else(nfg,ntg)
   nu0,nu1=(_uv(*_alin(lm,ntgs[1]))if(ntgs and ntgs[1])else ou0),(_uv(*_alin(lm,ntgs[3]))if(ntgs and ntgs[3])else ou1)
   for kd,ph in pms:
    if ph["index"]in ptch:continue
    ie=(kd=="polygon-end");oep,ou,nep,nu=(op1,ou1,at_,nu1)if ie else(op0,ou0,af,nu0)
    if nu and(_dist(oep,nep)>1e-3 or(ou and ou[0]*nu[0]+ou[1]*nu[1]<.9995)):
     hel=els[ph["index"]];ot,_,_=_htb(ph,ou);an,av,he_=_xfhead(hel,ph,nep if _dist(oep,nep)>1e-3 else ot,nu,ms[hel["index"]],ou)
     if he_:err(he_);continue
     if qxml(hel,an,av,oid,_el_lbl(hel)):ptch[hel["index"]]=oid
   proof={}
   if mf:proof["target_from"],proof["actual_from"],proof["err_from_px"]=[round(nfg[0],2),round(nfg[1],2)],[round(af[0],2),round(af[1],2)],round(_dist(nfg,af),3)
   if mt:proof["target_to"],proof["actual_to"],proof["err_to_px"]=[round(ntg[0],2),round(ntg[1],2)],[round(at_[0],2),round(at_[1],2)],round(_dist(ntg,at_),3)
   rwc.append((tg["index"],oid,mf,mt,nfg,ntg,skb));rchg(tg,_el_lbl(tg),"rewire","(%s)->(%s)"%(_fpt(op0),_fpt(op1)),"(%s)->(%s)"%(_fpt(af),_fpt(at_)),why,endpoint_proof=proof)
  else:err("unknown svgop do=%r"%do)

 if probs:return wd,[],probs,[]
 for ix in sorted(sed):
  st=sed[ix];el=st["el"];ns=st["er"]if(st["er"]is not None and not st["up"])else format_style(st["bp"],st["up"]);sp=attr_range(wd,el,"style")
  patches.append((sp[0],sp[1],xml_attr(ns).encode("utf-8"))if sp else(el["start_end"]-(2 if wd[el["start_end"]-2:el["start_end"]]==b"/>"else 1),el["start_end"]-(2 if wd[el["start_end"]-2:el["start_end"]]==b"/>"else 1),(' style="%s"'%xml_attr(ns)).encode("utf-8")))
 for ix,frs in sc_i.items():el=els[ix];patches.append((el["start_end"]-2,el["start_end"],b">"+b"".join(frs)+("</%s>"%(el.get("raw_tag")or el["tag"])).encode("utf-8")))
 patches.sort(key=lambda p:(p[0],p[1]))
 for(b1,e1,_),(b2,e2,_)in zip(patches,patches[1:]):
  if b2<e1:return wd,[],["overlapping byte edits at %d and %d"%(b1,b2)],[]
 out,pos,kept=bytearray(),0,[]
 for b,e,r in patches:out+=wd[pos:b];kept.append(wd[pos:b]);out+=r;pos=e
 out+=wd[pos:];kept.append(wd[pos:]);new=bytes(out)
 if new.count(b"&amp;#")>wd.count(b"&amp;#"):return wd,[],["edit introduced &amp;#"],[]
 cur=0
 for seg in kept:
  fd=new.find(seg,cur)
  if fd<0:return wd,[],["internal: untouched byte range changed"],[]
  cur=fd+len(seg)
 try:after=_parse_svg(new)
 except Exception as e:return wd,[],["edited SVG does not parse (%s)"%str(e)[:80]],[]
 acr,aind,ams=parse_svg_css(after),_in_defs(after),element_transforms(after);aphs=_poly_heads(after,ams,aind,acr);aap={p["index"]for p in aphs}
 _ma=lambda oel:None if oel is None else(next((e for e in after if e["attrs"].get("id")==oel["attrs"]["id"]),None)if oel["attrs"].get("id")else next((e for e in after if e["tag"]==oel["tag"]and e["start"]==oel["start"]+sum(len(r)-(e_-b_)for b_,e_,r in patches if e_<=oel["start"])),None))
 for ci,oel in chg_els:
  ch=chgs[ci]
  if ch["change"]=="deleted":ch["after_bbox"]=None;continue
  ael=_ma(oel)if oel is not None else next((e for e in after if e["attrs"].get("id")==ch["element"]),None)
  if ael is not None:ch["after_bbox"]=_el_bbox(after,ael,ams,aap,acr,True)
 reins={c.get("element")for c in chgs if c.get("change")in("inserted","add_elem","insert_before")}
 for ch in chgs:
  el=next((e for e in after if e["attrs"].get("id")==ch["element"]),None)
  if ch["change"]=="text":
   exp=re.sub(r"\s+"," ",str(ch["after"])).strip()
   if el is not None:
    if not _tmatch(after,el,exp)and re.sub(r"\s+","",el["text"])!=re.sub(r"\s+","",exp):return wd,[],["internal: text of %s not found"%ch["element"]],[]
   elif not any(_tmatch(after,e,exp)or re.sub(r"\s+","",e["text"])==re.sub(r"\s+","",exp)for e in after if e["tag"]in _TXT):return wd,[],["internal: text %r not found"%exp],[]
  if ch["change"]=="deleted"and el is not None and ch["element"]not in reins:return wd,[],["internal: %s still present"%ch["element"]],[]
 if mkt or ptch or rwc:
  aboxes=[(el["index"],el["attrs"].get("id")or el["tag"],bb)for el,bb in _obstacles(after,ams,aind,aap,acr)]
  for eidx,oinfo in sorted(mkt.items()):
   orig,pat=els[eidx],_ma(els[eidx])
   if pat is None:continue
   le,amks,af=_el_lbl(orig),effective_markers(pat,acr,after),any(f for _,f,_ in oinfo)
   if(not af)and effective_markers(orig,cr,els)and not amks and not _lpm(line_points(pat,ams[pat["index"]]),aphs,path_end_tangents(pat,ams[pat["index"]])):return wd,[],["element %r lost its arrowhead (pass force_marker='none')"%le],[]
   if not af:
    tga=path_end_tangents(pat,ams[pat["index"]])
    for mp in amks:
     mid=_mk_id(_eff_mk(pat,mp,rules=acr,els=after));mel=next((e for e in after if e["tag"]=="marker"and e["attrs"].get("id")==mid),None)if mid else None
     if mel is None:continue
     ok,oa=_mk_orient(mel);bk=_mk_back(mel,after)
     if ok=="auto"and((mp=="marker-start"and not bk)or(mp=="marker-end"and bk)):return wd,[],["%r inward orient='auto' marker %r on %s; use reverse_arrow"%(le,mid,mp)],[]
     if ok=="angle"and oa is not None and tga is not None:
      uo,ld=(tga[1]if mp=="marker-start"else tga[3]),(_mk_dir(mel,after)or(1.,0.))
      if uo and(math.cos(math.radians(oa))*ld[0]-math.sin(math.radians(oa))*ld[1])*uo[0]+(math.sin(math.radians(oa))*ld[0]+math.cos(math.radians(oa))*ld[1])*uo[1]<-.25:return wd,[],["%r inward fixed marker %r on %s; use reverse_arrow"%(le,mid,mp)],[]
  for ol in(els if ptch else()):
   if ol["index"]in ind or ol["tag"]not in("path","line","polyline")or ol["index"]in ap:continue
   mt=[ph for _,ph in _lpm(line_points(ol,ms[ol["index"]]),phs,path_end_tangents(ol,ms[ol["index"]]))if ph["index"]in ptch];pl=_ma(ol)if mt else None
   if pl is None:continue
   lid,apts,lpts=_el_lbl(ol),line_points(pl,ams[pl["index"]]),line_points(pl);oph=mt[0];oid_,pid_=ptch[oph["index"]],(oph["id"]or("idx:%d"%oph["index"]))
   if not _lpm(apts,aphs,path_end_tangents(pl,ams[pl["index"]]))and not effective_markers(pl,acr,after):return wd,[],["%s: polygon %r no longer valid arrowhead on %r"%(oid_,pid_,lid)],[]
   phel=_ma(els[oph["index"]]);ph=next((p for p in aphs if phel is not None and p["index"]==phel["index"]),None)
   if ph and ph.get("tip"):
    tx,ty=ph["tip"];gp0,gp1=(apts[0],apts[-1])if len(apts)>=2 else((tx,ty),(tx,ty));d0,d1=_dist((tx,ty),gp0),_dist((tx,ty),gp1);obd=False
    for _,bn,bb in aboxes:
     if _encloses(bb,gp0,gp1):continue
     bx,by,bw,bh=bb
     if bx+3.5<=tx<=bx+bw-3.5 and by+3.5<=ty<=by+bh-3.5:return wd,[],["%s: polygon %r tip protrudes inside %r"%(oid_,pid_,bn)],[]
     od=math.hypot(max(bx-tx,0.,tx-bx-bw),max(by-ty,0.,ty-by-bh))
     if(od if od>0. else min(tx-bx,bx+bw-tx,ty-by,by+bh-ty))<=2.5:obd=True
    if len(apts)>=2 and min(d0,d1)>4.5 and not obd and not(oph["index"]in prev_s and not _is_str(pl,d1<d0)):return wd,[],["%s: polygon %r tip stops %.1f px short of %r"%(oid_,pid_,min(d0,d1),lid)],[]
  for lidx,oid_,mf,mt,nfg,ntg,sko in rwc:
   pl=_ma(els[lidx]);atgs=path_end_tangents(pl,ams[pl["index"]])if pl else None
   if atgs is None:continue
   ap0,_,ap1,_=atgs
   if(mf and _dist(ap0,nfg)>1.5)or(mt and _dist(ap1,ntg)>1.5):return wd,[],["%s: rewired endpoint missed target"%oid_],[]
   ska,segs={ae["index"]for si in sko for ae in(_ma(els[si]),)if ae},_sample_segs(pl,ams[pl["index"]])
   for bix,bn,bb in aboxes:
    bx,by,bw,bh=bb
    if bix in ska or bw<=7. or bh<=7. or _encloses(bb,ap0,ap1)or any(bx-2.5<=p[0]<=bx+bw+2.5 and by-2.5<=p[1]<=by+bh+2.5 for p in(ap0,ap1)):continue
    if any(_seg_hits_aabb(a,b,bx+3.5,by+3.5,bw-7.,bh-7.)for a,b in segs):return wd,[],["%s: rewired line crosses unrelated box/element %r"%(oid_,bn)],[]
 return new,chgs,[],patches

def _mk_pair(o1,o2):
 d1,d2=str(o1.get("do")or o1.get("op")or"").lower(),str(o2.get("do")or o2.get("op")or"").lower()
 a1,a2=str(o1.get("attr")or o1.get("prop")or"").lower(),str(o2.get("attr")or o2.get("prop")or"").lower()
 return d1 in("set_attr","set_style")and d2 in("set_attr","set_style")and a1 in _MPR and a2 in _MPR and a1!=a2

def _partition_waves(ops):
 waves,cur,ctg,cglob,ins=[],[],{},False,set()
 for op in ops:
  do=str(op.get("do")or op.get("op")or"").lower();tk=str(op.get("target")or op.get("text")or("root"if do=="resize_canvas"else""))
  isi,isg=do in("insert","insert_before","add_elem"),do in("replace_map","delete");cf=False
  if cglob or isg:cf=bool(cur)
  elif isi:anc=str(op.get("into")or op.get("parent")or op.get("before")or op.get("after")or"");cf=bool(anc and(anc in ctg or anc in ins))
  else:cf=bool((tk and(tk in ins or(tk in ctg and not all(_mk_pair(p,op)for p in ctg[tk]))))or(do=="rewire"and any(str(op.get(k)or"")in ctg or str(op.get(k)or"")in ins for k in("from_box","from_target","to_box","to_target")if op.get(k))))
  if cf and cur:waves.append(cur);cur,ctg,cglob,ins=[],{},False,set()
  cur.append(op)
  if isg:cglob=True
  elif isi:(ins.add(str(op["new_id"]))if op.get("new_id")else None);ins.update(re.findall(r'\bid\s*=\s*["\']([^"\']+)["\']',str(op.get("svg")or"")))
  elif tk:ctg.setdefault(tk,[]).append(op)
 return waves+([cur]if cur else[])

def patch_svg_raw(data,ops,file_key=None):
 del file_key;raw=data.encode("utf-8")if isinstance(data,str)else bytes(data)
 try:wd,_=prepare_svg_bytes(raw)
 except Exception as e:return data,[],["the supplied SVG does not parse (%s)"%str(e)[:120]]
 ops_l=[o for o in(ops or())if isinstance(o,dict)]
 if not ops_l:return wd,[],[]
 cur_b,ks,all_c=wd,[(0,len(wd),0)],[]
 for w in _partition_waves(ops_l):
  nb,chgs,errs,ps=_apply_wave(cur_b,w)
  if errs:return data,[],errs
  ks=_upd_kept(ks,ps);cur_b=nb;all_c.extend(chgs)
 unch=0
 for cs,ce,os_ in ks:
  if cur_b[cs:ce]!=wd[os_:os_+(ce-cs)]:return data,[],["internal: untouched byte span mismatch"]
  unch+=(ce-cs)
 for ch in all_c:ch["bytes_unchanged"],ch["bytes_total"]=unch,len(wd)
 return cur_b,all_c,[]

def patch_svg(raw_bytes,ops,units=None):
 raw=raw_bytes.encode("utf-8")if isinstance(raw_bytes,str)else bytes(raw_bytes)
 nops=[dict(o,id=o.get("id")or o.get("op_id")or("OP%d"%i))for i,o in enumerate(ops or(),1)if isinstance(o,dict)]
 fail=lambda errs:{"new_bytes":raw,"changes":[],"errors":list(errs),"preservation_ratio":1.,"endpoint_proof":[],"edit_bboxes":[],"viewbox":None,"unchanged_bytes":len(raw),"total_bytes":len(raw)}
 if units is not None and _tfi and hasattr(_tfi,"numbers_in"):
  cn={n for u in(getattr(units,"items",None)or getattr(units,"units",None)or())for n in _tfi.numbers_in(u.get("text","")if isinstance(u,dict)else str(u or""))}
  try:oe=svg_elements(raw)
  except Exception:oe=None
  be=[]
  for o in(nops if oe is not None else()):
   if str(o.get("do")or o.get("op")or"").lower()!="set_text"or o.get("ack"):continue
   tn=set(_tfi.numbers_in(str(_st_val(o)[0]or"")));te=_find_target_err(oe,o)[0]if tn else None
   on=set(_tfi.numbers_in((te["text"]if te else"")+" "+str(o.get("old")or"")))if tn else set()
   iv=sorted(n for n in tn if n not in on and n not in cn)
   if iv:be.append("B04: %s ungrounded: %s"%(o["id"],",".join("%g"%n for n in iv)))
  if be:return fail(be)
 nb,ch,pr=patch_svg_raw(raw,nops)
 if pr:return fail(pr)
 unch,tot=(ch[0].get("bytes_unchanged",len(raw)),ch[0].get("bytes_total",len(raw)))if ch else(len(raw),len(raw))
 eb=[{"label":"X%d"%i,"element":c.get("element"),"before":c.get("before_bbox"),"after":c.get("after_bbox"),"desc":c.get("reason")or("%s: %s (%s -> %s)"%(c.get("element","?"),c.get("change","edit"),str(c.get("before"))[:32],str(c.get("after"))[:32]))}for i,c in enumerate(ch,1)if c.get("before_bbox")or c.get("after_bbox")]
 return{"new_bytes":nb,"changes":ch,"errors":[],"preservation_ratio":round(unch/float(tot or 1),4),"endpoint_proof":[dict(c["endpoint_proof"],element=c.get("element"))for c in ch if isinstance(c.get("endpoint_proof"),dict)],"edit_bboxes":eb,"viewbox":_svg_vb(svg_elements(nb)),"unchanged_bytes":unch,"total_bytes":tot}

# --- Inspection & Inventory ---
def inspect_svg(svg_input,filter_arg=None):
 raw=open(svg_input,"rb").read()if(isinstance(svg_input,str)and not svg_input.lstrip().startswith("<")and os.path.isfile(svg_input))else(svg_input.encode("utf-8")if isinstance(svg_input,str)else bytes(svg_input))
 _,els=prepare_svg_bytes(raw);cr,ind,ms=parse_svg_css(els),_in_defs(els),element_transforms(els);ap,fx,vb={p["index"]for p in _poly_heads(els,ms,ind,cr)},line_facts(els),_svg_vb(els)
 items=[{"index":e["index"],"id":e["attrs"].get("id"),"tag":e["tag"],"text":e["text"][:80]if e["text"]else"","bbox":tuple(round(v,2)for v in bb)if bb else None,"line_fact":fx.get(e["index"]),"attrs":dict(e["attrs"])}for e in els if not(e["index"]in ind and e["tag"]not in("marker","symbol"))for bb in(_el_bbox(els,e,ms,ap,cr,True)if e["index"]not in ind else None,)]
 return{"viewbox":vb,"element_count":len(els),"elements":items,"line_facts":fx,"inventory":format_inventory(raw,filter_arg)}

def format_inventory(raw_bytes,filter_arg=None):
 els=svg_elements(raw_bytes);cr,ind,ms=parse_svg_css(els),_in_defs(els),element_transforms(els);ap,fx={p["index"]for p in _poly_heads(els,ms,ind,cr)},line_facts(els)
 sh=[e for e in els if e["attrs"].get("id")or(e["tag"]in("text","tspan")and e["text"])or e["index"]in fx or(e["index"]not in ind and e["tag"]in("path","polyline","line","polygon","rect","circle","ellipse","use"))]
 ql,off=(""if filter_arg is None else str(filter_arg).strip().lower()),0;im=re.match(r"^idx:(\d+)$",ql)if ql else None
 if ql.isdigit():off=int(ql)
 elif ql=="all":sh=list(els)
 elif ql=="arrows":sh=[e for e in els if e["tag"]=="marker"or e["index"]in fx or(e["index"]not in ind and e["tag"]in("path","polyline","line","polygon"))]
 elif im:i=int(im.group(1));sh=[els[i]]if 0<=i<len(els)else[]
 elif ql:ex=[e for e in sh if(e["attrs"].get("id")or"").lower()==ql];sh=ex+[e for e in sh if e not in ex and ql in("%s %s %s %s"%(e["attrs"].get("id",""),e["tag"],e["attrs"].get("class",""),e.get("text",""))).lower()]
 sl=sh[off:off+48];dt=bool(ql and not ql.isdigit()and ql not in("all","arrows")and len(sl)<=10);ka=("fill","stroke","style","transform","x","y","class","marker-start","marker-end")
 o=["SVG: %d elems, %d id, %d text (%d..%d/%d)"%(len(els),sum(1 for e in els if e["attrs"].get("id")),sum(1 for e in els if e["tag"]=="text"),off,min(len(sh),off+48),len(sh))]
 for e in sl:
  ks=",".join("%s=%s"%(k,str(v)[:80 if dt else 24])for k,v in e["attrs"].items()if(k!="id"if dt else k in ka))
  tx=(' "%s"'%e["text"][:72])if(e["text"]and(e["tag"]in("text","tspan")or not e["children"]))else"";bb=_el_bbox(els,e,ms,ap,cr,True)if e["index"]not in ind else None
  o.append("  %s <%s>%s%s%s%s"%(_el_lbl(e),e["tag"],tx,(" ["+ks+"]")if ks else"",(" bbox=(%.0f,%.0f,%.0f,%.0f)"%bb)if bb else"",(" "+fx[e["index"]])if e["index"]in fx else""))
 return"\n".join(o+(["  ... %d more (offset %d)"%(len(sh)-off-48,off+48)]if len(sh)>off+48 else[]))

# --- Annotated before/after PNG stitcher (optional Pillow ONLY) ---
def _lfont(sz,bold=False):
 from PIL import ImageFont
 for fp in(("C:/Windows/Fonts/arialbd.ttf","C:/Windows/Fonts/msyhbd.ttc","/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf","/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf")if bold else("C:/Windows/Fonts/arial.ttf","C:/Windows/Fonts/msyh.ttc","/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf","/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf")):
  if os.path.isfile(fp):
   try:return ImageFont.truetype(fp,max(10,int(sz)))
   except Exception:pass
 return ImageFont.load_default()

def _pvb(vb,iw,ih):
 if isinstance(vb,str):ns=number_list(vb);return(ns[0],ns[1],ns[2],ns[3])if(len(ns)>=4 and ns[2]>0 and ns[3]>0)else(0.,0.,float(iw),float(ih))
 if isinstance(vb,dict):return(float(vb.get("x")or 0),float(vb.get("y")or 0),float(vb.get("w")or vb.get("width")or iw),float(vb.get("h")or vb.get("height")or ih))
 return tuple(float(v)for v in vb[:4])if(isinstance(vb,(list,tuple))and len(vb)>=4)else(0.,0.,float(iw),float(ih))

def make_before_after_png(before_png,after_png,out_png,edit_bboxes=None,change_lines=None,viewbox=None,before_label="BEFORE",after_label="AFTER"):
 """Stitch BEFORE/AFTER PNGs with headers, orange #ea580c X1..XN callout frames, and change-list footer."""
 try:from PIL import Image,ImageDraw
 except ImportError:return{"ok":False,"error":"Pillow not installed","out_png":None,"callouts":0}
 if not(before_png and os.path.isfile(before_png)and after_png and os.path.isfile(after_png)):return{"ok":False,"error":"before_png or after_png not found","out_png":None,"callouts":0}
 def _rgb(im):
  if im.mode=="RGB":return im
  bg=Image.new("RGB",im.size,(255,255,255))
  if im.mode in("RGBA","LA"):bg.paste(im,mask=im.split()[-1]);return bg
  return im.convert("RGB")
 imb,ima=_rgb(Image.open(before_png)),_rgb(Image.open(after_png));th=max(imb.height,ima.height)
 if imb.height!=th:imb=imb.resize((max(1,int(round(imb.width*th/imb.height))),th),Image.LANCZOS)
 if ima.height!=th:ima=ima.resize((max(1,int(round(ima.width*th/ima.height))),th),Image.LANCZOS)
 pad,gut,pwb,pwa=18,24,imb.width,ima.width;tw=pad*2+pwb+gut+pwa;sf=max(1.,min(2.2,tw/1000.))
 hdr_h=int(round(40*sf));fh,fb,ff=_lfont(16*sf,True),_lfont(12*sf,True),_lfont(12*sf,False);nbs=[]
 for i,it in enumerate(edit_bboxes or(),1):
  if isinstance(it,dict):
   bb_b,bb_a=(it.get("before")if"before"in it else it.get("bbox")),(it.get("after")if"after"in it else it.get("bbox"))
   if bb_b is not None or bb_a is not None:nbs.append({"label":str(it.get("label")or("X%d"%i)),"before":bb_b,"after":bb_a,"desc":str(it.get("desc")or"").strip()})
  elif isinstance(it,(list,tuple))and len(it)==4:bb=tuple(float(v)for v in it);nbs.append({"label":"X%d"%i,"before":bb,"after":bb,"desc":""})
 fls=[("X%d: %s"%(i,s)if not re.match(r"^X\d+\b",s)else s)for i,ln in enumerate(change_lines or(),1)for s in(str(ln or"").strip(),)if s]if change_lines else["%s: %s"%(b["label"],b["desc"])for b in nbs if b["desc"]]
 wfl,mch=[],max(40,int((tw-pad*2-16)/(7.2*sf)))
 for ln in fls:
  if len(ln)<=mch:wfl.append(ln)
  else:
   cur=""
   for w in ln.split():
    c=(cur+" "+w)if cur else w
    if cur and len(c)>mch:wfl.append(cur);cur="    "+w
    else:cur=c
   if cur:wfl.append(cur)
 lh=int(round(18*sf));fth=(len(wfl)*lh+int(round(20*sf)))if wfl else 0;tot_h=pad+hdr_h+th+pad+fth
 cv=Image.new("RGB",(tw,tot_h),(255,255,255));dr=ImageDraw.Draw(cv);org,dk,md,bd,fbg=(234,88,12),(15,23,42),(100,116,139),(203,213,225),(248,250,252)
 oxb,oxa,oyp=pad,pad+pwb+gut,pad+hdr_h
 dr.text((oxb+4,pad+int(6*sf)),str(before_label),fill=dk,font=fh);dr.rectangle([oxb,oyp-int(6*sf),oxb+pwb,oyp-int(3*sf)],fill=md)
 dr.text((oxa+4,pad+int(6*sf)),str(after_label),fill=org,font=fh);dr.rectangle([oxa,oyp-int(6*sf),oxa+pwa,oyp-int(3*sf)],fill=org)
 cv.paste(imb,(oxb,oyp));cv.paste(ima,(oxa,oyp));dr.rectangle([oxb-1,oyp-1,oxb+pwb,oyp+th],outline=bd,width=1);dr.rectangle([oxa-1,oyp-1,oxa+pwa,oyp+th],outline=bd,width=1)
 vx,vy,vw,vh=_pvb(viewbox,pwb,th);sw,fp=max(2,int(round(2.5*sf))),max(4,int(round(5*sf)))
 def _dc(pox,pw_,sx_,sy_,key):
  pl,cnt=[],0
  for nb in nbs:
   bb=nb.get(key)
   if not(isinstance(bb,(list,tuple))and len(bb)==4):continue
   bx,by,bw_,bh_=(float(v)for v in bb)
   x0,y0=max(pox+2,min(pox+pw_-6,int(round(pox+(bx-vx)*sx_))-fp)),max(oyp+2,min(oyp+th-6,int(round(oyp+(by-vy)*sy_))-fp))
   x1,y1=max(x0+8,min(pox+pw_-2,int(round(pox+(bx+bw_-vx)*sx_))+fp)),max(y0+8,min(oyp+th-2,int(round(oyp+(by+bh_-vy)*sy_))+fp))
   dr.rectangle([x0,y0,x1,y1],outline=org,width=sw);lb=nb["label"]
   tb=dr.textbbox((0,0),lb,font=fb)if hasattr(dr,"textbbox")else(0,0,len(lb)*8,12);bwp,bhp=(tb[2]-tb[0])+int(8*sf),(tb[3]-tb[1])+int(5*sf)
   lx,ly=max(pox+2,min(pox+pw_-bwp-2,x0)),max(oyp+2,y0-bhp-1)
   for _ in range(4):
    if any(not(lx+bwp<px0 or lx>px1 or ly+bhp<py0 or ly>py1)for px0,py0,px1,py1 in pl):lx=min(pox+pw_-bwp-2,lx+bwp+3)
    else:break
   dr.rectangle([lx,ly,lx+bwp,ly+bhp],fill=org);dr.text((lx+int(4*sf),ly+int(2*sf)),lb,fill=(255,255,255),font=fb);pl.append((lx,ly,lx+bwp,ly+bhp));cnt+=1
  return cnt
 nbc,nac=_dc(oxb,pwb,pwb/max(1e-6,vw),th/max(1e-6,vh),"before"),_dc(oxa,pwa,pwa/max(1e-6,vw),th/max(1e-6,vh),"after")
 if wfl:
  fyt=oyp+th+pad;dr.rectangle([0,fyt,tw,tot_h],fill=fbg);dr.line([(0,fyt),(tw,fyt)],fill=bd,width=1);cy=fyt+int(round(10*sf))
  for fl in wfl:
   m=re.match(r"^(X\d+:)\s*(.*)$",fl)
   if m:ts,rs=m.group(1),m.group(2);dr.text((pad,cy),ts,fill=org,font=fb);tb=dr.textbbox((0,0),ts+" ",font=fb)if hasattr(dr,"textbbox")else(0,0,len(ts)*8+6,12);dr.text((pad+(tb[2]-tb[0]),cy),rs,fill=dk,font=ff)
   else:dr.text((pad,cy),fl,fill=dk,font=ff)
   cy+=lh
 par=os.path.dirname(os.path.abspath(out_png))
 if par:os.makedirs(par,exist_ok=True)
 tmp="%s.tmp%d.png"%(out_png,os.getpid());cv.save(tmp,format="PNG");os.replace(tmp,out_png)
 return{"ok":True,"out_png":os.path.abspath(out_png),"width":tw,"height":tot_h,"callouts":max(nbc,nac)}

safe_name=lambda text,default="figure":re.sub(r"[^A-Za-z0-9._-]+","-",str(text or"")).strip("-.")[:60]or default
def parse_dpi(v,default=300):
 if v is None or isinstance(v,bool):return default
 ns=number_list(str(v))if not isinstance(v,(int,float))else[v];return max(72,min(1200,int(round(ns[0]))))if ns else default
