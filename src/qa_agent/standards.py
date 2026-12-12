"""Estandares en un archivo de datos: actualizar es editar JSON."""

import json
from importlib import resources
from typing import Any


def load() -> dict[str, Any]:
    with resources.files("qa_agent").joinpath("standards.json").open() as fh:
        return json.load(fh)
