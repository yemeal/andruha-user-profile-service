# Smoke a fresh pull on a read-only runner with disposable infrastructure.
source scripts/ci/evidence.sh
[[ $PILOT_IMAGE == "$package"@sha256:* ]]
docker pull --platform linux/amd64 "$PILOT_IMAGE"
test "$(platform_digest "$PILOT_IMAGE")" = "${PILOT_IMAGE##*@}"
network="profile-check-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
key="$RUNNER_TEMP/test-public.pem"
cleanup() {
    docker rm -fv "$network-api" "$network-db" "$network-cache" >/dev/null 2>&1 || true
    docker network rm "$network" >/dev/null 2>&1 || true
}
trap cleanup EXIT
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 2>/dev/null |
    openssl pkey -pubout -out "$key"
chmod 0644 "$key"
docker network create "$network"
docker run -d --network "$network" --name "$network-db" -e POSTGRES_USER=profile_test \
    -e POSTGRES_PASSWORD=profile_test -e POSTGRES_DB=profile_test \
    postgres:17.10-bookworm@sha256:9b18b78397054fce88a9552e9d5a3ad5bb7fd258c5b3cc1c5028e46373d6ea8f
docker run -d --network "$network" --name "$network-cache" \
    valkey/valkey:8.1.9-alpine3.24@sha256:4934d214fd7e091d4ee77b398945b3fd62c6dd0ac71d8b79e2e3cbad8364f3b1
for _ in {1..30}; do
    if docker exec "$network-db" pg_isready -h 127.0.0.1 -U profile_test &&
        docker exec "$network-cache" valkey-cli ping | grep -q PONG; then break; fi
    sleep 1
done
docker run -d --network "$network" --name "$network-api" -p 127.0.0.1:18080:8002 \
    -v "$key:/run/configs/test.pem:ro" -e 'JWT_PUBLIC_KEYS={"identity-v1":"/run/configs/test.pem"}' \
    -e RUN_MIGRATIONS=true -e "INTERNAL_API_TOKEN=$(openssl rand -hex 32)" \
    -e "PROFILE_DATABASE_URL=postgresql+asyncpg://profile_test:profile_test@$network-db:5432/profile_test" \
    -e "PROFILE_REDIS_URL=redis://$network-cache:6379/0" "$PILOT_IMAGE"
curl -fsS --retry 20 --retry-all-errors --retry-delay 2 --max-time 5 \
    http://127.0.0.1:18080/health/ready | jq -e '.status == "ready"'
curl -fsS --max-time 5 http://127.0.0.1:18080/health/live | jq -e '.status == "ok"'
