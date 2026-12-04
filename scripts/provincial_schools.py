"""Normalize reviewed provincial school directories without inferring grades, programs or catchments."""
import json
import re
from datetime import datetime, timezone, timedelta
from urllib.parse import urlencode


def alberta(rows):
    levels = {"ECSTaught": "Early childhood services", "Elementary Taught": "Elementary",
              "Junior High Taught": "Junior high", "Senior High Taught": "Senior high"}
    options = {"Supervises Home Education": "Home education supervision",
               "Offers Shared Responsibility": "Shared responsibility",
               "Offers Online Learning": "Online learning", "Offers Outreach": "Outreach"}
    for row in rows:
        if not row.get("School Code"):
            continue
        if any(row[field] not in ("Y", "N") for field in levels):
            raise ValueError("Unexpected Alberta teaching-level indicator")
        provided = [label for field, label in levels.items() if row[field] == "Y"]
        if not provided:
            continue
        # This report also covers administrative, examination and other non-teaching records.
        code = row["School Code"]
        extract_date = (datetime(1899, 12, 30) + timedelta(days=float(row["Extract Date"]))).date()
        yield dict(key=code, name=row["School Name"], province="AB", city=row["School City"],
                   kind=" / ".join(provided), address=" ".join(filter(None, [row["School Address1"], row["School Address2"]])),
                   postal=row["School Postal Code"], operator=row["Authority Name"], phone=row["School Phone"],
                   url=row["School Website"] or row["Authority Website"],
                   programs=[label for field, label in options.items() if row[field] == "Y"],
                   details={"School number": code, "Teaching levels": ", ".join(provided),
                            "Authority number": row["Authority Code"], "Authority type": row["Authority Type"],
                            "Source extract date": extract_date.isoformat()})


def nova_scotia(rows):
    for row in rows:
        point = row.get("georeference")
        lon = lat = None
        if point:
            if point["type"] != "Point" or len(point["coordinates"]) != 2:
                raise ValueError("Unexpected Nova Scotia school geometry")
            lon, lat = point["coordinates"]
        yield dict(key=row["school_code"], name=row["school_name"], province="NS",
                   city=row.get("civic_address_line_2"), kind="Public school",
                   address=row.get("civic_address_line_1"), postal=row.get("civic_postal_code"),
                   operator=row["board_name"], phone=row.get("telephone"), lat=lat, lon=lon,
                   details={"School number": row["school_code"], "School year": row["year"],
                            "Grades (publisher codes)": row["start_grade"] + " – " + row["end_grade"]})


PE_ADDRESS = re.compile(r"(.+),\s*([^,]+),\s*P\.?E\.?(?:I\.?)?\s+([A-Z]\d[A-Z]\s?\d[A-Z]\d)\s*", re.I)


def prince_edward_island(features):
    for feature in features:
        row = feature["attributes"]
        address = row["Address"] or ""
        match = PE_ADDRESS.fullmatch(address)
        # Keep the original location text if its format changes; never manufacture a locality.
        street, city, postal = match.groups() if match else (address, "", "")
        yield dict(key=row["Code"], name=row["Name"], province="PE", city=city.strip(), kind="Public school",
                   address=street, postal=postal, lat=row["Latitude"], lon=row["Longitude"],
                   details={"School number": row["Code"], "Published address": address})


def query(url, params, fetch):
    source = url + "?" + urlencode(params)
    raw, _ = fetch(source)
    return source, raw, json.loads(raw)


def retrieve_nova_scotia(source, fetch):
    url = source["url"]
    _, _, editions = query(url, {"$select": "year,count(*) AS total", "$group": "year", "$order": "year DESC"}, fetch)
    if not editions or not re.fullmatch(r"\d{4}-\d{4}", editions[0]["year"]):
        raise ValueError("Unrecognized Nova Scotia school year")
    year = editions[0]["year"]
    url, raw, rows = query(url, {"$where": f"year='{year}'", "$order": "school_code", "$limit": "50000"}, fetch)
    if len(rows) != int(editions[0]["total"]) or any(row["year"] != year for row in rows):
        raise ValueError("Incomplete Nova Scotia directory edition")
    metadata = json.loads(fetch(source["metadata_url"])[0])
    modified = datetime.fromtimestamp(metadata["rowsUpdatedAt"], timezone.utc)
    return raw, {"download_url": url, "resource_modified": modified.isoformat(timespec="seconds"),
                 "edition": year + " public school contact file"}


