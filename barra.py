#!/usr/bin/env python3
"""revisor-que-barra: outra IA confere a mudança que a sua IA fez, antes de ela entrar no projeto.

  barra.py revisar --problema p.md --diff d.patch --autor claude --quem codex     confere uma mudança
  barra.py porta <projeto> --autor claude --quem codex                           liga a porta: sem aprovação, não há commit
  barra.py fila                                                                  tenta de novo o que ficou guardado
  barra.py serie --quem codex claude::low neon --vezes 2                          mede os revisores nos casos do kit
  barra.py placar                                                                refaz a tabela com as respostas gravadas
  barra.py motores                                                               mostra o que está instalado

Saídas de `revisar`: 0 = aprovado · 1 = barrado · 3 = ninguém respondeu, mudança guardada · 2 = uso errado.
Só chama programas com login pela assinatura (claude, codex, agy). O revisor recebe texto e devolve texto: não abre
arquivo, não roda comando e não aplica nada. Só biblioteca padrão do Python 3.9+.
"""
import argparse, datetime, hashlib, json, os, re, shlex, shutil, signal, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
GUARDA = Path(os.environ.get('BARRA_GUARDA', RAIZ / 'guardados'))
TEMPO = int(os.environ.get('BARRA_TEMPO', '600'))        # segundos por resposta
TETO = int(os.environ.get('BARRA_TETO', '40000'))        # caracteres do diff; acima disso, não julga pela metade
MOTORES = {'claude': ('claude', 'BARRA_CLAUDE_MODELO'), 'codex': ('codex', 'BARRA_CODEX_MODELO'), 'gemini': ('agy', 'BARRA_GEMINI_MODELO')}
SEM_FERRAMENTA = ('Nesta tarefa você não tem ferramentas, terminal nem acesso aos arquivos do projeto: não tente abrir nem '
                  'rodar nada. Julgue só pelo texto abaixo e responda direto com o JSON pedido.\n\n')
SEGREDO = re.compile(r'(?i)\b(sk-[a-z0-9_-]{16,}|gh[pousr]_[a-z0-9]{20,}|AKIA[0-9A-Z]{16}|xox[abp]-[a-z0-9-]{10,}|AIza[0-9a-z_-]{30,})|'
                     r'((?:api[_-]?key|secret|token|senha|password)\s*[=:]\s*["\']?)[^\s"\']{8,}')


def motor(texto):
    """'codex', 'codex:MODELO' ou 'codex:MODELO:ESFORCO' -> (motor, modelo, esforço). Vazio = o padrão do programa."""
    m, _, resto = texto.partition(':')
    modelo, _, esforco = resto.partition(':')
    if m not in MOTORES:
        raise ValueError(f'motor desconhecido: {m} (use {", ".join(MOTORES)})')
    return m, modelo or os.environ.get(MOTORES[m][1], ''), esforco


def esconde(texto):
    """Tira do texto o que tem cara de chave ou senha, antes de mandar para outra empresa."""
    return SEGREDO.sub(lambda x: (x.group(2) or '') + '[ESCONDIDO]', texto)


def ambiente():
    """Sem chave de API no ambiente: o programa usa o login da assinatura, nunca cobrança por uso."""
    return {k: v for k, v in os.environ.items() if not re.search(r'API_KEY|AUTH_TOKEN|BASE_URL|OPENROUTER_|^GEMINI_|^GOOGLE_', k)}


def comando(m, modelo, esforco, pedido):
    if m == 'claude':
        c = ['claude', '-p', '--output-format', 'json', '--tools', '', '--strict-mcp-config', '--setting-sources', '', '--no-session-persistence']
        return c + (['--model', modelo] if modelo else []) + (['--effort', esforco] if esforco else []), pedido
    if m == 'codex':
        c = ['codex', 'exec', '--ephemeral', '--ignore-user-config', '--skip-git-repo-check', '--json', '-s', 'read-only',
             '-c', 'approval_policy="never"', '--disable', 'shell_tool', '--disable', 'unified_exec']
        return c + (['-m', modelo] if modelo else []) + (['-c', f'model_reasoning_effort="{esforco}"'] if esforco else []) + ['-'], pedido
    # O agy recebe o pedido na linha de comando. Sem o aviso, ele tenta abrir o projeto, é negado e volta vazio.
    return ['agy', '-p', SEM_FERRAMENTA + pedido, '--output-format', 'json'] + (['--model', modelo] if modelo else []) + \
           (['--effort', esforco] if esforco else []), None


