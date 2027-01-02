"""Recover dated CIBR/HACK/BUG archives from official issuer history.

Third-party account-only APIs are not called by this script. Official
historical sources are preferred; never estimate an unpublished share count.
The optional local directory contains downloaded source files, not repo data.
"""
import argparse
import csv
import io
import json
import time
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
import requests

import archive
import cybersecurity as c
import ssga_xl as ss

TICKERS = ("CIBR", "HACK", "BUG")
BUG_HISTORY = c.BUG_BR + "?download_data=true"
CIBR_HISTORY = "https://www.ftportfolios.com/Retail/Etf/EtfPriceHistory.aspx?Print=Y&Ticker=CIBR&begin={month}%2F1%2F{year}"


def cibr_history(content, source, days, today):
    """First Trust publishes rounded NAV and net assets, not shares."""
    doc = c.document(content)
    if "First Trust Nasdaq Cybersecurity ETF (CIBR)" not in c.visible(doc):
        raise ValueError("CIBR history fund identity not verified")
    expected = ["date", "marketprice1", "netassetvalue2", "bidaskmidpoint", "volume1", "netassets2"]
    output = []
    for _, rows in c.tables(doc):
        for i, row in enumerate(rows):
            if [c.key(x) for x in row] != expected:
                continue
            for r in rows[i+1:]:
                if len(r) != 6:
                    continue
                d = c.day(r[0], today)
                if d.strftime("%Y%m%d") not in days:
                    continue
                if c.number(r[2]) is None or c.number(r[5]) is None:
                    raise ValueError("CIBR dated NAV/net assets missing")
                output.append(c.meta("CIBR", d, "firsttrust_official_price_history", source,
                    nav=r[2], assets=r[5], note="Official historical NAV (rounded to cents) and net assets; exact shares outstanding not published.",
                    market_price=c.number(r[1])))
    if not output:
        raise ValueError("CIBR history table/selected trading sessions not found")
    return pd.concat(output, ignore_index=True)


def bug_history(content, days, today):
    """The regional issuer's Trading History CSV directly lists daily shares."""
    if isinstance(content, bytes):
        content = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(content))
    required = {"date", "ticker", "nav", "net_assets", "shares_outstanding", "volume"}
    if not required.issubset(reader.fieldnames or []):
        raise ValueError("BUG official trading CSV missing required fields")
    output = []
    seen = set()
    for r in reader:
        if r["ticker"] != "BUG":
            raise ValueError("unexpected fund in BUG official trading history")
        d = c.day(r["date"], today)
        key = d.strftime("%Y%m%d")
        # Weekends and holidays are repeated by this source; trading calendar
        # is authoritative, and a session with no trading volume is skipped.
        if key not in days or c.number(r["volume"]) is None:
            continue
        if key in seen:
            raise ValueError("duplicate BUG trading history date " + key)
        seen.add(key)
        out = c.meta("BUG", d, "globalx_official_trading_history", BUG_HISTORY,
            nav=r["nav"], assets=r["net_assets"], shares=r["shares_outstanding"],
            note="Issuer's official regional trading-history CSV; shares outstanding directly published, not estimated.")
        if not out[["nav", "aum_usd", "shares_outstanding"]].notna().all(axis=None):
            raise ValueError("incomplete BUG dated financial metrics " + key)
        output.append(out)
    if not output:
        raise ValueError("no BUG trading history in selected sessions")
    return pd.concat(output, ignore_index=True)


