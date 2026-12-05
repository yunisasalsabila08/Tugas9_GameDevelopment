import random

ACTIONS = ["makan", "istirahat", "cari_sumber_daya", "lawan", "kabur", "jelajah"]


class NPC:
    def __init__(self):
        self.health = 100
        self.hunger = 20       # 0 = kenyang, 100 = sangat lapar
        self.energy = 100
        self.food = 2          # persediaan makanan
        self.enemy_dist = None  # None = tidak ada musuh; 0-100 = jarak
        self.enemy_power = 0    # kekuatan musuh 0-100

    @property
    def enemy_near(self):
        return self.enemy_dist is not None and self.enemy_dist <= 40

    def clamp(self):
        self.health = max(0, min(100, self.health))
        self.hunger = max(0, min(100, self.hunger))
        self.energy = max(0, min(100, self.energy))
        self.food = max(0, self.food)


def apply_action(npc, action, rng):
    """Efek tindakan NPC terhadap kondisi permainan."""
    if action == "makan":
        if npc.food > 0:
            npc.food -= 1
            npc.hunger -= 40
            npc.health += 5
    elif action == "istirahat":
        npc.energy += 35
        npc.health += 5
    elif action == "cari_sumber_daya":
        npc.energy -= 10
        if rng.random() < 0.7:
            npc.food += 1
    elif action == "lawan":
        npc.energy -= 15
        if npc.enemy_dist is not None:
            if npc.health + 20 >= npc.enemy_power:   # menang
                npc.health -= npc.enemy_power * 0.2
                npc.enemy_dist = None
                npc.enemy_power = 0
            else:                                    # kalah telak
                npc.health -= npc.enemy_power * 0.6
    elif action == "kabur":
        npc.energy -= 10
        if npc.enemy_dist is not None:
            npc.enemy_dist += 40
            if npc.enemy_dist > 100:
                npc.enemy_dist = None
                npc.enemy_power = 0
    elif action == "jelajah":
        npc.energy -= 8
        if rng.random() < 0.3:
            npc.food += 1

    # Perubahan kondisi alami tiap giliran
    npc.hunger += 8
    npc.energy -= 3
    if npc.hunger > 90:
        npc.health -= 8           # kelaparan melukai
    if npc.energy <= 0:
        npc.health -= 5           # kelelahan melukai
    if npc.enemy_dist is not None and action not in ("lawan", "kabur"):
        npc.enemy_dist -= 20      # musuh mendekat
        if npc.enemy_dist <= 0:
            npc.health -= npc.enemy_power * 0.4
            npc.enemy_dist = 5
    # Musuh muncul acak
    if npc.enemy_dist is None and rng.random() < 0.25:
        npc.enemy_dist = rng.randint(30, 80)
        npc.enemy_power = rng.randint(30, 90)
    npc.clamp()


class DTNode:
    """Node keputusan: jika test(npc) True -> yes, selain itu -> no."""
    def __init__(self, test, yes, no):
        self.test, self.yes, self.no = test, yes, no

    def decide(self, npc):
        branch = self.yes if self.test(npc) else self.no
        return branch.decide(npc)


class DTLeaf:
    def __init__(self, action):
        self.action = action

    def decide(self, npc):
        return self.action


class DecisionTreeAI:
    name = "Decision Tree"

    def __init__(self):
        L = DTLeaf
        # Cabang ada musuh dekat
        fight_or_flee = DTNode(
            lambda n: n.health < 30 or n.enemy_power > n.health + 20,
            L("kabur"), L("lawan"))
        # Cabang aman
        hungry = DTNode(lambda n: n.food > 0, L("makan"), L("cari_sumber_daya"))
        tired_or_low_food = DTNode(
            lambda n: n.energy < 30, L("istirahat"),
            DTNode(lambda n: n.food < 2, L("cari_sumber_daya"), L("jelajah")))
        safe = DTNode(lambda n: n.hunger > 60, hungry, tired_or_low_food)
        self.root = DTNode(lambda n: n.enemy_near, fight_or_flee, safe)

    def decide(self, npc):
        return self.root.decide(npc)


SUCCESS, FAILURE = "SUCCESS", "FAILURE"


class Selector:
    """Coba anak satu per satu sampai ada yang SUCCESS."""
    def __init__(self, *children):
        self.children = children

    def run(self, npc, out):
        for c in self.children:
            if c.run(npc, out) == SUCCESS:
                return SUCCESS
        return FAILURE


