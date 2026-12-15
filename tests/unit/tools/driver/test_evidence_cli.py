"""Comandos de evidência na linha de comando: `record`, `answer-file`, `clipboard` e `compare`.

Cenários:
- `record start` manda o caminho absoluto e a legenda, recusa arquivo sem `.gif` e comando sem arquivo;
- `record stop` monta o GIF com os quadros e as durações que o app devolveu e diz quadros, tamanho e duração;
- `record stop` avisa quando o GIF passa do alvo;
- `record caption` manda o texto;
- com dados reais, `record start` e `record stop` recusam gravar em repositório git sem falar com o app (o `stop` ainda
  recusa antes de montar o GIF);
- `answer-file` manda o caminho absoluto ou o cancelamento, e exige um dos dois;
- a ação que usou a janela de arquivo diz o que respondeu;
- `clipboard` imprime o texto copiado, ou diz que está vazia;
- `compare` imprime iguais ou a diferença, sem precisar de sessão.
"""

from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from tools.driver import cli, evidence_cli, lifecycle
from tools.driver.protocol import Command


class Calls:
    def __init__(self) -> None:
        self.calls: list[tuple[Command, dict[str, Any]]] = []
        self.answer: dict[str, Any] = {}

    def __call__(self, directory: Path, command: Command, patience: float, **arguments: Any) -> dict[str, Any]:
        self.calls.append((command, arguments))
        return self.answer


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> Calls:
    calls = Calls()
    monkeypatch.setattr(evidence_cli, "call", calls)
    monkeypatch.setattr(cli, "call", calls)
    return calls


def frames(folder: Path) -> list[dict]:
    result = []
    for index, (color, ms) in enumerate([((255, 0, 0), 500), ((0, 0, 255), 1000)]):
        Image.new("RGB", (100, 60), color).save(folder / f"{index}.png")
        result.append({"file": str(folder / f"{index}.png"), "ms": ms})
    return result


class TestRecordCommand:
    def test_start_sends_the_absolute_path_and_the_caption(self, calls: Calls, tmp_path: Path, capsys, monkeypatch: pytest.MonkeyPatch):
        # Given
        monkeypatch.chdir(tmp_path)
        calls.answer = {"path": str(tmp_path / "a.gif")}

        # When
        code = cli.main(["record", "start", "a.gif", "--caption", "Produtos"])

        # Then
        assert code == 0 and calls.calls[0][0] is Command.RECORD
        assert calls.calls[0][1] == {"action": "start", "path": str((tmp_path / "a.gif").resolve()), "caption": "Produtos"}
        assert capsys.readouterr().out.startswith("gravando em ")

    def test_start_without_gif_extension_or_without_file_is_refused(self, calls: Calls, tmp_path: Path, capsys):
        # When
        wrong = cli.main(["record", "start", str(tmp_path / "a.png")])
        missing = cli.main(["record", "start"])

        # Then
        assert wrong == missing == 1 and calls.calls == []
        assert ".gif" in capsys.readouterr().err

    def test_stop_builds_the_gif_from_the_frames_and_reports_it(self, calls: Calls, tmp_path: Path, capsys):
        # Given
        calls.answer = {"path": str(tmp_path / "a.gif"), "frames": frames(tmp_path)}

        # When
        code = cli.main(["record", "stop"])

        # Then
        out = capsys.readouterr().out
        assert code == 0 and (tmp_path / "a.gif").stat().st_size > 0
        assert "100x60 · 2 quadros · 1.5 s" in out and "aviso" not in out

    def test_stop_warns_when_the_gif_is_over_the_target(self, calls: Calls, tmp_path: Path, capsys):
        # Given
        calls.answer = {"path": str(tmp_path / "a.gif"), "frames": [{**frame, "ms": 15_000} for frame in frames(tmp_path)]}

        # When
        cli.main(["record", "stop"])

        # Then
        assert "aviso: 30.0 s, acima de 20 s" in capsys.readouterr().out

    def test_caption_sends_the_text(self, calls: Calls):
        # When
        cli.main(["record", "caption", "Depois de limpar"])

        # Then
        assert calls.calls == [(Command.RECORD, {"action": "caption", "text": "Depois de limpar"})]


