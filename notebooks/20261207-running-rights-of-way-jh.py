import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import math
    import warnings

    import altair as alt
    import folium
    import marimo as mo
    import pandas as pd

    from running_rights_of_way.app import build_app
    from running_rights_of_way.domain import CoverageStatus, SearchArea, TrackPoint
    from running_rights_of_way.settings import AppSettings

    return (
        alt,
        AppSettings,
        CoverageStatus,
        SearchArea,
        TrackPoint,
        build_app,
        folium,
        math,
        mo,
        pd,
        warnings,
    )


@app.cell
def _(mo):
    mo.md(r"""
    # Rights of Way I've Run

    Public rights of way in Bradford from [rowmaps](http://www.rowmaps.com), plus the non-definitive public paths
    in the Bradford urban area from [Bradford Council's spatial data hub][cbmdc], coloured by how much of each
    I've covered on Polar runs, walks and hikes. Run `running_rights_of_way auth` once, then
    `running_rights_of_way sync` to load new activities into the local cache.

    [cbmdc]: https://spatialdata-cbmdc.hub.arcgis.com/search?q=rights%20of%20way

    Contains Ordnance Survey data © Crown copyright and database right 2025. Released under the Open Government Licence.
    """)


@app.cell
def _(AppSettings, build_app):
    rights_of_way_app = build_app(AppSettings())
    return (rights_of_way_app,)


@app.cell
def _(mo):
    centre_lat = mo.ui.number(start=49.0, stop=61.0, step=0.0001, value=53.8347, label="Centre latitude")
    centre_lon = mo.ui.number(start=-8.0, stop=2.0, step=0.0001, value=-1.8093, label="Centre longitude")
    radius_km = mo.ui.slider(start=0.5, stop=25.0, step=0.5, value=1.5, label="Radius (km)", show_value=True)
    mo.vstack([centre_lat, centre_lon, radius_km])
    return centre_lat, centre_lon, radius_km


@app.cell
def _(SearchArea, TrackPoint, centre_lat, centre_lon, radius_km, rights_of_way_app):
    search_area = SearchArea(
        centre=TrackPoint(lat=centre_lat.value, lon=centre_lon.value),
        radius_km=radius_km.value,
    )
    coverage = rights_of_way_app.coverage.coverage(search_area)
    return coverage, search_area


@app.cell
def _(coverage, pd):
    coverage_table = pd.DataFrame(
        {
            "legal_status": [c.right_of_way.legal_status.value for c in coverage],
            "way_type": [c.right_of_way.way_type.value for c in coverage],
            "status": [c.status.value for c in coverage],
        }
    )
    coverage_table.pivot_table(
        index=["legal_status", "way_type"], columns="status", aggfunc="size", fill_value=0, margins=True
    )


@app.cell
def _(CoverageStatus, coverage, folium, math, search_area):
    STATUS_COLOURS = {
        CoverageStatus.DONE: "#2ca02c",
        CoverageStatus.PARTIAL: "#ff7f0e",
        CoverageStatus.NOT_DONE: "#d62728",
        CoverageStatus.INACCESSIBLE: "#7f7f7f",
    }
    KM_PER_DEGREE_LAT = 111.32

    lat_span = search_area.radius_km / KM_PER_DEGREE_LAT
    lon_span = lat_span / math.cos(math.radians(search_area.centre.lat))
    rights_of_way_map = folium.Map(location=[search_area.centre.lat, search_area.centre.lon], tiles="OpenStreetMap")
    folium.Circle(
        location=[search_area.centre.lat, search_area.centre.lon],
        radius=search_area.radius_km * 1000,
        color="#444444",
        weight=1,
        fill=False,
        dash_array="4",
    ).add_to(rights_of_way_map)
    for status, colour in STATUS_COLOURS.items():
        paths = [c for c in coverage if c.status == status]
        layer = folium.FeatureGroup(name=f"{status.value} ({len(paths)})")
        for path in paths:
            tooltip = (
                f"{path.right_of_way.name}<br>{path.right_of_way.way_type.value} "
                f"({path.right_of_way.legal_status.value.lower()})<br>"
                f"{path.covered_fraction:.0%} covered by {len(path.activity_ids)} activities"
            )
            path_end = path.right_of_way.lines[0][0]
            popup_html = (
                f"{tooltip}<br><a href='https://www.google.com/maps/search/?api=1&query={path_end.lat},{path_end.lon}' "
                f"target='_blank' rel='noopener'>Open path end in Google Maps</a>"
            )
            for line in path.right_of_way.lines:
                folium.PolyLine(
                    [[point.lat, point.lon] for point in line],
                    color=colour,
                    weight=3,
                    tooltip=tooltip,
                    popup=folium.Popup(popup_html, max_width=300),
                ).add_to(layer)
        layer.add_to(rights_of_way_map)
    folium.LayerControl(collapsed=False).add_to(rights_of_way_map)
    rights_of_way_map.fit_bounds(
        [
            [search_area.centre.lat - lat_span, search_area.centre.lon - lon_span],
            [search_area.centre.lat + lat_span, search_area.centre.lon + lon_span],
        ]
    )
    rights_of_way_map


