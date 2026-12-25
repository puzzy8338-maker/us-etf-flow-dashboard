"""CIBR, HACK and BUG – provider-specific official data adapters.

Keep actual dates independently, never turn an estimate into shares outstanding.
Use whole-fund holdings only; missing/invalid sources are retried by the next schedule.
"""
from datetime import datetime
from zoneinfo import ZoneInfo
import csv
import io
import math
import re
from dateutil import parser
from lxml import html
import pandas as pd

TZ=ZoneInfo("Asia/Taipei")
ET=ZoneInfo("America/New_York")
CIBR_H="https://www.ftportfolios.com/Retail/Etf/EtfHoldings.aspx?Ticker=CIBR"
CIBR_M="https://www.ftportfolios.com/Retail/Etf/EtfSummary.aspx?Ticker=CIBR"
HACK_H="https://amplifyetfs.com/hack-holdings/"
HACK_M="https://amplifyetfs.com/hack/"
# Public dated documents read by Amplify's official website holdings-download widget.
HACK_DOC="https://firestore.googleapis.com/v1/projects/amplify-etfs-data-feed/databases/(default)/documents/funds/HACK"
BUG_US="https://www.globalxetfs.com/funds/bug"
BUG_BR="https://globalxetfs.com.br/en/funds/bug/"
BUG_CSV="https://assets.globalxetfs.com/funds/holdings/bug_full-holdings_{date}.csv"
NAMES={"CIBR":"First Trust Nasdaq Cybersecurity ETF","HACK":"Amplify Cybersecurity ETF","BUG":"Global X Cybersecurity ETF"}
PROVIDERS={"CIBR":"firsttrust","HACK":"amplify","BUG":"globalx"}
DATE=r"(?:20\d{2}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}/\d{1,2}/(?:20\d{2}|\d{2})|[A-Za-z]{3,9}\.?\s+\d{1,2},?\s+20\d{2})"
NUM=r"[-+]?\s*\$?\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:billion|million|thousand|[KMB])\b)?"

def text(v):
    return " ".join(str(v or "").replace("\u00a0"," ").split())

def number(v):
    if v is None or v is pd.NA: return None
    if isinstance(v,(int,float)): return float(v) if math.isfinite(v) else None
    s=text(v).replace(",","").replace("$","").replace("%","").strip()
    if s.startswith("(") and s.endswith(")"): s="-"+s[1:-1]
    m=re.fullmatch(r"([+-]?\s*\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(thousand|million|billion|[kmb])?",s,re.I)
    if not m:return None
    n=float(m[1].replace(" ",""))
    u=(m[2] or "").lower()
    return n*{"":1,"k":1e3,"thousand":1e3,"m":1e6,"million":1e6,"b":1e9,"billion":1e9}[u]

def day(v, today=None):
    s=text(v)
    if not s: raise ValueError("missing official as-of date")
    if not re.fullmatch(DATE,s,re.I):raise ValueError(f"invalid as-of date: {s}")
    d=parser.parse(s).date()
    if d>(today or datetime.now(ET).date()):raise ValueError(f"future as-of date rejected: {d}")
    return d

def match_date(pattern, s, today=None):
    m=re.search(pattern+rf"\s*({DATE})",s,re.I)
    if not m:raise ValueError("official date label not found: "+pattern)
    return day(m[1],today)

def document(s):
    doc=html.fromstring(s)
    for e in doc.xpath("//script|//style|//noscript"):e.drop_tree()
    return doc

def visible(node):
    return text(" ".join(node.itertext()))

def tables(doc):
    for table in doc.xpath("//table"):
        rows=[]
        for tr in table.xpath("./thead/tr|./tbody/tr|./tfoot/tr|./tr"):
            cells=[visible(cell) for cell in tr.xpath("./th|./td")]
            if cells:rows.append(cells)
        if rows:yield table,rows

def key(s):return re.sub(r"[^a-z0-9]+","",text(s).lower())

def pair_table(doc, required):
    req={key(x) for x in required}
    for table,rows in tables(doc):
        kv={key(r[0]):r[1] for r in rows if len(r)==2}
        if req.issubset(kv):return table,kv
    raise ValueError("fund information table missing: "+", ".join(required))

