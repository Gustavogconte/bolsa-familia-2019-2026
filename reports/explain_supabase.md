# EXPLAIN ANALYZE no Supabase

Gerado em 2026-11-30T07:40:58-03:00 por `supabase/consultas.py --explicar`, com os índices de `supabase/indices.sql` e a fato do recorte (550.294 parcelas). Os tempos são do servidor, sem a rede.

## C04. Cobertura mediana por porte do município e região em 2025

Planejamento 0.3 ms, execução 12.2 ms no servidor.

```
Incremental Sort  (cost=1347.25..1415.40 rows=25 width=129) (actual time=12.170..12.174 rows=25 loops=1)
  Sort Key: m.regiao, (min(m.populacao_censo2022))
  Presorted Key: m.regiao
  Full-sort Groups: 1  Sort Method: quicksort  Average Memory: 26kB  Peak Memory: 26kB
  Buffers: shared hit=256
  ->  GroupAggregate  (cost=1330.32..1414.69 rows=25 width=129) (actual time=9.898..12.138 rows=25 loops=1)
        Group Key: m.regiao, m.porte
        Buffers: shared hit=256
        ->  Sort  (cost=1330.32..1344.24 rows=5571 width=33) (actual time=9.794..10.173 rows=5570 loops=1)
              Sort Key: m.regiao, m.porte
              Sort Method: quicksort  Memory: 506kB
              Buffers: shared hit=256
              ->  Hash Join  (cost=303.41..983.70 rows=5571 width=33) (actual time=2.659..5.738 rows=5570 loops=1)
                    Hash Cond: (a.sk_municipio = m.sk_municipio)
                    Buffers: shared hit=256
                    ->  Bitmap Heap Scan on agg_municipio_ano a  (cost=50.07..715.72 rows=5572 width=12) (actual time=0.174..1.541 rows=5571 loops=1)
                          Recheck Cond: (ano = 2025)
                          Filter: (familias_100mil_hab IS NOT NULL)
                          Heap Blocks: exact=121
                          Buffers: shared hit=128
                          ->  Bitmap Index Scan on ix_municipio_ano_ano  (cost=0.00..48.68 rows=5572 width=0) (actual time=0.148..0.149 rows=5571 loops=1)
                                Index Cond: (ano = 2025)
                                Buffers: shared hit=7
                    ->  Hash  (cost=183.71..183.71 rows=5570 width=29) (actual time=2.476..2.478 rows=5570 loops=1)
                          Buckets: 8192  Batches: 1  Memory Usage: 410kB
                          Buffers: shared hit=128
                          ->  Seq Scan on dim_municipio m  (cost=0.00..183.71 rows=5570 width=29) (actual time=0.008..1.341 rows=5570 loops=1)
                                Filter: (porte IS NOT NULL)
                                Rows Removed by Filter: 1
                                Buffers: shared hit=128
Planning:
  Buffers: shared hit=15
Planning Time: 0.325 ms
Execution Time: 12.243 ms
```

## C07. Perfil das famílias que saíram em jul/2025

Planejamento 0.4 ms, execução 36.6 ms no servidor.

