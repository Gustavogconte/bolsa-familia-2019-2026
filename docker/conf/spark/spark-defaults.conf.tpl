# Spark no YARN, em modo cliente: o driver roda no contêiner do Jupyter e os executores nos workers.
spark.master                            yarn
spark.submit.deployMode                 client
spark.driver.host                       ${SPARK_DRIVER_HOST}
spark.driver.bindAddress                0.0.0.0
spark.driver.memory                     ${SPARK_DRIVER_MEMORY}
spark.executor.memory                   ${SPARK_EXECUTOR_MEMORY}
spark.executor.memoryOverhead           ${SPARK_EXECUTOR_OVERHEAD}
spark.executor.cores                    ${SPARK_EXECUTOR_CORES}
spark.executor.instances                ${SPARK_EXECUTOR_INSTANCES}
spark.yarn.am.memory                    384m
spark.yarn.jars                         local:/opt/spark/jars/*
spark.yarn.appMasterEnv.JAVA_HOME       /opt/java17
spark.executorEnv.JAVA_HOME             /opt/java17
spark.yarn.appMasterEnv.PYSPARK_PYTHON  /opt/venv/bin/python
spark.executorEnv.PYSPARK_PYTHON        /opt/venv/bin/python
spark.pyspark.python                    /opt/venv/bin/python

# Event log para o History Server (Spark UI depois que o job termina, tarefas e shuffle nos benchmarks)
spark.eventLog.enabled                  true
spark.eventLog.dir                      hdfs://namenode:9000/spark-logs
spark.history.fs.logDirectory           hdfs://namenode:9000/spark-logs
spark.yarn.historyServer.address        localhost:18080

# Catálogo Hive (metastore no PostgreSQL do contêiner metastore-db) e padrões das tabelas
spark.sql.catalogImplementation         hive
spark.sql.warehouse.dir                 hdfs://namenode:9000/datalake/gold/warehouse
spark.sql.parquet.compression.codec     zstd
spark.sql.session.timeZone              America/Sao_Paulo
spark.sql.shuffle.partitions            ${SPARK_SQL_SHUFFLE_PARTITIONS}
spark.sql.adaptive.enabled              true
spark.serializer                        org.apache.spark.serializer.KryoSerializer
spark.ui.showConsoleProgress            false
