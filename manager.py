import json
import os

import json
from pathlib import Path
from typing import Any


FILES_DIR = Path(__file__).parent / "files"


def load_json(path: Path) -> dict | list | None:
    """Charge un fichier JSON. Retourne None si le fichier est invalide."""
    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError):
        return None


def is_empty_json(path: Path, default: Any) -> bool:
    """Vérifie si un JSON correspond à sa valeur par défaut."""
    data = load_json(path)

    if data is None:
        return False

    return data == default


def matches_default_config(data: Any, default: Any) -> bool:
    """
    Vérifie si un JSON correspond à une configuration par défaut.

    Les clés manquantes sont considérées comme des valeurs par défaut.
    Les clés supplémentaires sont conservées.
    """
    if isinstance(default, dict):
        if not isinstance(data, dict):
            return False

        for key, default_value in default.items():
            if key not in data:
                continue

            if not matches_default_config(data[key], default_value):
                return False

        return True

    if isinstance(default, list):
        return data == default

    return data == default


def remove_empty_files(directory: Path, default: Any) -> int:
    """Supprime les JSON correspondant à une valeur par défaut."""
    removed = 0

    if not directory.exists():
        return removed

    for path in directory.glob("*.json"):
        if is_empty_json(path, default):
            path.unlink()
            removed += 1

    return removed


def remove_default_config_files(
    directory: Path,
    default_path: Path,
) -> int:
    """Supprime les JSON correspondant à leur configuration par défaut,
    sans jamais supprimer le fichier de référence.
    """
    removed = 0

    # Résout les chemins pour pouvoir les comparer correctement.
    default_path = default_path.resolve()

    default = load_json(default_path)

    if default is None or not directory.exists():
        return removed

    for path in directory.glob("*.json"):

        # Ne jamais supprimer le fichier de référence.
        if path.resolve() == default_path:
            continue

        data = load_json(path)

        if data is None:
            continue

        if matches_default_config(data, default):
            path.unlink()
            removed += 1

    return removed


def remove_text_files(directory: Path) -> int:
    """Supprime tous les fichiers TXT du dossier."""
    removed = 0

    if not directory.exists():
        return removed

    for path in directory.glob("*.txt"):
        path.unlink()
        removed += 1

    return removed


def remove_empty_directories(directory: Path) -> int:
    """Supprime récursivement les dossiers vides."""
    removed = 0

    if not directory.exists():
        return removed

    for path in sorted(
        directory.rglob("*"),
        key=lambda p: len(p.parts),
        reverse=True,
    ):
        if not path.is_dir():
            continue

        try:
            path.rmdir()
            removed += 1
        except OSError:
            pass

    return removed


def cleanup_manager_files() -> None:
    """Nettoie les fichiers et dossiers inutiles de ./files/."""

    files = FILES_DIR

    if not files.is_dir():
        print(f"Le dossier {files} n'existe pas.")
        return

    removed_files = 0
    removed_dirs = 0

    # Fichiers JSON correspondant à une valeur par défaut.
    simple_defaults = {
        "ai_ignore": {"channels": []},
        "bets": {},
        "profiles": {},
        "quests": {},
        "remembers": {},
        "tickets": {},
    }

    for folder, default in simple_defaults.items():
        removed_files += remove_empty_files(
            files / folder,
            default,
        )

    # Fichiers de configuration.
    removed_files += remove_default_config_files(
        files / "config",
        files / "config" / "default_config.json",
    )

    removed_files += remove_default_config_files(
        files / "counting",
        files / "counting" / "default.json",
    )

    removed_files += remove_default_config_files(
        files / "shop",
        files / "shop" / "default.json",
    )

    removed_files += remove_default_config_files(
        files / "user_info",
        files / "user_info" / "default.json",
    )

    # Fichiers JSON avec une structure particulière.
    special_defaults = {
        "alarms": {},
        "slimania_inventory": {
            "last_roll": 0,
            "inventory": {},
        },
    }

    for folder, default in special_defaults.items():
        directory = files / folder

        if not directory.exists():
            continue

        for path in directory.rglob("*.json"):
            if is_empty_json(path, default):
                path.unlink()
                removed_files += 1

    # Fichiers texte et JSON des messages privés et publics.
    message_default = {"messages": []}

    for folder in ("dms", "messages"):
        directory = files / folder

        removed_files += remove_text_files(directory)

        removed_files += remove_empty_files(
            directory,
            message_default,
        )

    # Suppression récursive des dossiers vides.
    removed_dirs += remove_empty_directories(files)

    print(
        f"Nettoyage terminé : {removed_files} fichiers "
        f"et {removed_dirs} dossiers supprimés."
    )

func_list = {
    1: cleanup_manager_files,
}

while True:
    print("\n\n\n\n\n\n\n")
    print("Welcome to the bot manager")
    print("0. Quit")
    print("1. Erase unused files")
    choice = int(input("> "))
    if choice == 0:
        break
    if choice not in func_list:
        print("Please enter a valid option")
        input("Press OK to continue...")
        continue
    func_list[choice]()