```
WindowAgg  (cost=10234.69..10360.58 rows=9 width=98) (actual time=36.435..36.448 rows=6 loops=1)
  Buffers: shared hit=159
  ->  GroupAggregate  (cost=9228.72..10360.33 rows=9 width=66) (actual time=25.147..36.424 rows=6 loops=1)
        Group Key: f.sk_faixa_valor
        Buffers: shared hit=159
        ->  Nested Loop  (cost=9228.72..10287.80 rows=7242 width=26) (actual time=22.538..35.501 rows=6634 loops=1)
              Join Filter: (((f.valor_min IS NULL) OR (j.valor_junho >= (f.valor_min)::numeric)) AND ((f.valor_max IS NULL) OR (j.valor_junho < (f.valor_max)::numeric)))
              Rows Removed by Join Filter: 53072
              Buffers: shared hit=159
              ->  Index Scan using dim_faixa_valor_pkey on dim_faixa_valor f  (cost=0.14..3.57 rows=9 width=26) (actual time=0.008..0.020 rows=9 loops=1)
                    Buffers: shared hit=2
              ->  Materialize  (cost=9228.59..9314.63 rows=4848 width=40) (actual time=1.312..2.149 rows=6634 loops=9)
                    Buffers: shared hit=157
                    ->  Hash Right Join  (cost=9228.59..9290.39 rows=4848 width=40) (actual time=11.805..14.591 rows=6634 loops=1)
                          Hash Cond: (fato_pagamento.id_familia = j.id_familia)
                          Buffers: shared hit=157
                          ->  HashAggregate  (cost=4539.76..4588.70 rows=4894 width=8) (actual time=2.851..3.805 rows=6335 loops=1)
                                Group Key: fato_pagamento.id_familia
                                Batches: 1  Memory Usage: 465kB
                                Buffers: shared hit=77
                                ->  Bitmap Heap Scan on fato_pagamento  (cost=77.25..4522.64 rows=6851 width=8) (actual time=0.191..1.301 rows=6353 loops=1)
                                      Recheck Cond: ((ano = 2025) AND (mes = 7))
                                      Filter: (id_familia IS NOT NULL)
                                      Heap Blocks: exact=69
                                      Buffers: shared hit=77
                                      ->  Bitmap Index Scan on ix_fato_ano_mes  (cost=0.00..75.53 rows=6851 width=0) (actual time=0.174..0.174 rows=6353 loops=1)
                                            Index Cond: ((ano = 2025) AND (mes = 7))
                                            Buffers: shared hit=8
                          ->  Hash  (cost=4628.22..4628.22 rows=4848 width=40) (actual time=8.941..8.944 rows=6634 loops=1)
                                Buckets: 8192  Batches: 1  Memory Usage: 375kB
                                Buffers: shared hit=80
                                ->  Subquery Scan on j  (cost=4519.14..4628.22 rows=4848 width=40) (actual time=4.357..7.577 rows=6634 loops=1)
                                      Buffers: shared hit=80
                                      ->  HashAggregate  (cost=4519.14..4579.74 rows=4848 width=40) (actual time=4.356..6.811 rows=6634 loops=1)
                                            Group Key: fato_pagamento_1.id_familia
                                            Batches: 1  Memory Usage: 2641kB
                                            Buffers: shared hit=80
                                            ->  Bitmap Heap Scan on fato_pagamento fato_pagamento_1  (cost=76.29..4485.35 rows=6758 width=13) (actual time=0.187..1.339 rows=6650 loops=1)
                                                  Recheck Cond: ((ano = 2025) AND (mes = 6))
                                                  Filter: (id_familia IS NOT NULL)
                                                  Heap Blocks: exact=71
                                                  Buffers: shared hit=80
                                                  ->  Bitmap Index Scan on ix_fato_ano_mes  (cost=0.00..74.61 rows=6758 width=0) (actual time=0.170..0.171 rows=6650 loops=1)
                                                        Index Cond: ((ano = 2025) AND (mes = 6))
                                                        Buffers: shared hit=9
Planning:
  Buffers: shared hit=3
Planning Time: 0.405 ms
Execution Time: 36.594 ms
```

## C09. Auxílio Brasil: total na base do Portal × piso legal e totais oficiais, por mês

Planejamento 0.8 ms, execução 326.2 ms no servidor.

