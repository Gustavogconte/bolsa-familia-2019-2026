#!/usr/bin/env bash
# Sobe o papel pedido no contêiner: namenode, resourcemanager, worker (DataNode + NodeManager), historyserver
# ou jupyter (driver do Spark). Antes, preenche os arquivos .tpl das configurações com as variáveis do .env.
set -euo pipefail

export YARN_NM_MEMORY_MB="${YARN_NM_MEMORY_MB:-2048}"
export YARN_NM_VCORES="${YARN_NM_VCORES:-4}"
export SPARK_DRIVER_HOST="${SPARK_DRIVER_HOST:-jupyter}"
export SPARK_DRIVER_MEMORY="${SPARK_DRIVER_MEMORY:-1g}"
export SPARK_EXECUTOR_MEMORY="${SPARK_EXECUTOR_MEMORY:-768m}"
export SPARK_EXECUTOR_OVERHEAD="${SPARK_EXECUTOR_OVERHEAD:-384m}"
export SPARK_EXECUTOR_CORES="${SPARK_EXECUTOR_CORES:-2}"
export SPARK_EXECUTOR_INSTANCES="${SPARK_EXECUTOR_INSTANCES:-2}"
export SPARK_SQL_SHUFFLE_PARTITIONS="${SPARK_SQL_SHUFFLE_PARTITIONS:-16}"
export METASTORE_DB_PASSWORD="${METASTORE_DB_PASSWORD:-hive}"

variaveis='${YARN_NM_MEMORY_MB} ${YARN_NM_VCORES} ${SPARK_DRIVER_HOST} ${SPARK_DRIVER_MEMORY} ${SPARK_EXECUTOR_MEMORY}
${SPARK_EXECUTOR_OVERHEAD} ${SPARK_EXECUTOR_CORES} ${SPARK_EXECUTOR_INSTANCES} ${SPARK_SQL_SHUFFLE_PARTITIONS}
${METASTORE_DB_PASSWORD}'
for tpl in /opt/hadoop/etc/hadoop/*.tpl /opt/spark/conf/*.tpl; do
  [ -e "$tpl" ] || continue
  envsubst "$variaveis" < "$tpl" > "${tpl%.tpl}"
done

esperar_hdfs() {
  # espera o NameNode responder e sair do modo de segurança
  until hdfs dfsadmin -safemode wait > /dev/null 2>&1; do
    sleep 3
  done
}

papel="${1:-jupyter}"
case "$papel" in
  namenode)
    if [ ! -d /data/namenode/current ]; then
      hdfs namenode -format -nonInteractive -clusterid bolsa-familia
    fi
    exec hdfs namenode
    ;;
  resourcemanager)
    exec yarn resourcemanager
    ;;
  worker)
    # DataNode e NodeManager no mesmo nó, como num cluster real (localidade dos dados)
    mkdir -p /data/datanode /data/yarn/local /data/yarn/logs
    hdfs datanode &
    yarn nodemanager &
    wait -n
    exit 1
    ;;
  historyserver)
    esperar_hdfs
    hdfs dfs -mkdir -p /spark-logs
    exec /opt/spark/bin/spark-class org.apache.spark.deploy.history.HistoryServer
    ;;
  jupyter)
    esperar_hdfs
    hdfs dfs -mkdir -p /datalake/bronze /datalake/silver /datalake/gold/warehouse /spark-logs /app-logs /user/root /tmp
    exec jupyter lab --ip=0.0.0.0 --port=8888 --no-browser --allow-root \
      --ServerApp.root_dir=/workspace --IdentityProvider.token="${JUPYTER_TOKEN:-}"
    ;;
  *)
    exec "$@"
    ;;
esac
