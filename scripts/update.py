"""Headless equivalent of Colab fetch button; preserve original fetch functions."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,json,re,traceback
import collector as c
import archive
def main():
    p=argparse.ArgumentParser();p.add_argument('--tickers',default=c.DEFAULT_ETF_TICKERS);a=p.parse_args()
    with TemporaryDirectory() as tmp:
        h,m,hfile,mfile,complete,errors=c.fetch_and_save_snapshot(a.tickers,tmp)
        if m.empty or not c._collect_date_keys(m.get('meta_asof',[])) or not c._collect_date_keys(h.get('holding_asof',[])):
            raise RuntimeError('No dated meta/holdings; refusing fallback-date archive')
        d=re.search(r'_(\d{8})\.csv$',mfile)[1]
        parts={}
        for name,fn in [('tradr',c.fetch_tradr_snapshot),('direxion',c.fetch_direxion_snapshot),('roundhill',c.fetch_roundhill_leveraged_snapshot),('rex',c.fetch_rex_leveraged_snapshot),('granite',c.fetch_graniteshares_leveraged_snapshot)]:
            try:
                df,err=fn(d);parts[name+'_df']=df;errors.extend(err)
            except Exception as e:errors.append(f'{name}: {e}')
        try:c.save_combined_leveraged_snapshot(tmp,d,**parts)
        except Exception as e:errors.append(str(e))
        archive.import_dir(tmp,protect=True);archive.build_index()
        print(json.dumps({'meta_date':d,'strict_date':complete,'errors':errors},ensure_ascii=False,indent=2))
        summary={'meta_date':d,'strict_date':complete,'errors':errors,'holdings_rows':len(h),'meta_rows':len(m)}
        (archive.DATA/'last-run.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
