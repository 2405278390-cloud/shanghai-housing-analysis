# -*- coding: utf-8 -*-
"""
第 2 步：分析 + 出图
=====================
输入 step1 产出的 cleaned.csv，输出：
  - charts/  6 张图（GitHub README 里直接引用）
  - findings.md  分析结果表 + 结论模板

用法：
    python step2_analyze.py cleaned.csv
"""
import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # 无界面环境也能出图
import matplotlib.pyplot as plt
import pandas as pd

# 中文字体：Windows 一般都有微软雅黑/黑体，避免图上出现方框
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False

NAVY = "#1F3864"
ACCENT = "#2F5496"
WARM = "#C0504D"
GRID = "#DDDDDD"

AREA_BINS = [0, 25, 50, 75, 100, 125, 150, 175, 200, 1000]
AREA_LABELS = ["25㎡以下", "25-50㎡", "50-75㎡", "75-100㎡", "100-125㎡",
               "125-150㎡", "150-175㎡", "175-200㎡", "200㎡以上"]

PRICE_BINS = [0, 150, 200, 300, 400, 600, 1000, 99999]
PRICE_LABELS = ["150万以下", "150-200万", "200-300万", "300-400万",
                "400-600万", "600-1000万", "1000万以上"]


def save(fig, path: Path):
    fig.tight_layout()
    fig.savefig(path, dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"[图] {path.name}")


