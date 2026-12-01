# keeper.py — воротар, що "вчиться" на ударах гравця
import random

# Зони воріт мають номери 0..5:
#   0 | 1 | 2   (верх)
#   3 | 4 | 5   (низ)
ZONES = [0, 1, 2, 3, 4, 5]
ZONE_NAMES = ["верх-ліво", "верх-центр", "верх-право",
              "низ-ліво", "низ-центр", "низ-право"]

SUSPECT_LEVEL = 2.0   # з якого значення лічильника воротар "щось запідозрив"
SEQ_WEIGHT = 1.5      # наскільки воротар довіряє правилу "після зони A ви б'єте в B"
PATTERN_LEVEL = 1.5   # з якого значення воротар помітив таку звичку

# Звички гравця для кожного рівня. Живуть, поки відкрита гра:
# нова серія чи новий матч їх не стирає — воротар вас "пам'ятає".
HABITS = {}


def empty_table():
    # таблиця 6x6 з нулів
    return [[0.0] * len(ZONES) for _ in ZONES]


class Keeper:
    def __init__(self, skill=0.7, decay=0.8, base=0.5, level="medium"):
        self.skill = skill   # 0 = стрибає навмання, 1 = завжди за статистикою
        self.decay = decay   # наскільки швидко забуваються старі удари
        self.base = base     # базова вага кожної зони (щоб не було 100% передбачуваності)
        # after[a][b] — скільки разів після удару в зону a гравець бив у зону b
        # (таблиця спільна для всіх серій на цьому рівні)
        if level not in HABITS:
            HABITS[level] = empty_table()
        self.after = HABITS[level]
        self.reset()

    def reset(self):
        # нова серія: лічильник зон з нуля, а звички (after) залишаються
        self.history = [0.0] * len(ZONES)
        self.last = None     # зона попереднього удару (на початку — немає)

    def forget_habits(self):
        # повністю забути звички гравця (наприклад, для тестів)
        for row in self.after:
            for z in ZONES:
                row[z] = 0.0

    def expected(self):
        # оцінка кожної зони: як часто туди б'ють взагалі
        # + як часто туди б'ють саме після попередньої зони
        scores = list(self.history)
        if self.last is not None:
            for z in ZONES:
                scores[z] += SEQ_WEIGHT * self.after[self.last][z]
        return scores

    def choose_zone(self):
        # з ймовірністю skill воротар "думає" за статистикою
        if random.random() < self.skill:
            weights = [self.base + s for s in self.expected()]
            return random.choices(ZONES, weights=weights)[0]
        # інакше стрибає в випадкову зону
        return random.choice(ZONES)

    def update(self, shot_zone):
        # старі удари поступово забуваються
        for z in ZONES:
            self.history[z] *= self.decay
        # запам'ятовуємо новий удар
        self.history[shot_zone] += 1
        # запам'ятовуємо пару "попередня зона -> ця зона"
        if self.last is not None:
            row = self.after[self.last]
            for z in ZONES:
                row[z] *= self.decay
            row[shot_zone] += 1
        self.last = shot_zone

    def suspects(self):
        # повертає зону, яку воротар "запідозрив", або None
        scores = self.expected()
        top = max(ZONES, key=lambda z: scores[z])
        if scores[top] >= SUSPECT_LEVEL:
            return top
        return None

    def pattern(self):
        # звичка гравця: (попередня зона, куди він зазвичай б'є після неї) або None
        if self.last is None:
            return None
        row = self.after[self.last]
        nxt = max(ZONES, key=lambda z: row[z])
        if row[nxt] >= PATTERN_LEVEL:
            return self.last, nxt
        return None