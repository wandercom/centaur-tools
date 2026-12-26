#!/usr/bin/env bash
# Run from the repository root on an ephemeral Linux runner.
set +x
set -euo pipefail
umask 077
unset CENTAUR_TEST_PG_ADMIN_URL
[[ $# == 0 && $(uname -s) == Linux && $(uname -m) == x86_64 ]] || exit 1
python -I -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))'
for file in Dockerfile .dockerignore package.json package-lock.json astro.config.mjs \
    tsconfig.json start.mjs src/hosting.mjs backend/{Dockerfile,.dockerignore,api/migrate.py} \
    backend/linux-amd64-cp312.requirements.lock scripts/ci/pytest-cp312.requirements.lock \
    backend/migrations/{001_initial,002_merge_comments,003_thread_votes,004_api_tokens}.sql; do
    [[ -s $file ]] || exit 1
done

random_hex() { python -I -c 'import secrets; print(secrets.token_hex(24))'; }
nonce=$(random_hex)
[[ $nonce =~ ^[0-9a-f]{48}$ ]] || exit 1
owner="centaur-a2-$nonce"
label="centaur.a2=$owner"
pg_image=pgvector/pgvector:0.8.7-pg17@sha256:b513c48566e4777cd3370451400000c78eda6a08131d68f4c31d4a76f27bd8fd
scratch=$(mktemp -d)
phase=preflight
# Keep raw tool diagnostics, SQL and test reports off the job console.
exec 3>&1 4>&2 >/dev/null 2>&1

docker_cmd() { timeout -k 5s 60s docker "$@"; }

# A client timeout can lose the receipt after creation. Look up only an
# attempted name and remove by immutable ID, never by a guessed name.
recover_resource() {
    local kind=$1 name=$2 format expected info id
    case $kind in
        container)
            format='{{.Id}} {{.Name}} {{index .Config.Labels "centaur.a2"}}'
            expected="/$name" ;;
        network)
            format='{{.Id}} {{.Name}} {{index .Labels "centaur.a2"}}'
            expected=$name ;;
        *) return 1 ;;
    esac
    if ! info=$(docker_cmd "$kind" inspect -f "$format" "$name"); then
        # A failed inspect alone cannot establish absence. Include stopped
        # containers and accept only a successful empty name-filtered list.
        if [[ $kind == container ]]; then
            info=$(docker_cmd container ls -aq --filter "name=$name") || return 1
        else
            info=$(docker_cmd network ls -q --filter "name=$name") || return 1
        fi
        [[ -z $info ]] || return 1
        return 0
    fi
    id=${info%% *}
    [[ $id =~ ^[0-9a-f]{64}$ && $info == "$id $expected $owner" ]] || return 1
    if [[ $kind == container ]]; then
        docker_cmd rm -fv "$id"
    else
        docker_cmd network rm "$id"
    fi
}

cleanup_image() {
    local tag="$owner-$1" info id
    if ! info=$(docker_cmd image inspect -f '{{.Id}} {{index .Config.Labels "centaur.a2"}}' "$tag"); then
        # A missing tag cannot prove a recorded image ID is gone.
        [[ ! -s $scratch/$1.iid ]] || return 1
        info=$(docker_cmd image ls -aq --filter "reference=$tag:latest") || return 1
        [[ -z $info ]] || return 1
        return 0
    fi
    id=${info%% *}
    [[ $id =~ ^sha256:[0-9a-f]{64}$ && $info == "$id $owner" ]] || return 1
    if [[ -s $scratch/$1.iid ]]; then
        [[ $(<"$scratch/$1.iid") == "$id" ]] || return 1
    fi
    docker_cmd image rm "$id"
}

