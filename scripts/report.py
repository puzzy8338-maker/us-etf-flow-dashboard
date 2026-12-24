"""Original styled Excel report, using archived snapshots and no issuer network calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,json,gzip,shutil
import collector as c
import archive
p=argparse.ArgumentParser();p.add_argument('today');p.add_argument('compare');p.add_argument('--output',type=Path,default=Path.cwd());a=p.parse_args()
idx={d['date']:d for d in json.loads((archive.DATA/'index.json').read_text())['dates']}
a.output.mkdir(parents=True,exist_ok=True)
with TemporaryDirectory() as d:
    for date in (a.today,a.compare):
        for k in ('holdings','meta','leveraged'):
            part=idx[date].get(k)
            if not part:
                if k=='leveraged':continue
                raise ValueError(f'{date} missing {k}')
            filename=(c.LEVERAGED_SNAPSHOT_PREFIX if k=='leveraged' else c.SNAPSHOT_PREFIX+'_'+k)+'_'+date+'.csv'
            Path(d,filename).write_bytes(gzip.decompress((archive.DATA/part['file']).read_bytes()))
    result=c.run_compare(d,a.today,a.compare)
    dst=a.output/Path(result['report_file']).name
    shutil.copy2(result['report_file'],dst);print(dst)
