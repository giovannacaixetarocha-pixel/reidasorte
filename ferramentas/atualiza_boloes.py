"""Gera boloes.json a partir da extração do FalconLOT.

Uso: python3 -I ferramentas/atualiza_boloes.py extracao.json boloes.json
extracao.json = {"lista": ["<texto de cada article.lb-row.lb-venda>", ...],
                 "concursos": ["Lotofácil\\n\\nConcurso 3862 · quarta 23/12 · sorteio 21:00", ...],
                 (também aceita o formato antigo "Concurso 3100 · sorteio 01/01/2027")
                 "premios": [["3100", "1 Bilhão"], ...]}  (opcional)
"""
import sys, json, re
from datetime import date, datetime, timezone, timedelta
BR = timezone(timedelta(hours=-3))
MAP = [  # (palavra no nome do bolão / modalidade, chave, nome, cor)
 ('Mega da Virada','virada','Mega da Virada','#209869'),
 ('Lotofácil','lotofacil','Lotofácil','#930089'),
 ('Quina','quina','Quina','#260085'),
 ('+Milionária','mais','+Milionária','#1D3F8F'),
 ('Dia de Sorte','dds','Dia de Sorte','#CB852B'),
 ('Dupla Sena','dupla','Dupla Sena','#A61324'),
 ('Timemania','timemania','Timemania','#C9A400'),
 ('Mega-Sena','mega','Mega-Sena','#209869'),
 ('Loteca','loteca','Loteca','#A61324'),
 ('Super Sete','supersete','Super Sete','#A8CF45'),
]
ORDEM = ['mega','virada','lotofacil','quina','mais','dds','dupla','timemania','loteca','supersete']
# prêmios: lista [[concurso, "2 Milhões"], ...] lida na home do Loterias CAIXA
PREMIOS = {}
src, out = sys.argv[1], sys.argv[2]
d = json.load(open(src, encoding='utf-8'))
for conc_p, val in d.get('premios', []):
    PREMIOS[int(conc_p)] = 'R$ ' + val.strip()
old = {}
try: old = json.load(open(out, encoding='utf-8'))
except Exception: pass
boloes, concurso_por_mod, pend = [], {}, []
for t in d['lista']:
    t = re.sub(r'\s+', ' ', t.replace('Editar','').replace('REI DA SORTE LTDA',''))
    m = re.search(r'(\d+) (.*?) (\d+) jogos? \| (\d+) números(?: \+ (\d+) trevos)? \| (\d+) cotas (\d+) COTAS? RESTANTES? R\$ ([\d.,]+)/cota', t)
    if not m: print('IGNORADO:', t[:90]); continue
    conc, nome, j, dz, tr, c, r, v = m.groups()
    key = next((k for w,k,_,_ in MAP if w in nome), None)
    if key == 'mega' and 'Virada' in t: key = 'virada'
    if not key: pend.append((int(conc), nome, j, dz, tr, c, r, v)); continue
    nome = re.sub(r' \d+J-\d+D-\d+C$', '', nome)
    concurso_por_mod[key] = int(conc)
    boloes.append({'mod':key,'nome':nome,'jogos':int(j),'dezenas':dz+('+'+tr if tr else ''),
                   'cotas':int(c),'restantes':int(r),'valor':float(v.replace('.','').replace(',','.'))})
# bolões sem modalidade no nome (ex.: "Combo Plus"): descobre pelo número do concurso
for conc, nome, j, dz, tr, c, r, v in pend:
    key = next((k for k, cc in concurso_por_mod.items() if cc == conc), None)
    if not key: print('SEM MODALIDADE:', nome, conc); continue
    boloes.append({'mod':key,'nome':nome,'jogos':int(j),'dezenas':dz+('+'+tr if tr else ''),
                   'cotas':int(c),'restantes':int(r),'valor':float(v.replace('.','').replace(',','.'))})
def ano_do_sorteio(dia, mes):
    """O FalconLOT não informa o ano: usa o que deixa a data mais perto de hoje."""
    hoje = datetime.now(BR).date()
    datas = []
    for ano in (hoje.year - 1, hoje.year, hoje.year + 1):
        try: datas.append(date(ano, mes, dia))
        except ValueError: pass  # 29/02 em ano não bissexto
    return min(datas, key=lambda x: abs(x - hoje)).year
sorteios = {}  # concurso -> (data ISO, hora "HH:MM" ou None)
for blk in d.get('concursos', []):
    m = re.search(r'Concurso (\d+) · (?:sorteio )?(?:[^\W\d]+(?:-feira)? )?(\d{2})/(\d{2})(?:/(\d{4}))?(?: · sorteio (\d{2}:\d{2}))?', blk)
    if not m: print('CONCURSO NÃO LIDO:', blk[:90]); continue
    conc, dia, mes, ano, hora = m.groups()
    ano = ano or ano_do_sorteio(int(dia), int(mes))
    novo, atual = (f'{ano}-{mes}-{dia}', hora), sorteios.get(int(conc))
    if atual and atual != novo:
        # o FalconLOT às vezes traz duas datas para o mesmo concurso (ex.: Loteca 1291, 26/12 11:00 e 29/12):
        # vale a que tem hora; no empate, a mais cedo, para nunca oferecer bolão já fechado
        novo = min(atual, novo, key=lambda x: (x[1] is None, x))
        if atual[0] != f'{ano}-{mes}-{dia}': print('DUAS DATAS para o concurso', conc, '- usando', *filter(None, novo))
    sorteios[int(conc)] = novo
conc_out = {}
for key, conc in concurso_por_mod.items():
    nome, cor = next((n,cor) for _,k,n,cor in MAP if k == key)
    data, hora = sorteios.get(conc, (None, None))
    prev = old.get('concursos', {}).get(key, {})
    if data and not hora and key != 'virada' and prev.get('concurso') == conc:
        iso = prev['sorteio']  # sem hora nesta leitura: mantém o que já estava no catálogo
    elif data:
        hora = '11:00' if key == 'virada' else hora or '21:00'  # Mega da Virada 2026: 01/01/2027 às 11h (site da CAIXA)
        iso = f'{data}T{hora}:00-03:00'
    elif prev.get('concurso') == conc:
        iso = prev['sorteio']
    else:
        print('SEM DATA para', key, conc); continue
    conc_out[key] = {'nome':nome,'cor':cor,'concurso':conc,'sorteio':iso}
    if conc in PREMIOS: conc_out[key]['premio'] = PREMIOS[conc]
    elif prev.get('concurso') == conc and prev.get('premio'): conc_out[key]['premio'] = prev['premio']
res = {'atualizado': datetime.now(BR).isoformat(timespec='seconds'),
       'ordem': [k for k in ORDEM if k in conc_out], 'concursos': conc_out,
       'boloes': [b for b in boloes if b['mod'] in conc_out]}
json.dump(res, open(out,'w',encoding='utf-8'), ensure_ascii=False, indent=1)
print(len(res['boloes']), 'bolões;', ', '.join(f"{k} {v['concurso']} {v['sorteio'][:10]}" for k,v in conc_out.items()))
