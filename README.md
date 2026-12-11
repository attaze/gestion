# QCM Overlay Assistant

![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Plateformes](https://img.shields.io/badge/Plateformes-Windows%20%7C%20macOS-0078D6)
![Gemini](https://img.shields.io/badge/Google%20Gemini-gemini--3.5--flash--lite-4285F4?logo=googlegemini&logoColor=white)
![Licence MIT](https://img.shields.io/badge/Licence-MIT-2EA44F)

Assistant de bureau léger en **overlay transparent** qui analyse l'écran à la demande via l'API **Google Gemini** (`gemini-3.5-flash-lite`) et affiche une réponse ultra-concise dans le coin inférieur droit — **sans jamais voler le focus** à la fenêtre active et sans écrire aucun fichier image sur le disque.

---

## Fonctionnalités

- **Overlay discret et click-through** : fenêtre sans bordure (`PyQt6`), fond noir semi-transparent, toujours au premier plan, qui laisse passer tous les clics souris et ne prend jamais le focus.
- **Exclusion des captures d'écran** : `SetWindowDisplayAffinity` (`WDA_EXCLUDEFROMCAPTURE`) sur Windows 10 (2004+)/11 et `NSWindowSharingNone` sur macOS.
- **Capture 100 % en mémoire** : capture instantanée de l'écran principal via `mss` + compression JPEG avec `Pillow` dans un tampon mémoire (`io.BytesIO`).
- **Réponses asynchrones non bloquantes** : requêtes API exécutées dans un `QThread` avec indicateur discret (`...`) et effacement automatique après 12 secondes.
- **Raccourcis clavier globaux** : déclenchement, masquage instantané et fermeture propre en arrière-plan via `pynput`.

---

## Prérequis

1. **Python 3.10 ou supérieur** — [Télécharger Python](https://www.python.org/downloads/)
   *(Sous Windows, pensez à cocher **"Add python.exe to PATH"** lors de l'installation.)*
2. **Une clé API Google Gemini** (gratuite via Google AI Studio) :
   1. Ouvrez [Google AI Studio — API Keys](https://aistudio.google.com/apikey).
   2. Connectez-vous avec votre compte Google et cliquez sur **Create API key**.
   3. Copiez la clé générée (vous la collerez dans le fichier `.env`).

---

## Installation ultra-simple (recommandée)

### 1. Télécharger le projet

Téléchargez le dépôt en ZIP (**Code → Download ZIP**, puis extrayez-le) ou clonez-le :

```bash
git clone https://github.com/<votre-utilisateur>/<votre-depot>.git
cd <votre-depot>
```

---

### 2. Installation et lancement sous Windows (en 1 clic)

Aucune commande PowerShell ni configuration `ExecutionPolicy` n'est nécessaire :

1. Double-cliquez sur **`install.bat`** :
   - vérifie la présence de Python 3.10+,
   - crée l'environnement virtuel `.venv` et installe les dépendances,
   - crée votre fichier `.env` et l'ouvre automatiquement dans le Bloc-notes.
2. Dans le Bloc-notes, collez votre clé après `GEMINI_API_KEY=`, enregistrez (`Ctrl + S`) puis fermez.
3. Double-cliquez sur **`start.bat`** pour lancer l'application.

---

### 3. Installation et lancement sous macOS / Linux

Ouvrez un **Terminal** dans le dossier du projet, rendez les scripts exécutables puis lancez l'installation :

```bash
chmod +x install.sh start.sh
./install.sh
```

Renseignez votre clé `GEMINI_API_KEY` dans le fichier `.env` qui vient d'être créé, puis démarrez l'application :

```bash
./start.sh
```

> **Permissions macOS requises**  
> Au premier lancement, autorisez votre terminal (ou Python) dans **Réglages Système → Confidentialité et sécurité** :
> - **Enregistrement de l'écran** *(capture via `mss`)*
> - **Surveillance de l'entrée** et **Accessibilité** *(raccourcis globaux via `pynput`)*

---

<details>
<summary><strong>Installation manuelle en ligne de commande (optionnel)</strong></summary>

**Windows (PowerShell) :**

```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env
# Renseignez GEMINI_API_KEY dans .env puis lancez :
.\.venv\Scripts\python.exe main.py
```

**macOS / Linux :**

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
# Renseignez GEMINI_API_KEY dans .env puis lancez :
.venv/bin/python main.py
```

</details>

---

## Raccourcis clavier globaux

| Raccourci par défaut | Action |
| --- | --- |
| `Alt + Q` | Capture l'écran principal en mémoire, affiche `...` puis la réponse concise de Gemini |
| `Alt + H` | Masque ou réaffiche instantanément l'overlay |
| `Alt + X` | Ferme proprement l'application |

> **Astuce clavier AZERTY (Windows)** : utilisez la touche **Alt gauche** (la touche droite correspond à `AltGr`).  
> **Astuce macOS** : si `Option + lettre` produit un caractère spécial sur votre clavier, vous pouvez choisir d'autres combinaisons dans `.env` (ex. `HOTKEY_CAPTURE=Ctrl+Shift+Q`).

---

## Configuration (`.env`)

Toutes les options peuvent être personnalisées dans votre fichier `.env` (basé sur [.env.example](.env.example)) :

| Variable | Défaut | Description |
| --- | --- | --- |
| `GEMINI_API_KEY` | *(vide)* | Clé API Google Gemini (**obligatoire**) |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Modèle Gemini appelé via `google-genai` |
| `OVERLAY_OPACITY` | `0.65` | Opacité du fond noir semi-transparent (`0.10` à `1.00`) |
| `AUTO_CLEAR_SECONDS` | `12` | Délai en secondes avant effacement automatique (`0` = manuel) |
| `OVERLAY_MARGIN` | `16` | Marge en pixels depuis le coin inférieur droit |
| `HOTKEY_CAPTURE` | `Alt+Q` | Raccourci de capture + analyse IA |
| `HOTKEY_TOGGLE` | `Alt+H` | Raccourci masquer / réafficher l'overlay |
| `HOTKEY_QUIT` | `Alt+X` | Raccourci de fermeture propre |
| `MONITOR_INDEX` | `1` | Écran capturé par `mss` (`1` = écran principal, `0` = tous les écrans) |
| `JPEG_QUALITY` | `85` | Qualité JPEG de la capture envoyée en mémoire (`30` à `95`) |
| `MAX_IMAGE_WIDTH` | `1920` | Largeur maximale avant envoi en pixels (`0` = sans redimensionnement) |
| `LOG_LEVEL` | `INFO` | Niveau de logs console (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |

---

## Structure du projet

```text
.
├── main.py            # Point d'entrée, chargement .env et orchestration PyQt6
├── overlay.py         # Fenêtre overlay PyQt6 anti-focus, click-through & exclusion capture
├── ai_client.py       # Capture écran en mémoire (mss + Pillow) et worker QThread Gemini
├── hotkeys.py         # Écoute globale des raccourcis clavier via pynput (thread séparé)
├── install.bat        # Script d'installation en 1 clic (Windows)
├── start.bat          # Script de lancement en 1 clic (Windows)
├── install.sh         # Script d'installation (macOS / Linux)
├── start.sh           # Script de lancement (macOS / Linux)
├── .env.example       # Modèle de configuration (sans clé API)
├── requirements.txt   # Dépendances Python
├── .gitignore         # Exclusion des secrets (.env), .venv et caches
├── LICENSE            # Licence MIT
└── README.md          # Documentation utilisateur
```

---

## Dépannage rapide

| Problème | Solution |
| --- | --- |
| **Python introuvable** sous Windows | Installez Python 3.10+ depuis [python.org](https://www.python.org/downloads/) en cochant **Add python.exe to PATH**, puis relancez `install.bat`. |
| **`Clé GEMINI_API_KEY manquante`** | Ouvrez `.env`, collez votre clé juste après `GEMINI_API_KEY=` (sans guillemets ni espaces) et enregistrez. |
| **`Erreur API : modèle indisponible`** | Vérifiez que `GEMINI_MODEL=gemini-3.5-flash-lite` (ou un modèle actif de votre compte Google AI Studio) est défini dans `.env`. |
| **Les raccourcis ne réagissent pas** | Sur Windows AZERTY, utilisez **Alt gauche**. Sur macOS, accordez les permissions *Surveillance de l'entrée* et *Accessibilité* puis redémarrez le terminal. |

---

## Licence

Ce projet est distribué sous licence **MIT** — voir le fichier [LICENSE](LICENSE) pour plus de détails.
