SEED = 42
PLAYERS_COUNT = 1000
DAYS_COUNT = 60
START_DATE = date(2026, 1, 1)
rng = np.random.default_rng(SEED)

def add_event(rows, player_id, day, session_id, event_type,
              zone=None, resource=None, quantity=None):
    rows.append({
        "player_id": player_id,
        "event_date": day.isoformat(),
        "session_id": session_id,
        "event_type": event_type,
        "zone": zone,
        "resource": resource,
        "quantity": quantity
    })

def generate_player(player_id, registration_date, end_date, rows):
    day_index = 0
    while registration_date + timedelta(days=day_index) <= end_date:
        current_day = registration_date + timedelta(days=day_index)
        if day_index == 0:
            active = True
        else:
            probability = 0.48 * np.exp(-day_index / 24)
            if current_day.weekday() >= 5:
                probability += 0.06
            active = rng.random() < min(probability, 0.75)

        if active:
            session_id = f"S{player_id}_{day_index}"
            add_event(rows, player_id, current_day, session_id, "session_start")
            zone = rng.choice(["blue", "yellow", "red", "black"],
                              p=[0.42, 0.30, 0.18, 0.10])
            add_event(rows, player_id, current_day, session_id,
                      "zone_enter", zone=zone)

            if rng.random() < 0.78:
                for _ in range(int(rng.integers(1, 5))):
                    resource = rng.choice(["wood", "ore", "fiber", "hide", "stone"])
                    quantity = int(rng.integers(1, 9))
                    add_event(rows, player_id, current_day, session_id,
                              "resource_gathered", zone, resource, quantity)

            if rng.random() < 0.68:
                add_event(rows, player_id, current_day, session_id, "inventory_open")
            if rng.random() < 0.34:
                add_event(rows, player_id, current_day, session_id, "market_open")

            death_probability = {
                "blue": 0.005, "yellow": 0.025, "red": 0.13, "black": 0.19
            }[zone]
            if rng.random() < death_probability:
                add_event(rows, player_id, current_day, session_id,
                          "pvp_death", zone=zone)
            add_event(rows, player_id, current_day, session_id, "session_end")
        day_index += 1

def main():
    end_date = START_DATE + timedelta(days=DAYS_COUNT - 1)
    rows = []
    registration_offsets = rng.integers(0, DAYS_COUNT, size=PLAYERS_COUNT)

    for number, offset in enumerate(registration_offsets, start=1):
        player_id = f"P{number:04d}"
        registration_date = START_DATE + timedelta(days=int(offset))
        generate_player(player_id, registration_date, end_date, rows)

    df = pd.DataFrame(rows)
    df["event_date"] = pd.to_datetime(df["event_date"])
    df = df.sort_values(["event_date", "player_id", "session_id"]).reset_index(drop=True)
    df.to_csv("albion_game_events.csv", index=False, encoding="utf-8-sig")

    print("Файл albion_game_events.csv успешно создан.")
    print(f"Игроков: {PLAYERS_COUNT}")
    print(f"Период: {START_DATE} — {end_date}")
    print(f"Всего событий: {len(df)}")
    print("\\nРаспределение событий:")
    print(df["event_type"].value_counts().to_string())
    print("\\nПервые 10 строк:")
    print(df.head(10).to_string(index=False))

if __name__ == "__main__":
    main()