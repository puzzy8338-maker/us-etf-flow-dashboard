"""One-time lossless-by-date normalization plus verified 2026-12-24 recovery.

All original files remain in Git history. Rejected/undated rows are also stored
under docs/data/unverified, which is deliberately excluded from the date index.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
import argparse
import json
import re
import subprocess
import archive


def info_for(index, date):
    entry=next((e for e in index.get('dates',[]) if e['date']==date),{})
    return {k:{'etfs':v['etfs'],'rows':v['rows'],
               'exact_etfs':v['etfs']-len(v.get('mismatch_etfs',[])),
               'dates':v['dates']} for k,v in entry.items()
            if k in ('meta','holdings','leveraged')}


def stage_file(folder, source, kind, actual_date, data):
    fp=folder/archive.snapshot_filename(kind,actual_date)
    # Retain provenance only for moved rows, rather than altering valid legacy rows.
    material=[dict(r,archive_source_snapshot=source) for r in data]
    fp.write_bytes(archive.csv_bytes(material))


def merge_stage(folder):
    result=archive.import_dir(folder,protect=True)
    if any(x['status']=='invalid' for x in result):
        raise RuntimeError(f'Strict import rejected stage: {result}')
    return result


def normalize(recovery_commit=None,recovery_date='20261224',backup_files=None,today=None):
    today=today or archive.market_today()
    if not archive.datekey(recovery_date) or recovery_date>today:
        raise ValueError('Invalid recovery date')
    before=json.loads((archive.DATA/'index.json').read_text()) if (archive.DATA/'index.json').exists() else {'dates':[]}
    # Load the protected historical Git object before mutating current archives.
    originals={}
    if recovery_commit:
        if not re.fullmatch(r'[a-f0-9]{40}',recovery_commit):
            raise ValueError('Expected full verified recovery commit SHA')
        check=subprocess.run(['git','cat-file','-e',recovery_commit+'^{commit}'],capture_output=True)
        if check.returncode:
            subprocess.run(['git','fetch','--no-tags','--depth=1','origin',recovery_commit],check=True)
        import gzip,io,csv
        for kind,filename in {
            'meta':'spdr_tema_tech_etf_meta_20261228.csv.gz',
            'holdings':'spdr_tema_tech_etf_holdings_20261228.csv.gz',
            'leveraged':'leveraged_etf_meta_20261228.csv.gz',
        }.items():
            payload=subprocess.check_output(['git','show',f'{recovery_commit}:docs/data/{filename}'])
            originals[filename]=(kind,list(csv.DictReader(io.StringIO(gzip.decompress(payload).decode('utf-8-sig')))))
    if backup_files:  # local regression tests, no network
        for p in backup_files:
            _,kind,_=archive.key(p)
            originals[p.name]=(kind,archive.rows(p))

    source_files=[p for p in sorted(archive.DATA.glob('*.csv.gz')) if archive.key(p)]
    updated=[]; migrated=Counter(); quarantined=Counter(); backup=Counter()
    with TemporaryDirectory() as temp:
        root=Path(temp)
        stages=[]
        # First remove wrong-day groups from original snapshots; retain all
        # recoverable rows in staging; preserve non-verifiable groups verbatim.
        for i,p in enumerate(source_files):
            date,kind,_=archive.key(p)
            data=archive.rows(p)
            dated,rejected=archive.partition_records(data,kind,today)
            if not rejected and set(dated)=={date} and dated[date]==data:
                continue
            if rejected:
                target=archive.DATA/'unverified'/p.name
                # Migration is idempotent; never discard already quarantined
                # groups in the event that a snapshot is repaired again later.
                old=archive.rows(target) if target.exists() else []
                keyed=archive.grouped(old,kind)
                for k,rs in archive.grouped(rejected,kind).items():
                    keyed.setdefault(k,rs)
                archive.write_gzip(target,[r for rs in keyed.values() for r in rs])
                quarantined[kind]+=len(archive.grouped(rejected,kind))
            rows_here=dated.pop(date,[])
            if rows_here:archive.write_gzip(p,rows_here)
            else:p.unlink()
            for actual,rs in dated.items():
                folder=root/f'source-{i}-{actual}'
                folder.mkdir()
                stage_file(folder,p.name,kind,actual,rs)
                stages.append(folder)
                migrated[f'{actual}:{kind}']+=len(archive.grouped(rs,kind))
            updated.append(p.name)
        # Only use data actually dated 12/24 from the prior revision; do not
        # assume the filename date or reconstruct absent values.
        for j,(name,(kind,data)) in enumerate(originals.items()):
            dated,_=archive.partition_records(data,kind,today)
            exact=dated.get(recovery_date,[])
            if exact:
                folder=root/f'backup-{j}'
                folder.mkdir()
                stage_file(folder,(recovery_commit or 'backup')+':'+name,kind,recovery_date,exact)
                stages.append(folder)
                backup[kind]+=len(archive.grouped(exact,kind))
        imports=[]
        for folder in stages:imports.extend(merge_stage(folder))
    archive.build_index()
    after=json.loads((archive.DATA/'index.json').read_text())
    bad=[(e['date'],k) for e in after['dates'] for k in ('meta','holdings','leveraged') if k in e and not e[k]['strict']]
    if bad:raise RuntimeError(f'Archive still contains nonmatching dates: {bad}')
    report={'status':'normalized','recovery_date':recovery_date,'recovery_commit':recovery_commit,
            'original_dates':len(before.get('dates',[])),'final_dates':len(after['dates']),
            'source_files_scanned':len(source_files),'normalized_source_files':len(updated),
            'moved_groups_by_date_and_kind':dict(migrated),'quarantined_groups_by_kind':dict(quarantined),
            'verified_backup_groups':dict(backup),
            'before':{d:info_for(before,d) for d in ('20261224','20261228','20261229')},
            'after':{d:info_for(after,d) for d in ('20261224','20261228','20261229')},
            'invalid_remaining':bad,'verified_group_imports':imports}
    (archive.DATA/f'archive-repair-{recovery_date}.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!='verified_group_imports'},ensure_ascii=False,indent=2))
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--recovery-commit',required=True)
    p.add_argument('--recovery-date',default='20261224')
    a=p.parse_args()
    normalize(a.recovery_commit,a.recovery_date)
