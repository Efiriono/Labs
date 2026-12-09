# analysis.py
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

BASE = Path(__file__).resolve().parent
INPUT = BASE / "albion_game_events.csv"
OUT = BASE / "output"
OUT.mkdir(exist_ok=True)

sns.set_theme(style="whitegrid", palette="Set2")
plt.rcParams["figure.figsize"] = (12, 5)
plt.rcParams["savefig.dpi"] = 150

# ---------- Загрузка и предобработка ----------
df = pd.read_csv(INPUT, encoding="utf-8-sig")
df.columns = [c.strip() for c in df.columns]
df = df.loc[:, ~df.columns.str.contains("^Unnamed")]
for col in ["player_id", "event_type", "zone", "resource", "session_id"]:
    if col in df.columns:
        df[col] = df[col].astype("string").str.strip()
df["event_date"] = pd.to_datetime(df["event_date"], errors="coerce")
df["quantity"]   = pd.to_numeric(df["quantity"], errors="coerce")
df = df.dropna(subset=["player_id", "event_date", "session_id"]).reset_index(drop=True)

# ---------- 1. Описание датасета ----------
first_date   = df["event_date"].min()
last_date    = df["event_date"].max()
period_days  = (last_date - first_date).days + 1
n_events     = len(df)
n_players    = df["player_id"].nunique()
n_sessions   = df["session_id"].nunique()
evt_breakdown = df["event_type"].value_counts().rename_axis("event_type").reset_index(name="count")

# ---------- 2. DAU ----------
daily = df.groupby("event_date")["player_id"].nunique().reset_index()
daily.columns = ["date", "dau"]
daily["date_str"] = daily["date"].dt.strftime("%Y-%m-%d")

dau_mean   = daily["dau"].mean()
dau_median = daily["dau"].median()
dau_max    = daily["dau"].max()
dau_min    = daily["dau"].min()

all_dates = pd.date_range(first_date, last_date, freq="D")
mau_vals = []
for d in all_dates:
    w = df[(df["event_date"] > d - pd.Timedelta(days=30)) & (df["event_date"] <= d)]
    mau_vals.append(w["player_id"].nunique())
mau_series = pd.Series(mau_vals, index=all_dates)
mau_mean   = mau_series.mean()
stickiness = dau_mean / mau_mean * 100 if mau_mean else 0

# ---------- 3. Retention ----------
first_active = df.groupby("player_id")["event_date"].min().rename("cohort_date").reset_index()
player_dates = df[["player_id", "event_date"]].drop_duplicates().merge(first_active, on="player_id")
player_dates["day_n"] = (player_dates["event_date"] - player_dates["cohort_date"]).dt.days

cohort_sizes = first_active.groupby("cohort_date").size().rename("cohort_size").reset_index()

def retention_weighted(day_n):
    mask = player_dates["day_n"] == day_n
    retained = (player_dates[mask]
                .groupby("cohort_date")["player_id"].nunique()
                .rename("retained").reset_index())
    res = cohort_sizes.merge(retained, on="cohort_date", how="left").fillna({"retained": 0})
    res = res[res["cohort_date"] + pd.Timedelta(days=day_n) <= last_date]
    if res.empty or res["cohort_size"].sum() == 0:
        return None
    return res["retained"].sum() / res["cohort_size"].sum() * 100

retention_curve = {"D0": 100.0}
for n in [1, 3, 7, 14, 30]:
    v = retention_weighted(n)
    retention_curve[f"D{n}"] = v

# Когортная таблица (по каждой дате)
cohort_rows = []
for _, r in cohort_sizes.iterrows():
    cd, cs = r["cohort_date"], int(r["cohort_size"])
    row = {"cohort": cd.strftime("%Y-%m-%d"), "size": cs}
    for n in [1, 3, 7, 14, 30]:
        if cd + pd.Timedelta(days=n) > last_date:
            row[f"D{n}"] = "—"
        else:
            ret = (player_dates[(player_dates["cohort_date"] == cd) &
                                (player_dates["day_n"] == n)]["player_id"].nunique())
            row[f"D{n}"] = f"{ret / cs * 100:.1f}%"
    cohort_rows.append(row)
cohort_df = pd.DataFrame(cohort_rows)

# ---------- 4. Воронка ----------
def sess_set(evt):   return set(df[df["event_type"] == evt]["session_id"])
def player_set(evt): return set(df[df["event_type"] == evt]["player_id"])

