#!/usr/bin/env bash
# Convenience wrapper for the kernel-stack UDP echo harness.
# Usage: sudo bash oneblock.sh [duration_s]
set -euo pipefail
cd "$(dirname "$0")"
exec bash drive.sh "${1:-30}"