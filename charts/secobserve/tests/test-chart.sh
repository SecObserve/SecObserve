#!/usr/bin/env bash

set -euo pipefail

chart_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
test_dir="$(mktemp -d "${TMPDIR:-/tmp}/secobserve-chart-test.XXXXXX")"
trap 'find "$test_dir" -depth -delete' EXIT

helm lint "$chart_dir"

helm template secobserve "$chart_dir" --namespace secobserve >"$test_dir/default.yaml"
helm template custom "$chart_dir" --namespace secobserve >"$test_dir/custom-release.yaml"
helm template custom "$chart_dir" --namespace secobserve \
    --set postgresql.auth.existingSecret=external-db \
    --set postgresql.auth.secretKeys.userPasswordKey=db-password >"$test_dir/existing-secret.yaml"
helm template custom "$chart_dir" --namespace secobserve \
    --set postgresql.enabled=false \
    --set database.host=postgres.example.internal \
    --set database.passwordSecret.name=external-db \
    --set database.passwordSecret.key=db-password >"$test_dir/external-database.yaml"
helm template custom "$chart_dir" --namespace secobserve \
    --values "$chart_dir/tests/values/render-options.yaml" >"$test_dir/render-options.yaml"
helm template custom "$chart_dir" --namespace secobserve \
    --values "$chart_dir/tests/values/ha.yaml" >"$test_dir/ha.yaml"

grep -q 'value: "custom-postgresql"' "$test_dir/custom-release.yaml"
grep -q "# Source: secobserve/templates/postgresql.yaml" "$test_dir/default.yaml"
if grep -q "# Source: secobserve/templates/postgresql.yaml" "$test_dir/external-database.yaml"; then
    echo "Expected no bundled PostgreSQL with an external database" >&2
    exit 1
fi
grep -q "name: external-db" "$test_dir/existing-secret.yaml"
grep -q "key: db-password" "$test_dir/existing-secret.yaml"
grep -q 'value: "postgres.example.internal"' "$test_dir/external-database.yaml"
grep -q "example.com/second: two" "$test_dir/render-options.yaml"
grep -q "mountPath: /extra" "$test_dir/render-options.yaml"
grep -q "path: /extra" "$test_dir/render-options.yaml"

grep -q "name: custom-secobserve-init" "$test_dir/ha.yaml"
grep -q "name: custom-secobserve-api" "$test_dir/ha.yaml"
grep -q "name: custom-secobserve-background" "$test_dir/ha.yaml"
grep -q "name: custom-secobserve-frontend" "$test_dir/ha.yaml"
grep -q "type: Recreate" "$test_dir/ha.yaml"
grep -q 'name: "custom-secobserve-backend-svc"' "$test_dir/ha.yaml"
grep -q 'name: "custom-secobserve-frontend-svc"' "$test_dir/ha.yaml"
# the single-Pod workload is rendered for the single architecture only, the Huey PVC also needs the SQLite engine
grep -q "# Source: secobserve/templates/statefulset.yaml" "$test_dir/default.yaml"
if grep -q "# Source: secobserve/templates/pvc.yaml" "$test_dir/default.yaml"; then
    echo "Expected no Huey PVC with the default PostgreSQL engine" >&2
    exit 1
fi
helm template custom "$chart_dir" --namespace secobserve \
    --set database.engine=django.db.backends.sqlite3 >"$test_dir/sqlite.yaml"
grep -q "# Source: secobserve/templates/pvc.yaml" "$test_dir/sqlite.yaml"
if grep -q "# Source: secobserve/templates/statefulset.yaml" "$test_dir/ha.yaml"; then
    echo "Expected no SecObserve StatefulSet in the ha architecture" >&2
    exit 1
fi
if grep -q "# Source: secobserve/templates/pvc.yaml" "$test_dir/ha.yaml"; then
    echo "Expected no Huey PVC in the ha architecture" >&2
    exit 1
fi

if helm template custom "$chart_dir" --set replicaCount=2 >"$test_dir/invalid-replicas.yaml" 2>&1; then
    echo "Expected replicaCount=2 to fail schema validation" >&2
    exit 1
fi

if helm template custom "$chart_dir" --set architecture=multi >"$test_dir/invalid-architecture.yaml" 2>&1; then
    echo "Expected an unknown architecture to fail schema validation" >&2
    exit 1
fi

if helm template custom "$chart_dir" --set architecture=ha --set backend.background.replicaCount=2 \
    >"$test_dir/invalid-background-replicas.yaml" 2>&1; then
    echo "Expected backend.background.replicaCount=2 to fail schema validation" >&2
    exit 1
fi

if helm template custom "$chart_dir" --set postgresql.enabled=false >"$test_dir/missing-external-database.yaml" 2>&1; then
    echo "Expected an external database without host and password Secret to fail" >&2
    exit 1
fi

helm unittest "$chart_dir"
