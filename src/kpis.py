from pathlib import Path
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Font

RAW_PRICES = Path("data/raw/smard_prices.csv")
CONSUMPTION = Path("data/synthetic/branch_consumption.csv")
OUT_DIR = Path("output")
OUT_DIR.mkdir(parents=True, exist_ok=True)
EXCEL_OUT = OUT_DIR / "controlling_dashboard.xlsx"
LOG_OUT = OUT_DIR / "data_quality_log.txt"


def load_monthly_prices(path):
    """Đọc file SMARD và tính giá điện trung bình theo tháng (EUR/MWh)."""
    df = pd.read_csv(path, sep=";", decimal=",", thousands=".",
                     na_values=["-", ""], encoding="utf-8-sig")
    date_col = next(c for c in df.columns if c.strip().lower().startswith("datum"))
    price_col = next(c for c in df.columns if "Deutschland" in c or "€/MWh" in c)

    df["date"] = pd.to_datetime(df[date_col], format="%d.%m.%Y", errors="coerce")
    df["price"] = pd.to_numeric(df[price_col], errors="coerce")
    df = df.dropna(subset=["date", "price"])

    monthly = df.groupby(df["date"].dt.strftime("%Y-%m"))["price"].mean().round(2)
    return monthly.reset_index().rename(columns={"date": "month", "price": "price_eur_mwh"})


def load_consumption(path, log):
    """Làm sạch dữ liệu chi nhánh và ghi lại mọi thay đổi vào log."""
    df = pd.read_csv(path)

    before = len(df)
    df = df.drop_duplicates()
    log.append(f"Trùng lặp đã loại bỏ: {before - len(df)} dòng")

    negative = df["actual_kwh"] < 0
    log.append(f"Giá trị âm đã loại bỏ: {int(negative.sum())} dòng")
    df = df[~negative].dropna(subset=["actual_kwh"])

    all_months = sorted(df["month"].unique())
    for branch, g in df.groupby("branch"):
        missing = sorted(set(all_months) - set(g["month"]))
        if missing:
            log.append(f"Tháng thiếu ở {branch}: {', '.join(missing)}")

    return df


def write_excel(df):
    wb = Workbook()

    # Sheet Data: dữ liệu từng dòng, các cột tiền tính bằng công thức Excel
    ws = wb.active
    ws.title = "Data"
    ws.append(["Branch", "Month", "Budget kWh", "Actual kWh", "Price EUR/MWh",
               "Budget EUR", "Actual EUR", "Variance EUR", "Variance %"])
    for i, r in enumerate(df.itertuples(index=False), start=2):
        ws.append([r.branch, r.month, r.budget_kwh, r.actual_kwh, r.price_eur_mwh,
                   f"=C{i}/1000*E{i}", f"=D{i}/1000*E{i}", f"=G{i}-F{i}",
                   f'=IF(F{i}=0,"",H{i}/F{i})'])
        ws[f"I{i}"].number_format = "0.0%"
    last = len(df) + 1
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for col in "ABCDEFGHI":
        ws.column_dimensions[col].width = 16

    # Sheet Summary: tổng hợp theo chi nhánh bằng SUMIFS
    s = wb.create_sheet("Summary")
    s.append(["Branch", "Budget kWh", "Actual kWh", "Variance kWh",
              "Variance EUR", "Variance %", "Months over budget"])
    rng_a = f"Data!$A$2:$A${last}"
    branches = sorted(df["branch"].unique())
    for i, b in enumerate(branches, start=2):
        s.append([
            b,
            f"=SUMIFS(Data!$C$2:$C${last},{rng_a},A{i})",
            f"=SUMIFS(Data!$D$2:$D${last},{rng_a},A{i})",
            f"=C{i}-B{i}",
            f"=SUMIFS(Data!$H$2:$H${last},{rng_a},A{i})",
            f'=IF(B{i}=0,"",D{i}/B{i})',
            f'=COUNTIFS({rng_a},A{i},Data!$H$2:$H${last},">0")',
        ])
        s[f"F{i}"].number_format = "0.0%"
    for cell in s[1]:
        cell.font = Font(bold=True)
    for col in "ABCDEFG":
        s.column_dimensions[col].width = 18

    # Biểu đồ cột: budget vs actual kWh
    chart = BarChart()
    chart.type = "col"
    chart.title = "Budget vs Actual kWh by branch"
    chart.y_axis.title = "kWh"
    data = Reference(s, min_col=2, max_col=3, min_row=1, max_row=len(branches) + 1)
    cats = Reference(s, min_col=1, min_row=2, max_row=len(branches) + 1)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.width, chart.height = 18, 9
    s.add_chart(chart, "A10")

    wb.save(EXCEL_OUT)


def main():
    log = []
    cons = load_consumption(CONSUMPTION, log)
    prices = load_monthly_prices(RAW_PRICES)

    merged = cons.merge(prices, on="month", how="left")
    no_price = int(merged["price_eur_mwh"].isna().sum())
    log.append(f"Dòng không có giá điện tương ứng: {no_price}")

    merged = (merged.dropna(subset=["price_eur_mwh"])
                    .sort_values(["branch", "month"])
                    .reset_index(drop=True))
    log.append(f"Số dòng đưa vào báo cáo: {len(merged)}")

    LOG_OUT.write_text("\n".join(log), encoding="utf-8")
    write_excel(merged)

    print("\n".join(log))
    print(f"Đã xuất: {EXCEL_OUT}")


if __name__ == "__main__":
    main()
