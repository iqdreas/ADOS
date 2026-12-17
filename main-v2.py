# Higer IR Studio v2 (ESP32-S3, MicroPython, Thonny)
# Ekran: ILI9341 240x320, Dokunmatik: XPT2046, SD: ekran arkasindaki yuva
# Gerekli kutuphane: sdcard.py  (Thonny > Tools > Manage packages > "micropython-sdcard")
# Dosya formati v1 ile ayni (.ir) -> eski kayitlarin calisir.
#
# YENILER:
#  - Animasyonlu acilis, gecis, buton basma efekti, nabiz atan REC noktasi
#  - Kayit sirasinda canli dalga formu + protokol tahmini (NEC/SONY/...)
#  - Kayittan sonra INCELE ekrani: DENE / KAYDET / YENIDEN
#  - Tekrarla ekraninda secilen kaydin dalga onizlemesi
#  - SUREKLI gonderme (ekrana dokununca durur), ilerleme cubugu
#  - Ad degistirme, klasor, cop kutusu (geri al / kalici sil)
#  - AYARLAR: tekrar sayisi, kare araligi, tasiyici frekans, animasyon, SD bilgisi
#  - Ayarlar SD karta kaydedilir (/sd/higer.cfg)
#  - Dokunmatik test ekrani

import os, time, framebuf, esp32, gc
from machine import Pin, SPI
from array import array
import sdcard

# ===================== PINLER =====================
PIN_SCK, PIN_MOSI, PIN_MISO = 12, 11, 13
PIN_TFT_CS, PIN_DC, PIN_RST = 10, 9, 14
PIN_T_CS = 4
PIN_SD_CS = 5
PIN_IR_RX = 15
PIN_IR_TX = 16

# ===================== DOKUNMATIK AYARI =====================
# Dokunma yeri yanlis cikarsa bunlari degistir (AYARLAR > DOKUNMATIK TEST ile dene)
SWAP_XY = False
INV_X = False
INV_Y = False
X_MIN, X_MAX = 200, 3900
Y_MIN, Y_MAX = 200, 3900
Z_MIN = 300          # dokunma basinc esigi

# ===================== RENKLER =====================
def rgb(r, g, b):
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)

BLACK = rgb(0, 0, 0)
WHITE = rgb(255, 255, 255)
BLUE = rgb(0, 90, 200)
GREEN = rgb(0, 150, 60)
RED = rgb(200, 30, 30)
ORANGE = rgb(220, 120, 0)
YELLOW = rgb(255, 210, 0)
DARK = rgb(40, 40, 50)
SELC = rgb(0, 110, 110)
CYAN = rgb(0, 220, 255)
GRAY = rgb(120, 120, 120)
DGRAY = rgb(60, 60, 70)
HDR = rgb(0, 70, 90)

def lighten(c):
    r = (c >> 11) & 31
    g = (c >> 5) & 63
    b = c & 31
    return (((r + 31) >> 1) << 11) | (((g + 63) >> 1) << 5) | ((b + 31) >> 1)

# ===================== AYARLAR (SD'ye kaydedilir) =====================
CFG = {'rep': 1, 'gap': 60, 'car': 38, 'fx': 1}
CARS = [36, 38, 40, 56]
CFGF = '/sd/higer.cfg'

# ===================== DONANIM =====================
tft_cs = Pin(PIN_TFT_CS, Pin.OUT, value=1)
t_cs = Pin(PIN_T_CS, Pin.OUT, value=1)
sd_cs = Pin(PIN_SD_CS, Pin.OUT, value=1)
dc = Pin(PIN_DC, Pin.OUT, value=0)
rst = Pin(PIN_RST, Pin.OUT, value=1)

# Hata verirse SPI(1) yerine SPI(2) dene
spi = SPI(1, baudrate=1_000_000, polarity=0, phase=0,
          sck=Pin(PIN_SCK), mosi=Pin(PIN_MOSI), miso=Pin(PIN_MISO))

BAUD = {'tft': 20_000_000, 'touch': 2_000_000, 'sd': 4_000_000}
_cur = [None]

def use(dev):
    """Ortak SPI hattinda cihaza gore hizi ayarla."""
    if _cur[0] != dev:
        spi.init(baudrate=BAUD[dev], polarity=0, phase=0)
        _cur[0] = dev

# ===================== EKRAN SURUCUSU =====================
W, H = 240, 320

def cmd(c, data=None):
    use('tft')
    dc(0); tft_cs(0)
    spi.write(bytes([c]))
    if data:
        dc(1)
        spi.write(data)
    tft_cs(1)

def tft_init():
    rst(0); time.sleep_ms(50); rst(1); time.sleep_ms(150)
    cmd(0x01); time.sleep_ms(150)
    cmd(0x28)
    cmd(0xCF, b'\x00\x83\x30')
    cmd(0xED, b'\x64\x03\x12\x81')
    cmd(0xE8, b'\x85\x01\x79')
    cmd(0xCB, b'\x39\x2C\x00\x34\x02')
    cmd(0xF7, b'\x20')
    cmd(0xEA, b'\x00\x00')
    cmd(0xC0, b'\x26')
    cmd(0xC1, b'\x11')
    cmd(0xC5, b'\x35\x3E')
    cmd(0xC7, b'\xBE')
    cmd(0x36, b'\x48')          # dikey, BGR
    cmd(0x3A, b'\x55')          # 16 bit
    cmd(0xB1, b'\x00\x1B')
    cmd(0xF2, b'\x08')
    cmd(0x26, b'\x01')
    cmd(0xE0, b'\x0F\x31\x2B\x0C\x0E\x08\x4E\xF1\x37\x07\x10\x03\x0E\x09\x00')
    cmd(0xE1, b'\x00\x0E\x14\x03\x11\x07\x31\xC1\x48\x08\x0F\x0C\x31\x36\x0F')
    cmd(0x11); time.sleep_ms(120)
    cmd(0x29); time.sleep_ms(20)

