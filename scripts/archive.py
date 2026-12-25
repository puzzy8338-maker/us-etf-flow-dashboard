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
def merge_same_date(old_path,new_path):
    """Keep best whole ETF groups; never replace verified-date data with stale/undated data.

    Independent groups allow new issuers/tickers to arrive in later runs even when
    an unrelated request fails. Do not splice fields into holdings rows.
    """
    import io
    d,k,_=key(new_path)
    fields={'meta':['nav','aum_usd','shares_outstanding'],'holdings':['shares_held','weight_pct'],'leveraged':['nav','shares_outstanding','aum_usd']}[k]
    date_col='holding_asof' if k=='holdings' else 'meta_asof'
    def read_groups(path):
        data=rows(path)
        grouped=defaultdict(list)
        for r in data:
            grouped[(r.get('issuer','') if k=='leveraged' else '',r.get('etf',''))].append(r)
        return list(data[0]),grouped
    def quality(rs):
        return [len(rs)]+[sum(str(r.get(f) or '').strip().lower() not in ('','nan','none','<na>') for r in rs) for f in fields]
    def dates(rs):
        return {datekey(r.get(date_col)) for r in rs}
    old_fields,old_groups=read_groups(old_path)
    new_fields,new_groups=read_groups(new_path)
    groups=dict(old_groups)
    accepted=0
    for group,candidate in new_groups.items():
        prior=old_groups.get(group)
        if prior is None:
            groups[group]=candidate;accepted+=1;continue
        old_dates,new_dates=dates(prior),dates(candidate)
        old_verified=old_dates=={d};new_verified=new_dates=={d}
        if old_verified and not new_verified:continue
        if new_verified and not old_verified:
            groups[group]=candidate;accepted+=1;continue
        # If both have mixed/unknown dates, keep an existing dated group rather
        # than replacing it with an older result.
        if max(new_dates,default='')<max(old_dates,default=''):continue
        if not old_verified and not new_verified and '' in new_dates and '' not in old_dates:continue
        if any(n<o for n,o in zip(quality(candidate),quality(prior))):continue
        if dates(candidate)!=dates(prior) and max(new_dates,default='')==max(old_dates,default='') and not new_verified:continue
        groups[group]=candidate;accepted+=1
    if not accepted:return raw(old_path),0,len(old_groups)
    columns=list(dict.fromkeys(old_fields+new_fields))
    stream=io.StringIO(newline='')
    writer=csv.DictWriter(stream,fieldnames=columns,lineterminator='\n')
    writer.writeheader()
    for group_rs in groups.values():writer.writerows(group_rs)
    return stream.getvalue().encode('utf-8-sig'),accepted,len(groups)-accepted

def import_dir(src, protect=False):
    DATA.mkdir(parents=True,exist_ok=True)
    outcome=[]
    for p in sorted(Path(src).glob('*.csv')):
        if not key(p):continue
        try: st=stats(p)
        except Exception as e:
            print('SKIP',p.name,e);outcome.append({'file':p.name,'status':'invalid','error':str(e)});continue
        dst=DATA/(p.name+'.gz')
        data=raw(p)
        record={'file':p.name,'status':'new'}
        if dst.exists():
            old=raw(dst)
            if old==data:
                outcome.append({'file':p.name,'status':'unchanged'});continue
            if not protect:raise ValueError('Refusing to overwrite different historical file '+p.name)
            data,accepted,retained=merge_same_date(dst,p)
            record.update(status='merged',accepted_groups=accepted,retained_groups=retained)
            if old==data:
                record['status']='unchanged'
                outcome.append(record);continue
        dst.write_bytes(gzip.compress(data,compresslevel=6,mtime=0))
        print('ARCHIVED',record);outcome.append(record)
    return outcome
def build_index():
    groups=defaultdict(dict)
    for p in sorted(DATA.glob('*.csv.gz')):
        d,k,prefix=key(p)
        st=stats(p)
        if k not in groups[d] or prefix=='spdr_tema_tech_etf':groups[d][k]=st
    entries=[]
    for d,parts in sorted(groups.items(),reverse=True):
        entries.append({'date':d,**parts,'paired':'meta' in parts and 'holdings' in parts,'strict':all(parts.get(k,{}).get('strict',False) for k in ('meta','holdings'))})
    data={'version':'3.8.58-pages.3','dates':entries}
    (DATA/'index.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    print('Index dates:',len(entries),'paired:',sum(x['paired'] for x in entries),'strict:',sum(x['strict'] for x in entries))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--import-dir');p.add_argument('--protect',action='store_true');a=p.parse_args()
    if a.import_dir:import_dir(a.import_dir,a.protect)
    build_index()
