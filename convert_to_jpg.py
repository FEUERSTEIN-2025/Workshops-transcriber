
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Convertisseur d'images vers JPG
Formats pris en charge :
- ODG (LibreOffice Draw)
- PNG, WEBP, TIFF, BMP, GIF
- JPG / JPEG

Les originaux ne sont jamais modifiés.
"""

import subprocess
import tempfile
from pathlib import Path
from PIL import Image, ImageOps

INPUT_DIR = Path("input")
OUTPUT_DIR = Path("output")

JPEG_QUALITY = 95

SUPPORTED_RASTER = {
    ".jpg", ".jpeg", ".png", ".webp",
    ".tif", ".tiff", ".bmp", ".gif"
}

SUPPORTED_VECTOR = {".odg"}


def convert_raster(source, destination):
    """Convertit une image classique en JPG."""

    with Image.open(source) as img:
        # Corrige l'orientation EXIF
        img = ImageOps.exif_transpose(img)

        # GIF animé : première image uniquement
        try:
            img.seek(0)
        except EOFError:
            pass

        # Gestion de la transparence : fond blanc
        if img.mode in ("RGBA", "LA") or "transparency" in img.info:
            rgba = img.convert("RGBA")
            background = Image.new("RGB", rgba.size, "white")
            background.paste(rgba, mask=rgba.getchannel("A"))
            img = background
        else:
            img = img.convert("RGB")

        img.save(
            destination,
            format="JPEG",
            quality=JPEG_QUALITY,
            optimize=True
        )


def convert_odg(source, destination):
    """Convertit un fichier LibreOffice Draw en JPG."""

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_dir = Path(temp_dir)

        command = [
            "/Applications/LibreOffice.app/Contents/MacOS/soffice",
            "--headless",
            "--convert-to", "jpg",
            "--outdir", str(temp_dir),
            str(source)
        ]

        result = subprocess.run(
            command,
            capture_output=True,
            text=True
        )

        generated = temp_dir / (source.stem + ".jpg")

        if result.returncode != 0 or not generated.exists():
            raise RuntimeError(
                result.stderr or result.stdout or
                "Échec de la conversion LibreOffice"
            )

        # Normalisation du JPG produit par LibreOffice
        convert_raster(generated, destination)


def unique_destination(path):
    """Évite d'écraser un fichier déjà existant."""

    if not path.exists():
        return path

    counter = 2
    while True:
        candidate = path.with_name(
            f"{path.stem}_{counter}{path.suffix}"
        )
        if not candidate.exists():
            return candidate
        counter += 1


def main():

    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    files = sorted(
        p for p in INPUT_DIR.rglob("*")
        if p.is_file()
        and p.suffix.lower() in SUPPORTED_RASTER | SUPPORTED_VECTOR
    )

    if not files:
        print("Aucun fichier compatible trouvé.")
        return

    print(f"{len(files)} fichier(s) détecté(s).\n")

    success = 0
    errors = 0

    for source in files:

        # Conserve les éventuels sous-dossiers
        relative = source.relative_to(INPUT_DIR)
        destination = OUTPUT_DIR / relative.with_suffix(".jpg")
        destination.parent.mkdir(parents=True, exist_ok=True)

        destination = unique_destination(destination)

        print(f"Conversion : {source}")

        try:
            if source.suffix.lower() in SUPPORTED_VECTOR:
                convert_odg(source, destination)
            else:
                convert_raster(source, destination)

            print(f"  -> {destination}\n")
            success += 1

        except Exception as error:
            print(f"  ERREUR : {error}\n")
            errors += 1

    print("=" * 45)
    print(f"Conversions réussies : {success}")
    print(f"Erreurs               : {errors}")
    print(f"Dossier de sortie     : {OUTPUT_DIR.resolve()}")


if __name__ == "__main__":
    main()