def holding(fund_ticker,d,src,url,**values):
    row={"etf":fund_ticker,"holding_asof":d.strftime("%Y/%m/%d"),"ticker":"","name":"",
         "shares_held":None,"weight_pct":None,"market_value_usd":None,"cusip":"","isin":"",
         "sedol":"","sector":"","industry":"","asset_class":"","country":"","currency":"",
         "holding_source":src,"source_url":url,"fetched_at_taipei":datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")}
    row.update(values)
    for k in ("shares_held","weight_pct","market_value_usd"):row[k]=number(row[k])
    row["ticker"]=text(row["ticker"]).upper()
    row["name"]=text(row["name"])
    return row

def validate_holdings(rows, minimum=12):
    # Defensive check against parsing the top-ten table, missing shares, or all-zero data.
    if len(rows)<minimum:raise ValueError(f"full holdings not verified: only {len(rows)} rows")
    if any(not r["name"] and not r["ticker"] for r in rows):raise ValueError("holding missing identity")
    # Preserve genuine zero quantities; reject missing quantitative values.
    if any(r[k] is None for r in rows for k in ("shares_held","weight_pct","market_value_usd")):
        raise ValueError("full holdings missing shares, weight or market value")
    weight=sum(r["weight_pct"] for r in rows)
    if not 95<=weight<=105:raise ValueError(f"holdings weight sum {weight:.4f}% not consistent with full fund")
    return pd.DataFrame(rows)

def meta(ticker,d,src,url,nav=None,assets=None,shares=None,note="",**extra):
    nav,assets,shares=map(number,(nav,assets,shares))
    if nav is not None and nav<=0:nav=None
    if assets is not None and assets<=0:assets=None
    if shares is not None and (shares<=0 or not shares.is_integer()):shares=None
    if all(x is None for x in (nav,assets,shares)):raise ValueError("no valid dated fund metrics")
    row={"etf":ticker,"meta_asof":d.strftime("%Y/%m/%d"),"fund_name":NAMES[ticker],
         "nav":nav,"aum_usd":assets,"shares_outstanding":shares,"net_cash_usd":None,
         "meta_source":src,"shares_outstanding_source":src if shares is not None else "",
         "source_url":url,"fetched_at_taipei":datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S"),
         "provider":PROVIDERS[ticker],"note":note}
    row.update(extra)
    return pd.DataFrame([row])

def parse_cibr_holdings(s,today=None):
    doc=document(s);txt=visible(doc)
    d=match_date(r"Holdings of the Fund as of",txt,today)
    cols=["Security Name","Identifier","CUSIP","Classification","Shares / Quantity","Market Value","Weighting"]
    for _,rs in tables(doc):
        for i,r in enumerate(rs):
            if [key(x) for x in r]==[key(x) for x in cols]:
                out=[]
                for a in rs[i+1:]:
                    if len(a)!=len(cols):continue
                    n,t,c,classification,shares,mv,w=a
                    if not n or key(n) in ("total","totalnetassets"):continue
                    out.append(holding("CIBR",d,"firsttrust_full_html",CIBR_H,ticker=t,name=n,
                                       cusip=c,industry=classification,shares_held=shares,weight_pct=w,market_value_usd=mv))
                m=re.search(r"Total Number of Holdings\s*\(excluding cash\)\s*:\s*(\d+)",txt,re.I)
                if m and len(out)<int(m[1]):raise ValueError("CIBR full holding count below issuer count")
                return validate_holdings(out)
    raise ValueError("CIBR full holdings table missing")

def parse_cibr_meta(s,today=None):
    doc=document(s);txt=visible(doc)
    d=match_date(r"Current Fund Data\s*\(\s*as of",txt,today)
    _,kv=pair_table(doc,["Total Net Assets","Outstanding Shares"])
    nav=next((v for k,v in kv.items() if re.fullmatch(r"closingnav\d*",k)),None)
    return meta("CIBR",d,"firsttrust_fund_summary",CIBR_M,nav,kv.get("totalnetassets"),kv.get("outstandingshares"),
                num_holdings=number(kv.get("numberofholdingsexcludingcash")))

def firestore_value(obj):
    if not isinstance(obj,dict):return obj
    if "mapValue" in obj:return {k:firestore_value(v) for k,v in obj["mapValue"].get("fields",{}).items()}
    if "arrayValue" in obj:return [firestore_value(v) for v in obj["arrayValue"].get("values",[])]
    if "integerValue" in obj:return int(obj["integerValue"])
    for k in ("doubleValue","stringValue","booleanValue","timestampValue","nullValue"):
        if k in obj:return obj[k]
    return None

def firestore_doc(obj,collection,today=None):
    m=re.fullmatch(r".*/documents/funds/HACK/"+collection+r"/(20\d{2}-\d{2}-\d{2})",obj.get("name",""))
    if not m:raise ValueError("unexpected Amplify public document ID")
    d=day(m[1],today)
    data={k:firestore_value(v) for k,v in obj.get("fields",{}).items()}
    if data.get("asOfDate") and day(data["asOfDate"],today)!=d:raise ValueError("Amplify document date mismatch")
    return d,data

def parse_hack_holdings(obj,today=None):
    d,data=firestore_doc(obj,"holdings",today)
    url=f"{HACK_DOC}/holdings/{d.isoformat()}"
    out=[];positions=data.get("holdings",[])
    if not isinstance(positions,list):raise ValueError("invalid Amplify holdings array")
    for r in positions:
        out.append(holding("HACK",d,"amplify_official_firestore_holdings",url,
                           ticker=r.get("StockTicker"),name=r.get("SecurityName"),cusip=text(r.get("CUSIP")),
                           asset_class=text(r.get("holding_type")),shares_held=r.get("Shares"),
                           weight_pct=r.get("Weightings"),market_value_usd=r.get("MarketValue")))
    return validate_holdings(out)

def parse_hack_daily(obj,today=None):
    d,data=firestore_doc(obj,"daily",today)
    return meta("HACK",d,"amplify_official_firestore_daily",f"{HACK_DOC}/daily/{d.isoformat()}",
                data.get("NAV"),data.get("NetAssets"),data.get("SharesOutstanding"),cusip=text(data.get("CUSIP")))

def hack_daily_dates(doc,today=None):
    dates=[]
    for e in doc.xpath('//*[@data-fund="HACK" and @data-type="daily"]//*[contains(concat(" ",normalize-space(@class)," ")," data-as-of-date ")]'):
        try:dates.append(day(visible(e),today))
        except ValueError:continue
    return sorted(set(dates),reverse=True)

def parse_hack_meta_html(s,today=None):
    doc=document(s)
    ds=hack_daily_dates(doc,today)
    if not ds:raise ValueError("Amplify daily fund date missing")
    if len(ds)>1:raise ValueError("Amplify fund page has inconsistent daily dates")
    d=ds[0]
    _,kv=pair_table(doc,["Net Assets","Shares Outstanding"])
    _,price=pair_table(doc,["Net Asset Value:"])
    return meta("HACK",d,"amplify_official_fund_page",HACK_M,price["netassetvalue"],kv["netassets"],kv["sharesoutstanding"],
                note="NAV on fund page may be rounded; dated Firestore daily data unavailable.",num_holdings=number(next((v for k,v in kv.items() if k.startswith("holdings")),None)))

def get_text(get,url):
    return get(url,timeout=35,retries=1).text

def get_json(get,url):
    return get(url,timeout=35,retries=1).json()

def hack_holdings(get,today=None):
    candidates=[];errors=[]
    try:
        doc=document(get_text(get,HACK_H))
        for e in doc.xpath('//*[@data-fund="HACK" and @data-collection="holdings" and @data-field="AsOfDate"]'):
            try:candidates.append(day(visible(e),today))
            except ValueError as e:errors.append(str(e))
    except Exception as e:errors.append(str(e))
    # If the holdings widget date is invalid or its document fails, use the
    # independently published official daily date as a candidate (not as the holding date).
    if candidates:
        for d in sorted(set(candidates),reverse=True):
            try:
                df=parse_hack_holdings(get_json(get,f"{HACK_DOC}/holdings/{d.isoformat()}"),today)
                if df["holding_asof"].iloc[0]!=d.strftime("%Y/%m/%d"):raise ValueError("requested holding date mismatch")
                return df
            except Exception as e:errors.append(str(e))
    try:
        doc=document(get_text(get,HACK_M))
        for d in hack_daily_dates(doc,today):
            if d in candidates:continue
            try:
                df=parse_hack_holdings(get_json(get,f"{HACK_DOC}/holdings/{d.isoformat()}"),today)
                if df["holding_asof"].iloc[0]!=d.strftime("%Y/%m/%d"):raise ValueError("requested holding date mismatch")
                return df
            except Exception as e:errors.append(str(e))
    except Exception as e:errors.append(str(e))
    raise RuntimeError("HACK full holdings unavailable: "+" | ".join(errors))

def hack_meta(get,today=None):
    s=get_text(get,HACK_M)
    errors=[]
    for d in hack_daily_dates(document(s),today):
        try:
            out=parse_hack_daily(get_json(get,f"{HACK_DOC}/daily/{d.isoformat()}"),today)
            if out["meta_asof"].iloc[0]!=d.strftime("%Y/%m/%d"):raise ValueError("requested daily date mismatch")
            return out
        except Exception as e:errors.append(str(e))
    out=parse_hack_meta_html(s,today)
    if errors:out["note"]=out["note"]+" "+" | ".join(errors)
    return out

def parse_bug_csv(content,url,expected=None,today=None):
    if isinstance(content,bytes):content=content.decode("utf-8-sig")
    reader=list(csv.reader(io.StringIO(content.lstrip("\ufeff"))))
    if not reader or not any("global x cybersecurity etf" in text(" ".join(r)).lower() for r in reader[:3]):
        raise ValueError("unexpected BUG CSV fund identity")
    d=match_date(r"Fund Holdings Data as of"," ".join(" ".join(r) for r in reader[:5]),today)
    if expected and d!=expected:raise ValueError("BUG CSV contents date differs from requested date")
    header=next((i for i,r in enumerate(reader) if [key(k) for k in r]==["ofnetassets","ticker","name","sedol","marketprice","sharesheld","marketvalue"]),None)
    if header is None:raise ValueError("BUG CSV header missing")
    out=[]
    for r in reader[header+1:]:
        if len(r)!=7:continue
        w,t,n,sedol,_,shares,mv=r
        if not n:continue
        out.append(holding("BUG",d,"globalx_official_full_csv",url,ticker=t,name=n,sedol=sedol,
                           shares_held=shares,weight_pct=w,market_value_usd=mv))
    return validate_holdings(out)

def bug_br_holdings_date(s,today=None):
    return match_date(r"Top Holdings\s+As of",visible(document(s)),today)

def parse_bug_br_holdings(s,today=None):
    doc=document(s);d=bug_br_holdings_date(s,today)
    expected=["netassets","ticker","name","country","sedol","marketprice","sharesheld","marketvalue"]
    for _,rs in tables(doc):
        if [key(x) for x in rs[0]]!=expected:continue
        out=[]
        for r in rs[1:]:
            if len(r)!=8:continue
            w,t,n,country,sedol,_,shares,mv=r
            if not n:continue
            out.append(holding("BUG",d,"globalx_br_full_html",BUG_BR,ticker=t,name=n,country=country,sedol=sedol,
                               shares_held=shares,weight_pct=w,market_value_usd=mv))
        # The BR page labels the section Top Holdings although it contains the
        # full table. Require issuer's declared equity holding count as proof.
        _,kv=pair_table(doc,["Ticker","Number of Holdings"])
        expected_n=number(kv["numberofholdings"])
        if not expected_n or sum(bool(r["ticker"]) for r in out)<expected_n:
            raise ValueError("Global X BR table is not verified full holdings")
        return validate_holdings(out)
    raise ValueError("BUG BR full holdings table missing")

def bug_holdings(get,today=None):
    regional=None
    try:
        regional=get_text(get,BUG_BR)
        d=bug_br_holdings_date(regional,today)
    except Exception as e:
        print("[BUG] Regional holdings date unavailable; check US holdings date:",e)
        us=get_text(get,BUG_US)
        d=match_date(r"(?:Top Holdings|Holdings)\s+As of",visible(document(us)),today)
    url=BUG_CSV.format(date=d.strftime("%Y%m%d"))
    try:
        return parse_bug_csv(get(url,timeout=35,retries=1).content,url,d,today)
    except Exception as e:
        if regional is None:raise
        print("[BUG] CSV unavailable; validating complete regional HTML table:",e)
        return parse_bug_br_holdings(regional,today)

def numeric_label(section,label):
    m=re.search(r"\b"+label+r"\s*:?\s*("+NUM+r")",section,re.I)
    return m[1] if m else None

def parse_bug_us_meta(s,today=None):
    doc=document(s);txt=visible(doc)
    # Restrict dates to official details and price sections, not performance or holdings.
    m=re.search(r"Fund Details\s+As of\s*("+DATE+r")(.*?)(?:ETF Prices|$)",txt,re.I)
    if not m:raise ValueError("BUG US Fund Details date not found")
    d=day(m[1],today);details=m[2]
    if not re.search(r"Ticker\s+BUG\b",details,re.I):raise ValueError("BUG US fund identity missing")
    assets=numeric_label(details,"Net Assets")
    shares=numeric_label(details,"Shares Outstanding")
    q=re.search(r"ETF Prices\s+As of\s*("+DATE+r")(.*?)(?:Holdings|Distributions|Portfolio Analytics|$)",txt,re.I)
    nav=None;note=""
    if q and day(q[1],today)==d:nav=numeric_label(q[2],"NAV")
    else:note="NAV unavailable or price as-of differs from fund details."
    if not shares:note+=" Shares Outstanding not published on parsed page."
    if assets and re.search(r"(billion|million|thousand|[KMB])\s*$",assets,re.I):note+=" AUM displayed rounded by issuer."
    return meta("BUG",d,"globalx_us_fund_page",BUG_US,nav,assets,shares,note=note.strip(),
                num_holdings=number(numeric_label(details,"Number of Holdings")))

def parse_bug_br_meta(s,today=None):
    doc=document(s)
    table,kv=pair_table(doc,["Net Assets","NAV","Inception Date"])
    d=match_date(r"Key Information\s+As of",visible(table.getparent()),today)
    _,ids=pair_table(doc,["Ticker","Number of Holdings"])
    if ids.get("ticker")!="BUG":raise ValueError("Global X BR fund identity mismatch")
    # Regional source publishes NAV and rounded assets, but no confirmed shares outstanding.
    # Never divide rounded AUM/NAV to create a fake share-count signal.
    return meta("BUG",d,"globalx_br_fund_page",BUG_BR,kv["nav"],kv["netassets"],None,
                note="US source unavailable; BR official NAV and AUM (rounded). Shares Outstanding unavailable; no estimate.",
                num_holdings=number(ids.get("numberofholdings")))

def bug_meta(get,today=None):
    us_error=None;us=None
    try:
        us=parse_bug_us_meta(get_text(get,BUG_US),today)
        if us["shares_outstanding"].notna().all():return us
        us_error="US page missing confirmed Shares Outstanding"
    except Exception as e:us_error=str(e)
    # 429: respect the provider's rate limit; use its regional site rather than repeatedly
    # hammering the US page. No third-party or stale share-count estimates.
    try:
        br=parse_bug_br_meta(get_text(get,BUG_BR),today)
        br["note"]=br["note"]+" US source: "+str(us_error)
        if us is not None and us["meta_asof"].iloc[0]>=br["meta_asof"].iloc[0]:return us
        return br
    except Exception as e:
        if us is not None:return us
        raise RuntimeError(f"BUG meta unavailable: {us_error}; BR {e}") from e

def fetch_holdings(ticker,get,today=None):
    if ticker=="CIBR":return parse_cibr_holdings(get_text(get,CIBR_H),today)
    if ticker=="HACK":return hack_holdings(get,today)
    if ticker=="BUG":return bug_holdings(get,today)
    raise ValueError(ticker)

def fetch_meta(ticker,get,today=None):
    if ticker=="CIBR":return parse_cibr_meta(get_text(get,CIBR_M),today)
    if ticker=="HACK":return hack_meta(get,today)
    if ticker=="BUG":return bug_meta(get,today)
    raise ValueError(ticker)
