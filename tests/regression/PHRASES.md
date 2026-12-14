# Frases que o teste entende

Gerada do dicionário do app (`tests/regression/steps`), nunca à mão: um teste confere que está em dia. Um cenário do Notion só roda se cada linha for uma destas frases ou várias ligadas por " e " ou " e depois ".

## Dado (o ponto de partida)

| Frase | Exemplo | O que faz no app | Também aceita |
|---|---|---|---|
| Dado que há pedidos em <dias> | Dado que há pedidos em 07, 08 e 15/12/2026 | Confere na planilha falsa que há pedidos nesses dias. |  |
| Dado que consultei Entregas em <data> | Dado que consultei Entregas em 07/12/2026 | Abre Entregas, escolhe o dia e consulta. | Dado que consultei <data> |
| Dado que em <data> tudo está pago | Dado que em 07/12/2026 tudo está pago | Confere na planilha falsa que nada está a pagar no dia. |  |
| Dado que em <data> há <qpedidos>, <n> deles pendente | Dado que em 07/12/2026 há 3 pedidos, 3 deles pendente | Confere na planilha falsa os pedidos do dia e quantos estão pendentes. |  |
| Dado que <data> tem <tipos> | Dado que 07/12/2026 tem 2 pedidos de Retirada | Confere na planilha falsa quantos pedidos do dia há de cada tipo de entrega. |  |
| Dado que escolhi <data> em Entregas | Dado que escolhi 07/12/2026 em Entregas | Abre Entregas e escolhe o dia, sem consultar. | Dado que escolhi <data> |
| Dado que em <data> faltam <valores>( e um pagou <valor> a mais) | Dado que em 07/12/2026 faltam R$ 80,00 | Confere na planilha falsa que o dia tem pedidos com estes valores a pagar e, se o texto diz, um pago a mais. |  |
| Dado que o pedido <pedido> tem <valor> a pagar | Dado que o pedido 91001,0 tem R$ 80,00 a pagar | Confere na planilha falsa o valor a pagar do pedido. |  |
| Dado que busquei o pedido <pedido> e a Meta <meta> | Dado que busquei o pedido 91001,0 e a Meta está fora do ar | Busca o pedido e faz a Meta simulada cair ou recusar daqui em diante. |  |
| Dado que busquei o pedido <pedido>, pronto para enviar | Dado que busquei o pedido 91001,0, pronto para enviar | Abre Meta, busca o pedido e confere que a situação é "Pronto para enviar". |  |
| Dado que o pedido <pedido> não tem telefone nem e-mail, o <pedido> só tem telefone e o <pedido> só tem e-mail | Dado que o pedido 91001,0 não tem telefone nem e-mail, o 91001,0 só tem telefone e o 91001,0 só tem e-mail | Confere na planilha falsa o telefone e o e-mail de cada um dos três pedidos; abre Meta. |  |
| Dado que o pedido <pedido> está pago e só tem telefone e primeiro nome | Dado que o pedido 91001,0 está pago e só tem telefone e primeiro nome | Confere na planilha falsa o pedido pago, com telefone, sem e-mail e só o primeiro nome; abre Meta. |  |
| Dado que o pedido <pedido> foi enviado em <data> | Dado que o pedido 91001,0 foi enviado em 07/12/2026 | Confere na planilha falsa a data em que o pedido foi enviado; abre Meta. |  |
| Dado que o pedido <pedido> foi pago hoje e tem telefone, e-mail, nome, CEP e cidade | Dado que o pedido 91001,0 foi pago hoje e tem telefone, e-mail, nome, CEP e cidade | Confere na planilha falsa o pedido pago hoje e completo; abre Meta. |  |
| Dado que o pedido <pedido> foi pago há <n> dias e o <pedido> há <n> dias | Dado que o pedido 91001,0 foi pago há 3 dias e o 91001,0 há 3 dias | Confere na planilha falsa há quantos dias cada pedido foi pago (as datas se mexem com o dia de hoje); abre Meta. |  |
| Dado que o pedido <pedido> está na tela e a conexão com a planilha caiu | Dado que o pedido 91001,0 está na tela e a conexão com a planilha caiu | Busca o pedido, confere que ele está na tela e derruba a planilha simulada. |  |
| Dado que o pedido <pedido> ainda não tem data do 1º pagamento | Dado que o pedido 91001,0 ainda não tem data do 1º pagamento | Confere na planilha falsa que o pedido não tem data do 1º pagamento; abre Meta. |  |
| Dado que o pedido <pedido> tem valor total zerado | Dado que o pedido 91001,0 tem valor total zerado | Confere na planilha falsa o total do pedido; abre Meta. |  |
| Dado que o certificado guardado é ilegível | Dado que o certificado guardado é ilegível | Abre o app com um certificado cuja chave não carrega, e a Planilha de teste em uso. |  |
| Dado que existe uma credencial salva e uma planilha conectada | Dado que existe uma credencial salva e uma planilha conectada | O app abre no ambiente de teste: credencial falsa e a Planilha de teste em uso. |  |
| Dado que não há certificado guardado | Dado que não há certificado guardado | Abre o app com a pasta de dados sem certificado. |  |
| Dado que há certificado guardado e nenhuma planilha | Dado que há certificado guardado e nenhuma planilha | Abre o app com certificado e sem planilha. |  |
| Dado que consultei Produtos de <data> a <data> | Dado que consultei Produtos de 07/12/2026 a 07/12/2026 | Abre Produtos, preenche o período e consulta. | Dado que consultei de <data> a <data> |
| Dado que um pedido tem <n> <palavra> e outro tem <n> <palavra> | Dado que um pedido tem 3 Brownie e outro tem 3 Brownie | Confere na planilha falsa os dois pedidos do mesmo produto escrito com maiúsculas diferentes. |  |
| Dado que um pedido com <itens> tem "<txt>" em Outro Espec. | Dado que um pedido com Bombom 30, Pirulito 25 tem "texto" em Outro Espec. | Confere na planilha falsa o pedido com esses produtos e esse Outro Espec. |  |
| Dado que estou em Produtos, com o período de <data> a <data> | Dado que estou em Produtos, com o período de 07/12/2026 a 07/12/2026 | Abre Produtos e preenche as duas datas, sem consultar. |  |
| Dado que pedidos diferentes do período têm <quantidades> | Dado que pedidos diferentes do período têm Pirulito (20 e 5) | Confere na planilha falsa as quantidades de cada produto nos pedidos do período que o cenário consulta. |  |
| Dado que o certificado "<txt>" está configurado | Dado que o certificado "texto" está configurado | Abre Configurações e seleciona o certificado válido pela tela. |  |
| Dado que a planilha "<txt>" está em uso e a planilha "<txt>" está salva | Dado que a planilha "texto" está em uso e a planilha "texto" está salva | Abre Configurações com estas duas planilhas salvas, a primeira em uso (a pasta de dados já vem assim). | Dado que a loja tem "<txt>" em uso e "<txt>" salva<br>Dado que "<txt>" está em uso e "<txt>" também está salva |
| Dado que abri o formulário de conectar | Dado que abri o formulário de conectar | Abre Configurações e o formulário de conectar uma planilha, e guarda o que há salvo para comparar depois. |  |
| Dado que o app está sem certificado e sem planilha | Dado que o app está sem certificado e sem planilha | Abre Configurações num app sem certificado e sem planilha. |  |
| Dado que a loja tem o certificado, duas planilhas salvas e a "<txt>" em uso | Dado que a loja tem o certificado, duas planilhas salvas e a "texto" em uso | Configura pela tela, a partir de um app vazio, o certificado e as duas planilhas, deixa uma em uso e guarda o estado para comparar. |  |
| Dado que a planilha "<txt>" está em uso | Dado que a planilha "texto" está em uso | Abre Configurações com só esta planilha salva, em uso (a pasta de dados já vem assim). | Dado que a "<txt>" está em uso |

