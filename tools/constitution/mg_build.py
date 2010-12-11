"""Build the Malagasy (mg) files of the Constitution of Madagascar (2010) from the layout text of the Assemblee nationale PDF.
Paragraphs are the blank-line separated blocks; line-end hyphens are kept when the hyphenated compound is attested mid-line.
usage: build_mg2.py lay.txt outdir"""
import re,sys,os,collections
T=open(sys.argv[1],encoding='utf8').read().replace('\f','\n'); out=sys.argv[2]; os.makedirs(out,exist_ok=True)
raw=[l.rstrip() for l in T.split('\n')]
# mid-line attestations
mid=collections.Counter(re.findall(r"[^\W\d_]+(?:[-’][^\W\d_]+)*",T.lower().replace('-\n','\0').replace('\n',' ')))
def hy(a,b):
    a0=re.sub(r'^\W+','',a).lower(); b0=re.sub(r'\W+$','',b).lower()
    j=a0+b0; h=a0+'-'+b0
    nh=mid.get(h,0); nj=mid.get(j,0)
    return nh>nj if nh!=nj else None
amb=[]
blocks=[]; cur=[]
for l in raw:
    s=l.strip()
    if not s:
        if cur: blocks.append(cur); cur=[]
        continue
    if re.fullmatch(r'\d{1,3}',s): 
        if cur: blocks.append(cur); cur=[]
        blocks.append(['\0PAGE'])
        continue
    if re.match(r'^(- |\d+°|\d+-|[IVX]+-)',s) and cur: blocks.append(cur); cur=[]
    cur.append(s)
if cur: blocks.append(cur)
def joinlines(ls):
    t=ls[0]
    for n in ls[1:]:
        if re.search(r'[^\W\d_]-$',t) and n[:1].islower():
            a=t.rsplit(' ',1)[-1]; b=n.split(' ',1)[0]
            d=hy(a[:-1],b)
            if d is None: amb.append((a,b)); d=True
            t=t+n if d else t[:-1]+n
        else: t=t+' '+n
    return t
paras=[]; join=False
for b in blocks:
    if b==['\0PAGE']: join=True; continue
    t=joinlines(b)
    if join and paras and not paras[-1].endswith(('.',';',':','»','”','!','?')) and t[:1].islower() and not paras[-1].isupper():
        paras[-1]+=' '+t
    else: paras.append(t)
    join=False
i=paras.index('SAVARANONANDO')
arts={}; pre=[]; cur=None; heads=[]
for l in paras[i+1:]:
    if l.startswith('Antananarivo, faha'): break
    m=re.match(r'^(?:Andininy|Adnininy|Anindiny|Andalana) (voalohany|\d+)\.-\s*(.*)$',l)
    if m:
        n=1 if m.group(1)=='voalohany' else int(m.group(1)); cur=n; arts[n]=[m.group(2)]; continue
    if re.match(r'^(LOHATENY|ZANA-DOHATENY|TOKO|ZANA-TOKO)',l) or (l==l.upper() and len(l)>6):
        heads.append(((cur or 0)+1,l)); continue
    (pre if cur is None else arts[cur]).append(l)
assert sorted(arts)==list(range(1,169)),len(arts)
def w(name,lines): open(os.path.join(out,name),'w',encoding='utf8',newline='\n').write('\n'.join(lines)+'\n')
w('preambule.md',['# Savaranonando']+pre)
for n,v in arts.items(): w('art-%03d.md'%n,['# Andininy '+('voalohany' if n==1 else str(n))]+[x for x in v if x])
st=[];i=0
while i<len(heads):
    a=heads[i][0]; group=[]
    while i<len(heads) and heads[i][0]==a: group.append(heads[i][1]); i+=1
    cur=None
    for p in group:
        if re.match(r'^(LOHATENY|ZANA-DOHATENY|TOKO|ZANA-TOKO)',p) or cur is None: cur=[p]; st.append((a,cur))
        else: cur.append(p)
w('structure.md',[' '.join(c)+' [andininy %d]'%a for a,c in st])
print('articles',len(arts),'units',len(st),'ambiguous hyphens',amb)