class Sequence:
    """Semua anak harus SUCCESS."""
    def __init__(self, *children):
        self.children = children

    def run(self, npc, out):
        for c in self.children:
            if c.run(npc, out) == FAILURE:
                return FAILURE
        return SUCCESS


class Condition:
    def __init__(self, fn):
        self.fn = fn

    def run(self, npc, out):
        return SUCCESS if self.fn(npc) else FAILURE


class Action:
    def __init__(self, name):
        self.name = name

    def run(self, npc, out):
        out.append(self.name)
        return SUCCESS


class BehaviourTreeAI:
    name = "Behaviour Tree"

    def __init__(self):
        self.root = Selector(
            # Prioritas 1: bertahan dari musuh
            Sequence(
                Condition(lambda n: n.enemy_near),
                Selector(
                    Sequence(Condition(lambda n: n.health < 30 or n.enemy_power > n.health + 20),
                             Action("kabur")),
                    Action("lawan"))),
            # Prioritas 2: kelaparan
            Sequence(
                Condition(lambda n: n.hunger > 60),
                Selector(
                    Sequence(Condition(lambda n: n.food > 0), Action("makan")),
                    Action("cari_sumber_daya"))),
            # Prioritas 3: lelah
            Sequence(Condition(lambda n: n.energy < 30), Action("istirahat")),
            # Prioritas 4: stok makanan menipis
            Sequence(Condition(lambda n: n.food < 2), Action("cari_sumber_daya")),
            # Default
            Action("jelajah"),
        )

    def decide(self, npc):
        out = []
        self.root.run(npc, out)
        return out[0]


def tri(x, a, b, c):
    """Fungsi keanggotaan segitiga."""
    if x <= a or x >= c:
        return 0.0
    return (x - a) / (b - a) if x < b else (c - x) / (c - b)


def shoulder_left(x, a, b):
    """1 sampai a, turun linear ke 0 di b."""
    if x <= a:
        return 1.0
    if x >= b:
        return 0.0
    return (b - x) / (b - a)


def shoulder_right(x, a, b):
    """0 sampai a, naik linear ke 1 di b."""
    if x <= a:
        return 0.0
    if x >= b:
        return 1.0
    return (x - a) / (b - a)


class FuzzyLogicAI:
    name = "Fuzzy Logic"

    def fuzzify(self, n):
        enemy_dist = 100 if n.enemy_dist is None else n.enemy_dist
        has_enemy = 0.0 if n.enemy_dist is None else 1.0
        return {
            "health_low":  shoulder_left(n.health, 25, 55),
            "health_high": shoulder_right(n.health, 45, 75),
            "hunger_low":  shoulder_left(n.hunger, 20, 50),
            "hunger_high": shoulder_right(n.hunger, 50, 80),
            "energy_low":  shoulder_left(n.energy, 20, 50),
            "enemy_near":  shoulder_left(enemy_dist, 20, 60) * has_enemy,
            "enemy_strong": shoulder_right(n.enemy_power, 40, 80) * has_enemy,
            "enemy_weak":  shoulder_left(n.enemy_power, 30, 60) * has_enemy,
            "food_low":    shoulder_left(n.food, 0, 2),
            "food_ok":     shoulder_right(n.food, 0, 2),
        }

    def decide(self, npc):
        f = self.fuzzify(npc)
        AND, OR = min, max
        strength = {a: 0.0 for a in ACTIONS}

        # Aturan fuzzy (IF ... THEN ...) -> agregasi dengan OR (max)
        rules = [
            # kabur: musuh dekat DAN (musuh kuat ATAU kesehatan rendah)
            ("kabur", AND(f["enemy_near"], OR(f["enemy_strong"], f["health_low"]))),
            # lawan: musuh dekat DAN musuh lemah DAN kesehatan tinggi
            ("lawan", AND(f["enemy_near"], AND(f["enemy_weak"], f["health_high"]))),
            # makan: lapar DAN makanan cukup
            ("makan", AND(f["hunger_high"], f["food_ok"]) * (1 - f["enemy_near"])),
            # cari sumber daya: (lapar DAN makanan sedikit) ATAU makanan sedikit
            ("cari_sumber_daya", OR(AND(f["hunger_high"], f["food_low"]),
                                    0.5 * f["food_low"]) * (1 - f["enemy_near"])),
            # istirahat: energi rendah
            ("istirahat", f["energy_low"] * (1 - f["enemy_near"])),
            # jelajah: aman, kenyang, sehat
            ("jelajah", AND(f["hunger_low"], f["food_ok"]) * (1 - f["enemy_near"]) * 0.4),
        ]
        for action, degree in rules:
            strength[action] = max(strength[action], degree)

        best = max(strength, key=strength.get)
        return best if strength[best] > 0 else "jelajah"


