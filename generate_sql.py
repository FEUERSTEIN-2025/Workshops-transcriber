
import json
from pathlib import Path

# ============================================================
# CONFIGURATION
# ============================================================

JSON_DIR = Path("output")
SQL_FILE = Path("workshops_import.sql")

TABLE_NAME = "mod362_workshops"

# ============================================================
# STRUCTURE DE LA TABLE
# ============================================================

TEXT_FIELDS = [
    "phase_of_the_game",
    "principLe_of_the_game",
    "workshop_title",
    "objectives",
    "goal",
    "organization",
    "image",
    "icon",
    "video",
    "advices",
    "observation",
    "variants",
    "sport",
    "work_type",
    "tricks",
    "web_source",
]

INTEGER_FIELDS = [
    "author",
    "web_id",
    "EqA",
    "EqB",
    "GB",
    "Jok",
    "L",
    "W",
    "shared",
    "default_during",
    "t_preparation",
    "source_type",
]

# Ordre exact des colonnes utilisées dans INSERT
COLUMNS = [
    "author",
    "web_id",
    "phase_of_the_game",
    "principLe_of_the_game",
    "EqA",
    "EqB",
    "GB",
    "Jok",
    "L",
    "W",
    "shared",
    "workshop_title",
    "objectives",
    "goal",
    "organization",
    "image",
    "icon",
    "video",
    "advices",
    "observation",
    "variants",
    "default_during",
    "sport",
    "work_type",
    "class",
    "tricks",
    "web_source",
    "t_preparation",
    "source_type",
]

# Valeurs par défaut
DEFAULTS = {
    "author": 0,
    "web_id": 0,
    "phase_of_the_game": "",
    "principLe_of_the_game": "",
    "EqA": 0,
    "EqB": 0,
    "GB": 0,
    "Jok": 0,
    "L": 0,
    "W": 0,
    "shared": 0,
    "workshop_title": "",
    "objectives": "",
    "goal": "",
    "organization": "",
    "image": "",
    "icon": "",
    "video": "",
    "advices": "",
    "observation": "",
    "variants": "",
    "default_during": 600,
    "sport": "",
    "work_type": "",
    "class": None,
    "tricks": "",
    "web_source": "",
    "t_preparation": 1,
    "source_type": 0,
}

# Quelques correspondances possibles si le JSON utilise
# des noms différents de ceux de la table SQL.
ALIASES = {
    "workshop_title": ["title"],
    "objectives": ["objective"],
    "advices": ["instructions"],

    "EqA": ["player_count_team_a"],
    "EqB": ["player_count_team_b"],
    "Jok": ["jokers_count"],
    "GB": ["goalkeepers_count"],

    "L": ["field_length"],
    "W": ["field_width"],

    "default_during": ["default_duration"],

    "icon": ["illustration", "illustration_filename"],
}


# ============================================================
# CONVERSION DES VALEURS SQL
# ============================================================

def sql_string(value):
    """Convertit une chaîne en valeur SQL MySQL."""

    if value is None:
        return "NULL"

    if not isinstance(value, str):
        raise ValueError(
            f"Valeur textuelle inattendue : {value!r}"
        )

    # Échappement MySQL
    value = value.replace("\\", "\\\\")
    value = value.replace("'", "''")

    return f"'{value}'"


def sql_integer(value, field):

    if value is None or value == "":
        value = DEFAULTS[field]

    try:
        return str(int(value))

    except (ValueError, TypeError):
        raise ValueError(
            f"Valeur entière invalide pour {field} : {value!r}"
        )


def get_field(data, field):

    mapping = {
        "workshop_title": "title",
        "objectives": "objective",
        "advices": "instructions",

        "EqA": "player_count_team_a",
        "EqB": "player_count_team_b",
        "Jok": "jokers_count",
        "GB": "goalkeepers_count",

        "L": "field_length",
        "W": "field_width",

        "default_during": "default_duration",

        "icon": "illustration",
    }

    # Nom SQL identique au nom JSON
    if field in data:
        return data[field]

    # Nom JSON différent du nom SQL
    json_field = mapping.get(field)

    if json_field and json_field in data:
        return data[json_field]

    return DEFAULTS[field]


def sql_value(field, value):

    if field == "class":
        return "NULL" if value is None else sql_string(str(value))

    if field in INTEGER_FIELDS:
        return sql_integer(value, field)

    return sql_string(value if value is not None else "")


# ============================================================
# LECTURE DU JSON
# ============================================================

def load_json(path):

    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, dict):
        raise ValueError(
            "Le JSON doit contenir un objet."
        )

    # Accepte également un JSON contenant les données
    # dans une propriété "workshop".
    if isinstance(data.get("workshop"), dict):
        data = data["workshop"]

    return data


# ============================================================
# GENERATION SQL
# ============================================================

def generate_insert(path):

    data = load_json(path)
    print("  Vérification des données :")

    for field in ["EqA", "EqB", "Jok", "GB", "L", "W", "default_during"]:
        print(f"  {field} = {get_field(data, field)}")

    values = []

    for field in COLUMNS:
        value = get_field(data, field)
        values.append(sql_value(field, value))

    columns_sql = ", ".join(f"`{field}`" for field in COLUMNS)
    values_sql = ", ".join(values)

    return (
        f"-- Source : {path.name}\n"
        f"INSERT INTO `{TABLE_NAME}` "
        f"({columns_sql})\n"
        f"VALUES ({values_sql});\n"
    )


# ============================================================
# PROGRAMME PRINCIPAL
# ============================================================

def main():

    if not JSON_DIR.exists():
        print(f"Dossier introuvable : {JSON_DIR}")
        return

    json_files = sorted(JSON_DIR.glob("*.json"))

    if not json_files:
        print("Aucun fichier JSON trouvé.")
        return

    print(f"{len(json_files)} fichier(s) JSON trouvé(s).")

    statements = []
    errors = []

    for index, path in enumerate(json_files, start=1):

        print(f"[{index}/{len(json_files)}] {path.name}")

        try:
            statement = generate_insert(path)
            statements.append(statement)

        except Exception as e:
            errors.append((path.name, str(e)))
            print(f"  ERREUR : {e}")

    # Ne pas générer un fichier partiel sans prévenir.
    if errors:
        print("\nGénération interrompue.")
        print(f"{len(errors)} fichier(s) en erreur :")

        for filename, error in errors:
            print(f"- {filename} : {error}")

        return

    sql_content = (
        "-- ==================================================\n"
        "-- IMPORT DES FICHES SPORTPLANNER\n"
        "-- ==================================================\n\n"
        "SET NAMES utf8mb4;\n"
        "START TRANSACTION;\n\n"
        + "\n".join(statements)
        + "\nCOMMIT;\n"
    )

    SQL_FILE.write_text(sql_content, encoding="utf-8")

    print("\n======================================")
    print("Génération terminée.")
    print(f"{len(statements)} requête(s) SQL générée(s).")
    print(f"Fichier : {SQL_FILE.resolve()}")
    print("======================================")


if __name__ == "__main__":
    main()
