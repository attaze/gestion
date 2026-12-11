#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -x ".venv/bin/python" ]; then
    echo "============================================================"
    echo "  [ERREUR] Installation incomplète"
    echo "============================================================"
    echo
    echo "L'environnement virtuel (.venv) est introuvable."
    echo "Lancez d'abord : ./install.sh"
    exit 1
fi

if [ ! -f ".env" ]; then
    echo "============================================================"
    echo "  [ERREUR] Fichier .env introuvable"
    echo "============================================================"
    echo
    echo "Lancez d'abord ./install.sh (ou copiez .env.example vers .env)"
    echo "et renseignez votre clé GEMINI_API_KEY."
    exit 1
fi

echo "Démarrage de QCM Overlay Assistant..."
echo "(Appuyez sur Alt+X ou Ctrl+C pour quitter.)"
echo

exec ".venv/bin/python" main.py
