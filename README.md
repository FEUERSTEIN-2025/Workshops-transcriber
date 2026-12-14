Sportplanner Workshop Transcriber

1. Installer Python 3.
2. Créer un environnement virtuel : python -m venv .venv
3. L'activer, puis installer : pip install -r requirements.txt
4. Copier .env.example vers .env et renseigner OPENAI_API_KEY.
5. Placer les photos dans le dossier photos/.
6. Lancer : python transcribe.py

Chaque photo produit un .json et, si un schéma est détecté, un .png.
Le script saute les photos déjà entièrement traitées.