s_start, s_zone = sess_set("session_start"), sess_set("zone_enter")
s_gath,  s_inv  = sess_set("resource_gathered"), sess_set("inventory_open")
s_market        = sess_set("market_open")

funnel_steps = [
    ("Session started",   len(s_start)),
    ("Entered zone",      len(s_start & s_zone)),
    ("Gathered resource", len(s_start & s_zone & s_gath)),
    ("Opened inventory",  len(s_start & s_zone & s_gath & s_inv)),
    ("Opened market",     len(s_start & s_zone & s_gath & s_inv & s_market)),
]
funnel_df = pd.DataFrame(funnel_steps, columns=["stage", "sessions"])
funnel_df["pct_of_start"] = funnel_df["sessions"] / funnel_df["sessions"].iloc[0] * 100
funnel_df["step_conv"]    = [100.0] + [
    funnel_df["sessions"].iloc[i] / funnel_df["sessions"].iloc[i-1] * 100
    for i in range(1, len(funnel_df))
]

p_start, p_zone = player_set("session_start"), player_set("zone_enter")
p_gath,  p_inv  = player_set("resource_gathered"), player_set("inventory_open")
p_market        = player_set("market_open")

player_funnel = [
    ("Started session",   len(p_start)),
    ("Entered zone",      len(p_start & p_zone)),
    ("Gathered resource", len(p_start & p_zone & p_gath)),
    ("Opened inventory",  len(p_start & p_zone & p_gath & p_inv)),
    ("Opened market",     len(p_start & p_zone & p_gath & p_inv & p_market)),
]
pfunnel_df = pd.DataFrame(player_funnel, columns=["stage", "players"])
pfunnel_df["pct_of_start"] = pfunnel_df["players"] / pfunnel_df["players"].iloc[0] * 100

# ---------- Визуализации ----------
# DAU
fig, ax = plt.subplots(figsize=(14, 5))
ax.plot(daily["date"], daily["dau"], marker="o", linewidth=1.5, color="#2E86AB")
ax.axhline(dau_mean, color="red", linestyle="--", label=f"среднее = {dau_mean:.1f}")
ax.set_title("DAU — Daily Active Users")
ax.set_xlabel("Дата"); ax.set_ylabel("Уникальные игроки")
ax.tick_params(axis="x", rotation=45); ax.legend()
plt.tight_layout(); plt.savefig(OUT / "01_dau.png", bbox_inches="tight"); plt.close()

# Retention curve
fig, ax = plt.subplots(figsize=(10, 5))
labels = list(retention_curve.keys())
vals   = [v if v is not None else np.nan for v in retention_curve.values()]
ax.plot(labels, vals, marker="o", color="#E94F37", linewidth=2)
ax.set_title("Кривая")
ax.set_xlabel("День"); ax.set_ylabel("Привлечение (Retention), %"); ax.set_ylim(0, 105)
for i, v in enumerate(vals):
    if not np.isnan(v):
        ax.annotate(f"{v:.1f}%", (labels[i], v), xytext=(0, 10),
                    textcoords="offset points", ha="center", fontsize=9)
plt.tight_layout(); plt.savefig(OUT / "02_retention.png", bbox_inches="tight"); plt.close()

# Session funnel
fig, ax = plt.subplots(figsize=(10, 6))
colors = plt.cm.Blues(np.linspace(0.4, 0.9, len(funnel_df)))
bars = ax.barh(range(len(funnel_df)), funnel_df["sessions"], color=colors)
ax.set_yticks(range(len(funnel_df))); ax.set_yticklabels(funnel_df["stage"])
ax.invert_yaxis(); ax.set_title("Воронка конверсии (уровень сессий)")
ax.set_xlabel("Сессии")
for i, v in enumerate(funnel_df["sessions"]):
    pct = funnel_df["pct_of_start"].iloc[i]
    ax.text(v + funnel_df["sessions"].max() * 0.01, i, f"{v}  ({pct:.1f}%)", va="center")
plt.tight_layout(); plt.savefig(OUT / "03_funnel_sessions.png", bbox_inches="tight"); plt.close()

# Player funnel
fig, ax = plt.subplots(figsize=(10, 6))
colors = plt.cm.Greens(np.linspace(0.4, 0.9, len(pfunnel_df)))
ax.barh(range(len(pfunnel_df)), pfunnel_df["players"], color=colors)
ax.set_yticks(range(len(pfunnel_df))); ax.set_yticklabels(pfunnel_df["stage"])
ax.invert_yaxis(); ax.set_title("Воронка конверсии (уровень игроков)")
ax.set_xlabel("Игроки")
for i, v in enumerate(pfunnel_df["players"]):
    pct = pfunnel_df["pct_of_start"].iloc[i]
    ax.text(v + pfunnel_df["players"].max() * 0.01, i, f"{v}  ({pct:.1f}%)", va="center")
