# -*- coding: utf-8 -*-
"""
第 1 步：读入 + 清洗
=====================
目标：把原始二手房 CSV 变成一张干净、可直接分析的表（cleaned.csv），
并打印一份"清洗日志"——这份日志就是你简历里写"清洗了多少行、剔除了多少异常"的依据。

用法：
    python step1_clean.py 原始文件.csv
    python step1_clean.py 原始文件.csv --out cleaned.csv
"""
import argparse
import re
import sys
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------------
# 字段映射：不同来源的 CSV 列名不一样，这里把"可能的列名"都列出来。
# 跑起来如果提示某个字段没找到，把真实列名加到对应的列表里即可。
# ---------------------------------------------------------------------------
COLUMN_CANDIDATES = {
    # 链家爬虫导出的英文列名（本数据集）
    "community": ["name", "小区", "小区名称", "楼盘", "标题"],
    "layout":    ["model", "户型", "房型", "格局"],
    "area":      ["area", "建筑面积", "面积", "建面", "建筑面积(㎡)"],
    "direction": ["direction", "朝向", "房屋朝向"],
    "decoration": ["fitment", "装修", "装修情况", "装修程度"],
    "floor":     ["floor", "楼层", "所在楼层", "楼层信息"],
    "region":    ["address", "所在区域", "区域", "区", "行政区", "城区"],
    "block":     ["板块", "商圈", "片区", "所在板块"],
    "price":     ["total_list", "总价", "总价(万)", "总价（万）", "价格"],
    "unit_price": ["price_list", "单价", "单价(元/㎡)", "单价（元/平米）", "均价"],
    "year":      ["建筑年份", "建成年代", "建筑年代", "房龄", "建成时间"],
}

TODAY_YEAR = 2026  # 算房龄的基准年，跑的时候按实际改


def read_csv_any(path: Path) -> pd.DataFrame:
    """编码不确定时逐个尝试，避免一上来就 UnicodeDecodeError。"""
    for enc in ("utf-8", "utf-8-sig", "gbk", "gb18030"):
        try:
            df = pd.read_csv(path, encoding=enc)
            print(f"[读入] 编码 {enc} 成功")
            return df
        except UnicodeDecodeError:
            continue
    raise SystemExit("几种常见编码都读不了，请在 Excel 里另存为 UTF-8 CSV 再试")


def find_col(df: pd.DataFrame, key: str):
    """在真实列名里找到对应字段，找不到返回 None。"""
    for cand in COLUMN_CANDIDATES[key]:
        if cand in df.columns:
            return cand
    # 再做一次模糊匹配，容忍"建筑面积(㎡)"这种带单位的列名
    for col in df.columns:
        for cand in COLUMN_CANDIDATES[key]:
            if cand in str(col):
                return col
    return None


def to_number(series: pd.Series) -> pd.Series:
    """从"89.5㎡""520万""58100元/平米"这类字符串里抽出数字。"""
    return pd.to_numeric(
        series.astype(str).str.replace(r"[^\d.\-]", "", regex=True),
        errors="coerce",
    )


def norm_direction(text):
    """链家把朝向写成「北 南」「东南」「南」，统一归到几个大类，避免一格一个值。"""
    if not isinstance(text, str):
        return None
    t = re.sub(r"\s+", "", text)
    if not t or t.lower() == "nan":
        return None
    if "南" in t and "北" in t:
        return "南北"
    for d in ("东南", "西南", "东北", "西北", "东", "西", "南", "北"):
        if d in t:
            return d
    return t


