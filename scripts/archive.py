"""Lossless per-file gzip archive and static index, no third-party packages."""
import argparse, csv, gzip, hashlib, json, re
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from tempfile import TemporaryDirectory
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
def market_today():
    return datetime.now(ZoneInfo('America/New_York')).strftime('%Y%m%d')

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
        try:
            st=stats(p)
            if not datekey(key(p)[0]) or key(p)[0] > market_today() or any(d > market_today() for d in st['dates']):
                raise ValueError('Future or invalid date in snapshot')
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
def recover_future_archive(bad_date, target, today):
    """Recover only whole ETF groups independently dated to target.
    
    Never correct an issuer's reported year by guessing. Old artifacts remain
    available in Git history; re-fetched official rows take priority.
    """
    if not bad_date or not datekey(bad_date) or bad_date <= today or not target or target > today:
        raise ValueError('Invalid future archive recovery request')
    results=[]
    with TemporaryDirectory() as tmp:
        for p in sorted(DATA.glob(f'*_{bad_date}.csv.gz')):
            k_info=key(p)
            if not k_info:continue
            _,kind,prefix=k_info
            data=rows(p)
            if not data:continue
            col='holding_asof' if kind=='holdings' else 'meta_asof'
            groups=defaultdict(list)
            for r in data:groups[(r.get('issuer','') if kind=='leveraged' else '',r.get('etf',''))].append(r)
            valid=[]
            for rs in groups.values():
                if {datekey(r.get(col)) for r in rs}!={target}:continue
                if kind!='holdings' and not any(str(r.get(f) or '').strip().lower() not in ('','nan','none','<na>') for r in rs for f in ('nav','aum_usd','shares_outstanding')):continue
                for row in rs:
                    row=dict(row)
                    row['recovered_from_archive']=p.name
                    if kind=='leveraged':
                        row['snapshot_date']=target
                        row['recovered_original_expected_meta_asof']=row.get('expected_meta_asof','')
                        row['recovered_original_date_check']=row.get('official_page_date_check','')
                        # Original mismatch is retained explicitly for audit.
                        # Only actual meta_asof was verified, not unavailable metrics.
                    valid.append(row)
            if not valid:
                results.append({'from':p.name,'rows':0,'status':'no_verified_target_rows'})
                continue
            fname=p.name.replace(f'_{bad_date}.csv.gz',f'_{target}.csv')
            dest=Path(tmp)/fname
            fields=list(dict.fromkeys(f for r in valid for f in r))
            with dest.open('w',encoding='utf-8-sig',newline='') as f:
                w=csv.DictWriter(f,fieldnames=fields,lineterminator='\n');w.writeheader();w.writerows(valid)
            results.append({'from':p.name,'to':fname,'rows':len(valid),'etfs':len({(r.get('issuer',''),r.get('etf','')) for r in valid})})
        outcome=import_dir(tmp,protect=True)
        if any(x['status']=='invalid' for x in outcome):
            raise RuntimeError('Future archive recovery could not be safely imported')
        for result in results:
            if 'to' in result:
                result['archive_import']=next((x for x in outcome if x['file']==result['to']),None)
    return results

def remove_future_archive(bad_date,today):
    """Only remove the explicitly requested, strictly future named CSVs."""
    if not bad_date or not datekey(bad_date) or bad_date<=today:
        raise ValueError('Will not remove a current or historical snapshot')
    removed=[]
    for p in sorted(DATA.glob(f'*_{bad_date}.csv.gz')):
        if key(p):
            p.unlink()
            removed.append(p.name)
    return removed

def build_index():
    groups=defaultdict(dict)
    for p in sorted(DATA.glob('*.csv.gz')):
        info=key(p)
        if not info:continue
        d,k,prefix=info
        if not datekey(d) or d > market_today():
            print('SKIP invalid/future filename',p.name);continue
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
