from pathlib import Path
import numpy as np
import pandas as pd

OUT_DIR = Path("data/synthetic")
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Cố định seed để mỗi lần chạy đều ra cùng một bộ dữ liệu
rng = np.random.default_rng(42)

# Mức tiêu thụ cơ sở của từng chi nhánh (kWh/tháng)
branches = {
    "Erlangen": 55_000,
    "Nürnberg": 48_000,
    "Fürth": 32_000,
    "Bamberg": 27_000,
    "Würzburg": 40_000,
}

# Hệ số mùa: mùa đông tiêu thụ nhiều hơn, mùa hè ít hơn
season = {1: 1.15, 2: 1.10, 3: 1.00, 4: 0.95, 5: 0.90, 6: 0.88,
          7: 0.88, 8: 0.90, 9: 0.95, 10: 1.00, 11: 1.08, 12: 1.15}

# Xu hướng vượt ngân sách của từng chi nhánh (dương = thường vượt)
drift = {"Erlangen": 0.00, "Nürnberg": 0.06, "Fürth": -0.02,
         "Bamberg": 0.10, "Würzburg": 0.03}

months = pd.date_range("2025-01-01", periods=12, freq="MS")

rows = []
for branch, base in branches.items():
    for m in months:
        budget = base * season[m.month]
        actual = budget * (1 + drift[branch]) * rng.normal(1, 0.05)
        rows.append({
            "branch": branch,
            "month": m.strftime("%Y-%m"),
            "budget_kwh": round(budget),
            "actual_kwh": round(actual),
        })

df = pd.DataFrame(rows)

# Cố tình thêm lỗi để kiểm tra chất lượng dữ liệu (ghi rõ trong README)
df = pd.concat([df, df.iloc[[3]]], ignore_index=True)  # 1 dòng trùng lặp
df.loc[10, "actual_kwh"] = -500                        # 1 giá trị âm
df = df.drop(index=[25]).reset_index(drop=True)        # 1 tháng bị thiếu

df.to_csv(OUT_DIR / "branch_consumption.csv", index=False)
print(f"Đã tạo {len(df)} dòng tại {OUT_DIR / 'branch_consumption.csv'}")
