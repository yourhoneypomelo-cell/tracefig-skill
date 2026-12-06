# -*- coding: utf-8 -*-
"""TraceFig v0.2.0 SVG editor: byte-preserving CAS patching (`patch_svg`), geometry (`line_facts`),
CSS cascade v2 (!important/rgb/hsl), reverse_arrow (P-15/P-16), rewire (P-13), guards (P-14/P-16)."""
_is=isinstance
import colorsys,html,html.entities,math,os,re,shutil,xml.parsers.expat
_z0,_z1,_z2,_z3,_z4,_z5,_z6,_z7,_z8,_z9,_z10,_z11,_z12,_z13,_z14,_z15,_z16,_z17='index','attrs','utf-8','style','start','transform','set_style','element','encoding\\s*=\\s*["\\\']([^"\\\']+)["\\\']','endpoint_proof','%s: duplicate attr %r on %r','points','direct_chunks','direct_text','target','center','polygon-end','tspan'
_A,_B,_C,_D,_q0,_q1,_q2,_q3,_q4,_q5,_q6,_q7,_q8,_q9,_q10=str,len,sorted,round,'start_end','children','marker-start','polyline','parent','marker-end','end_begin','polygon','base_mid','%s: %s','polygon-start'
_Y=float
try:import tf_ingest as tf_core
except ImportError:tf_core=None
try:import tf_out
except ImportError:tf_out=None
CSS_PRESENTATION_PROPS=frozenset((
"fill fill-opacity fill-rule stroke stroke-width stroke-dasharray stroke-dashoffset stroke-linecap "
"stroke-linejoin stroke-miterlimit stroke-opacity opacity visibility display marker marker-start "
"marker-mid marker-end font-family font-size font-weight font-style text-anchor dominant-baseline "
"letter-spacing word-spacing").split())
_MPROPS=frozenset("marker marker-start marker-mid marker-end".split());_CPROPS=frozenset("fill stroke stop-color flood-color lighting-color color".split());_LGEOM=frozenset("d points x1 y1 x2 y2 transform".split())
_SKIP_CONT=frozenset("defs marker clipPath mask pattern symbol linearGradient radialGradient".split());_TEXT_TAGS=frozenset("text tspan title desc flowPara flowSpan".split())
_BAD_TAGS=frozenset("script foreignobject iframe object embed applet handler listener".split());_ADD_TAGS=frozenset("g rect circle ellipse line polyline path text tspan title desc use marker defs clipPath".split());_NCN=re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*$")
_RAW_ENT=re.compile(r"&#(?:x[0-9a-fA-F]+|\d+);|&(?:amp|lt|gt|quot|apos|nbsp|deg|mu|times|ndash|mdash|pm|plusmn|micro|middot|alpha|beta|gamma|delta|lambda|Omega|omega);")
_HTML_ENT=re.compile(r"&([A-Za-z][A-Za-z0-9]+);");_XML_STD=frozenset("amp lt gt quot apos".split());_NUM_RE=re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_NAMED_COL=dict(p.split(":")for p in(
"black:#000000 white:#ffffff red:#ff0000 green:#008000 blue:#0000ff yellow:#ffff00 cyan:#00ffff "
"magenta:#ff00ff gray:#808080 grey:#808080 silver:#c0c0c0 maroon:#800000 olive:#808000 lime:#00ff00 "
"aqua:#00ffff teal:#008080 navy:#000080 fuchsia:#ff00ff purple:#800080 orange:#ffa500 brown:#a52a2a "
"pink:#ffc0cb gold:#ffd700 indigo:#4b0082 violet:#ee82ee coral:#ff7f50 crimson:#dc143c "
"darkgreen:#006400 darkblue:#00008b darkred:#8b0000 darkgray:#a9a9a9 darkgrey:#a9a9a9 "
"lightgray:#d3d3d3 lightgrey:#d3d3d3 steelblue:#4682b4 slategray:#708090 "
"transparent:transparent none:none currentcolor:currentcolor").split())
number_list=lambda t:[_Y(x)for x in _NUM_RE.findall(_A(t or""))];_fn=lambda t,d=0.0:(lambda ns:ns[0]if ns else d)(number_list(t));_fnum=lambda v:"0"if abs(v)<1e-9 else(lambda s:"0"if s in("","-0")else s)(("%.4f"%v).rstrip("0").rstrip("."));_fpt=lambda p:"%s,%s"%(_fnum(p[0]),_fnum(p[1]));_dist=lambda a,b:math.hypot(a[0]-b[0],a[1]-b[1])
_am=lambda m,p:(m[0]*p[0]+m[2]*p[1]+m[4],m[1]*p[0]+m[3]*p[1]+m[5]);_alin=lambda m,v:(m[0]*v[0]+m[2]*v[1],m[1]*v[0]+m[3]*v[1])
def _uv(dx,dy):
 d=math.hypot(dx,dy);return(dx/d,dy/d)if d>1e-9 else None
def _paa(s):
 out,s,i=[],_A(s or""),0;n=_B(s)
 def sk():
  nonlocal i
  while i<n and s[i]in" \t\r\n,":i+=1
 def rd(flg=False):
  nonlocal i
  sk()
  if flg:
   if i<n and s[i]in"01":v=_Y(s[i]);i+=1;return v
   return None
  m=_NUM_RE.match(s,i)
  if not m:return None
  i=m.end();return _Y(m.group(0))
 while i<n:
  vs=[rd(f)for f in(0,0,0,1,1,0,0)]
  if any(v is None for v in vs):break
  out.append(vs)
 return out
def _mmul(m1,m2):
 a1,b1,c1,d1,e1,f1=m1;a2,b2,c2,d2,e2,f2=m2;return(a1*a2+c1*b2,b1*a2+d1*b2,a1*c2+c1*d2,b1*c2+d1*d2,a1*e2+c1*f2+e1,b1*e2+d1*f2+f1)
def _minv(m):
 a,b,c,d,e,f=m;det=a*d-b*c
 if abs(det)<1e-12:return None
 k=1.0/det;return(d*k,-b*k,-c*k,a*k,(c*f-d*e)*k,(b*e-a*f)*k)
def parse_transform(text):
 mat=(1.0,0.0,0.0,1.0,0.0,0.0)
 if not text:return mat
 for fn,a in re.findall(r"([a-zA-Z]+)\s*\(([^)]*)\)",_A(text)):
  fn,v=fn.lower(),number_list(a)
  if not v:continue
  if fn=="translate":cur=(1.0,0.0,0.0,1.0,v[0],v[1]if _B(v)>1 else 0.0)
  elif fn=="scale":cur=(v[0],0.0,0.0,v[1]if _B(v)>1 else v[0],0.0,0.0)
  elif fn=="rotate":
   r=math.radians(v[0]);cs,sn=math.cos(r),math.sin(r);cur=(cs,sn,-sn,cs,0.0,0.0)
   if _B(v)>=3:
    cx,cy=v[1],v[2];cur=_mmul(_mmul((1.0,0.0,0.0,1.0,cx,cy),cur),(1.0,0.0,0.0,1.0,-cx,-cy))
  elif fn=="skewx":cur=(1.0,0.0,math.tan(math.radians(v[0])),1.0,0.0,0.0)
  elif fn=="skewy":cur=(1.0,math.tan(math.radians(v[0])),0.0,1.0,0.0,0.0)
  elif fn=="matrix"and _B(v)>=6:cur=tuple(v[:6])
  else:continue
  mat=_mmul(mat,cur)
 return mat
def element_transforms(els):
 id_m=(1.0,0.0,0.0,1.0,0.0,0.0);ms=[id_m]*_B(els)
 for e in els:
  pm=ms[e[_q4]]if e[_q4]is not None else id_m;t=e[_z1].get(_z5);ms[e[_z0]]=_mmul(pm,parse_transform(t))if t else pm
 return ms
def _spi(v):
 s=_A(v or"").strip();m=re.search(r"\s*!\s*important\s*$",s,flags=re.I);return(s[:m.start()].strip(),True)if m else(s,False)
_cnum=lambda t,mx:max(0.0,min(mx,_Y(t.strip()[:-1])*mx/100.0 if t.strip().endswith("%")else _Y(t.strip())))
def _hue(tok):
 t=tok.strip().lower()
 for sf,mul in(("grad",0.9),("turn",360.0),("deg",1.0)):
  if t.endswith(sf):return _Y(t[:-_B(sf)])*mul
 return math.degrees(_Y(t[:-3]))if t.endswith("rad")else _Y(t)
def _col_args(inner):
 s=inner.strip()
 if"/"in s:a,b=s.split("/",1);return[p for p in re.split(r"[\s,]+",a.strip())if p],b.strip()
 ps=[p.strip()for p in(s.split(",")if","in s else re.split(r"\s+",s))if p.strip()];return(ps[:3],ps[3])if _B(ps)==4 else(ps,None)
def _frgba(r,g,b,a=None):
 ri,gi,bi=(int(_D(max(0.0,min(255.0,x))))for x in(r,g,b))
 return"#%02x%02x%02x"%(ri,gi,bi)if(a is None or abs(a-1.0)<1e-4)else"rgba(%d,%d,%d,%s)"%(ri,gi,bi,_fnum(_D(max(0.0,min(1.0,a)),4)))
def normalize_css_color(val):
 raw=_spi(val)[0].strip().lower()
 if not raw:return""
 if raw in _NAMED_COL:return _NAMED_COL[raw]
 m=re.match(r"^#([0-9a-f]{3}|[0-9a-f]{4}|[0-9a-f]{6}|[0-9a-f]{8})$",raw)
 if m:
  h=m.group(1)
  if _B(h)==3:return"#"+"".join(c*2 for c in h)
  if _B(h)==6:return"#"+h
  if _B(h)==4:return _frgba(*(int(c*2,16)for c in h[:3]),int(h[3]*2,16)/255.0)
  return _frgba(int(h[0:2],16),int(h[2:4],16),int(h[4:6],16),int(h[6:8],16)/255.0)
 m=re.match(r"^(rgba?|hsla?)\(([^)]+)\)$",raw)
 if m:
  try:
   ps,at=_col_args(m.group(2))
   if _B(ps)==3:
    a=_cnum(at,1.0)if at else None
    if m.group(1).startswith("rgb"):return _frgba(_cnum(ps[0],255.0),_cnum(ps[1],255.0),_cnum(ps[2],255.0),a)
    r,g,b=colorsys.hls_to_rgb((_hue(ps[0])%360.0)/360.0,_cnum(ps[2],100.0)/100.0,_cnum(ps[1],100.0)/100.0);return _frgba(r*255.0,g*255.0,b*255.0,a)
  except ValueError:pass
 return re.sub(r"\s+"," ",raw)
def normalize_css_value(prop,val):
 if val is None:return""
 pl,cl=_A(prop or"").strip().lower(),_spi(val)[0].strip()
 if not cl:return""
 if pl in _CPROPS:return normalize_css_color(cl)
 if pl in _MPROPS:
  if cl.lower()=="none":return"none"
  m=re.match(r"^url\(\s*['\"]?([^'\")]+)['\"]?\s*\)$",cl,flags=re.I);return("url(%s)"%m.group(1).strip())if m else cl
 if pl=="stroke-dasharray":
  if cl.lower()=="none":return"none"
  ns=number_list(cl);return" ".join(_fnum(x)for x in ns)if ns else re.sub(r"[\s,]+"," ",cl).lower()
 if pl in("stroke-width","opacity","fill-opacity","stroke-opacity","stroke-dashoffset"):
  m=re.match(r"^([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)\s*(?:px)?$",cl,flags=re.I)
  if m:return _fnum(_Y(m.group(1)))
 return re.sub(r"\s+"," ",cl).lower()
def parse_style(s):
 pairs,cur,d,q=[],[],0,None
 for ch in(_A(s)+";"if s else""):
  if q:
   cur.append(ch)
   if ch==q:q=None
  elif ch in"'\"":q=ch;cur.append(ch)
  elif ch=="(":d+=1;cur.append(ch)
  elif ch==")":d=max(0,d-1);cur.append(ch)
  elif ch==";"and d==0:
   p="".join(cur).strip();cur=[]
   if":"in p:
    k,v=p.split(":",1);k=k.strip().lower()
    if k:pairs.append((k,v.strip()))
  else:cur.append(ch)
 return pairs
def style_dict(s):
 res,imp={},{}
 for k,v in parse_style(s):
  _,ii=_spi(v)
  if k not in res or ii or not imp.get(k):res[k],imp[k]=v,ii
 return res
