from __future__ import annotations

from pathlib import Path
import pandas as pd
from PIL import Image, ImageChops, ImageDraw, ImageFont


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
ASSET_DIR = BASE_DIR / "assets"
POSTER_PATH = BASE_DIR / "奥运百年奖牌格局可视化海报.png"

CN_FONT = "C:/Windows/Fonts/msyh.ttc"        # 微软雅黑
CN_FONT_LIGHT = "C:/Windows/Fonts/msyhbd.ttc" # 微软雅黑粗体

COUNTRIES = ["USA", "China", "Russia", "Germany", "UK", "Japan"]
MEDALS = ["Gold", "Silver", "Bronze"]
MEDAL_COLORS = {"Gold": "#d89b2b", "Silver": "#9ca8b4", "Bronze": "#a86b45"}
COUNTRY_COLORS = {
    "USA": "#245c8f",
    "China": "#c43b36",
    "Russia": "#7b4ea3",
    "Germany": "#4b8f5a",
    "UK": "#d28a28",
    "Japan": "#2f8f8f",
}


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(CN_FONT if bold else CN_FONT_LIGHT, size=size)


def load_data() -> pd.DataFrame:
    athletes = pd.read_csv(DATA_DIR / "athlete_events.csv")
    regions = pd.read_csv(DATA_DIR / "noc_regions.csv")
    df = athletes.merge(regions, on="NOC", how="left")
    df["region"] = df["region"].fillna(df["Team"])
    df["Age"] = pd.to_numeric(df["Age"], errors="coerce")
    return df


def medal_rows(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["Medal"].notna()].copy()


def panel(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], title: str) -> tuple[int, int, int, int]:
    x, y, w, h = box
    draw.rectangle((x, y, x + w, y + h), fill="white", outline="#bfc4ca", width=3)
    draw.rectangle((x, y, x + w, y + 42), fill="#e7e7e7", outline="#bfc4ca", width=2)
    draw.text((x + 14, y + 9), title, fill="#333333", font=font(20, True))
    return x + 12, y + 54, w - 24, h - 66


def fit_paste(canvas: Image.Image, img_path: Path, area: tuple[int, int, int, int]) -> None:
    x, y, w, h = area
    img = Image.open(img_path).convert("RGB")
    bg = Image.new("RGB", img.size, "white")
    diff = ImageChops.difference(img, bg)
    bbox = diff.getbbox()
    if bbox:
        pad = 24
        left = max(0, bbox[0] - pad)
        top = max(0, bbox[1] - pad)
        right = min(img.width, bbox[2] + pad)
        bottom = min(img.height, bbox[3] + pad)
        img = img.crop((left, top, right, bottom))
    ratio = min(w / img.width, h / img.height)
    new_size = (max(1, int(img.width * ratio)), max(1, int(img.height * ratio)))
    img = img.resize(new_size, Image.Resampling.LANCZOS)
    px = x + (w - img.width) // 2
    py = y + (h - img.height) // 2
    canvas.paste(img, (px, py))


def chart_frame(width: int, height: int, title: str, subtitle: str = "") -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (width, height), "white")
    d = ImageDraw.Draw(img)
    d.text((36, 24), title, fill="#1b2430", font=font(30, True))
    if subtitle:
        d.text((36, 63), subtitle, fill="#67727f", font=font(18))
    return img, d


