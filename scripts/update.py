"""Headless update; never label data with a future or unverified repair date."""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime
from zoneinfo import ZoneInfo
import argparse
import json
import collector as c
import archive

TZ = ZoneInfo('Asia/Taipei')
MARKET_TZ = ZoneInfo('America/New_York')


def market_today():
    return datetime.now(MARKET_TZ).strftime('%Y%m%d')


def checked_date(value, today):
    key = archive.datekey(value)
    if not key or key > today:
        raise ValueError(f'Invalid/future snapshot date: {value!r}; market today={today}')
    return key


def select_groups(df, kind, errors, today, target=None):
    """Reject future dates per ETF, and require exact dates when repairing."""
    col = 'holding_asof' if kind == 'holdings' else 'meta_asof'
    cols = ['issuer', 'etf'] if kind == 'leveraged' else ['etf']
    if df is None or df.empty or col not in df or 'etf' not in df:
        return c.pd.DataFrame()
    accepted = []
    group_cols = cols if 'issuer' in df else ['etf']
    for key, g in df.groupby(group_cols, sort=False, dropna=False):
        dates = {archive.datekey(v) for v in g[col]}
        if any(d > today for d in dates):
            errors.append(f'{kind} {key}: rejected future as-of dates {sorted(dates)}')
            continue
        if target and dates != {target}:
            errors.append(f'{kind} {key}: wanted {target}, source as-of {sorted(dates)}; retained archive')
            continue
        if kind != 'holdings':
            if '' in dates:
                errors.append(f'{kind} {key}: unverified as-of date; retained archive')
                continue
            metrics = [f for f in ('nav', 'aum_usd', 'shares_outstanding') if f in g]
            if not metrics or not g[metrics].notna().any().any():
                errors.append(f'{kind} {key}: no usable financial metrics; retained archive')
                continue
        accepted.append(g)
    return c.pd.concat(accepted, ignore_index=True) if accepted else df.iloc[:0].copy()


