#!/bin/bash
export HF_HOME=/dev/shm/hf HF_HUB_DISABLE_XET=1 UV_CACHE_DIR=/dev/shm/uv
nproc; free -g
uv run -q --with torch --with 'transformers>=5' --with peft --with accelerate --with pillow --with torchvision --index https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match python3 gen.py "$@"
df -h / /dev/shm
