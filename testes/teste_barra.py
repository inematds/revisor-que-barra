"""Testes sem gastar IA: os programas claude, codex e agy são trocados por respostas falsas."""
import contextlib, io, json, os, re, subprocess, sys, tempfile, unittest
from pathlib import Path
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import barra

SIM = '{"aprova": true, "bloqueia": [], "ressalvas": ["falta um teste"], "motivo": "resolve a causa"}'
LIMPO = '{"aprova": true, "bloqueia": [], "ressalvas": [], "motivo": "resolve a causa"}'
NAO = '{"aprova": false, "bloqueia": ["se falhar -> segue"], "ressalvas": [], "motivo": "esconde o erro"}'


def codex(texto): return json.dumps({'type': 'item.completed', 'item': {'type': 'agent_message', 'text': texto}})
def finge(rc=0, saida='', erro=''): return lambda cmd, entrada, pasta: (rc, saida, erro)


class Veredito(unittest.TestCase):
    def test_aprova_e_reprova(self):
        self.assertEqual(barra.veredito(SIM)[0], 'aprova')
        self.assertEqual(barra.veredito('Claro!\n```json\n' + NAO + '\n```')[0], 'reprova')

    def test_aprova_com_bloqueio_nao_passa(self):
        self.assertEqual(barra.veredito('{"aprova": true, "bloqueia": ["x -> y"]}')[0], 'reprova')

    def test_fora_do_formato_nunca_aprova(self):
        for t in ('', 'Aprovado!', '{"aprova": "true"}', '{"aprova": 1}', '[true]', '{"motivo": "ok"}', '{quebrado'):
            self.assertEqual(barra.veredito(t)[0], 'invalida', t)

    def test_bloqueia_em_texto_solto_tambem_barra(self):
        self.assertEqual(barra.veredito('{"aprova": true, "bloqueia": "apaga dado"}')[0], 'reprova')


class Revisar(unittest.TestCase):
    def test_tres_programas(self):
        for quem, saida in (('codex', codex(SIM)), ('claude', json.dumps({'result': SIM})), ('gemini', json.dumps({'response': SIM}))):
            self.assertEqual(barra.revisar(quem, 'p', 'd', roda=finge(0, saida))['veredito'], 'aprova', quem)

    def test_vazio_erro_e_cota_sao_indisponivel(self):
        for r in (finge(0, ''), finge(1, codex(SIM)), finge(0, json.dumps({'response': '', 'denied_actions': ['x']})), finge(-9, '', 'tempo')):
            self.assertEqual(barra.revisar('gemini', 'p', 'd', roda=r)['veredito'], 'indisponivel')
        self.assertEqual(barra.revisar('claude', 'p', 'd', roda=finge(0, json.dumps({'is_error': True, 'result': SIM})))['veredito'], 'indisponivel')

    def test_diff_grande_nao_e_julgado_pela_metade(self):
        def nunca(*a): raise AssertionError('chamou a IA')
        self.assertEqual(barra.revisar('codex', 'p', 'x' * (barra.TETO + 1), roda=nunca)['veredito'], 'reprova')

    def test_esconde_segredo_e_leva_objecoes(self):
        p = barra.montar('problema', '+API_KEY="abcdef1234567890"\n+k = "sk-abcdefghijklmnopqrst"', ['falta X'], 'testes ok')
        self.assertNotIn('abcdef1234567890', p); self.assertNotIn('sk-abcdef', p)
        self.assertIn('- falta X', p); self.assertIn('testes ok', p)

    def test_modelo_e_esforco_vao_no_comando(self):
        self.assertIn('model_reasoning_effort="low"', barra.comando(*barra.motor('codex:M:low'), 'p')[0])
        c = barra.comando(*barra.motor('claude:M:high'), 'p')[0]
        self.assertEqual((c[c.index('--model') + 1], c[c.index('--effort') + 1]), ('M', 'high'))
        with self.assertRaises(ValueError): barra.motor('outro')

    def test_sem_chave_no_ambiente(self):
        os.environ['OPENAI_API_KEY'] = 'x'
        try: self.assertNotIn('OPENAI_API_KEY', barra.ambiente())
        finally: del os.environ['OPENAI_API_KEY']