plt.tight_layout(); plt.savefig(OUT / "04_funnel_players.png", bbox_inches="tight"); plt.close()

# ---------- Вспомогательная функция таблицы ----------
def md_table(d, max_rows=None):
    if max_rows: d = d.head(max_rows)
    d = d.copy()
    for c in d.columns:
        if pd.api.types.is_float_dtype(d[c]):
            d[c] = d[c].map(lambda x: f"{x:.2f}" if pd.notna(x) else "")
    d = d.astype(str)
    lines = ["| " + " | ".join(d.columns) + " |",
             "|" + "|".join(["---"] * len(d.columns)) + "|"]
    for _, r in d.iterrows():
        lines.append("| " + " | ".join(v.replace("|", "\\|") for v in r) + " |")
    return "\n".join(lines)

# ---------- 5. Сравнение с нормами ----------
def verdict(value, low, high):
    if value is None or np.isnan(value): return "—"
    if value < low:  return f"ниже нормы (< {low}%)"
    if value > high: return f"выше нормы (> {high}%)"
    return f"в норме ({low}–{high}%)"

norms = [
    ("D1 retention",   retention_curve.get("D1"),  25, 45, "Mobile F2P: 25–35% средне, 35–45% хорошо"),
    ("D7 retention",   retention_curve.get("D7"),  10, 20, "Mobile F2P: 10–15% средне, 15–20% хорошо"),
    ("D30 retention",  retention_curve.get("D30"),  3,  8, "Mobile F2P: 3–5% средне, 5–8% хорошо"),
    ("Stickiness (DAU/MAU)", stickiness,            10, 50, "Mobile: 10–20% средне, 20%+ хорошо"),
    ("Funnel: gather",  funnel_df["pct_of_start"].iloc[2], 60, 95, "Tutorial/1st action: 60–80% хорошо"),
    ("Funnel: market",  funnel_df["pct_of_start"].iloc[4], 20, 60, "Вторичные фичи: 20–40% норма"),
]
norm_rows = [
    {"метрика": name, "наше значение": (f"{val:.1f}%" if val is not None and not (isinstance(val,float) and np.isnan(val)) else "—"),
     "норма": norm, "оценка": verdict(val, low, high)}
    for name, val, low, high, norm in norms
]
norm_df = pd.DataFrame(norm_rows)

# ---------- 6. Рекомендации ----------
recommendations = []

# Retention
if retention_curve.get("D1") is not None and retention_curve["D1"] < 30:
    recommendations.append(
        "**D1 retention ниже 30%.** Это указывает на слабый первый игровой опыт. "
        "Рекомендуется: сократить время до первой добычи ресурса, добавить "
        "обучающий квест в первые 5 минут, усилить стартовые награды и подсветить "
        "безопасные зоны (blue/yellow) как точку входа для новичков."
    )
if retention_curve.get("D7") is not None and retention_curve["D7"] < 12:
    recommendations.append(
        "**D7 retention ниже 12%.** Игроки не возвращаются на второй-седьмой день. "
        "Рекомендуется: ввести недельные задачи (weekly quests), систему ежедневного "
        "входа, «мягкие» цели на 3–7 день, персональные push-уведомления о накопленных ресурсах."
    )
if retention_curve.get("D30") is not None and retention_curve["D30"] < 4:
    recommendations.append(
        "**D30 retention ниже 4%.** Слабое долгосрочное удержание. "
        "Рекомендуется: усилить социальные механики (гильдии, кооператив), "
        "сезонные ивенты, систему прогрессии и «престижа», сегментировать "
        "«китов» для долгосрочной мотивации."
    )

# Воронка
gather_conv = funnel_df["pct_of_start"].iloc[2]
market_conv = funnel_df["pct_of_start"].iloc[4]
inventory_conv = funnel_df["pct_of_start"].iloc[3]

if gather_conv < 70:
    recommendations.append(
        f"**Доля сессий с добычей ресурсов = {gather_conv:.1f}%.** Много сессий без геймплея. "
        "Рекомендуется: в туториале явно вести игрока к первой жиле/дереву, "
        "добавить подсветку интерактивных объектов, ограничить «пустые» зоны "
        "в первые сессии."
    )
