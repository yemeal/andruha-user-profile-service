# Publish exactly the platform manifest that passed both image jobs.
source scripts/ci/evidence.sh
require_current_push
# A partial re-run cannot inherit successful gates from a previous attempt.
gh api "$api/runs/$GITHUB_RUN_ID/attempts/$GITHUB_RUN_ATTEMPT/jobs?per_page=100" |
    jq -e --argjson attempt "$GITHUB_RUN_ATTEMPT" '
        [.jobs[] | select(.conclusion == "success" and .run_attempt == $attempt)] |
        length == 15' >/dev/null
docker image load --input "$RUNNER_TEMP/image/runtime-image.tar"
digest=$(platform_digest "$IMAGE_NAME")
test "$digest" = "$EXPECTED_DIGEST"
ref="$package@$digest"
if [[ -z $REUSED_IMAGE ]]; then
    tag="$package:ci-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
    docker image tag "$IMAGE_NAME" "$tag"
    docker image push --platform linux/amd64 "$tag"
    registry_digest=$(docker buildx imagetools inspect "$tag" --format '{{json .Manifest}}' | jq -er .digest)
    test "$registry_digest" = "$digest"
else
    test "$ref" = "$REUSED_IMAGE"
fi
echo "image=$ref" >> "$GITHUB_OUTPUT"
