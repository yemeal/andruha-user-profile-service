# Helpers for one protected push. Never source scripts from a downloaded artifact.
set -Eeuo pipefail

repo=yemeal/andruha-user-profile-service
package=ghcr.io/yemeal/andruha-ci-user-profile-service
api="repos/$repo/actions"
runtime=scripts/ci/runtime.py

check_attempt() {
    local id=$1 attempt=$2
    gh api "$api/runs/$id/attempts/$attempt/jobs?per_page=100" |
        jq -e --argjson id "$id" --argjson attempt "$attempt" '
            select(.total_count == (.jobs | length)) |
            {run_id:$id, attempt:$attempt, jobs}' |
        python "$runtime" check-jobs >/dev/null
}

# Recreate the document independently using GitHub data, not its claims.
make_document() {
    local run=$1 origin=$2 image=$3 inputs=$4
    jq -ne --slurpfile run "$run" --slurpfile inputs "$inputs" \
        --arg image "$image" --argjson origin "$origin" '
        {run:$run[0], source_tree:$run[0].head_commit.tree_id, image:$image,
         build_inputs_sha256:$inputs[0].build_inputs_sha256, build_run:$origin}' |
        python "$runtime" manifest |
        jq -Se --slurpfile inputs "$inputs" '. + {inputs:$inputs[0].inputs}'
}

require_current_push() {
    test "$GITHUB_REPOSITORY" = "$repo"
    test "$GITHUB_WORKFLOW_REF" = "$repo/.github/workflows/ci.yml@$GITHUB_REF"
    test "$GITHUB_EVENT_NAME" = push
    test "$GITHUB_REF_PROTECTED" = true
    [[ $GITHUB_REF =~ ^refs/heads/(dev|prod)$ ]]
    test "$(gh api "repos/$repo/git/ref/heads/$GITHUB_REF_NAME" --jq .object.sha)" = "$GITHUB_SHA"
}

platform_digest() {
    docker image inspect --platform linux/amd64 "$1" --format '{{json .Descriptor}}' |
        jq -er '.digest | select(test("^sha256:[0-9a-f]{64}$"))'
}
