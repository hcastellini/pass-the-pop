"""Download big answer lists from Wikidata (CC0) into raw/wikidata/<name>.json,
and PokéAPI's Pokémon name tables into raw/pokeapi/.

Queries go to QLever's full Wikidata mirror (qlever.dev), which is fast and complete; names come
from the items' English Wikipedia article titles, so every answer has an English article.

Usage: python3 -I tools/fetch_lists.py raw [name ...]

Each list keeps the English label, a few short English aliases and the number of
Wikipedia language editions that cover the item (sitelinks), which build_data.py
turns into a familiarity score. Lists are downloaded once; delete a file to refresh it.
"""
import sys, os, json, time, urllib.request, urllib.parse

UA = 'PassThePopDataBuild/1.0 (hobby party word game; python urllib)'
ENDPOINT = 'https://qlever.dev/api/wikidata'
PREFIXES = '''PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX wikibase: <http://wikiba.se/ontology#>
PREFIX schema: <http://schema.org/>
'''
ENWIKI = '?article schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> .'

def q(body, extra=''):
    return f'{PREFIXES}SELECT ?item ?article ?sl {extra} WHERE {{ {body}\n  ?item wikibase:sitelinks ?sl .\n  {ENWIKI} }}'

def humans(occs, min_sl, born=1900):
    v = ' '.join('wd:' + o for o in occs)
    return q(f'''VALUES ?occ {{ {v} }} ?item wdt:P106 ?occ; wikibase:sitelinks ?s0. FILTER(?s0 >= {min_sl})
  ?item wdt:P31 wd:Q5; wdt:P569 ?b. FILTER(?b >= "{born}-01-01T00:00:00Z"^^<http://www.w3.org/2001/XMLSchema#dateTime>)''')

def kinds(types, min_sl):
    v = ' '.join('wd:' + t for t in types)
    return q(f'VALUES ?t {{ {v} }} ?item wdt:P31 ?t; wikibase:sitelinks ?s0. FILTER(?s0 >= {min_sl})')

def league_players(league, min_sl):
    return q(f'''?team wdt:P118 wd:{league}. ?item wdt:P54 ?team; wikibase:sitelinks ?s0. FILTER(?s0 >= {min_sl})
  ?item wdt:P31 wd:Q5.''')

def universe(u, min_sl):
    return q(f'?item wdt:P1080 wd:{u}; wikibase:sitelinks ?s0. FILTER(?s0 >= {min_sl})')

QUERIES = {
    'movies': kinds(['Q11424', 'Q202866', 'Q24869', 'Q29168811', 'Q20650540'], 22),
    'animated_movies': kinds(['Q202866', 'Q29168811'], 15),
    'animated_tv': kinds(['Q581714', 'Q117467246'], 10),
    'tv': kinds(['Q5398426', 'Q581714', 'Q117467246', 'Q1259759', 'Q15416', 'Q526877', 'Q21191270'], 14),
    'anime': kinds(['Q63952888', 'Q1107', 'Q20650540'], 8),
    'games': kinds(['Q7889'], 14),
    'singers': humans(['Q177220', 'Q2252262', 'Q488205', 'Q639669', 'Q130857', 'Q753110'], 40, 1920),
    'bands': kinds(['Q215380', 'Q5741069', 'Q216337', 'Q641066', 'Q2088357', 'Q281643', 'Q56816954'], 18),
    'actors': humans(['Q33999', 'Q10800557', 'Q10798782', 'Q2405480'], 45, 1900),
    'soccer': humans(['Q937857'], 40, 1930),
    'tennis': humans(['Q10833314'], 35, 1930),
    'athletes': humans(['Q11513337', 'Q10843402', 'Q10841764', 'Q11338576', 'Q11303721', 'Q16947675', 'Q13381863', 'Q4144610', 'Q13382576', 'Q15117302'], 45, 1930),
    'nba': league_players('Q155223', 8),
    'nfl': league_players('Q1215884', 5),
    'mlb': league_players('Q1163715', 8),
    'nhl': league_players('Q1215892', 8),
    'marvel': q('VALUES ?u { wd:Q931597 wd:Q2246088 } ?item wdt:P1080 ?u; wikibase:sitelinks ?s0. FILTER(?s0 >= 4)'),
    'dc': universe('Q1152150', 4),
    'starwars': universe('Q19786052', 3),
    'mario': kinds(['Q33093124', 'Q33095807'], 0),
    'songs': kinds(['Q134556', 'Q7366', 'Q105543609'], 22),
    'books': kinds(['Q7725634', 'Q8261', 'Q47461344', 'Q571'], 35),
    'cars': q('''VALUES ?t { wd:Q3231690 wd:Q59773381 } ?item wdt:P31 ?t; wikibase:sitelinks ?s0. FILTER(?s0 >= 14)
  OPTIONAL { ?item wdt:P176 ?mk . ?mka schema:about ?mk ; schema:isPartOf <https://en.wikipedia.org/> . }''', '?mka'),
    'websites': kinds(['Q35127', 'Q620615', 'Q1668024', 'Q3220391', 'Q2715623'], 30),
}

def run(query, timeout=300):
    data = urllib.parse.urlencode({'query': query}).encode()
    req = urllib.request.Request(ENDPOINT, data=data, headers={'User-Agent': UA, 'Accept': 'application/sparql-results+json',
                                                               'Content-Type': 'application/x-www-form-urlencoded'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)['results']['bindings']

def title(url):
    """English Wikipedia article URL -> title. build_data.py removes notes like " (film)"."""
    return urllib.parse.unquote(url.rsplit('/wiki/', 1)[1]).replace('_', ' ')

def collect(rows):
    out = {}
    for r in rows:
        qid = r['item']['value'].rsplit('/', 1)[1]
        e = out.setdefault(qid, {'label': title(r['article']['value']), 'sl': int(float(r['sl']['value'])), 'alt': [], 'mk': ''})
        if 'mka' in r and not e['mk']: e['mk'] = title(r['mka']['value'])
    return out

POKEAPI = 'https://raw.githubusercontent.com/PokeAPI/pokeapi/master/data/v2/csv/'

if __name__ == '__main__':
    raw = sys.argv[1]
    names = sys.argv[2:] or list(QUERIES)
    os.makedirs(f'{raw}/pokeapi', exist_ok=True)
    for f in ('pokemon_species.csv', 'pokemon_species_names.csv'):
        if not os.path.exists(f'{raw}/pokeapi/{f}'):
            req = urllib.request.Request(POKEAPI + f, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=60) as r: open(f'{raw}/pokeapi/{f}', 'wb').write(r.read())
    os.makedirs(f'{raw}/wikidata', exist_ok=True)
    for n in names:
        path = f'{raw}/wikidata/{n}.json'
        if os.path.exists(path): print(n, 'already downloaded'); continue
        for attempt in range(3):
            try:
                t = time.time(); rows = run(QUERIES[n]); items = collect(rows)
                json.dump(items, open(path, 'w'), ensure_ascii=False)
                print(f'{n}: {len(items)} items in {time.time() - t:.0f}s'); break
            except Exception as e:
                print(n, 'failed:', e); time.sleep(10)
        time.sleep(1)
