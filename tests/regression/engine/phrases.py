"""The dictionary of phrases: a scenario line is matched, whole, against the patterns of the app, and each pattern has the
function that acts on or reads the app.

A template is plain text, `{name:type}` for a value, `[text]` for an optional stretch. A type is a regex and a converter;
a choice type lists the wordings it accepts and the one value each means. A line made of known phrases joined by " e " or
" e depois " is several actions of the same step. A line that no pattern matches fails with the three closest phrases."""

import ast
import difflib
import inspect
import re
import textwrap
from dataclasses import dataclass, field

QUOTES = str.maketrans({'“': '"', '”': '"', '‘': "'", '’': "'", ' ': ' '})
KEYWORDS = {'Dado': 'dado', 'Quando': 'quando', 'Então': 'então'}  # "E" repeats the keyword before it
KINDS = ('dado', 'quando', 'então')
_TOKEN = re.compile(r'\{(\w+):(\w+)\}|\[|\]')


class PhraseError(Exception):
    """A failure whose message is written for the person who edited the scenario."""


class UnknownPhrase(PhraseError):
    pass


@dataclass(frozen=True)
class Type:
    regex: str
    convert: object = str
    sample: str = 'x'


def choice(options: dict[str, str]) -> Type:
    """{wording: the value it means}; the longest wording is tried first, so "fica desativado" wins over "desativado"."""
    ordered = sorted(options, key=len, reverse=True)
    return Type('(?:' + '|'.join(re.escape(o) for o in ordered) + ')', lambda text: options[text], next(iter(options)))


def _compile(template: str, types: dict) -> tuple[re.Pattern, dict]:
    out, converters, position = [], {}, 0
    for token in _TOKEN.finditer(template):
        out.append(re.escape(template[position:token.start()]))
        position = token.end()
        if token.group(0) == '[':
            out.append('(?:')
        elif token.group(0) == ']':
            out.append(')?')
        else:
            name, kind = token.groups()
            if kind not in types:
                raise ValueError(f'"{template}" uses the type {kind}, which the dictionary does not have')
            out.append(f'(?P<{name}>{types[kind].regex})')
            converters[name] = types[kind].convert
    out.append(re.escape(template[position:]))
    return re.compile(''.join(out)), converters


def _used(handler) -> set[str]:
    """The names the body of a function reads."""
    function = ast.parse(textwrap.dedent(inspect.getsource(handler))).body[0]
    return {n.id for statement in function.body for n in ast.walk(statement) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}


def _words(template: str) -> set[str]:
    return set(re.sub(r'\{\w+:\w+\}', ' ', template).replace('[', ' ').replace(']', ' ').casefold().split())


@dataclass
class Pattern:
    id: str
    kind: str
    template: str
    handler: object
    aliases: tuple = ()
    start: str | None = None
    world: object = None
    dialog: object = None
    sample: str = ''
    does: str = ''
    wordings: list = field(default_factory=list, repr=False)

    def match(self, text: str) -> dict | None:
        for regex, converters in self.wordings:
            found = regex.fullmatch(text)
            if found:
                return {name: (convert(found.group(name)) if found.group(name) is not None else None) for name, convert in converters.items()}
        return None


