"""Produce every figure used on the site into visuals/.

Static (PNG):
    fig1_price_distribution.png   distribution
    fig2_district_prices.png      comparison across categories
    fig3_monthly_reviews.png      trend over time (busiest districts)
    fig4_price_vs_rating.png      relationship (price vs guest rating)
    fig5_concentration.png        comparison: share of listings and multi-listing hosts
Interactive (HTML):
    interactive_districts.html    plotly scatter of districts
Advanced (HTML):
    map_district_prices.html      folium choropleth of median price by district

Run from the repository root, after scripts/preprocess.py:
    python scripts/figures.py
"""

import json
from pathlib import Path

import folium
import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.express as px

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
RAW_DIR = ROOT / "data" / "raw"
VISUALS = ROOT / "visuals"

# Colours follow the Week 09 rule: grey for context, one accent for the thing the reader must see.
GREY = "#c4c4c4"     # context
DARK_GREY = "#8a8a8a"
INK = "#333333"      # text
ACCENT = "#eb6834"   # the one thing the reader must see
BLUE = "#2a78d6"     # a second highlight, used sparingly
SOURCE_AIRBNB = "Source: Inside Airbnb, Istanbul snapshot {snapshot}"
PRICE_LABEL = "Nightly price (TL)"
TOP_DISTRICTS = 15