def format_style(pairs,updates):
 ord_,um=[],{}
 for k,v in updates:
  kl=_A(k).strip().lower()
  if kl not in um:ord_.append(kl)
  um[kl]=_A(v).strip()
 out,done=[],set()
 for k,v in pairs:
  if k in um:
   if k not in done:out.append((k,um[k]));done.add(k)
  else:out.append((k,v))
 out.extend((kl,um[kl])for kl in ord_ if kl not in done);return";".join("%s:%s"%kv for kv in out)
def _psl(sel):
 s=sel.strip()
 if not s or":"in s:return None
 toks=re.findall(r"[>+~]|(?:[^\s>+~\[]|\[[^\]]*\])+",s)
 if not toks:return None
 chain,cb,si,sc,st=[],None,0,0,0
 for tok in toks:
  if tok in">+~":
   if tok in"+~":return None
   cb=tok;continue
  if chain and cb is None:cb=" "
  tg,eid,cls,ats,pos=None,None,[],[],0
  while pos<_B(tok):
   m=re.match(r"\*|#([A-Za-z0-9_-]+)|\.([A-Za-z0-9_-]+)|\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_-]*)",tok[pos:])
   if not m:return None
   pos+=_B(m.group(0))
   if m.group(1):eid=m.group(1);si+=1
   elif m.group(2):cls.append(m.group(2));sc+=1
   elif m.group(3):
    b=m.group(3).strip();ats.append((b.split("=",1)[0].strip(),b.split("=",1)[1].strip().strip("'\""))if"="in b else(b,None));sc+=1
   elif m.group(4):tg=m.group(4).lower();st+=1
  chain.append((cb,tg,eid,tuple(cls),tuple(ats)));cb=None
 return(chain,(si,sc,st))if chain else None
def parse_svg_css(els):
 rules,order=[],0
 for e in els:
  if e["tag"]!=_z3 or not e.get("text"):continue
  css=re.sub(r"@[A-Za-z-]+[^{;]*;"," ",re.sub(r"/\*.*?\*/"," ",e["text"],flags=re.S))
  while True:
   m=re.search(r"@[A-Za-z-]+[^{]*\{",css)
   if not m:break
   d,k=1,m.end()
   while k<_B(css)and d>0:d+=(1 if css[k]=="{"else(-1 if css[k]=="}"else 0));k+=1
   css=css[:m.start()]+" "+css[k:]
  for m in re.finditer(r"([^{}]+)\{([^{}]*)\}",css):
   decls={}
   for k,v in parse_style(m.group(2)):
    cv,ii=_spi(v)
    if k not in decls or ii or not decls[k][1]:decls[k]=(cv,ii)
   if not decls:continue
   for sel in m.group(1).split(","):
    p=_psl(sel)
    if p:rules.append({"chain":p[0],"spec":p[1],"order":order,"decls":decls});order+=1
 return rules
def _msimp(el,sp):
 _,tg,eid,cls,ats=sp;ea=el[_z1];return(not tg or el["tag"].lower()==tg)and(not eid or ea.get("id")==eid)and(not cls or all(c in(ea.get("class")or"").split()for c in cls))and all(ak in ea and(av is None or ea.get(ak)==av)for ak,av in ats)
def _mchain(el,ch,els):
 if not _msimp(el,ch[-1]):return False
 if _B(ch)==1:return True
 if els is None:return False
 def rec(ci,ix):
  if ci<0:return True
  p=els[ix][_q4]
  if p is None:return False
  if ch[ci+1][0]==">":return _msimp(els[p],ch[ci])and rec(ci-1,p)
  while p is not None:
   if _msimp(els[p],ch[ci])and rec(ci-1,p):return True
   p=els[p][_q4]
  return False
 return rec(_B(ch)-2,el[_z0])
def css_meta_for(el,rules,els=None):
 if not rules:return{}
 best={}
 for r in rules:
  if _mchain(el,r["chain"],els):
   for k,(cv,ii)in r["decls"].items():
    ky=(1 if ii else 0,r["spec"],r["order"])
    if k not in best or ky>=best[k][0]:best[k]=(ky,cv,ii)
 return{k:(v[1],v[2])for k,v in best.items()}
css_props_for=lambda el,rules,els=None:{k:v[0]for k,v in css_meta_for(el,rules,els).items()}
def _ecs(el,prop,imap=None,cmeta=None):
 pl=prop.lower();im=imap if imap is not None else style_dict(el[_z1].get(_z3));cm=cmeta or{};iv,ii=_spi(im[pl])if pl in im else(None,False);cv,ci=cm[pl]if pl in cm else(None,False);return cv if(ci and not ii)else(iv if iv is not None else(cv if cv is not None else el[_z1].get(prop)))
def _emk(el,prop,rules=None,els=None,cmeta=None):
 im=style_dict(el[_z1].get(_z3));cm=cmeta if cmeta is not None else(css_meta_for(el,rules,els)if rules else{});return next((_A(v).strip()for p in(prop,"marker")for v in(_ecs(el,p,im,cm),)if v is not None and _A(v).strip()!=""),"")
effective_markers=lambda el,rules=None,els=None:(lambda cm:[p for p in(_q2,_q5)if"url("in _emk(el,p,cmeta=cm).lower()])(css_meta_for(el,rules,els)if rules else{})
def normalize_path_segments(d_str):
 segs,x,y,sx,sy,lc2,lq,pc=[],0.0,0.0,0.0,0.0,None,None,"";sz={"M":2,"L":2,"H":1,"V":1,"C":6,"S":4,"Q":4,"T":2,"A":7,"Z":0}
 for cmd,args in re.findall(r"([MmLlHhVvCcSsQqTtAaZz])([^MmLlHhVvCcSsQqTtAaZz]*)",_A(d_str or"")):
  up,rel=cmd.upper(),cmd.islower();pt=lambda a,b:(x+a,y+b)if rel else(a,b)
  if up=="Z":segs.append(("Z",(x,y),(sx,sy)));x,y,lc2,lq,pc=sx,sy,None,None,"Z";continue
  if up=="A":
   for rx,ry,rot,la,sw,ex,ey in _paa(args):nx,ny=pt(ex,ey);segs.append(("A",(x,y),abs(rx),abs(ry),rot,int(la!=0),int(sw!=0),(nx,ny)));x,y=nx,ny
   lc2=lq=None;pc="A";continue
  vs,st=number_list(args),sz[up]
  for i in range(0,max(_B(vs)-st+1,0),st):
   c=vs[i:i+st]
   if up in("M","L"):
    nx,ny=pt(c[0],c[1])
    if up=="M"and i==0:sx,sy=nx,ny;segs.append(("M",(nx,ny)))
    else:segs.append(("L",(x,y),(nx,ny)))
    x,y,lc2,lq=nx,ny,None,None
   elif up=="H":nx=x+c[0]if rel else c[0];segs.append(("L",(x,y),(nx,y)));x,lc2,lq=nx,None,None
   elif up=="V":ny=y+c[0]if rel else c[0];segs.append(("L",(x,y),(x,ny)));y,lc2,lq=ny,None,None
   elif up in("C","S"):
    c1,c2,en=(pt(c[0],c[1]),pt(c[2],c[3]),pt(c[4],c[5]))if up=="C"else(((2*x-lc2[0],2*y-lc2[1])if(pc in("C","S")and lc2)else(x,y)),pt(c[0],c[1]),pt(c[2],c[3]));segs.append(("C",(x,y),c1,c2,en));x,y,lc2,lq=en[0],en[1],c2,None
   elif up in("Q","T"):
    c1,en=(pt(c[0],c[1]),pt(c[2],c[3]))if up=="Q"else(((2*x-lq[0],2*y-lq[1])if(pc in("Q","T")and lq)else(x,y)),pt(c[0],c[1]));segs.append(("Q",(x,y),c1,en));x,y,lq,lc2=en[0],en[1],c1,None
   pc=up
 return segs
def _ssg(segs):
 out=[]
 for s in segs:
  k=s[0]
  if k=="M":out.append("M "+_fpt(s[1]))
  elif k=="L":out.append("L "+_fpt(s[2]))
  elif k=="C":out.append("C %s %s %s"%(_fpt(s[2]),_fpt(s[3]),_fpt(s[4])))
  elif k=="Q":out.append("Q %s %s"%(_fpt(s[2]),_fpt(s[3])))
  elif k=="A":out.append("A %s,%s %s %d %d %s"%(_fnum(s[2]),_fnum(s[3]),_fnum(s[4]),s[5],s[6],_fpt(s[7])))
  elif k=="Z":out.append("Z")
 return" ".join(out)
def _ssb(segs):
 subs,cur=[],[]
 for s in segs:
  if s[0]=="M"and cur:subs.append(cur);cur=[s]
  else:cur.append(s)
 if cur:subs.append(cur)
 return subs
def reverse_path_d(d_str):
 subs=_ssb(normalize_path_segments(d_str))
 if not subs:return None
 out=[]
 for sp in subs:
  cl=any(s[0]=="Z"for s in sp);dr=[s for s in sp if s[0]in("L","C","Q","A")]
  if not dr:out.extend(sp);continue
  st=dr[-1][-1]
  if cl and _dist(st,dr[0][1])>1e-6:dr.append(("L",st,dr[0][1]));st=dr[-1][-1]
  out.append(("M",st))
  for s in reversed(dr):
   k=s[0]
   if k=="L":out.append(("L",s[2],s[1]))
   elif k=="C":out.append(("C",s[4],s[3],s[2],s[1]))
   elif k=="Q":out.append(("Q",s[3],s[2],s[1]))
   elif k=="A":out.append(("A",s[7],s[2],s[3],s[4],s[5],1-s[6],s[1]))
  if cl:out.append(("Z",dr[0][1],st))
 return _ssg(out)
def reverse_polyline_points(pts_str):
 vs=number_list(pts_str);pts=list(zip(vs[0::2],vs[1::2]));return" ".join(_fpt(p)for p in reversed(pts))if _B(pts)>=2 else pts_str
def _seg_tan(s,ae):
 k=s[0]
 if k=="L":return _uv(s[2][0]-s[1][0],s[2][1]-s[1][1])
 if k=="C":
  p0,c1,c2,p1=s[1],s[2],s[3],s[4];seq=((p1,c2),(p1,c1),(p1,p0))if ae else((c1,p0),(c2,p0),(p1,p0));return next((u for a,b in seq for u in(_uv(a[0]-b[0],a[1]-b[1]),)if u),None)
 if k=="Q":
  p0,c1,p1=s[1],s[2],s[3];return(_uv(p1[0]-c1[0],p1[1]-c1[1])if ae else _uv(c1[0]-p0[0],c1[1]-p0[1]))or _uv(p1[0]-p0[0],p1[1]-p0[1])
 return _uv(s[7][0]-s[1][0],s[7][1]-s[1][1])if k=="A"else None
def _out_u(pts,ae):
 if _B(pts)<2:return None
 seq=((pts[-1],p)for p in reversed(pts[:-1]))if ae else((pts[0],p)for p in pts[1:])
 for a,b in seq:
  u=_uv(a[0]-b[0],a[1]-b[1])
  if u:return u
 return None
def path_end_tangents(el,mat=None):
 if el["tag"]=="path":
  dr=[s for s in normalize_path_segments(el[_z1].get("d",""))if s[0]in("L","C","Q","A")]
  if not dr:return None
  p0,p1=dr[0][1],dr[-1][-1];t0,t1=_seg_tan(dr[0],False),_seg_tan(dr[-1],True);u0=(-t0[0],-t0[1])if t0 else _uv(p0[0]-p1[0],p0[1]-p1[1]);u1=t1 or _uv(p1[0]-p0[0],p1[1]-p0[1])
  if mat is not None:
   p0,p1=_am(mat,p0),_am(mat,p1)
   if u0:lu=_alin(mat,u0);u0=_uv(lu[0],lu[1])
   if u1:lu=_alin(mat,u1);u1=_uv(lu[0],lu[1])
  return(p0,u0,p1,u1)
 pts=line_points(el,mat);return(pts[0],_out_u(pts,False),pts[-1],_out_u(pts,True))if _B(pts)>=2 else None
def line_points(el,mat=None):
 tg,at=el["tag"],el[_z1];pts=[]
 if tg=="line":pts=[(_fn(at.get("x1")),_fn(at.get("y1"))),(_fn(at.get("x2")),_fn(at.get("y2")))]
 elif tg in(_q3,_q7):vs=number_list(at.get(_z11));pts=list(zip(vs[0::2],vs[1::2]))
 elif tg=="path":
  for s in normalize_path_segments(at.get("d","")):pts.append(s[1]if s[0]=="M"else(s[2]if s[0]=="Z"else s[-1]))
 return[_am(mat,p)for p in pts]if(mat is not None and pts)else pts