class TestRecordInRealMode:
    @pytest.fixture
    def real(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(lifecycle, "is_real", lambda name: True)

    def test_start_inside_a_repository_is_refused_without_asking_the_app(self, calls: Calls, real, tmp_path: Path, capsys):
        # Given
        (tmp_path / ".git").mkdir()

        # When
        code = cli.main(["record", "start", str(tmp_path / "a.gif")])

        # Then
        assert code == 1 and calls.calls == [] and "repositório git" in capsys.readouterr().err

    def test_stop_inside_a_repository_is_refused_before_writing_the_gif(self, calls: Calls, real, tmp_path: Path, capsys):
        # Given
        repository = tmp_path / "repo"
        (repository / ".git").mkdir(parents=True)
        calls.answer = {"path": str(repository / "a.gif"), "frames": frames(tmp_path)}

        # When
        code = cli.main(["record", "stop"])

        # Then
        assert code == 1 and not (repository / "a.gif").exists() and "repositório git" in capsys.readouterr().err


class TestAnswerFileCommand:
    def test_sends_the_absolute_path_or_the_cancellation(self, calls: Calls, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys):
        # Given
        monkeypatch.chdir(tmp_path)

        # When
        cli.main(["answer-file", "cert.json"])
        cli.main(["answer-file", "--cancel"])

        # Then
        assert calls.calls == [
            (Command.ANSWER_FILE, {"path": str((tmp_path / "cert.json").resolve())}),
            (Command.ANSWER_FILE, {"path": None}),
        ]
        assert "será cancelada" in capsys.readouterr().out

    def test_needs_exactly_one_of_path_and_cancel(self, calls: Calls, capsys):
        # When
        neither = cli.main(["answer-file"])
        both = cli.main(["answer-file", "a.json", "--cancel"])

        # Then
        assert neither == both == 1 and calls.calls == []
        assert "--cancel" in capsys.readouterr().err

    def test_an_action_that_used_the_file_dialog_says_what_it_answered(self, calls: Calls, capsys):
        # Given
        calls.answer = {"settled": True, "pending": 0, "dialog": None, "files": [{"kind": "salvar", "path": "/tmp/r.txt"}]}

        # When
        cli.main(["click", "products.save"])

        # Then
        assert "janela de salvar arquivo respondida: /tmp/r.txt" in capsys.readouterr().out


class TestClipboardAndCompare:
    def test_clipboard_prints_the_copied_text_or_says_it_is_empty(self, calls: Calls, capsys):
        # Given
        calls.answer = {"text": "30 -> Bombom"}
        cli.main(["clipboard"])
        calls.answer = {"text": ""}

        # When
        cli.main(["clipboard"])

        # Then
        assert capsys.readouterr().out.splitlines() == ["30 -> Bombom", "(vazia)"]

    def test_compare_says_equal_or_the_difference_without_a_session(self, tmp_path: Path, capsys):
        # Given
        for name, color in (("a", (0, 0, 0)), ("b", (0, 0, 0)), ("c", (0, 0, 90))):
            Image.new("RGB", (10, 10), color).save(tmp_path / f"{name}.png")

        # When
        same = cli.main(["compare", str(tmp_path / "a.png"), str(tmp_path / "b.png")])
        different = cli.main(["compare", str(tmp_path / "a.png"), str(tmp_path / "c.png")])

        # Then
        assert same == different == 0
        assert capsys.readouterr().out.splitlines() == ["iguais", "diferentes: diferença máxima 90/255 · 100 pixels · área 10x10 em (0, 0)"]

    def test_compare_of_different_sizes_names_both(self, tmp_path: Path, capsys):
        # Given
        Image.new("RGB", (10, 10)).save(tmp_path / "a.png")
        Image.new("RGB", (12, 10)).save(tmp_path / "b.png")

        # When
        cli.main(["compare", str(tmp_path / "a.png"), str(tmp_path / "b.png")])

        # Then
        assert capsys.readouterr().out.strip() == "diferentes: tamanhos 10x10 e 12x10"