```
Sort  (cost=16565.25..16565.29 rows=16 width=248) (actual time=324.236..324.245 rows=16 loops=1)
  Sort Key: (((b.ano * 100) + b.mes))
  Sort Method: quicksort  Memory: 26kB
  Buffers: shared hit=1223, temp read=1194 written=1929
  ->  Merge Left Join  (cost=16560.40..16564.93 rows=16 width=248) (actual time=278.877..324.224 rows=16 loops=1)
        Merge Cond: ((b.ano = "*VALUES*".column1) AND (b.mes = "*VALUES*".column2))
        Buffers: shared hit=1223, temp read=1194 written=1929
        ->  Merge Left Join  (cost=16560.36..16564.15 rows=16 width=54) (actual time=278.849..324.145 rows=16 loops=1)
              Merge Cond: ((b.ano = fato_pagamento.ano) AND (b.mes = fato_pagamento.mes))
              Buffers: shared hit=1223, temp read=1194 written=1929
              ->  Sort  (cost=8.02..8.06 rows=16 width=38) (actual time=0.093..0.099 rows=16 loops=1)
                    Sort Key: b.ano, b.mes
                    Sort Method: quicksort  Memory: 25kB
                    Buffers: shared hit=5
                    ->  Hash Join  (cost=4.36..7.70 rows=16 width=38) (actual time=0.070..0.088 rows=16 loops=1)
                          Hash Cond: (t.sk_tempo = b.sk_tempo)
                          Buffers: shared hit=5
                          ->  Seq Scan on dim_tempo t  (cost=0.00..3.05 rows=105 width=8) (actual time=0.012..0.021 rows=105 loops=1)
                                Buffers: shared hit=2
                          ->  Hash  (cost=4.16..4.16 rows=16 width=38) (actual time=0.044..0.045 rows=16 loops=1)
                                Buckets: 1024  Batches: 1  Memory Usage: 10kB
                                Buffers: shared hit=3
                                ->  Seq Scan on agg_brasil_mes b  (cost=0.00..4.16 rows=16 width=38) (actual time=0.021..0.037 rows=16 loops=1)
                                      Filter: (fase_vigente = 'Auxílio Brasil'::text)
                                      Rows Removed by Filter: 77
                                      Buffers: shared hit=3
              ->  GroupAggregate  (cost=16552.34..16554.71 rows=86 width=24) (actual time=278.753..324.018 rows=16 loops=1)
                    Group Key: fato_pagamento.ano, fato_pagamento.mes
                    Buffers: shared hit=1218, temp read=1194 written=1929
                    ->  Sort  (cost=16552.34..16552.56 rows=86 width=44) (actual time=277.116..293.923 rows=99738 loops=1)
                          Sort Key: fato_pagamento.ano, fato_pagamento.mes
                          Sort Method: external merge  Disk: 2624kB
                          Buffers: shared hit=1218, temp read=1194 written=1929
                          ->  Hash Join  (cost=15088.77..16549.58 rows=86 width=44) (actual time=95.070..235.568 rows=99738 loops=1)
                                Hash Cond: ((fato_pagamento.ano = t_1.ano) AND (fato_pagamento.mes = t_1.mes))
                                Buffers: shared hit=1218, temp read=866 written=1599
                                ->  HashAggregate  (cost=15084.15..16047.06 rows=32648 width=48) (actual time=95.015..209.741 rows=99738 loops=1)
                                      Group Key: fato_pagamento.ano, fato_pagamento.mes, fato_pagamento.id_familia
                                      Planned Partitions: 4  Batches: 25  Memory Usage: 4409kB  Disk Usage: 7072kB
                                      Buffers: shared hit=1216, temp read=866 written=1599
                                      ->  Index Scan using ix_fato_ano_mes on fato_pagamento  (cost=0.42..13053.54 rows=47344 width=21) (actual time=0.025..33.108 rows=99759 loops=1)
                                            Index Cond: ((ROW(ano, mes) >= ROW(2021, 11)) AND (ROW(ano, mes) <= ROW(2023, 2)))
                                            Filter: ((id_familia IS NOT NULL) AND (sk_programa = 2) AND (meses_atraso = 0))
                                            Rows Removed by Filter: 245
                                            Buffers: shared hit=1216
                                ->  Hash  (cost=3.05..3.05 rows=105 width=12) (actual time=0.048..0.049 rows=105 loops=1)
                                      Buckets: 1024  Batches: 1  Memory Usage: 13kB
                                      Buffers: shared hit=2
                                      ->  Seq Scan on dim_tempo t_1  (cost=0.00..3.05 rows=105 width=12) (actual time=0.010..0.027 rows=105 loops=1)
                                            Buffers: shared hit=2
        ->  Sort  (cost=0.04..0.04 rows=2 width=104) (actual time=0.017..0.018 rows=2 loops=1)
              Sort Key: "*VALUES*".column1, "*VALUES*".column2
              Sort Method: quicksort  Memory: 25kB
              ->  Values Scan on "*VALUES*"  (cost=0.00..0.03 rows=2 width=104) (actual time=0.005..0.007 rows=2 loops=1)
Planning:
  Buffers: shared hit=9
Planning Time: 0.753 ms
Execution Time: 326.184 ms
```