def parse_bug_history_holdings(content, url, expected, today):
    """Recover two well-defined issuer data issues without inventing fields.

    A complete, exactly doubled portfolio can be deduplicated safely. Currency
    contracts that the issuer reports with quantity but no weight/value remain
    on the disclosed holdings list with blank valuations and an explicit flag.
    All other missing values are rejected.
    """
    from collections import Counter
    try:
        return c.parse_bug_csv(content, url, expected, today)
    except ValueError as original:
        if isinstance(content, bytes):
            content = content.decode("utf-8-sig")
        raw = list(csv.reader(io.StringIO(content.lstrip("\ufeff"))))
        if not raw or not any("global x cybersecurity etf" in c.text(" ".join(r)).lower() for r in raw[:3]):
            raise original
        d = c.match_date(r"Fund Holdings Data as of", " ".join(" ".join(r) for r in raw[:5]), today)
        if d != expected:
            raise original
        header = next((i for i,r in enumerate(raw) if [c.key(k) for k in r] ==
            ["ofnetassets","ticker","name","sedol","marketprice","sharesheld","marketvalue"]),None)
        if header is None:
            raise original
        records = [tuple(r) for r in raw[header+1:] if len(r)==7 and r[2]]
        counts = Counter(records)
        if records and set(counts.values()) == {2}:
            # Require every position to occur exactly twice and the normal
            # full-fund validation to pass after exact deduplication.
            stream = io.StringIO(newline="")
            writer = csv.writer(stream,lineterminator="\n")
            writer.writerows(raw[:header+1])
            writer.writerows(dict.fromkeys(records))
            out = c.parse_bug_csv(stream.getvalue(),url,expected,today)
            out["holding_data_status"] = "issuer_duplicate_rows_removed"
            out["holding_note"] = "Every original position was exactly duplicated; one copy retained."
            return out
        rows = []
        missing_count = 0
        for w,t,n,sedol,_,shares,mv in records:
            row = c.holding("BUG",d,"globalx_official_full_csv",url,ticker=t,name=n,sedol=sedol,
                shares_held=shares,weight_pct=w,market_value_usd=mv)
            missing = [k for k in ("shares_held","weight_pct","market_value_usd") if row[k] is None]
            if missing:
                if (c.text(n).upper() != "CURRENCY CONTRACT - USD" or c.text(t) or
                        missing != ["weight_pct","market_value_usd"] or c.text(w) or c.text(mv)):
                    raise original
                row["asset_class"] = "Currency contract"
                row["holding_data_status"] = "issuer_missing_currency_contract_valuation"
                row["holding_note"] = "Issuer published quantity only; missing weight and market value retained blank."
                missing_count += 1
            rows.append(row)
        if len(rows)<12 or not missing_count or not 95<=sum(r["weight_pct"] for r in rows if r["weight_pct"] is not None)<=105:
            raise original
        return pd.DataFrame(rows)

def coverage(days):
    result = {t: {"meta": [], "shares": [], "holdings": []} for t in TICKERS}
    for d in days:
        for kind in ("meta", "holdings"):
            p = archive.DATA / (archive.snapshot_filename(kind, d) + ".gz")
            if not p.exists():
                continue
            groups = archive.grouped(archive.rows(p), kind)
            for t in TICKERS:
                rs = groups.get(("", t), [])
                if not rs or any(archive.datekey(r.get("meta_asof" if kind == "meta" else "holding_asof")) != d for r in rs):
                    continue
                result[t][kind].append(d)
                if kind == "meta" and any(archive.present(r.get("shares_outstanding")) for r in rs):
                    result[t]["shares"].append(d)
    return result


