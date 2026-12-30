"""Build a separate mixed-date latest view for Pages; never modify dated archives."""
import argparse
import ast
import csv
import gzip
import hashlib
import io
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import archive

KINDS = ('meta', 'holdings', 'leveraged')
ROOT = Path(__file__).resolve().parents[1]


def configured_tickers(collector=ROOT/'scripts/collector.py'):
    """Read the configured normal ETF roster without importing the collector."""
    for node in ast.parse(Path(collector).read_text(encoding='utf-8-sig')).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'DEFAULT_ETF_TICKERS' for t in node.targets):
            value = ast.literal_eval(node.value)
            if isinstance(value, str):
                return {t.strip().upper() for t in value.split(',') if t.strip()}
    raise ValueError('DEFAULT_ETF_TICKERS not found as a literal list of symbols')


def completed_sessions(dates):
    """Use the same exchange calendar as the archival date policy."""
    import exchange_calendars as xcals
    import pandas as pd
    cal = xcals.get_calendar('XNYS')
    now = pd.Timestamp.now(tz='UTC')
    ordered = sorted(dates)
    sessions = cal.sessions_in_range(pd.Timestamp(ordered[0]), pd.Timestamp(ordered[-1]))
    return {s.strftime('%Y%m%d') for s in sessions if cal.session_close(s) <= now}


def read_verified_file(data_dir, entry, kind, date):
    info = entry[kind]
    path = data_dir/info['file']
    if path.parent != data_dir or not archive.key(path) or archive.key(path)[:2] != (date, kind):
        raise ValueError(f'Unexpected archive path: {path.name}')
    raw = archive.raw(path)
    expected = info.get('sha256')
    if expected and hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f'Archive checksum mismatch: {path.name}')
    rows = list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
    if len(rows) != info['rows'] or any(None in r for r in rows):
        raise ValueError(f'Archive row schema/count mismatch: {path.name}')
    return rows


def latest_groups(data_dir, entries, sessions, normal_tickers, skipped=None, history=None):
    """Select whole ETF groups newest-first from verified, completed-session archives.

    Holdings, fund metadata and leveraged metadata retain independent as-of dates.
    Do not fill a missing metric or security from a different date.
    """
    data_dir = Path(data_dir)
    chosen = {kind: {} for kind in KINDS}
    for entry in sorted(entries, key=lambda e: e['date'], reverse=True):
        d = archive.datekey(entry['date'])
        if not d or d not in sessions:
            continue
        for kind in KINDS:
            if not entry.get(kind):
                continue
            # Once the entire explicit normal universe is found, older files
            # cannot improve it. Leveraged issuer lists are dynamic.
            if history is None and kind != 'leveraged' and normal_tickers and len(chosen[kind]) == len(normal_tickers):
                continue
            col = 'holding_asof' if kind == 'holdings' else 'meta_asof'
            try:
                parsed = read_verified_file(data_dir, entry, kind, d)
            except (OSError, ValueError, KeyError, UnicodeError) as exc:
                if skipped is None:
                    raise
                skipped.append({'date':d, 'kind':kind, 'file':entry[kind].get('file',''), 'error':str(exc)})
                continue
            for key, rows in archive.grouped(parsed, kind).items():
                _, ticker = key
                if not ticker.strip():
                    continue
                if {archive.datekey(r.get(col)) for r in rows} != {d}:
                    continue
                if kind != 'holdings' and not any(archive.present(r.get(f)) for r in rows for f in ('nav', 'aum_usd', 'shares_outstanding')):
                    continue
                # All verified dated groups, including historical-only ETFs, are
                # indexed for as-of comparisons; no extra derived holdings copies.
                if history is not None:
                    group_id = '\0'.join(' '.join(v.split()) for v in key) if kind == 'leveraged' else ' '.join(ticker.split())
                    history[kind].setdefault(group_id, []).append(d)
                if key not in chosen[kind] and (kind == 'leveraged' or normal_tickers is None or ticker.upper() in normal_tickers):
                    chosen[kind][key] = (d, rows)
    return chosen


def build_latest(data_dir=archive.DATA, sessions=None, normal_tickers=None):
    data_dir = Path(data_dir)
    index = json.loads((data_dir/'index.json').read_text(encoding='utf-8'))
    entries = index['dates']
    if not entries:
        raise ValueError('No archive dates')
    if sessions is None:
        sessions = completed_sessions([x['date'] for x in entries])
    if normal_tickers is None:
        normal_tickers = configured_tickers()
    skipped = []
    history = {kind: {} for kind in KINDS}
    chosen = latest_groups(data_dir, entries, sessions, normal_tickers, skipped, history)
    all_dates = [d for groups in chosen.values() for d, _ in groups.values()]
    if not all_dates:
        raise ValueError('No verified completed-session ETF groups')
    anchor = max(all_dates)
    result = {'version': 2, 'date': anchor, 'synthetic': True,
              'history': history,
              'policy': 'most_recent_whole_verified_group_per_etf_and_kind_on_completed_XNYS_session',
              'generated_at_utc': datetime.now(timezone.utc).isoformat(),
              'normal_ticker_count': len(normal_tickers), 'skipped_files': skipped}
    for kind, groups in chosen.items():
        if not groups:
            continue
        rows = [r for key in sorted(groups) for r in groups[key][1]]
        counts = Counter(d for d, _ in groups.values())
        fn = f'latest_{kind}.csv.gz'
        payload = archive.csv_bytes(rows)
        (data_dir/fn).write_bytes(gzip.compress(payload, compresslevel=6, mtime=0))
        result[kind] = {'file': fn, 'rows': len(rows), 'etfs': len(groups),
                        'sha256': hashlib.sha256(payload).hexdigest(),
                        'dates': sorted(counts, reverse=True),
                        'date_counts': dict(sorted(counts.items(), reverse=True)),
                        'latest_etfs': counts.get(anchor, 0),
                        'fallback_etfs': len(groups) - counts.get(anchor, 0)}
        if kind != 'leveraged':
            result[kind]['missing_tracked'] = sorted(normal_tickers - {key[1].upper() for key in groups})
    (data_dir/'latest.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: result[k] for k in ('date', *KINDS) if k in result}, ensure_ascii=False))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=archive.DATA)
    args = parser.parse_args()
    build_latest(args.data_dir)
