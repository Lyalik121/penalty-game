# sound.py — звуки гри: синтезуємо їх самі (math + wave) і граємо через winsound
# Тільки стандартна бібліотека. На не-Windows гра просто мовчить.
import math
import os
import random
import struct
import tempfile
import wave

try:
    import winsound
except ImportError:          # не Windows
    winsound = None

RATE = 22050                 # частота дискретизації: стільки значень на 1 секунду
FOLDER = os.path.join(tempfile.gettempdir(), "penalty_sounds")


# ---------- "цеглинки" для звуків ----------

def noise(sec):
    # білий шум — випадкові значення від -1 до 1
    return [random.uniform(-1, 1) for _ in range(int(RATE * sec))]


def lowpass(samples, k):
    # згладжує сигнал: прибирає високі частоти (k від 0 до 1, менше = глухіше)
    out, y = [], 0.0
    for s in samples:
        y += k * (s - y)
        out.append(y)
    return out


def thump(sec, f_start, f_end):
    # глухий "бум": синус, частота якого падає від f_start до f_end
    out, phase = [], 0.0
    n = int(RATE * sec)
    for i in range(n):
        t = i / n
        f = f_start + (f_end - f_start) * t
        phase += 2 * math.pi * f / RATE
        out.append(math.sin(phase) * math.exp(-6 * t))
    return out


def envelope(samples, attack, release):
    # плавне наростання на початку (attack, с) і згасання в кінці (release, с)
    n = len(samples)
    a, r = int(RATE * attack), int(RATE * release)
    out = []
    for i, s in enumerate(samples):
        g = 1.0
        if a and i < a:
            g = i / a
        if r and i > n - r:
            g = min(g, (n - i) / r)
        out.append(s * g)
    return out


def decay(samples, speed):
    # швидке згасання (як у удару чи шлепка)
    n = len(samples)
    return [s * math.exp(-speed * i / n) for i, s in enumerate(samples)]


def mix(*parts):
    # накладає кілька звуків один на одного: (сигнал, гучність, зсув у секундах)
    length = max(int(RATE * shift) + len(s) for s, vol, shift in parts)
    out = [0.0] * length
    for s, vol, shift in parts:
        start = int(RATE * shift)
        for i, v in enumerate(s):
            out[start + i] += v * vol
    return out


def crowd(sec, k):
    # гул трибун: шум, згладжений двічі, з повільним "хвилюванням" гучності
    s = lowpass(lowpass(noise(sec), k), k)
    peak = max(abs(v) for v in s) or 1
    return [v / peak * (0.8 + 0.2 * math.sin(i / RATE * 9)) for i, v in enumerate(s)]


def whistle(sec):
    # свисток: висока нота з "тремтінням" (кулька всередині свистка)
    out = []
    for i in range(int(RATE * sec)):
        t = i / RATE
        trill = 0.8 + 0.2 * math.sin(2 * math.pi * 30 * t)
        out.append(math.sin(2 * math.pi * 1900 * t) * trill)
    return envelope(out, 0.04, 0.08)


def tone(freq, sec):
    # м'яка нота як у дзвіночка: основний тон + тихий обертон, швидко згасає
    out = []
    for i in range(int(RATE * sec)):
        t = i / RATE
        v = math.sin(2 * math.pi * freq * t) + 0.3 * math.sin(2 * math.pi * 2 * freq * t)
        out.append(v * math.exp(-5 * t))
    return envelope(out, 0.005, 0.05)


# ---------- самі звуки гри ----------

# гучність кожного звуку (0..1); winsound не вміє міняти гучність,
# тому вона "зашита" прямо у файл
VOLUME = {"kick": 0.45, "goal": 0.3, "save": 0.35, "miss": 0.22, "whistle": 0.15, "final": 0.15}


def make_sounds():
    return {
        # удар ногою: м'який глухий "бум"
        "kick": thump(0.12, 110, 50),
        # гол: тихий шелест сітки + весела мелодія вгору (до-мі-соль-до)
        "goal": mix((decay(lowpass(noise(0.2), 0.12), 6), 0.3, 0),
                    (tone(523, 0.5), 0.7, 0.05),
                    (tone(659, 0.5), 0.7, 0.17),
                    (tone(784, 0.5), 0.7, 0.29),
                    (tone(1047, 0.9), 0.8, 0.41)),
        # сейв: щільний глухий удар у рукавиці + дві ноти вниз ("там-там")
        "save": mix((thump(0.16, 90, 45), 1.0, 0),
                    (decay(lowpass(noise(0.04), 0.15), 8), 0.5, 0),
                    (tone(392, 0.35), 0.35, 0.12),
                    (tone(294, 0.6), 0.35, 0.3)),
        # м'яч повз ворота: тихе низьке "о-ох"
        "miss": envelope(crowd(0.9, 0.03), 0.2, 0.6),
        # свисток на початку гри
        "whistle": whistle(0.3),
        # фінальний свисток: два коротких і один довгий
        "final": mix((whistle(0.15), 1.0, 0), (whistle(0.15), 1.0, 0.25), (whistle(0.5), 1.0, 0.5)),
    }


def save_wav(path, samples, volume):
    # записуємо 16-бітний моно WAV-файл
    peak = max(abs(s) for s in samples) or 1
    scale = volume / peak * 32767       # приводимо до потрібної гучності
    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(b"".join(struct.pack("<h", int(s * scale)) for s in samples))


def prepare():
    # при запуску гри створюємо WAV-файли у тимчасовій папці
    os.makedirs(FOLDER, exist_ok=True)
    for name, samples in make_sounds().items():
        save_wav(os.path.join(FOLDER, name + ".wav"), samples, VOLUME[name])


def play(name):
    # SND_ASYNC — грає у фоні, гра не підвисає; новий звук перериває попередній
    if winsound is None:
        return
    path = os.path.join(FOLDER, name + ".wav")
    try:
        winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except RuntimeError:
        pass                 # немає звукової карти — просто без звуку


if winsound is not None:
    try:
        prepare()
    except OSError:
        winsound = None      # не вдалося записати файли — граємо без звуку