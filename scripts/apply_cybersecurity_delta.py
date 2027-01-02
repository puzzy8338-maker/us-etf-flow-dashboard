"""Apply a verified, normalized historical ETF delta without re-downloading sources.
Only complete dated groups for CIBR/HACK/BUG may be imported. Existing complete
groups are retained. The queue artifact contains facts, not raw issuer documents.
"""
import argparse
import gzip
import json
import math
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

import archive

TICKERS = ("CIBR", "HACK", "BUG")
HACK_DOC = "https://firestore.googleapis.com/v1/projects/amplify-etfs-data-feed/databases/(default)/documents/funds/HACK"
BUG_HISTORY = "https://globalxetfs.com.br/en/funds/bug/?download_data=true"
CIBR_HISTORY = "https://www.ftportfolios.com/Retail/Etf/EtfPriceHistory.aspx?Print=Y&Ticker=CIBR&begin={month}%2F1%2F{year}"


def num(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def session_days(start, end):
    import exchange_calendars as xcals
    import pandas as pd
    cal = xcals.get_calendar("XNYS")
    days = cal.sessions_in_range(pd.Timestamp(start), pd.Timestamp(end))
    now = pd.Timestamp(datetime.now(ZoneInfo("America/New_York"))).tz_convert("UTC")
    return [d.strftime("%Y%m%d") for d in days if cal.session_close(d) <= now]


def meta_complete(rows, d, t):
    if len(rows) != 1 or archive.datekey(rows[0].get("meta_asof")) != d:
        return False
    r = rows[0]
    metrics = ["nav", "aum_usd"] + ([] if t == "CIBR" else ["shares_outstanding"])
    return all((num(r.get(k)) or 0) > 0 for k in metrics)


def holdings_complete(rows, d):
    if len(rows) < 12 or any(archive.datekey(r.get("holding_asof")) != d for r in rows):
        return False
    if any(not (r.get("ticker") or r.get("name")) for r in rows):
        return False
    for r in rows:
        if num(r.get("shares_held")) is None:
            return False
        if num(r.get("weight_pct")) is None or num(r.get("market_value_usd")) is None:
            if not (r.get("etf") == "BUG" and r.get("name") == "CURRENCY CONTRACT - USD"
                    and not r.get("ticker") and r.get("holding_data_status") == "issuer_missing_currency_contract_valuation"
                    and not archive.present(r.get("weight_pct")) and not archive.present(r.get("market_value_usd"))):
                return False
    return 95 <= sum(num(r.get("weight_pct")) or 0 for r in rows) <= 105


def check_group(g, days):
    kind, d, t, rows = g["kind"], g["date"], g["etf"], g["rows"]
    if kind not in ("meta", "holdings") or d not in days or t not in TICKERS or not rows:
        raise ValueError("invalid group identity/date")
    if any(r.get("etf") != t for r in rows):
        raise ValueError("group contains unexpected ETF")
    iso = datetime.strptime(d, "%Y%m%d").date().isoformat()
    if kind == "meta":
        if not meta_complete(rows, d, t):
            raise ValueError("financial metrics incomplete")
        r = rows[0]
        if t == "CIBR":
            if archive.present(r.get("shares_outstanding")):
                raise ValueError("CIBR NAV history cannot certify shares")
            source = ("firsttrust_official_price_history", CIBR_HISTORY.format(month=int(d[4:6]), year=d[:4]))
        elif t == "HACK":
            source = ("amplify_official_firestore_daily", HACK_DOC + "/daily/" + iso)
        else:
            source = ("globalx_official_trading_history", BUG_HISTORY)
        if (r.get("meta_source"), r.get("source_url")) != source:
            raise ValueError("financial source does not match ETF/date")
        if t != "CIBR":
            shares = num(r.get("shares_outstanding"))
            if shares != int(shares):
                raise ValueError("non-integer shares outstanding")
    else:
        if t == "CIBR" or not holdings_complete(rows, d):
            raise ValueError("unverified full holdings")
        if t == "HACK":
            allowed = {("amplify_official_firestore_holdings", HACK_DOC + "/holdings/" + iso)}
        else:
            allowed = {("globalx_official_full_csv", "https://assets.globalxetfs.com/" + p + f"/bug_full-holdings_{d}.csv")
                       for p in ("funds/holdings", "holdings")}
        if any((r.get("holding_source"), r.get("source_url")) not in allowed for r in rows):
            raise ValueError("holding source does not match ETF/date")
    return kind, d, t


def read_group_file(kind, d):
    p = archive.DATA / (archive.snapshot_filename(kind, d) + ".gz")
    return archive.grouped(archive.rows(p), kind) if p.exists() else {}


def coverage(days):
    out = {t: {"meta": [], "shares": [], "holdings": []} for t in TICKERS}
    for d in days:
        for kind in ("meta", "holdings"):
            groups = read_group_file(kind, d)
            for t in TICKERS:
                rows = groups.get(("", t), [])
                col = "meta_asof" if kind == "meta" else "holding_asof"
                if not rows or any(archive.datekey(r.get(col)) != d for r in rows):
                    continue
                out[t][kind].append(d)
                if kind == "meta" and any((num(r.get("shares_outstanding")) or 0) > 0 for r in rows):
                    out[t]["shares"].append(d)
    return out


def apply(path):
    payload = json.loads(gzip.decompress(Path(path).read_bytes()))
    start, end = payload["start"], payload["end"]
    if payload.get("version") != 1 or archive.datekey(start) != start or archive.datekey(end) != end or start>end:
        raise ValueError("invalid delta manifest")
    days = session_days(start, end)
    if days != payload["sessions"] or not days:
        raise ValueError("manifest trading calendar mismatch")
    # Validate every candidate before any writes.
    seen = set()
    for g in payload["groups"]:
        key = check_group(g, days)
        if key in seen:
            raise ValueError("duplicate dated ETF group")
        seen.add(key)
    before = coverage(days)
    candidates = {}
    snapshots = {}
    for g in payload["groups"]:
        key = g["kind"], g["date"]
        groups = snapshots.setdefault(key, read_group_file(*key))
        rs = groups.get(("", g["etf"]), [])
        if (meta_complete(rs,g["date"],g["etf"]) if g["kind"]=="meta" else holdings_complete(rs,g["date"])):
            continue
        candidates.setdefault(key, []).extend(g["rows"])
    accepted = 0
    with TemporaryDirectory() as tmp:
        for (kind,d), rows in candidates.items():
            p = Path(tmp) / archive.snapshot_filename(kind, d)
            p.write_bytes(archive.csv_bytes(rows))
        outcome = archive.import_dir(tmp, protect=True)
        if any(x["status"] == "invalid" for x in outcome):
            raise RuntimeError(outcome)
        for x in outcome:
            accepted += x.get("accepted_groups",0)
    # Ensure every pre-existing unrelated group remains unchanged, even if
    # archive columns expanded; compare nonempty values rather than padding.
    def normalized(rs):
        return [{k:v for k,v in row.items() if v not in ("",None)} for row in rs]
    for (kind,d), prior in snapshots.items():
        actual = read_group_file(kind,d)
        for k,rs in prior.items():
            if k[1] not in TICKERS and normalized(rs)!=normalized(actual.get(k,[])):
                raise RuntimeError("unrelated group changed")
            if k[1] in TICKERS:
                complete = meta_complete(rs,d,k[1]) if kind=="meta" else holdings_complete(rs,d)
                if complete and normalized(rs)!=normalized(actual.get(k,[])):
                    raise RuntimeError("existing complete group changed")
        p = archive.DATA / (archive.snapshot_filename(kind,d)+".gz")
        if p.exists() and not archive.stats(p)["strict"]:
            raise RuntimeError("non-strict snapshot date after import")
    after = coverage(days)
    for t in TICKERS:
        for k, old in before[t].items():
            if not set(old).issubset(after[t][k]):
                raise RuntimeError("archive coverage regression")
    archive.build_index()
    report = {"start":start,"end":end,"sessions":days,"before":before,"after":after,
        "missing":{t:{k:[d for d in days if d not in ds] for k,ds in a.items()} for t,a in after.items()},
        "download_errors":payload["download_errors"],"parse_errors":payload["parse_errors"],
        "candidate_groups":len(payload["groups"]),"merged_groups":accepted,
        "holding_data_exceptions":[{"etf":g["etf"],"date":g["date"],"status":status,
          "rows":sum(r.get("holding_data_status")==status for r in g["rows"])}
          for g in payload["groups"] if g["kind"]=="holdings"
          for status in sorted({r["holding_data_status"] for r in g["rows"] if r.get("holding_data_status")})],
        "limitations":["CIBR daily shares and full holdings remain unavailable before existing archives; NAV/AUM only.",
          "No third-party API credentials, estimates, or raw issuer documents used.",
          "Existing complete groups and unrelated ETF groups retained."],
        "generated_at_taipei":payload["generated_at_taipei"],
        "imported_at_taipei":datetime.now(ZoneInfo("Asia/Taipei")).isoformat(timespec="seconds")}
    dest = archive.DATA / f"cybersecurity_backfill_{start}_{end}.json"
    dest.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Verified coverage", {t:{k:len(v) for k,v in a.items()} for t,a in after.items()},
          "download errors",len(report["download_errors"]),"parse errors",len(report["parse_errors"]),flush=True)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("delta",type=Path)
    args = p.parse_args()
    apply(args.delta)
