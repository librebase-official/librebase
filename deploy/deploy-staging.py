#!/usr/bin/env python3
"""Deploy staging environment for Librebase.

Deploys a full staging stack (lidb + KMS + admin-api + studio) on the VPS
alongside production, on separate ports with isolated data.

Usage:
    python3 deploy/deploy-staging.py [--rebuild]

Set STAGING_SSH_KEY / STAGING_SSH_USER / STAGING_SSH_HOST env vars, or it
defaults to the librebase-vps SSH alias.

The VPS must have ``/opt/librebase-admin-staging/.env.staging`` (see
deploy/compose/.env.staging.example) with secrets — nothing sensitive is
embedded in this script.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
VPS = os.environ.get("STAGING_SSH_HOST", "librebase-vps")
ADMIN = "/opt/librebase-admin-staging"
STUDIO = "/opt/librebase-staging"
LIDB_BUILD = "/opt/librebase-staging-lidb-build"

STAGING_COMPOSE = """
version: "3.9"

services:
  staging-lidb:
    build:
      context: /opt/librebase-staging-lidb-build
      dockerfile: deploy/docker/lidb-runtime/Dockerfile.prod
    container_name: librebase-staging-lidb
    restart: unless-stopped
    environment:
      APP_NAME: admin-meta
      LI_DATA_DIR: /data
      LIDB_RUNTIME_MODE: production
      LIBREBASE_API_PORT: "54320"
    volumes:
      - librebase-staging-lidb-data:/data
    healthcheck:
      test: ["CMD", "python3", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:54320/health')"]
      interval: 15s
      timeout: 5s
      retries: 5
    networks:
      - librebase-net

  staging-kms:
    build:
      context: /opt/librebase-admin-staging
      dockerfile: kms/Dockerfile
    container_name: librebase-staging-kms
    restart: unless-stopped
    env_file:
      - .env.staging
    environment:
      LIBREBASE_KMS_BIND: 0.0.0.0
      LIBREBASE_KMS_PORT: 54340
      LIBREBASE_KMS_DB_PATH: /data/kms.db
    volumes:
      - librebase-staging-kms-data:/data
    networks:
      - librebase-net

  staging-admin:
    build:
      context: /opt/librebase-admin-staging
      dockerfile: Dockerfile
    container_name: librebase_staging_admin
    restart: unless-stopped
    ports:
      - "127.0.0.1:54331:54330"
    env_file:
      - .env.staging
    environment:
      LIBREBASE_ADMIN_BIND: 0.0.0.0
      LIBREBASE_ADMIN_PORT: 54330
      LIBREBASE_LIDB_URL: http://staging-lidb:54320
      LIBREBASE_CONSOLE_URL: https://app-stage.librebase.xyz
      LIBREBASE_KMS_URL: http://staging-kms:54340
      LIBREBASE_HETZNER_SSH_KEY_ID: ""
      LIBREBASE_HETZNER_IMAGE_ID: ""
      LIBREBASE_HETZNER_SERVER_TYPE: cx23
    depends_on:
      staging-lidb:
        condition: service_healthy
      staging-kms:
        condition: service_started
    healthcheck:
      test: ["CMD", "wget", "-qO-", "http://127.0.0.1:54330/health"]
      interval: 30s
      timeout: 3s
      retries: 3
    networks:
      - librebase-net

  staging-web:
    build:
      context: /opt/librebase-staging
      dockerfile: Dockerfile
      args:
        NEXT_PUBLIC_SITE_URL: https://app-stage.librebase.xyz
    container_name: librebase_staging_web
    restart: unless-stopped
    ports:
      - "127.0.0.1:3007:3005"
    env_file:
      - .env.staging
    environment:
      NODE_ENV: production
      PORT: 3005
      LIBREBASE_ADMIN_URL: http://staging-admin:54330
    depends_on:
      staging-admin:
        condition: service_healthy
    mem_limit: 384m
    networks:
      - librebase-net

networks:
  librebase-net:
    external: true

volumes:
  librebase-staging-lidb-data:
  librebase-staging-kms-data:
"""


def local(cmd: list[str]) -> str:
    import subprocess

    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120, cwd=REPO_ROOT)
    if r.returncode != 0:
        sys.stderr.write(r.stderr)
        raise SystemExit(f"Local command failed: {' '.join(cmd)}")
    return r.stdout.strip()


def run(ssh: str, cmd: str) -> str:
    import subprocess

    r = subprocess.run(
        ["ssh", "-o", "ConnectTimeout=10", ssh, cmd],
        capture_output=True,
        text=True,
        timeout=600,
    )
    if r.returncode != 0:
        sys.stderr.write(r.stderr)
        raise SystemExit(f"Remote command failed: {cmd}")
    return r.stdout


def main():
    rebuild = "--rebuild" in sys.argv
    print("=== Sync staging admin-api source ===")
    run(VPS, f"mkdir -p {ADMIN}")
    os.system(
        f"rsync -az --delete --exclude='__pycache__' --exclude='._*'"
        f" {REPO_ROOT}/admin-api/ {VPS}:{ADMIN}/"
    )
    os.system(
        f"rsync -az --exclude='__pycache__' --exclude='._*'"
        f" {REPO_ROOT}/kms/ {VPS}:{ADMIN}/kms/"
    )
    os.system(
        f"rsync -az --exclude='__pycache__' --exclude='._*'"
        f" {REPO_ROOT}/host-agent/ {VPS}:{ADMIN}/host-agent/"
    )

    print("=== Sync lidb runtime build context ===")
    run(VPS, f"mkdir -p {LIDB_BUILD}")
    os.system(
        f"rsync -az --exclude='__pycache__' --exclude='._*' --exclude='.git' "
        f"--exclude='node_modules' --exclude='data-studio-ui/.next' "
        f"{REPO_ROOT}/deploy/docker/lidb-runtime/ {VPS}:{LIDB_BUILD}/deploy/docker/lidb-runtime/"
    )
    os.system(
        f"rsync -az --exclude='__pycache__' --exclude='._*' "
        f"{REPO_ROOT}/scripts/ {VPS}:{LIDB_BUILD}/scripts/"
    )
    print("=== Checkout pinned lidb for runtime image ===")
    lidb_pin = os.environ.get("LIDB_PIN", "").strip() or local(
        ["python3", str(REPO_ROOT / "scripts" / "resolve-li-ci-pin.py"), "lidb"]
    )
    if len(lidb_pin) != 40:
        raise SystemExit(f"Invalid lidb pin {lidb_pin!r}; set LIDB_PIN to a 40-char SHA")
    run(
        VPS,
        f"bash {LIDB_BUILD}/scripts/checkout-li-gitlab.sh lidb {lidb_pin} {LIDB_BUILD}/lidb",
    )

    print("=== Sync staging studio source ===")
    run(VPS, f"mkdir -p {STUDIO}")
    os.system(
        f"rsync -az --delete --exclude=node_modules --exclude=.next --exclude=.git"
        f" --exclude=.env --exclude='._*' --exclude=__pycache__"
        f" {REPO_ROOT}/data-studio-ui/ {VPS}:{STUDIO}/"
    )

    hetzner_env = REPO_ROOT / "deploy" / "compose" / ".env.hetzner"
    if hetzner_env.is_file():
        print("=== Sync .env.hetzner ===")
        os.system(f"rsync -az {hetzner_env} {VPS}:{ADMIN}/.env.hetzner")
    else:
        print("WARN: .env.hetzner not found — Hetzner provisioning disabled")

    staging_env = REPO_ROOT / "deploy" / "compose" / ".env.staging"
    if staging_env.is_file():
        print("=== Sync .env.staging (secrets) ===")
        os.system(f"rsync -az {staging_env} {VPS}:{ADMIN}/.env.staging")
    else:
        print(
            "WARN: deploy/compose/.env.staging not found locally — "
            f"ensure {ADMIN}/.env.staging exists on the VPS "
            "(copy from deploy/compose/.env.staging.example)"
        )

    print("=== Write staging compose file ===")
    run(
        VPS,
        f"cat > {ADMIN}/docker-compose.staging.yml << 'STAGINGEOF'\n{STAGING_COMPOSE}\nSTAGINGEOF",
    )

    print("=== Build staging images ===")
    if rebuild:
        run(VPS, f"cd {ADMIN} && podman compose -f docker-compose.staging.yml build --no-cache")
    else:
        run(VPS, f"cd {ADMIN} && podman compose -f docker-compose.staging.yml build")

    print("=== Deploy staging stack ===")
    run(
        VPS,
        f"cd {ADMIN} && podman compose -f docker-compose.staging.yml "
        f"up -d --force-recreate && "
        f"podman compose -f docker-compose.staging.yml ps",
    )
    print("\n=== Staging stack deployed ===")
    print("  Staging studio:   https://app-stage.librebase.xyz")
    print("  Staging admin:    http://127.0.0.1:54331 (internal)")
    print("  Staging lidb:     http://staging-lidb:54320 (librebase-net; admin via LIBREBASE_LIDB_URL)")


if __name__ == "__main__":
    main()