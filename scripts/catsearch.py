"""Naive search baseline over the service catalogue: BM25 on Finnish Snowball stems of name + organisation + area + text."""
import re, csv, math, collections
import snowballstemmer
_stem = snowballstemmer.stemmer("finnish").stemWords
tok = lambda s: _stem(re.findall(r"\w+", s.lower()))
class BM25:
    def __init__(self, cat_csv, k1=1.5, b=0.75):
        csv.field_size_limit(10**9)
        self.cat = list(csv.DictReader(open(cat_csv))); self.k1, self.b = k1, b
        docs = [tok(" ".join([d["service"], d["service_en"], d["organisation"], d["area"], d["text"]])) for d in self.cat]
        self.df = collections.Counter(w for d in docs for w in set(d)); self.N = len(docs)
        self.len = [len(d) for d in docs]; self.avg = sum(self.len) / self.N
        self.tfs = [collections.Counter(d) for d in docs]
        self.inv = collections.defaultdict(list)
        for i, tf in enumerate(self.tfs):
            for w in tf: self.inv[w].append(i)
    def search(self, q, k=3):
        sc = collections.Counter()
        for w in set(tok(q)):
            if w not in self.df: continue
            idf = math.log(1 + (self.N - self.df[w] + .5) / (self.df[w] + .5))
            for i in self.inv[w]:
                f = self.tfs[i][w]; sc[i] += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
        return [self.cat[i] for i, _ in sc.most_common(k)]
