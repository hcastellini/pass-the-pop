import sys, gzip, msgpack, zipfile, io, csv, collections
raw = sys.argv[1]
d = msgpack.load(gzip.open(raw+'/wordfreq/large_en.msgpack.gz','rb'), raw=False, strict_map_key=False)
print('wordfreq header', d[0], 'buckets', len(d)-1, 'words', sum(len(b) for b in d[1:]))
zipf = {}
for i,b in enumerate(d[1:]):
    for w in b: zipf.setdefault(w, 9 - i/100)
for w in ['the','family','easily','wilily','aardvark','dog','shakshuka','quokka','serow']: print(w, zipf.get(w))
enable = [l.strip() for l in open(raw+'/enable/enable1.txt') if l.strip()]
print('enable', len(enable), 'with freq', sum(1 for w in enable if w in zipf))
print('ily words', sum(1 for w in enable if w.endswith('ily')), 'in freq', sum(1 for w in enable if w.endswith('ily') and w in zipf))
cmu = sum(1 for l in open(raw+'/cmudict/cmudict.dict', encoding='latin-1'))
print('cmu lines', cmu)
z = zipfile.ZipFile(raw+'/geonames/cities15000.zip'); n = z.namelist(); print('zip', n)
rows = [l.split('\t') for l in z.read(n[0]).decode('utf-8').splitlines()]
print('cities', len(rows), 'cols', len(rows[0]))
pops = sorted((int(r[14]) for r in rows), reverse=True)
for t in [30000,50000,100000]: print('pop>=',t, sum(1 for p in pops if p>=t))
print(rows[0][:3], rows[0][8], rows[0][14])
cc = collections.Counter(r[8] for r in rows if int(r[14])>=30000); print('countries with >=25 cities >=30k:', sum(1 for c,v in cc.items() if v>=25))
ci = [l.rstrip('\n').split('\t') for l in open(raw+'/geonames/countryInfo.txt', encoding='utf-8') if not l.startswith('#')]
print('countryInfo rows', len(ci), ci[0][:9], ci[0][17] if len(ci[0])>17 else '')
names = collections.defaultdict(float)
for r in csv.DictReader(open(raw+'/ssa/baby-names.csv')): names[(r['name'], r['sex'])] += float(r['percent'])
print('distinct name/sex', len(names), 'girls', sum(1 for k in names if k[1]=='girl'), 'boys', sum(1 for k in names if k[1]=='boy'))
