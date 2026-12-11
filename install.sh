#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

echo "============================================================"
echo "  Installation - QCM Overlay Assistant (macOS / Linux)"
echo "============================================================"
echo

# 1. Vérifier que Python 3.10+ est installé
PYTHON_BIN=""
for candidate in python3 python; do
    if command -v "$candidate" >/dev/null 2>&1; then
        if "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
            PYTHON_BIN="$candidate"
            break
        fi
    fi
done

if [ -z "$PYTHON_BIN" ]; then
    echo "[ERREUR] Python 3.10 ou supérieur est introuvable."
    echo
    echo "Installez Python 3.10+ :"
    echo "  - macOS (Homebrew) : brew install python"
    echo "  - Site officiel    : https://www.python.org/downloads/"
    exit 1
fi

echo "[OK] $($PYTHON_BIN --version) détecté."

# 2. Créer l'environnement virtuel .venv
if [ ! -x ".venv/bin/python" ]; then
    echo
    echo "[1/3] Création de l'environnement virtuel (.venv)..."
    "$PYTHON_BIN" -m venv .venv
else
    echo "[1/3] Environnement virtuel .venv déjà présent."
fi

# 3. Installer les dépendances
echo
echo "[2/3] Installation des dépendances Python..."
".venv/bin/pip" install -r requirements.txt

# 4. Préparer le fichier .env
echo
if [ ! -f ".env" ]; then
    echo "[3/3] Création du fichier .env à partir de .env.example..."
    cp ".env.example" ".env"
    echo
    echo "============================================================"
    echo "  Installation terminée !"
    echo "============================================================"
    echo
    echo "Étape suivante :"
    echo "  1. Ouvrez le fichier .env et collez votre clé après GEMINI_API_KEY="
    echo "  2. Enregistrez puis lancez : ./start.sh"
    echo

    if [ "$(uname -s)" = "Darwin" ] && command -v open >/dev/null 2>&1; then
        open -e ".env" >/dev/null 2>&1 || true
    fi
else
    echo "[3/3] Le fichier .env existe déjà (conservé tel quel)."
    echo
    echo "============================================================"
    echo "  Installation terminée !"
    echo "============================================================"
    echo
    echo "Lancez l'application avec : ./start.sh"
fi