## Quando (o que a pessoa faz)

| Frase | Exemplo | O que faz no app | Também aceita |
|---|---|---|---|
| Quando clico em <botao> | Quando clico em Consultar | Clica no botão da tela aberta: Consultar, Copiar, Salvar ou Enviar. |  |
| Quando consulto Entregas em <data> | Quando consulto Entregas em 07/12/2026 | Abre Entregas, escolhe o dia e consulta. | Quando consulto <data> |
| Quando busco o pedido <pedido> | Quando busco o pedido 91001,0 | Digita o número no campo da tela Meta e busca (sem número, o pedido do Dado). | Quando busco o pedido<br>Quando busco o <pedido> |
| Quando busco o pedido de novo | Quando busco o pedido de novo | Busca outra vez o último pedido. |  |
| Quando busco o <pedido> e depois o <pedido> | Quando busco o 91001,0 e depois o 91001,0 | Busca um pedido e depois o outro; a tela do primeiro fica numa imagem extra se uma linha adiante a lê. |  |
| Quando busco os pedidos <pedidos>, um por vez | Quando busco os pedidos 91001,0, um por vez | Busca cada pedido em sequência (sem lista, os três pedidos do Dado). | Quando busco os três, um por vez |
| Quando clico duas vezes seguidas em Enviar | Quando clico duas vezes seguidas em Enviar | Dá dois cliques rápidos no botão Enviar. |  |
| Quando abro o app | Quando abro o app | Espera a janela aberta e carregada (o app é aberto antes da primeira linha). |  |
| Quando abro a aba <aba>( e depois a aba <aba>) | Quando abro a aba Por Dia | Abre a aba (ou as duas, em ordem) e guarda o que cada uma mostra. | Quando abro as abas <aba> e <aba> |
| Quando consulto Produtos | Quando consulto Produtos | Consulta Produtos com o período que já está nos campos; espera o resultado ou um diálogo de erro. |  |
| Quando consulto o dia desse pedido | Quando consulto o dia desse pedido | Consulta só o dia de entrega do pedido que o Dado descreveu (a data vem da planilha falsa). |  |
| Quando consulto Produtos de <data> a <data> | Quando consulto Produtos de 07/12/2026 a 07/12/2026 | Abre Produtos, preenche o período e consulta. | Quando consulto de <data> a <data> |
| Quando consulto o período dos dois | Quando consulto o período dos dois | Consulta do primeiro ao último dia de entrega dos pedidos que o Dado descreveu (as datas vêm da planilha falsa). |  |
| Quando escolho um arquivo | Quando escolho um arquivo | Responde o diálogo de arquivo do Windows com o arquivo da execução e espera ele existir. |  |
| Quando conecto a planilha "<txt>"( com o link dela) | Quando conecto a planilha "texto" | Abre o formulário, cola o link da planilha e o nome, e salva. |  |
| Quando fecho e abro o app | Quando fecho e abro o app | Fecha a janela como uma pessoa faz e abre o app de novo, na mesma pasta de dados. |  |
| Quando removo a planilha "<txt>" e confirmo | Quando removo a planilha "texto" e confirmo | Clica em Remover na linha e confirma o diálogo. | Quando removo "<txt>" e confirmo |
| Quando salvo com o texto "<txt>" no lugar do link | Quando salvo com o texto "texto" no lugar do link | Preenche o formulário com este texto no lugar do link, salva e guarda o erro que o campo do link mostrou. |  |
| Quando salvo com um link válido e o nome vazio | Quando salvo com um link válido e o nome vazio | Preenche o formulário com um link válido e o nome vazio, salva e guarda os erros dos campos. | Quando depois salvo com um link válido e o nome vazio |
| Quando seleciono o arquivo do certificado da loja | Quando seleciono o arquivo do certificado da loja | Escolhe, no diálogo do Windows, o arquivo do certificado da conta de serviço. |  |
| Quando seleciono um arquivo que não é um certificado | Quando seleciono um arquivo que não é um certificado | Escolhe um arquivo de texto qualquer e espera o diálogo de erro. |  |
| Quando clico em Usar na "<txt>" | Quando clico em Usar na "texto" | Clica no botão Usar da linha e dá um tempo para uma mudança indevida aparecer. |  |