@app.cell
def _(coverage, mo, rights_of_way_app):
    completion = rights_of_way_app.completion.score(coverage)
    mo.md(
        f"""
        <div style="text-align: center; margin-top: 1rem;">
          <div style="font-size: 5rem; font-weight: 700; line-height: 1;">{completion.fraction:.1%}</div>
          <div style="font-size: 1.1rem;">complete across {completion.path_count} rights of way
          (partial counts as half; {completion.inaccessible_count} inaccessible excluded)</div>
        </div>
        """
    )


@app.cell
def _(TrackPoint, alt, centre_lat, centre_lon, pd, rights_of_way_app, warnings):
    SERIES_COLOUR = "#257de0"
    RULE_COLOUR = "#666666"
    GRID_COLOUR = "#e5e5e5"
    RADIUS_STEPS_PER_KM = 2
    MAX_RADIUS_KM = 5

    radii_km = [step / RADIUS_STEPS_PER_KM for step in range(1, MAX_RADIUS_KM * RADIUS_STEPS_PER_KM + 1)]
    by_radius = rights_of_way_app.completion_by_radius.completion_by_radius(
        TrackPoint(lat=centre_lat.value, lon=centre_lon.value), radii_km
    )
    radius_table = pd.DataFrame(
        {
            "radius_km": [r.radius_km for r in by_radius],
            "path_count": [r.completion.path_count for r in by_radius],
            "completion": [r.completion.fraction for r in by_radius],
        }
    )
    hover = alt.selection_point(fields=["radius_km"], nearest=True, on="pointerover", clear="pointerout", empty=False)
    radius_tooltip = [
        alt.Tooltip("radius_km:Q", title="Radius (km)", format=".1f"),
        alt.Tooltip("path_count:Q", title="Paths", format=",d"),
        alt.Tooltip("completion:Q", title="Completion", format=".1%"),
    ]

    def panel(field: str, title: str, axis_format: str, show_x_axis: bool) -> alt.LayerChart:
        x = alt.X(
            "radius_km:Q",
            title="Radius (km)" if show_x_axis else None,
            axis=alt.Axis(labels=show_x_axis, values=[0, *radii_km], format=".1f"),
            scale=alt.Scale(domain=[0, MAX_RADIUS_KM], nice=False),
        )
        y = alt.Y(field, title=None, axis=alt.Axis(format=axis_format))
        base = alt.Chart(radius_table).encode(x=x)
        line = base.mark_line(color=SERIES_COLOUR, strokeWidth=2).encode(y=y)
        hover_targets = (
            base.mark_point(color=SERIES_COLOUR, filled=True, size=80)
            .encode(y=y, opacity=alt.condition(hover, alt.value(1), alt.value(0)), tooltip=radius_tooltip)
            .add_params(hover)
        )
        crosshair = base.mark_rule(color=RULE_COLOUR, strokeWidth=1).transform_filter(hover)
        return alt.layer(line, crosshair, hover_targets).properties(width="container", height=180, title=title)

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Automatically deduplicated selection parameter")
        radius_chart = alt.vconcat(
            panel("path_count:Q", "Rights of way in radius", ",d", show_x_axis=False),
            panel("completion:Q", "Completion", ".0%", show_x_axis=True),
        )
    radius_chart.configure_axis(gridColor=GRID_COLOUR, domainColor=RULE_COLOUR, tickColor=RULE_COLOUR).configure_view(
        stroke=None
    ).configure_title(anchor="start", fontSize=13)


if __name__ == "__main__":
    app.run()
