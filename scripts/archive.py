"""Lossless per-file gzip archive and static index, no third-party packages."""
import argparse, csv, gzip, hashlib, json, re
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from tempfile import TemporaryDirectory
from collections import defaultdict
from collections import Counter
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

def group_key(row,kind):
    return (row.get('issuer','') if kind=='leveraged' else '',row.get('etf',''))

def present(v):
    return str(v if v is not None else '').strip().lower() not in ('','nan','none','<na>','null','n/a','--','-')

def grouped(data,kind):
    groups=defaultdict(list)
    for r in data:groups[group_key(r,kind)].append(r)
    return groups

def partition_records(data,kind,today):
    """One ETF group, one independently verified as-of date, or quarantine."""
    col='holding_asof' if kind=='holdings' else 'meta_asof'
    dated=defaultdict(list)
    rejected=[]
    for k,rs in grouped(data,kind).items():
        ds={datekey(r.get(col)) for r in rs}
        reason=None
        if not k[1]:reason='missing_etf'
        elif '' in ds or len(ds)!=1:reason='unknown_or_conflicting_date'
        elif max(ds)>today:reason='future_date'
        elif kind!='holdings' and not any(present(r.get(f)) for r in rs for f in ('nav','aum_usd','shares_outstanding')):reason='no_financial_metrics'
        if reason:
            rejected.extend(dict(r,archive_rejection_reason=reason) for r in rs)
            continue
        d=next(iter(ds))
        for r in rs:
            copy=dict(r)
            if kind=='leveraged' and datekey(copy.get('snapshot_date'))!=d:
                copy['archive_original_snapshot_date']=copy.get('snapshot_date','')
                copy['snapshot_date']=d
            dated[d].append(copy)
    return dict(dated),rejected

def csv_bytes(data):
    import io
    if not data:raise ValueError('Cannot write empty snapshot')
    fields=list(dict.fromkeys(k for r in data for k in r))
    stream=io.StringIO(newline='')
    w=csv.DictWriter(stream,fieldnames=fields,lineterminator='\n')
    w.writeheader();w.writerows(data)
    return stream.getvalue().encode('utf-8-sig')