def _sample_segs(el,mat=None):
 if el["tag"]in("line",_q3):pts=line_points(el,mat);return list(zip(pts[:-1],pts[1:]))
 if el["tag"]!="path":return[]
 out=[]
 for s in normalize_path_segments(el[_z1].get("d","")):
  k=s[0]
  if k=="L":out.append((s[1],s[2]))
  elif k=="A":out.append((s[1],s[7]))
  elif k in("C","Q"):
   n,prev=(8 if k=="C"else 6),s[1]
   for i in range(1,n+1):
    t=i/_Y(n);mt=1.0-t
    if k=="C":pt=tuple(mt**3*s[1][j]+3*mt**2*t*s[2][j]+3*mt*t**2*s[3][j]+t**3*s[4][j]for j in(0,1))
    else:
     pt=tuple(mt*mt*s[1][j]+2*mt*t*s[2][j]+t*t*s[3][j]for j in(0,1))
    out.append((prev,pt));prev=pt
 return[(_am(mat,a),_am(mat,b))for a,b in out]if mat is not None else out
def _shb(p0,p1,bx,by,bw,bh):
 dx,dy,t0,t1=p1[0]-p0[0],p1[1]-p0[1],0.0,1.0
 for p,q in((-dx,p0[0]-bx),(dx,bx+bw-p0[0]),(-dy,p0[1]-by),(dy,by+bh-p0[1])):
  if abs(p)<1e-12:
   if q<0.0:return False
  else:
   r=q/p
   if p<0.0:
    if r>t1:return False
    t0=max(t0,r)
   elif r<t0:return False
   else:t1=min(t1,r)
 return t0<=t1
def _idf(els):
 s=set()
 for e in els:
  if e["tag"]in _SKIP_CONT or(e[_q4]is not None and e[_q4]in s):s.add(e[_z0])
 return s
def _irq(pts):
 return _B(pts)==4 and all(v1 and v2 and abs(v1[0]*v2[0]+v1[1]*v2[1])<=0.12 for i in range(4)for v1,v2 in((_uv(pts[(i-1)%4][0]-pts[i][0],pts[(i-1)%4][1]-pts[i][1]),_uv(pts[(i+1)%4][0]-pts[i][0],pts[(i+1)%4][1]-pts[i][1])),))
def _dtp(pts):
 n=_B(pts)
 if n==3:
  d01,d12,d20=_dist(pts[0],pts[1]),_dist(pts[1],pts[2]),_dist(pts[2],pts[0])
  if max(d01,d12,d20)-min(d01,d12,d20)<=1e-3:return None,None,None
  c=_C((abs(s1-s2),-_dist(pts[ti],bm),pts[ti],bm)for ti,b1,b2,s1,s2 in((0,1,2,d01,d20),(1,0,2,d01,d12),(2,0,1,d12,d20))for bm in(((0.5*(pts[b1][0]+pts[b2][0]),0.5*(pts[b1][1]+pts[b2][1])),)));return c[0][2],c[0][3],c[0][3]
 if n==4 and not _irq(pts):
  cr=[(pts[i][0]-pts[(i-1)%4][0])*(pts[(i+1)%4][1]-pts[i][1])-(pts[i][1]-pts[(i-1)%4][1])*(pts[(i+1)%4][0]-pts[i][0])for i in range(4)];pos,neg=[i for i,v in enumerate(cr)if v>1e-6],[i for i,v in enumerate(cr)if v<-1e-6]
  if _B(pos)==1 or _B(neg)==1:
   ni=pos[0]if _B(pos)==1 else neg[0];w1,w2=pts[(ni+1)%4],pts[(ni+3)%4];return pts[(ni+2)%4],(0.5*(w1[0]+w2[0]),0.5*(w1[1]+w2[1])),pts[ni]
  c=_C((abs(_dist(pts[ti],pts[(ti-1)%4])-_dist(pts[ti],pts[(ti+1)%4])),-_dist(pts[ti],bm),pts[ti],bm,pts[(ti+2)%4])for ti in range(4)for bm in(((0.5*(pts[(ti-1)%4][0]+pts[(ti+1)%4][0]),0.5*(pts[(ti-1)%4][1]+pts[(ti+1)%4][1])),)));return c[0][2],c[0][3],c[0][4]
 return None,None,None
def _clp(el):
 segs=normalize_path_segments(el[_z1].get("d",""))
 if not segs or not any(s[0]=="Z"for s in segs)or any(s[0]in("C","Q","A")for s in segs):return None
 return[s[1]if s[0]=="M"else s[2]for s in segs if s[0]in("M","L")]or None
def _phd(els,ms,ind,rules=None):
 heads=[]
 for e in els:
  if e[_z0]in ind:continue
  if e["tag"]==_q7:pts=line_points(e,ms[e[_z0]])
  elif e["tag"]=="path":
   raw=_clp(e)
   if not raw or(_ecs(e,"fill",cmeta=css_meta_for(e,rules,els)if rules else{})or"").strip().lower()=="none":continue
   pts=[_am(ms[e[_z0]],p)for p in raw]
  else:continue
  if _B(pts)>=2 and _dist(pts[0],pts[-1])<1e-6:pts=pts[:-1]
  if _B(pts)not in(3,4):continue
  xs,ys=[p[0]for p in pts],[p[1]for p in pts];w,h=max(xs)-min(xs),max(ys)-min(ys)
  if w>28.0 or h>28.0 or max(w,h)<2.5 or w*h>450.0 or(_B(pts)==4 and _irq(pts)):continue
  tip,bm,notch=_dtp(pts);heads.append({_z0:e[_z0],"id":e[_z1].get("id"),"tag":e["tag"],"pts":pts,_z15:(sum(xs)/_B(pts),sum(ys)/_B(pts)),"tip":tip,_q8:bm,"notch":notch})
 return heads
_dist_poly=lambda pt,ph:min(_dist(pt,r)for r in([ph[_z15]]+list(ph["pts"])+[x for x in(ph[_q8],ph.get("notch"))if x]))
def _lpm(pts,phs,tgs=None):
 if _B(pts)<2 or not phs:return[]
 p0,p1=pts[0],pts[-1];u0,u1=(tgs[1]if(tgs and tgs[1])else _out_u(pts,False)),(tgs[3]if(tgs and tgs[3])else _out_u(pts,True));out=[]
 for ph in phs:
  ds,de=_dist_poly(p0,ph),_dist_poly(p1,ph)
  for kd,d1,d2,u in((_q10,ds,de,u0),(_z16,de,ds,u1)):
   if d1<=12.0 and d1<d2:
    if ph["tip"]and ph[_q8]and u:
     v=_uv(ph["tip"][0]-ph[_q8][0],ph["tip"][1]-ph[_q8][1])
     if v and v[0]*u[0]+v[1]*u[1]<0.25:continue
    out.append((kd,ph));break
 return out
def _bbx(el,mat,api):
 tg,at=el["tag"],el[_z1]
 if tg=="rect":
  x,y,w,h=(_fn(at.get(k))for k in("x","y","width","height"));pts=[(x,y),(x+w,y),(x+w,y+h),(x,y+h)]if(w>0 and h>0)else None
 elif tg in("circle","ellipse"):
  cx,cy=_fn(at.get("cx")),_fn(at.get("cy"));rx,ry=(_fn(at.get("r")),_fn(at.get("r")))if tg=="circle"else(_fn(at.get("rx")),_fn(at.get("ry")));pts=[(cx-rx,cy),(cx+rx,cy),(cx,cy-ry),(cx,cy+ry)]if(rx>0 and ry>0)else None
 elif tg==_q7 and el[_z0]not in api:
  p=line_points(el);pts=p if _B(p)>=3 else None
 else:pts=None
 if not pts:return None
 gp=[_am(mat,p)for p in pts];xs,ys=[p[0]for p in gp],[p[1]for p in gp];bx,by,bw,bh=min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys);return None if(bw<=0 or bh<=0 or(tg==_q7 and bw*bh<200.0))else(bx,by,bw,bh)
def _el_gbb(els,el,ms,api):
 bb=_bbx(el,ms[el[_z0]],api)
 if bb:return bb
 if el["tag"]=="use":
  x,y,w,h=(_fn(el[_z1].get(k))for k in("x","y","width","height"))
  if w>0 and h>0:
   gp=[_am(ms[el[_z0]],p)for p in((x,y),(x+w,y),(x+w,y+h),(x,y+h))];xs,ys=[p[0]for p in gp],[p[1]for p in gp];return(min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys))
 bs=[b for ci in _desc(els,el[_z0])if ci!=el[_z0]for b in(_bbx(els[ci],ms[ci],api),)if b]
 if not bs:return None
 x0,y0=min(b[0]for b in bs),min(b[1]for b in bs);return(x0,y0,max(b[0]+b[2]for b in bs)-x0,max(b[1]+b[3]for b in bs)-y0)
def _par(els):
 ra=els[0][_z1];vb=number_list(ra.get("viewBox"))
 if _B(vb)>=4 and vb[2]>0 and vb[3]>0:return vb[2]*vb[3]
 rws,rhs=_A(ra.get("width")or"").strip().lower(),_A(ra.get("height")or"").strip().lower();rw,rh=_fn(rws),_fn(rhs);return rw*(96.0/25.4 if rws.endswith("mm")else 1.0)*rh*(96.0/25.4 if rhs.endswith("mm")else 1.0)if(rw>0 and rh>0 and"%"not in rws+rhs)else None
def line_facts(els):
 if _is(els,(bytes,bytearray,_A)):els=svg_elements(els)
 if not els:return{}
 ind,ms,cr=_idf(els),element_transforms(els),parse_svg_css(els);phs=_phd(els,ms,ind,cr);api=set(p[_z0]for p in phs);pa=_par(els)
 def bid(el):
  c=el[_z0]
  while c is not None:
   if els[c][_z1].get("id")and(c==el[_z0]or els[c][_q4]is not None):return els[c][_z1]["id"]
   c=els[c][_q4]
  return"a box"
 boxes=[(e,bb,bid(e))for e in els if e[_z0]not in ind for bb in(_bbx(e,ms[e[_z0]],api),)if bb];texts=[]
 for e in els:
  if e[_z0]in ind or e["tag"]!="text"or not e["text"]:continue
  xs,ys=number_list(e[_z1].get("x")),number_list(e[_z1].get("y"))
  if not(xs and ys):
   for ci in e[_q1]:
    if els[ci]["tag"]==_z17:
     xs,ys=xs or number_list(els[ci][_z1].get("x")),ys or number_list(els[ci][_z1].get("y"))
     if xs and ys:break
  if xs and ys:texts.append(_am(ms[e[_z0]],(xs[0],ys[0]))+(e["text"],))
 def owner(pt):
  best=br=None
  for _,(bx,by,bw,bh),bn in boxes:
   ar=bw*bh
   if ar>250000 or(pa and ar>=0.8*pa):continue
   dist=max(max(bx-pt[0],0.0,pt[0]-bx-bw),max(by-pt[1],0.0,pt[1]-by-bh))
   if dist<=10.0:
    rk=(0 if(dist==0.0 and min(pt[0]-bx,bx+bw-pt[0],pt[1]-by,by+bh-pt[1])<=1.5)else 1,ar,dist)
    if br is None or rk<br:best,br=((bx,by,bw,bh),bn),rk
  if best is None:return"(%g,%g)"%pt
  (bx,by,bw,bh),bn=best;ins=[t for x,y,t in texts if bx<=x<=bx+bw and by<=y<=by+bh];return"%s%s (%g,%g)"%(bn,' "%s"'%ins[0][:30]if ins else"",pt[0],pt[1])
 facts={}
 for e in els:
  if e[_z0]in ind or e["tag"]not in("path","line",_q3)or e[_z0]in api:continue
  pts=line_points(e,ms[e[_z0]])
  if _B(pts)<2:continue
  mks=effective_markers(e,cr,els);hds=[("at the %s end (%s)"%("from"if m==_q2 else"to",m))for m in mks]
  for kd,ph in _lpm(pts,phs,path_end_tangents(e,ms[e[_z0]])):
   mk=_q2 if kd==_q10 else _q5
   if mk not in mks:hds.append("at the %s end (polygon%s)"%("from"if kd==_q10 else"to",(" "+ph["id"])if ph["id"]else""))
  facts[e[_z0]]="from %s to %s; arrowhead %s"%(owner(pts[0]),owner(pts[-1])," and ".join(hds)if hds else"none")
 return facts
def _rhe(txt):
 return _HTML_ENT.sub(lambda m:m.group(0)if m.group(1)in _XML_STD else("&#%d;"%html.entities.name2codepoint[m.group(1)]if m.group(1)in html.entities.name2codepoint else m.group(0)),txt)