def draw_age_histogram(df: pd.DataFrame) -> Path:
    path = ASSET_DIR / "poster_age_histogram.png"
    ages = df["Age"].dropna()
    medals = medal_rows(df)["Age"].dropna()
    bins = list(range(10, 71, 4))
    all_counts = pd.cut(ages, bins=bins).value_counts().sort_index()
    medal_counts = pd.cut(medals, bins=bins).value_counts().sort_index()

    img, d = chart_frame(900, 520, "运动员年龄分布", "灰色为参赛记录，红色为获奖记录")
    left, right, top, bottom = 70, 40, 110, 70
    cw, ch = img.width - left - right, img.height - top - bottom
    max_count = max(all_counts.max(), 1)
    bar_w = cw / len(all_counts)

    for i, (idx, value) in enumerate(all_counts.items()):
        x = left + i * bar_w
        h = value / max_count * ch
        d.rectangle((x + 2, top + ch - h, x + bar_w - 2, top + ch), fill="#cfd7df")
        mv = medal_counts.get(idx, 0)
        mh = mv / max_count * ch
        d.rectangle((x + 6, top + ch - mh, x + bar_w - 6, top + ch), fill="#c84a4a")

    d.line((left, top + ch, left + cw, top + ch), fill="#b8c0c8", width=2)
    d.line((left, top, left, top + ch), fill="#b8c0c8", width=2)
    for age in [10, 20, 30, 40, 50, 60, 70]:
        x = left + (age - bins[0]) / (bins[-1] - bins[0]) * cw
        d.text((x, img.height - 42), str(age), fill="#657080", font=font(15), anchor="ma")
    img.save(path, quality=95)
    return path


