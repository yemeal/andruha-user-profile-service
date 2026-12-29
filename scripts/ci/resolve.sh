# Select a proven build for fresh scans and smoke only. This never approves CD.
source scripts/ci/evidence.sh
require_current_push
inputs=$RUNNER_TEMP/inputs.json
key=$(jq -er .build_inputs_sha256 "$inputs")
tree=$(git rev-parse 'HEAD^{tree}')
work=$(mktemp -d)
gh api "$api/workflows/ci.yml/runs?event=push&status=success&per_page=100" |
    jq -r --arg tree "$tree" --arg repo "$repo" '
        .workflow_runs[] | select(.head_repository.full_name == $repo and
        .head_commit.tree_id == $tree and (.head_branch == "dev" or .head_branch == "prod"))
        | .id' > "$work/runs"

while read -r id; do
    run=$work/run.json
    gh api "$api/runs/$id" > "$run"
    jq -e --arg tree "$tree" '.head_commit.tree_id == $tree and .status == "completed"
        and .conclusion == "success" and .event == "push"' "$run" >/dev/null
    attempt=$(jq -er .run_attempt "$run")
    name="service-build-$key-$attempt"
    gh api "$api/runs/$id/artifacts?name=$name&per_page=100" > "$work/artifacts"
    count=$(jq --arg name "$name" '[.artifacts[] | select(.name == $name and .expired == false)] | length' "$work/artifacts")
    if [[ $count == 0 ]]; then continue; fi
    test "$count" = 1
    check_attempt "$id" "$attempt"
    gh api "$api/runs/$id/attempts/$attempt/jobs?per_page=100" |
        jq -e --argjson attempt "$attempt" '
            [.jobs[] | select(.name == "Attest pilot evidence" and
             .run_attempt == $attempt and .conclusion == "success")] | length == 1' >/dev/null
    branch=$(jq -er .head_branch "$run")
    sha=$(jq -er .head_sha "$run")
    [[ $branch =~ ^(dev|prod)$ && $sha =~ ^[0-9a-f]{40}$ ]]
    gh api "repos/$repo/compare/$sha...$branch" --jq .status | grep -Exq 'ahead|identical'

    gh run download "$id" -R "$repo" --name "$name" --dir "$work/artifact"
    doc=$work/artifact/service-build.json
    gh attestation verify "$doc" -R "$repo" --deny-self-hosted-runners \
        --signer-workflow "$repo/.github/workflows/ci.yml" --source-digest "$sha" \
        --source-ref "refs/heads/$branch" --format json |
        jq -e --arg url "https://github.com/$repo/actions/runs/$id/attempts/$attempt" '
            any(.[]; .verificationResult.statement.predicate |
            .runDetails.metadata.invocationId == $url and
            .buildDefinition.internalParameters.github.event_name == "push")' >/dev/null
    origin=$(jq -ce .build_run "$doc")
    image=$(jq -er .image "$doc")
    make_document "$run" "$origin" "$image" "$inputs" > "$work/expected.json"
    cmp "$work/expected.json" "$doc"
    docker pull --platform linux/amd64 "$image"
    test "$(platform_digest "$image")" = "${image##*@}"
    docker tag "$image" "$IMAGE_NAME"
    printf 'image=%s\norigin=%s\n' "$image" "$origin" >> "$GITHUB_OUTPUT"
    echo "Reusing checked platform image $image from run $id, attempt $attempt" >> "$GITHUB_STEP_SUMMARY"
    exit 0
done < "$work/runs"
echo "No signed build for $key. Building once for this push." >> "$GITHUB_STEP_SUMMARY"
