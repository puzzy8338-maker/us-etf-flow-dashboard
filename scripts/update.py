"""Headless update: publish incomplete dated snapshots without inventing missing dates."""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime
from zoneinfo import ZoneInfo
import argparse,json
import collector as c
import archive

TZ = ZoneInfo('Asia/Taipei')

def normal_snapshots(tickers, output_dir):
    """Keep independent dated holdings/meta even if one group fails completely."""
    parts={'holdings': [], 'meta': []}
    errors=[]
    for ticker in c.parse_ticker_list(tickers):
        for kind, fetch in [('holdings',lambda: c.fetch_etf_holdings(ticker, save_raw_dir=output_dir)), ('meta',lambda: c.fetch_etf_meta(ticker))]:
            try:
                df=fetch()
                if df is not None and not df.empty:
                    parts[kind].append(df)
                    # Explicitly report missing daily fund metrics; partial results remain usable.
                    if kind=='meta' and ticker in {'CIBR','HACK','BUG'}:
                        missing=[k for k in ('nav','aum_usd','shares_outstanding')
                                 if k not in df or df[k].isna().any()]
                        if missing:
                            note=str(df['note'].iloc[0]) if 'note' in df else ''
                            errors.append(f'{ticker} meta: missing {", ".join(missing)}; {note}')
                else: errors.append(f'{ticker} {kind}: empty result')
            except Exception as e: errors.append(f'{ticker} {kind}: {e}')
    result={}
    for kind, frames in parts.items():
        if not frames:
            errors.append(f'{kind}: all requests failed, no file saved')
            continue
        df=c.pd.concat(frames,ignore_index=True)
        col='holding_asof' if kind=='holdings' else 'meta_asof'
        keys=set(c._collect_date_keys(df[col].dropna().tolist())) if col in df else set()
        if not keys:
            errors.append(f'{kind}: no verified as-of date, no file saved')
            continue
        if len(keys)>1: errors.append(f'{kind}: mixed as-of dates {sorted(keys)}')
        d=max(keys)
        fp=Path(output_dir)/f'{c.SNAPSHOT_PREFIX}_{kind}_{d}.csv'
        df.to_csv(fp,index=False,encoding='utf-8-sig')
        result[kind]={'date':d,'rows':len(df),'etfs':int(df['etf'].nunique()),'dates':sorted(keys)}
    return result, errors

def main():
    p=argparse.ArgumentParser();p.add_argument('--tickers',default=c.DEFAULT_ETF_TICKERS);a=p.parse_args()
    started=datetime.now(TZ).isoformat(timespec='seconds')
    with TemporaryDirectory() as tmp:
        info,errors=normal_snapshots(a.tickers,tmp)
        meta=info.get('meta',{});holdings=info.get('holdings',{})
        target=meta.get('date') or holdings.get('date')
        if target:
            parts={}
            for name,fn in [('tradr',c.fetch_tradr_snapshot),('direxion',c.fetch_direxion_snapshot),('roundhill',c.fetch_roundhill_leveraged_snapshot),('rex',c.fetch_rex_leveraged_snapshot),('granite',c.fetch_graniteshares_leveraged_snapshot)]:
                try:
                    df,err=fn(target);parts[name+'_df']=df;errors.extend(err)
                except Exception as e:errors.append(f'{name}: {e}')
            try:
                combined,fp=c.save_combined_leveraged_snapshot(tmp,target,**parts)
                info['leveraged']={'date':target,'rows':len(combined),'etfs':int(combined[['issuer','etf']].drop_duplicates().shape[0])}
            except Exception as e:errors.append(str(e))
        else:
            errors.append('No dated normal ETF result; leveraged target date unknown. Archived data retained.')
        outcome=archive.import_dir(tmp,protect=True)
        archive.build_index()
        # Include actual archived state and timestamps, not just the latest fetch attempt.
        idx=json.loads((archive.DATA/'index.json').read_text())
        actual={}
        for kind,part in info.items():
            actual[kind]=next((d.get(kind) for d in idx['dates'] if d['date']==part['date']),None)
        summary={'started_at_taipei':started,'completed_at_taipei':datetime.now(TZ).isoformat(timespec='seconds'),
                 'status':'partial' if errors or len(info)<3 else 'fetched',
                 'fetched':info,'archived':actual,'archive_updates':outcome,'errors':errors}
        print(json.dumps(summary,ensure_ascii=False,indent=2))
        (archive.DATA/'last-run.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