## Então (o que a tela mostra)

| Frase | Exemplo | O que faz no app | Também aceita |
|---|---|---|---|
| Então a barra de status mostra "<txt>" | Então a barra de status mostra "texto" | A barra de status traz o texto, inteiro: um segmento dela ou uma parte de um segmento. | Então a barra mostra "<txt>" |
| Então os tipos do card são as barras do gráfico | Então os tipos do card são as barras do gráfico | O card de tipos de entrega é o número de barras do gráfico. |  |
| Então os pendentes do card são as linhas da tabela | Então os pendentes do card são as linhas da tabela | O card de pendências é o número de linhas da tabela. |  |
| Então o texto traz o dia, a quantidade por tipo e a pendência com o telefone | Então o texto traz o dia, a quantidade por tipo e a pendência com o telefone | O texto copiado tem o dia, a quantidade por tipo e cada pendência com o telefone e o valor, como a planilha diz, nada mais. |  |
| Então o gráfico mostra <itens> | Então o gráfico mostra Bombom 30, Pirulito 25 | Lê as barras do gráfico de entregas por tipo (lidas por OCR). |  |
| Então vejo <pedido>, <nome>, <nome>, <tel> e <valor> | Então vejo 91001,0, Motoboy, Motoboy, 11 90000-0001 e R$ 80,00 | A tabela de pendências tem uma linha só, com pedido, cliente, entrega (lida do selo por OCR), telefone e valor. |  |
| Então vejo <qpendencias>: a de <valores> | Então vejo 3 pendências: a de R$ 80,00 | O card de pendências e a coluna de valor da tabela. |  |
| Então os pagamentos pendentes são <n> | Então os pagamentos pendentes são 3 | Lê o card de pagamentos pendentes. |  |
| Então vejo "<txt>" no lugar da tabela | Então vejo "texto" no lugar da tabela | A mensagem aparece e a tabela de pendências não existe. |  |
| Então a soma do gráfico é igual ao total de entregas | Então a soma do gráfico é igual ao total de entregas | A soma das barras do gráfico é o card de total. |  |
| Então o total de entregas é <n> | Então o total de entregas é 3 | Lê o card de total de entregas. |  |
| Então vejo <qentregas>, <umade> | Então vejo 3 entregas, uma de Motoboy e uma de Correio | O card de total e o gráfico têm uma entrega de cada tipo citado. |  |
| Então a busca mostra o pedido com Enviar <estado> | Então a busca mostra o pedido com Enviar fica desativado | O botão Enviar estava assim quando o pedido foi buscado. |  |
| Então aparece o diálogo "<txt>" e a tela volta a ficar vazia, sem poder enviar o pedido anterior | Então aparece o diálogo "texto" e a tela volta a ficar vazia, sem poder enviar o pedido anterior | Abre o diálogo de erro, a tela da Meta fica vazia e o Enviar não pode ser usado. |  |
| Então o envio mostra "Não foi possível enviar" com o motivo | Então o envio mostra "Não foi possível enviar" com o motivo | O envio falhou e a tela diz o motivo da resposta que a Meta simulada deu. | Então a situação mostra "Não foi possível enviar" com o motivo |
| Então na nova busca a situação mostra "<txt>" e Enviar <estado> | Então na nova busca a situação mostra "texto" e Enviar fica desativado | Lê a situação da busca que acabou de ser feita e o botão Enviar. | Então na nova busca o pedido está "<txt>" e Enviar <estado> |
| Então <pedidos> podem ser enviados | Então 91001,0 podem ser enviados | Cada pedido tinha Enviar ativo quando foi buscado. |  |
| Então a Meta recebe um envio( só com os dados que existem) | Então a Meta recebe um envio | O simulador da Meta recebeu um único evento de compra, deste pedido, só com os campos que a planilha tem. | Então a Meta recebe o pedido uma vez só<br>Então a Meta recebe o pedido uma vez, só com os dados que existem |
| Então o envio mostra "<txt>" e nada vai para a Meta | Então o envio mostra "texto" e nada vai para a Meta | O envio falhou com este motivo e a Meta não recebeu nada. |  |
| Então a situação mostra "<txt>"( com <detalhe>)(,)( e (o botão )Enviar <estado>) | Então a situação mostra "texto" | Lê a situação do pedido na tela (ou a que ele tinha quando foi buscado) e o estado do botão Enviar. | Então o <pedido> mostra "<txt>"( com <detalhe>)(,)( e (o botão )Enviar <estado>)<br>Então o <pedido> está "<txt>"( e Enviar <estado>) |
| Então a situação mostra a data do envio( e (o botão )Enviar <estado>) | Então a situação mostra a data do envio | A situação é "Enviado para a Meta" com a data de hoje. |  |
| Então a janela aparece autenticada, com a planilha ativa | Então a janela aparece autenticada, com a planilha ativa | Lê a barra de status: credenciais configuradas e planilha selecionada. |  |
| Então a consulta mostra o erro <cod> e a tela continua vazia | Então a consulta mostra o erro DS18 e a tela continua vazia | O diálogo de erro traz o código e Produtos segue no estado vazio. |  |
| Então a janela abre e pode ser usada | Então a janela abre e pode ser usada | A janela está visível e a barra lateral responde. |  |
| Então os cards mostram <qpedidos>, <qitens> e <qprodutos> | Então os cards mostram 3 pedidos, 3 itens e 3 produtos | Lê os três cards de Produtos. | Então vejo <qpedidos>, <qitens> e <qprodutos> |
| Então o texto copiado traz o período, os totais e os produtos | Então o texto copiado traz o período, os totais e os produtos | O primeiro bloco do texto da área de transferência é o período, a contagem de pedidos e uma linha por produto da planilha, nada mais. |  |
| Então o pedido de <dia> fica de fora | Então o pedido de 07/12 fica de fora | Na aba Por Pedido estão os pedidos do período e nenhum do dia. |  |
| Então <dia> mostra <qpedidos> e <qitens> | Então 07/12 mostra 3 pedidos e 3 itens | Lê o título e o subtítulo do grupo do dia na aba Por Dia. |  |
| Então os itens somam <n> nos cards, na tabela e nas duas abas | Então os itens somam 3 nos cards, na tabela e nas duas abas | Cards, total da tabela, soma de Por Dia e soma de Por Pedido são iguais ao número. |  |
| Então a tabela tem uma linha só, com <n> | Então a tabela tem uma linha só, com 3 | A tabela tem uma única linha, com essa quantidade (e o produto do Dado, se ele o disse). | Então vejo uma linha só, com <n> |
| Então os pedidos são <n> no card, em Por Dia e em Por Pedido | Então os pedidos são 3 no card, em Por Dia e em Por Pedido | O card, a soma de Por Dia e a contagem de Por Pedido são iguais ao número. |  |
| Então vejo os pedidos <pedidos>, com tipo de entrega e telefone | Então vejo os pedidos 91001,0, com tipo de entrega e telefone | Aba Por Pedido: os pedidos, cada um com o tipo de entrega e o telefone da planilha. |  |
| Então o arquivo é criado com o mesmo texto do Copiar | Então o arquivo é criado com o mesmo texto do Copiar | O arquivo existe e é igual ao que Copiar põe na área de transferência. |  |
| Então a tabela mostra <itens> | Então a tabela mostra Bombom 30, Pirulito 25 | Lê a tabela de resumo (produto e unidades): tem exatamente estas linhas. | Então vejo <itens> |
| Então o total geral é <n> | Então o total geral é 3 | A soma das linhas da tabela é o total, e bate com o card de itens. |  |
| Então Produtos está no estado vazio | Então Produtos está no estado vazio | Confere o estado vazio de Produtos. |  |
| Então o certificado aparece como Configurado, com a conta e o nome do arquivo | Então o certificado aparece como Configurado, com a conta e o nome do arquivo | O cartão do certificado diz Configurado, a conta de serviço e o arquivo escolhido. |  |
| Então o certificado "<txt>" continua configurado | Então o certificado "texto" continua configurado | O certificado está guardado no disco e, com o app aberto de novo, o cartão ainda o mostra Configurado. |  |
| Então a consulta de Produtos funciona e traz pedidos | Então a consulta de Produtos funciona e traz pedidos | Consulta a semana de pedidos falsos e confere que o app foi buscá-los na planilha conectada, assinando com o certificado. |  |
| Então o certificado, as duas planilhas e a "<txt>" em uso continuam iguais | Então o certificado, as duas planilhas e a "texto" em uso continuam iguais | Depois de fechar e abrir, o certificado, as planilhas e a que está em uso são os de antes. |  |
| Então "<txt>" está em uso na tabela e na barra de status | Então "texto" está em uso na tabela e na barra de status | Só esta planilha está marcada em uso na tabela e a barra de status traz o nome dela. | Então "<txt>" fica em uso e a barra de status mostra o nome dela |
| Então aparece o erro "<txt>" | Então aparece o erro "texto" | O diálogo de erro traz este texto. |  |
| Então o erro aparece no campo do link e depois no campo do nome | Então o erro aparece no campo do link e depois no campo do nome | Cada envio mostrou o erro do seu campo, e o do link saiu quando o do nome apareceu. |  |
| Então o formulário continua aberto e nada é salvo | Então o formulário continua aberto e nada é salvo | O formulário segue aberto, a tabela é a de antes e o que o app guardou no disco não mudou. |  |
| Então o formulário de conectar fecha | Então o formulário de conectar fecha | O formulário de conectar não está mais na tela. |  |
| Então só a planilha "<txt>" fica em uso, com o botão Usar desativado | Então só a planilha "texto" fica em uso, com o botão Usar desativado | Só esta planilha está em uso (na tabela e no disco), com o Usar desativado e o das outras ativo (sem nome, a última planilha citada). | Então só ela fica marcada como "Em uso", com o botão Usar desativado |
| Então só a "<txt>" fica na tabela, sem marca de em uso | Então só a "texto" fica na tabela, sem marca de em uso | A tabela tem só esta planilha, sem a marca de em uso. |  |

