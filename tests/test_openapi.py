"""`openapi.yaml`: a descrição das rotas não se afasta das rotas do Flask nem dos erros do pacote.

Cenários:
- toda rota do Flask (menos `static`) existe em `paths`, com cada método que aceita (HEAD e OPTIONS ficam de fora);
- todo caminho e método descrito no arquivo existe no Flask;
- todo código de erro dos exemplos existe numa classe de erro do pacote (ou é `SERVER_ERROR`);
- a mensagem ao usuário de cada exemplo é a da classe do erro;
- toda operação responde 500 pela resposta compartilhada.

Fora deste arquivo: validade do formato OpenAPI e resolução dos `$ref` (lint e bundle do Redocly na CI).
"""

import re
from pathlib import Path

import pytest
import yaml

from maria_cacau_backend import _server
from maria_cacau_backend.data_source.errors._errors import DataSourceError
from maria_cacau_backend.errors import BackendError

SPEC_PATH = Path(__file__).resolve().parents[1] / "openapi.yaml"
IGNORED_METHODS = {"HEAD", "OPTIONS"}
HTTP_METHODS = {"get", "put", "post", "delete", "patch"}
SERVER_ERROR = "SERVER_ERROR"
PARAMETER = re.compile(r"<(?:[^:>]+:)?([^>]+)>")


def all_subclasses(cls: type) -> set[type]:
    found = set()
    for sub in cls.__subclasses__():
        found.add(sub)
        found |= all_subclasses(sub)
    return found


@pytest.fixture(scope="module")
def spec() -> dict:
    return yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def spec_routes(spec: dict) -> set[tuple[str, str]]:
    return {
        (path, method.upper())
        for path, operations in spec["paths"].items()
        for method in operations
        if method in HTTP_METHODS
    }


@pytest.fixture(scope="module")
def flask_routes() -> set[tuple[str, str]]:
    return {
        (PARAMETER.sub(r"{\1}", rule.rule), method)
        for rule in _server._app.url_map.iter_rules()
        if rule.endpoint != "static"
        for method in rule.methods - IGNORED_METHODS
    }


@pytest.fixture(scope="module")
def error_classes() -> dict[str, type]:
    classes = all_subclasses(BackendError) | all_subclasses(DataSourceError)
    return {cls.code: cls for cls in classes if "code" in vars(cls)}


def spec_error_examples(spec: dict) -> list[tuple[str, str, dict]]:
    found = [
        (path, f"{method} {status}", example["value"])
        for path, operations in spec["paths"].items()
        for method, operation in operations.items()
        if method in HTTP_METHODS
        for status, response in operation["responses"].items()
        if status.startswith(("4", "5")) and "content" in response
        for example in response["content"]["application/json"]["examples"].values()
    ]
    shared = spec["components"]["responses"]["ServerError"]["content"][
        "application/json"
    ]["examples"]
    found += [("components", "ServerError", e["value"]) for e in shared.values()]
    return found


class TestSpecRoutes:
    def test_every_flask_route_is_in_the_spec(
        self, flask_routes: set[tuple[str, str]], spec_routes: set[tuple[str, str]]
    ) -> None:
        """Rota nova no Flask sem descrição no arquivo derruba o teste."""
        # Given / When
        missing = flask_routes - spec_routes

        # Then
        assert missing == set()

    def test_every_spec_route_is_in_flask(
        self, flask_routes: set[tuple[str, str]], spec_routes: set[tuple[str, str]]
    ) -> None:
        """Rota descrita no arquivo que o Flask não serve derruba o teste."""
        # Given / When
        stale = spec_routes - flask_routes

        # Then
        assert stale == set()


class TestSpecErrors:
    def test_every_example_code_is_an_error_class(
        self, spec: dict, error_classes: dict[str, type]
    ) -> None:
        """Código nos exemplos que nenhuma classe de erro do pacote define derruba o teste."""
        # Given
        examples = spec_error_examples(spec)

        # When
        unknown = {
            example["code"]
            for _, _, example in examples
            if example["code"] != SERVER_ERROR and example["code"] not in error_classes
        }

        # Then
        assert unknown == set()

    def test_example_user_message_matches_the_error_class(
        self, spec: dict, error_classes: dict[str, type]
    ) -> None:
        """A mensagem ao usuário do exemplo é a que a classe do erro devolve."""
        # Given
        examples = [
            e for _, _, e in spec_error_examples(spec) if e["code"] != SERVER_ERROR
        ]

        # When
        different = {
            e["code"]
            for e in examples
            if e["user_message"] != error_classes[e["code"]].user_message
        }

        # Then
        assert different == set()

    def test_every_operation_answers_500(self, spec: dict) -> None:
        """Toda operação descreve o erro não previsto pela resposta compartilhada."""
        # Given / When
        without = [
            (path, method)
            for path, operations in spec["paths"].items()
            for method, operation in operations.items()
            if method in HTTP_METHODS and "500" not in operation["responses"]
        ]

        # Then
        assert without == []