def set_win(x0, y0, x1, y1):
    cmd(0x2A, bytes([x0 >> 8, x0 & 255, x1 >> 8, x1 & 255]))
    cmd(0x2B, bytes([y0 >> 8, y0 & 255, y1 >> 8, y1 & 255]))
    cmd(0x2C)

def blit(x, y, w, h, data):
    set_win(x, y, x + w - 1, y + h - 1)
    use('tft')
    dc(1); tft_cs(0)
    spi.write(data)
    tft_cs(1)

def fill_rect(x, y, w, h, c):
    if x < 0: w += x; x = 0
    if y < 0: h += y; y = 0
    if x + w > W: w = W - x
    if y + h > H: h = H - y
    if w <= 0 or h <= 0:
        return
    set_win(x, y, x + w - 1, y + h - 1)
    use('tft')
    n = w * h
    chunk = bytes([c >> 8, c & 255]) * min(n, 512)
    dc(1); tft_cs(0)
    while n > 0:
        k = min(n, 512)
        if k == 512:
            spi.write(chunk)
        else:
            spi.write(chunk[:k * 2])
        n -= k
    tft_cs(1)

def circle(cx, cy, r, c):
    for dy in range(-r, r + 1):
        dx = int((r * r - dy * dy) ** 0.5)
        fill_rect(cx - dx, cy + dy, 2 * dx + 1, 1, c)

# ----- yazi -----
_fb = framebuf.FrameBuffer(bytearray(8), 8, 8, framebuf.MONO_HLSB)
_cache = {}
_csz = [0]

def glyph(ch, fg, bg, sc):
    key = (ch, fg, bg, sc)
    g = _cache.get(key)
    if g is None:
        _fb.fill(0)
        _fb.text(ch, 0, 0, 1)
        f = bytes([fg >> 8, fg & 255]) * sc
        b = bytes([bg >> 8, bg & 255]) * sc
        rows = []
        for yy in range(8):
            row = b''.join(f if _fb.pixel(xx, yy) else b for xx in range(8))
            rows.append(row * sc)
        g = b''.join(rows)
        if _csz[0] > 60000:          # bellek korumasi
            _cache.clear()
            _csz[0] = 0
            gc.collect()
        _cache[key] = g
        _csz[0] += len(g)
    return g

def text(x, y, s, fg=WHITE, bg=BLACK, sc=1):
    for ch in s:
        if x + 8 * sc > W:
            break
        if x >= 0:
            if ch < ' ' or ch > '~':
                ch = '?'
            blit(x, y, 8 * sc, 8 * sc, glyph(ch, fg, bg, sc))
        x += 8 * sc

