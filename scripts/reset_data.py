"""Réinitialisation volontaire des données de démonstration."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.init_db import init_all  # noqa: E402
from scripts.seed import seed  # noqa: E402
from shared.config import Settings, get_settings  # noqa: E402


def _assert_safe_target(path: Path) -> None:
    resolved = path.resolve()
    if resolved in {Path("/"), PROJECT_ROOT.resolve()}:
        raise SystemExit(f"Réinitialisation refusée pour le chemin {resolved}")


def reset(settings: Settings, *, assume_yes: bool = False) -> bool:
    database_path = Path(settings.database_path)
    upload_dir = Path(settings.upload_dir)
    _assert_safe_target(database_path)
    _assert_safe_target(upload_dir)

    if not assume_yes:
        print("Cette opération supprime la base SQLite et tous les documents déposés.")
        print("Les données créées seront définitivement perdues.")
        answer = input("Tapez RESET pour confirmer : ").strip()
        if answer != "RESET":
            print("Réinitialisation annulée.")
            return False

    for suffix in ("", "-wal", "-shm"):
        candidate = Path(str(database_path) + suffix)
        candidate.unlink(missing_ok=True)

    if upload_dir.exists():
        shutil.rmtree(upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    init_all(settings)
    seed(settings)
    print("Réinitialisation terminée.")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Réinitialise la base et les documents de démonstration."
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Ne pas demander de confirmation interactive (scripts/CI).",
    )
    args = parser.parse_args()
    reset(get_settings(), assume_yes=args.yes)


if __name__ == "__main__":
    main()