def parse_floor(text: str):
    """'中楼层(共18层)' -> ('中', 18)；'低楼层' -> ('低', None)"""
    if not isinstance(text, str):
        return None, None
    pos = None
    for p in ("低", "中", "高", "顶层", "底层"):
        if p in text:
            pos = p
            break
    m = re.search(r"共\s*(\d+)\s*层", text)
    total = int(m.group(1)) if m else None
    return pos, total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("raw", help="原始 CSV 路径")
    ap.add_argument("--out", default="cleaned.csv", help="清洗后输出路径")
    args = ap.parse_args()

    raw_path = Path(args.raw)
    if not raw_path.exists():
        raise SystemExit(f"找不到文件：{raw_path}")

    df = read_csv_any(raw_path)
    print(f"[原始] 行数 {len(df):,}，列数 {df.shape[1]}")
    print(f"[原始] 列名：{list(df.columns)}")

    # ---- 1. 字段定位 ----
    cols = {k: find_col(df, k) for k in COLUMN_CANDIDATES}
    missing = [k for k, v in cols.items() if v is None]
    print("[映射] " + ", ".join(f"{k}->{v}" for k, v in cols.items() if v))
    if missing:
        print(f"[警告] 这些字段没找到，相关分析会跳过：{missing}")
        print("      把真实列名补进 COLUMN_CANDIDATES 再跑一次。")
    if cols["area"] is None or (cols["unit_price"] is None and cols["price"] is None):
        raise SystemExit("面积和价格至少要能定位到一个，否则无法分析。")

    out = pd.DataFrame(index=df.index)

    # ---- 2. 逐字段规整 ----
    for key in ("region", "block", "community", "decoration"):
        if cols[key]:
            out[key] = df[cols[key]].astype(str).str.strip().replace({"nan": None})

    if cols["direction"]:
        out["direction"] = df[cols["direction"]].map(norm_direction)

    if cols["layout"]:
        layout = df[cols["layout"]].astype(str)
        out["rooms"] = pd.to_numeric(
            layout.str.extract(r"(\d+)\s*室")[0], errors="coerce"
        )
        out["halls"] = pd.to_numeric(
            layout.str.extract(r"(\d+)\s*厅")[0], errors="coerce"
        )

    if cols["area"]:
        out["area"] = to_number(df[cols["area"]])

    if cols["price"]:
        out["total_price"] = to_number(df[cols["price"]])
        # 总价单位是"万"时换算成元，方便和单价对齐
        if out["total_price"].median(skipna=True) < 10000:
            out["total_price"] = out["total_price"] * 10000

    if cols["unit_price"]:
        out["unit_price"] = to_number(df[cols["unit_price"]])
    else:
        out["unit_price"] = out["total_price"] / out["area"]

    if cols["floor"]:
        parsed = df[cols["floor"]].map(parse_floor)
        out["floor_pos"] = [p[0] for p in parsed]
        out["floor_total"] = [p[1] for p in parsed]
        # 一楼/顶楼属于特殊房源，单列出来
        out["is_edge_floor"] = out["floor_pos"].isin(["顶层", "底层"])

    if cols["year"]:
        year_num = to_number(df[cols["year"]])
        # 有些数据给的直接是房龄而不是年份
        if year_num.median(skipna=True) < 100:
            out["build_year"] = TODAY_YEAR - year_num
        else:
            out["build_year"] = year_num
        out["house_age"] = TODAY_YEAR - out["build_year"]

    # ---- 3. 清洗规则（每一条都要能对面试官解释） ----
    n0 = len(out)
    log = []

    out = out.drop_duplicates()
    log.append(("去掉完全重复的行", n0 - len(out)))

    n1 = len(out)
    out = out.dropna(subset=["area", "unit_price"])
    log.append(("去掉面积或单价缺失的行", n1 - len(out)))

    n2 = len(out)
    # 面积 10~1000㎡：低于 10 多为车位/储藏室，高于 1000 多为整栋/商办
    out = out[(out["area"] >= 10) & (out["area"] <= 1000)]
    log.append(("剔除面积异常（<10 或 >1000 ㎡）", n2 - len(out)))

    n3 = len(out)
    # 单价 5000~300000 元/㎡：超出范围的多为数据录入错误
    out = out[(out["unit_price"] >= 5000) & (out["unit_price"] <= 300000)]
    log.append(("剔除单价异常（<5000 或 >30万/㎡）", n3 - len(out)))

    n4 = len(out)
    if "total_price" in out.columns:
        out = out[out["total_price"].between(30e4, 3e8)]
        log.append(("剔除总价异常（<30万 或 >3亿）", n4 - len(out)))

    print("\n===== 清洗日志 =====")
    for reason, cnt in log:
        print(f"  {reason} → 剔除 {cnt:,} 行")
    print(f"  最终保留 → {len(out):,} 行")
    print(f"  清洗比例：{(1 - len(out) / n0) * 100:.1f}%")

    # ---- 4. 落盘 ----
    out_path = Path(args.out)
    out.to_csv(out_path, index=False, encoding="utf-8-sig")
    print(f"\n[输出] {out_path.resolve()}")

    print("\n===== 概览（前 5 行） =====")
    print(out.head().to_string())
    print("\n===== 描述统计 =====")
    print(out[["area", "unit_price"]].describe().round(1).to_string())

    if "region" in out.columns:
        print("\n===== 各区挂牌量 =====")
        print(out["region"].value_counts().head(12).to_string())


if __name__ == "__main__":
    sys.exit(main())
