"""
Reglas de arquitectura que import-linter no ve (guía 10.8): nombres en el dominio y paquetes permitidos. Las capas y
los imports prohibidos los revisa `uv run lint-imports` (contratos en pyproject.toml).
"""
import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.architecture

PAQUETE = Path(__file__).parents[2] / "src" / "notification"
DOMINIO = PAQUETE / "domain"
SUFIJOS_TECNICOS = ("dto", "request", "response", "schema", "data", "entity", "model")
TECNOLOGIAS = ("redis", "kafka", "smtp", "jinja", "fastapi", "http", "pydantic")
PLANTILLA = {"domain", "infrastructure", "app_service"}


def _clases_del_dominio() -> list[str]:
    nombres: list[str] = []
    for archivo in DOMINIO.rglob("*.py"):
        arbol = ast.parse(archivo.read_text(encoding="utf-8"))
        nombres += [nodo.name for nodo in ast.walk(arbol) if isinstance(nodo, ast.ClassDef)]
    return nombres


def test_el_dominio_no_usa_sufijos_tecnicos_ni_nombres_de_tecnologia():
    culpables = [nombre for nombre in _clases_del_dominio()
                 if nombre.lower().endswith(SUFIJOS_TECNICOS) or any(t in nombre.lower() for t in TECNOLOGIAS)]
    assert culpables == []


def test_solo_hay_paquetes_de_la_plantilla():
    """Ya no hay código de antes: todo vive en domain, infrastructure o app_service (más las plantillas de correo)."""
    presentes = {p.name for p in PAQUETE.iterdir() if p.name not in ("__init__.py", "__pycache__", "templates")}
    assert presentes <= PLANTILLA, f"fuera de la plantilla: {presentes - PLANTILLA}"