def text_c(y, s, fg=WHITE, bg=BLACK, sc=1):
    text((W - len(s) * 8 * sc) // 2, y, s, fg, bg, sc)

# ----- arayuz parcalari -----
R_BACK = (0, 0, 60, 30)
BTNS = []                      # ekrandaki kayitli butonlar (basma efekti icin)

def hit(p, r):
    return r[0] <= p[0] < r[0] + r[2] and r[1] <= p[1] < r[1] + r[3]

def _paint(b, col):
    r, label, base, sc = b
    x, y, w, h = r
    fill_rect(x + 1, y + 1, w - 2, h - 2, col)
    tw = len(label) * 8 * sc
    text(max(x + 1, x + (w - tw) // 2), y + (h - 8 * sc) // 2, label, WHITE, col, sc)

def btn(r, label, col=BLUE, sc=1, reg=True):
    x, y, w, h = r
    fill_rect(x, y, w, h, WHITE)
    b = (r, label, col, sc)
    _paint(b, col)
    if reg:
        for i in range(len(BTNS)):
            if BTNS[i][0] == r:
                BTNS[i] = b
                return
        BTNS.append(b)

def grow(r, label, col, sc=1):
    """Buton yanlardan buyuyerek gelir."""
    x, y, w, h = r
    if CFG['fx']:
        for k in (1, 2, 3):
            ww = w * k // 4
            fill_rect(x + (w - ww) // 2, y, ww, h, col)
            time.sleep_ms(12)
    btn(r, label, col, sc)

def clear(title='', fx=False, back='GERI'):
    del BTNS[:]
    if fx and CFG['fx']:
        for i in range(0, H, 40):          # perde efekti
            fill_rect(0, i, W, 40, BLACK)
            time.sleep_ms(5)
    else:
        fill_rect(0, 0, W, H, BLACK)
    fill_rect(0, 32, W, 2, HDR)
    if back:
        btn(R_BACK, back, RED)
    if title:
        text(68, 11, title[-21:], CYAN, BLACK)

def popup(s, ms=1100, col=DARK, fg=WHITE):
    s = s[:26]
    w = len(s) * 8 + 24
    h = 44
    x = (W - w) // 2
    y = 138
    if CFG['fx']:
        for k in (1, 2, 3):
            ww = w * k // 4
            hh = h * k // 4
            fill_rect((W - ww) // 2, y + (h - hh) // 2, ww, hh, WHITE)
            time.sleep_ms(14)
    fill_rect(x, y, w, h, WHITE)
    fill_rect(x + 2, y + 2, w - 4, h - 4, col)
    text(x + 12, y + 18, s, fg, col)
    time.sleep_ms(ms)

def status(s, col=ORANGE):
    fill_rect(0, 232, W, 24, BLACK)
    text(4, 238, s[:29], col, BLACK)

def bar(x, y, w, h, frac, col=CYAN, bg=BLACK):
    fill_rect(x - 1, y - 1, w + 2, h + 2, WHITE)
    fill_rect(x, y, w, h, bg)
    n = int(w * max(0.0, min(1.0, frac)))
    if n > 0:
        fill_rect(x, y, n, h, col)

def confirm(q):
    saved = BTNS[:]
    del BTNS[:]
    fill_rect(10, 100, 220, 110, WHITE)
    fill_rect(12, 102, 216, 106, DARK)
    text(max(14, (W - len(q) * 8) // 2), 116, q[:26], WHITE, DARK)
    ry, rn = (20, 150, 90, 44), (130, 150, 90, 44)
    btn(ry, 'EVET', GREEN, 2)
    btn(rn, 'HAYIR', RED, 2)
    res = None
    while res is None:
        p = tap()
        if p:
            if hit(p, ry): res = True
            elif hit(p, rn): res = False
        else:
            time.sleep_ms(20)
    BTNS[:] = saved
    return res

# ===================== DOKUNMATIK =====================
_tb = bytearray(3)

def tread(c):
    t_cs(0)
    spi.write_readinto(bytes([c, 0, 0]), _tb)
    t_cs(1)
    return ((_tb[1] << 8) | _tb[2]) >> 3

def get_touch():
    use('touch')
    z1 = tread(0xB1)
    z2 = tread(0xC1)
    if z1 + 4095 - z2 < Z_MIN:
        return None
    xs = ys = 0
    for _ in range(4):
        xs += tread(0xD0)
        ys += tread(0x90)
    rx, ry = xs // 4, ys // 4
    if SWAP_XY:
        rx, ry = ry, rx
    x = (rx - X_MIN) * W // (X_MAX - X_MIN)
    y = (ry - Y_MIN) * H // (Y_MAX - Y_MIN)
    if INV_X: x = W - 1 - x
    if INV_Y: y = H - 1 - y
    x = max(0, min(W - 1, x))
    y = max(0, min(H - 1, y))
    return (x, y)

def tap():
    """Dokunma olursa noktayi dondurur. Basili butonu acik renkle gosterir,
    parmak kalkana kadar bekler."""
    p = get_touch()
    if p is None:
        return None
    hb = None
    for b in BTNS:
        if hit(p, b[0]):
            hb = b
            break
    if hb:
        _paint(hb, lighten(hb[2]))
    miss = 0
    while miss < 3:
        miss = miss + 1 if get_touch() is None else 0
        time.sleep_ms(10)
    if hb:
        _paint(hb, hb[2])
    return p

def wait_tap():
    while True:
        p = tap()
        if p:
            return p
        time.sleep_ms(15)

def touch_test():
    clear('DOKUNMATIK TEST')
    SILB = (160, 282, 80, 36)
    btn(SILB, 'SIL', ORANGE)
    text(4, 40, 'Ekrana dokun', WHITE)
    while True:
        p = get_touch()
        if p:
            if hit(p, R_BACK):
                tap()
                return
            if hit(p, SILB):
                tap()
                fill_rect(0, 56, W, 224, BLACK)
                continue
            fill_rect(p[0] - 3, p[1] - 3, 7, 7, RED)
            text(110, 40, 'X:%3d Y:%3d' % (p[0], p[1]), CYAN, BLACK)
        time.sleep_ms(10)

# ===================== SD KART / DOSYA =====================
ROOT = '/sd/IR'
TRASH = '/sd/IR_COP'
cur_dir = ROOT

def sdio():
    use('sd')

def exists(p):
    sdio()
    try:
        os.stat(p)
        return True
    except OSError:
        return False

def isdir(p):
    sdio()
    return bool(os.stat(p)[0] & 0x4000)

def mount_sd():
    use('sd')
    sd = sdcard.SDCard(spi, sd_cs)
    os.mount(os.VfsFat(sd), '/sd')
    _cur[0] = None
    for d in (ROOT, TRASH):
        sdio()
        if not exists(d):
            os.mkdir(d)

def try_mount():
    last = None
    for _ in range(3):
        try:
            mount_sd()
            return None
        except Exception as e:
            last = e
            try:
                os.umount('/sd')
            except Exception:
                pass
            _cur[0] = None
            time.sleep_ms(300)
    return last

def sd_info():
    try:
        sdio()
        s = os.statvfs('/sd')
        free = s[0] * s[3] // 1048576
        tot = s[0] * s[2] // 1048576
        return 'SD bos: %d / %d MB' % (free, tot)
    except Exception:
        return 'SD bilgisi yok'

def unique(path):
    if not exists(path):
        return path
    dot = path.rfind('.')
    if dot > path.rfind('/'):
        base, ext = path[:dot], path[dot:]
    else:
        base, ext = path, ''
    i = 1
    while exists('%s_%d%s' % (base, i, ext)):
        i += 1
    return '%s_%d%s' % (base, i, ext)

def list_dir(d):
    sdio()
    items = []
    for n in os.listdir(d):
        items.append((n, isdir(d + '/' + n)))
    items.sort(key=lambda t: (not t[1], t[0].lower()))
    return items

def rm_rf(p):
    sdio()
    if isdir(p):
        for n in os.listdir(p):
            rm_rf(p + '/' + n)
        os.rmdir(p)
    else:
        os.remove(p)

def sync():
    try:
        os.sync()
    except Exception:
        pass

def save_frames(name, frames):
    sdio()
    path = unique(cur_dir + '/' + name + '.ir')
    with open(path, 'w') as f:
        for fr in frames:
            f.write(','.join(map(str, fr)) + '\n')
    sync()
    return path

def load_frames(path):
    sdio()
    frames = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                frames.append([max(1, min(int(v), 32767)) for v in line.split(',')])
    return frames

def cfg_load():
    try:
        sdio()
        with open(CFGF) as f:
            for line in f:
                try:
                    k, v = line.strip().split('=')
                    if k in CFG:
                        CFG[k] = int(v)
                except Exception:
                    pass
    except Exception:
        pass
    CFG['rep'] = max(1, min(9, CFG['rep']))
    CFG['gap'] = max(20, min(900, CFG['gap']))
    if CFG['car'] not in CARS:
        CFG['car'] = 38
    CFG['fx'] = 1 if CFG['fx'] else 0

def cfg_save():
    try:
        sdio()
        with open(CFGF, 'w') as f:
            for k in ('rep', 'gap', 'car', 'fx'):
                f.write('%s=%d\n' % (k, CFG[k]))
        sync()
    except Exception:
        pass

# ===================== IR ALICI (KAYIT) =====================
MAXE = 1500
GAP_US = 30000
buf = array('I', [0] * MAXE)
st = [0]
ir_in = Pin(PIN_IR_RX, Pin.IN)

def isr(p):
    i = st[0]
    if i < MAXE:
        buf[i] = time.ticks_us()
        st[0] = i + 1

def ir_on():
    ir_in.irq(trigger=Pin.IRQ_FALLING | Pin.IRQ_RISING, handler=isr)

def ir_off():
    ir_in.irq(handler=None)

def _diffs(a, b):
    return [time.ticks_diff(buf[k + 1], buf[k]) for k in range(a, b - 1)]

def split_frames(n):
    """Tampondaki kenarlari buyuk bosluklardan bolerek kare listesi yapar."""
    out = []
    start = 0
    for k in range(1, n):
        if time.ticks_diff(buf[k], buf[k - 1]) > GAP_US:
            if k - start >= 6:
                out.append(_diffs(start, k))
            start = k
    if n - start >= 6:
        out.append(_diffs(start, n))
    return out

def guess(fr):
    """Cok basit protokol tahmini."""
    if len(fr) < 4:
        return '?'
    a, b = fr[0], fr[1]
    if 7500 < a < 10500 and 3500 < b < 5500:
        return 'NEC'
    if 3500 < a < 5200 and 3500 < b < 5200:
        return 'SAMSUNG'
    if 2000 < a < 2800 and 400 < b < 800:
        return 'SONY'
    if len(fr) >= 100:
        return 'KLIMA?'
    return 'GENEL'

# ===================== IR VERICI (TEKRAR) =====================
rmt = None
rmt_car = [0]

def make_rmt():
    global rmt
    try:
        if rmt is not None:
            rmt.deinit()
    except Exception:
        pass
    try:
        rmt = esp32.RMT(0, pin=Pin(PIN_IR_TX), clock_div=80,
                        carrier_freq=CFG['car'] * 1000, carrier_duty_percent=33)
        rmt_car[0] = CFG['car']
        return True
    except Exception:
        return False

def send_frames(frames, cb=None, loop=False):
    if rmt is None:
        raise OSError('IR verici yok')
    rep = CFG['rep']
    gap = CFG['gap']
    n = 0
    while True:
        for _ in range(rep):
            for fr in frames:
                rmt.write_pulses(fr, 1)
                rmt.wait_done(timeout=2000)
                n += 1
                if cb:
                    cb(n)
                time.sleep_ms(gap)
                if loop and get_touch() is not None:
                    tap()
                    return n
        if not loop:
            return n

def send_ui(frames, loop=False):
    """Animasyonlu gonderme paneli."""
    saved = BTNS[:]
    del BTNS[:]
    total = len(frames) * CFG['rep']
    fill_rect(10, 90, 220, 120, WHITE)
    fill_rect(12, 92, 216, 116, DARK)
    text_c(98, 'IR GONDERILIYOR', CYAN, DARK)
    if loop:
        text_c(172, 'Durdurmak icin dokun', GRAY, DARK)

    def cb(n):
        ph = n % 3
        fill_rect(96, 116, 48, 48, DARK)
        circle(120, 140, 6 + ph * 4, YELLOW if ph == 1 else ORANGE)
        if loop:
            s = 'Gonderilen: %d' % n
        else:
            bar(30, 170, 180, 12, n / total, GREEN)
            s = '%d / %d' % (n, total)
        fill_rect(14, 190, 212, 14, DARK)
        text_c(192, s, WHITE, DARK)

    try:
        if not loop:
            bar(30, 170, 180, 12, 0, GREEN)
        send_frames(frames, cb, loop)
        time.sleep_ms(250)
    finally:
        BTNS[:] = saved

# ===================== DALGA FORMU =====================
def draw_wave(x, y, w, h, fr, col=CYAN):
    fill_rect(x - 1, y - 1, w + 2, h + 2, GRAY)
    total = sum(fr)
    if total <= 0:
        fill_rect(x, y, w, h, DARK)
        return
    cols = bytearray(w)
    t = 0
    for i in range(len(fr)):
        d = fr[i]
        if i & 1 == 0:
            a = t * w // total
            b = (t + d) * w // total
            if b <= a:
                b = a + 1
            if b > w:
                b = w
            if a < b:
                cols[a:b] = b'\x01' * (b - a)
        t += d
    row = bytearray(w * 2)
    ch, cl = col >> 8, col & 255
    dh, dl = DARK >> 8, DARK & 255
    for k in range(w):
        if cols[k]:
            row[2 * k] = ch
            row[2 * k + 1] = cl
        else:
            row[2 * k] = dh
            row[2 * k + 1] = dl
    row = bytes(row)
    yy = 0
    while yy < h:
        hh = min(8, h - yy)
        blit(x, y + yy, w, hh, row * hh)
        yy += hh

# ===================== EKRAN KLAVYESI =====================
KB = ['1234567890', 'qwertyuiop', 'asdfghjkl', 'zxcvbnm._-']
R_DEL = (0, 268, 78, 40)
R_SPC = (80, 268, 78, 40)
R_ENT = (160, 268, 80, 40)

def keyboard(title, init=''):
    s = init
    clear(title)
    text(4, 42, 'Yaz, bitince ENTER', GRAY)
    keys = []
    for r, row in enumerate(KB):
        x0 = 12 if r == 2 else 0
        for i, ch in enumerate(row):
            rect = (x0 + i * 24 + 1, 120 + r * 36 + 1, 22, 34)
            keys.append((rect, ch))
            btn(rect, ch, BLUE, 2)
    btn(R_DEL, 'SIL', ORANGE)
    btn(R_SPC, 'BOSLUK', BLUE)
    btn(R_ENT, 'ENTER', GREEN)

    blink = [True, time.ticks_ms()]

    def field():
        fill_rect(0, 60, W, 40, DARK)
        text(4, 76, s + ('_' if blink[0] else ' '), WHITE, DARK, 2)

    field()
    while True:
        p = tap()
        if not p:
            if time.ticks_diff(time.ticks_ms(), blink[1]) > 500:
                blink[0] = not blink[0]
                blink[1] = time.ticks_ms()
                field()
            time.sleep_ms(20)
            continue
        if hit(p, R_BACK):
            return None
        if hit(p, R_DEL):
            s = s[:-1]
        elif hit(p, R_SPC):
            if len(s) < 14: s += ' '
        elif hit(p, R_ENT):
            if s.strip():
                return s.strip()
        else:
            for rect, ch in keys:
                if hit(p, rect):
                    if len(s) < 14: s += ch
                    break
        blink[0] = True
        blink[1] = time.ticks_ms()
        field()

# ===================== LISTE ORTAK =====================
ROWS, ROW_Y, ROW_H = 6, 36, 26
R_UP = (204, 36, 36, 76)
R_DN = (204, 114, 36, 76)

def draw_list(items, off, sel):
    for i in range(ROWS):
        idx = off + i
        y = ROW_Y + i * ROW_H
        if idx < len(items):
            name, isd = items[idx]
            bg = SELC if idx == sel else DARK
            fill_rect(0, y, 200, ROW_H - 2, bg)
            if idx == sel:
                fill_rect(0, y, 3, ROW_H - 2, CYAN)
            dn = name
            if not isd and dn.endswith('.ir'):
                dn = dn[:-3]
            text(6, y + 9, (('[K] ' if isd else '') + dn)[:24], WHITE, bg)
        else:
            fill_rect(0, y, 200, ROW_H - 2, BLACK)
    btn(R_UP, '^', BLUE if off > 0 else DGRAY, 2)
    btn(R_DN, 'v', BLUE if off + ROWS < len(items) else DGRAY, 2)

def row_at(p, off, n):
    if p[0] < 200 and ROW_Y <= p[1] < ROW_Y + ROWS * ROW_H:
        idx = off + (p[1] - ROW_Y) // ROW_H
        if idx < n:
            return idx
    return None

# ===================== KAYIT EKRANI =====================
R_BIG = (30, 220, 180, 60)

def draw_count(n, col=CYAN):
    fill_rect(0, 56, W, 52, BLACK)
    s = str(n)
    text((W - len(s) * 48) // 2, 58, s, col, BLACK, 6)

def rec_dot(on):
    circle(222, 15, 7, RED if on else BLACK)

def record_frames():
    """Frames listesi, bos liste (sinyal yok) ya da None (iptal) dondurur."""
    frames = []
    st[0] = 0
    clear('KAYIT')
    text_c(112, 'sinyal yakalandi', GRAY, BLACK)
    fill_rect(3, 127, 234, 38, DGRAY)
    fill_rect(4, 128, 232, 36, DARK)
    text_c(192, 'Kumandaya bas...', GRAY, BLACK)
    draw_count(0)
    btn(R_BIG, 'DURDUR', RED, 2)
    ir_on()
    shown = 0
    t_dot = time.ticks_ms()
    dot_on = True
    rec_dot(True)
    flash_t = 0
    result = frames
    while True:
        n = st[0]
        if n:
            last = buf[n - 1]
            if n >= MAXE or time.ticks_diff(time.ticks_us(), last) > GAP_US:
                ir_off()
                n = st[0]
                new = split_frames(n)
                st[0] = 0
                ir_on()
                if new:
                    frames.extend(new)
                    fr = new[-1]
                    shown = len(frames)
                    draw_count(shown, GREEN)
                    flash_t = time.ticks_ms()
                    draw_wave(4, 128, 232, 36, fr)
                    fill_rect(0, 170, W, 14, BLACK)
                    text(4, 172, ('%s %d darbe %dms' % (guess(fr), len(fr), sum(fr) // 1000))[:29],
                         ORANGE, BLACK)
        if flash_t and time.ticks_diff(time.ticks_ms(), flash_t) > 250:
            flash_t = 0
            draw_count(shown, CYAN)
        if CFG['fx'] and time.ticks_diff(time.ticks_ms(), t_dot) > 450:
            t_dot = time.ticks_ms()
            dot_on = not dot_on
            rec_dot(dot_on)
        p = get_touch()
        if p:
            if hit(p, R_BIG):
                tap()
                break
            if hit(p, R_BACK):
                tap()
                result = None
                break
        time.sleep_ms(5)
    ir_off()
    st[0] = 0
    return result

RV = [((0, 250, 78, 50), 'DENE', ORANGE),
      ((80, 250, 78, 50), 'KAYDET', GREEN),
      ((162, 250, 78, 50), 'YENIDEN', BLUE)]

def screen_review(frames):
    """'save' / 'retry' / 'cancel' dondurur."""
    fr = frames[0]
    full = True
    while True:
        if full:
            clear('INCELE')
            text_c(42, 'Ilk kare onizleme', WHITE)
            draw_wave(4, 62, 232, 64, fr)
            text(8, 138, 'Tur   : ' + guess(fr), WHITE)
            text(8, 154, 'Kare  : %d' % len(frames), WHITE)
            text(8, 170, 'Darbe : %d' % len(fr), WHITE)
            text(8, 186, 'Sure  : %d ms' % (sum(fr) // 1000), WHITE)
            text(8, 214, 'DENE: cihazi simdi dene', GRAY)
            for r, lab, col in RV:
                btn(r, lab, col)
            full = False
        p = wait_tap()
        if hit(p, R_BACK):
            return 'cancel'
        if hit(p, RV[0][0]):
            try:
                send_ui(frames)
            except Exception as e:
                popup('Hata: ' + str(e)[:18], col=RED)
            full = True
        elif hit(p, RV[1][0]):
            return 'save'
        elif hit(p, RV[2][0]):
            return 'retry'

def screen_record():
    first = True
    while True:
        clear('KAYIT', fx=first)
        first = False
        text(4, 40, ('Klasor: ' + cur_dir[3:])[-29:], GRAY, BLACK)
        text_c(70, 'IR KAYIT', CYAN, BLACK, 3)
        text(20, 130, "1) BASLAT'a dokun", WHITE)
        text(20, 150, '2) Kumandadan tusa bas', WHITE)
        text(20, 170, "3) DURDUR'a dokun", WHITE)
        grow(R_BIG, 'BASLAT', GREEN, 2)
        while True:
            p = wait_tap()
            if hit(p, R_BACK):
                return
            if hit(p, R_BIG):
                break
        frames = record_frames()
        if frames is None:
            continue
        if not frames:
            popup('Sinyal gelmedi', col=RED)
            continue
        gc.collect()
        while True:
            act = screen_review(frames)
            if act == 'save':
                name = keyboard('KAYIT ADI', 'kayit')
                if name is None:
                    continue
                try:
                    save_frames(name, frames)
                    popup('Kaydedildi', col=GREEN)
                except Exception as e:
                    popup('Hata: ' + str(e)[:18], col=RED)
                break
            elif act == 'retry':
                break
            else:
                popup('Vazgecildi')
                break

# ===================== TEKRARLA / DOSYA YONETICISI =====================
BR_BTNS = [((0, 258, 78, 28), 'GONDER', GREEN),
           ((80, 258, 78, 28), 'SUREKLI', SELC),
           ((162, 258, 78, 28), 'KLASOR', BLUE),
           ((0, 290, 78, 28), 'ADI DEGIS', ORANGE),
           ((80, 290, 78, 28), 'SIL', RED),
           ((162, 290, 78, 28), 'COP', GRAY)]
pv = [None, None]              # onizleme onbellegi: (yol, kareler)

def move_to_trash(path):
    sdio()
    name = path[path.rfind('/') + 1:]
    os.rename(path, unique(TRASH + '/' + name))

def draw_preview(items, sel):
    fill_rect(0, 196, W, 34, BLACK)
    if sel is None:
        text(8, 208, 'Bir kayit sec', GRAY, BLACK)
        return ''
    name, isd = items[sel]
    if isd:
        text(8, 208, 'Klasor: tekrar dokun = ac', GRAY, BLACK)
        return ''
    path = cur_dir + '/' + name
    if pv[0] != path:
        try:
            fr = load_frames(path)
        except Exception:
            fr = None
        pv[0], pv[1] = path, fr
    fr = pv[1]
    if not fr:
        text(8, 208, 'Dosya okunamadi', RED, BLACK)
        return 'Bozuk dosya'
    draw_wave(4, 198, 232, 28, fr[0])
    return '%s %d kare %dms' % (guess(fr[0]), len(fr), sum(fr[0]) // 1000)

def screen_browse():
    global cur_dir
    sel, off, msg = None, 0, ''
    first, full, reload_ = True, True, True
    items = []
    while True:
        if full:
            if not exists(cur_dir):
                cur_dir = ROOT
            clear(cur_dir[3:], fx=first)
            first = False
            for r, lab, col in BR_BTNS:
                btn(r, lab, col)
            full = False
        if reload_:
            items = list_dir(cur_dir)
            reload_ = False
            if sel is not None and sel >= len(items):
                sel = None
            if off >= len(items):
                off = 0
        draw_list(items, off, sel)
        info = draw_preview(items, sel)
        status(msg if msg else info)
        msg = ''
        p = wait_tap()
        if hit(p, R_BACK):
            if cur_dir == ROOT:
                return
            cur_dir = cur_dir[:cur_dir.rfind('/')]
            off, sel = 0, None
            full = reload_ = True
        elif hit(p, R_UP):
            off = max(0, off - ROWS)
        elif hit(p, R_DN):
            if off + ROWS < len(items):
                off += ROWS
        elif row_at(p, off, len(items)) is not None:
            idx = row_at(p, off, len(items))
            if idx == sel and items[idx][1]:       # secili klasore tekrar dokun = ac
                cur_dir += '/' + items[idx][0]
                off, sel = 0, None
                full = reload_ = True
            else:
                sel = idx
        elif hit(p, BR_BTNS[0][0]) or hit(p, BR_BTNS[1][0]):   # GONDER / SUREKLI
            loop = hit(p, BR_BTNS[1][0])
            if sel is None or items[sel][1]:
                msg = 'Once bir kayit sec'
            else:
                path = cur_dir + '/' + items[sel][0]
                try:
                    if pv[0] != path or not pv[1]:
                        pv[0], pv[1] = path, load_frames(path)
                    if not pv[1]:
                        msg = 'Dosya bos'
                    else:
                        send_ui(pv[1], loop)
                        msg = 'Gonderildi'
                except Exception as e:
                    msg = 'Hata: ' + str(e)
                full = True
        elif hit(p, BR_BTNS[2][0]):                # YENI KLASOR
            name = keyboard('KLASOR ADI', 'klasor')
            if name:
                try:
                    sdio()
                    os.mkdir(unique(cur_dir + '/' + name))
                except Exception as e:
                    msg = 'Hata: ' + str(e)
                reload_ = True
            full = True
        elif hit(p, BR_BTNS[3][0]):                # AD DEGISTIR
            if sel is None:
                msg = 'Once sec'
            else:
                old, isd = items[sel]
                base = old[:-3] if (not isd and old.endswith('.ir')) else old
                name = keyboard('YENI AD', base[:14])
                if name:
                    try:
                        sdio()
                        new = unique(cur_dir + '/' + name + ('' if isd else '.ir'))
                        os.rename(cur_dir + '/' + old, new)
                        msg = 'Ad degisti'
                    except Exception as e:
                        msg = 'Hata: ' + str(e)
                    sel = None
                    pv[0] = None
                    reload_ = True
                full = True
        elif hit(p, BR_BTNS[4][0]):                # SIL (cope tasi)
            if sel is None:
                msg = 'Once sec'
            else:
                try:
                    move_to_trash(cur_dir + '/' + items[sel][0])
                    msg = 'Cop kutusuna tasindi'
                except Exception as e:
                    msg = 'Hata: ' + str(e)
                sel = None
                pv[0] = None
                reload_ = True
        elif hit(p, BR_BTNS[5][0]):                # COP KUTUSU
            screen_trash()
            sel = None
            pv[0] = None
            full = reload_ = True

def screen_trash():
    T3 = [((0, 262, 78, 44), 'GERI AL', GREEN),
          ((80, 262, 78, 44), 'KALICI', RED),
          ((162, 262, 78, 44), 'BOSALT', RED)]
    sel, off, msg = None, 0, ''
    full, reload_ = True, True
    items = []
    while True:
        if full:
            clear('COP KUTUSU')
            for r, lab, col in T3:
                btn(r, lab, col)
            full = False
        if reload_:
            items = list_dir(TRASH)
            reload_ = False
            if sel is not None and sel >= len(items):
                sel = None
            if off >= len(items):
                off = 0
        draw_list(items, off, sel)
        fill_rect(0, 196, W, 34, BLACK)
        status(msg if msg else (items[sel][0] if sel is not None else 'Silinen: %d oge' % len(items)))
        msg = ''
        p = wait_tap()
        if hit(p, R_BACK):
            return
        elif hit(p, R_UP):
            off = max(0, off - ROWS)
        elif hit(p, R_DN):
            if off + ROWS < len(items):
                off += ROWS
        elif row_at(p, off, len(items)) is not None:
            sel = row_at(p, off, len(items))
        elif hit(p, T3[0][0]):                     # GERI AL -> /IR ana klasor
            if sel is None:
                msg = 'Once sec'
            else:
                try:
                    name = items[sel][0]
                    sdio()
                    os.rename(TRASH + '/' + name, unique(ROOT + '/' + name))
                    msg = 'Geri alindi'
                except Exception as e:
                    msg = 'Hata: ' + str(e)
                sel = None
                reload_ = True
        elif hit(p, T3[1][0]):                     # KALICI SIL
            if sel is None:
                msg = 'Once sec'
            else:
                ok = confirm('Kalici silinsin mi?')
                if ok:
                    try:
                        rm_rf(TRASH + '/' + items[sel][0])
                        msg = 'Silindi'
                    except Exception as e:
                        msg = 'Hata: ' + str(e)
                    sel = None
                    reload_ = True
                full = True
        elif hit(p, T3[2][0]):                     # COPU BOSALT
            if items:
                ok = confirm('Cop bosaltilsin mi?')
                if ok:
                    try:
                        for n, _ in items:
                            rm_rf(TRASH + '/' + n)
                        msg = 'Cop bosaldi'
                    except Exception as e:
                        msg = 'Hata: ' + str(e)
                    sel = None
                    reload_ = True
                full = True

# ===================== AYARLAR =====================
ROWY = [44, 96, 148, 200]
LABELS = ['IR TEKRAR SAYISI (1-9)', 'KARE ARALIGI (ms)',
          'TASIYICI FREKANS (kHz)', 'ANIMASYON']
R_TT = (10, 268, 220, 40)

def change(i, d):
    if i == 0:
        CFG['rep'] = max(1, min(9, CFG['rep'] + d))
    elif i == 1:
        CFG['gap'] = max(20, min(900, CFG['gap'] + d * 20))
    elif i == 2:
        k = CARS.index(CFG['car']) if CFG['car'] in CARS else 1
        CFG['car'] = CARS[(k + d) % len(CARS)]
    else:
        CFG['fx'] = 0 if CFG['fx'] else 1

def settings_page(first):
    clear('AYARLAR', fx=first)
    rects = []
    for i in range(4):
        y = ROWY[i]
        text(4, y, LABELS[i], GRAY, BLACK)
        rm = (30, y + 12, 50, 30)
        rp = (160, y + 12, 50, 30)
        btn(rm, '-', BLUE, 2)
        btn(rp, '+', BLUE, 2)
        rects.append((rm, rp))

    def show():
        vals = [str(CFG['rep']), str(CFG['gap']), str(CFG['car']),
                'ON' if CFG['fx'] else 'OFF']
        for i in range(4):
            y = ROWY[i]
            fill_rect(82, y + 12, 76, 30, BLACK)
            v = vals[i]
            text(82 + (76 - len(v) * 16) // 2, y + 19, v, WHITE, BLACK, 2)

    show()
    text(4, 250, sd_info()[:29], GRAY, BLACK)
    btn(R_TT, 'DOKUNMATIK TEST', SELC)
    while True:
        p = wait_tap()
        if hit(p, R_BACK):
            return None
        if hit(p, R_TT):
            return 'tt'
        for i in range(4):
            if hit(p, rects[i][0]):
                change(i, -1)
                show()
            elif hit(p, rects[i][1]):
                change(i, 1)
                show()

def screen_settings():
    first = True
    while True:
        act = settings_page(first)
        first = False
        if act == 'tt':
            touch_test()
        else:
            break
    cfg_save()
    if CFG['car'] != rmt_car[0]:
        if not make_rmt():
            popup('Frekans ayarlanamadi', col=RED)

# ===================== ACILIS / ANA MENU =====================
def splash():
    fill_rect(0, 0, W, H, BLACK)
    s = 'Higer'
    x0 = (W - len(s) * 40) // 2
    cols = [CYAN, rgb(0, 190, 255), rgb(80, 150, 255), rgb(160, 110, 255), rgb(255, 80, 200)]
    fx = CFG['fx']
    for i in range(len(s)):
        x = x0 + i * 40
        if fx:
            for y in range(30, 125, 12):          # harf yukaridan duser
                fill_rect(x, y - 12, 40, 12, BLACK)
                text(x, y, s[i], cols[i], BLACK, 5)
            fill_rect(x, 114, 40, 12, BLACK)
        text(x, 120, s[i], cols[i], BLACK, 5)
        if fx:
            time.sleep_ms(40)
    if fx:
        for k in range(1, 11):                    # cizgi ortadan acilir
            w = 20 * k
            fill_rect((W - w) // 2, 172, w, 3, CYAN)
            time.sleep_ms(14)
    else:
        fill_rect(20, 172, 200, 3, CYAN)
    text_c(186, 'IR STUDIO v2', ORANGE, BLACK, 2)
    time.sleep_ms(500 if fx else 200)

R_M = [(20, 50, 200, 60), (20, 125, 200, 60), (20, 200, 200, 60)]
MENU = [('KAYDET', GREEN), ('TEKRARLA', BLUE), ('AYARLAR', ORANGE)]

def scan(pos):
    """Menu altinda gezinen IR tarama cubugu."""
    fill_rect(0, 306, W, 3, rgb(15, 25, 35))
    fill_rect(pos[0], 306, 40, 3, CYAN)
    pos[0] += pos[1] * 5
    if pos[0] <= 0:
        pos[0], pos[1] = 0, 1
    elif pos[0] >= W - 40:
        pos[0], pos[1] = W - 40, -1

def run_safe(fn):
    try:
        fn()
    except Exception as e:
        try:
            popup('Hata: ' + str(e)[:18], 1800, RED)
        except Exception:
            pass

def main_menu():
    while True:
        clear('ANA MENU', fx=True, back='LOGO')
        for i in range(3):
            grow(R_M[i], MENU[i][0], MENU[i][1], 2)
        text_c(272, 'Higer IR Studio v2', GRAY, BLACK)
        text_c(286, sd_info()[:29], DGRAY, BLACK)
        pos = [0, 1]
        t = time.ticks_ms()
        while True:
            p = tap()
            if p:
                break
            if CFG['fx'] and time.ticks_diff(time.ticks_ms(), t) > 30:
                t = time.ticks_ms()
                scan(pos)
            time.sleep_ms(10)
        if hit(p, R_BACK):
            run_safe(splash)
        elif hit(p, R_M[0]):
            run_safe(screen_record)
        elif hit(p, R_M[1]):
            run_safe(screen_browse)
        elif hit(p, R_M[2]):
            run_safe(screen_settings)

def main():
    tft_init()
    splash()
    text_c(212, 'SD kart baslatiliyor', GRAY, BLACK)
    bar(30, 236, 180, 10, 0.15)
    err = try_mount()
    while err is not None:
        del BTNS[:]
        fill_rect(0, 0, W, H, BLACK)
        text_c(80, 'SD KART HATASI', RED, BLACK, 2)
        text_c(120, str(err)[:28], WHITE, BLACK)
        text_c(140, 'Karti kontrol et', GRAY, BLACK)
        rb = (30, 200, 180, 50)
        btn(rb, 'TEKRAR DENE', GREEN, 2)
        while True:
            p = wait_tap()
            if hit(p, rb):
                break
        text_c(270, 'Deneniyor...', ORANGE, BLACK)
        err = try_mount()
    cfg_load()
    make_rmt()
    for i in range(15, 101, 5):
        bar(30, 236, 180, 10, i / 100)
        time.sleep_ms(8)
    time.sleep_ms(200)
    main_menu()

main()
