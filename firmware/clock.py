# Pico W + 64x32 RGB matrix clock
# - 12h time with AM/PM
# - colon made of two 1x1 pixels (blinks at 0.5s)
# - non-blocking Wi-Fi/NTP sync
import os, time
import board, displayio, framebufferio, rgbmatrix, terminalio
from adafruit_display_text.bitmap_label import Label
from adafruit_display_shapes.rect import Rect
import digitalio
import app_manager

print("Clock starting...")

BTN_PIN = board.GP15
button = digitalio.DigitalInOut(BTN_PIN)
button.switch_to_input(pull=digitalio.Pull.UP)

def check_toggle():
    # Check physical button
    if not button.value:      # KEY0 pressed
        app_manager.switch_to_next_app(__file__)

# ---------- Display ----------
displayio.release_displays()
matrix = rgbmatrix.RGBMatrix(
    width=64, height=32, bit_depth=4,   # 3 is a nice balance for dimming without artifacts
    rgb_pins=[board.GP2, board.GP3, board.GP4, board.GP5, board.GP8, board.GP9],
    addr_pins=[board.GP10, board.GP16, board.GP18, board.GP20],
    clock_pin=board.GP11, latch_pin=board.GP12, output_enable_pin=board.GP13,
    serpentine=False,
)
display = framebufferio.FramebufferDisplay(matrix, auto_refresh=True)
display.brightness = 0.1

root = displayio.Group()
display.root_group = root

# ---------- Color & Layout ----------
COLOR = 0x302015            # visible, slightly dim; tweak if needed
SCALE = 1                   # 1 or 2
CHAR_W, CHAR_H = 6*SCALE, 8*SCALE   # terminalio cell is 6x8
BASE_X, BASE_Y = 8, 16      # baseline from top; adjust to taste

HH_X    = BASE_X
COLON_X = HH_X + 2*CHAR_W   # place colon after 2 hour digits
MM_X    = COLON_X + 1*CHAR_W
AMPM_X  = MM_X + 3*CHAR_W   # move AM/PM to the right of minutes

# Hour/Minute/AMPM labels
hh   = Label(terminalio.FONT, text="--", scale=SCALE, color=COLOR); hh.x = HH_X;    hh.y = BASE_Y
mm   = Label(terminalio.FONT, text="--", scale=SCALE, color=COLOR); mm.x = MM_X;    mm.y = BASE_Y
ampm = Label(terminalio.FONT, text="AM", scale=SCALE, color=COLOR); ampm.x = AMPM_X; ampm.y = BASE_Y
root.append(hh); root.append(mm); root.append(ampm)

# 1-pixel "colon": two tiny rects; tweak gap with DOT_OFFSET
DOT_OFFSET = 2  # vertical distance from baseline to each dot
DOT_OFFSET_X = 2
dot_top = Rect(COLON_X + DOT_OFFSET_X, BASE_Y - DOT_OFFSET, 1, 1, fill=COLOR)
dot_bot = Rect(COLON_X + DOT_OFFSET_X, BASE_Y + DOT_OFFSET - 1, 1, 1, fill=COLOR)
root.append(dot_top); root.append(dot_bot)

# ---------- Timezone ----------
try:
    TZ = float(os.getenv("TZ_OFFSET", "-4"))
except:
    TZ = -4.0

# ---------- Try Wi-Fi + NTP (non-blocking; ignore failures) ----------
def try_sync_ntp():
    try:
        import wifi, socketpool, adafruit_ntp, rtc
        wifi.radio.connect(os.getenv("CIRCUITPY_WIFI_SSID"), os.getenv("CIRCUITPY_WIFI_PASSWORD"))
        pool = socketpool.SocketPool(wifi.radio)
        ntp  = adafruit_ntp.NTP(pool, server="pool.ntp.org", tz_offset=0)
        rtc.RTC().datetime = ntp.datetime
        return True
    except Exception:
        return False

_ = try_sync_ntp()               # attempt once at boot; still runs if it fails
last_ntp = time.monotonic()

# ---------- Main Loop ----------
last_min  = None
last_ampm = ""
blink_timer = time.monotonic()
blink_on    = True

while True:
    check_toggle()
    # re-sync NTP about every 6 hours
    if time.monotonic() - last_ntp > 6*3600:
        _ = try_sync_ntp()
        last_ntp = time.monotonic()

    # local time from RTC (+TZ offset)
    now = time.localtime(time.time() + int(TZ*3600))

    # 12h conversion + AM/PM
    hour24 = now.tm_hour
    hour12 = hour24 % 12 or 12
    ampm_text = "AM" if hour24 < 12 else "PM"

    # update digits once per minute or when AM/PM flips
    if now.tm_min != last_min or ampm_text != last_ampm:
        hh.text   = f"{hour12:02d}"
        mm.text   = f"{now.tm_min:02d}"
        ampm.text = ampm_text
        last_min  = now.tm_min
        last_ampm = ampm_text

    # blink the 1px colon every 0.5 seconds
    if time.monotonic() - blink_timer >= 0.5:
        blink_on = not blink_on
        dot_top.hidden = not blink_on
        dot_bot.hidden = not blink_on
        blink_timer = time.monotonic()

    time.sleep(0.05)