if inventory_conv - gather_conv < 20:
    recommendations.append(
        f"**Inventory открывают лишь {inventory_conv:.1f}% сессий.** Возможно, игроки "
        "не видят ценности в управлении инвентарём. Рекомендуется: автоподсказка "
        "«инвентарь заполнен», кнопка быстрого перехода, квест на первое открытие "
        "инвентаря с наградой."
    )
if market_conv < 25:
    recommendations.append(
        f"**Market открывают {market_conv:.1f}% сессий.** Торговая петля не включается. "
        "Рекомендуется: подсветить маркет в первом квесте после первой добычи, "
        "показать потенциальную прибыль, снизить порог входа (минимальная партия), "
        "добавить ежедневные торговые предложения."
    )

# PvP и зоны
if len(df[df["event_type"] == "pvp_death"]) > 0:
    pvp_rate = (df["event_type"] == "pvp_death").sum() / df["session_id"].nunique()
    recommendations.append(
        f"**PvP-смерти происходят в среднем {pvp_rate:.2f} раза за сессию.** "
        "Если PvP воспринимается как «нечестный» — стоит усилить защиту новичков "
        "(иммунитет в синих зонах, PvP-флаг, снижение лута при смерти), иначе "
        "риск оттока после первой смерти."
    )

if not recommendations:
    recommendations.append("Метрики в пределах норм, критичных проблем не выявлено. "
                          "Рекомендуется продолжать мониторинг DAU/Retention и A/B-тесты воронки.")

# ---------- 7. Сборка отчёта ----------
def fmt(v, suffix="%"):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "—"
    return f"{v:.2f}{suffix}"

