# Imagem única do cluster: Hadoop (HDFS + YARN), Spark e Python/Jupyter.
# Todos os papéis (namenode, resourcemanager, workers, history server e Jupyter) usam esta imagem, porque o PySpark
# exige o mesmo Python no driver e nos executores. Os daemons do Hadoop rodam em Java 11 (a versão suportada pelo
# Hadoop 3.4) e o Spark em Java 17 (a mínima do Spark 4).
FROM ubuntu:24.04

ARG HADOOP_VERSION=3.4.3
ARG SPARK_VERSION=4.0.5
ARG POSTGRES_JDBC_VERSION=42.7.4

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 \
    TZ=America/Sao_Paulo

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      openjdk-11-jre-headless openjdk-17-jre-headless \
      python3 python3-venv \
      curl ca-certificates procps tini gettext-base netcat-openbsd tzdata \
 && rm -rf /var/lib/apt/lists/* \
 && ln -s "/usr/lib/jvm/java-11-openjdk-$(dpkg --print-architecture)" /opt/java11 \
 && ln -s "/usr/lib/jvm/java-17-openjdk-$(dpkg --print-architecture)" /opt/java17

# Hadoop e Spark, conferidos pelo SHA-512 publicado pela Apache
COPY docker/baixar_apache.sh /usr/local/bin/baixar_apache.sh
RUN sed -i 's/\r$//' /usr/local/bin/baixar_apache.sh && chmod +x /usr/local/bin/baixar_apache.sh \
 && baixar_apache.sh "hadoop/common/hadoop-${HADOOP_VERSION}/hadoop-${HADOOP_VERSION}.tar.gz" /tmp/hadoop.tgz \
 && tar -xzf /tmp/hadoop.tgz -C /opt && rm /tmp/hadoop.tgz \
 && ln -s "/opt/hadoop-${HADOOP_VERSION}" /opt/hadoop \
 && rm -rf /opt/hadoop/share/doc
RUN baixar_apache.sh "spark/spark-${SPARK_VERSION}/spark-${SPARK_VERSION}-bin-hadoop3.tgz" /tmp/spark.tgz \
 && tar -xzf /tmp/spark.tgz -C /opt && rm /tmp/spark.tgz \
 && ln -s "/opt/spark-${SPARK_VERSION}-bin-hadoop3" /opt/spark \
 && curl -fsSL --retry 3 -o "/opt/spark/jars/postgresql-${POSTGRES_JDBC_VERSION}.jar" \
      "https://repo1.maven.org/maven2/org/postgresql/postgresql/${POSTGRES_JDBC_VERSION}/postgresql-${POSTGRES_JDBC_VERSION}.jar"

# Python do driver e dos executores, com o PySpark do próprio Spark no caminho (sem baixar outra cópia dos jars)
COPY docker/requirements-cluster.txt /tmp/requirements-cluster.txt
RUN python3 -m venv /opt/venv \
 && /opt/venv/bin/pip install --no-cache-dir --upgrade pip \
 && /opt/venv/bin/pip install --no-cache-dir -r /tmp/requirements-cluster.txt \
 && site="$(/opt/venv/bin/python -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')" \
 && printf '%s\n%s\n' /opt/spark/python "$(ls /opt/spark/python/lib/py4j-*-src.zip)" > "$site/spark.pth"

ENV JAVA_HOME=/opt/java17 \
    HADOOP_HOME=/opt/hadoop \
    HADOOP_CONF_DIR=/opt/hadoop/etc/hadoop \
    YARN_CONF_DIR=/opt/hadoop/etc/hadoop \
    SPARK_HOME=/opt/spark \
    PYSPARK_PYTHON=/opt/venv/bin/python \
    PYSPARK_DRIVER_PYTHON=/opt/venv/bin/python \
    PATH=/opt/venv/bin:/opt/spark/bin:/opt/hadoop/bin:/opt/hadoop/sbin:$PATH \
    HDFS_NAMENODE_USER=root \
    HDFS_DATANODE_USER=root \
    HDFS_SECONDARYNAMENODE_USER=root \
    YARN_RESOURCEMANAGER_USER=root \
    YARN_NODEMANAGER_USER=root

# Configurações do cluster (os arquivos .tpl são preenchidos com o .env quando o contêiner sobe)
COPY docker/conf/hadoop/ /opt/hadoop/etc/hadoop/
COPY docker/conf/spark/ /opt/spark/conf/
COPY docker/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN find /opt/hadoop/etc/hadoop /opt/spark/conf /usr/local/bin -maxdepth 1 -type f -exec sed -i 's/\r$//' {} + \
 && chmod +x /usr/local/bin/entrypoint.sh \
 && printf '\nexport JAVA_HOME=/opt/java11\n' >> /opt/hadoop/etc/hadoop/hadoop-env.sh

WORKDIR /workspace
ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/entrypoint.sh"]
CMD ["jupyter"]