def _nsb(raw):
 enc=_z2
 if raw.startswith(b"\xef\xbb\xbf"):raw=raw[3:]
 elif raw.startswith(b"\xff\xfe"):enc,raw="utf-16-le",raw[2:]
 elif raw.startswith(b"\xfe\xff"):enc,raw="utf-16-be",raw[2:]
 else:
  m=re.search(_z8,raw[:256].decode("latin-1",errors="ignore"),flags=re.I)
  if m:enc=m.group(1).strip()
 for cand in(enc,_z2,"gb18030","cp1252","latin-1"):
  try:txt=raw.decode(cand);break
  except(LookupError,UnicodeDecodeError):continue
 txt=re.sub(r'(<\?xml\b[^>]*?\bencoding\s*=\s*)(["\'])([^"\']+)(\2)',lambda m:m.group(1)+m.group(2)+"UTF-8"+m.group(4),txt,count=1,flags=re.I);return _rhe(txt).encode(_z2)
def _needs_norm(raw):
 if raw.startswith((b"\xef\xbb\xbf",b"\xff\xfe",b"\xfe\xff")):return True
 m=re.search(_z8,raw[:256].decode("latin-1",errors="ignore"),flags=re.I);return bool(m and m.group(1).strip().lower()not in(_z2,"utf8"))
def _psg(data):
 els,st,p=[],[],xml.parsers.expat.ParserCreate()
 def on_s(name,attrs):
  start,idx,par=p.CurrentByteIndex,_B(els),(st[-1][_z0]if st else None)
  el={_z0:idx,"tag":name.split(":",1)[-1],"raw_tag":name,_z1:dict(attrs),
  _z4:start,_q0:tag_end(data,start),_q6:None,"end":None,
  _q4:par,_q1:[],"chunks":[],_z12:[]}
  els.append(el)
  if par is not None:els[par][_q1].append(idx)
  st.append(el)
 def on_t(ch):
  if st:st[-1][_z12].append(ch)
  for a in st:a["chunks"].append(ch)
 def on_e(name):
  del name;el=st.pop();pos=p.CurrentByteIndex
  if pos==el[_z4]:el[_q6]=el["end"]=el[_q0]
  else:el[_q6],el["end"]=pos,tag_end(data,pos)
  el["text"]=re.sub(r"\s+"," ","".join(el["chunks"])).strip();el[_z13]="".join(el[_z12])
 p.StartElementHandler,p.CharacterDataHandler,p.EndElementHandler=on_s,on_t,on_e;p.Parse(data,True);return els
def prepare_svg_bytes(data):
 raw=data.encode(_z2)if _is(data,_A)else bytes(data)
 if _needs_norm(raw):n=_nsb(raw);return n,_psg(n)
 try:return raw,_psg(raw)
 except xml.parsers.expat.ExpatError:
  n=_nsb(raw);return n,_psg(n)
svg_elements=lambda data:prepare_svg_bytes(data)[1];xml_text=lambda v:_A(v).replace("&","&amp;").replace("<","&lt;").replace(">","&gt;");xml_attr=lambda v:xml_text(v).replace('"',"&quot;").replace("'","&apos;");_el_lbl=lambda el:el[_z1].get("id")or("idx:%d"%el[_z0])
def tag_end(data,start):
 i,n,q=start,_B(data),0
 while i<n:
  b=data[i]
  if q:q=0 if b==q else q
  elif b in(34,39):q=b
  elif b==62:return i+1
  i+=1
 return n
def attr_range(data,el,an):
 tag,i,want=data[el[_z4]:el[_q0]],1,an.encode(_z2);n,ws=_B(tag),b" \t\r\n"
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
  if fd==want:return(el[_z4]+vs,el[_z4]+ve)
  i=ve+1
 return None
def _rdp(els,ps):
 s=_A(ps or"").strip()[5:].strip()if _A(ps or"").strip().startswith("path:")else _A(ps or"").strip()
 if not s:return None
 cur,segs=els[0],[x for x in s.split("/")if x]
 if segs and segs[0].split("#",1)[0].split("[",1)[0].lower()==cur["tag"].lower():segs=segs[1:]
 for seg in segs:
  m=re.match(r"^([A-Za-z_*][A-Za-z0-9_:-]*)(?:#([A-Za-z0-9_.-]+))?(?:\[(\d+)\])?$",seg)
  if not m:return None
  cs=[els[ci]for ci in cur[_q1]if(m.group(1)=="*"or els[ci]["tag"]==m.group(1))and(m.group(2)is None or els[ci][_z1].get("id")==m.group(2))];ix=int(m.group(3))if m.group(3)else 0
  if not(0<=ix<_B(cs)):return None
  cur=cs[ix]
 return cur
def _el_gxy(els,el,ms):
 m=ms[el[_z0]];bb=_bbx(el,m,set())
 if bb:return(bb[0]+0.5*bb[2],bb[1]+0.5*bb[3])
 xs,ys=number_list(el[_z1].get("x")),number_list(el[_z1].get("y"))
 if xs and ys:return _am(m,(xs[0],ys[0]))
 pts=line_points(el,m)
 if pts:return(sum(p[0]for p in pts)/_B(pts),sum(p[1]for p in pts)/_B(pts))
 gbb=_el_gbb(els,el,ms,set());return(gbb[0]+0.5*gbb[2],gbb[1]+0.5*gbb[3])if gbb else None
def _entx(els,el):
 if el[_q1]:
  parts=[];dt=re.sub(r"\s+"," ",el.get(_z13)or"").strip()
  if dt:parts.append(dt)
  for ci in el[_q1]:
   ct=_entx(els,els[ci])
   if ct:parts.append(ct)
  if parts:return re.sub(r"\s+"," "," ".join(parts)).strip()
 return el["text"]
def _stv(op):
 if"to"in op and op["to"]is not None:return _A(op["to"]),None
 if"new"in op and op["new"]is not None:return _A(op["new"]),None
 rt=_A(op.get(_z14)or"").strip()
 if rt and"text"in op and op["text"]is not None:
  if rt.lower()not in("text",_z17)or _A(op.get("old")or"").strip()!="":return _A(op["text"]),None
 return None,"set_text requires 'to' (replacement text)"
def _fte(els,op):
 rt,sel_txt=op.get(_z14),None
 if rt is not None and _A(rt).strip()!="":
  ts=_A(rt).strip()
  if ts.startswith("idx:"):
   try:
    ix=int(ts[4:])
    if 0<=ix<_B(els):return els[ix],None
   except ValueError:pass
   return None,"invalid index %r"%ts
  if ts.startswith("path:"):el=_rdp(els,ts);return(el,None)if el else(None,"no match for %r"%ts)
  hits=[e for e in els if e[_z1].get("id")==ts]
  if hits:return hits[0],None
  if ts.lower()in("text",_z17):
   if _A(op.get("old")or"").strip()!="":sel_txt=_A(op["old"])
   elif _A(op.get("text")or"").strip()!="":sel_txt=_A(op["text"])
  if sel_txt is None:
   w=re.sub(r"\s+"," ",ts).strip()
   if w:
    th=[e for e in els if e["text"]==w and not e[_q1]and e["tag"]in _TEXT_TAGS]
    if _B(th)==1:return th[0],None
    if _B(th)>1:
     if any(op.get(k)is not None for k in("nth","occurrence","near","near_id","group_id","in_group")):sel_txt=ts
     else:return None,"ambiguous text %r (%d matches); use id/idx/nth/occurrence/near_id/group_id"%(ts,_B(th))
   if sel_txt is None:return None,"no element %r"%ts
 if sel_txt is None and op.get("text")is not None and _A(op["text"]).strip()!="":sel_txt=_A(op["text"])
 if sel_txt is not None and _A(sel_txt).strip()!="":
  w=re.sub(r"\s+"," ",_A(sel_txt)).strip();hits=[e for e in els if e["text"]==w and e["tag"]in _TEXT_TAGS];cs=[e for e in hits if not any(els[c]["text"]==w for c in e[_q1])]or hits;gid=op.get("group_id")or op.get("in_group")
  if gid:
   g=next((e for e in els if e[_z1].get("id")==_A(gid)),None)
   if g is None:return None,"group_id %r not found"%gid
   ds=_desc(els,g[_z0]);cs=[e for e in cs if e[_z0]in ds]
  if not cs:return None,"no element with text %r"%w
  nth_raw=op.get("nth")if op.get("nth")is not None else op.get("occurrence")
  if nth_raw is not None:
   try:nth=int(nth_raw)
   except(TypeError,ValueError):return None,"nth/occurrence must be integer"
   return(cs[nth-1],None)if 1<=nth<=_B(cs)else(None,"nth=%d out of 1..%d"%(nth,_B(cs)))
  nid=op.get("near_id")
  if nid is not None and _A(nid).strip()!="":
   ref=next((e for e in els if e[_z1].get("id")==_A(nid).strip()),None)
   if ref is None:return None,"near_id %r not found"%nid
   if _B(cs)>1:
    ms=element_transforms(els);pt=_el_gxy(els,ref,ms)
    if pt is None:return None,"near_id %r has no coordinates"%nid
    sc=_C(((_dist(xy,pt),e)for e in cs for xy in(_el_gxy(els,e,ms),)if xy),key=lambda x:x[0])
    if sc:return sc[0][1],None
  if op.get("near")is not None and _B(cs)>1:
   pt,err=_parse_xy(op["near"],"near")
   if err:return None,err
   ms=element_transforms(els);sc=_C(((_dist(xy,pt),e)for e in cs for xy in(_el_gxy(els,e,ms),)if xy),key=lambda x:x[0])
   if sc:return sc[0][1],None
  if _B(cs)>1 and _B(set(e[_q4]for e in cs))>1:return None,"ambiguous text %r (%d matches); specify nth/occurrence, near_id, or group_id"%(w,_B(cs))
  cs.sort(key=lambda e:(_B(e[_q1]),-e[_z0]));return cs[0],None
 return None,"needs target or text"
find_target=lambda els,op:_fte(els,op)[0];_raw_ent_err=lambda oid,txt:(lambda m:"%s: text %r contains raw XML entity %r; write literal %r"%(oid,txt,m.group(0),html.unescape(m.group(0)))if m else None)(_RAW_ENT.search(txt))
_chk_attr=lambda nm,val:("event attr %r forbidden"%nm)if _A(nm or"").strip().lower().startswith("on")else(("javascript: URL in %r forbidden"%nm)if re.search(r"javascript\s*:",_A(val or""),flags=re.I)else None)
def build_elem_fragment(op):
 tg=_A(op.get("tag")or"").strip();tl=tg.lower()
 if not tg:raise ValueError("add_elem needs tag")
 if tl==_q7:raise ValueError("add_elem forbids <polygon>; use closed <path d=\"M... L... Z\">")
 if tl in _BAD_TAGS or(tg not in _ADD_TAGS and tl not in _ADD_TAGS):raise ValueError("add_elem forbids <%s>"%tg)
 ats=dict(op.get(_z1)or{})
 if op.get("new_id"):ats["id"]=_A(op["new_id"])
 ap=[]
 for k,v in ats.items():
  ks,vs=_A(k).strip(),(""if v is None else _A(v))
  if not re.match(r"^[A-Za-z_][A-Za-z0-9_.:-]*$",ks):raise ValueError("invalid attr %r"%k)
  err=_chk_attr(ks,vs)
  if err:raise ValueError(err)
  if ks=="id"and not _NCN.match(vs):raise ValueError("invalid id %r"%vs)
  ap.append(' %s="%s"'%(ks,xml_attr(vs)))
 ts=""if op.get("text")is None else _A(op["text"]);ee=_raw_ent_err("add_elem",ts)if ts else None
 if ee:raise ValueError(ee)
 cx="".join(build_elem_fragment(ch)for ch in(op.get(_q1)or()));return"<%s%s/>"%(tg,"".join(ap))if not(ts or cx)else"<%s%s>%s%s</%s>"%(tg,"".join(ap),xml_text(ts),cx,tg)
def _val_frag(oid,frag,rem,bat):
 try:els=_psg(('<g xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">%s</g>'%frag).encode(_z2))
 except Exception as e:return None,"%s: invalid XML fragment (%s)"%(oid,_A(e)[:80])
 nids=set()
 for e in els[1:]:
  tl=e["tag"].lower()
  if tl==_q7:return None,"%s: forbids <polygon>; use closed <path d=\"M... L... Z\">"%oid
  if tl in _BAD_TAGS:return None,"%s: forbids <%s>"%(oid,e["tag"])
  for ak,av in e[_z1].items():
   err=_chk_attr(ak,av)
   if err:return None,_q9%(oid,err)
  eid=e[_z1].get("id")
  if eid:
   if not _NCN.match(eid):return None,"%s: invalid id %r"%(oid,eid)
   if eid in rem or eid in bat or eid in nids:return None,"%s: duplicate id %r already exists"%(oid,eid)
   nids.add(eid)
 return nids,None
