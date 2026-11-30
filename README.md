# SchoolCompass

Find schools in British Columbia and Ontario. Check an address against published Surrey and Vancouver elementary and secondary school catchments.

Live: https://coolcode.ca/schoolcompass/

<!-- coolcode:guide -->
Start with Langley, change the province or search any name, and add up to six records to a comparison shortlist. Exported CSVs retain source links, editions and retrieval times. School locations do not establish catchment eligibility, registration availability or school quality. Confirm boundaries, programs and registration with the school board. Ontario program coverage and BC indicators are not equivalent. In Surrey and Vancouver, check a residential address, coordinates or a map point against both published catchment levels. Only the optional address search sends the entered address to the BC Address Geocoder. The library examples show the schools, source editions and registration links before you run a search.
<!-- /coolcode:guide -->

## Use the tool

Search freely within the imported records by name, community, postal code or record number. Filter published types and programs; accents are optional and licence-number punctuation is ignored. Examples are editable. Compare up to six entries, export the complete filtered selection, print, or copy a search URL. Shortlist identifiers remain in namespaced browser storage; the URL contains filters but not the shortlist. Source links open official websites. There are no accounts, paid rankings or ads.

## Sources and meanings

- **BC Schools - K-12 with Francophone Indicators** — https://catalogue.data.gov.bc.ca/dataset/bc-schools-k-12-with-francophone-indicators — Open Government Licence - British Columbia. 2025/2026 school year. BC publishes French-program indicators and school levels, not exact grade ranges or catchment boundaries.
- **School information and student demographics** — https://data.ontario.ca/dataset/school-information-and-student-demographics — Open Government Licence – Ontario. 2024/2025 dataset. Publisher catalogue labels this resource Preliminary 2024–2025; its filename says final. Preserve that ambiguity. School language does not establish French-immersion availability. No test-score rankings are calculated.

The source files are normalized with their provenance. Original raw binaries are not redistributed. The JSON/CSV downloads are derivative public-data products under each source's licence; data licences do not confer rights to third-party names, logos or endorsements. This service is independent of the publishers and is not endorsed by them. No inspection findings, enrolment availability, waiting times, rankings or expiry dates are inferred from absent fields.

## Surrey and Vancouver catchments

Open `catchments/` for both levels at a residential address or public point. The BC Address Geocoder receives address text only when the visitor submits it. Confirm one of its returned civic addresses before viewing the catchments. General street, locality and postal-code matches cannot stand in for a building. The map and coordinate search run against saved boundaries without sending a location. Personal addresses and coordinates are neither stored nor added to the URL or sitemap.

The City of Surrey publishes elementary and secondary FeatureServer layers. The capture records each layer’s actual GIS edit date independently of its download date. The Vancouver School Board publishes dated GIS shapefiles on its catchment page. Their geometry is reprojected with GDAL. Edition labels come from the board’s link text. Point tests use the complete polygons, including holes and disconnected parts. A point on an edge includes that boundary; multiple matches are shown. Catchments indicate published attendance areas. Contact the board about capacity, program-specific exceptions and registration.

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

The build is offline and uses `web/data/latest.json` and `web/data/catchments.json`. `pages.yml` imports daily and on main pushes or manual dispatch, validates completeness and checks count drops before replacing the capture. Any source failure stops publication; the last successful deployment retains its original dates. A successful refresh records the validated normalized snapshot with the GitHub Actions bot identity. Git history retains older captures; builds derive coverage from the chosen capture rather than the present source list.

Enable GitHub Pages with GitHub Actions as its source. Publish only `dist/`; no CNAME belongs here. The scheduled workflow is covered by the generated separate schedule guard and the hub's independently operated watchdog.

## Expand or customize

Edit `config.json`: `presets` accepts `[label, query, province]`; `guide_places` accepts `[province, exact source community]`. For example add `["BC", "Kelowna"]` for an imported BC directory. Extra guide places need only an offline rebuild; unknown places generate no empty pages. `page_size`, `chunk_size` and `max_shortlist` control the interface and data downloads. Filters and counts come from the capture, not the example list.

To add a province, review its licence and schema, add a source entry (`id`, `kind`, URL or CKAN API/resource ID, title, licence, edition, note, minimum), implement that `kind` in `scripts/refresh.py`, and add parser fixtures. Run the refresh command above and review the resulting coverage before pushing. Never silently substitute a new school-year resource: update its edition and notes. A deliberate large registry change requires reviewing `minimum_retained_fraction` rather than bypassing failed validation.

## Search discovery

The offline build writes factual community pages, complete per-community CSVs, canonicals and `sitemap.xml`. The root directory links to every emitted guide. Pages show at most 40 records with an explicit total and links to the full search/export. No arbitrary query permutations or saved personal shortlists enter the sitemap. Related tools and the shared field note explain the source distinctions.

## Checks

Node tests cover filtering, licence-number normalization, safe links and spreadsheet-safe exports. Python tests cover source-specific meanings, completeness failure, stable IDs and real build outputs. `tests/browser_smoke.py` exercises search, comparison, exports and mobile layout in CI using test-only Playwright. See `data-sources.md` for field-level limitations.
