"""Lossless per-file gzip archive and static index, no third-party packages."""
import argparse, csv, gzip, hashlib, json, re
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'docs/data'
PAT=re.compile(r'(?:(spdr_(?:tema_)?tech_etf)_(holdings|meta)|(leveraged_etf_meta))_(\d{8})\.csv(?:\.gz)?$')
def key(p):
    m=PAT.fullmatch(p.name)
    return (m[4],m[2] or 'leveraged',m[1] or m[3]) if m else None
def raw(p):
    return gzip.decompress(p.read_bytes()) if p.suffix=='.gz' else p.read_bytes()
def rows(p):
    import io
    return list(csv.DictReader(io.StringIO(raw(p).decode('utf-8-sig'))))
def datekey(v):
    v=str(v or '').strip()
    for fmt in ('%Y%m%d','%Y-%m-%d','%Y/%m/%d','%m/%d/%Y','%b %d, %Y','%B %d, %Y'):
        try:return datetime.strptime(v,fmt).strftime('%Y%m%d')
        except ValueError:pass
    return ''
def stats(p):
    d,k,_=key(p); rr=rows(p)
    if not rr or 'etf' not in rr[0]: raise ValueError(f'invalid snapshot: {p.name}')
    col='holding_asof' if k=='holdings' else 'meta_asof'
    groups=defaultdict(set)
    for r in rr:
        groups[r.get('etf','')].add(datekey(r.get(col)))
    dates=sorted(set().union(*groups.values()))
    return {'file':p.name,'rows':len(rr),'etfs':len(groups),'dates':[x for x in dates if x],
            'missing_date_etfs':[t for t,v in groups.items() if '' in v],
            'mismatch_etfs':[t for t,v in groups.items() if v != {d}],
            'strict':dates==[d],'sha256':hashlib.sha256(raw(p)).hexdigest()}
def import_dir(src, protect=False):
    DATA.mkdir(parents=True,exist_ok=True)
    for p in sorted(Path(src).glob('*.csv')):
        if not key(p):continue
        try: st=stats(p)
        except Exception as e: print('SKIP',p.name,e);continue
        dst=DATA/(p.name+'.gz')
        if dst.exists():
            if raw(dst)==raw(p):continue
            if not protect:raise ValueError('Refusing to overwrite different historical file '+p.name)
            # Do not replace a more complete existing snapshot with a failed/stale rerun.
            prev=stats(dst)
            k=key(p)[1]
            fields={'meta':['nav','aum_usd','shares_outstanding'],'holdings':['shares_held','weight_pct'],'leveraged':['nav','shares_outstanding','aum_usd']}[k]
            def quality(q):
                g=defaultdict(lambda:[0]+[0]*len(fields))
                for r in rows(q):
                    a=g[(r.get('issuer','') if k=='leveraged' else '',r.get('etf',''))];a[0]+=1
                    for i,f in enumerate(fields,1):
                        if r.get(f,'').strip().lower() not in ('','nan','none','<na>'):a[i]+=1
                return g
            old,new=quality(dst),quality(p)
            if (prev['strict'] and not st['strict']) or set(st['mismatch_etfs'])-set(prev['mismatch_etfs']) or any(any(n<o for n,o in zip(new.get(t,[0]*len(fields+[0])),a)) for t,a in old.items()):
                print('KEEP better existing snapshot',p.name);continue
        dst.write_bytes(gzip.compress(raw(p),compresslevel=6,mtime=0))
        print('ARCHIVED',p.name,st['rows'])
def build_index():
    groups=defaultdict(dict)
    for p in sorted(DATA.glob('*.csv.gz')):
        d,k,prefix=key(p)
        st=stats(p)
        if k not in groups[d] or prefix=='spdr_tema_tech_etf':groups[d][k]=st
    entries=[]
    for d,parts in sorted(groups.items(),reverse=True):
        entries.append({'date':d,**parts,'paired':'meta' in parts and 'holdings' in parts,'strict':all(parts.get(k,{}).get('strict',False) for k in ('meta','holdings'))})
    data={'version':'3.8.58-pages.1','dates':entries}
    (DATA/'index.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    print('Index dates:',len(entries),'paired:',sum(x['paired'] for x in entries),'strict:',sum(x['strict'] for x in entries))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--import-dir');p.add_argument('--protect',action='store_true');a=p.parse_args()
    if a.import_dir:import_dir(a.import_dir,a.protect)
    build_index()
