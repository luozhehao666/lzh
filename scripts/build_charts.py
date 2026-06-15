from __future__ import annotations

from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw, ImageFont


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
ASSET_DIR = BASE_DIR / "assets"

CN_FONT = "C:/Windows/Fonts/msyh.ttc"        # 微软雅黑
CN_FONT_LIGHT = "C:/Windows/Fonts/msyhbd.ttc" # 微软雅黑粗体

COUNTRIES = ["USA", "China", "Russia", "Germany", "UK", "Japan"]
SPORTS = ["Athletics", "Swimming", "Gymnastics", "Diving", "Table Tennis", "Weightlifting", "Shooting", "Rowing"]


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(CN_FONT if bold else CN_FONT_LIGHT, size=size)


def load_data() -> pd.DataFrame:
    athletes = pd.read_csv(DATA_DIR / "athlete_events.csv")
    regions = pd.read_csv(DATA_DIR / "noc_regions.csv")
    df = athletes.merge(regions, on="NOC", how="left")
    df["region"] = df["region"].fillna(df["Team"])
    return df


def medal_rows(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["Medal"].notna()].copy()


def draw_country_trend(df: pd.DataFrame) -> Path:
    medals = medal_rows(df)
    summer = medals[
        (medals["Season"] == "Summer")
        & (medals["Year"].between(1984, 2016))
        & (medals["region"].isin(COUNTRIES))
    ]
    trend = summer.groupby(["Year", "region"], as_index=False).size().rename(columns={"size": "Total"})
    path = ASSET_DIR / "word_fig_country_trend.png"

    width, height = 1500, 760
    left, right, top, bottom = 120, 260, 110, 110
    chart_w, chart_h = width - left - right, height - top - bottom
    years = sorted(trend["Year"].unique())
    max_value = int(trend["Total"].max())
    colors = {
        "USA": "#245c8f",
        "China": "#c43b36",
        "Russia": "#7b4ea3",
        "Germany": "#4b8f5a",
        "UK": "#d28a28",
        "Japan": "#2f8f8f",
    }

    def x_pos(year: int) -> float:
        return left + (year - min(years)) / (max(years) - min(years)) * chart_w

    def y_pos(value: int) -> float:
        return top + chart_h - value / max_value * chart_h

    img = Image.new("RGB", (width, height), "white")
    d = ImageDraw.Draw(img)
    d.text((left, 32), "主要国家夏季奥运奖牌记录趋势", fill="#1b2430", font=font(34, True))
    d.text((left, 76), "1984-2016，按运动员-项目获奖记录计数", fill="#586374", font=font(22))

    for tick in range(0, max_value + 1, max(1, max_value // 5)):
        y = y_pos(tick)
        d.line((left, y, left + chart_w, y), fill="#e8edf2", width=2)
        d.text((left - 18, y - 10), str(tick), fill="#647180", font=font(18), anchor="ra")

    d.line((left, top, left, top + chart_h), fill="#cfd6df", width=2)
    d.line((left, top + chart_h, left + chart_w, top + chart_h), fill="#cfd6df", width=2)

    for year in years:
        if year % 8 == 0:
            x = x_pos(year)
            d.text((x, height - 62), str(year), fill="#647180", font=font(18), anchor="ma")

    for country in COUNTRIES:
        country_trend = trend[trend["region"] == country].sort_values("Year")
        if country_trend.empty:
            continue
        pts = [(x_pos(int(r.Year)), y_pos(int(r.Total))) for r in country_trend.itertuples()]
        if len(pts) > 1:
            d.line(pts, fill=colors[country], width=5, joint="curve")
        for x, y in pts:
            d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=colors[country])

    lx, ly = width - 215, 130
    for idx, country in enumerate(COUNTRIES):
        y = ly + idx * 36
        d.rectangle((lx, y - 12, lx + 22, y + 10), fill=colors[country])
        d.text((lx + 32, y - 15), country, fill="#253041", font=font(20))

    img.save(path, quality=95)
    return path


def draw_global_top10(df: pd.DataFrame) -> Path:
    medals = medal_rows(df)
    top10 = medals.groupby("region", as_index=False).size().rename(columns={"size": "Total"}).sort_values("Total", ascending=False).head(10)
    path = ASSET_DIR / "word_fig_global_top10.png"
    width, height = 1500, 820
    left, top = 260, 120
    chart_w = 1080
    row_h = 56
    max_value = int(top10["Total"].max())

    img = Image.new("RGB", (width, height), "white")
    d = ImageDraw.Draw(img)
    d.text((70, 34), "全球奖牌记录 Top 10", fill="#1b2430", font=font(36, True))
    d.text((70, 82), "1896-2016，所有夏冬奥奖牌记录汇总", fill="#586374", font=font(23))

    for idx, row in enumerate(top10.itertuples()):
        y = top + idx * row_h
        bar_w = int(row.Total) / max_value * chart_w
        d.text((left - 22, y + 24), str(row.region), fill="#253041", font=font(22), anchor="ra")
        d.rounded_rectangle((left, y + 8, left + bar_w, y + 40), radius=5, fill="#477a9f")
        d.text((left + bar_w + 14, y + 16), f"{int(row.Total):,}", fill="#253041", font=font(20))

    img.save(path, quality=95)
    return path


def draw_sport_heatmap(df: pd.DataFrame) -> Path:
    medals = medal_rows(df)
    heat = (
        medals[medals["region"].isin(COUNTRIES) & medals["Sport"].isin(SPORTS)]
        .groupby(["region", "Sport"])
        .size()
        .unstack(fill_value=0)
        .reindex(index=COUNTRIES, columns=SPORTS, fill_value=0)
    )
    path = ASSET_DIR / "word_fig_sport_heatmap.png"
    cell_w, cell_h = 145, 66
    left, top = 170, 140
    width = left + len(SPORTS) * cell_w + 60
    height = top + len(COUNTRIES) * cell_h + 95
    max_value = int(heat.max().max())

    def color(value: int) -> tuple[int, int, int]:
        ratio = value / max_value if max_value else 0
        return (int(235 - 178 * ratio), int(246 - 81 * ratio), int(248 - 78 * ratio))

    img = Image.new("RGB", (width, height), "white")
    d = ImageDraw.Draw(img)
    d.text((58, 34), "国家优势项目热力图", fill="#1b2430", font=font(34, True))
    d.text((58, 80), "颜色越深表示该国家在该项目中的奖牌记录越多", fill="#586374", font=font(22))

    for col_idx, sport in enumerate(SPORTS):
        x = left + col_idx * cell_w + cell_w / 2
        d.text((x, 120), sport, fill="#253041", font=font(17), anchor="ma")

    for row_idx, country in enumerate(COUNTRIES):
        y = top + row_idx * cell_h
        d.text((left - 18, y + 38), country, fill="#253041", font=font(20), anchor="ra")
        for col_idx, sport in enumerate(SPORTS):
            value = int(heat.loc[country, sport])
            x = left + col_idx * cell_w
            d.rectangle((x, y, x + cell_w - 4, y + cell_h - 4), fill=color(value), outline="white")
            if value:
                d.text((x + cell_w / 2, y + 38), str(value), fill="#102030", font=font(18), anchor="ma")

    img.save(path, quality=95)
    return path


def generate_all_charts() -> dict[str, Path]:
    ASSET_DIR.mkdir(exist_ok=True)
    df = load_data()
    
    charts = {
        "country_trend": draw_country_trend(df),
        "global_top10": draw_global_top10(df),
        "sport_heatmap": draw_sport_heatmap(df),
    }
    
    print(f"图表已生成到 {ASSET_DIR}:")
    for name, path in charts.items():
        print(f"  - {name}: {path}")
    
    return charts


if __name__ == "__main__":
    generate_all_charts()