class Dictionary:
    def __init__(self) -> None:
        self.types: dict[str, Type] = {}
        self.patterns: list[Pattern] = []
        self.states: dict = {}          # start state name -> function that puts the open app back in it
        self.masks: tuple = ()          # what moves by itself on every screen: optional control ids or functions of the app
        self.dialog_masks: tuple = ()   # what keeps animating while a dialog the scenario promises is open

    def type(self, name: str, regex: str, convert=str, sample: str = 'x') -> None:
        self.types[name] = Type(regex, convert, sample)

    def choice(self, name: str, options: dict[str, str]) -> None:
        self.types[name] = choice(options)

    def phrase(self, kind: str, template: str, *, alias=(), start=None, world=None, dialog=None, id=None):
        """Registers the function below as the phrase. `start`: the state the scenario begins from ('launch' is a fresh app;
        other names are the app's own reset states). `world`: the simulated world it needs (or a function of the values).
        `dialog`: a function of the values that gives the text of the dialog the phrase promises. `id`: only to name
        a phrase whose function has no name of its own."""
        def register(handler):
            module = handler.__module__.rsplit('.', 1)[-1]
            pattern = Pattern(id or f'{module}.{handler.__name__}', kind, template, handler, tuple(alias), start, world, dialog,
                              does=(inspect.getdoc(handler) or '').split('\n')[0])
            self._add(pattern)
            return handler
        return register

    def dado(self, template: str, **options):
        return self.phrase('dado', template, **options)

    def quando(self, template: str, **options):
        return self.phrase('quando', template, **options)

    def entao(self, template: str, **options):
        return self.phrase('então', template, **options)

    def _add(self, pattern: Pattern) -> None:
        if any(p.id == pattern.id for p in self.patterns):
            raise ValueError(f'two phrases are called {pattern.id}')
        arguments = inspect.signature(pattern.handler).parameters
        names = set(list(arguments)[1:])
        seen = set()
        for wording in (pattern.template, *pattern.aliases):
            regex, converters = _compile(wording, self.types)
            pattern.wordings.append((regex, converters))
            seen |= set(converters)
            for name in names - set(converters):
                if arguments[name].default is inspect.Parameter.empty:
                    raise ValueError(f'{pattern.id}: the wording "{wording}" has no {name}, so the function must give it a default')
        if seen != names:
            raise ValueError(f'{pattern.id}: the function takes {sorted(names)} but the wordings have {sorted(seen)}')
        unused = sorted(names - _used(pattern.handler)) if pattern.handler.__name__ != '<lambda>' else []
        if unused:
            raise ValueError(f'{pattern.id}: {unused} is never used, so the phrase would promise something nothing checks')
        pattern.sample = self.sample(pattern.template)
        self.patterns.append(pattern)

    def sample(self, template: str) -> str:
        """The template written out with a typical value of each type, optional stretches left out."""
        text = template
        while '[' in text:
            text = re.sub(r'\[[^\[\]]*\]', '', text)
        return re.sub(r'\{(\w+):(\w+)\}', lambda m: self.types[m.group(2)].sample, text)

    def resolve(self, kind: str, text: str) -> list[dict]:
        """The actions of one line: [{'pattern', 'params'}]."""
        text = ' '.join(text.translate(QUOTES).split())
        hits = [(p, params) for p in self.patterns if p.kind == kind and (params := p.match(text)) is not None]
        if len(hits) > 1:
            raise PhraseError(f'"{text}" matches {len(hits)} phrases at once ({", ".join(p.id for p, _ in hits)}): the dictionary is ambiguous')
        if hits:
            return [{'pattern': hits[0][0], 'params': hits[0][1]}]
        for glue in (' e depois ', ' e '):
            parts = text.split(glue)
            for cut in range(1, len(parts)):
                try:
                    return self.resolve(kind, glue.join(parts[:cut])) + self.resolve(kind, glue.join(parts[cut:]))
                except UnknownPhrase:
                    continue
        raise UnknownPhrase(self.explain(kind, text))

    def closest(self, kind: str, text: str, count: int = 3) -> list[Pattern]:
        shape = re.sub(r'"[^"]*"', '"x"', text)
        shape = re.sub(r'\d{2}/\d{2}/\d{4}|\d{2}/\d{2}|\d{5},\d|R\$ [\d.,]+|\d+', 'n', shape)
        typed = set(text.casefold().replace(',', ' ').replace('"', ' ').split())

        def score(pattern: Pattern) -> float:
            samples = [re.sub(r'\d{2}/\d{2}/\d{4}|\d{2}/\d{2}|\d{5},\d|R\$ [\d.,]+|\d+', 'n', re.sub(r'"[^"]*"', '"x"', self.sample(w))) for w in (pattern.template, *pattern.aliases)]
            overlap = len(typed & _words(pattern.template)) / (len(typed) or 1)
            return 0.5 * max(difflib.SequenceMatcher(None, shape, s).ratio() for s in samples) + 0.5 * overlap
        return sorted((p for p in self.patterns if p.kind == kind), key=score, reverse=True)[:count]

    def explain(self, kind: str, text: str) -> str:
        lines = [f'frase desconhecida ({kind}): "{text}"', 'as 3 mais parecidas que o teste entende:']
        return '\n'.join(lines + [f'  - {p.template}   (ex.: {p.sample})' for p in self.closest(kind, text)])

    def read(self, text: str) -> tuple[list[dict], list[str]]:
        """(lines, problems) of a scenario text. A line is {'keyword', 'kind', 'text', 'actions'}; every line that does not
        resolve is a problem naming it, so one run lists all of them."""
        lines, problems, kind = [], [], None
        for number, raw in enumerate(text.splitlines(), 1):
            word, _, rest = raw.strip().partition(' ')
            if word != 'E' and word not in KEYWORDS:
                problems.append(f'linha {number}: não começa com Dado, Quando, Então ou E: "{raw}"')
                continue
            kind = KEYWORDS.get(word, kind)
            if kind is None:
                problems.append(f'linha {number}: o cenário não pode começar com "E"')
                continue
            try:
                lines.append({'keyword': word, 'kind': kind, 'text': rest, 'actions': self.resolve(kind, rest)})
            except PhraseError as error:
                problems.append(f'linha {number}: {error}')
        return lines, problems
