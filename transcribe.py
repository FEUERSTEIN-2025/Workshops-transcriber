#!/usr/bin/env python3
"""
Transcrit des photos de workshops avec l'API OpenAI.
Pour chaque photo : un fichier JSON + une illustration PNG recadrée.
"""

import base64
import io
import json
import mimetypes
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI
from PIL import Image, ImageOps

load_dotenv()

INPUT_DIR = Path(os.getenv("INPUT_DIR", "photos"))
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "output"))
MODEL = os.getenv("OPENAI_MODEL", "gpt-6-sol")
MAX_IMAGE_SIDE = int(os.getenv("MAX_IMAGE_SIDE", "2200"))
JPEG_QUALITY = int(os.getenv("JPEG_QUALITY", "90"))

TEXT_FIELDS = [
    "title",
    "objective",
    "goal",
    "instructions",
    "variants",
    "observation",
]
INTEGER_FIELDS = [
    "player_count_team_a",
    "player_count_team_b",
    "jokers_count",
    "goalkeepers_count",
]
NUMBER_FIELDS = ["field_length", "field_width", "default_duration"]

SCHEMA_PROPERTIES = {
    "title": {"type": ["string", "null"]},
    "objective": {"type": ["string", "null"]},
    "goal": {"type": ["string", "null"]},
    "instructions": {"type": ["string", "null"]},
    "variants": {"type": ["string", "null"]},
    "observation": {"type": ["string", "null"]},
    "player_count_team_a": {"type": ["integer", "null"]},
    "player_count_team_b": {"type": ["integer", "null"]},
    "jokers_count": {"type": ["integer", "null"]},
    "goalkeepers_count": {"type": ["integer", "null"]},
    "field_length": {"type": ["number", "null"]},
    "field_width": {"type": ["number", "null"]},
    "default_duration": {"type": ["number", "null"]},
    "illustration_bbox": {
        "type": ["object", "null"],
        "properties": {
            "x": {"type": "number", "minimum": 0, "maximum": 1000},
            "y": {"type": "number", "minimum": 0, "maximum": 1000},
            "width": {"type": "number", "exclusiveMinimum": 0, "maximum": 1000},
            "height": {"type": "number", "exclusiveMinimum": 0, "maximum": 1000},
        },
        "required": ["x", "y", "width", "height"],
        "additionalProperties": False,
    },
}

SCHEMA = {
    "type": "object",
    "properties": SCHEMA_PROPERTIES,
    "required": list(SCHEMA_PROPERTIES.keys()),
    "additionalProperties": False,
}

PROMPT = """
Tu es chargé de transcrire fidèlement une fiche d'exercice sportif (football)
photographiée dans un livre.

La photographie contient à la fois du texte et généralement un schéma/une
illustration. Extrais les informations suivantes :

- title (title)
- objective (objectif pédagogique)
- goal (but de l'exercice / Critère de réalisation)
- instructions (Consignes)
- variants (Variantes)
- observation (Critères d'observation/de réalisation)
- player_count_team_a (nombre de joueurs dans l'équipe A)
- player_count_team_b (nombre de joueurs dans l'équipe B)
- jokers_count (Nombre de jockers)
- goalkeepers_count (Nombre de gardiens de but)
- field_length (Longueur du terrain)
- field_width (Largeur du terrain)
- default_duration (Durée du jeu)

Règles impératives :
1. Transcris le contenu dans la langue originale de la page. Ne traduis pas.
2. Ne complète pas et n'invente pas les informations manquantes : utilise null.
3. Distingue objective qui est l'objectif pédagogique et goal qui est le but de l'exercice (comment sont décomptés le points, le(s) gagnant(s), critères de temps, de distance ou autres critères de réussite mesurables).
   Si la page ne permet pas de les distinguer, ne fabrique pas un second champ.
4. Conserve les consignes, variantes et critères d'observations aussi complètement que
   possible, avec des retours à la ligne si nécessaire.
5. Les nombres de joueurs, jokers (appuis ou autres joueurs participant à l'exercice mais non intégré à l'une des 2 équipes) et gardiens doivent être des nombres entiers.
   Ne déduis pas le nombre de participants à partir d'un dessin simplement
   illustratif. Utilise le schéma seulement si les symboles représentent
   clairement et sans ambiguïté les participants réels de l'exercice.
6. field_length et field_width sont exprimés en mètres. Ne convertis que si
   l'unité d'origine est explicite. Si la dimension est absente ou ambiguë,
   utilise null.
7. default_duration est exprimé en minutes. Ne convertis que si la durée
   d'origine est explicite.
8. N'inclus pas dans les champs textuels les éléments de mise en page sans
   rapport avec l'exercice.

Pour illustration_bbox, indique le rectangle qui contient l'illustration ou le
schéma de l'exercice, et uniquement celui-ci autant que possible. Exclue les
paragraphes de texte, titres, en-têtes et pieds de page. Garde les annotations,
joueurs, plots, flèches, ballons et éléments tactiques qui font partie du schéma.
Si aucun schéma/illustration n'est présent, retourne null.

Coordonnées de illustration_bbox :
- repère normalisé de 0 à 1000 sur toute l'image ;
- x et y désignent le coin supérieur gauche ;
- width et height désignent la largeur et la hauteur ;
- le rectangle doit rester à l'intérieur de l'image.
"""

