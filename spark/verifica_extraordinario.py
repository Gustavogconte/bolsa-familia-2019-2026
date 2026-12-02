"""Conferência do Auxílio Brasil: quanto faltaria para levar cada família da base ao piso de R$ 400.

    docker compose exec jupyter spark-submit spark/verifica_extraordinario.py

Se a base não traz o benefício extraordinário, a soma do que falta até o piso em dez/2021 deve ficar perto dos
R$ 2,67 bilhões que a exposição de motivos da MP 1.076/2021 estimou para ele. Em jul/2022, quando o extraordinário
aparece na base, quase ninguém deve ficar abaixo do piso.
"""
import sys

sys.path.insert(0, "/workspace")
from spark.comum import sessao  # noqa: E402

spark = sessao("verifica_extraordinario")
spark.read.parquet("/datalake/silver/pagamentos").createOrReplaceTempView("silver")
spark.sql("""
WITH por_familia AS (
    SELECT ano, mes, nis, SUM(valor) AS v
    FROM silver
    WHERE ((ano = 2021 AND mes = 12) OR (ano = 2022 AND mes IN (1, 7)))
      AND fase = 'Auxílio Brasil' AND meses_atraso = 0 AND nis IS NOT NULL
    GROUP BY ano, mes, nis
)
SELECT ano, mes,
       COUNT(*) AS familias,
       ROUND(SUM(v) / 1e9, 3) AS total_bi,
       ROUND(AVG(v), 2) AS valor_medio,
       SUM(CASE WHEN v < 400 THEN 1 ELSE 0 END) AS familias_abaixo_400,
       ROUND(SUM(CASE WHEN v < 400 THEN 400 - v ELSE 0 END) / 1e9, 3) AS falta_ate_400_bi,
       ROUND(AVG(CASE WHEN v < 400 THEN 400 - v END), 2) AS falta_media_por_familia
FROM por_familia
GROUP BY ano, mes
ORDER BY ano, mes
""").show(truncate=False)
spark.stop()