cleanup() {
    local status=$? name id incomplete=0
    trap - EXIT
    trap '' INT TERM
    set +e
    for name in web repeat migrate api runtime fixture; do
        [[ -e $scratch/$name.attempt ]] || continue
        id=
        if [[ -s $scratch/$name.cid ]]; then id=$(<"$scratch/$name.cid"); fi
        if [[ $id =~ ^[0-9a-f]{64}$ ]]; then
            docker_cmd rm -fv "$id" || incomplete=1
        else
            recover_resource container "$owner-$name" || incomplete=1
        fi
    done
    if [[ -e $scratch/network.attempt ]]; then
        id=$(<"$scratch/network")
        if [[ $id =~ ^[0-9a-f]{64}$ ]]; then
            docker_cmd network rm "$id" || incomplete=1
        else
            recover_resource network "$owner" || incomplete=1
        fi
    fi
    for name in web api; do
        [[ -e $scratch/$name.build ]] || continue
        cleanup_image "$name" || incomplete=1
    done
    python -I -c 'import shutil,sys; shutil.rmtree(sys.argv[1])' "$scratch" || incomplete=1
    if (( incomplete )); then
        echo "A2 cleanup incomplete" >&4
        if (( status == 0 )); then status=1; fi
    fi
    if (( status )); then
        echo "A2 qualification failed during $phase" >&4
    else
        echo "A2 27 passed, web $web_id, API $api_id, health 200, readiness 503→200, explore 200, discovery 404, OAuth 503, tokens 401" >&3
    fi
    exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

export DOCKER_CONFIG="$scratch/docker"
mkdir "$DOCKER_CONFIG"
unset DOCKER_HOST DOCKER_CONTEXT DOCKER_TLS_VERIFY DOCKER_CERT_PATH BUILDX_BUILDER
docker_cmd version
docker_cmd buildx version
daemon=$(docker_cmd info -f '{{.OSType}}/{{.Architecture}}')
[[ $daemon == linux/x86_64 || $daemon == linux/amd64 ]] || exit 1

# Record the daemon's ID before starting each container, including failed runs.
create_container() {
    local name=$1
    shift
    touch "$scratch/$name.attempt"
    docker_cmd create --platform linux/amd64 --label "$label" --name "$owner-$name" \
        --cidfile "$scratch/$name.cid" "$@"
    cid=$(<"$scratch/$name.cid")
    [[ $cid =~ ^[0-9a-f]{64}$ ]] || return 1
}

sql() {
    docker_cmd exec -i "$1" psql -X -qAt -v ON_ERROR_STOP=1 -U postgres -d postgres
}

start_pg() {
    local name=$1 ready=no info i
    shift
    pg_password=$(random_hex)
    printf 'POSTGRES_PASSWORD=%s\n' "$pg_password" > "$scratch/pg.env"
    create_container "$name" "$@" -e POSTGRES_INITDB_ARGS=--auth-host=scram-sha-256 \
        --env-file "$scratch/pg.env" "$pg_image" \
        -c log_statement=none -c log_min_error_statement=panic
    pg=$cid
    docker_cmd start "$pg"
    for ((i=0; i<40; i++)); do
        if timeout 5s docker exec "$pg" pg_isready -h 127.0.0.1 -U postgres -d postgres -t 2; then
            ready=yes
            break
        fi
        sleep 1
    done
    [[ $ready == yes ]] || return 1
    info=$(sql "$pg" <<'SQL'
SELECT current_setting('server_version_num')::int / 10000,
       (SELECT default_version FROM pg_available_extensions WHERE name='vector'),
       EXISTS (SELECT FROM pg_available_extensions WHERE name='uuid-ossp');
SQL
)
    [[ $info == '17|0.8.7|t' ]] || return 1
}

phase=fixture
start_pg fixture -p 127.0.0.1::5432
binding=$(docker_cmd port "$pg" 5432/tcp)
[[ $binding =~ ^127\.0\.0\.1:([1-9][0-9]{0,4})$ ]] || exit 1
port=${BASH_REMATCH[1]}
(( port <= 65535 )) || exit 1
phase=migrations
CENTAUR_TEST_PG_ADMIN_URL="postgresql://postgres:$pg_password@127.0.0.1:$port/postgres" \
    PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH=. timeout -k 5s 240s \
    python -m pytest -q -m a2_migration backend/tests --junitxml="$scratch/result.xml"
python -I - "$scratch/result.xml" <<'PY'
import sys
import xml.etree.ElementTree as ET

root = ET.parse(sys.argv[1]).getroot()
if root.tag != "testsuites" or len(root) != 1 or root[0].tag != "testsuite":
    sys.exit(1)
suite = root[0]
counts = [int(suite.attrib[key]) for key in ("tests", "errors", "failures", "skipped")]
cases = suite.findall("testcase")
if counts != [27, 0, 0, 0] or len(cases) != 27 or len(list(root.iter("testcase"))) != 27:
    sys.exit(1)
if len({(case.attrib["classname"], case.attrib["name"]) for case in cases}) != 27:
    sys.exit(1)
if any(node.tag in {"error", "failure", "skipped"} for node in root.iter()):
    sys.exit(1)
PY
unset pg_password

build_image() {
    local name=$1 context=$2 command=$3 tag="$owner-$1" info
    phase="build-$name"
    touch "$scratch/$name.build"
    timeout -k 10s 360s docker buildx build --platform linux/amd64 --load \
        --label "$label" --iidfile "$scratch/$name.iid" -t "$tag" "$context"
    image_id=$(<"$scratch/$name.iid")
    [[ $image_id =~ ^sha256:[0-9a-f]{64}$ ]] || return 1
    info=$(docker_cmd image inspect -f '{{.Id}} {{.Os}}/{{.Architecture}} {{index .Config.Labels "centaur.a2"}} {{json .Config.Cmd}}' "$tag")
    [[ $info == "$image_id linux/amd64 $owner $command" ]] || return 1
    # Check image defaults before any fixture settings are supplied. GPG_KEY
    # is the official Python base's public release signing fingerprint.
    docker_cmd image inspect -f '{{json .Config.Env}}' "$image_id" | python -I -c '
import json
import sys

allowed = {
    "web": {"PATH", "NODE_VERSION", "YARN_VERSION", "HOST", "PORT"},
    "api": {"PATH", "LANG", "GPG_KEY", "PYTHON_VERSION", "PYTHON_SHA256"},
}[sys.argv[1]]
entries = json.load(sys.stdin)
if not isinstance(entries, list) or not entries:
    sys.exit(1)
for entry in entries:
    if not isinstance(entry, str) or "=" not in entry or entry.partition("=")[0] not in allowed:
        sys.exit(1)
' "$name"
}
build_image web . '["node","start.mjs"]'
web_id=$image_id
build_image api backend '["uvicorn","api.main:app","--host","0.0.0.0","--port","8000"]'
api_id=$image_id

phase=bootstrap
touch "$scratch/network.attempt"
docker_cmd network create --internal --label "$label" "$owner" > "$scratch/network"
network=$(<"$scratch/network")
[[ $network =~ ^[0-9a-f]{64}$ ]] || exit 1
start_pg runtime --network "$network"
unset pg_password
namespace="container:$pg"
app_password=$(random_hex)
migration_password=$(random_hex)
sql "$pg" <<SQL
CREATE EXTENSION vector;
CREATE EXTENSION "uuid-ossp";
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
CREATE ROLE a2_app LOGIN NOSUPERUSER NOINHERIT PASSWORD '$app_password';
CREATE ROLE a2_migrate LOGIN NOSUPERUSER NOINHERIT PASSWORD '$migration_password';
GRANT USAGE ON SCHEMA public TO a2_app;
GRANT USAGE, CREATE ON SCHEMA public TO a2_migrate;
SQL
jwt=$(random_hex)
cat > "$scratch/api.env" <<SETTINGS
CENTAUR_DEPLOYMENT_MODE=synthetic
CENTAUR_DATABASE_URL=postgresql+asyncpg://a2_app:$app_password@127.0.0.1:5432/postgres
CENTAUR_JWT_SECRET=$jwt
CENTAUR_OAUTH_ENABLED=false
CENTAUR_EMBEDDINGS_ENABLED=false
CENTAUR_FRONTEND_URL=http://127.0.0.1:8080
SETTINGS
cat > "$scratch/migrate.env" <<SETTINGS
CENTAUR_DEPLOYMENT_MODE=synthetic
CENTAUR_MIGRATION_DATABASE_URL=postgresql+asyncpg://a2_migrate:$migration_password@127.0.0.1:5432/postgres
SETTINGS
unset app_password migration_password jwt

# Check names only at fixed application boundaries. Do not descend into
# generated assets, installed dependencies or caches created by the app.
check_runtime_paths() {
    docker_cmd exec -i "$1" sh -eu -s "$2" <<'SH'
cd /app
case "$1" in
    web) set -- web src ;;
    api) set -- api api migrations ;;
    *) exit 1 ;;
