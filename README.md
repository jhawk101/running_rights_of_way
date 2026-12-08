# running_rights_of_way

How many footpaths? How many?

How much of each public right of way in Bradford I've covered on Polar runs, walks and hikes, shown on a map in a marimo notebook.

## Data

- Rights of way: [rowmaps](http://www.rowmaps.com) GPX files and Bradford Council's [non-definitive public paths](https://spatialdata-cbmdc.hub.arcgis.com/search?q=rights%20of%20way) GeoJSON, in `data/external/rights-of-way/`.
- Activities: the Polar AccessLink API, cached as JSON in `data/raw/polar/activities/`.
- Paths that can't be used: `config/inaccessible_rights_of_way.toml`.

Contains Ordnance Survey data © Crown copyright and database right 2025. Released under the Open Government Licence.

The rights of way files are committed in `data/external/rights-of-way/`. The rowmaps GPX files carry their full licence and attribution statement, which must stay with them.

## Setup

1. Copy `.env.example` to `.env` and fill in your Polar client ID and secret.
2. `make install`
3. `make auth` once, to log in to Polar and save a refresh token in `data/raw/polar/token.json`.
4. `make sync` to download new activities into the cache. If it hits Polar's rate limit, run it again in 15 minutes; progress is kept.
5. `make notebook` to open the map.

## Development

- `make test` runs the tests.
- `make check` runs pre-commit (ruff, uv lock) and deptry.
