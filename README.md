---
title: Reconciliation App
emoji: "🔄"
colorFrom: indigo
colorTo: blue
sdk: streamlit
app_file: app.py
pinned: false
license: mit
python_version: "3.12"
---

# Reconciliation App (Streamlit)

Application web locale pour rapprocher deux fichiers (CSV/XLSX) avec des clés de rapprochement personnalisées, normalisations et tolérances.

## Fonctionnalités
- Upload de deux fichiers (CSV/XLSX).
- Sélection multi-colonnes pour la clé côté A et côté B (mapping A->B).
- Normalisation optionnelle des colonnes de clé: trim, casse, suppression des accents, normalisation dates/nombres.
- Tolérances pour montants (absolue) et dates (± jours).
- Types de jointure: inner, left, right, outer.
- Résultats: appariés, non appariés A/B, vue complète.
- Export CSV/Excel (4 onglets). Export écarts si tolérances définies.

## Prérequis
- Python 3.10+
- Windows (testé) — fonctionne aussi sur macOS/Linux avec Python.

## Installation
```powershell
# Aller dans le dossier du projet
# PS: ne pas copier la ligne ci-dessous, ouvrez ce dossier comme espace de travail dans votre IDE

# (Optionnel) créer un environnement virtuel
python -m venv .venv
. .venv\Scripts\Activate.ps1

# Installer les dépendances
pip install -r requirements.txt
```

## Lancer l'application
```powershell
streamlit run app.py
```
Puis ouvrir le lien local indiqué (ex: http://localhost:8501).

## Déploiement sur Hugging Face Spaces
1. Crée un Space sur https://huggingface.co/spaces (New Space) et choisis "Streamlit".
2. Dans l’onglet Files, uploade ces fichiers: `app.py`, `utils.py`, `requirements.txt`, `runtime.txt`, `.streamlit/config.toml` (optionnel), `README.md`.
3. Le Space détectera `sdk: streamlit` et `app_file: app.py` (définis dans ce README) et construira automatiquement l’app avec Python 3.12.
4. Attends la fin du build, puis ouvre l’URL publique du Space.

## Utilisation
1. Importer Fichier A et Fichier B (CSV/XLSX). Si Excel, choisissez la feuille.
2. Indiquer le nombre de colonnes composant la clé et faire le mapping A->B.
3. (Optionnel) Choisir les types (numérique/date) pour les colonnes de clé et la casse texte.
4. (Optionnel) Définir les tolérances de montant et de date.
5. Choisir le type de rapprochement et cliquer "Lancer le rapprochement".
6. Consulter les onglets et exporter les résultats.

## Notes
- Les normalisations s'appliquent uniquement aux colonnes de clé avant le merge.
- Les tolérances n'influencent pas le merge; elles qualifient seulement les écarts (diffs) après appariement.
- Pour de très gros fichiers (> 500k lignes), préférez un échantillon ou une version backend (FastAPI) ultérieure.