_mk_id=lambda val:(lambda m:m.group(1)if m else None)(re.search(r"url\(\s*['\"]?#([^'\")\s]+)['\"]?\s*\)",_A(val or""),flags=re.I))
def _mko(mel):
 if mel is None:return"auto",None
 r=(mel[_z1].get("orient")or"").strip().lower()
 if not r:return"angle",0.0
 if r in("auto","auto-start-reverse"):return r,None
 try:return"angle",_hue(r)
 except ValueError:return"angle",0.0
def _mk_dir(mel,els):
 if mel is None:return None
 st=[(c,(1.0,0.0,0.0,1.0,0.0,0.0))for c in reversed(mel[_q1])]
 while st:
  ci,pm=st.pop();ch=els[ci];cm=_mmul(pm,parse_transform(ch[_z1].get(_z5)));t=ch["tag"]
  if t=="g":st.extend((g,cm)for g in reversed(ch[_q1]));continue
  pts,ov=(line_points(ch),False)if t==_q7 else((line_points(ch),True)if t==_q3 else((_clp(ch),False)if t=="path"else(None,False)))
  if t=="path"and not pts:pts,ov=line_points(ch),True
  if not pts:continue
  tp=[_am(cm,p)for p in pts]
  if _B(tp)>=2 and _dist(tp[0],tp[-1])<1e-6:tp,ov=tp[:-1],False
  if ov and _B(tp)==3:
   d1,d2=_dist(tp[1],tp[0]),_dist(tp[1],tp[2])
   if max(d1,d2)>1e-6 and abs(d1-d2)<=0.25*max(d1,d2):
    u=_uv(tp[1][0]-0.5*(tp[0][0]+tp[2][0]),tp[1][1]-0.5*(tp[0][1]+tp[2][1]))
    if u:return u
   continue
  if _B(tp)in(3,4):
   xs,ys=[p[0]for p in tp],[p[1]for p in tp];sp=max(max(xs)-min(xs),max(ys)-min(ys))
   if sp<=1e-9:continue
   sc=(10.0/sp)if sp<2.0 else 1.0;tip,bm,_=_dtp([(p[0]*sc,p[1]*sc)for p in tp])
   if tip and bm and _uv(tip[0]-bm[0],tip[1]-bm[1]):return _uv(tip[0]-bm[0],tip[1]-bm[1])
   if _B(tp)==3:
    for ti,b1,b2 in((0,1,2),(1,0,2),(2,0,1)):
     if abs(tp[b1][0]-tp[b2][0])<=1e-3*sp and abs(tp[ti][0]-tp[b1][0])>1e-3*sp:
      u=_uv(tp[ti][0]-0.5*(tp[b1][0]+tp[b2][0]),tp[ti][1]-0.5*(tp[b1][1]+tp[b2][1]))
      if u:return u
 return None
_mk_back=lambda mel,els:(lambda d:bool(d and d[0]<-0.25))(_mk_dir(mel,els))
def _alloc_id(base,rem,bat):
 st=base if _NCN.match(base)else"marker-rev";cd,n=st,2
 while cd in rem or cd in bat:cd,n="%s%d"%(st,n),n+1
 bat.add(cd);return cd
def _clone_mk(wd,els,mel,cid,nos,rem,bat):
 bs=mel[_z4];mb=wd[bs:mel["end"]];lps=[];cr=(mel[_q0]-bs)-(2 if wd[mel[_q0]-2:mel[_q0]]==b"/>"else 1)
 for an,av in(("id",cid),("orient",nos)):
  sp=attr_range(wd,mel,an);lps.append((sp[0]-bs,sp[1]-bs,xml_attr(av).encode(_z2))if sp else(cr,cr,(' %s="%s"'%(an,xml_attr(av))).encode(_z2)))
 for di in _C(_desc(els,mel[_z0])):
  if di!=mel[_z0]and els[di][_z1].get("id"):
   sp=attr_range(wd,els[di],"id")
   if sp:lps.append((sp[0]-bs,sp[1]-bs,xml_attr(_alloc_id(els[di][_z1]["id"]+"-rev",rem,bat)).encode(_z2)))
 lps.sort(key=lambda p:(p[0],p[1]));out,pos=bytearray(),0
 for b,e,r in lps:out+=mb[pos:b]+r;pos=e
 return bytes(out+mb[pos:])
def _eep(bb,p0,p1,tol=2.0):
 if p0 is None or p1 is None or bb[2]<=7.0 or bb[3]<=7.0:return False
 bx,by,bw,bh=bb
 if not(bx-tol<=p0[0]<=bx+bw+tol and by-tol<=p0[1]<=by+bh+tol and bx-tol<=p1[0]<=bx+bw+tol and by-tol<=p1[1]<=by+bh+tol):return False
 return bx+1.0<=0.5*(p0[0]+p1[0])<=bx+bw-1.0 and by+1.0<=0.5*(p0[1]+p1[1])<=by+bh-1.0
def _head_tb(hi,fb=None):
 if hi["tip"]and hi[_q8]:return hi["tip"],hi[_q8],(hi.get("notch")or hi[_q8])
 pts,(cx,cy)=hi["pts"],hi[_z15];ti=max(range(_B(pts)),key=lambda i:(pts[i][0]-cx)*fb[0]+(pts[i][1]-cy)*fb[1])if fb else 0;ot=[pts[i]for i in range(_B(pts))if i!=ti];bm=(sum(p[0]for p in ot)/_B(ot),sum(p[1]for p in ot)/_B(ot));return pts[ti],bm,bm
def _xform_head(hel,hi,ttip,tdir,hm,fb=None):
 inv=_minv(hm)
 if inv is None:return None,None,"singular transform on arrowhead %r"%_el_lbl(hel)
 ot,ob,_=_head_tb(hi,fb);od,nd=_uv(ot[0]-ob[0],ot[1]-ob[1]),_uv(tdir[0],tdir[1])
 if not od or not nd:return None,None,"degenerate direction on %r"%_el_lbl(hel)
 cs,sn=od[0]*nd[0]+od[1]*nd[1],od[0]*nd[1]-od[1]*nd[0];nl=[_am(inv,(ttip[0]+cs*(x-ot[0])-sn*(y-ot[1]),ttip[1]+sn*(x-ot[0])+cs*(y-ot[1])))for x,y in hi["pts"]]
 if hel["tag"]==_q7:return _z11," ".join(_fpt(p)for p in nl),None
 return"d"," ".join(["M"+_fpt(nl[0])]+["L"+_fpt(p)for p in nl[1:]]+["Z"]),None
def _parse_xy(val,fld):
 if _is(val,(list,tuple))and _B(val)==2:
  try:
   x,y=_Y(val[0]),_Y(val[1])
   if math.isfinite(x)and math.isfinite(y):return(x,y),None
  except(TypeError,ValueError):pass
  return None,"%s must contain two finite numbers"%fld
 if _is(val,_A):
  ns=number_list(val)
  if _B(ns)==2 and all(math.isfinite(v)for v in ns):return(ns[0],ns[1]),None
 return None,"%s must be [x, y] or 'x,y'"%fld
def _ies(el):
 if el is None:return None
 ports=getattr(tf_core,"SYMBOL_PORTS",None)or{};sw=getattr(tf_core,"SYMBOL_WORDS",None)or();a=el[_z1];ds=(a.get("data-symbol")or"").strip().lower()
 if ds in ports:return ds
 hay=" ".join((a.get("id")or"",a.get("class")or"",el.get("text")or"")).lower()
 for sym in _C(ports):
  if sym in hay:return sym
 for sym,ws in(sw.items()if _is(sw,dict)else sw):
  if sym in ports and any(w and _A(w).lower()in hay for w in ws):return sym
 return None
def _rpt(bb,ps,el=None,other=None):
 bx,by,bw,bh=bb
 if ps is None or _A(ps).strip()=="":
  if other is not None:
   sd,pt=min((("left",(bx,by+0.5*bh)),("right",(bx+bw,by+0.5*bh)),("top",(bx+0.5*bw,by)),("bottom",(bx+0.5*bw,by+bh))),key=lambda it:_dist(it[1],other));return pt,sd,None
  return(bx+0.5*bw,by+0.5*bh),_z15,None
 s,fr=_A(ps).strip().lower(),0.5
 if":"in s:
  bs,fs=s.split(":",1);bs=bs.strip()
  try:fr=_Y(fs.strip())
  except ValueError:return None,None,"invalid port fraction in %r"%ps
  if not math.isfinite(fr)or fr<0.0 or fr>1.0:return None,None,"port fraction out of 0..1"
 else:bs=s
 bs={"n":"top","s":"bottom","e":"right","w":"left"}.get(bs,bs);nk=re.sub(r"[\s-]+","_",bs);sp=lambda sn:{"left":(bx,by+bh*fr),"right":(bx+bw,by+bh*fr),"top":(bx+bw*fr,by),"bottom":(bx+bw*fr,by+bh),_z15:(bx+0.5*bw,by+0.5*bh)}.get(sn);pt=sp(bs)
 if pt is not None:return pt,bs,None
 ports=getattr(tf_core,"SYMBOL_PORTS",None)or{};sh=_ies(el)
 for sym in(([sh]if sh else[])+_C(ports)):
  spec=ports.get(sym,{}).get(nk)
  if spec is not None:
   sd=spec[0]if _is(spec,(list,tuple))else spec;pt=sp(sd)
   if pt is not None:return pt,sd,None
 if nk in("in","inlet"):return sp("left"),"left",None
 if nk in("out","outlet"):return sp("right"),"right",None
 return None,None,"unknown port %r"%ps
def _spe(segs,np0,np1,ortho=False,allow_curved=True):
 di=[i for i,s in enumerate(segs)if s[0]in("L","C","Q","A")]
 if not di:return False
 ch,sq=False,(_B(di)==1 and segs[di[0]][0]=="Q"and np0 is not None and np1 is not None);dx0=(np0[0]-segs[di[0]][1][0])if np0 is not None else 0.0;dy0=(np0[1]-segs[di[0]][1][1])if np0 is not None else 0.0
 if np0 is not None:
  fi=di[0];s0=segs[fi];ok=False
  if s0[0]=="L":
   if ortho and _B(di)>=2 and segs[di[1]][0]=="L":
    sh,sv=abs(s0[1][1]-s0[2][1])<=1.5,abs(s0[1][0]-s0[2][0])<=1.5;s0[2]=segs[di[1]][1]=(s0[2][0],np0[1])if(sh and not sv)else((np0[0],s0[2][1])if(sv and not sh)else s0[2])
   s0[1],ok=np0,True
  elif allow_curved:
   if s0[0]=="C":s0[1],s0[2],ok=np0,(s0[2][0]+dx0,s0[2][1]+dy0),True
   elif s0[0]=="Q":
    s0[1],ok=np0,True
    if(not sq)and(ortho or _B(di)>=2):s0[2]=(s0[2][0]+dx0,s0[2][1]+dy0)
   elif s0[0]=="A":s0[1],ok=np0,True
  if ok:
   ch=True
   if fi>0 and segs[fi-1][0]=="M":segs[fi-1][1]=np0
 if np1 is not None:
  sn=segs[di[-1]]
  if sn[0]=="L":
   if ortho and _B(di)>=2 and segs[di[-2]][0]=="L":
    eh,ev=abs(sn[1][1]-sn[2][1])<=1.5,abs(sn[1][0]-sn[2][0])<=1.5;sn[1]=segs[di[-2]][2]=(sn[1][0],np1[1])if(eh and not ev)else((np1[0],sn[1][1])if(ev and not eh)else sn[1])
   sn[2],ch=np1,True
  elif allow_curved:
   dx1,dy1=np1[0]-sn[-1][0],np1[1]-sn[-1][1]
   if sn[0]=="C":sn[3],sn[4],ch=(sn[3][0]+dx1,sn[3][1]+dy1),np1,True
   elif sn[0]=="Q":
    if sq or ortho or _B(di)>=2:sn[2]=(sn[2][0]+(0.5*(dx0+dx1)if sq else dx1),sn[2][1]+(0.5*(dy0+dy1)if sq else dy1))
    sn[3],ch=np1,True
   elif sn[0]=="A":sn[7],ch=np1,True
 return ch
