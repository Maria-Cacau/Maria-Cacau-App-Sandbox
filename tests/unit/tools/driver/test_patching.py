"""Trocas de atributo desfazíveis.

Cenários:
- a troca vale até ser desfeita, e desfazer devolve o original, na ordem inversa;
- `missing` aponta a troca que deixou de valer;
- atributo herdado, e não do próprio dono, é recusado.
"""

import pytest

from tools.driver.patching import Patches


class Base:
    def inherited(self) -> str:
        return "base"


class Owner(Base):
    value = "original"

    def method(self) -> str:
        return "original"


class TestPatches:
    def test_set_and_undo_restore_the_original(self):
        # Given
        patches = Patches()

        # When
        patches.set(Owner, "method", lambda self: "trocado")
        patches.set(Owner, "value", "novo")
        during = (Owner().method(), Owner.value, patches.missing())
        patches.undo()

        # Then
        assert during == ("trocado", "novo", [])
        assert Owner().method() == "original" and Owner.value == "original"

    def test_missing_reports_a_patch_that_stopped_holding(self):
        # Given
        patches = Patches()
        patches.set(Owner, "value", "novo")

        # When
        Owner.value = "outro"

        # Then
        assert patches.missing() == ["Owner.value"]
        Owner.value = "original"

    def test_inherited_attribute_is_refused(self):
        # When / Then
        with pytest.raises(KeyError):
            Patches().set(Owner, "inherited", lambda self: "x")
