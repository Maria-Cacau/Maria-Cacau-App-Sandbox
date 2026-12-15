# Site de ajuda

Ajuda para quem usa o MC Consultas. Os textos e os prints ficam na
[wiki do repositório](https://github.com/Maria-Cacau/Maria-Cacau-App/wiki), para não encher o
repositório de arquivos; `tools/docs_site` monta as páginas. Nada disso entra no pacote nem no executável.

## Montar

```bash
pip install -r tools/docs_site/requirements.txt
python -m tools.docs_site    # gera em build/docs-site/site
```

Abrir `build/docs-site/site/index.html` no navegador: funciona sem servidor.

## Onde fica cada coisa

| Pasta | O que é |
|---|---|
| Wiki, `docs/site.yml` | Páginas do site, com título e resumo, e os textos da página inicial |
| Wiki, `docs/erros.yml` | Mensagens de erro e o que fazer |
| Wiki, `docs/<página>.md` | Texto de cada página |
| Wiki, `docs/novidades/<versão>.md` | O que mudou em cada versão do app; só o que pede explicação |
| Wiki, `images/` | Prints |
| `tools/docs_site/templates/` | HTML das páginas, igual ao protótipo aprovado |
| `tools/docs_site/theme/` | Estilo, letra e comportamento (menu e busca) |

O Zensical recebe as páginas prontas e gera o site. O visual é todo nosso: o tema dele não é usado.

## Texto ou imagem nova

A mudança vai na wiki junto com o PR: branch `pr-<número do PR>` da wiki
(`Maria-Cacau-App.wiki.git`). O `wiki-sync` publica e apaga a branch no merge.

```bash
DOCS_WIKI=<pasta da wiki> python -m tools.docs_site    # monta com o que ainda não foi publicado
```

## O que um PR para a `develop` precisa

O job `Docs` do PR monta o site e olha as labels:

| Label | O que pede |
|---|---|
| `enhancement` | Mudança na ajuda: a branch `pr-<número>` na wiki |
| `no-docs` | Nada: a funcionalidade não muda a ajuda |
| Outras | Só que o site monte |

A montagem vale para todos, inclusive com `no-docs`. Pôr ou tirar a label repete o job sozinho.

## O que a montagem confere

- **Tela do menu sem página e código de erro sem explicação**, ou explicado duas vezes, interrompem
  a montagem. Código explicado que o app não tem só gera um aviso: a wiki pode estar à frente da
  versão que está sendo montada.
- **Arquivo vazio ou pela metade:** o Zensical pode terminar com sucesso sem gravar tudo. A montagem
  tenta de novo e falha se não completar.
- **Link quebrado:** página, imagem ou âncora que não existe interrompe a montagem.
- **Página ainda não escrita:** fica em `pendentes`, no `site.yml`, e só gera um aviso. Ao
  escrever a página, tirar o nome dela dessa lista.

## Publicar

O site sai sozinho, junto com a release do app: o `app-distribution` chama o `site-publish`, que monta
o site da tag, com a wiki daquele momento, e publica no GitHub Pages. Uma falha aqui não desfaz a
release: basta repetir o job.

Para publicar sem release: Actions > `site-publish` > Run workflow, a partir da `main`, com a branch
ou tag a montar.

| O que mudou | Caminho |
|---|---|
| Texto ou imagem | Publicar a mudança na wiki e rodar o `site-publish` com a tag da última release |
| Gerador ou visual | PR para a `main` só com `tools/docs_site`, rodar com `main` e levar a correção para a `develop` |

A wiki usada é sempre a atual. Antes de publicar sem release, conferir se ela não tem texto de algo
que ainda não saiu.