def _rwl(tg,nf,nt,mf,mt,km):
 t=tg["tag"]
 if t=="line":
  p0=nf if mf else(_fn(tg[_z1].get("x1")),_fn(tg[_z1].get("y1")));p1=nt if mt else(_fn(tg[_z1].get("x2")),_fn(tg[_z1].get("y2")));up={}
  if mf:up["x1"],up["y1"]=_fnum(p0[0]),_fnum(p0[1])
  if mt:up["x2"],up["y2"]=_fnum(p1[0]),_fnum(p1[1])
  return up,(p0,_uv(p0[0]-p1[0],p0[1]-p1[1]),p1,_uv(p1[0]-p0[0],p1[1]-p0[1])),None
 if t==_q3:
  og=line_points(tg)
  if _B(og)<2:return None,None,"polyline has < 2 points"
  p0,p1=(nf if mf else og[0]),(nt if mt else og[-1]);pts=[p0,p1]if(not km or _B(og)==2)else list(og)
  if km and _B(og)>2:
   if mf:
    sh,sv=abs(og[0][1]-og[1][1])<=1.5,abs(og[0][0]-og[1][0])<=1.5;pts[1]=(pts[1][0],p0[1])if(sh and not sv)else((p0[0],pts[1][1])if(sv and not sh)else pts[1]);pts[0]=p0
   if mt:
    eh,ev=abs(og[-1][1]-og[-2][1])<=1.5,abs(og[-1][0]-og[-2][0])<=1.5;pts[-2]=(pts[-2][0],p1[1])if(eh and not ev)else((p1[0],pts[-2][1])if(ev and not eh)else pts[-2]);pts[-1]=p1
  return{_z11:" ".join(_fpt(p)for p in pts)},(pts[0],_out_u(pts,False),pts[-1],_out_u(pts,True)),None
 if t=="path":
  subs=_ssb(normalize_path_segments(tg[_z1].get("d","")))
  if _B(subs)!=1:return None,None,"rewire requires single-subpath <path>"
  if any(s[0]=="Z"for s in subs[0]):return None,None,"rewire cannot modify closed <path Z>"
  segs=[list(s)for s in subs[0]];dr=[s for s in segs if s[0]in("L","C","Q","A")]
  if not dr:return None,None,"path has no drawable segments"
  if not km:nd=_ssg([("M",nf if mf else dr[0][1]),("L",nf if mf else dr[0][1],nt if mt else dr[-1][-1])])
  else:
   _spe(segs,nf if mf else None,nt if mt else None,ortho=True,allow_curved=True);nd=_ssg([tuple(s)for s in segs])
  return{"d":nd},path_end_tangents({"tag":"path",_z1:{"d":nd}}),None
 return None,None,"cannot rewire <%s>"%t
def _ist(tg,ae):
 if tg["tag"]in("line",_q3):return True
 if tg["tag"]=="path":
  sg=[s for s in normalize_path_segments(tg[_z1].get("d",""))if s[0]in("L","C","Q","A")];return bool(sg and(sg[-1]if ae else sg[0])[0]=="L")
 return False
def _rep_ends(tg,np0,np1,allow_curved=False):
 t=tg["tag"]
 if t=="line":
  o={}
  if np0 is not None:o["x1"],o["y1"]=_fnum(np0[0]),_fnum(np0[1])
  if np1 is not None:o["x2"],o["y2"]=_fnum(np1[0]),_fnum(np1[1])
  return o
 if t==_q3:
  pts=list(line_points(tg))
  if _B(pts)<2:return{}
  if np0 is not None:pts[0]=np0
  if np1 is not None:pts[-1]=np1
  return{_z11:" ".join(_fpt(p)for p in pts)}
 if t=="path":
  segs=[list(s)for s in normalize_path_segments(tg[_z1].get("d",""))];return{"d":_ssg([tuple(s)for s in segs])}if _spe(segs,np0,np1,ortho=False,allow_curved=allow_curved)else{}
 return{}
def _desc(els,ri):
 o,st=set([ri]),list(els[ri][_q1])
 while st:
  c=st.pop()
  if c not in o:o.add(c);st.extend(els[c][_q1])
 return o
