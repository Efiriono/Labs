
import psycopg2
import pandas as pd
import matplotlib.pyplot as plt

conn = psycopg2.connect(
    host="localhost",
    database="game_research",
    user="postgres",
    password="2004",
    port="5432"
)

query = """
SELECT
    bm.strategy_type,
    AVG(sr.player_level) AS avg_level,
    AVG(bm.decision_making_time) AS avg_decision_time
FROM behavior_metrics bm
JOIN simulation_results sr
ON bm.session_id = sr.session_id
GROUP BY bm.strategy_type
"""

df = pd.read_sql_query(query, conn)

print(df)

df.plot(
    x="strategy_type",
    y="avg_level",
    kind="bar",
    legend=False,
    title="Средний уровень игроков по стратегиям"
)

plt.ylabel("Средний уровень")
plt.tight_layout()
plt.savefig("strategy_analysis.png")
plt.show()

conn.close()
