
import psycopg2
import random
from datetime import datetime, timedelta

conn = psycopg2.connect(
    host="localhost",
    database="game_research",
    user="postgres",
    password="2004",
    port="5432"
)

cursor = conn.cursor()

for i in range(100):
    cursor.execute("""
        INSERT INTO players
        (age, gender, gaming_experience)
        VALUES (%s, %s, %s)
        RETURNING player_id
    """, (
        random.randint(14, 40),
        random.choice(["Male", "Female"]),
        random.randint(0, 15)
    ))

    player_id = cursor.fetchone()[0]

    for j in range(random.randint(1, 5)):
        start = datetime.now() - timedelta(
            days=random.randint(1, 30)
        )
        end = start + timedelta(minutes=random.randint(5, 120))

        cursor.execute("""
            INSERT INTO game_sessions
            (player_id, start_time, end_time, game_version)
            VALUES (%s, %s, %s, %s)
            RETURNING session_id
        """, (player_id, start, end, "1.0"))

        session_id = cursor.fetchone()[0]

        for k in range(random.randint(1, 10)):
            cursor.execute("""
                INSERT INTO game_events
                (session_id, event_type, timestamp, parameters)
                VALUES (%s, %s, %s, %s)
            """, (
                session_id,
                random.choice([
                    "enemy_killed",
                    "item_collected",
                    "quest_completed",
                    "player_died"
                ]),
                start + timedelta(minutes=random.randint(1, 60)),
                '{"source": "simulation"}'
            ))

    cursor.execute("""
        INSERT INTO surveys
        (player_id, completion_time,
         engagement_score, difficulty_rating)
        VALUES (%s, %s, %s, %s)
    """, (
        player_id,
        datetime.now(),
        random.uniform(1, 10),
        random.randint(1, 10)
    ))

conn.commit()

cursor.close()
conn.close()

print("Генерация данных завершена!")