def patch_svg_raw(data,ops,file_key=None):
 del file_key;raw=data.encode(_z2)if _is(data,_A)else bytes(data)
 try:wd,els=prepare_svg_bytes(raw)
 except Exception as e:return data,[],["the supplied SVG does not parse (%s)"%_A(e)[:120]]
 if not els:return data,[],["the supplied SVG contains no elements"]
 cr,ind,ms=parse_svg_css(els),_idf(els),element_transforms(els);phs=_phd(els,ms,ind,cr);pby={p[_z0]:p for p in phs};api=set(pby);ops_l=[o for o in(ops or())if _is(o,dict)];oic,del_ix={},set()
 for e in els:
  eid=e[_z1].get("id")
  if eid:oic[eid]=oic.get(eid,0)+1
 for op in ops_l:
  if _A(op.get("do","")).lower()=="delete":
   dt,de=_fte(els,op)
   if dt is not None and de is None and dt[_q4]is not None:del_ix.update(_desc(els,dt[_z0]))
 dic={}
 for di in del_ix:
  eid=els[di][_z1].get("id")
  if eid:dic[eid]=dic.get(eid,0)+1
 rem_ids,bat_ids=set(k for k,c in oic.items()if c-dic.get(k,0)>0),set();patches,chgs,probs=[],[],[];mk_touch,ptouch,prev_s,cloned_mk,rw_chk={},{},set(),{},[];sed,sc_ins,tat={},{},set()
 def est(el):
  ix=el[_z0]
  if ix not in sed:sed[ix]={"el":el,"bp":parse_style(el[_z1].get(_z3)),"up":[],"er":None,"ec":0}
  return sed[ix]
 def qxml(el,an,av,oid,lbl):
  k=(el[_z0],an)
  if k in tat:probs.append(_z10%(oid,an,lbl));return False
  tat.add(k);sp=attr_range(wd,el,an)
  if sp:patches.append((sp[0],sp[1],xml_attr(av).encode(_z2)))
  else:
   cl=el[_q0]-(2 if wd[el[_q0]-2:el[_q0]]==b"/>"else 1);patches.append((cl,cl,(' %s="%s"'%(an,xml_attr(av))).encode(_z2)))
  return True
 def qcss(el,an,av,oid,lbl,imap,cm,ohm,fstyle=False,fimp=False):
  nl=an.lower();icp=nl in CSS_PRESENTATION_PROPS;ci=bool(cm.get(nl)and cm[nl][1])if icp else False
  if icp and(fstyle or nl in imap or nl in cm or(nl in _MPROPS and ohm)or el[_z0]in sed):
   cv,ui=_spi(av);ni=(ci or fimp)and not ui and cv!="";st=est(el);st["up"].append((nl,(cv+" !important")if ni else av));st["er"]=None;sp=attr_range(wd,el,an)
   if sp:
    k=(el[_z0],an)
    if k in tat:probs.append(_z10%(oid,an,lbl));return False,False
    tat.add(k);patches.append((sp[0],sp[1],xml_attr(cv).encode(_z2)))
   return True,ni or ui
  return qxml(el,an,_spi(av)[0]if icp else av,oid,lbl),False
 fmk=lambda mid:next((e for e in els if e["tag"]=="marker"and e[_z1].get("id")==mid),None)if mid else None
 def ensure_clone(mid,nos):
  ky=(mid,nos)
  if ky in cloned_mk:return cloned_mk[ky]
  mel=fmk(mid)
  if mel is None:return None
  cid=_alloc_id(mid+"-rev",rem_ids,bat_ids);patches.append((mel["end"],mel["end"],b"\n"+_clone_mk(wd,els,mel,cid,nos,rem_ids,bat_ids)));cloned_mk[ky]=cid;return cid
 rmk=lambda ix,oid,fm=False,ir=False:mk_touch.setdefault(ix,[]).append((oid,bool(fm),bool(ir)))
 def rchg(el_id,chg,bef,aft,why,**kw):
  chgs.append(dict(element=el_id,change=chg,before=bef,after=aft,reason=why,**kw))
 for op in ops_l:
  oid=op.get("id")or"svgop";do=_A(op.get("do","")).lower();why=op.get("why");is_ins=do in("insert","insert_before","add_elem");tg,te=(els[0],None)if do=="resize_canvas"else((None,None)if is_ins else _fte(els,op));lbl=op.get(_z14)or op.get("text")or"root"
  if not is_ins and tg is None:probs.append(_q9%(oid,te or"no element %r"%lbl));continue
  old=op.get("old")
  if do=="set_text":
   if tg["tag"]not in _TEXT_TAGS:probs.append("%s: set_text invalid tag <%s>"%(oid,tg["tag"]));continue
   if tg[_q1]:
    inn=[els[i]for i in tg[_q1]if els[i]["tag"]in(_z17,"flowSpan")]
    if _B(tg[_q1])==1 and _B(inn)==1 and not inn[0][_q1]and not(tg.get(_z13)or"").strip():tg=inn[0]
    else:probs.append("%s: %r has %d child elements; target tspan by id or text"%(oid,lbl,_B(tg[_q1])));continue
   if old is not None and re.sub(r"\s+"," ",_A(old)).strip()!=tg["text"]:probs.append("%s: text %r is not the expected old value %r"%(oid,tg["text"],old));continue
   tt,terr=_stv(op)
   if terr:probs.append(_q9%(oid,terr));continue
   ee=_raw_ent_err(oid,tt)
   if ee:probs.append(ee);continue
   tt_norm=tt.replace("\r\n","\n").replace("\r","\n")
   if"\n"in tt_norm:
    ox=tg[_z1].get("x")
    if ox in(None,"")and tg[_q4]is not None:ox=els[tg[_q4]][_z1].get("x")
    ox="0"if ox in(None,"")else _A(ox);inner="".join('<tspan x="%s" dy="%s">%s</tspan>'%(xml_attr(ox),"0"if i==0 else"1.2em",xml_text(ln))for i,ln in enumerate(tt_norm.split("\n")))
   else:inner=xml_text(tt)
   if tg[_q6]==tg[_q0]and wd[tg[_q0]-2:tg[_q0]]==b"/>":patches.append((tg[_q0]-2,tg[_q0],(">"+inner+"</"+(tg.get("raw_tag")or tg["tag"])+">").encode(_z2)))
   else:patches.append((tg[_q0],tg[_q6],inner.encode(_z2)))
   rchg(_el_lbl(tg),"text",tg["text"],tt,why)
  elif do in("set_attr",_z6,"resize_canvas"):
   if do==_z6:
    sets=next((op[k]for k in("styles","props",_z1,_z3)if _is(op.get(k),dict)),None)
    if sets is None:
     if _is(op.get(_z3),_A)and":"in op[_z3]:sets=dict(parse_style(op[_z3]))
     elif op.get("prop")or op.get("attr"):sets={op.get("prop")or op.get("attr"):op.get("to","")}
     elif _is(op.get("to"),_A)and":"in op["to"]:sets=dict(parse_style(op["to"]))
     else:probs.append("%s: set_style needs prop/to"%oid);continue
   elif _is(op.get(_z1),dict):sets=op[_z1]
   elif op.get("attr")and("to"in op):sets={op["attr"]:op["to"]}
   else:probs.append("%s: %s needs attr and to"%(oid,do));continue
   imap,cm=style_dict(tg[_z1].get(_z3)),css_meta_for(tg,cr,els);ohm,fm,fimp=any(m in imap for m in _MPROPS),bool(op.get("force_marker")),bool(op.get("important"))
   for nm,val in sets.items():
    if not nm:probs.append("%s: empty attr"%oid);continue
    ns,nl,vs=_A(nm),_A(nm).lower(),(""if val is None else _A(val));se=_chk_attr(ns,vs)
    if se:probs.append(_q9%(oid,se));continue
    if nl==_z3 and do!=_z6:
     cur=tg[_z1].get(_z3)
     if old is not None and _B(sets)==1 and _A(old)!=_A(cur)and not(cur is None and _A(old)==""):probs.append("%s: style %r is not the expected old value %r"%(oid,cur,old));continue
     st=est(tg);st["ec"]+=1
     if st["ec"]>1:probs.append("%s: duplicate style on %r"%(oid,lbl));continue
     st["bp"],st["up"],st["er"]=parse_style(vs),[],vs
     if effective_markers(tg,cr,els)or("marker-"in vs.lower()):rmk(tg[_z0],oid,fm)
     rchg(_el_lbl(tg),"attribute style",cur,vs,why);continue
    icp=nl in CSS_PRESENTATION_PROPS;ef=(_emk(tg,nl,cmeta=cm)or tg[_z1].get(ns))if nl in(_q2,"marker-mid",_q5)else(_ecs(tg,ns,imap,cm)if icp else tg[_z1].get(ns))
    if old is not None and _B(sets)==1:
     if icp:
      on=normalize_css_value(nl,old);ok_o=any(c is not None and normalize_css_value(nl,c)==on for c in(ef,imap.get(nl),cm.get(nl,(None,))[0],tg[_z1].get(ns)))or(ef is None and _A(old).strip()=="")
     else:ok_o=(_A(old)==_A(ef))or(ef is None and _A(old)=="")
     if not ok_o:probs.append("%s: %s of %r is %r, not the expected old value %r"%(oid,ns,lbl,ef,old));continue
    if nl in _MPROPS:rmk(tg[_z0],oid,fm)
    if nl in _LGEOM and tg[_z0]in api:ptouch[tg[_z0]]=oid
    okq,ui=qcss(tg,ns,vs,oid,lbl,imap,cm,ohm,fstyle=(do==_z6),fimp=fimp)
    if not okq:continue
    rchg(_el_lbl(tg),("style "if do==_z6 else"attribute ")+ns+(" (!important)"if ui else""),ef,vs,why)
  elif do=="move":
   try:dx,dy=_Y(op.get("dx",0)),_Y(op.get("dy",0))
   except(TypeError,ValueError):probs.append("%s: invalid dx/dy"%oid);continue
   if not(math.isfinite(dx)and math.isfinite(dy)):probs.append("%s: invalid dx/dy"%oid);continue
   cur=tg[_z1].get(_z5);val=("translate(%g %g)"%(dx,dy))+((" "+cur)if cur else"")
   if not qxml(tg,_z5,val,oid,lbl):continue
   if tg[_z0]in api:ptouch[tg[_z0]]=oid
   rchg(_el_lbl(tg),"moved",cur,val,why)
  elif do=="delete":
   if tg[_q4]is None:probs.append("%s: cannot delete root"%oid);continue
   patches.append((tg[_z4],tg["end"],b""));rchg(_el_lbl(tg),"deleted",tg["tag"],None,why)
  elif is_ins:
   try:frag=build_elem_fragment(op)if do=="add_elem"else _A(op.get("svg")or"")
   except ValueError as e:probs.append(_q9%(oid,e));continue
   if not frag.strip():probs.append("%s: %s needs non-empty svg='<elem .../>' (anchor via into/before/after)"%(oid,do));continue
   fids,fe=_val_frag(oid,frag,rem_ids,bat_ids)
   if fe:probs.append(fe);continue
   ar=op.get("into")or op.get(_q4)or op.get("before")or op.get("after")
   if ar:
    anc,ae=_fte(els,{_z14:ar})
    if anc is None:probs.append("%s: anchor %r not found (%s)"%(oid,ar,ae));continue
   else:anc=els[0]
   fb=frag.encode(_z2)
   if do=="insert_before"or op.get("before"):patches.append((anc[_z4],anc[_z4],fb))
   elif op.get("after"):patches.append((anc["end"],anc["end"],fb))
   elif anc[_q6]==anc[_q0]and wd[anc[_q0]-2:anc[_q0]]==b"/>":sc_ins.setdefault(anc[_z0],[]).append(fb)
   else:patches.append((anc[_q6],anc[_q6],fb))
   bat_ids.update(fids);rchg(_C(fids)[0]if fids else(op.get("new_id")or ar or"root"),"inserted"if do=="insert"else do,None,frag[:120],why)
  elif do=="reverse_arrow":
   if tg[_z0]in pby:
    ow=next((c for c in els if c[_z0]not in ind and c["tag"]in("line",_q3,"path")and c[_z0]not in api
    and any(ph[_z0]==tg[_z0]for _,ph in _lpm(line_points(c,ms[c[_z0]]),[pby[tg[_z0]]],path_end_tangents(c,ms[c[_z0]])))),None)
    if ow is None:probs.append("%s: arrowhead %r unattached"%(oid,lbl));continue
    tg,lbl=ow,_el_lbl(ow)
   if tg["tag"]not in("line",_q3,"path"):probs.append("%s: reverse_arrow requires line/polyline/path"%oid);continue
   imap,cm=style_dict(tg[_z1].get(_z3)),css_meta_for(tg,cr,els);ohm=any(m in imap for m in _MPROPS);ms_v,me_v=_emk(tg,_q2,cmeta=cm),_emk(tg,_q5,cmeta=cm);hs,he=("url("in ms_v.lower()),("url("in me_v.lower());lm=ms[tg[_z0]];tgs=path_end_tangents(tg,lm);pms=_lpm(line_points(tg,lm),phs,tgs)
   if hs or he:
    if hs and he:probs.append("%s: %r has both markers"%(oid,lbl));continue
    sp_,dp_,mv=(_q5,_q2,me_v)if he else(_q2,_q5,ms_v);mid=_mk_id(mv);mel=fmk(mid);ok,oa=_mko(mel);bk=_mk_back(mel,els)if mel else False
    if(ok=="auto-start-reverse"and not bk)or(ok=="auto"and((hs and not bk)or(he and bk))):
     if qcss(tg,sp_,"none",oid,lbl,imap,cm,ohm)[0]and qcss(tg,dp_,mv,oid,lbl,imap,cm,ohm)[0]:rmk(tg[_z0],oid,False,True);rchg(_el_lbl(tg),"reverse_arrow (%s->%s)"%(sp_,dp_),mv,dp_+":"+mv,why)
    elif ok=="angle"and oa is not None:
     tu=(tgs[1]if dp_==_q2 else tgs[3])if tgs else None;ld=_mk_dir(mel,els)or(1.0,0.0);nd=(math.degrees(math.atan2(tu[1],tu[0]))-math.degrees(math.atan2(ld[1],ld[0])))%360.0 if tu else(oa+180.0)%360.0
     cid=ensure_clone(mid,_fnum(nd));nmv=("url(#%s)"%cid)if cid else mv
     if qcss(tg,sp_,"none",oid,lbl,imap,cm,ohm)[0]and qcss(tg,dp_,nmv,oid,lbl,imap,cm,ohm)[0]:rmk(tg[_z0],oid,False,True);rchg(_el_lbl(tg),"reverse_arrow (clone %s)"%nmv,mv,nmv,why)
    else:
     if tg["tag"]=="line":a=tg[_z1];okg=all(qxml(tg,k,a.get(s,"0"),oid,lbl)for k,s in(("x1","x2"),("y1","y2"),("x2","x1"),("y2","y1")))
     elif tg["tag"]==_q3:okg=qxml(tg,_z11,reverse_polyline_points(tg[_z1].get(_z11,"")),oid,lbl)
     else:rd=reverse_path_d(tg[_z1].get("d",""));okg=qxml(tg,"d",rd,oid,lbl)if rd else False
     if not okg:probs.append("%s: could not reverse %r"%(oid,lbl));continue
     rmk(tg[_z0],oid,False,True);rchg(_el_lbl(tg),"reverse_arrow (geometry)",sp_,"reversed",why)
   elif pms:
    kd,ph=pms[0];hel=els[ph[_z0]];hm=ms[hel[_z0]]
    if tgs is None or None in tgs:probs.append("%s: no tangents on %r"%(oid,lbl));continue
    p0,u0,p1,u1=tgs;oe=(kd==_z16);ot,ob,_=_head_tb(ph,u1 if oe else u0);ttip,tdir=(p0,u0)if oe else(p1,u1);an,av,err=_xform_head(hel,ph,ttip,tdir,hm,u1 if oe else u0)
    if err:probs.append(_q9%(oid,err));continue
    if not qxml(hel,an,av,oid,_el_lbl(hel)):continue
    ptouch[hel[_z0]]=oid;prev_s.add(hel[_z0]);hl,inv_l=_dist(ot,ob),_minv(lm)
    if inv_l is not None and hl>0.5:
     tr=min(0.35*hl,3.0);vg=_dist(p1 if oe else p0,ot);nl0=_am(inv_l,(p0[0]-u0[0]*tr,p0[1]-u0[1]*tr))if(oe and _ist(tg,False))else(_am(inv_l,ot)if((not oe)and vg>=1.0)else None);nl1=_am(inv_l,ot)if(oe and vg>=1.0)else(_am(inv_l,(p1[0]-u1[0]*tr,p1[1]-u1[1]*tr))if((not oe)and _ist(tg,True))else None)
     for uk,uv_ in _rep_ends(tg,nl0,nl1,allow_curved=True).items():qxml(tg,uk,uv_,oid,lbl)
    rchg(_el_lbl(tg),"reverse_arrow (manual head %s)"%_el_lbl(hel),kd,_q10 if oe else _z16,why)
   else:probs.append("%s: %r has no detectable arrowhead to reverse"%(oid,lbl))
  elif do=="rewire":
   if tg["tag"]not in("line",_q3,"path"):probs.append("%s: rewire requires line/polyline/path"%oid);continue
   lm=ms[tg[_z0]];inv_l=_minv(lm);tgs=path_end_tangents(tg,lm)
   if inv_l is None or tgs is None:probs.append("%s: cannot inspect %r"%(oid,lbl));continue
   op0,_,op1,_=tgs;mf=mt=False;nfg,ntg=op0,op1;skb=set()
   def _end(bk,pk,xk,opp):
    if op.get(xk)is not None:return _parse_xy(op[xk],xk)
    bval=op.get(bk)or op.get(bk.replace("_box","_target"));bx,_=_fte(els,{_z14:bval})
    if bx is None:return None,"%s %r not found"%(bk,bval)
    skb.update(_desc(els,bx[_z0]));bb=_el_gbb(els,bx,ms,api)
    if bb is None:return None,"no bbox for %s %r"%(bk,bval)
    return _rpt(bb,op.get(pk),bx,opp)[0::2]
   if op.get("from_box")or op.get("from_target")or op.get("from_xy")is not None:
    mf=True;nfg,pe=_end("from_box","from_port","from_xy",op1)
    if pe:probs.append(_q9%(oid,pe));continue
   if op.get("to_box")or op.get("to_target")or op.get("to_xy")is not None:
    mt=True;ntg,pe=_end("to_box","to_port","to_xy",nfg if mf else op0)
    if pe:probs.append(_q9%(oid,pe));continue
   if not(mf or mt):probs.append("%s: rewire needs target plus to_box/to_xy or from_box/from_xy"%oid);continue
   up,ntgs,re_=_rwl(tg,_am(inv_l,nfg),_am(inv_l,ntg),mf,mt,bool(op.get("keep_midpoints",True)))
   if re_:probs.append(_q9%(oid,re_));continue
   if not all(qxml(tg,uk,uv_,oid,lbl)for uk,uv_ in up.items()):continue
   af,at_=(_am(lm,ntgs[0]),_am(lm,ntgs[2]))if ntgs else(nfg,ntg);proof={}
   if mf:proof["target_from"],proof["actual_from"],proof["err_from_px"]=[_D(nfg[0],2),_D(nfg[1],2)],[_D(af[0],2),_D(af[1],2)],_D(_dist(nfg,af),3)
   if mt:proof["target_to"],proof["actual_to"],proof["err_to_px"]=[_D(ntg[0],2),_D(ntg[1],2)],[_D(at_[0],2),_D(at_[1],2)],_D(_dist(ntg,at_),3)
   rw_chk.append((tg[_z0],oid,mf,mt,nfg,ntg,skb));rchg(_el_lbl(tg),"rewire","(%s)->(%s)"%(_fpt(op0),_fpt(op1)),"(%s)->(%s)"%(_fpt(af),_fpt(at_)),why,endpoint_proof=proof)
  else:probs.append("%s: unknown svgop do=%r"%(oid,do))
 if probs:return data,[],probs
 for ix in _C(sed):
  st=sed[ix];el=st["el"];ns=st["er"]if(st["er"]is not None and not st["up"])else format_style(st["bp"],st["up"]);sp=attr_range(wd,el,_z3)
  if sp:patches.append((sp[0],sp[1],xml_attr(ns).encode(_z2)))
  else:
   cl=el[_q0]-(2 if wd[el[_q0]-2:el[_q0]]==b"/>"else 1);patches.append((cl,cl,(' style="%s"'%xml_attr(ns)).encode(_z2)))
 for ix,frs in sc_ins.items():
  el=els[ix];rt=el.get("raw_tag")or el["tag"];patches.append((el[_q0]-2,el[_q0],b">"+b"".join(frs)+("</%s>"%rt).encode(_z2)))
 patches.sort(key=lambda p:(p[0],p[1]))
 for(b1,e1,_),(b2,e2,_)in zip(patches,patches[1:]):
  if b2<e1:return data,[],["overlapping byte edits at %d and %d; combine them"%(b1,b2)]
 out,pos,kept=bytearray(),0,[]
 for b,e,r in patches:out+=wd[pos:b];kept.append(wd[pos:b]);out+=r;pos=e
 out+=wd[pos:];kept.append(wd[pos:]);new=bytes(out)
 if new.count(b"&amp;#")>wd.count(b"&amp;#"):return data,[],["edit introduced double-escaped XML entity &amp;#; write literal Unicode instead"]
 cur=0
 for seg in kept:
  fd=new.find(seg,cur)
  if fd<0:return data,[],["internal: an untouched byte range changed"]
  cur=fd+_B(seg)
 try:after=_psg(new)
 except Exception as e:return data,[],["the edited SVG does not parse (%s)"%_A(e)[:80]]
 re_inserted=set(c.get(_z7)for c in chgs if c.get("change")=="inserted")
 for ch in chgs:
  el=next((e for e in after if e[_z1].get("id")==ch[_z7]),None)
  if ch["change"]=="text":
   exp=re.sub(r"\s+"," ",_A(ch["after"])).strip()
   if el is not None:
    if el["text"]!=exp and _entx(after,el)!=exp:return data,[],["internal: text of %s not found after edit"%ch[_z7]]
   elif not any((e["text"]==exp or _entx(after,e)==exp)for e in after if e["tag"]in _TEXT_TAGS):
    return data,[],["internal: text %r not found after edit"%exp]
  if ch["change"]=="deleted"and el is not None and ch[_z7]not in re_inserted:return data,[],["internal: %s still present after delete"%ch[_z7]]
 if mk_touch or ptouch or rw_chk:
  acr,aind,ams=parse_svg_css(after),_idf(after),element_transforms(after);aphs=_phd(after,ams,aind,acr);aapi=set(p[_z0]for p in aphs);pa=_par(after)
  aboxes=[(el[_z0],el[_z1].get("id")or el["tag"],bb)for el in after if el[_z0]not in aind for bb in(_bbx(el,ams[el[_z0]],aapi),)if bb and bb[2]*bb[3]<=250000 and not(pa and bb[2]*bb[3]>=0.8*pa)]
  def _ma(oel):
   oid_=oel[_z1].get("id")
   if oid_:return next((e for e in after if e[_z1].get("id")==oid_),None)
   ts=oel[_z4]+sum(_B(r)-(e-b)for b,e,r in patches if e<=oel[_z4]);return next((e for e in after if e["tag"]==oel["tag"]and e[_z4]==ts),None)
  for eidx,oinfo in _C(mk_touch.items()):
   orig,pat=els[eidx],_ma(els[eidx])
   if pat is None:continue
   le,amks=_el_lbl(orig),effective_markers(pat,acr,after)
   if effective_markers(orig,cr,els)and not amks and not _lpm(line_points(pat,ams[pat[_z0]]),aphs,path_end_tangents(pat,ams[pat[_z0]])):return data,[],["element %r lost its arrowhead"%le]
   if not any(f for _,f,_ in oinfo):
    tga=path_end_tangents(pat,ams[pat[_z0]])
    for mp in amks:
     mid=_mk_id(_emk(pat,mp,rules=acr,els=after));mel=next((e for e in after if e["tag"]=="marker"and e[_z1].get("id")==mid),None)if mid else None
     if mel is None:continue
     ok,oa=_mko(mel);bk=_mk_back(mel,after)
     if ok=="auto"and((mp==_q2 and not bk)or(mp==_q5 and bk)):return data,[],["element %r has inward-pointing orient='auto' marker %r on %s; use do='reverse_arrow'"%(le,mid,mp)]
     if ok=="angle"and oa is not None and tga is not None:
      uo,ld=(tga[1]if mp==_q2 else tga[3]),(_mk_dir(mel,after)or(1.0,0.0))
      if uo:
       rd=math.radians(oa)
       if(math.cos(rd)*ld[0]-math.sin(rd)*ld[1])*uo[0]+(math.sin(rd)*ld[0]+math.cos(rd)*ld[1])*uo[1]<-0.25:return data,[],["element %r has inward-pointing fixed-orient marker %r on %s; use do='reverse_arrow'"%(le,mid,mp)]
  if ptouch:
   for ol in els:
    if ol[_z0]in ind or ol["tag"]not in("path","line",_q3)or ol[_z0]in api:continue
    mt=[ph for _,ph in _lpm(line_points(ol,ms[ol[_z0]]),phs,path_end_tangents(ol,ms[ol[_z0]]))if ph[_z0]in ptouch];pl=_ma(ol)if mt else None
    if pl is None:continue
    lid,apts,lpts=_el_lbl(ol),line_points(pl,ams[pl[_z0]]),line_points(pl);ahds,amks=_lpm(apts,aphs,path_end_tangents(pl,ams[pl[_z0]])),effective_markers(pl,acr,after);oph=mt[0];oid,pid=ptouch[oph[_z0]],(oph["id"]or("idx:%d"%oph[_z0]));lp0,lp1=(lpts[0],lpts[-1])if _B(lpts)>=2 else((0.0,0.0),(0.0,0.0))
    if not ahds and not amks:return data,[],["%s: polygon %r no longer forms a valid arrowhead at either end of %r"%(oid,pid,lid)]
    phel=_ma(els[oph[_z0]]);ph=next((p for p in aphs if phel is not None and p[_z0]==phel[_z0]),None)
    if ph and ph.get("tip"):
     tx,ty=ph["tip"];gp0,gp1=(apts[0],apts[-1])if _B(apts)>=2 else((tx,ty),(tx,ty));d0,d1=_dist((tx,ty),gp0),_dist((tx,ty),gp1);nlp=lp0 if d0<=d1 else lp1;obd=False
     for _,bn,bb in aboxes:
      if _eep(bb,gp0,gp1):continue
      bx,by,bw,bh=bb
      if bx+3.5<=tx<=bx+bw-3.5 and by+3.5<=ty<=by+bh-3.5:return data,[],["%s: polygon %r tip (%g,%g) protrudes inside box %r"%(oid,pid,tx,ty,bn)]
      od=math.hypot(max(bx-tx,0.0,tx-bx-bw),max(by-ty,0.0,ty-by-bh))
      if(od if od>0.0 else min(tx-bx,bx+bw-tx,ty-by,by+bh-ty))<=2.5:obd=True
     nd=min(d0,d1)
     if _B(apts)>=2 and nd>4.5 and not obd and not(oph[_z0]in prev_s and not _ist(pl,d1<d0)):return data,[],["%s: polygon %r tip (%g,%g) stops %.1f px short of line %r endpoint (%g,%g)"%(oid,pid,tx,ty,nd,lid,nlp[0],nlp[1])]
  for lidx,oid,mf,mt,nfg,ntg,sko in rw_chk:
   pl=_ma(els[lidx]);atgs=path_end_tangents(pl,ams[pl[_z0]])if pl else None
   if atgs is None:continue
   ap0,_,ap1,_=atgs
   if mf and _dist(ap0,nfg)>1.5:return data,[],["%s: rewired start missed by %.2f px"%(oid,_dist(ap0,nfg))]
   if mt and _dist(ap1,ntg)>1.5:return data,[],["%s: rewired end missed by %.2f px"%(oid,_dist(ap1,ntg))]
   ska,segs=set(ae[_z0]for si in sko for ae in(_ma(els[si]),)if ae),_sample_segs(pl,ams[pl[_z0]])
   for bix,bn,bb in aboxes:
    bx,by,bw,bh=bb
    if bix in ska or bw<=7.0 or bh<=7.0 or _eep(bb,ap0,ap1)or any(bx-2.5<=p[0]<=bx+bw+2.5 and by-2.5<=p[1]<=by+bh+2.5 for p in(ap0,ap1)):continue
    if any(_shb(a,b,bx+3.5,by+3.5,bw-7.0,bh-7.0)for a,b in segs):return data,[],["%s: rewired line crosses unrelated box %r"%(oid,bn)]
 unch=sum(_B(s)for s in kept)
 for ch in chgs:ch["bytes_unchanged"],ch["bytes_total"]=unch,_B(wd)
 return new,chgs,[]