esac
image=$1
shift
for dir in . "$@"; do
    [ -d "$dir" ] && [ ! -L "$dir" ] && [ -r "$dir" ] || exit 1
    for path in "$dir"/* "$dir"/.[!.]* "$dir"/..?*; do
        [ -e "$path" ] || [ -L "$path" ] || continue
        [ ! -L "$path" ] || exit 1
        case "$image:$path" in
            web:./dist|web:./node_modules|web:./package.json|web:./start.mjs|web:./src|web:src/hosting.mjs) ;;
            api:./api|api:./migrations|api:./linux-amd64-cp312.requirements.lock) ;;
            api:api/__pycache__|api:api/__init__.py|api:api/config.py|api:api/database.py|api:api/main.py|api:api/migrate.py|api:api/models.py) ;;
            api:api/auth|api:api/feed|api:api/forum|api:api/notifications|api:api/provenance|api:api/proximity|api:api/registry|api:api/search|api:api/users|api:api/voting) ;;
            api:migrations/001_initial.sql|api:migrations/002_merge_comments.sql|api:migrations/003_thread_votes.sql|api:migrations/004_api_tokens.sql) ;;
            *) exit 1 ;;
        esac
    done
done
SH
}

create_container api --network "$namespace" --env-file "$scratch/api.env" "$api_id"
api=$cid
docker_cmd start "$api"
check_runtime_paths "$api" api

# Probe inside the shared namespace without publishing any runtime ports.
probe() {
    docker_cmd exec -i "$api" python -I - "$@" <<'PY'
import http.client
import sys
import time

port, path, expected = sys.argv[1:]
for attempt in range(30):
    conn = http.client.HTTPConnection("127.0.0.1", int(port), timeout=4)
    try:
        conn.request("GET", path)
        response = conn.getresponse()
        if response.status != int(expected):
            sys.exit(1)
        if path == "/explore":
            if "noindex" not in response.getheader("X-Robots-Tag", "").lower():
                sys.exit(1)
            if b"Explore" not in response.read():
                sys.exit(1)
        sys.exit(0)
    except ConnectionRefusedError:
        time.sleep(1)
    finally:
        conn.close()
sys.exit(1)
PY
}

phase=empty-schema
probe 8000 /api/health 200
probe 8000 /api/readyz 503
tables=$(sql "$pg" <<<"SELECT count(*) FROM pg_tables WHERE schemaname='public';")
[[ $tables == 0 ]] || exit 1

for phase in migrate repeat; do
    create_container "$phase" --network "$namespace" --env-file "$scratch/migrate.env" \
        "$api_id" python -m api.migrate --through 004
    docker_cmd start -a "$cid"
    state=$(docker_cmd inspect -f '{{.State.Status}} {{.State.ExitCode}}' "$cid")
    [[ $state == 'exited 0' ]] || exit 1
    sql "$pg" > "$scratch/$phase.receipts" <<'SQL'
SELECT version, sha256, applied_at FROM public.centaur_schema_migrations ORDER BY version;
SQL
done
cmp "$scratch/migrate.receipts" "$scratch/repeat.receipts" || exit 1
python -I - "$scratch/migrate.receipts" <<'PY'
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import sys

rows = Path(sys.argv[1]).read_text().splitlines()
files = sorted(Path("backend/migrations").glob("*.sql"))
if len(rows) != 4 or len(files) != 4:
    sys.exit(1)
for i, (row, file) in enumerate(zip(rows, files), 1):
    version, digest, timestamp = row.split("|")
    if version != f"{i:03}" or digest != sha256(file.read_bytes()).hexdigest():
        sys.exit(1)
    if datetime.fromisoformat(timestamp).tzinfo is None:
        sys.exit(1)
PY

phase=runtime
sql "$pg" <<'SQL'
GRANT SELECT, INSERT, UPDATE, DELETE ON
    users, tools, tool_tags, tool_embeddings, proximity_links, fork_links, tool_votes,
    prior_art_nominations, prior_art_votes, forum_categories, forum_threads, forum_replies,
    notifications, moderation_actions, thread_votes, api_tokens TO a2_app;
SQL
restricted=$(sql "$pg" <<'SQL'
SELECT NOT has_schema_privilege('a2_app', 'public', 'CREATE')
   AND NOT has_table_privilege('a2_app', 'public.centaur_schema_migrations',
                               'INSERT, UPDATE, DELETE, TRUNCATE')
   AND NOT pg_has_role('a2_app', 'a2_migrate', 'MEMBER');
SQL
)
[[ $restricted == t ]] || exit 1
probe 8000 /api/readyz 200
create_container web --network "$namespace" -e CENTAUR_DEPLOYMENT_MODE=synthetic \
    -e CENTAUR_API_URL=http://127.0.0.1:8000 -e CENTAUR_FRONTEND_URL=http://127.0.0.1:8080 "$web_id"
docker_cmd start "$cid"
check_runtime_paths "$cid" web
probe 8080 /explore 200
probe 8080 /.well-known/api-catalog 404
probe 8080 /api/auth/login 503
probe 8080 /api/auth/tokens 401
phase=cleanup
