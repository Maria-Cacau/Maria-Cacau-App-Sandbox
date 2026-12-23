const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

/* Busca: filtra os títulos e resumos das páginas e oferece procurar o termo em Mensagens de erro */
const PAGES = JSON.parse($('#search-pages').textContent);
const IGNORED = new Set(
  'a o as os de da do das dos que na no nas nos para pra com em e um uma como eu meu minha se ao'.split(' '),
);
const plain = (text) =>
  text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9_]+/g, ' ').trim();

function searchTerms(query) {
  const text = plain(query)
    .replace(/\b(auth|ds|cv|mt|e) (\d{2,3})\b/g, '$1$2')
    .replace(/\bhttp[ _]?\d+\b/g, 'http')
    .replace(/\bserver error\b/g, 'server_error');
  const words = text.split(' ').filter(Boolean);
  const useful = words.filter((word) => !IGNORED.has(word) && !['codigo', 'erro', 'mensagem'].includes(word));
  return (useful.length ? useful : words).map((word) => (word.length > 5 ? word.replace(/(s|r)$/, '') : word));
}

function matches(text, terms) {
  const content = ` ${plain(text)}`;
  return terms.every((term) => content.includes(` ${term}`));
}

function findPages(query) {
  const terms = searchTerms(query);
  if (!terms.length) return [];
  return PAGES.filter((page) => matches(`${page.title} ${page.summary}`, terms)).sort(
    (a, b) => matches(b.title, terms) - matches(a.title, terms),
  );
}

function resultLink(url, title, summary) {
  const item = element('li');
  const link = element('a');
  link.href = url;
  link.append(element('b', title));
  if (summary) link.append(element('small', summary));
  item.append(link);
  return item;
}

$$('[data-search]').forEach((box) => {
  const input = $('input', box);
  const results = $('.busca-res', box);

  function show() {
    const query = input.value.trim();
    results.replaceChildren();
    results.hidden = !query;
    if (!query) return;
    const found = findPages(query);
    if (!found.length) results.append(element('p', `Nenhuma página com “${query}” no título.`, 'vazio'));
    const list = element('ul');
    found.forEach((page) => list.append(resultLink(page.url, page.title, page.summary)));
    const inErrors = resultLink(
      `erros.html?q=${encodeURIComponent(query)}`,
      `Procurar “${query}” em Mensagens de erro`,
    );
    inErrors.firstChild.classList.add('em-erros');
    list.append(inErrors);
    results.append(list);
  }

  function openFirst() {
    show();
    const first = $('a', results);
    if (first) first.click();
    else input.focus();
  }

  input.addEventListener('input', show);
  input.addEventListener('focus', show);
  $('[data-search-button]', box).addEventListener('click', openFirst);
  box.addEventListener('keydown', (event) => {
    const links = $$('a', results);
    const current = links.indexOf(document.activeElement);
    if (event.key === 'Escape') {
      input.focus();
      results.hidden = true;
    } else if (event.key === 'Enter' && event.target === input) {
      event.preventDefault();
      openFirst();
    } else if (event.key === 'ArrowDown' && links.length) {
      event.preventDefault();
      links[Math.min(current + 1, links.length - 1)].focus();
    } else if (event.key === 'ArrowUp' && current >= 0) {
      event.preventDefault();
      (current ? links[current - 1] : input).focus();
    }
  });
  $$('[data-example]').forEach((example) =>
    example.addEventListener('click', () => {
      input.value = example.dataset.example;
      input.focus();
      show();
    }),
  );
  document.addEventListener('click', (event) => {
    if (!event.target.closest('[data-search],[data-example]')) results.hidden = true;
  });
});

