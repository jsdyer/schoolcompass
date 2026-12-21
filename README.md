# SchoolCompass

Find schools in all Canadian provinces and territories. Check an address against published Surrey and Vancouver elementary and secondary school catchments.

Live: https://coolcode.ca/schoolcompass/

<!-- coolcode:guide -->
Type Iqaluit over the Langley example to search all regions. Explicit province selections stay in place. A three-character postal area like C1A matches the start of a published postal code. If the school has no postal code, try its community. Choose a province to see its communities and published school levels. Press Enter in the search field or select the result count to jump to the matches. If a local filter hides every match, expand the same search to all covered provinces and territories. Search by school name, street address or postal code, compare up to six records and export results with source editions. Try Winnipeg for grades and programs, Saskatoon for dated mailing entries or St. John’s for English and French school profiles. Manitoba checks its index daily and rotates individual profiles. Saskatchewan’s file date appears on each result. Yukon, Northwest Territories and Nunavut use the archived Statistics Canada ODEF v3.0.1 school directory records from 2023–2024; official territorial directory links are provided for current status. A school can teach at several sites. For an elementary or secondary catchment, use the separately dated Surrey and Vancouver boundary lookup.
Choose Halifax in Nova Scotia. For a single matching community or an exact town search, Find child care opens Care Compass with the same province and community. The link leaves out names, postal codes, service filters and saved lists.
Open the Elsie Roy Elementary catchment map to see the boundary after the downtown review. Check your block with the district for your school year before registering.
<!-- /coolcode:guide -->

