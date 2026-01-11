import time
import board
import displayio
import framebufferio
import rgbmatrix
import digitalio
import app_manager

print("Colors starting...")

BTN_PIN = board.GP15
button = digitalio.DigitalInOut(BTN_PIN)
button.switch_to_input(pull=digitalio.Pull.UP)

def check_toggle():
    # Check physical button
    if not button.value:      # KEY0 pressed
        app_manager.switch_to_next_app(__file__)

displayio.release_displays()

matrix = rgbmatrix.RGBMatrix(
    width=64, height=32, bit_depth=6,
    rgb_pins=[board.GP2, board.GP3, board.GP4,
              board.GP5, board.GP8, board.GP9],
    addr_pins=[board.GP10, board.GP16, board.GP18, board.GP20],
    clock_pin=board.GP11,
    latch_pin=board.GP12,
    output_enable_pin=board.GP13,
)

display = framebufferio.FramebufferDisplay(matrix, auto_refresh=True)
display.brightness = 1.0

bitmap = displayio.Bitmap(64, 32, 1)
palette = displayio.Palette(1)
tilegrid = displayio.TileGrid(bitmap, pixel_shader=palette)
group = displayio.Group()
group.append(tilegrid)
display.root_group = group

def fill(color):
    palette[0] = color

colors = [0xFF0000, 0x00FF00, 0x0000FF, 0xFFFF00, 0xFF00FF, 0x00FFFF, 0xFFFFFF]

while True:
    for c in colors:
        check_toggle()
        fill(c)
        time.sleep(0.6)   # adjust speed here