class MarkovAI:
    name = "Markov System"

    # Matriks transisi dasar P(aksi berikutnya | aksi sekarang)
    BASE = {
        "makan":            {"makan": .05, "istirahat": .25, "cari_sumber_daya": .25, "lawan": .05, "kabur": .05, "jelajah": .35},
        "istirahat":        {"makan": .15, "istirahat": .20, "cari_sumber_daya": .20, "lawan": .05, "kabur": .05, "jelajah": .35},
        "cari_sumber_daya": {"makan": .30, "istirahat": .15, "cari_sumber_daya": .20, "lawan": .05, "kabur": .05, "jelajah": .25},
        "lawan":            {"makan": .15, "istirahat": .30, "cari_sumber_daya": .10, "lawan": .20, "kabur": .10, "jelajah": .15},
        "kabur":            {"makan": .10, "istirahat": .35, "cari_sumber_daya": .10, "lawan": .05, "kabur": .20, "jelajah": .20},
        "jelajah":          {"makan": .10, "istirahat": .15, "cari_sumber_daya": .30, "lawan": .05, "kabur": .05, "jelajah": .35},
    }

    def __init__(self, seed=7):
        self.state = "jelajah"
        self.rng = random.Random(seed)

    def modifier(self, n):
        """Bobot kontekstual pada tiap baris transisi (agar tetap masuk akal)."""
        w = {a: 1.0 for a in ACTIONS}
        if n.enemy_near:
            weak = n.health < 30 or n.enemy_power > n.health + 20
            w["kabur" if weak else "lawan"] *= 12
            for a in ("makan", "istirahat", "cari_sumber_daya", "jelajah"):
                w[a] *= 0.2
        else:
            w["lawan"] *= 0.05
            w["kabur"] *= 0.05
            if n.hunger > 60:
                w["makan" if n.food > 0 else "cari_sumber_daya"] *= 10
            if n.energy < 30:
                w["istirahat"] *= 10
            if n.food < 2:
                w["cari_sumber_daya"] *= 2
        return w

    def decide(self, npc):
        row = self.BASE[self.state]
        w = self.modifier(npc)
        probs = {a: row[a] * w[a] for a in ACTIONS}
        total = sum(probs.values())
        probs = {a: p / total for a, p in probs.items()}   # normalisasi
        self.state = self.rng.choices(list(probs), weights=list(probs.values()))[0]
        return self.state


def simulate(ai, steps=20, seed=42, verbose=True):
    rng = random.Random(seed)          # dunia identik untuk semua AI
    npc = NPC()
    if verbose:
        print(f"\n=== {ai.name} ===")
        print(f"{'T':>2} | {'HP':>3} {'Lpr':>3} {'Enr':>3} {'Fod':>3} | {'Musuh':>9} | Aksi")
    for t in range(1, steps + 1):
        action = ai.decide(npc)
        enemy = "-" if npc.enemy_dist is None else f"d{int(npc.enemy_dist)}/p{npc.enemy_power}"
        if verbose:
            print(f"{t:>2} | {int(npc.health):>3} {int(npc.hunger):>3} {int(npc.energy):>3} "
                  f"{npc.food:>3} | {enemy:>9} | {action}")
        apply_action(npc, action, rng)
        if npc.health <= 0:
            if verbose:
                print(f"   NPC mati pada giliran {t}.")
            return t, npc
    if verbose:
        print(f"   NPC bertahan hidup. HP akhir: {int(npc.health)}")
    return steps, npc


if __name__ == "__main__":
    agents = [DecisionTreeAI(), BehaviourTreeAI(), FuzzyLogicAI(), MarkovAI()]
    for ai in agents:
        simulate(ai)

    print("\n=== Ringkasan (50 giliran, 100 dunia acak) ===")
    for make in (DecisionTreeAI, BehaviourTreeAI, FuzzyLogicAI, MarkovAI):
        survived, hp = 0, 0
        for s in range(100):
            t, npc = simulate(make(), steps=50, seed=s, verbose=False)
            if npc.health > 0:
                survived += 1
                hp += npc.health
        avg = hp / survived if survived else 0
        print(f"{make.name:<15}: bertahan {survived:>3}/100 | rata-rata HP akhir {avg:5.1f}")