def wan(x, nd=2):
    """元 -> 万元，默认保留 2 位（崇明单价 1.94 万这种，1 位小数会看不出差异）"""
    return round(float(x) / 10000, nd)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clean", help="cleaned.csv 路径")
    ap.add_argument("--outdir", default=".", help="输出目录")
    args = ap.parse_args()

    df = pd.read_csv(args.clean, encoding="utf-8-sig")
    print(f"[读入] {len(df):,} 行")

    districts = []
    if "region" in df.columns:
        districts = [str(d).strip() for d in df["region"].dropna().unique() if str(d).strip()]
    multi = len(districts) > 1
    scope = districts[0] if len(districts) == 1 else None
    title = f"上海{scope}二手房挂牌数据分析" if scope else "上海二手房挂牌数据分析"

    outdir = Path(args.outdir)
    chart_dir = outdir / "charts"
    chart_dir.mkdir(parents=True, exist_ok=True)

    md = []
    md.append(f"# {title}\n")
    md.append(f"- 有效样本：**{len(df):,}** 条挂牌记录")
    if multi:
        md.append(f"- 覆盖 **{len(districts)}** 个区：{'、'.join(districts[:12])}"
                  f"{' 等' if len(districts) > 12 else ''}")
    md.append(f"- 挂牌单价中位数：**{wan(df['unit_price'].median())} 万元/㎡**")
    if "total_price" in df.columns:
        md.append(f"- 挂牌总价中位数：**{wan(df['total_price'].median(), 1)} 万元**")
        md.append(f"- 总价区间：{wan(df['total_price'].min(), 1)} 万 ~ {wan(df['total_price'].max(), 1)} 万")
    md.append("")

    # ---------- 1. 小区维度 ----------
    if "community" in df.columns and df["community"].nunique() >= 5:
        by_c = (
            df.groupby("community")
            .agg(挂牌量=("unit_price", "size"), 均价=("unit_price", "mean"))
            .query("挂牌量 >= 5")            # 样本太少的小区不参与排名
            .sort_values("挂牌量", ascending=False)
            .head(12)
        )
        if len(by_c) >= 3:
            by_c["均价万元"] = by_c["均价"].map(wan)
            by_c = by_c.sort_values("均价万元")

            fig, ax = plt.subplots(figsize=(8, 5))
            ax.barh(by_c.index.astype(str), by_c["均价万元"], color=ACCENT, height=0.65)
            ax.set_xlabel("挂牌均价（万元/㎡）")
            ax.set_title("挂牌量 Top12 小区的均价对比", fontsize=13, color=NAVY)
            ax.grid(axis="x", color=GRID, linewidth=0.8)
            ax.set_axisbelow(True)
            for i, v in enumerate(by_c["均价万元"]):
                ax.text(v, i, f" {v}", va="center", fontsize=9, color="#333333")
            save(fig, chart_dir / "01_小区均价.png")

            md.append("## 一、小区维度：谁的房源多、谁更贵\n")
            md.append("只统计挂牌量 ≥ 5 套的小区，避免个别房源干扰。\n")
            md.append("| 小区 | 挂牌量 | 均价（万元/㎡） |")
            md.append("|---|---:|---:|")
            for name, row in by_c.sort_values("均价万元", ascending=False).iterrows():
                md.append(f"| {name} | {int(row['挂牌量'])} | {row['均价万元']:.2f} |")
            md.append("")

    # ---------- 2. 单价分布 ----------
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.hist(df["unit_price"] / 10000, bins=50, color=ACCENT, alpha=0.85)
    med = df["unit_price"].median() / 10000
    ax.axvline(med, color=WARM, linestyle="--", linewidth=1.6, label=f"中位数 {med:.1f} 万")
    ax.set_xlabel("挂牌单价（万元/㎡）")
    ax.set_ylabel("房源数")
    ax.set_title("挂牌单价分布", fontsize=13, color=NAVY)
    ax.legend(frameon=False)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    save(fig, chart_dir / "02_单价分布.png")

    md.append("## 二、单价分布\n")
    med_wan = wan(df["unit_price"].median())
    mean_wan = wan(df["unit_price"].mean())
    md.append(f"单价中位数 {med_wan} 万元/㎡，均值 {mean_wan} 万元/㎡。")
    if mean_wan - med_wan > 0.02:
        md.append("均值明显高于中位数 → 分布右偏，少数高价房源拉高了平均值，"
                  "所以后面统一用**中位数**描述典型房源。\n")
    elif med_wan - mean_wan > 0.02:
        md.append("均值低于中位数 → 分布左偏，少数低价房源拉低了平均值，"
                  "所以后面统一用**中位数**描述典型房源。\n")
    else:
        md.append("均值与中位数基本重合 → 分布接近对称，两者都可以用来描述典型房源。\n")

    # ---------- 3. 面积与单价 ----------
    if "area" in df.columns:
        sample = df.sample(min(6000, len(df)), random_state=42)
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.scatter(sample["area"], sample["unit_price"] / 10000,
                   s=8, alpha=0.25, color=ACCENT, edgecolors="none")
        cut = pd.cut(df["area"], bins=AREA_BINS, labels=AREA_LABELS)
        # 最后一个区间到 1000㎡，用 lo+50 代表"200㎡以上"的重心，避免被拉偏
        centers = []
        for lo, hi in zip(AREA_BINS[:-1], AREA_BINS[1:]):
            centers.append(lo + (hi - lo) / 2 if hi < 1000 else lo + 50)
        line = df.groupby(cut, observed=True)["unit_price"].mean() / 10000
        ax.plot(centers, line.values, color=WARM, marker="o", linewidth=2, label="分箱均价")
        ax.set_xlabel("建筑面积（㎡）")
        ax.set_ylabel("挂牌单价（万元/㎡）")
        ax.set_title("面积与单价", fontsize=13, color=NAVY)
        ax.set_xlim(0, 320)
        ax.legend(frameon=False)
        ax.grid(color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        save(fig, chart_dir / "03_面积与单价.png")

        area_stat = df.groupby(cut, observed=True).agg(
            房源数=("unit_price", "size"),
            均价万元=("unit_price", lambda s: wan(s.mean())),
        )
        md.append("## 三、面积与单价\n")
        md.append("| 面积区间 | 房源数 | 均价（万元/㎡） |")
        md.append("|---|---:|---:|")
        for idx, row in area_stat.iterrows():
            md.append(f"| {idx} | {int(row['房源数'])} | {row['均价万元']:.2f} |")
        md.append("")

    # ---------- 4. 户型（几室） ----------
    if "rooms" in df.columns:
        d = df[df["rooms"].between(1, 6)].copy()
        d["户型"] = d["rooms"].map(lambda r: f"{int(r)} 室" if r < 5 else "5 室及以上")
        agg_kwargs = {"房源数": ("unit_price", "size"),
                      "均价万元": ("unit_price", lambda s: wan(s.mean()))}
        if "total_price" in d.columns:
            agg_kwargs["总价中位数"] = ("total_price", lambda s: wan(s.median(), 1))
        by_room = d.groupby("户型").agg(**agg_kwargs)
        by_room = by_room[by_room["房源数"] >= 10]
        if len(by_room) >= 2:
            fig, ax = plt.subplots(figsize=(7.5, 4.5))
            ax.bar(by_room.index.astype(str), by_room["均价万元"], color=ACCENT, width=0.6)
            ax.set_ylabel("挂牌均价（万元/㎡）")
            ax.set_title("户型与挂牌均价", fontsize=13, color=NAVY)
            for i, v in enumerate(by_room["均价万元"]):
                ax.text(i, v, f"{v}", ha="center", va="bottom", fontsize=9, color="#333333")
            ax.grid(axis="y", color=GRID, linewidth=0.8)
            ax.set_axisbelow(True)
            save(fig, chart_dir / "04_户型与均价.png")

            has_total = "总价中位数" in by_room.columns
            md.append("## 四、户型与均价\n")
            if has_total:
                md.append("| 户型 | 房源数 | 均价（万元/㎡） | 总价中位数（万） |")
                md.append("|---|---:|---:|---:|")
                for idx, row in by_room.iterrows():
                    md.append(f"| {idx} | {int(row['房源数'])} | {row['均价万元']:.2f} | {row['总价中位数']} |")
            else:
                md.append("| 户型 | 房源数 | 均价（万元/㎡） |")
                md.append("|---|---:|---:|")
                for idx, row in by_room.iterrows():
                    md.append(f"| {idx} | {int(row['房源数'])} | {row['均价万元']:.2f} |")
            md.append("")

    # ---------- 5. 楼层 / 装修 / 朝向 溢价 ----------
    overall = df["unit_price"].mean()
    premiums = {}
    for col, label in (("floor_pos", "楼层位置"), ("decoration", "装修"), ("direction", "朝向")):
        if col not in df.columns:
            continue
        grp = df.groupby(col)["unit_price"].agg(["mean", "size"])
        grp = grp[grp["size"] >= 15]
        if len(grp) < 2:
            continue
        premiums[label] = ((grp["mean"] - overall) / overall * 100).sort_values().round(1)

    if premiums:
        fig, axes = plt.subplots(1, len(premiums), figsize=(4.4 * len(premiums), 4.2))
        if len(premiums) == 1:
            axes = [axes]
        for ax, (label, prem) in zip(axes, premiums.items()):
            colors = [WARM if v > 0 else ACCENT for v in prem.values]
            ax.bar(prem.index.astype(str), prem.values, color=colors, width=0.6)
            ax.axhline(0, color="#666666", linewidth=0.9)
            ax.set_title(f"{label}相对均价的溢价率", fontsize=11, color=NAVY)
            ax.set_ylabel("溢价率（%）")
            ax.tick_params(axis="x", rotation=20)
            ax.grid(axis="y", color=GRID, linewidth=0.8)
            ax.set_axisbelow(True)
        save(fig, chart_dir / "05_溢价率.png")

        md.append("## 五、楼层 / 装修 / 朝向的溢价率\n")
        md.append("以全部房源的均价为基准，正值代表高于平均。\n")
        for label, prem in premiums.items():
            md.append(f"**{label}**\n")
            md.append("| 类别 | 溢价率 |")
            md.append("|---|---:|")
            for k, v in prem.items():
                md.append(f"| {k} | {v:+.1f}% |")
            md.append("")

    # ---------- 6. 预算与面积 ----------
    if "total_price" in df.columns and "area" in df.columns:
        d = df[df["total_price"].between(50e4, 2000e4)].copy()
        d["总价分段"] = pd.cut(d["total_price"] / 10000, bins=PRICE_BINS, labels=PRICE_LABELS)
        by_p = d.groupby("总价分段", observed=True).agg(
            房源数=("area", "size"), 面积中位数=("area", "median")
        )
        by_p = by_p[by_p["房源数"] >= 5]
        if len(by_p) >= 3:
            fig, ax = plt.subplots(figsize=(8, 4.5))
            ax.bar(by_p.index.astype(str), by_p["面积中位数"], color=ACCENT, width=0.6)
            ax.set_xlabel("挂牌总价区间")
            ax.set_ylabel("可买到的面积中位数（㎡）")
            ax.set_title("不同预算能买到多大面积", fontsize=13, color=NAVY)
            ax.tick_params(axis="x", rotation=15)
            for i, v in enumerate(by_p["面积中位数"]):
                ax.text(i, v, f"{v:.0f}", ha="center", va="bottom", fontsize=9, color="#333333")
            ax.grid(axis="y", color=GRID, linewidth=0.8)
            ax.set_axisbelow(True)
            save(fig, chart_dir / "06_预算与面积.png")

            md.append("## 六、预算与可买面积\n")
            md.append("| 总价区间 | 房源数 | 面积中位数（㎡） |")
            md.append("|---|---:|---:|")
            for idx, row in by_p.iterrows():
                md.append(f"| {idx} | {int(row['房源数'])} | {row['面积中位数']:.1f} |")
            md.append("")

    # ---------- 附：区域维度（数据覆盖多个区时才做） ----------
    if multi:
        by_region = (
            df.groupby("region")
            .agg(挂牌量=("unit_price", "size"), 均价=("unit_price", "mean"))
            .query("挂牌量 >= 30")
            .sort_values("均价")
        )
        if len(by_region) >= 2:
            by_region["均价万元"] = by_region["均价"].map(wan)
            fig, ax = plt.subplots(figsize=(8, max(3.2, 0.42 * len(by_region))))
            ax.barh(by_region.index.astype(str), by_region["均价万元"], color=ACCENT, height=0.65)
            ax.set_xlabel("挂牌均价（万元/㎡）")
            ax.set_title("各行政区挂牌均价（样本量 ≥ 30）", fontsize=13, color=NAVY)
            ax.grid(axis="x", color=GRID, linewidth=0.8)
            ax.set_axisbelow(True)
            for i, v in enumerate(by_region["均价万元"]):
                ax.text(v, i, f" {v:.2f}", va="center", fontsize=9, color="#333333")
            save(fig, chart_dir / "07_各区均价.png")

            md.append("## 附：区域维度对比\n")
            md.append("| 区 | 挂牌量 | 均价（万元/㎡） |")
            md.append("|---|---:|---:|")
            for name, row in by_region.sort_values("均价万元", ascending=False).iterrows():
                md.append(f"| {name} | {int(row['挂牌量'])} | {row['均价万元']:.2f} |")
            md.append("")

    # ---------- 结论区（模板，你必须自己写） ----------
    md.append("## 七、结论与建议\n")
    md.append("> 下面三条必须是你从上面的表里读出来的，**不要照抄**，面试官会追问依据。\n")
    md.append("1. **【结论一：小区/区域】** 例如「XX 小区挂牌均价 __ 万元/㎡，比全区中位数高 __%，"
              "但挂牌量只占 __%，属于高价低供给」。")
    md.append("2. **【结论二：面积或户型】** 例如「50㎡ 以下小户型单价高出全区 __%，说明总价约束下"
              "刚需竞争集中在中小户型」。")
    md.append("3. **【结论三：可执行建议】** 例如「预算 __ 万，在该区可买到 __ ㎡ 的 __ 室房源，"
              "性价比高于同预算的其他户型」。")
    md.append("")
    md.append("## 八、口径与局限\n")
    md.append("- 数据为**挂牌价**而非成交价，通常略高于实际成交。")
    md.append("- 样本为单一时点快照，不含时间维度，**无法判断涨跌趋势**。")
    if scope:
        md.append(f"- 数据仅覆盖**{scope}**，结论不能外推到其他区。")
    else:
        md.append("- 各区样本量差异较大，样本少的区均价参考价值有限。")
    md.append("- 缺少房龄字段，未控制学区、地铁距离等因素，溢价率是相关关系而非因果。")

    (outdir / "findings.md").write_text("\n".join(md), encoding="utf-8")
    print(f"[输出] findings.md（{len(md)} 行）")
    print("完成。下一步：打开 findings.md，把第七节的结论换成你自己的话。")


if __name__ == "__main__":
    sys.exit(main())

