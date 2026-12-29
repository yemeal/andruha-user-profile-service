# Resolve Bake once. Both the fingerprint and the build consume this exact target.
set -Eeuo pipefail

export PROFILE_PYTHON_IMAGE=docker.io/library/python:3.14-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85
export PROFILE_UV_IMAGE=ghcr.io/astral-sh/uv:0.12.17@sha256:10787c682e4184e4f290de1171fd4703dc63de99221f10fe1c99002ce7fa9acc
docker buildx bake -f compose.build.yml \
    --set user-profile-service.platform=linux/amd64 \
    --set user-profile-service.args.DEBIAN_SNAPSHOT=20261228T000000Z \
    --set user-profile-service.args.BUILDKIT_SYNTAX=docker/dockerfile:1@sha256:572cebbc2b15e6f84c077742952674889cb63cd5e9b80abdffcbe587b6f19183 \
    --set user-profile-service.labels.org.opencontainers.image.source=https://github.com/yemeal/andruha-user-profile-service \
    --print user-profile-service