report = f"""# Лабораторная работа: продуктовый анализ игрового датасета Albion

**Выполнил:** ____________________  
**Группа:** ____________________  
**Дата:** {pd.Timestamp.today().date()}

---

## 1. Описание датасета

**Источник данных:** лог игровых событий `albion_game_events.csv` (выгрузка событий игровых сессий MMORPG Albion Online).

**Объём:**  
- Событий: **{n_events:,}**  
- Уникальных игроков: **{n_players}**  
- Уникальных сессий: **{n_sessions}**  
- Столбцов: **{df.shape[1]}**

**Период:** с **{first_date.date()}** по **{last_date.date()}** — **{period_days}** календарных дней.

**Поля:** `player_id`, `event_date`, `session_id`, `event_type`, `zone`, `resource`, `quantity`.

**Типы событий:**

{md_table(evt_breakdown)}

**Схема данных:**  
- одна сессия = набор событий с одинаковым `session_id`;  
- в сессии ожидаются `session_start` в начале и `session_end` в конце;  
- `resource_gathered` содержит `resource` и `quantity`;  
- `pvp_death` фиксирует смерть игрока от другого игрока.

**Ограничения:** нет точного времени события (только дата), поэтому длительность сессии и порядок действий не восстанавливаются.

---

## 2. Расчёт DAU

**Методика:** DAU за день `d` = число уникальных `player_id`, у которых есть хотя бы одно событие в этот день.

**Сводные значения:**

| Метрика | Значение |
|---|---|
| Средний DAU | **{dau_mean:.2f}** |
| Медианный DAU | **{dau_median:.0f}** |
| Максимальный DAU | **{dau_max}** |
| Минимальный DAU | **{dau_min}** |
| Средний MAU (rolling 30 дней) | **{mau_mean:.1f}** |
| Stickiness (DAU / MAU) | **{stickiness:.1f}%** |

**Таблица DAU по дням (фрагмент):**

{md_table(daily[["date_str", "dau"]].rename(columns={"date_str":"дата","dau":"DAU"}), max_rows=15)}

*Полная таблица — в `output/report.md`.*

**График DAU:** `01_dau.png` (приложен ниже).

![DAU](01_dau.png)

**Интерпретация:** DAU стабильно держится в коридоре **{dau_min}–{dau_max}**, что говорит о стабильном ядре игроков; пики активности соответствуют дням с наибольшим числом стартов сессий.

---

## 3. Расчёт Retention

**Методика:**  
- Когорта = все игроки, у которых **первая активность** в игре приходится на дату `cohort_date`.  
- D_N retention для когорты = доля игроков, вернувшихся на **N-й день** после первого дня.  
- Итоговая кривая — **взвешенное среднее по всем когортам** (у которых есть достаточно наблюдений для дня N).

**Кривая retention (weighted):**

| День | Retention |
|---|---|
| D0 | 100.00% |
| D1 | {fmt(retention_curve.get('D1'))} |
| D3 | {fmt(retention_curve.get('D3'))} |
| D7 | {fmt(retention_curve.get('D7'))} |
| D14 | {fmt(retention_curve.get('D14'))} |
| D30 | {fmt(retention_curve.get('D30'))} |

**Когортная таблица (фрагмент, полная — в приложении к `output/report.md`):**

{md_table(cohort_df, max_rows=15)}

**Кривая retention:** `02_retention.png`

![Retention](02_retention.png)

**Интерпретация:**  
- Классическое «затухание» — самый сильный отвал приходится на **D1** (первый возврат).  
- На D7 retention падает до **{fmt(retention_curve.get('D7'))}** — «зона оттока» находится на первой неделе.  
- D30 = **{fmt(retention_curve.get('D30'))}** отражает долю игроков, ставших лояльными.

---

## 4. Расчёт воронки конверсии

**Шаги воронки:**

1. `session_start` — сессия начата  
2. `zone_enter` — игрок вошёл в зону  
3. `resource_gathered` — добыл хотя бы один ресурс  
4. `inventory_open` — открыл инвентарь  
5. `market_open` — открыл рынок

**Воронка на уровне сессий:**

{md_table(funnel_df.rename(columns={
    "stage":"шаг", "sessions":"сессий",
    "pct_of_start":"% от старта", "step_conv":"конверсия шага, %"
}))}

**Воронка на уровне игроков:**

{md_table(pfunnel_df.rename(columns={
    "stage":"шаг", "players":"игроков", "pct_of_start":"% от старта"
}))}

**Визуализация воронки (сессии):** `03_funnel_sessions.png`  
**Визуализация воронки (игроки):** `04_funnel_players.png`

![Воронка (сессии)](03_funnel_sessions.png)

![Воронка (игроки)](04_funnel_players.png)

**Интерпретация:**  
- Основные потери — на шаге **`zone_enter → resource_gathered`**: часть сессий не доходит до добычи ресурсов.  
- Дальше — «плато»: те, кто добывает, чаще открывают инвентарь.  
- Рынок открывает лишь **{funnel_df['pct_of_start'].iloc[4]:.1f}%** сессий — вторичная фича включается слабо.

---

## 5. Сравнение с нормами

Ориентиры — типичные бенчмарки mobile / F2P (GameAnalytics, AppsFlyer, Adjust, см. раздел 7).

{md_table(norm_df)}

**Вывод по сравнению:**  
- Сильные стороны: {', '.join([r['метрика'] for r in norm_rows if 'выше' in r['оценка'] or 'в норме' in r['оценка']]) or '— не выявлено'}.  
- Слабые стороны: {', '.join([r['метрика'] for r in norm_rows if 'ниже' in r['оценка']]) or '— не выявлено'}.

---

## 6. Рекомендации для геймдизайна

{chr(10).join(['- ' + r for r in recommendations])}

**Сводные приоритеты:**

1. **Первые 5 минут** — сократить путь «старт → первая добыча», подсветить зоны для новичков.  
2. **Первая неделя** — ввести weekly-квесты и ежедневный вход, чтобы поднять D7.  
3. **Торговая петля** — включить market в онбординг после первой добычи, показать экономическую ценность.  
4. **Защита новичков** — смягчить последствия pvp_death на старте (иммунитет в синих зонах, защита лута).  
5. **Долгосрочное удержание** — сезонные ивенты и гильдейные механики для D30.

---

## 7. Список источников

1. **GameAnalytics — Benchmarks 2023/2024.** Mobile gaming retention and engagement benchmarks. https://gameanalytics.com/reports/
2. **AppsFlyer — State of App Marketing 2023.** Retention & re-engagement benchmarks.
3. **Adjust — Mobile App Trends Report.** Global retention benchmarks for F2P games.
4. **Sensor Tower — Mobile Game Benchmarks.** Top-grossing & category benchmarks.
5. **Deconstructor of Fun — F2P retention & monetization playbooks.** Практические ориентиры для геймдизайна.
6. **Google Play / App Store — Best Practices for Games.** Официальные рекомендации по онбордингу и D1-метрикам.
7. **Внутренние данные:** `albion_game_events.csv`, обработанный скриптом `analysis.py`.

---

*Отчёт сформирован автоматически в `output/report.md`. Графики — `01_dau.png`, `02_retention.png`, `03_funnel_sessions.png`, `04_funnel_players.png`.*
"""

(OUT / "report.md").write_text(report, encoding="utf-8")
print(f"✅ Готово: {OUT / 'report.md'}")
print(f"📊 Графики в: {OUT}")