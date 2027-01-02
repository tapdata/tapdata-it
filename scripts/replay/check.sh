#!/usr/bin/env bash
set -euo pipefail
repo=${M2_REPO:-$HOME/.m2/repository}
[[ $repo == /* ]] || repo="$PWD/$repo"
evidence=${P3_EVIDENCE_DIR:-}
if [[ -n $evidence ]]; then
    [[ $evidence == /* ]] || evidence="$PWD/$evidence"
    mkdir -m 700 "$evidence"
fi
if [[ -n ${MSSQL_JAR:-} && $MSSQL_JAR != /* ]]; then MSSQL_JAR="$PWD/$MSSQL_JAR"; fi
cd "$(dirname "$0")"
w=$(mktemp -d)
finish() {
    local status=$?
    set +e
    if [[ -n $evidence ]]; then
        for report in fresh.txt ack.txt barrier.txt timing.txt diagnostics.txt; do
            if [[ -f "$w/$report" ]]; then cp "$w/$report" "$evidence/"; fi
        done
        printf 'stage=%s\nexit=%s\n' "$(cat "$w/stage")" "$status" > "$evidence/status.txt"
    fi
    rm -rf "$w"
    exit "$status"
}
trap finish EXIT
echo setup > "$w/stage"
case ${1:-postgres} in
  postgres) ;;
  sqlserver) : "${MSSQL_JAR:?}" ;;
  *) exit 2 ;;
esac
junit=$(python3 -c 'import xml.etree.ElementTree as E; print(E.parse("../../pom.xml").findtext(".//{*}junit.version"))')
[[ $junit == 5.* ]]
platform=1.${junit#5.}
mkdir "$w/lib"
copy_jar() {
    local group=$1 artifact=$2 version=$3
    cp "$repo/org/$group/$artifact/$version/$artifact-$version.jar" "$w/lib/"
}
cp ../../tapdata-connector-it/target/*.jar "$w/lib/"
for artifact in api engine; do
    copy_jar junit/jupiter "junit-jupiter-$artifact" "$junit"
done
for artifact in launcher engine commons; do
    copy_jar junit/platform "junit-platform-$artifact" "$platform"
done
copy_jar postgresql postgresql 42.7.5
copy_jar apiguardian apiguardian-api 1.1.2
copy_jar opentest4j opentest4j 1.2.0
cp SqlInventory.java G2Timing.java BarrierCheck.java Runner.java LostAck.java run.sh verify.py "$w"
if [[ ${1:-postgres} == sqlserver ]]; then cp "$MSSQL_JAR" "$w/lib/"; fi
bash "$w/run.sh" "$w/lib/*" "${1:-postgres}"
