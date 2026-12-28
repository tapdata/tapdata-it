set -eu
case ${1:-postgres} in
  postgres) ;;
  sqlserver) : "${MSSQL_JAR:?}" ;;
  *) exit 2 ;;
esac
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
mkdir "$w/lib"
cp ../../tapdata-connector-it/target/*.jar "${M2_REPO:-$HOME/.m2/repository}"/org/{junit/jupiter/junit-jupiter-{api,engine}/5.8.1/*.jar,junit/platform/junit-platform-{launcher,engine,commons}/1.8.1/*.jar,postgresql/postgresql/42.7.5/*.jar,apiguardian/apiguardian-api/1.1.2/*.jar,opentest4j/opentest4j/1.2.0/*.jar} "$w/lib"
cp SqlInventory.java BarrierCheck.java Runner.java LostAck.java run.sh verify.py "$w"
if [[ ${1:-postgres} == sqlserver ]]; then cp "$MSSQL_JAR" "$w/lib/"; fi
(cd "$w"; bash run.sh "$w/lib/*" "${1:-postgres}")
if [[ -n ${P3_EVIDENCE_DIR:-} ]]; then
    mkdir -m 700 "$P3_EVIDENCE_DIR"
    cp "$w"/{fresh,ack,barrier}.txt "$P3_EVIDENCE_DIR/"
fi
