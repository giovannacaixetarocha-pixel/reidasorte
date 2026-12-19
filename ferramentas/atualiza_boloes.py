"""Gera boloes.json a partir da extração do FalconLOT.

Uso: python3 -I ferramentas/atualiza_boloes.py extracao.json boloes.json
extracao.json = {"lista": ["<texto de cada article.lb-row.lb-venda>", ...],
                 "concursos": ["Mega-Sena\\nConcurso 3100 · sorteio 01/01/2027", ...],
                 "premios": [["3100", "1 Bilhão"], ...]}  (opcional)
"""
import sys, json, re
from datetime import datetime, timezone, timedelta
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
sorteios = {}
for blk in d.get('concursos', []):
    m = re.search(r'(.+?)\s*\n?\s*Concurso (\d+) · sorteio (\d{2})/(\d{2})/(\d{4})', blk)
    if m: sorteios[int(m.group(2))] = (m.group(1).strip(), f'{m.group(5)}-{m.group(4)}-{m.group(3)}')
conc_out = {}
for key, conc in concurso_por_mod.items():
    nome, cor = next((n,cor) for _,k,n,cor in MAP if k == key)
    data = sorteios.get(conc, (None, None))[1]
    prev = old.get('concursos', {}).get(key, {})
    if data:
        hora = '11:00' if key == 'virada' else '21:00'  # Mega da Virada 2026: 01/01/2027 às 11h (site da CAIXA)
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