## C10. Peso dos pagamentos retroativos e dos valores extremos por fase e UF

Planejamento 0.6 ms, execução 414.1 ms no servidor.

```
Finalize GroupAggregate  (cost=20553.93..20569.73 rows=81 width=192) (actual time=408.412..413.949 rows=81 loops=1)
  Group Key: p.sk_programa, m.uf
  Buffers: shared hit=6006
  ->  Gather Merge  (cost=20553.93..20563.25 rows=81 width=192) (actual time=408.387..413.499 rows=162 loops=1)
        Workers Planned: 1
        Workers Launched: 1
        Buffers: shared hit=6006
        ->  Sort  (cost=19553.92..19554.12 rows=81 width=192) (actual time=401.053..401.062 rows=81 loops=2)
              Sort Key: p.sk_programa, m.uf
              Sort Method: quicksort  Memory: 50kB
              Buffers: shared hit=6006
              Worker 0:  Sort Method: quicksort  Memory: 50kB
              ->  Partial HashAggregate  (cost=19549.94..19551.35 rows=81 width=192) (actual time=400.874..400.937 rows=81 loops=2)
                    Group Key: p.sk_programa, m.uf
                    Batches: 1  Memory Usage: 144kB
                    Buffers: shared hit=5991
                    Worker 0:  Batches: 1  Memory Usage: 144kB
                    ->  Hash Left Join  (cost=256.13..13075.90 rows=323702 width=31) (actual time=2.050..271.681 rows=275147 loops=2)
                          Hash Cond: (f.sk_municipio = m.sk_municipio)
                          Buffers: shared hit=5991
                          ->  Hash Join  (cost=2.79..11972.19 rows=323702 width=32) (actual time=0.091..201.657 rows=275147 loops=2)
                                Hash Cond: (f.sk_situacao = s.sk_situacao)
                                Buffers: shared hit=5735
                                ->  Hash Join  (cost=1.07..11008.21 rows=323702 width=32) (actual time=0.050..139.716 rows=275147 loops=2)
                                      Hash Cond: (f.sk_programa = p.sk_programa)
                                      Buffers: shared hit=5722
                                      ->  Parallel Seq Scan on fato_pagamento f  (cost=0.00..8957.02 rows=323702 width=15) (actual time=0.010..30.955 rows=275147 loops=2)
                                            Buffers: shared hit=5720
                                      ->  Hash  (cost=1.03..1.03 rows=3 width=21) (actual time=0.024..0.025 rows=3 loops=2)
                                            Buckets: 1024  Batches: 1  Memory Usage: 9kB
                                            Buffers: shared hit=2
                                            ->  Seq Scan on dim_programa p  (cost=0.00..1.03 rows=3 width=21) (actual time=0.017..0.018 rows=3 loops=2)
                                                  Buffers: shared hit=2
                                ->  Hash  (cost=1.32..1.32 rows=32 width=4) (actual time=0.023..0.023 rows=32 loops=2)
                                      Buckets: 1024  Batches: 1  Memory Usage: 10kB
                                      Buffers: shared hit=2
                                      ->  Seq Scan on dim_situacao s  (cost=0.00..1.32 rows=32 width=4) (actual time=0.011..0.015 rows=32 loops=2)
                                            Buffers: shared hit=2
                          ->  Hash  (cost=183.71..183.71 rows=5571 width=7) (actual time=1.937..1.938 rows=5571 loops=2)
                                Buckets: 8192  Batches: 1  Memory Usage: 282kB
                                Buffers: shared hit=256
                                ->  Seq Scan on dim_municipio m  (cost=0.00..183.71 rows=5571 width=7) (actual time=0.011..0.875 rows=5571 loops=2)
                                      Buffers: shared hit=256
Planning:
  Buffers: shared hit=23
Planning Time: 0.610 ms
Execution Time: 414.071 ms
```

