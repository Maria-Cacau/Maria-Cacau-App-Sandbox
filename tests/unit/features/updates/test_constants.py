"""`features/updates/constants.py`: as chaves públicas são parte do contrato com os apps já instalados.

Cenário:
- as duas chaves que podem assinar uma versão têm exatamente o valor publicado, na mesma ordem.

Fora deste arquivo: a conferência da assinatura com elas (data/test_signature).
"""

from maria_cacau.features.updates.constants import PUBLIC_KEYS

# Em uso e de reserva. Estes valores estão nos apps que os clientes já instalaram.
_PINNED_KEYS = (
    '9ZAgQ0n1ZxpyvKdZarIs43om9ONwV3bmtAm7Q/LDj18=',
    'tqm2+2bREwvW1dh1d7bVIpRYhKh/jJwWtuCVjX4eE4s=',
)


def test_public_keys_are_the_ones_installed_apps_trust() -> None:
    """Trocar uma chave faz todo app instalado recusar as versões seguintes."""
    # When / Then
    assert PUBLIC_KEYS == _PINNED_KEYS, (
        'As chaves públicas de atualização mudaram. Os apps já instalados só aceitam versões assinadas '
        'por estas chaves: com outra, todos recusam toda versão nova e só voltam a atualizar se forem '
        'reinstalados. Para trocar de chave, publique a nova junto com a antiga e espere os apps migrarem.'
    )
