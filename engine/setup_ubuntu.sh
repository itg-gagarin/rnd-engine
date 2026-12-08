#!/bin/bash
# One-time setup on Ubuntu 22.04/24.04 or WSL2 Ubuntu on Windows. Installs LibreOffice (Calc), builds LibreDWG 0.13.3 into ~/libredwg,
# and installs the Python packages. Afterwards put  LIBREDWG_HOME=$HOME/libredwg  in your .env (see ../.env.example).
set -e
sudo apt-get update
sudo apt-get install -y python3 python3-pip python3-venv libreoffice-calc git build-essential cmake
if [ ! -x "$HOME/libredwg/bin/dwgread" ]; then
  tmp=$(mktemp -d); git clone --depth 1 --branch 0.13.3 https://github.com/LibreDWG/libredwg.git "$tmp/src"
  (cd "$tmp/src" && git submodule update --init --depth 1 jsmn && mkdir -p b && cd b && cmake .. -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$HOME/libredwg" && make -j"$(nproc)" && make install)
fi
python3 -m venv "$(dirname "$0")/.venv"
"$(dirname "$0")/.venv/bin/pip" install -r "$(dirname "$0")/requirements.txt"
echo "Done. Activate with: source $(dirname "$0")/.venv/bin/activate   and check with: python -m ladder.tune check-all"
