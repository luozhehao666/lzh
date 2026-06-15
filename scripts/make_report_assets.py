from __future__ import annotations

from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
ASSET_DIR = BASE_DIR / "assets"
OUT_PATH = BASE_DIR / "奥运百年奖牌格局可视化分析项目报告.docx"

CN_FONT = "C:/Windows/Fonts/msyh.ttc"        # 微软雅黑
CN_FONT_LIGHT = "C:/Windows/Fonts/msyhbd.ttc" # 微软雅黑粗体
BODY_FONT = "STHeiti"
TITLE_COLOR = RGBColor(24, 47, 70)
HEADING_COLOR = RGBColor(37, 92, 136)
MUTED_COLOR = RGBColor(91, 101, 112)
TABLE_HEADER_FILL = "E8EEF5"
CALLOUT_FILL = "F3F7FB"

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


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_width(cell, width: int) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_w = tc_pr.find(qn("w:tcW"))
    if tc_w is None:
        tc_w = OxmlElement("w:tcW")
        tc_pr.append(tc_w)
    tc_w.set(qn("w:w"), str(width))
    tc_w.set(qn("w:type"), "dxa")


def set_table_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = "w:" + edge
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "6")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), "DADCE0")


def set_east_asia(run, name: str = BODY_FONT) -> None:
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)


def add_run(paragraph, text: str, bold: bool = False, color: RGBColor | None = None, size: int | None = None):
    run = paragraph.add_run(text)
    set_east_asia(run)
    run.bold = bold
    if color:
        run.font.color.rgb = color
    if size:
        run.font.size = Pt(size)
    return run


def add_paragraph(doc: Document, text: str = "", style: str | None = None):
    p = doc.add_paragraph(style=style)
    if text:
        add_run(p, text)
    return p


def add_bullet(doc: Document, text: str) -> None:
    p = doc.add_paragraph(style="List Bullet")
    add_run(p, text)


def add_number(doc: Document, text: str) -> None:
    p = doc.add_paragraph(style="List Number")
    add_run(p, text)


def add_table(doc: Document, headers: list[str], rows: list[list[str]], widths: list[int]) -> None:
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table)
    header_cells = table.rows[0].cells
    for idx, header in enumerate(headers):
        set_cell_width(header_cells[idx], widths[idx])
        set_cell_shading(header_cells[idx], TABLE_HEADER_FILL)
        header_cells[idx].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = header_cells[idx].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_run(p, header, bold=True, color=TITLE_COLOR, size=9)
    for row in rows:
        cells = table.add_row().cells
        for idx, value in enumerate(row):
            set_cell_width(cells[idx], widths[idx])
            cells[idx].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cells[idx].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if value.replace(",", "").isdigit() else WD_ALIGN_PARAGRAPH.LEFT
            add_run(p, value, size=9)
    doc.add_paragraph()


def add_figure(doc: Document, image_path: Path, caption: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    run.add_picture(str(image_path), width=Inches(6.25))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_run(cap, caption, color=MUTED_COLOR, size=9)


def style_doc(doc: Document) -> None:
    section = doc.sections[0]
    section.top_margin = Inches(0.8)
    section.bottom_margin = Inches(0.8)
    section.left_margin = Inches(0.85)
    section.right_margin = Inches(0.85)
    section.header_distance = Inches(0.45)
    section.footer_distance = Inches(0.45)

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = BODY_FONT
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.25

    for style_name, size, color, before, after in [
        ("Heading 1", 16, HEADING_COLOR, 14, 7),
        ("Heading 2", 13, HEADING_COLOR, 10, 5),
        ("Heading 3", 11.5, TITLE_COLOR, 8, 4),
    ]:
        st = styles[style_name]
        st.font.name = BODY_FONT
        st._element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = color
        st.paragraph_format.space_before = Pt(before)
        st.paragraph_format.space_after = Pt(after)
        st.paragraph_format.keep_with_next = True

    for style_name in ["List Bullet", "List Number"]:
        st = styles[style_name]
        st.font.name = BODY_FONT
        st._element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
        st.font.size = Pt(10)
        st.paragraph_format.space_after = Pt(4)
        st.paragraph_format.line_spacing = 1.2


def add_title_page(doc: Document) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(74)
    add_run(p, "奥运百年奖牌格局", bold=True, color=TITLE_COLOR, size=28)

    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p2.paragraph_format.space_after = Pt(24)
    add_run(p2, "可视化分析项目报告", bold=True, color=TITLE_COLOR, size=22)

    p3 = doc.add_paragraph()
    p3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_run(p3, "基于 120 Years of Olympic History 数据集", color=MUTED_COLOR, size=12)

    doc.add_paragraph()
    meta = [
        ["项目类型", "交互式数据可视化分析"],
        ["技术工具", "Python / Pandas / Plotly / Streamlit"],
        ["数据范围", "1896-2016 年奥运运动员参赛记录"],
        ["交付内容", "Streamlit 仪表盘、项目文档、Word 报告"],
    ]
    add_table(doc, ["项目", "说明"], meta, [2400, 6500])
    doc.add_page_break()


def add_callout(doc: Document, items: list[str]) -> None:
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table)
    cell = table.rows[0].cells[0]
    set_cell_width(cell, 9000)
    set_cell_shading(cell, CALLOUT_FILL)
    for idx, item in enumerate(items):
        p = cell.paragraphs[0] if idx == 0 else cell.add_paragraph()
        add_run(p, item, size=10)
    doc.add_paragraph()


def build_docx() -> None:
    ASSET_DIR.mkdir(exist_ok=True)
    df = load_data()
    medals = medal_rows(df)
    trend_img = draw_country_trend(df)
    top_img = draw_global_top10(df)
    heat_img = draw_sport_heatmap(df)

    doc = Document()
    style_doc(doc)
    add_title_page(doc)

    # 数据概况表格
    add_table(
        doc,
        ["文件", "作用", "主要字段"],
        [
            ["athlete_events.csv", "运动员参赛记录", "ID、Name、Sex、Age、Team、NOC、Games、Year、Season、Sport、Event、Medal"],
            ["noc_regions.csv", "NOC 与国家/地区映射", "NOC、region、notes"],
        ],
        [2300, 2300, 4700],
    )

    # 图表
    add_figure(doc, trend_img, "图 1 主要国家夏季奥运奖牌记录趋势")
    add_figure(doc, top_img, "图 2 全球奖牌记录 Top 10")
    add_figure(doc, heat_img, "图 3 国家优势项目热力图")

    doc.save(OUT_PATH)


if __name__ == "__main__":
    build_docx()