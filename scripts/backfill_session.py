"""User-requested 2026-12-28 date-adjustment restoration from official backups."""
import csv
import gzip
import io
import json
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import archive
import date_policy

TEMA=date_policy.TEMA


def git_rows(ref,path):
    if not re.fullmatch(r'[a-f0-9]{40}',ref):raise ValueError('Expected verified full Git commit')
    if subprocess.run(['git','cat-file','-e',ref+'^{commit}'],capture_output=True).returncode:
        subprocess.run(['git','fetch','--no-tags','--depth=1','origin',ref],check=True)
    payload=subprocess.check_output(['git','show',ref+':'+path])
    return list(csv.DictReader(io.StringIO(gzip.decompress(payload).decode('utf-8-sig'))))


def exact(data,kind,target):
    verified,rejected=archive.partition_records(data,kind,archive.market_today())
    if rejected or set(verified)!={target}:
        raise ValueError(f'Refused unsupported date adjustment: {kind} {list(verified)}')
    return verified[target]


def backfill(request,source_data=None):
    target=archive.datekey(request.get('snapshot_date'))
    bad=archive.datekey(request.get('tema_source_date'))
    next_date=archive.datekey(request.get('hack_source_date'))
    if target!='20261228' or bad!='20271228' or next_date!='20261229':
        raise ValueError('This restoration request is limited to the explicitly authorized 12/28 correction')
    if source_data is None:
        head=request['source_commit']
        wrong=request['tema_source_commit']
        source_data={
            'meta':git_rows(wrong,'docs/data/spdr_tema_tech_etf_meta_20271228.csv.gz'),
            'tema_holdings':git_rows(head,'docs/data/unverified/spdr_tema_tech_etf_holdings_20261229.csv.gz'),
            'hack_holdings':git_rows(head,'docs/data/spdr_tema_tech_etf_holdings_20261229.csv.gz'),
        }
    original_meta=[r for r in source_data['meta'] if r.get('etf') in TEMA and archive.datekey(r.get('meta_asof'))==bad]
    if {r['etf'] for r in original_meta}!=TEMA:raise ValueError('Missing original official TEMA metadata')
    meta=exact(date_policy.adjusted_records(original_meta,'meta'),'meta',target)
    meta_by={r['etf']:r for r in original_meta}
    original_tema_holdings=[]
    for r in source_data['tema_holdings']:
        if r.get('etf') not in TEMA:continue
        mr=meta_by[r['etf']]
        ht=date_policy.captured_at(r.get('fetched_at_taipei'))
        mt=date_policy.captured_at(mr.get('fetched_at_taipei'))
        if not ht or not mt or abs((ht-mt).total_seconds())>600:
            raise ValueError('TEMA holdings/meta were not collected in the same official batch')
        if not str(r.get('holding_source','')).startswith('tema_'):
            raise ValueError('Expected official TEMA holdings download')
        original_tema_holdings.append(dict(r))
    if {r['etf'] for r in original_tema_holdings}!=TEMA:
        raise ValueError('Missing original TEMA official holdings')
    # The source XLSX had no date. Its same-batch official fund page publicly
    # labelled holdings with the identical incorrect date as NAV and details.
    # Keep the blank original file date and the page evidence separately.
    holdings_input=[]
    for rr in original_tema_holdings:
        r=dict(rr)
        if 'archive_rejection_reason' in r:
            r['source_previous_rejection_reason']=r.pop('archive_rejection_reason')
        holdings_input.append(r)
    hints={t:meta_by[t]['meta_asof'] for t in TEMA}
    tema_holdings=exact(date_policy.adjusted_records(holdings_input,'holdings',hints),'holdings',target)
    source_hack=[r for r in source_data['hack_holdings'] if r.get('etf')=='HACK' and archive.datekey(r.get('holding_asof'))==next_date]
    if not source_hack:raise ValueError('Missing original HACK next-session holdings')
    hack=exact(date_policy.adjusted_records(source_hack,'holdings',allow_override=True),'holdings',target)
    # If the scheduled run has already downloaded a newer pre-close HACK
    # snapshot for 12/29, use that original source and remove only that group.
    next_path=archive.DATA/(archive.snapshot_filename('holdings',next_date)+'.gz')
    next_rows=archive.rows(next_path) if next_path.exists() else []
    to_remove=[]
    for k,rs in archive.grouped(next_rows,'holdings').items():
        if k[1]!='HACK':continue
        proposed=date_policy.adjusted_records(rs,'holdings',allow_override=True)
        if {archive.datekey(r.get('holding_asof')) for r in proposed}=={target}:
            if len(proposed)>=len(hack):
                hack=exact(proposed,'holdings',target)
                source_hack=rs
            to_remove=rs
    audit=archive.DATA/'date-adjustments'
    for name,records in [('tema_meta_source_20271228.csv.gz',original_meta),
                         ('tema_undated_holdings_source_20261229.csv.gz',original_tema_holdings),
                         ('hack_source_20261229.csv.gz',source_hack)]:
        archive.write_gzip(audit/name,records)
    prev_hold_path=archive.DATA/(archive.snapshot_filename('holdings',target)+'.gz')
    if prev_hold_path.exists():
        prev_hack=[r for r in archive.rows(prev_hold_path) if r.get('etf')=='HACK']
        if prev_hack and not any(r.get('asof_adjustment') for r in prev_hack):
            archive.write_gzip(audit/'hack_original_20261228.csv.gz',prev_hack)
    with TemporaryDirectory() as td:
        folder=Path(td)
        for kind,records in [('meta',meta),('holdings',tema_holdings+hack)]:
            (folder/archive.snapshot_filename(kind,target)).write_bytes(archive.csv_bytes(records))
        result=archive.import_dir(folder,protect=True)
        if any(r['status']=='invalid' for r in result):raise RuntimeError(f'Import rejected: {result}')
    # Validate all five intended groups are present and the explicitly
    # requested HACK override is effective before removing the next-day copy.
    after_meta=archive.rows(archive.DATA/(archive.snapshot_filename('meta',target)+'.gz'))
    after_hold=archive.rows(prev_hold_path)
    if not TEMA.issubset({r.get('etf') for r in after_meta}):raise RuntimeError('TEMA metadata not restored')
    if not (TEMA|{'HACK'}).issubset({r.get('etf') for r in after_hold if r.get('asof_adjustment')}):
        raise RuntimeError('The requested adjusted holdings were not all restored')
    if to_remove:
        remaining=[r for r in next_rows if r.get('etf')!='HACK']
        if remaining:archive.write_gzip(next_path,remaining)
        else:next_path.unlink()
    archive.build_index()
    report={'status':'restored','effective_snapshot_date':target,
            'tema_metadata_etfs':sorted(TEMA),'tema_metadata_rows':len(meta),
            'tema_holdings_rows':len(tema_holdings),'hack_holdings_rows':len(hack),
            'removed_premature_hack_rows_from_20261229':len(to_remove),
            'source_commits':{'tema':request.get('tema_source_commit'),'holdings':request.get('source_commit')},
            'policy':'prior completed XNYS session; source date and date adjustment preserved',
            'archive_updates':result}
    (archive.DATA/'date-adjustment-20261228.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return report