plt.rcParams.update({"figure.dpi": 150, "font.size": 11, "axes.spines.top": False,
                     "axes.spines.right": False, "text.color": INK, "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "axes.titleweight": "bold"})


def add_source(fig, text):
    fig.text(0.01, 0.01, text, fontsize=8, color="#555555", ha="left", va="bottom")


def bootstrap_median_ci(values, n_boot=1000, seed=421):
    """95% bootstrap confidence interval for the median."""
    rng = np.random.default_rng(seed)
    values = np.asarray(values)
    medians = [np.median(rng.choice(values, size=len(values), replace=True)) for _ in range(n_boot)]
    return np.percentile(medians, [2.5, 97.5])


def fig_price_distribution(listings, source):
    prices = listings["price"].dropna()
    median = prices.median()
    fig, ax = plt.subplots(figsize=(8, 4.5))
    bins = np.logspace(np.log10(prices.min()), np.log10(prices.max()), 60)
    ax.hist(prices, bins=bins, color=GREY)
    ax.set_xscale("log")
    ax.axvline(median, color=ACCENT, linewidth=2)
    ax.annotate(f"median {median:,.0f} TL", xy=(median, ax.get_ylim()[1] * 0.9),
                xytext=(8, 0), textcoords="offset points", color=ACCENT, fontweight="bold")
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set_xlabel(PRICE_LABEL + ", log scale")
    ax.set_ylabel("Number of listings")
    ax.set_title(f"Half of Istanbul's listings cost less than {median:,.0f} TL a night", loc="left")
    add_source(fig, source)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(VISUALS / "fig1_price_distribution.png")
    plt.close(fig)


def fig_district_prices(listings, source):
    priced = listings[listings["price"].notna() & ~listings["price_outlier"]]
    busiest = listings["district"].value_counts().head(TOP_DISTRICTS).index
    rows = []
    for district in busiest:
        values = priced.loc[priced["district"] == district, "price"]
        low, high = bootstrap_median_ci(values)
        rows.append({"district": district, "median": values.median(), "low": low, "high": high})
    table = pd.DataFrame(rows).sort_values("median")

    fig, ax = plt.subplots(figsize=(8, 6))
    colors = [ACCENT if i == len(table) - 1 else GREY for i in range(len(table))]
    ax.barh(table["district"], table["median"], color=colors,
            xerr=[table["median"] - table["low"], table["high"] - table["median"]],
            error_kw={"ecolor": DARK_GREY, "capsize": 3, "linewidth": 1})
    for y, row in enumerate(table.itertuples()):
        ax.text(row.high + 80, y, f"{row.median:,.0f}", va="center", fontsize=9,
                color=ACCENT if y == len(table) - 1 else INK)
    ax.set_xlim(0, table["high"].max() * 1.15)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set_xlabel("Median nightly price (TL); error bars: 95% bootstrap CI")
    top = table.iloc[-1]
    cheapest = table.iloc[0]
    ax.set_title(f"{top['district']} costs {top['median'] / cheapest['median']:.1f}× {cheapest['district']}: "
                 f"the widest gap among the {TOP_DISTRICTS} busiest districts", loc="left", fontsize=11)
    add_source(fig, source)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(VISUALS / "fig2_district_prices.png")
    plt.close(fig)


def fig_monthly_reviews(monthly, source):
    """Growth of guest reviews since 2019, indexed so that each group's 2019 total = 1.
    Absolute counts hide the story because Beyoglu is so much larger; the index
    shows which part of the city grew fastest."""
    monthly = monthly.set_index("month")
    yearly = monthly.groupby(monthly.index.year).sum()
    first, last = 2019, yearly.index.max() - 1  # last complete year
    index = yearly.loc[first:last] / yearly.loc[first]
    fastest = index.loc[last].idxmax()

    fig, ax = plt.subplots(figsize=(9, 5))
    for column in index.columns:
        is_lead = column == fastest
        color = ACCENT if is_lead else DARK_GREY
        ax.plot(index.index, index[column], color=color, marker="o", markersize=4,
                linewidth=2.5 if is_lead else 1.5, zorder=3 if is_lead else 2)
        ax.annotate(f"{column}  {index.loc[last, column]:.0f}×", xy=(last, index.loc[last, column]),
                    xytext=(8, 0), textcoords="offset points", va="center", color=color,
                    fontweight="bold" if is_lead else "normal")
    ax.axhline(1, color=GREY, linewidth=1, linestyle="--")
    ax.axvspan(2019.6, 2021.4, color="#f0f0f0", zorder=0)
    ax.text(2020.5, ax.get_ylim()[1] * 0.97, "COVID-19", ha="center", va="top", color=DARK_GREY, fontsize=9)
    ax.set_ylim(bottom=0)
    ax.set_xlim(first - 0.3, last + 1.8)
    ax.set_xticks(range(first, last + 1))
    ax.set_ylabel(f"Reviews per year, relative to {first} (= 1×)")
    ax.set_title(f"Outside the three busiest districts, reviews grew {index.loc[last, fastest]:.0f}× "
                 f"from {first} to {last}", loc="left")
    add_source(fig, source)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(VISUALS / "fig3_monthly_reviews.png")
    plt.close(fig)


def fig_price_vs_rating(listings, source):
    """Price by guest-rating group, split by room type. Entire homes and private rooms
    are different products, so mixing them hides how rating and price relate."""
    # All priced listings, extreme prices included: the outliers are drawn as dots, not hidden.
    data = listings[listings["price"].notna() & listings["review_scores_rating"].notna()].copy()
    edges = [0, 4.5, 4.7, 4.9, 5.0]
    labels = ["<4.5", "4.5–4.7", "4.7–4.9", "4.9–5.0"]
    data["rating_group"] = pd.cut(data["review_scores_rating"], edges, labels=labels, include_lowest=True)
    panels = ["Entire home/apt", "Private room"]

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.8), sharey=True)
    for ax, room in zip(axes, panels):
        sub = data[data["room_type"] == room]
        groups = [sub.loc[sub["rating_group"] == g, "price"] for g in labels]
        rho = sub["price"].corr(sub["review_scores_rating"], method="spearman")
        ax.boxplot(groups, tick_labels=[f"{g}\n(n={len(v):,})" for g, v in zip(labels, groups)],
                   showfliers=True, patch_artist=True,
                   flierprops={"marker": "o", "markersize": 2.5, "markerfacecolor": DARK_GREY,
                               "markeredgecolor": "none", "alpha": 0.35},
                   boxprops={"facecolor": "#eeeeee", "edgecolor": DARK_GREY},
                   whiskerprops={"color": DARK_GREY}, capprops={"color": DARK_GREY},
                   medianprops={"color": ACCENT, "linewidth": 2.5})
        for x, values in enumerate(groups, start=1):
            ax.annotate(f"{values.median():,.0f}", xy=(x + 0.3, values.median()), xytext=(4, 0),
                        textcoords="offset points", ha="left", va="center", color=ACCENT, fontsize=9,
                        fontweight="bold", bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})
        ax.set_title(f"{room.replace('/apt', '')}s  (Spearman {rho:.2f})", loc="left", fontsize=11)
        ax.set_xlabel("Guest rating (out of 5)")
        ax.set_yscale("log")
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
        ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    axes[0].set_ylabel(PRICE_LABEL + ", log scale")
    fig.suptitle("Better-rated entire homes cost more; for private rooms the rating makes no difference",
                 x=0.01, ha="left", fontweight="bold", color=INK)
    add_source(fig, source + "; box = middle 50% of listings, orange line = median, "
               "dots = outliers (beyond 1.5 × box height); listings without reviews left out")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(VISUALS / "fig4_price_vs_rating.png")
    plt.close(fig)


