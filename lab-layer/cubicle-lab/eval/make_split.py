# No model calls. Seeded stratified split of the 30 elements: dev 10 (gates may be tuned on it), test 20 (untouched).
import random, sys
from common import save
from elements import E
SEED = 20261130
PUBLIC = {"E5", "E8", "E15", "E16", "E17", "E22", "E23", "E38"}   # public-facing roles (strata)
rng = random.Random(SEED)
strata = {"public": [e for e in E if e[1] in PUBLIC], "internal": [e for e in E if e[1] not in PUBLIC]}
dev, test = [], []
for name, lst in sorted(strata.items()):
    lst = sorted(lst, key=lambda e: e[0]); rng.shuffle(lst)
    k = round(len(lst) * 10 / 30)          # proportional share of the 10 dev items
    dev += [e[0] for e in lst[:k]]; test += [e[0] for e in lst[k:]]
# force exactly 10 dev
while len(dev) > 10: test.append(dev.pop())
while len(dev) < 10: dev.append(test.pop())
save("split.json", {"seed": SEED, "method": "stratified (public/internal), proportional, shuffled with random.Random(seed) over id-sorted lists", "dev": sorted(dev), "test": sorted(test), "strata_sizes": {k: len(v) for k, v in strata.items()}})
print("dev", sorted(dev)); print("test", len(test))
