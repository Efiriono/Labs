
import pandas as pd
import matplotlib.pyplot as plt

from scipy.stats import chi2_contingency, ttest_ind

df = pd.read_csv("albion_data.csv")

group_a = df[df["group"] == "A"]
group_b = df[df["group"] == "B"]

def compare_proportions(column, name):
    table = pd.crosstab(df["group"], df[column])

    chi2, p_value, _, _ = chi2_contingency(table)

    rate_a = group_a[column].mean() * 100
    rate_b = group_b[column].mean() * 100

    print(f"\n{name}")
    print(f"Группа A: {rate_a:.2f}%")
    print(f"Группа B: {rate_b:.2f}%")
    print(f"Разница: {rate_b - rate_a:+.2f} п.п.")
    print(f"P-value: {p_value:.5f}")

    if p_value < 0.05:
        print("Различие статистически значимо.")
    else:
        print("Статистически значимое различие не обнаружено.")


compare_proportions(
    "returned",
    "Успешное возвращение с ресурсами"
)

compare_proportions(
    "pvp_death",
    "Гибель от других игроков"
)

compare_proportions(
    "trip_completed",
    "Завершение похода"
)

compare_proportions(
    "retained_d1",
    "Удержание игроков D1"
)


def compare_averages(column, name):
    a = group_a[column]
    b = group_b[column]

    _, p_value = ttest_ind(a, b, equal_var=False)

    print(f"\n{name}")
    print(f"Группа A: {a.mean():.2f}")
    print(f"Группа B: {b.mean():.2f}")
    print(f"P-value: {p_value:.5f}")

    if p_value < 0.05:
        print("Различие статистически значимо.")
    else:
        print("Статистически значимое различие не обнаружено.")


compare_averages(
    "silver_value",
    "Средняя стоимость собранных ресурсов"
)

compare_averages(
    "resources",
    "Среднее количество собранных ресурсов"
)

compare_averages(
    "minutes",
    "Средняя продолжительность похода"
)


metrics = {
    "Успешное возвращение": "returned",
    "PvP-смерти": "pvp_death",
    "Retention D1": "retained_d1"
}

labels = list(metrics.keys())

values_a = [
    group_a[column].mean() * 100
    for column in metrics.values()
]

values_b = [
    group_b[column].mean() * 100
    for column in metrics.values()
]

result = pd.DataFrame({
    "Группа A": values_a,
    "Группа B": values_b
}, index=labels)

result.plot(
    kind="bar",
    figsize=(10, 6),
    title="Сравнение результатов A/B-тестирования Albion Online"
)

plt.ylabel("Доля игроков, %")
plt.xlabel("Игровые показатели")
plt.xticks(rotation=0)
plt.legend(title="Группа")
plt.tight_layout()

plt.savefig("albion_ab_results.png")
plt.show()
