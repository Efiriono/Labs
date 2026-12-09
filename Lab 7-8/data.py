
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
n = 500
groups = np.array(["A"] * n + ["B"] * n)

trip_completed = np.concatenate([
    rng.binomial(1, 0.68, n),
    rng.binomial(1, 0.78, n)
])

pvp_death = np.concatenate([
    rng.binomial(1, 0.18, n),
    rng.binomial(1, 0.10, n)
])

returned = np.concatenate([
    rng.binomial(1, 0.70, n),
    rng.binomial(1, 0.80, n)
])

silver_value = np.concatenate([
    rng.normal(12500, 4500, n),
    rng.normal(11800, 4200, n)
]).clip(0).round().astype(int)

resources = np.concatenate([
    rng.normal(42, 12, n),
    rng.normal(40, 11, n)
]).clip(0).round().astype(int)

minutes = np.concatenate([
    rng.normal(35, 10, n),
    rng.normal(34, 9, n)
]).clip(5).round().astype(int)

retained_d1 = np.concatenate([
    rng.binomial(1, 0.32, n),
    rng.binomial(1, 0.36, n)
])

df = pd.DataFrame({
    "player_id": range(1, 2 * n + 1),
    "group": groups,
    "trip_completed": trip_completed,
    "pvp_death": pvp_death,
    "returned": returned,
    "silver_value": silver_value,
    "resources": resources,
    "minutes": minutes,
    "retained_d1": retained_d1
})

df.to_csv("albion_data.csv", index=False)

print("Набор данных успешно создан!")
print(df.head(10))
print("\nКоличество игроков:")
print(df["group"].value_counts())