def backfill(start, end, local_dir=None, now=None, verified_us_snapshot=None):
    now = now or datetime.now(c.TZ)
    start, end = ss.date_key(start), ss.date_key(end)
    if not start or not end or start > end:
        raise ValueError("invalid date range")
    days = [d.strftime("%Y%m%d") for d in pd.date_range(pd.Timestamp(start), pd.Timestamp(end))
            if ss.completed_session(d.strftime("%Y%m%d"), now)]
    if not days:
        raise ValueError("no completed sessions")
    today = now.astimezone(c.ET).date()
    local = Path(local_dir) if local_dir else None
    before = coverage(days)
    data = {"meta": [], "holdings": []}
    errors = []
    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0"})

    def download(name, url):
        if local:
            return (local / name).read_bytes()
        r = session.get(url, timeout=35)
        r.raise_for_status()
        return r.content

    def add(kind, ticker, func, expected=None):
        try:
            df = func()
            col = "meta_asof" if kind == "meta" else "holding_asof"
            keys = set(df[col].map(ss.date_key))
            if set(df.etf) != {ticker} or not keys.issubset(days) or (expected and keys != {expected}):
                raise ValueError("source ticker/date does not match requested archive")
            if not df.empty:
                data[kind].append(df)
                print(kind, ticker, len(df), min(keys), max(keys), flush=True)
        except Exception as e:
            errors.append({"ticker": ticker, "kind": kind, "date": expected, "error": str(e)})
            print("SKIP", ticker, kind, expected, e, flush=True)

    for month in sorted({d[:6] for d in days}):
        url = CIBR_HISTORY.format(month=int(month[4:]), year=month[:4])
        name = "CIBR_history_" + month + ".html"
        add("meta", "CIBR", lambda: cibr_history(download(name, url), url, days, today))
    add("meta", "BUG", lambda: bug_history(download("BUG_history_br", BUG_HISTORY), days, today))
    for d in days:
        iso = datetime.strptime(d, "%Y%m%d").date()
        for kind, coll, parse in (("meta", "daily", c.parse_hack_daily), ("holdings", "holdings", c.parse_hack_holdings)):
            if d not in before["HACK"][kind] or (kind == "meta" and d not in before["HACK"]["shares"]):
                url = c.HACK_DOC + "/" + coll + "/" + iso.isoformat()
                add(kind, "HACK", lambda: parse(json.loads(download(f"HACK_{coll}_{d}.json", url)), today), d)
                if not local:
                    time.sleep(.3)
        if d not in before["BUG"]["holdings"]:
            url = c.BUG_CSV.format(date=d)
            add("holdings", "BUG", lambda: parse_bug_history_holdings(download("BUG_holdings_" + d + ".csv", url), url, iso, today), d)
            if not local:
                time.sleep(.3)

    # The regional trading-history CSV may lag the current US fund page by
    # one session. Use an independently verified, same-date official US
    # page snapshot only when explicitly supplied (e.g., HTTP 429).
    if verified_us_snapshot:
        o = json.loads(Path(verified_us_snapshot).read_text(encoding="utf-8"))
        source = o["source_url"]
        if o["ticker"] != "BUG" or source.split("?")[0] != c.BUG_US:
            raise ValueError("invalid verified BUG US snapshot source")
        d = c.day(o["date"], today)
        add("meta", "BUG", lambda: c.meta("BUG", d, "globalx_us_fund_page", source,
            nav=o["nav"], assets=o["aum"], shares=o["shares"],
            note="Independently verified official US fund-page snapshot; AUM/NAV displayed rounded. Direct page returned HTTP 429."),
            d.strftime("%Y%m%d"))
    elif not local:
        try:
            page = download("bug_us", c.BUG_US)
            df = c.parse_bug_us_meta(page, today)
            d = ss.date_key(df.meta_asof.iloc[0])
            if d in days and df.shares_outstanding.notna().all():
                add("meta", "BUG", lambda: df, d)
        except Exception as e:
            errors.append({"ticker": "BUG", "kind": "meta", "error": str(e)})

    with TemporaryDirectory() as tmp:
        for kind, frames in data.items():
            if not frames:
                continue
            col = "meta_asof" if kind == "meta" else "holding_asof"
            df = pd.concat(frames, ignore_index=True)
            if kind == "meta":
                # Prefer complete historical metrics from the regional CSV
                # over a rounded latest-page row if both cover the same day.
                df = df.drop_duplicates(["etf", col], keep="first")
            for d, g in df.groupby(df[col].map(ss.date_key)):
                (Path(tmp) / archive.snapshot_filename(kind, d)).write_bytes(g.to_csv(index=False, lineterminator="\n").encode("utf-8-sig"))
        outcome = archive.import_dir(tmp, protect=True)
        if any(x["status"] == "invalid" for x in outcome):
            raise RuntimeError(outcome)
    after = coverage(days)
    archive.build_index()
    report = {"start": start, "end": end, "sessions": days, "before": before, "after": after,
        "missing": {t: {k: [d for d in days if d not in ds] for k, ds in a.items()} for t, a in after.items()},
        "errors": errors,
        "source_urls": {"CIBR_history": CIBR_HISTORY, "HACK_dated_documents": c.HACK_DOC,
            "BUG_trading_history": BUG_HISTORY, "BUG_dated_holdings": c.BUG_CSV, "BUG_US_current": c.BUG_US},
        "limitations": ["Equibles and Sparcero API requests without credentials returned HTTP 401; no third-party data imported.",
            "CIBR official pricing history lacks shares outstanding and full historical holdings. No estimates or fabricated holdings.",
            "BUG regional CSV repeats weekend/holiday rows, which are excluded using XNYS trading sessions.",
            "Existing archived full ETF groups are protected; no raw issuer documents committed."],
        "updated_at_taipei": now.isoformat(timespec="seconds")}
    path = archive.DATA / f"cybersecurity_backfill_{start}_{end}.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Coverage:", {t: {k: len(v) for k, v in a.items()} for t, a in after.items()}, "Errors:", len(errors), flush=True)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start", required=True)
    p.add_argument("--end", required=True)
    p.add_argument("--local-dir", type=Path)
    p.add_argument("--verified-us-snapshot", type=Path)
    a = p.parse_args()
    backfill(a.start, a.end, a.local_dir, verified_us_snapshot=a.verified_us_snapshot)