Choose **Exact board or operator** to restrict matches to one published operator. For example, [Toronto DSB](https://coolcode.ca/schoolcompass/?province=ON&board=Toronto+DSB) excludes Toronto CDSB even when both match the free-text search. The board filter combines with the province, community, text, school type and program filters. Select **All boards and operators** to remove just this restriction. Shared links and filtered CSV downloads respect the selection. Partial, repeated or out-of-province board links show a warning and no results.

The Toronto DSB and [Cape Breton–Victoria](https://coolcode.ca/schoolcompass/?province=NS&board=Cape+Breton+Victoria+Regional+Centre+for+Education) filters offer a link to the corresponding PowerSchool notice in Breach Ledger. A listing cannot establish personal exposure. The link uses only a public board code and omits the referring URL. To add another reviewed guide, pair its published operator and province with its Breach Ledger board code in `config.json` under `powerschool_guides`, then rebuild and test both directions.

Incoming community links use exact published spellings first. When the link specifies a province, a difference in letter case is accepted only if it selects one published spelling there. For example, `?province=BC&community=FORT+LANGLEY` selects Fort Langley. Partial names, ambiguous case variants and unknown province and town pairs show a warning with no results. The care link uses public directory names only. Care Compass groups straight and curved apostrophes in names like Fort Qu’Appelle, Saskatchewan. The link preserves one published spelling and opens both variants together. Qu’Appelle remains a separate community.

The offline build creates `data/communities.json` alongside the directory. The other directory reads this public list of province and community pairs from CoolCode. Links appear only for an unambiguous shared location. Each directory keeps its own coverage and dates. A shared town does not establish catchment, proximity or availability. No connections appear for private shortlists or imported captures. If either source changes its community format, check the lookup against both town filters and rebuild both directories as needed.

You can start typing while the directory loads. A search entered before the records arrive takes priority over the example and any search text in the link. A province specified in the link stays selected.

## Use the tool

Search freely within the imported records by name, community, postal code or record number. Filter by published school level or program. Accents are optional. Examples are editable. Compare up to six entries, export the complete filtered selection, print, or copy a search URL. Shortlist identifiers remain in namespaced browser storage; the URL contains filters but not the shortlist. Source links open official websites. There are no accounts, paid rankings or ads.

## Sources and meanings

- **BC Schools - K-12 with Francophone Indicators** — https://catalogue.data.gov.bc.ca/dataset/bc-schools-k-12-with-francophone-indicators — Open Government Licence - British Columbia. 2025/2026 school year. BC publishes French-program indicators and school levels, not exact grade ranges or catchment boundaries.
- **School information and student demographics** — https://data.ontario.ca/dataset/school-information-and-student-demographics — Open Government Licence – Ontario. 2024/2025 dataset. Publisher catalogue labels this resource Preliminary 2024–2025; its filename says final. Preserve that ambiguity. School language does not establish French-immersion availability. No test-score rankings are calculated.

- **Alberta School Information Report.** The directory includes authority-report entries with at least one of the early childhood, elementary, junior high or senior high teaching indicators set to Y. Rows with no teaching-level indicator set to Y are excluded. Keep school numbers with their leading zeros. The report gives school addresses, which may be mailing addresses, and an extract date. It supplies no coordinates. [Publisher and Open Government Licence – Alberta](https://open.canada.ca/data/en/dataset/3542f7c1-fe9b-4203-aa01-8c859a871bd3)
- **Nova Scotia Public School Contact Information.** The importer selects the most recent school year published in the open dataset. The edition available at launch is 2025–26. It supplies civic address, grade codes, school number, RCE/CSAP name, phone and sometimes a mapped point. The department separately lists the 2026–27 school year. Use that directory when confirming changes since the open data edition. [Open dataset and licence](https://data.novascotia.ca/d/iyap-ttn5) · [Current directory](https://stats-summary.ednet.ns.ca/directory-public-schools)
- [New Brunswick public schools](https://gnb.socrata.com/d/keju-34p8). New Brunswick Education and Early Childhood Development supplies public schools, districts, grades and language labels. Confirm current programs with the school. Open Government Licence – New Brunswick.
- [Québec public school offices](https://www.donneesquebec.ca/recherche/dataset/localisation-des-etablissements-d-enseignement-du-reseau-scolaire-au-quebec). Adapted from Québec’s Ministère de l’Éducation and Ministère de l’Enseignement supérieur. Each public school appears once at its office address. Teaching sites can differ. Private schools, vocational centres and adult education centres are excluded. The importer keeps École entries from PPS_Public_SSocial_Org and preserves French level labels. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Prince Edward Island public school locations.** The location table covers schools of the Public Schools Branch and Commission scolaire de langue française. It supplies the school code, address and coordinates. Its March 2024 data edit is separate from the retrieval date. The department publishes grade and program information in its current directory. [PEI open data and licence](https://data.princeedwardisland.ca/datasets/eba22ec2a7de4c2e86837754c37d3dbb/about) · [Current public schools](https://www.princeedwardisland.ca/en/information/education-and-early-years/public-schools)

- [Manitoba school directory](https://www.edu.gov.mb.ca/k12/schools/). Contains information licensed under the [OpenMB Information and Data Use Licence](https://www.gov.mb.ca/legal/copyright.html). The index includes adult learning centres and First Nations schools. Each school number links to its official profile. Address, grade and program fields carry their own profile check date.
- [Saskatchewan school registry (CSV)](https://www.k12.gov.sk.ca/sds/xml/Schoollistall.csv). © Government of Saskatchewan, [reuse terms](https://www.saskatchewan.ca/copyright). The initial file has a last-modified date of April 14, 2025. We select Saskatchewan mailing addresses with no inactive date, including adult, summer and alternative programs. Check current operation and the teaching location separately. We omit principal names and email addresses.
- Newfoundland and Labrador combines [NLSchools](https://nlschools.ca/schools/schooldirectory.jsp) with the [Conseil scolaire francophone provincial](https://csfp.nl.ca/nos-ecoles/). The two directories supply school facts and individual profile links. Saint-Jean appears under St. John's and remains searchable in French. Check official profiles for registration, current grades and addresses. Daily open or closed flags are outside this directory. © NLSchools ([terms](https://nlschools.ca/termsofuse.jsp)) and the French-language board retain their respective rights.

The source files are normalized with their provenance. Original raw binaries are not redistributed. The JSON/CSV downloads are derivative public-data products subject to each publisher’s own terms; data licences do not confer rights to third-party names, logos or endorsements. This service is independent of the publishers and is not endorsed by them. No inspection findings, enrolment availability, waiting times, rankings or expiry dates are inferred from absent fields.

## Surrey and Vancouver catchments

Open `catchments/` for both levels at a residential address or public point. The BC Address Geocoder receives address text only when the visitor submits it. Confirm one of its returned civic addresses before viewing the catchments. General street, locality and postal-code matches cannot stand in for a building. The map and coordinate search run against saved boundaries without sending a location. Personal addresses and coordinates are neither stored nor added to the URL or sitemap.

The City of Surrey publishes elementary and secondary FeatureServer layers. The capture records each layer’s actual GIS edit date independently of its download date. The Vancouver School Board publishes dated GIS shapefiles on its catchment page. Their geometry is reprojected with GDAL. Edition labels come from the board’s link text. Point tests use the complete polygons, including holes and disconnected parts. A point on an edge includes that boundary; multiple matches are shown. Catchments indicate published attendance areas. Contact the board about capacity, program-specific exceptions and registration.

The reviewed public elementary school maps in `config.json` under `catchment_guides` join exact BC school numbers, names and districts to the corresponding elementary polygons. The directory dates the school point and French program indicators. Each boundary has a separate edition. The build skips a map if editions, identifiers or school location cannot be reconciled. The local map projects longitude with the cosine of its centre latitude. Its approximate spans come from the outermost boundary points along each axis, using 111.195 km per degree of latitude. Numbered examples require a shared segment with matching endpoints and enough space for a label. A corner alone does not qualify. The district links open the Baragar school locators with only the public district code. The guides collect no residential data.

To add a school, confirm the district locator, school year, programs and boundary file with the publishers, then add its exact number, name and district to `catchment_guides`. Rebuild and check the shared edges, source dates, registration links and phone view before publishing. Check the district notice on Elsie Roy if the Vancouver file changes. Omitted maps leave the guide links and sitemap together.

The two static library guides use the BC Address Geocoder civic-address points for the addresses published by Surrey Libraries and Vancouver Public Library. The guide builder runs the same spatial lookup as the browser and fails if either landmark loses all matches for an education level. The layer dates, record counts and publisher URLs are available in `data/catchment-status.json`. Edit `catchments.json` to add a verified public landmark, its coordinates, address and reference URL. Then refresh the catchments and rebuild. The collector follows the VSB’s dated elementary and secondary shapefile links, checks the full set of Surrey object IDs and stops if a layer loses an unexpected number of records. All four new layers share the existing daily workflow and guard.

## Refresh and publish

Python 3.12+ and Node 24+; no runtime package installation is needed.

```sh
python3 scripts/refresh.py
python3 scripts/refresh_catchments.py  # collection needs GDAL ogr2ogr (Ubuntu: gdal-bin)
node --test tests/*.test.mjs
python3 -m unittest discover -s tests -v
python3 scripts/build.py
```

If a directory download fails with an HTTP error, the job log names the source ID and status code. Match the ID to its publisher in `config.json` before retrying.

The BC CSV and Ontario workbook must match the exact file sizes in their provincial catalogues. The importer rejects a missing or ambiguous source ID and any length mismatch before reading school rows.

If the French-language board’s directory in Newfoundland and Labrador is incomplete or unavailable, the collector checks the [board’s published JSON version of the same directory](https://csfp.nl.ca/wp-json/wp/v2/pages/4859). The URL and file hash identify the response used. Both formats must supply all school names, links, communities and grades. The refresh stops if neither passes.

The build is offline and uses `web/data/latest.json` and `web/data/catchments.json`. `pages.yml` imports daily and on manual dispatch, validates completeness and checks count drops before replacing the capture. Code pushes and pull requests use the committed edition offline. Every run checks the directory and boundary counts, source identities and original check dates against their status files via `python3 scripts/check_capture.py`. Code releases never advance those dates. Run the Pages workflow manually to collect new source data after a source change. Any required source failure stops the refresh; the last successful deployment retains its original dates. A successful refresh records the validated normalized snapshot with the GitHub Actions bot identity. Git history retains older captures; builds derive coverage from the chosen capture rather than the present source list.

Enable GitHub Pages with GitHub Actions as its source. Publish only `dist/`; no CNAME belongs here. The scheduled workflow is covered by the generated separate schedule guard and the hub's independently operated watchdog.

If NLSchools omits its intermediate certificate, the collector retries that host with the SHA-256 checked Thawte G5 TLS RSA4096 SHA384 2022 CA1 intermediate from DigiCert. It still requires a chain to a system root, a valid hostname and valid dates. A complete server chain uses ordinary HTTPS. If the issuer changes and the server omits its new intermediate, review the new public chain and fingerprint before updating the fallback.

## Expand or customize

Manitoba publishes one profile per school. The province’s HTML occasionally places an empty link inside an existing name or tag. The importer removes that exact empty marker before checking the full result count, unique numbers and agreement between each school name and its profile. Each run checks the full directory index, loads new numbers, drops removed ones and refreshes the oldest 36 retained profiles (set `profiles_per_check` in the Manitoba source). At 969 entries this takes about 27 successful runs for a full pass. Individual check dates travel with the results. Keep `web/data/mb-profiles.json` when refreshing. Deleting that cache requests every profile on the next run and can exceed the CI timeout. The Manitoba source digest covers the index. The normalized profile cache is tracked alongside the capture. Changes are written only after validation. Saskatchewan's edition follows the CSV's HTTP modification date. The two Newfoundland and Labrador parsers validate directory links and retain separate network identifiers. See `scripts/additional_schools.py`.

Directory sources, province names and search presets are configured in `config.json`. A fourth preset value optionally selects an exact community, such as `["Halifax schools", "", "NS", "Halifax"]`. The Alberta importer reads the report’s extract date and teaching indicators. Nova Scotia checks the latest open-data school year and row count. PEI checks the location-table count and date of the last data edit. Add a source adapter in `scripts/refresh.py` and `scripts/provincial_schools.py` when a new publisher uses a different schema.

Edit `config.json`: `presets` accepts `[label, query, province]`; `guide_places` accepts `[province, exact source community]`. For example add `["BC", "Kelowna"]` for an imported BC directory. Extra guide places need only an offline rebuild; unknown places generate no empty pages. `page_size`, `chunk_size` and `max_shortlist` control the interface and data downloads. Filters and counts come from the capture, not the example list.

To add a province, review its licence and schema, add a source entry (`id`, `kind`, URL or CKAN API/resource ID, title, licence, edition, note, minimum), implement that `kind` in `scripts/refresh.py`, and add parser fixtures. Run the refresh command above and review the resulting coverage before pushing. Never silently substitute a new school-year resource: update its edition and notes. A deliberate large registry change requires reviewing `minimum_retained_fraction` rather than bypassing failed validation.

## Search discovery

The offline build writes factual community pages, complete per-community CSVs, canonicals and `sitemap.xml`. The root directory links to every emitted guide. Pages show at most 40 records with an explicit total and links to the full search/export. No arbitrary query permutations or saved personal shortlists enter the sitemap. Related tools and the shared field note explain the source distinctions.

## Checks

Node tests cover filtering, licence-number normalization, safe links and spreadsheet-safe exports. Python tests cover source-specific meanings, completeness failure, stable IDs and real build outputs. `tests/browser_smoke.py` exercises search, comparison, exports and mobile layout in CI using test-only Playwright. See `data-sources.md` for field-level limitations.