def write_gzip(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(gzip.compress(csv_bytes(data),compresslevel=6,mtime=0))

def snapshot_filename(kind,d):
    """Use historical legacy name if one is already present; no duplicates."""
    if kind=='leveraged':return f'leveraged_etf_meta_{d}.csv'
    modern=f'spdr_tema_tech_etf_{kind}_{d}.csv'
    legacy=f'spdr_tech_etf_{kind}_{d}.csv'
    if (DATA/(legacy+'.gz')).exists() and not (DATA/(modern+'.gz')).exists():return legacy
    return modern

def save_unverified_capture(kind,market_date,data):
    """Store unverifiable ETF rows separately from the trading-date archive."""
    if not data:return None
    path=DATA/'unverified'/f'{kind}_capture_{market_date}.csv.gz'
    combined=grouped(rows(path),kind) if path.exists() else {}
    combined.update(grouped(data,kind))
    write_gzip(path,[r for rs in combined.values() for r in rs])
    return str(path.relative_to(DATA))

def stats(p):
    d,k,_=key(p); rr=rows(p)
    if not rr or 'etf' not in rr[0]: raise ValueError(f'invalid snapshot: {p.name}')
    col='holding_asof' if k=='holdings' else 'meta_asof'
    groups=defaultdict(set)
    for r in rr:
        groups[group_key(r,k)].add(datekey(r.get(col)))
    dates=sorted(set().union(*groups.values()))
    return {'file':p.name,'rows':len(rr),'etfs':len(groups),'dates':[x for x in dates if x],
            'missing_date_etfs':[t[1] for t,v in groups.items() if '' in v],
            'mismatch_etfs':[t[1] for t,v in groups.items() if v != {d}],
            'strict':dates==[d] and all(v=={d} for v in groups.values()),
            'adjusted_etfs':sorted({r.get('etf','') for r in rr if present(r.get('asof_adjustment'))}),
            'sha256':hashlib.sha256(raw(p)).hexdigest()}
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
        # Licensed fallback data may fill exact-date gaps, but must never
        # displace the issuer. A later official publication supersedes backup.
        def backup(rs):
            return any(str(r.get(f,'')).startswith('backup_') for r in rs for f in
                       ('meta_source','holding_source','nav_source','aum_source','shares_outstanding_source'))
        if old_verified and new_verified and (backup(prior) or backup(candidate)):
            if k=='holdings':
                if backup(candidate) and not backup(prior):continue
                if backup(prior) and not backup(candidate):
                    groups[group]=candidate;accepted+=1;continue
            elif k=='meta' and len(prior)==len(candidate)==1:
                from vendor_backup import merge_meta
                old,new=prior[0],candidate[0]
                # Candidate assembled from the prior or current official row
                # plus exact-day gap fields. Preserve official values.
                if backup(candidate):
                    chosen=merge_meta(old,new,d)
                else:
                    chosen=merge_meta(new,old,d)
                if chosen!=old:
                    groups[group]=[chosen];accepted+=1
                continue
        nq,oq=quality(candidate),quality(prior)
        new_adjusted=any(present(r.get('asof_adjustment')) for r in candidate)
        old_adjusted=any(present(r.get('asof_adjustment')) for r in prior)
        explicit_override=any(r.get('asof_user_override')=='yes' for r in candidate)
        if new_adjusted and not old_adjusted and not explicit_override:continue
        # Official dated iShares IY?/IX? archives are authoritative over
        # earlier undated/rounded fund page or general workbook captures.
        if old_verified and new_verified and re.fullmatch(r'I[XY][A-Z]',group[1]):
            if k=='meta' and len(prior)==len(candidate)==1:
                old,new=prior[0],candidate[0]
                def exact_ishares(r):
                    return (r.get('meta_source') in {'ishares_historical_xls','ishares_dated_facts_api'}
                        and not present(r.get('asof_adjustment'))
                        and datekey(r.get('nav_asof'))==d
                        and datekey(r.get('shares_outstanding_asof'))==d
                        and all(present(r.get(f)) for f in ('nav','shares_outstanding')))
                oe,ne=exact_ishares(old),exact_ishares(new)
                if oe or ne:
                    if oe and not ne:continue
                    if oe and ne:
                        same=(str(old.get('nav'))==str(new.get('nav')) and
                              str(old.get('shares_outstanding'))==str(new.get('shares_outstanding')))
                        if same and old.get('aum_source')=='ishares_key_fund_facts' and new.get('aum_source')!='ishares_key_fund_facts':
                            continue
                        if str(new.get('fetched_at_taipei','')).replace('T',' ') < str(old.get('fetched_at_taipei','')).replace('T',' '):
                            continue
                    groups[group]=candidate;accepted+=1;continue
            if k=='holdings':
                def dated_all(rs):
                    if not all(r.get('holding_source')=='ishares_dated_holdings_api' and
                        datekey(r.get('source_holding_asof'))==d and
                        all(present(r.get(f)) for f in ('shares_held','weight_pct','market_value_usd')) for r in rs):
                        return False
                    try:return len(rs)>=10 and 98<=sum(float(r['weight_pct']) for r in rs)<=102
                    except (TypeError,ValueError):return False
                oe,ne=dated_all(prior),dated_all(candidate)
                if oe or ne:
                    if oe and not ne:continue
                    if oe and ne and max(str(r.get('fetched_at_taipei','')) for r in candidate)<max(str(r.get('fetched_at_taipei','')) for r in prior):continue
                    groups[group]=candidate;accepted+=1;continue
        # A rounded fund page must never downgrade an exact dated XL NAV
        # History row. Keep whole financial rows, not spliced NAV/share/AUM.
        if (k=='meta' and group[1] in {'GLD','XBI','XLB','XLC','XLE','XLF','XLI','XLK','XLP','XLRE','XLU','XLV','XLY'}
                and old_verified and new_verified and len(prior)==len(candidate)==1):
            old, new = prior[0], candidate[0]
            def exact_xl(r):
                return (r.get('meta_source')=='ssga_nav_history_xlsx'
                        and not present(r.get('asof_adjustment'))
                        and all(present(r.get(f)) for f in fields))
            old_exact,new_exact=exact_xl(old),exact_xl(new)
            if old_exact or new_exact:
                if old_exact and (not new_exact or str(new.get('fetched_at_taipei','')).replace('T',' ') < str(old.get('fetched_at_taipei','')).replace('T',' ')):
                    chosen,other=dict(old),new
                else:
                    chosen,other=dict(new),old
                # Cash can be added independently only from the *same* dated
                # official cash label. Existing legacy cash is retained as
                # archived (not promoted to independently verified cash).
                other_cash_verified=datekey(other.get('net_cash_asof'))==d
                chosen_cash_verified=datekey(chosen.get('net_cash_asof'))==d
                if present(other.get('net_cash_usd')) and (
                        not present(chosen.get('net_cash_usd')) or (other_cash_verified and not chosen_cash_verified)):
                    if other_cash_verified or other is old:
                        chosen['net_cash_usd']=other['net_cash_usd']
                        for f in ('net_cash_asof','net_cash_source_url'):
                            if present(other.get(f)):chosen[f]=other[f]
                        if not present(other.get('net_cash_asof')):
                            chosen['note']=(str(chosen.get('note') or '')+' Existing same-date archived cash retained; independent cash date not verified.').strip()
                if chosen!=old:
                    groups[group]=[chosen];accepted+=1
                continue
        if any(n<o for n,o in zip(nq,oq)):continue
        if old_adjusted and not new_adjusted:
            groups[group]=candidate;accepted+=1;continue
        if nq==oq and not explicit_override and max((str(r.get('fetched_at_taipei') or '') for r in candidate),default='')<max((str(r.get('fetched_at_taipei') or '') for r in prior),default=''):continue
        if dates(candidate)!=dates(prior) and max(new_dates,default='')==max(old_dates,default='') and not new_verified:continue
        groups[group]=candidate;accepted+=1
    if not accepted:return raw(old_path),0,len(old_groups)
    columns=list(dict.fromkeys(old_fields+new_fields+[f for rs in groups.values() for r in rs for f in r]))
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
            d,k,_=key(p)
            verified,rejected=partition_records(rows(p),k,market_today())
            if not datekey(d) or d>market_today() or not st['strict'] or set(verified)!={d} or rejected:
                raise ValueError('Snapshot must contain only usable ETF groups verified for filename date')
        except Exception as e:
            print('SKIP',p.name,e);outcome.append({'file':p.name,'status':'invalid','error':str(e)});continue
        dst=DATA/(snapshot_filename(k,d)+'.gz')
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
        entries.append({'date':d,**parts,'paired':'meta' in parts and 'holdings' in parts,'complete':all(k in parts for k in ('meta','holdings','leveraged')),'strict':all(st.get('strict',False) for st in parts.values())})
    data={'version':'3.8.58-pages.5','dates':entries}
    (DATA/'index.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    print('Index dates:',len(entries),'paired:',sum(x['paired'] for x in entries),'strict:',sum(x['strict'] for x in entries))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--import-dir');p.add_argument('--protect',action='store_true');a=p.parse_args()
    if a.import_dir:import_dir(a.import_dir,a.protect)
    build_index()