def fig_concentration(listings, source):
    """Supports the Beyoglu argument: share of all listings, and share run by multi-listing hosts."""
    top = listings["district"].value_counts().head(8)
    share = top / len(listings) * 100
    multi = listings.groupby("district")["multi_listing_host"].mean().loc[top.index] * 100
    city_multi = listings["multi_listing_host"].mean() * 100
    order = share.index[::-1]
    colors = [ACCENT if d == "Beyoglu" else GREY for d in order]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.8), sharey=True)
    ax1.barh(order, share[order], color=colors)
    for y, d in enumerate(order):
        ax1.text(share[d] + 0.5, y, f"{share[d]:.0f}%", va="center", fontsize=9,
                 color=ACCENT if d == "Beyoglu" else INK)
    ax1.set_xlim(0, 32)
    ax1.set_xlabel("Share of all Istanbul listings (%)")
    ax1.set_title("Where the listings are", loc="left", fontsize=11)

    ax2.barh(order, multi[order], color=colors)
    for y, d in enumerate(order):
        ax2.text(multi[d] + 1, y, f"{multi[d]:.0f}%", va="center", fontsize=9,
                 color=ACCENT if d == "Beyoglu" else INK)
    ax2.axvline(city_multi, color=DARK_GREY, linestyle="--", linewidth=1)
    ax2.text(city_multi - 1, -0.9, f"city average {city_multi:.0f}%", ha="right", fontsize=9, color=DARK_GREY)
    ax2.set_ylim(-1.3, len(order) - 0.5)
    ax2.set_xlim(0, 105)
    ax2.set_xlabel("Listings run by hosts with more than one listing (%)")
    ax2.set_title("Who runs them", loc="left", fontsize=11)

    fig.suptitle(f"Beyoglu holds {share['Beyoglu']:.0f}% of all listings; multi-listing hosts are "
                 f"common everywhere (city {city_multi:.0f}%)", x=0.01, ha="left", fontweight="bold", color=INK)
    add_source(fig, source + "; the eight districts with most listings")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(VISUALS / "fig5_concentration.png")
    plt.close(fig)


def interactive_districts(districts, snapshot):
    fig = px.scatter(
        districts.dropna(subset=["median_price"]),
        x="listings", y="median_price", size="reviews_total", color="share_entire_home",
        hover_name="district", hover_data={"share_multi_listing_host": ":.0%", "share_entire_home": ":.0%"},
        log_x=True, color_continuous_scale="Cividis",
        labels={
            "listings": "Number of listings (log scale)",
            "median_price": "Median nightly price",
            "share_entire_home": "Share entire home",
            "reviews_total": "Total reviews",
            "share_multi_listing_host": "Share multi-listing hosts",
        },
        title="Districts with more listings: are they also more expensive? Hover a bubble for details",
    )
    fig.update_yaxes(rangemode="tozero")
    fig.add_annotation(text=f"Source: Inside Airbnb, Istanbul snapshot {snapshot}",
                                              xref="paper", yref="paper", x=0, y=-0.28, showarrow=False, font={"size": 10})
    fig.update_layout(margin={"b": 110})
    fig.write_html(VISUALS / "interactive_districts.html", include_plotlyjs="cdn")


def map_district_prices(districts, snapshot):
    with open(RAW_DIR / "neighbourhoods.geojson", encoding="utf-8") as f:
        geo = json.load(f)
    lookup = districts.set_index("district")
    for feature in geo["features"]:
        name = feature["properties"].get("neighbourhood")
        row = lookup.loc[name] if name in lookup.index else None
        feature["properties"]["listings"] = int(row["listings"]) if row is not None else 0
        price = row["median_price"] if row is not None else None
        feature["properties"]["median_price"] = f"{price:,.0f}" if price is not None and pd.notna(price) else "n/a"

    m = folium.Map(location=[41.04, 29.0], zoom_start=10, tiles="OpenStreetMap")
    folium.Choropleth(
        geo_data=geo, data=districts, columns=["district", "median_price"],
        key_on="feature.properties.neighbourhood", fill_color="YlGnBu",
        nan_fill_color="white", fill_opacity=0.75, line_opacity=0.4,
        legend_name="Median nightly price (local currency)",
    ).add_to(m)
    folium.GeoJson(
        geo, style_function=lambda _: {"fillOpacity": 0, "weight": 0},
        tooltip=folium.GeoJsonTooltip(
            fields=["neighbourhood", "listings", "median_price"],
            aliases=["District", "Listings", "Median price"]),
    ).add_to(m)
    m.get_root().html.add_child(folium.Element(
        f'<div style="position:fixed;bottom:8px;left:8px;font-size:11px;background:white;padding:2px 4px">'
        f'Source: Inside Airbnb, Istanbul snapshot {snapshot}</div>'))
    m.save(VISUALS / "map_district_prices.html")


def main():
    VISUALS.mkdir(exist_ok=True)
    snapshot = (RAW_DIR / "SNAPSHOT.txt").read_text().strip()
    listings = pd.read_csv(PROCESSED / "listings_clean.csv")
    districts = pd.read_csv(PROCESSED / "district_summary.csv")
    monthly = pd.read_csv(PROCESSED / "monthly_reviews_district.csv", parse_dates=["month"])

    fig_price_distribution(listings, SOURCE_AIRBNB.format(snapshot=snapshot))
    fig_district_prices(listings, SOURCE_AIRBNB.format(snapshot=snapshot))
    fig_monthly_reviews(monthly, SOURCE_AIRBNB.format(snapshot=snapshot))
    fig_price_vs_rating(listings, SOURCE_AIRBNB.format(snapshot=snapshot))
    fig_concentration(listings, SOURCE_AIRBNB.format(snapshot=snapshot))
    interactive_districts(districts, snapshot)
    map_district_prices(districts, snapshot)
    print(f"figures written to {VISUALS.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
