"""Leitura de bags igual no Jazzy (simulação, mcap) e no Humble (robô real, sqlite3)."""
from __future__ import annotations

from pathlib import Path
from typing import List

import yaml


def storage_ids(bag_path: str) -> List[str]:
    """Ordem de storage_id a tentar: o do metadata.yaml primeiro, depois os demais.

    Tentar o errado antes imprime [ERROR] no log, e o Info().read_metadata
    aceita qualquer storage_id, então o primeiro da lista vira o rótulo.
    """
    declared = None
    try:
        with open(Path(bag_path) / "metadata.yaml", encoding="utf-8") as f:
            declared = yaml.safe_load(f)["rosbag2_bagfile_information"]["storage_identifier"]
    except (OSError, yaml.YAMLError, KeyError, TypeError):
        pass
    ids = [declared] if isinstance(declared, str) and declared else []
    return ids + [s for s in ("mcap", "sqlite3") if s not in ids]


def close_reader(reader) -> None:
    """O SequentialReader do Humble não tem close(); lá o bag fecha com o objeto."""
    close = getattr(reader, "close", None)
    if close is not None:
        close()