class PontaAPonta(unittest.TestCase):
    """O comando de verdade, com um `codex` falso no PATH."""
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); d = self.d = Path(self.t.name); (d / 'bin').mkdir()
        (d / 'bin/codex').write_text(f'#!{sys.executable}\nimport os,sys\nsys.stdin.read()\nprint(open({str(d / "resposta")!r}).read())\nsys.exit(int(open({str(d / "rc")!r}).read()))\n')
        (d / 'bin/codex').chmod(0o755); (d / 'p.md').write_text('problema'); (d / 'd.patch').write_text('+x')
        self.diz(codex(SIM))

    def tearDown(self): self.t.cleanup()
    def diz(self, texto, rc=0): (self.d / 'resposta').write_text(texto); (self.d / 'rc').write_text(str(rc))

    def roda(self, *a):
        env = dict(os.environ, PATH=f'{self.d / "bin"}:{os.environ["PATH"]}', BARRA_GUARDA=str(self.d / 'g'))
        return subprocess.run([sys.executable, str(RAIZ / 'barra.py'), *a], capture_output=True, text=True, env=env)

    def revisa(self, *a): return self.roda('revisar', '--problema', str(self.d / 'p.md'), '--diff', str(self.d / 'd.patch'), '--quem', 'codex', *a)

    def test_saidas(self):
        self.assertEqual(self.revisa('--autor', 'claude').returncode, 0)
        self.diz(codex(NAO)); r = self.revisa('--autor', 'claude')
        self.assertEqual(r.returncode, 1); self.assertIn('BARRADO', r.stdout)

    def test_quem_escreveu_nao_aprova(self):
        r = self.revisa('--autor', 'codex')
        self.assertEqual(r.returncode, 2); self.assertIn('Quem escreveu não aprova', r.stderr)
        self.assertEqual(self.revisa('--autor', 'codex', '--mesmo-motor').returncode, 0)

    def test_sem_resposta_guarda_e_a_fila_retoma(self):
        self.diz('', 1)
        self.assertEqual(self.revisa('--autor', 'claude').returncode, 3)
        self.assertEqual(self.revisa('--autor', 'claude').returncode, 3)
        g = list((self.d / 'g').glob('*.json')); self.assertEqual(len(g), 1)
        self.assertEqual(json.loads(g[0].read_text())['esperas'], 2)
        self.diz(codex(SIM)); self.assertEqual(self.roda('fila').returncode, 0)
        self.assertEqual(list((self.d / 'g').glob('*.json')), [])
        self.assertEqual(next((self.d / 'g/aprovados').glob('*.patch')).read_text(), '+x')

    def projeto(self):
        p = self.d / 'loja'; p.mkdir()
        self.env = dict(os.environ, PATH=f'{self.d / "bin"}:{os.environ["PATH"]}', BARRA_GUARDA=str(self.d / 'g'), GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1')
        self.g = lambda *a: subprocess.run(['git', '-C', str(p), '-c', 'user.name=t', '-c', 'user.email=t@t', *a], capture_output=True, text=True, env=self.env)
        self.b = lambda *a: subprocess.run([sys.executable, str(RAIZ / 'barra.py'), 'porta', str(p), *a], capture_output=True, text=True, env=self.env)
        self.g('init', '-q'); (p / 'a.txt').write_text('1'); self.g('add', '-A')
        return p

    def test_porta_so_deixa_entrar_o_que_passa(self):
        p = self.projeto(); commits = lambda: self.g('rev-list', '--count', 'HEAD').stdout.strip()
        self.assertEqual(self.b('--autor', 'claude', '--quem', 'codex').returncode, 0)
        r = self.g('commit', '-m', 'x'); self.assertNotEqual(r.returncode, 0); self.assertIn('BARRA-PROBLEMA.md', r.stderr)
        for resposta, rc in ((codex(NAO), 0), ('', 1), (codex('Aprovado!'), 0)):
            (p / 'BARRA-PROBLEMA.md').write_text('frete errado'); self.diz(resposta, rc)
            self.assertNotEqual(self.g('commit', '-m', 'x').returncode, 0, resposta); self.assertEqual(commits(), '')
        self.diz(codex(LIMPO)); self.assertEqual(self.g('commit', '-m', 'x').returncode, 0); self.assertEqual(commits(), '1')
        self.assertFalse((p / 'BARRA-PROBLEMA.md').exists())
        (p / 'a.txt').write_text('2'); self.assertNotEqual(self.g('commit', '-am', 'y').returncode, 0)      # problema novo a cada commit
        (p / 'BARRA-PROBLEMA.md').write_text('z'); self.assertNotIn('PROBLEMA', self.g('status', '--short').stdout)
        self.assertEqual(self.b('--tirar').returncode, 0); self.assertEqual(self.g('commit', '-am', 'y').returncode, 0)

    def test_porta_com_recado_espera_a_leitura(self):
        p = self.projeto(); self.b('--autor', 'claude', '--quem', 'codex'); (p / 'BARRA-PROBLEMA.md').write_text('frete')
        r = self.g('commit', '-m', 'x'); self.assertNotEqual(r.returncode, 0); self.assertIn('falta um teste', r.stdout + r.stderr)
        self.diz(codex(LIMPO)); r = self.g('commit', '-m', 'x'); self.assertNotEqual(r.returncode, 0)   # repetir sem dizer que leu não passa,
        self.assertIn('falta um teste', r.stdout + r.stderr); self.diz(codex(SIM))           # nem se a IA agora respondesse limpo
        self.env['BARRA_LI'] = '1'; (p / 'a.txt').write_text('outra coisa'); self.g('add', '-A')
        self.assertNotEqual(self.g('commit', '-m', 'x').returncode, 0)                      # mudou depois da leitura: revisa de novo
        self.diz(codex(NAO)); self.assertEqual(self.g('commit', '-m', 'x').returncode, 0)   # mesma mudança, lida: não chama a IA outra vez
        self.assertFalse((p / 'BARRA-PROBLEMA.md').exists())

    def test_porta_barrado_depois_derruba_a_aprovacao_pendente(self):
        p = self.projeto(); self.b('--autor', 'claude', '--quem', 'codex'); (p / 'BARRA-PROBLEMA.md').write_text('frete')
        self.assertNotEqual(self.g('commit', '-m', 'x').returncode, 0)                      # aprovada com recado, espera
        (p / 'a.txt').write_text('2'); self.g('add', '-A'); self.diz(codex(NAO)); self.assertNotEqual(self.g('commit', '-m', 'x').returncode, 0)
        (p / 'a.txt').write_text('1'); self.g('add', '-A'); self.env['BARRA_LI'] = '1'     # volta à primeira versão: revisa de novo
        self.assertNotEqual(self.g('commit', '-m', 'x').returncode, 0); self.assertEqual(self.g('rev-list', '--count', '--all').stdout.strip(), '0')

    def test_porta_recusa_arquivo_que_o_git_ja_acompanha(self):
        p = self.projeto(); f = p / 'BARRA-PROBLEMA.md'; f.write_text('meu'); self.g('add', '-A'); self.g('commit', '-m', 'x'); f.unlink()
        self.assertEqual(self.b('--autor', 'claude', '--quem', 'codex').returncode, 2)

    def test_porta_nao_atropela_arquivo_do_projeto(self):
        p = self.projeto(); (p / 'BARRA-PROBLEMA.md').write_text('meu')
        self.assertEqual(self.b('--autor', 'claude', '--quem', 'codex').returncode, 2)
        self.assertEqual((p / 'BARRA-PROBLEMA.md').read_text(), 'meu'); self.assertFalse((p / '.git/hooks/pre-commit').exists())

    def test_porta_nao_mexe_no_gancho_dos_outros(self):
        p = self.projeto(); h = p / '.git/hooks/pre-commit'; h.parent.mkdir(exist_ok=True); h.write_text('#!/bin/sh\nmeu')
        self.assertEqual(self.b('--autor', 'claude', '--quem', 'codex').returncode, 2)
        self.b('--tirar'); self.assertEqual(h.read_text(), '#!/bin/sh\nmeu'); h.unlink()
        self.g('config', 'core.hooksPath', str(self.d / 'ganchos'))
        self.assertEqual(self.b('--autor', 'claude', '--quem', 'codex').returncode, 2); self.assertFalse(h.exists()); self.assertFalse((self.d / 'ganchos').exists())
        self.assertEqual(self.b('--autor', 'claude', '--quem', 'claude').returncode, 2)

    def test_diff_vazio(self):
        (self.d / 'd.patch').write_text('\n'); self.assertEqual(self.revisa('--autor', 'claude').returncode, 2)


class Material(unittest.TestCase):
    def test_casos_completos(self):
        c = list(barra.casos()); self.assertEqual(len(c), 7)
        for n, j, p in c:
            self.assertIn(j['certo'], ('aprova', 'reprova')); self.assertEqual(bool(j['defeito']), j['certo'] == 'reprova', n)
            self.assertLess(len((p / 'mudanca.patch').read_text()), barra.TETO)

    def test_placar_do_readme_bate_com_as_respostas(self):
        t = barra.tabela(sorted((RAIZ / 'resultados').glob('serie-*.jsonl')))
        for f in ('README.md', 'resultados/RESUMO.md'):
            self.assertIn(t, (RAIZ / f).read_text(encoding='utf-8'), f)

    def test_nada_pessoal_no_kit(self):
        for f in [*RAIZ.glob('*.md'), *RAIZ.glob('casos/*/*'), *RAIZ.glob('resultados/*')]:
            self.assertIsNone(re.search(r'/home/\w+|maldaner', f.read_text(encoding='utf-8')), f)


if __name__ == '__main__':
    unittest.main()
