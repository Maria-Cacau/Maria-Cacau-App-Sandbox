# Maria Cacau — App

[![Version](https://img.shields.io/badge/version-6.0.0-orange)](https://github.com/Maria-Cacau/Maria-Cacau-App/releases/tag/6.0.0)
![Language](https://img.shields.io/badge/language-Python-blue?logo=python)
[![Python Version](https://img.shields.io/badge/python-v3.13+-blue?logo=python)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-CC%20BY--NC%204.0-brightgreen?logo=creativecommons)](./LICENSE)
![macOS](https://img.shields.io/badge/macOS-000000?logo=apple&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-0078D6?logo=windows&logoColor=white)

</br>

- [Plataforma e Requisitos](#plataforma-e-requisitos)
- [Como rodar](#como-rodar)
- [Gerar executável](#gerar-executável)
- [Autor](#autor)

## Plataforma e Requisitos

> [!NOTE]
> O app é **Windows first**, precisa sempre ter como referência a tela gerada no Windows (os layouts não ficam iguais).
> É possível rodar no mac para desenvolver; o instalador só é gerado no Windows.

| **Arquivo** | **Descrição** |
|---|---|
| [`.python-version`](.python-version) | Versão do Python |
| [`pyproject.toml`](pyproject.toml) | Dependências Python |
| [`Brewfile`](Brewfile) | Dependências do sistema (macOS) |

## Como rodar

> [!NOTE]
> Se estiver no VS Code, basta mandar rodar o projeto — o `__main__.py` será [acionado automaticamente](.vscode/launch.json).

**macOS:**

```bash
# Rodar o setup (instala direnv, cria o venv e instala as dependências)
./scripts/build.sh

# Rodar o app
python -m maria_cacau
```

> Após o setup, o [direnv](https://direnv.net) ativa o venv automaticamente ao entrar na pasta do projeto.

**Windows:**

```bash
# Rodar o setup (cria o venv e instala as dependências)
scripts\build.bat

# Ativar o ambiente virtual
venv\Scripts\activate.bat

# Rodar o app
python -m maria_cacau
```

## Gerar executável

A geração do instalador e a publicação da release são automatizadas via GitHub Actions
(ver [`Maria-Cacau-Actions`](https://github.com/Maria-Cacau/Maria-Cacau-Actions)) — não é mais
necessário rodar nada localmente numa máquina Windows.

- Rodar o workflow `pr-release` (aba Actions) escolhendo o tipo de bump (`major`, `minor` ou
  `patch`): abre o PR de release com a versão já bumpada
- Nesse PR roda a regressão da release (`regression`): ela testa o app instalado e espera a aprovação de uma pessoa
  (o environment `release-evidence`)
- Ao mergear esse PR na `main`, o workflow `app-distribution` builda o app via Nuitka, empacota o instalador e
  publica a release com o `.zip` do instalador e o `latest.json` (assinado, lido pela atualização automática)
- Para validar uma branch antes da release, rodar o workflow `app-dev-release` (aba Actions) escolhendo
  a branch e o `bump`: gera o instalador e publica como pre-release `X.Y.Z-dev.N` (X.Y.Z é a próxima
  versão, N o número do run)


</br>

---

## Autor

<table>
    <tr>
        <td align="center">
            <a href="https://github.com/Gui25Reis">
                <img src="https://avatars1.githubusercontent.com/u/48360732" width="100px;" alt="Foto do Gui Reis no GitHub"/><br>
                <sub>
                    <b>Gui Reis</b>
                </sub>
            </a>
        </td>
    </tr>
</table>