## Tipos de valor

| Tipo | Aceita (regex) |
|---|---|
| <aba> | `(?:Por\ Pedido\|Por\ Dia)` |
| <botao> | `(?:Enviar\ para\ a\ Meta\|Consultar\|Copiar\|Salvar\|Enviar)` |
| <cod> | `DS\d{2}` |
| <data> | `\d{2}/\d{2}/\d{4}` |
| <detalhe> | `(?:a\ data\ do\ pagamento\ e\ o\ limite\ de\ 7\ dias\|a\ data\ de\ hoje)` |
| <dia> | `\d{2}/\d{2}` |
| <dias> | `\d{2}(?:, \d{2})*(?: e \d{2})?/\d{2}/\d{4}` |
| <estado> | `(?:fica\ desativado\|está\ desativado\|está\ oculto\|desativado\|está\ ativo\|fica\ ativo\|oculto\|ativo\|some)` |
| <itens> | `[A-ZÀ-Ú]\S*(?: \S+)*? \d+(?:(?:,\| e) [A-ZÀ-Ú]\S*(?: \S+)*? \d+)*` |
| <meta> | `(?:está\ fora\ do\ ar\|vai\ recusá\-lo)` |
| <n> | `\d+` |
| <nome> | `[A-ZÀ-Ú][\wÀ-ú]*(?: [A-ZÀ-Ú][\wÀ-ú]*)*` |
| <palavra> | `[\wÀ-ú]+` |
| <pedido> | `\d{5},\d` |
| <pedidos> | `(?:o \|os pedidos )?\d{5},\d(?:(?:,\| e) (?:o )?\d{5},\d)*` |
| <qentregas> | `\d+ (?:entregas\|entrega)` |
| <qitens> | `\d+ (?:itens\|item)` |
| <qpedidos> | `\d+ (?:pedidos\|pedido)` |
| <qpendencias> | `\d+ (?:pendências\|pendência)` |
| <qprodutos> | `\d+ (?:produtos\|produto)` |
| <quantidades> | `[A-ZÀ-Ú]\S* \(\d+(?: e \d+)*\)(?:(?:,\| e) [A-ZÀ-Ú]\S* \(\d+(?: e \d+)*\))*` |
| <tel> | `\d{2} \d{5}-\d{4}` |
| <tipos> | `\d+ (?:pedidos? )?de \w+(?:(?:,\| e) \d+ de \w+)*` |
| <txt> | `[^"]+` |
| <umade> | `uma de [A-ZÀ-Ú][\wÀ-ú]*(?: [A-ZÀ-Ú][\wÀ-ú]*)*(?:(?:,\| e) uma de [A-ZÀ-Ú][\wÀ-ú]*(?: [A-ZÀ-Ú][\wÀ-ú]*)*)*` |
| <valor> | `R\$ \d[\d.]*,\d{2}` |
| <valores> | `R\$ \d[\d.]*,\d{2}(?:(?:,\| e) (?:a de )?R\$ \d[\d.]*,\d{2})*` |