def retrieve_pei(source, fetch):
    url = source["url"]
    _, _, layer = query(url, {"f": "json"}, fetch)
    _, _, total = query(url + "/query", {"where": "1=1", "returnCountOnly": "true", "f": "json"}, fetch)
    url, raw, result = query(url + "/query", {"where": "1=1", "outFields": "Code,Name,Address,Latitude,Longitude",
                      "returnGeometry": "false", "orderByFields": "Code", "f": "json"}, fetch)
    if result.get("exceededTransferLimit") or len(result["features"]) != total["count"]:
        raise ValueError("Incomplete PEI school location table")
    edited = datetime.fromtimestamp(layer["editingInfo"]["dataLastEditDate"] / 1000, timezone.utc)
    return raw, {"download_url": url, "resource_modified": edited.isoformat(timespec="seconds"),
                 "edition": "School location table edited " + edited.date().isoformat()}


def point_coordinates(point):
    if point is None:
        return None, None
    if point.get("type") != "Point" or len(point["coordinates"]) != 2:
        raise ValueError("Expected a school point")
    return point["coordinates"]


def new_brunswick(rows):
    def clean(value):
        return "" if value in (None, "NULL") else value.strip()

    for row in rows:
        lon, lat = point_coordinates(row.get("point"))
        language = clean(row.get("strilen"))
        programs = [s.strip() for s in language.split(",") if s.strip()]
        yield dict(key=row["strid"], name=row["strnm"], province="NB",
                   city=clean(row.get("strcm")), kind="Public school",
                   address=clean(row.get("strad1")), postal=clean(row.get("strpc")),
                   operator=clean(row.get("strdst")), lat=lat, lon=lon,
                   url=clean((row.get("strurl") or {}).get("url")), programs=programs,
                   details={"School number": row["strid"], "Grades": clean(row.get("strgr")),
                            "Language": language, "Sector": clean(row.get("strsec")),
                            "Mailing box": clean(row.get("strad2"))})


def retrieve_nb(source, fetch):
    _, _, count = query(source["url"], {"$select": "count(*) AS total"}, fetch)
    url, raw, rows = query(source["url"], {"$order": "strid", "$limit": "5000"}, fetch)
    if len(rows) != int(count[0]["total"]):
        raise ValueError("Incomplete New Brunswick school directory")
    metadata = json.loads(fetch(source["metadata_url"])[0])
    edited = datetime.fromtimestamp(metadata["rowsUpdatedAt"], timezone.utc)
    return raw, {"download_url": url, "resource_modified": edited.isoformat(timespec="seconds"),
                 "edition": "Public school directory updated " + edited.date().isoformat()}


def quebec(features):
    for feature in features:
        row = feature["properties"]
        if row["TYPE_ORGNS"] != "École":
            continue
        if row["RESEAU"] != "Public":
            raise ValueError("Unexpected Québec school network")
        lon, lat = point_coordinates(feature.get("geometry"))
        address = ", ".join(filter(None, [row["ADRS_GEO_L1_GDUNO"], row.get("ADRS_GEO_L2_GDUNO")]))
        yield dict(key=row["CD_ORGNS"], name=row["NOM_OFFCL"], province="QC",
                   city=row["NOM_MUNCP"], kind=row["ORDRE_ENS"], address=address,
                   postal=row.get("CD_POSTL_GDUNO"), operator=row["NOM_ORGNS_RESP"],
                   phone=row.get("NO_TEL"), url=row.get("SITE_WEB"), lat=lat, lon=lon,
                   aliases=row.get("NOM_COURT"),
                   details={"School number": row["CD_ORGNS"], "Sector": "Public",
                            "Address type": "School office. Classes may meet at other sites.",
                            "School levels": row["ORDRE_ENS"]})
