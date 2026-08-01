#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
  python -m venv .venv
fi

case "$(uname -s 2>/dev/null || echo "")" in
  MINGW*|MSYS*|CYGWIN*)
    ACTIVATE_SCRIPT=".venv/Scripts/activate"
    DATA_SEPARATOR=';'
    ;;
  *)
    ACTIVATE_SCRIPT=".venv/bin/activate"
    DATA_SEPARATOR=':'
    ;;
esac

if [ -f "$ACTIVATE_SCRIPT" ]; then
  source "$ACTIVATE_SCRIPT"
else
  echo "Could not find virtual environment activation script: $ACTIVATE_SCRIPT" >&2
  exit 1
fi

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "ExpenseMerger" --icon="merge_pdfs.ico" --add-data "merge_pdfs.ico${DATA_SEPARATOR}." "merge_pdfs.py"