find_file=lambda paths,nm:next((os.path.abspath(c)for c in(nm,os.path.join(paths.draw,nm),os.path.join(paths.work,nm),os.path.join(paths.out,nm),os.path.join(paths.input,nm),os.path.join(paths.draw,os.path.basename(nm)))if os.path.isfile(c)),None);safe_name=lambda text,default="figure":re.sub(r"[^A-Za-z0-9._-]+","-",_A(text or"")).strip("-.")[:60]or default
def parse_dpi(v,default=300):
 if v is None or _is(v,bool):return default
 n=int(_D(v))if _is(v,(int,_Y))else(int(_D(number_list(_A(v))[0]))if number_list(_A(v))else default);return max(72,min(1200,n))
def format_inventory(raw_bytes,filter_arg=None):
 els=svg_elements(raw_bytes);fx=line_facts(els);ind=_idf(els);sh=[e for e in els if e[_z1].get("id")or(e["tag"]in("text",_z17)and e["text"])or e[_z0]in fx or(e[_z0]not in ind and e["tag"]in("path",_q3,"line",_q7,"rect","circle","ellipse","use"))]
 ql,off=(""if filter_arg is None else _A(filter_arg).strip().lower()),0;im=re.match(r"^idx:(\d+)$",ql)if ql else None
 if ql.isdigit():off=int(ql)
 elif ql=="all":sh=list(els)
 elif ql=="arrows":sh=[e for e in els if e["tag"]=="marker"or e[_z0]in fx or(e[_z0]not in ind and e["tag"]in("path",_q3,"line",_q7))]
 elif im:i=int(im.group(1));sh=[els[i]]if 0<=i<_B(els)else[]
 elif ql:
  ex=[e for e in sh if(e[_z1].get("id")or"").lower()==ql];sh=ex+[e for e in sh if e not in ex and ql in("%s %s %s %s"%(e[_z1].get("id",""),e["tag"],e[_z1].get("class",""),e.get("text",""))).lower()]
 sl=sh[off:off+48];dt=bool(ql and not ql.isdigit()and ql not in("all","arrows")and _B(sl)<=10);ka=("fill","stroke",_z3,_z5,"x","y","class",_q2,_q5);o=["SVG: %d elems, %d id, %d text (%d..%d/%d)"%(_B(els),sum(1 for e in els if e[_z1].get("id")),sum(1 for e in els if e["tag"]=="text"),off,min(_B(sh),off+48),_B(sh))]
 for e in sl:
  ks=",".join("%s=%s"%(k,_A(v)[:80 if dt else 24])for k,v in e[_z1].items()if(k!="id"if dt else k in ka));tx=(' "%s"'%e["text"][:72])if(e["text"]and(e["tag"]in("text",_z17)or not e[_q1]))else"";o.append("  %s <%s>%s%s%s"%(_el_lbl(e),e["tag"],tx,(" ["+ks+"]")if ks else"",(" "+fx[e[_z0]])if e[_z0]in fx else""))
 return"\n".join(o+(["  ... %d more (offset %d)"%(_B(sh)-off-48,off+48)]if _B(sh)>off+48 else[]))
def patch_svg(raw_bytes,ops,units=None):
 raw=raw_bytes.encode(_z2)if _is(raw_bytes,_A)else bytes(raw_bytes);rk=lambda nb,ch,er,u,t:{"new_bytes":nb,"changes":ch,"errors":er,"preservation_ratio":_D(u/_Y(t or 1),4),_z9:[dict(c[_z9],element=c.get(_z7))for c in ch if _is(c.get(_z9),dict)],"unchanged_bytes":u,"total_bytes":t}
 nops=[dict(o,id=o.get("id")or o.get("op_id")or("OP%d"%i))for i,o in enumerate(ops or(),1)if _is(o,dict)]
 if units is not None and tf_core and hasattr(tf_core,"numbers_in"):
  cn={n for u in(getattr(units,"items",None)or())for n in tf_core.numbers_in(u.get("text",""))}
  try:oe=svg_elements(raw)
  except Exception:oe=None
  be=[]
  for o in(nops if oe is not None else()):
   if _A(o.get("do","")).lower()!="set_text"or o.get("ack"):continue
   tn=set(tf_core.numbers_in(_A(_stv(o)[0]or"")));te=_fte(oe,o)[0]if tn else None;on=set(tf_core.numbers_in((te["text"]if te else"")+" "+_A(o.get("old")or"")))if tn else set();iv=_C(n for n in tn if n not in on and n not in cn)
   if iv:be.append("B04: %s ungrounded: %s"%(o["id"],",".join("%g"%n for n in iv)))
  if be:return rk(raw,[],be,_B(raw),_B(raw))
 nb,ch,pr=patch_svg_raw(raw,nops);return rk(raw,[],list(pr),_B(raw),_B(raw))if pr else rk(nb,ch,[],ch[0].get("bytes_unchanged",_B(raw))if ch else _B(raw),ch[0].get("bytes_total",_B(raw))if ch else _B(raw))