/* Filtro de Mensagens de erro: esconde as linhas sem o termo e marca as palavras achadas */
const filter = $('#filtro');
if (filter) {
  const rows = $$('[data-error]');
  const clear = $('#limpar');
  const marked = rows.flatMap((row) => $$('.msg,.cod', row)).map((node) => [node, node.textContent]);

  function mark(node, text, terms) {
    node.replaceChildren(
      ...text.split(/([\p{L}\p{N}_]+)/u).map((part) => {
        const word = plain(part);
        return word && terms.some((term) => word.startsWith(term)) ? element('mark', part) : part;
      }),
    );
  }

  function filterErrors(query) {
    const terms = query.trim() ? searchTerms(query) : [];
    rows.forEach((row) => {
      row.hidden = terms.length > 0 && !matches(row.dataset.error, terms);
    });
    marked.forEach(([node, text]) => mark(node, text, terms));
    $$('.grupo').forEach((group) => {
      group.hidden = $$('[data-error]', group).every((row) => row.hidden);
    });
    const found = rows.filter((row) => !row.hidden).length;
    const summary = found === 1 ? '1 mensagem encontrada' : `${found} mensagens encontradas`;
    filter.value = query;
    clear.hidden = !query;
    $('.er').classList.toggle('filtrado', terms.length > 0);
    $('#vazio').hidden = found > 0;
    $('#vazio h2').textContent = `Nenhuma mensagem encontrada com “${query.trim()}”`;
    $('#conta').hidden = found === 0;
    $('#conta').textContent = terms.length ? summary : `${rows.length} mensagens, separadas por assunto`;
  }

  function search(query) {
    filterErrors(query);
    history.replaceState(null, '', query ? `?q=${encodeURIComponent(query)}` : location.pathname);
  }

  filter.addEventListener('input', () => search(filter.value));
  clear.addEventListener('click', () => {
    search('');
    filter.focus();
  });
  filterErrors(new URLSearchParams(location.search).get('q') || '');
}

/* Print ampliado */
const zoom = $('.zoom');
let zoomOrigin;
$$('[data-zoom]').forEach((button) =>
  button.addEventListener('click', () => {
    const image = $('img', zoom);
    image.src = button.dataset.zoom;
    image.alt = $('img', button).alt;
    image.width = button.dataset.w;
    image.height = button.dataset.h;
    zoomOrigin = button;
    zoom.showModal();
  }),
);
$('.zoom-x').addEventListener('click', () => zoom.close());
zoom.addEventListener('click', (event) => {
  if (event.target === zoom) zoom.close();
});
zoom.addEventListener('close', () => zoomOrigin?.focus());

/* Menu do celular */
const menuButton = $('.menu-bt');
const header = $('.topo-g');
menuButton.addEventListener('click', () =>
  menuButton.setAttribute('aria-expanded', header.classList.toggle('menu-aberto')),
);

/* Menu Funcionalidades: clique, setas, Home, End e Esc */
const submenu = $('.sub');
const submenuButton = $('.sub-bt');
const submenuLinks = $$('.sub-l a');
function openSubmenu(open) {
  submenu.classList.toggle('sub-aberto', open);
  submenuButton.setAttribute('aria-expanded', open);
}
submenuButton.addEventListener('click', () => openSubmenu(!submenu.classList.contains('sub-aberto')));
submenu.addEventListener('keydown', (event) => {
  const current = submenuLinks.indexOf(document.activeElement);
  const total = submenuLinks.length;
  const next = {
    ArrowDown: (current + 1) % total,
    ArrowUp: current < 0 ? total - 1 : (current - 1 + total) % total,
    Home: 0,
    End: total - 1,
  }[event.key];
  if (event.key === 'Escape') {
    openSubmenu(false);
    if (submenuButton.offsetParent) submenuButton.focus();
  } else if (next !== undefined && (current >= 0 || event.key.startsWith('Arrow'))) {
    event.preventDefault();
    openSubmenu(true);
    submenuLinks[next].focus();
  }
});
submenu.addEventListener('focusout', (event) => {
  if (event.relatedTarget && !submenu.contains(event.relatedTarget)) openSubmenu(false);
});
document.addEventListener('click', (event) => {
  if (!event.target.closest('.sub-bt')) openSubmenu(false);
});

/* Página atual marcada no menu */
const currentPage = document.body.dataset.page;
$$('[data-pages]').forEach((item) =>
  item.classList.toggle('atual', item.dataset.pages.split(' ').includes(currentPage)),
);
$$('[data-page-link]').forEach((link) => {
  if (link.dataset.pageLink === currentPage) link.setAttribute('aria-current', 'page');
});
