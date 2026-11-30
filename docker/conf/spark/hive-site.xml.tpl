<?xml version="1.0" encoding="UTF-8"?>
<configuration>
  <!-- Metastore do Hive guardado no PostgreSQL do contêiner metastore-db, para o catálogo sobreviver entre sessões
       e aceitar mais de uma aplicação Spark ao mesmo tempo (o Derby embutido só aceita uma).
       O esquema é criado pelo script oficial do Hive 2.3 (docker/metastore) quando o Postgres sobe pela primeira vez.
       A criação automática do DataNucleus fica desligada: no Postgres ela trava (duas conexões da mesma aplicação
       esperam uma pela outra ao criar as chaves estrangeiras de TBLS). -->
  <property><name>javax.jdo.option.ConnectionURL</name><value>jdbc:postgresql://metastore-db:5432/metastore</value></property>
  <property><name>javax.jdo.option.ConnectionDriverName</name><value>org.postgresql.Driver</value></property>
  <property><name>javax.jdo.option.ConnectionUserName</name><value>hive</value></property>
  <property><name>javax.jdo.option.ConnectionPassword</name><value>${METASTORE_DB_PASSWORD}</value></property>
  <property><name>datanucleus.schema.autoCreateAll</name><value>false</value></property>
  <property><name>hive.metastore.schema.verification</name><value>true</value></property>
  <property><name>hive.metastore.warehouse.dir</name><value>hdfs://namenode:9000/datalake/gold/warehouse</value></property>
</configuration>
