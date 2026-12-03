#!/usr/bin/env bash

set -e

cd "$(dirname "$0")"

export HYPERVISOR=libvirt

echo "Starting VM Manager with LibvirtHypervisor..."

python3 -m uvicorn main:app \
    --host 127.0.0.1 \
    --port 8000