def draw_gender_trend(df: pd.DataFrame) -> Path:
    path = ASSET_DIR / "poster_gender_trend.png"
    years = sorted(df["Year"].unique())
    data = df.groupby(["Year", "Sex"])["ID"].nunique().unstack(fill_value=0).reindex(years)

    img, d = chart_frame(980, 520, "男女运动员参与度变化", "按年份统计唯一运动员数")
    left, right, top, bottom = 80, 120, 112, 70
    cw, ch = img.width - left - right, img.height - top - bottom
    max_value = max(int(data.max().max()), 1)

    def xy(year: int, value: int) -> tuple[float, float]:
        x = left + (year - min(years)) / (max(years) - min(years)) * cw
        y = top + ch - value / max_value * ch
        return x, y

    for tick in range(0, max_value + 1, max(1, max_value // 4)):
        y = top + ch - tick / max_value * ch
        d.line((left, y, left + cw, y), fill="#edf1f5", width=2)

    for sex, color, label in [("M", "#315f72", "男"), ("F", "#c65d4a", "女")]:
        pts = [xy(int(year), int(data.loc[year, sex])) for year in years if sex in data.columns]
        d.line(pts, fill=color, width=4)
        for x, y in pts[::6]:
            d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=color)
        d.rectangle((img.width - 100, top + (0 if sex == "M" else 32), img.width - 78, top + 20 + (0 if sex == "M" else 32)), fill=color)
        d.text((img.width - 70, top - 3 + (0 if sex == "M" else 32)), label, fill="#253041", font=font(18))

    d.line((left, top + ch, left + cw, top + ch), fill="#b8c0c8", width=2)
    d.line((left, top, left, top + ch), fill="#b8c0c8", width=2)
    for year in [1896, 1920, 1952, 1984, 2016]:
        x, _ = xy(year, 0)
        d.text((x, img.height - 42), str(year), fill="#657080", font=font(15), anchor="ma")
    img.save(path, quality=95)
    return path


def draw_medal_stack(df: pd.DataFrame) -> Path:
    path = ASSET_DIR / "poster_medal_stack.png"
    medals = medal_rows(df)
    counts = (
        medals[medals["region"].isin(COUNTRIES)]
        .groupby(["region", "Medal"])
        .size()
        .unstack(fill_value=0)
        .reindex(index=COUNTRIES, columns=MEDALS, fill_value=0)
    )
    img, d = chart_frame(900, 520, "主要国家奖牌类型构成", "金银铜牌记录累计")
    left, top = 130, 115
    chart_w, row_h = 670, 45
    max_total = int(counts.sum(axis=1).max())

    for i, country in enumerate(COUNTRIES):
        y = top + i * row_h
        d.text((left - 18, y + 20), country, fill="#253041", font=font(18), anchor="ra")
        x = left
        for medal in MEDALS:
            val = int(counts.loc[country, medal])
            bw = val / max_total * chart_w
            d.rectangle((x, y + 8, x + bw, y + 32), fill=MEDAL_COLORS[medal])
            x += bw
        d.text((left + chart_w + 12, y + 13), f"{int(counts.loc[country].sum()):,}", fill="#253041", font=font(16))

    lx, ly = left, img.height - 70
    for medal in MEDALS:
        d.rectangle((lx, ly, lx + 22, ly + 18), fill=MEDAL_COLORS[medal])
        d.text((lx + 30, ly - 2), medal, fill="#253041", font=font(16))
        lx += 130
    img.save(path, quality=95)
    return path


def draw_china_sports(df: pd.DataFrame) -> Path:
    path = ASSET_DIR / "poster_china_sports.png"
    medals = medal_rows(df)
    china = (
        medals[(medals["region"] == "China") & (medals["Year"] >= 1984)]
        .groupby("Sport")
        .size()
        .sort_values(ascending=False)
        .head(10)
    )
    img, d = chart_frame(900, 560, "中国 1984 后优势项目", "按运动员-项目奖牌记录累计")
    left, top = 215, 110
    chart_w, row_h = 565, 38
    max_value = int(china.max())
    label_map = {
        "Short Track Speed Skating": "Short Track",
        "Synchronized Swimming": "Sync Swimming",
    }
    for i, (sport, value) in enumerate(china.items()):
        y = top + i * row_h
        d.text((left - 14, y + 22), label_map.get(str(sport), str(sport)), fill="#253041", font=font(17), anchor="ra")
        bw = value / max_value * chart_w
        d.rounded_rectangle((left, y + 8, left + bw, y + 30), radius=4, fill="#c43b36")
        d.text((left + bw + 10, y + 12), str(int(value)), fill="#253041", font=font(15))
    img.save(path, quality=95)
    return path


def draw_radial_summary(df: pd.DataFrame) -> Path:
    path = ASSET_DIR / "poster_radial_summary.png"
    medals = medal_rows(df)
    counts = (
        medals[medals["region"].isin(COUNTRIES)]
        .groupby(["region", "Medal"])
        .size()
        .unstack(fill_value=0)
        .reindex(index=COUNTRIES, columns=MEDALS, fill_value=0)
    )
    img, d = chart_frame(900, 560, "国家奖牌结构环图", "每一环代表一个国家的金银铜构成")
    cx, cy = 450, 295
    radius = 210
    ring = 24
    gap = 8

    for idx, country in enumerate(COUNTRIES):
        total = max(int(counts.loc[country].sum()), 1)
        start = -90
        r_outer = radius - idx * (ring + gap)
        r_inner = r_outer - ring
        bbox = (cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer)
        for medal in MEDALS:
            angle = counts.loc[country, medal] / total * 360
            d.pieslice(bbox, start=start, end=start + angle, fill=MEDAL_COLORS[medal])
            start += angle
        d.ellipse((cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner), fill="white")
        d.text((cx + radius + 35, cy - radius + idx * 34), country, fill=COUNTRY_COLORS[country], font=font(18, True))

    d.text((cx, cy - 10), "Olympic", fill="#253041", font=font(22, True), anchor="ma")
    d.text((cx, cy + 20), "Medals", fill="#657080", font=font(18), anchor="ma")
    img.save(path, quality=95)
    return path


def draw_kpi_panel(draw: ImageDraw.ImageDraw, area: tuple[int, int, int, int], df: pd.DataFrame) -> None:
    x, y, w, h = area
    medals = medal_rows(df)
    kpis = [
        ("参赛记录", f"{len(df):,}"),
        ("运动员", f"{df['ID'].nunique():,}"),
        ("奖牌记录", f"{len(medals):,}"),
        ("中国1984后", f"{len(medals[(medals['region'] == 'China') & (medals['Year'] >= 1984)]):,}"),
    ]
    card_h = (h - 30) // 4
    for idx, (label, value) in enumerate(kpis):
        cy = y + idx * (card_h + 10)
        draw.rounded_rectangle((x, cy, x + w, cy + card_h), radius=8, fill="#f7f8fa", outline="#d8dde3", width=2)
        draw.text((x + 22, cy + 18), label, fill="#5f6c78", font=font(20))
        draw.text((x + 22, cy + 58), value, fill="#182f46", font=font(34, True))


def build_poster() -> None:
    ASSET_DIR.mkdir(exist_ok=True)
    df = load_data()
    trend = ASSET_DIR / "word_fig_country_trend.png"
    top10 = ASSET_DIR / "word_fig_global_top10.png"
    heatmap = ASSET_DIR / "word_fig_sport_heatmap.png"
    age = draw_age_histogram(df)
    gender = draw_gender_trend(df)
    stack = draw_medal_stack(df)
    china = draw_china_sports(df)
    radial = draw_radial_summary(df)

    width, height = 3200, 2000
    canvas = Image.new("RGB", (width, height), "#f5f5f5")
    d = ImageDraw.Draw(canvas)

    d.rectangle((0, 0, width, 72), fill="white", outline="#bfc4ca", width=3)
    d.text((68, 18), "奥运百年奖牌格局可视化分析页面", fill="#111111", font=font(38, True))
    d.text((1170, 20), "120 Years of Olympic History Visualization System", fill="#182f46", font=font(30, True))
    d.rectangle((2880, 8, 3170, 64), fill="#fbfbfb", outline="#d8dde3", width=2)
    d.text((2930, 23), "交互式仪表盘", fill="#555555", font=font(22))

    content_y = 86
    left_w = 2310
    right_x = 2330
    right_w = 850

    area = panel(d, (16, content_y, 330, 650), "核心指标")
    draw_kpi_panel(d, area, df)

    area = panel(d, (360, content_y, 1070, 650), "国家奖牌趋势")
    fit_paste(canvas, trend, area)

    area = panel(d, (1444, content_y, 870, 650), "优势项目热力图")
    fit_paste(canvas, heatmap, area)

    area = panel(d, (16, 752, 620, 430), "运动员年龄与奖牌分布")
    fit_paste(canvas, age, area)

    area = panel(d, (650, 752, 820, 430), "主要国家奖牌类型构成")
    fit_paste(canvas, stack, area)

    area = panel(d, (1484, 752, 830, 430), "男女运动员参与趋势")
    fit_paste(canvas, gender, area)

    area = panel(d, (16, 1198, 680, 760), "中国优势项目")
    fit_paste(canvas, china, area)

    area = panel(d, (710, 1198, 750, 760), "国家奖牌结构环图")
    fit_paste(canvas, radial, area)

    area = panel(d, (1474, 1198, 840, 760), "项目说明")
    x, y, w, h = area
    text_blocks = [
        ("数据来源", "Heywhale / Kaggle 公开奥运历史数据集，覆盖 1896-2016 年运动员参赛记录。"),
        ("分析任务", "国家奖牌趋势、全球排名、优势项目、运动员年龄与性别参与度。"),
        ("交互筛选", "支持按年份、季节、国家/地区和项目筛选，并通过多标签页切换视图。"),
        ("统计口径", "奖牌数按运动员-项目记录计数，团队项目会按获奖运动员累计。"),
    ]
    yy = y + 10
    for title, body in text_blocks:
        d.text((x + 16, yy), title, fill="#182f46", font=font(26, True))
        yy += 38
        lines = wrap_text(body, 26)
        for line in lines:
            d.text((x + 16, yy), line, fill="#303a45", font=font(22))
            yy += 34
        yy += 26

    right_panels = [
        ("全球奖牌排名", top10),
        ("运动员年龄分布", age),
        ("性别参与度变化", gender),
        ("中国优势项目", china),
    ]
    rp_h = 468
    for idx, (title, img) in enumerate(right_panels):
        py = 86 + idx * (rp_h + 16)
        area = panel(d, (right_x, py, right_w, rp_h), title)
        fit_paste(canvas, img, area)

    d.rectangle((0, height - 44, width, height), fill="white", outline="#bfc4ca", width=2)
    d.text((36, height - 32), "奥运百年奖牌格局可视化分析 | Python + Pandas + Plotly + Streamlit", fill="#586374", font=font(20))
    d.text((width - 520, height - 32), "数据范围：1896-2016 | 运动员-项目记录口径", fill="#586374", font=font(20))

    canvas.save(POSTER_PATH, quality=95)


def wrap_text(text: str, max_chars: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for char in text:
        current += char
        if len(current) >= max_chars:
            lines.append(current)
            current = ""
    if current:
        lines.append(current)
    return lines


if __name__ == "__main__":
    build_poster()