def prepare_image(path: Path):
    """Charge l'image, applique l'orientation EXIF et prépare les octets envoyés."""
    with Image.open(path) as original:
        image = ImageOps.exif_transpose(original).convert("RGB")

    # Le modèle reçoit une version réduite, mais le recadrage sera fait sur
    # l'image originale orientée pour conserver sa résolution.
    sent_image = image.copy()
    sent_image.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE))

    buffer = io.BytesIO()
    sent_image.save(buffer, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    data_url = f"data:image/jpeg;base64,{encoded}"
    return image, data_url


def transcribe_image(client: OpenAI, image_data_url: str) -> dict:
    response = client.responses.create(
        model=MODEL,
        input=[
            {
                "role": "user",
                "content": [
                    {"type": "input_text", "text": PROMPT},
                    {
                        "type": "input_image",
                        "image_url": image_data_url,
                        "detail": "high",
                    },
                ],
            }
        ],
        text={
            "format": {
                "type": "json_schema",
                "name": "sportplanner_workshop",
                "strict": True,
                "schema": SCHEMA,
            }
        },
    )

    if not response.output_text:
        raise RuntimeError("L'API n'a retourné aucun contenu textuel.")

    return json.loads(response.output_text)


def crop_illustration(image: Image.Image, bbox):
    """Recadre une bbox normalisée sur 1000."""
    if bbox is None:
        return None

    x = bbox["x"] / 1000
    y = bbox["y"] / 1000
    w = bbox["width"] / 1000
    h = bbox["height"] / 1000

    left = max(0, min(image.width - 1, round(x * image.width)))
    top = max(0, min(image.height - 1, round(y * image.height)))
    right = max(left + 1, min(image.width, round((x + w) * image.width)))
    bottom = max(top + 1, min(image.height, round((y + h) * image.height)))

    return image.crop((left, top, right, bottom))


def display_workshop(data: dict):
    print("\n" + "=" * 65)
    for key in TEXT_FIELDS + INTEGER_FIELDS + NUMBER_FIELDS:
        value = data.get(key)
        print(f"{key:24}: {value if value is not None else '—'}")
    print("=" * 65)


def edit_workshop(data: dict):
    print("\nModification : saisis le nom du champ à modifier.")
    print("Champs disponibles : " + ", ".join(TEXT_FIELDS + INTEGER_FIELDS + NUMBER_FIELDS))
    print("Saisis Entrée pour terminer.")
    while True:
        key = input("\nChamp : ").strip()
        if not key:
            break
        if key not in TEXT_FIELDS + INTEGER_FIELDS + NUMBER_FIELDS:
            print("Champ inconnu.")
            continue

        current = data.get(key)
        raw = input(f"Nouvelle valeur (actuelle : {current!r}, 'null' pour effacer) : ").strip()
        if raw == "":
            continue
        if raw.lower() == "null":
            data[key] = None
        elif key in INTEGER_FIELDS:
            try:
                data[key] = int(raw)
            except ValueError:
                print("Il faut un nombre entier.")
        elif key in NUMBER_FIELDS:
            try:
                data[key] = float(raw.replace(",", "."))
            except ValueError:
                print("Il faut un nombre.")
        else:
            data[key] = raw


def edit_bbox():
    print("\nRecadrage manuel : coordonnées entre 0 et 1000.")
    try:
        x = float(input("x (gauche) : "))
        y = float(input("y (haut) : "))
        w = float(input("width : "))
        h = float(input("height : "))
        if min(x, y, w, h) < 0 or w <= 0 or h <= 0 or x + w > 1000 or y + h > 1000:
            raise ValueError
        return {"x": x, "y": y, "width": w, "height": h}
    except ValueError:
        print("Coordonnées invalides ; ancien recadrage conservé.")
        return None


def process_one(client: OpenAI, photo_path: Path):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = OUTPUT_DIR / f"{photo_path.stem}.json"
    image_path = OUTPUT_DIR / f"{photo_path.stem}.png"

    no_illustration_marker = OUTPUT_DIR / f"{photo_path.stem}.no_illustration"
    if json_path.exists() and (image_path.exists() or no_illustration_marker.exists()):
        print(f"\nDéjà traité, ignoré : {photo_path.name}")
        return

    print(f"\nAnalyse de : {photo_path.name}")
    original_image, data_url = prepare_image(photo_path)
    data = transcribe_image(client, data_url)

    bbox = data.pop("illustration_bbox", None)
    crop = crop_illustration(original_image, bbox)

    while True:
        display_workshop(data)
        if crop is not None:
            print(f"Illustration détectée : {crop.width} × {crop.height} px")
            crop.show(title=f"Illustration - {photo_path.name}")
        else:
            print("Aucune illustration détectée par le modèle.")

        print("\n[A] Accepter et enregistrer")
        print("[M] Modifier les champs JSON")
        print("[R] Refaire le recadrage")
        print("[S] Ignorer cette photo")
        print("[Q] Quitter")
        choice = input("Choix : ").strip().lower()

        if choice == "a":
            with json_path.open("w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            if crop is not None:
                crop.save(image_path, format="PNG")
                no_illustration_marker.unlink(missing_ok=True)
            else:
                no_illustration_marker.touch()
            print(f"Enregistré : {json_path}")
            if crop is not None:
                print(f"Enregistré : {image_path}")
            else:
                print("Pas de PNG créé : aucune illustration détectée.")
            return

        if choice == "m":
            edit_workshop(data)
        elif choice == "r":
            new_bbox = edit_bbox()
            if new_bbox is not None:
                bbox = new_bbox
                crop = crop_illustration(original_image, bbox)
        elif choice == "s":
            print("Photo ignorée.")
            return
        elif choice == "q":
            print("Arrêt demandé.")
            raise SystemExit(0)
        else:
            print("Choix non reconnu.")


def main():
    if not os.getenv("OPENAI_API_KEY"):
        print("Erreur : OPENAI_API_KEY est absent du fichier .env.")
        sys.exit(1)

    if not INPUT_DIR.exists():
        print(f"Le dossier d'entrée n'existe pas : {INPUT_DIR}")
        sys.exit(1)

    extensions = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"}
    photos = sorted(
        p for p in INPUT_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in extensions
    )

    if not photos:
        print(f"Aucune photo trouvée dans {INPUT_DIR.resolve()}")
        return

    client = OpenAI()
    print(f"{len(photos)} photo(s) trouvée(s). Modèle : {MODEL}")

    for index, photo in enumerate(photos, start=1):
        print(f"\n--- Workshop {index}/{len(photos)} ---")
        try:
            process_one(client, photo)
        except KeyboardInterrupt:
            print("\nInterruption clavier. Les fichiers déjà enregistrés sont conservés.")
            break
        except SystemExit:
            raise
        except Exception as exc:
            print(f"Erreur pour {photo.name} : {exc}")
            retry = input("Continuer avec la photo suivante ? [o/N] : ").strip().lower()
            if retry != "o":
                break

    print("\nTraitement terminé.")


if __name__ == "__main__":
    main()
