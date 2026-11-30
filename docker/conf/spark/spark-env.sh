#!/usr/bin/env bash
# O Spark 4 exige Java 17; os daemons do Hadoop usam Java 11 (definido no hadoop-env.sh).
export JAVA_HOME=/opt/java17
export SPARK_DAEMON_MEMORY="${SPARK_DAEMON_MEMORY:-512m}"