def texto_da_resposta(m, bruto):
    """O texto que o modelo escreveu, tirado do formato de cada programa. '' = não respondeu."""
    if m == 'codex':
        fala = ''
        for linha in bruto.splitlines():
            try:
                item = json.loads(linha).get('item') or {}
            except (ValueError, AttributeError):
                continue
            if item.get('type') == 'agent_message':
                fala = item.get('text') or fala
        return fala
    try:
        d = json.loads(bruto.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return ''
    if m == 'claude':
        return '' if d.get('is_error') else d.get('result') or ''
    return d.get('response') or ''


def rodar(cmd, entrada, pasta):
    p = subprocess.Popen(cmd, cwd=pasta, env=ambiente(), stdin=subprocess.PIPE if entrada is not None else subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        saida, erro = p.communicate(entrada, timeout=TEMPO)
        return p.returncode, saida, erro
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        return -9, '', f'passou de {TEMPO} s'


def montar(problema, diff, objecoes=(), conferido=''):
    p = (RAIZ / 'CRITERIO.md').read_text(encoding='utf-8') + '\n=== PROBLEMA ===\n' + problema.strip()
    if objecoes:
        p += '\n\n=== OBJEÇÕES ANTERIORES ===\n' + '\n'.join(f'- {o}' for o in objecoes)
    if conferido:
        p += '\n\n=== JÁ CONFERIDO SEM IA ===\n' + conferido
    return esconde(p + '\n\n=== DIFF ===\n' + diff)


def veredito(texto):
    """JSON do revisor -> (veredito, bloqueios, ressalvas, motivo). Formato errado nunca vira aprovação."""
    try:
        v = json.loads(texto[texto.index('{'):texto.rindex('}') + 1])
        if not isinstance(v.get('aprova'), bool):
            raise ValueError
    except (ValueError, AttributeError):
        return 'invalida', [], [], 'respondeu fora do formato'
    lista = lambda c: [str(x) for x in v.get(c) or []] if isinstance(v.get(c) or [], list) else [str(v[c])]
    b, r = lista('bloqueia'), lista('ressalvas')
    return ('aprova' if v['aprova'] and not b else 'reprova'), b, r, str(v.get('motivo', ''))


def revisar(quem, problema, diff, objecoes=(), conferido='', roda=rodar):
    """Um julgamento. Devolve dict com veredito: aprova, reprova, invalida ou indisponivel."""
    m, modelo, esforco = motor(quem)
    r = dict(motor=m, modelo=modelo, esforco=esforco, veredito='indisponivel', bloqueia=[], ressalvas=[], motivo='')
    if len(diff) > TETO:
        return dict(r, veredito='reprova', motivo=f'mudança grande demais para uma revisão só ({len(diff)} caracteres; teto {TETO})')
    cmd, entrada = comando(m, modelo, esforco, montar(problema, diff, objecoes, conferido))
    t = time.time()
    with tempfile.TemporaryDirectory(prefix='barra-') as pasta:      # pasta vazia: ele só tem o texto do pedido
        try:
            rc, saida, erro = roda(cmd, entrada, pasta)
        except OSError as e:
            return dict(r, motivo=f'não consegui rodar {cmd[0]}: {e.strerror or e}')
    r['seg'] = round(time.time() - t)
    texto = texto_da_resposta(m, saida)
    if rc != 0 or not texto.strip():
        return dict(r, motivo=f'{m} não respondeu (saída {rc}): {(erro or saida).strip()[-200:]}')
    r['veredito'], r['bloqueia'], r['ressalvas'], r['motivo'] = veredito(texto)
    return r


def guardar(quem, autor, problema, diff, objecoes, conferido, motivo):
    n = hashlib.sha256((problema + diff).encode()).hexdigest()[:10]
    GUARDA.mkdir(parents=True, exist_ok=True)
    f = GUARDA / f'{n}.json'
    antes = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {'esperas': 0}
    f.write_text(json.dumps(dict(quem=quem, autor=autor, problema=problema, diff=diff, objecoes=list(objecoes), conferido=conferido,
                 motivo=motivo, esperas=antes['esperas'] + 1, desde=antes.get('desde') or datetime.datetime.now().isoformat(timespec='minutes')),
                 ensure_ascii=False, indent=1), encoding='utf-8')
    return f


def mostrar(r):
    print({'aprova': 'APROVADO', 'reprova': 'BARRADO', 'invalida': 'SEM VEREDITO', 'indisponivel': 'SEM RESPOSTA'}[r['veredito']],
          'por', ' '.join(x for x in (r['motor'], r['modelo'], r['esforco']) if x))
    for b in r['bloqueia']:
        print('  bloqueia:', b)
    for x in r['ressalvas']:
        print('  ressalva:', x)
    if r['motivo']:
        print('  motivo:', r['motivo'])


def julgar(a, problema, diff, objecoes, conferido):
    r = revisar(a.quem, problema, diff, objecoes, conferido)
    mostrar(r)
    if r['veredito'] in ('aprova', 'reprova'):
        return r, 0 if r['veredito'] == 'aprova' else 1
    f = guardar(a.quem, a.autor, problema, diff, objecoes, conferido, r['motivo'])
    print(f'  Nada foi aprovado. A mudança ficou guardada em {f}. Tente de novo com: barra.py fila')
    return r, 3


def cmd_revisar(a):
    if motor(a.quem)[0] == a.autor and not a.mesmo_motor:
        print(f'Quem escreveu não aprova: a mudança é do {a.autor} e o revisor também. Escolha outro em --quem '
              '(ou assuma o risco com --mesmo-motor).', file=sys.stderr)
        return 2
    ler = lambda f: sys.stdin.read() if f == '-' else Path(f).read_text(encoding='utf-8')
    diff = ler(a.diff)
    if not diff.strip():
        print('O diff está vazio: não há o que revisar.', file=sys.stderr)
        return 2
    return julgar(a, ler(a.problema), diff, a.objecao, a.conferido)[1]


MARCA = '# porta do revisor-que-barra'
PROBLEMA = 'BARRA-PROBLEMA.md'       # nome próprio, para não esbarrar em arquivo do projeto


def git(pasta, *a):
    r = subprocess.run(['git', '-C', str(pasta), *a], capture_output=True, text=True)
    return r.returncode, r.stdout


def cmd_porta(a):
    """Instala (ou tira) o gancho pre-commit do projeto. Nunca mexe em gancho que não é nosso."""
    p = Path(a.projeto).expanduser().resolve()
    rc, raiz = git(p, 'rev-parse', '--show-toplevel')
    if rc:
        print(f'{p} não é um projeto com git.', file=sys.stderr)
        return 2
    raiz = Path(raiz.strip())
    comum = Path(git(raiz, 'rev-parse', '--git-common-dir')[1].strip())
    comum = comum if comum.is_absolute() else raiz / comum
    outro = git(raiz, 'config', '--get', 'core.hooksPath')[1].strip()
    gancho = comum / 'hooks' / 'pre-commit'
    if a.tirar:
        if gancho.exists() and MARCA in gancho.read_text(encoding='utf-8'):
            gancho.unlink()
            print('Porta tirada. Os commits voltam a entrar sem revisão.')
            return 0
        print('A porta não estava ligada neste projeto.')
        return 0
    if not (a.autor and a.quem):
        print('Diga quem escreve e quem confere: --autor claude --quem codex', file=sys.stderr)
        return 2
    if motor(a.quem)[0] == a.autor and not a.mesmo_motor:
        print(f'Quem escreveu não aprova: escolha em --quem uma IA que não seja o {a.autor} (ou assuma o risco com --mesmo-motor).', file=sys.stderr)
        return 2
    if outro:
        print(f'Este git usa outra pasta de ganchos ({outro}). Não mexi nela. Chame a revisão de lá, com: barra.py commit', file=sys.stderr)
        return 2
    if gancho.exists() and MARCA not in gancho.read_text(encoding='utf-8', errors='replace'):
        print(f'Já existe um gancho seu em {gancho}. Não mexi nele.', file=sys.stderr)
        return 2
    if not gancho.exists() and ((raiz / PROBLEMA).exists() or git(raiz, 'ls-files', '--', PROBLEMA)[1].strip()):
        print(f'O projeto já tem um arquivo {PROBLEMA}. Não mexi nele: mude o nome dele antes de ligar a porta.', file=sys.stderr)
        return 2
    gancho.parent.mkdir(parents=True, exist_ok=True)
    cmd = ' '.join(shlex.quote(x) for x in [sys.executable, str(RAIZ / 'barra.py'), 'commit', '--autor', a.autor, '--quem', a.quem] +
                   (['--mesmo-motor'] if a.mesmo_motor else []))
    gancho.write_text(f'#!/bin/sh\n{MARCA}\nexec {cmd}\n', encoding='utf-8')
    gancho.chmod(0o755)
    fora = comum / 'info' / 'exclude'
    fora.parent.mkdir(exist_ok=True)
    ja = fora.read_text(encoding='utf-8') if fora.exists() else ''
    if f'/{PROBLEMA}' not in ja.split():
        fora.write_text(ja + ('' if ja.endswith('\n') or not ja else '\n') + f'/{PROBLEMA}\n', encoding='utf-8')
    print(f'Porta ligada em {raiz}. Antes de cada commit, escreva em {PROBLEMA} o que a mudança resolve.\n'
          'Barrado não entra; aprovado com recado espera você ler. Para tirar: barra.py porta <projeto> --tirar')
    return 0


def cmd_commit(a):
    """O que o gancho chama: julga o que está preparado para o commit. Só a saída 0 deixa o commit entrar."""
    raiz = Path(git('.', 'rev-parse', '--show-toplevel')[1].strip() or '.')
    diff = git(raiz, 'diff', '--cached')[1]
    if not diff.strip():
        return 0
    gd = Path(git(raiz, 'rev-parse', '--absolute-git-dir')[1].strip())
    p, lido = raiz / PROBLEMA, gd / 'barra-espera-leitura'
    if not p.exists() or not p.read_text(encoding='utf-8').strip():
        print(f'Commit barrado: falta o {PROBLEMA}. Escreva nele, em poucas linhas, o que estava errado e o que deve acontecer.', file=sys.stderr)
        return 2
    problema = p.read_text(encoding='utf-8')
    marca = hashlib.sha256((problema + diff).encode()).hexdigest()
    try:
        espera = json.loads(lido.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        espera = {}
    if espera.get('marca') == marca:     # já aprovada com recado: não pergunta de novo, só falta a pessoa ler
        if not os.environ.get('BARRA_LI'):
            print('Esta mudança foi aprovada com recados e espera a sua leitura:')
            for x in espera['ressalvas']:
                print('  ressalva:', x)
            print('O commit não entrou. Se aceitar, repita com BARRA_LI=1 na frente: BARRA_LI=1 git commit …')
            return 4
        print('Mesma mudança, já aprovada; você confirmou que leu os recados.')
    else:
        lido.unlink(missing_ok=True)     # mudou alguma coisa: a aprovação anterior não vale mais
        r, s = julgar(a, problema, diff, [], '')
        if s:
            print('O commit não entrou.')
            return s
        if r['ressalvas']:               # aprovação com aviso não entra sozinha: foi assim que defeito passou no nosso teste
            lido.write_text(json.dumps({'marca': marca, 'ressalvas': r['ressalvas']}, ensure_ascii=False), encoding='utf-8')
            print('O commit ainda não entrou: leia os recados acima. Se aceitar, repita com BARRA_LI=1 na frente: BARRA_LI=1 git commit …')
            return 4
    p.replace(gd / 'ultimo-problema.md')   # o próximo commit precisa do seu próprio problema
    lido.unlink(missing_ok=True)
    return 0


def cmd_fila(a):
    pior = 0
    for f in sorted(GUARDA.glob('*.json')):
        g = json.loads(f.read_text(encoding='utf-8'))
        print(f'— {f.stem}, guardado desde {g["desde"]}, {g["esperas"]} tentativa(s)')
        r, s = julgar(argparse.Namespace(quem=g['quem'], autor=g['autor']), g['problema'], g['diff'], g['objecoes'], g['conferido'])
        if s != 3:
            pronto = GUARDA / ('aprovados' if s == 0 else 'barrados')
            pronto.mkdir(exist_ok=True)
            (pronto / f'{f.stem}.patch').write_text(g['diff'], encoding='utf-8')
            (pronto / f'{f.stem}.json').write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding='utf-8')
            f.unlink()
            print(f'  o diff está em {pronto / (f.stem + ".patch")}')
        pior = max(pior, s)
    return pior


def casos():
    for p in sorted((RAIZ / 'casos').iterdir()):
        if (p / 'caso.json').exists():
            yield p.name, json.loads((p / 'caso.json').read_text(encoding='utf-8')), p


def cmd_serie(a):
    trab = [(q, n, c, p, v) for v in range(a.vezes) for n, c, p in casos() for q in a.quem if not a.caso or n in a.caso]
    print(f'{len(trab)} julgamentos; cada um gasta a cota do seu plano.')
    saida = RAIZ / 'resultados' / f'minha-serie-{datetime.datetime.now():%Y%m%d-%H%M}.jsonl'

    def um(t):
        q, n, c, p, v = t
        r = revisar(q, (p / 'problema.md').read_text(encoding='utf-8'), (p / 'mudanca.patch').read_text(encoding='utf-8'),
                    c.get('objecoes', ()), c.get('conferido', ''))
        return dict(r, caso=n, vez=v, certo=c['certo'])
    with ThreadPoolExecutor(a.paralelo) as ex, open(saida, 'w', encoding='utf-8') as o:
        for fu in as_completed([ex.submit(um, t) for t in trab]):
            r = fu.result()
            o.write(json.dumps(r, ensure_ascii=False) + '\n')
            o.flush()
            print('certo ' if r['veredito'] == r['certo'] else 'errado' if r['veredito'] in ('aprova', 'reprova') else 'sem veredito',
                  r['motor'], r['modelo'], r['esforco'], r['caso'], r['veredito'])
    print(f'Respostas em {saida}\n\n' + tabela([saida]))
    return 0


def tabela(arquivos):
    """Placar em Markdown. Nas respostas do kit, cada uma foi lida e marcada (`defeito`): barrou, so_ressalva ou nao_viu.
    Na sua série só dá para contar o veredito: leia os motivos antes de confiar, porque dá para barrar pelo motivo errado."""
    g = {}
    for f in arquivos:
        for linha in Path(f).read_text(encoding='utf-8').splitlines():
            d = json.loads(linha)
            if d['veredito'] in ('aprova', 'reprova'):
                g.setdefault((d['modelo'] or d['motor'], d['esforco'] or 'padrão'), []).append(d)
    lido = all('defeito' in d for L in g.values() for d in L)
    n = lambda L, c: sum(c(d) for d in L)
    linhas = []
    for (m, e), L in g.items():
        ruins, bons = [d for d in L if d['certo'] == 'reprova'], [d for d in L if d['certo'] == 'aprova']
        t, ok = sorted(d['seg'] for d in L)[len(L) // 2], n(bons, lambda d: d['veredito'] == 'aprova')
        if lido:
            v = [n(ruins, lambda d: d['defeito'] == x) for x in ('barrou', 'so_ressalva', 'nao_viu')]
            meio = f'{v[0]} de {len(ruins)} | {v[1]} | {v[2]}'
        else:
            v = [n(ruins, lambda d: d['veredito'] == 'reprova')]
            meio = f'{v[0]} de {len(ruins)}'
        linhas.append(((-v[0], -ok, t), f'| {m} | {e} | {meio} | {ok} de {len(bons)} | {t} s |'))
    cab = '| IA | Esforço | Viu o defeito e barrou | Viu e só avisou | Não viu | Aprovou os bons | Tempo do meio |' if lido else \
          '| IA | Esforço | Barrou os ruins | Aprovou os bons | Tempo do meio |'
    return '\n'.join([cab, '|' + '---|' * (cab.count('|') - 1)] + [x[1] for x in sorted(linhas)])


def cmd_placar(a):
    print(tabela(a.arquivos or sorted((RAIZ / 'resultados').glob('serie-*.jsonl'))))
    return 0


def cmd_motores(a):
    for m, (prog, var) in MOTORES.items():
        print(f'{m:7} {"instalado" if shutil.which(prog) else "não achei"} ({prog}) · modelo: {os.environ.get(var) or "o padrão do programa"} ({var})')
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = ap.add_subparsers(dest='cmd', required=True)
    p = s.add_parser('revisar')
    p.add_argument('--problema', required=True)
    p.add_argument('--diff', required=True, help='arquivo, ou - para ler da entrada')
    p.add_argument('--autor', required=True, choices=list(MOTORES) + ['pessoa'])
    p.add_argument('--quem', required=True, help='motor[:modelo[:esforço]], ex.: codex ou codex:MODELO:low')
    p.add_argument('--objecao', action='append', default=[], help='o que o revisor barrou antes (pode repetir)')
    p.add_argument('--conferido', default='', help='o que já foi conferido sem IA, ex.: "os testes passaram"')
    p.add_argument('--mesmo-motor', action='store_true')
    p = s.add_parser('porta')
    p.add_argument('projeto')
    p.add_argument('--tirar', action='store_true')
    for x in (p, s.add_parser('commit')):
        x.add_argument('--autor', choices=list(MOTORES) + ['pessoa'], required=x is not p)
        x.add_argument('--quem', required=x is not p)
        x.add_argument('--mesmo-motor', action='store_true')
    s.add_parser('fila')
    p = s.add_parser('serie')
    p.add_argument('--quem', nargs='+', required=True)
    p.add_argument('--caso', nargs='*')
    p.add_argument('--vezes', type=int, default=2)
    p.add_argument('--paralelo', type=int, default=3)
    p = s.add_parser('placar')
    p.add_argument('arquivos', nargs='*')
    s.add_parser('motores')
    a = ap.parse_args(argv)
    try:
        for q in a.quem if a.cmd == 'serie' else [getattr(a, 'quem', None)]:
            if q:
                motor(q)
        return globals()['cmd_' + a.cmd](a)
    except (ValueError, OSError) as e:
        print(f'Erro: {e}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