def normal_snapshots(tickers, output_dir, today, target=None):
    """Keep independent dated holdings/meta; exact-date repairs never relabel."""
    parts = {'holdings': [], 'meta': []}
    errors = []
    for ticker in c.parse_ticker_list(tickers):
        for kind, fetch in [
            ('holdings', lambda: c.fetch_etf_holdings(ticker, save_raw_dir=output_dir)),
            ('meta', lambda: c.fetch_etf_meta(ticker)),
        ]:
            try:
                df = fetch()
                if df is not None and not df.empty:
                    df = select_groups(df, kind, errors, today, target)
                    if df.empty:
                        continue
                    parts[kind].append(df)
                    if kind == 'meta' and ticker in {'CIBR', 'HACK', 'BUG'}:
                        missing = [k for k in ('nav', 'aum_usd', 'shares_outstanding')
                                   if k not in df or df[k].isna().any()]
                        if missing:
                            note = str(df['note'].iloc[0]) if 'note' in df else ''
                            errors.append(f'{ticker} meta: missing {", ".join(missing)}; {note}')
                else:
                    errors.append(f'{ticker} {kind}: empty result')
            except Exception as e:
                errors.append(f'{ticker} {kind}: {e}')
    result = {}
    for kind, frames in parts.items():
        if not frames:
            errors.append(f'{kind}: no usable requests, no file saved')
            continue
        df = c.pd.concat(frames, ignore_index=True)
        col = 'holding_asof' if kind == 'holdings' else 'meta_asof'
        keys = {archive.datekey(v) for v in df[col]} - {''}
        if not keys:
            errors.append(f'{kind}: no verified as-of date, no file saved')
            continue
        if len(keys) > 1:
            errors.append(f'{kind}: mixed as-of dates {sorted(keys)}')
        d = target or max(keys)
        fp = Path(output_dir) / f'{c.SNAPSHOT_PREFIX}_{kind}_{d}.csv'
        df.to_csv(fp, index=False, encoding='utf-8-sig')
        result[kind] = {'date': d, 'rows': len(df), 'etfs': int(df['etf'].nunique()), 'dates': sorted(keys)}
    return result, errors


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--tickers', default=c.DEFAULT_ETF_TICKERS)
    p.add_argument('--snapshot-date', default='', help='Recollect only this verified as-of date (YYYYMMDD)')
    p.add_argument('--invalid-snapshot-date', default='', help='Explicit future archive date to recover and remove')
    p.add_argument('--request-file', help='JSON with snapshot_date and optional invalid_snapshot_date')
    a = p.parse_args()
    if a.request_file:
        request = json.loads(Path(a.request_file).read_text())
        a.snapshot_date = request['snapshot_date']
        a.invalid_snapshot_date = request.get('invalid_snapshot_date', '')
    started = datetime.now(TZ).isoformat(timespec='seconds')
    today = market_today()
    repair = checked_date(a.snapshot_date, today) if a.snapshot_date else None
    bad = archive.datekey(a.invalid_snapshot_date) if a.invalid_snapshot_date else None
    if a.invalid_snapshot_date and (not repair or not bad or bad <= today):
        p.error('invalid-snapshot-date requires a valid repair date and a strictly future archive date')
    with TemporaryDirectory() as tmp:
        info, errors = normal_snapshots(a.tickers, tmp, today, repair)
        target = repair or info.get('meta', {}).get('date') or info.get('holdings', {}).get('date')
        if target:
            parts = {}
            for name, fn in [
                ('tradr', c.fetch_tradr_snapshot), ('direxion', c.fetch_direxion_snapshot),
                ('roundhill', c.fetch_roundhill_leveraged_snapshot), ('rex', c.fetch_rex_leveraged_snapshot),
                ('granite', c.fetch_graniteshares_leveraged_snapshot),
            ]:
                try:
                    df, err = fn(target)
                    errors.extend(err)
                    parts[name + '_df'] = select_groups(df, 'leveraged', errors, today, repair)
                except Exception as e:
                    errors.append(f'{name}: {e}')
            try:
                combined, fp = c.save_combined_leveraged_snapshot(tmp, target, **parts)
                info['leveraged'] = {'date': target, 'rows': len(combined),
                                     'etfs': int(combined[['issuer', 'etf']].drop_duplicates().shape[0]),
                                     'dates': sorted({archive.datekey(v) for v in combined['meta_asof']} - {''})}
            except Exception as e:
                errors.append(str(e))
        else:
            errors.append('No verified normal ETF date; leveraged target unknown. Archived data retained.')

        # Preserve independently verified rows from the mistaken archive as a
        # fallback only. Fresh official responses are imported afterwards.
        recovered = archive.recover_future_archive(bad, repair, today) if bad else []
        outcome = archive.import_dir(tmp, protect=True)
        # Delete the explicitly named future archive only after recovery and
        # after attempting to fetch all official sources; git history retains it.
        removed = archive.remove_future_archive(bad, today) if bad else []
        archive.build_index()
        idx = json.loads((archive.DATA / 'index.json').read_text())
        actual = {}
        for kind in ('meta', 'holdings', 'leveraged'):
            date = repair or info.get(kind, {}).get('date')
            if date:
                actual[kind] = next((d.get(kind) for d in idx['dates'] if d['date'] == date), None)
        summary = {'started_at_taipei': started,
                   'completed_at_taipei': datetime.now(TZ).isoformat(timespec='seconds'),
                   'requested_snapshot_date': repair,
                   'status': 'partial' if errors or len(info) < 3 else 'fetched',
                   'fetched': info, 'archived': actual, 'archive_updates': outcome,
                   'recovered_verified_rows': recovered, 'removed_invalid_files': removed,
                   'errors': errors}
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        (archive.DATA / 'last-run.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2))
        if repair:
            (archive.DATA / f'repair-{repair}.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
