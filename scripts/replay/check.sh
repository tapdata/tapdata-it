set -eu
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
mkdir "$w/lib"
cp ../../tapdata-connector-it/target/*.jar "${M2_REPO:-$HOME/.m2/repository}"/org/{junit/jupiter/junit-jupiter-{api,engine}/5.8.1/*.jar,junit/platform/junit-platform-{launcher,engine,commons}/1.8.1/*.jar,postgresql/postgresql/42.7.5/*.jar,apiguardian/apiguardian-api/1.1.2/*.jar,opentest4j/opentest4j/1.2.0/*.jar} "$w/lib"
cp BarrierCheck.java Runner.java LostAck.java run.sh verify.py "$w"
(cd "$w"; bash run.sh "$w/lib/*")
