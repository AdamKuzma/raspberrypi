# Pico W + 64x32 RGB matrix weather display
# Fetches weather from OpenWeatherMap API and displays temperature + condition
import os, time, json
import board, displayio, framebufferio, rgbmatrix
import digitalio
import app_manager

# Import network libraries once at startup
try:
    import wifi
    import socketpool
    import adafruit_requests
    NETWORK_AVAILABLE = True
except ImportError as e:
    print(f"Network libraries not available: {e}")
    NETWORK_AVAILABLE = False

print("Weather starting...")

BTN_PIN = board.GP15
button = digitalio.DigitalInOut(BTN_PIN)
button.switch_to_input(pull=digitalio.Pull.UP)

def check_toggle():
    # Check physical button
    if not button.value:  # KEY0 pressed
        app_manager.switch_to_next_app(__file__)

# ---------- Display ----------
displayio.release_displays()
matrix = rgbmatrix.RGBMatrix(
    width=64, height=32, bit_depth=4,
    rgb_pins=[board.GP2, board.GP3, board.GP4, board.GP5, board.GP8, board.GP9],
    addr_pins=[board.GP10, board.GP16, board.GP18, board.GP20],
    clock_pin=board.GP11, latch_pin=board.GP12, output_enable_pin=board.GP13,
    serpentine=False,
)
display = framebufferio.FramebufferDisplay(matrix, auto_refresh=True)
display.brightness = 0.1

root = displayio.Group()
display.root_group = root

# Day of week names
DAYS = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]

# ---------- Custom Bitmaps for Text ----------
# Day of week (bottom left) - Custom 5x6 pixel font for letters
# Create a custom 5x6 bitmap for the day
day_bitmap = displayio.Bitmap(17, 6, 2)  # 3 chars * 5 wide + 2 spaces = 17, 6 tall
day_palette = displayio.Palette(2)
day_palette[0] = 0x000000  # Black
day_palette[1] = 0x302015  # Brown

# Temperature (bottom right) - Custom 4x6 pixel font + 3x3 degree symbol
# Create a custom bitmap for temperature + degree symbol (2 chars + space + degree = 13px wide, 7px tall)
temp_bitmap = displayio.Bitmap(13, 7, 2)  # 4 + 1 + 4 + 1 + 3 = 13 wide, 7 tall (extra row for moving degree up)
temp_palette = displayio.Palette(2)
temp_palette[0] = 0x000000  # Black
temp_palette[1] = 0x302015  # Brown

# Feels like temperature (bottom right, below actual temp)
feels_bitmap = displayio.Bitmap(13, 7, 2)  # Same size as temp_bitmap
feels_palette = displayio.Palette(2)
feels_palette[0] = 0x000000  # Black
feels_palette[1] = 0x302015  # Darker gray for feels like temp

# Function to draw 3x3 degree symbol
def draw_degree_3x3(bitmap, x_offset, y_offset):
    # 3x3 degree symbol pattern - full circular design
    degree_pattern = [
        [0,1,0],
        [1,0,1], 
        [0,1,0]
    ]
    for y in range(3):
        for x in range(3):
            if degree_pattern[y][x]:
                bitmap[x + x_offset, y + y_offset] = 1

# Function to draw variable width characters (4px for numbers, 5px for letters)
def draw_char(bitmap, char, x_offset, y_offset=0):
    # Character patterns - numbers are 4px wide, letters are 5px wide
    patterns = {
        # Numbers (4px wide)
        '0': [[1,1,1,1],[1,0,0,1],[1,0,0,1],[1,0,0,1],[1,0,0,1],[1,1,1,1]],
        '1': [[0,0,1,0],[0,1,1,0],[0,0,1,0],[0,0,1,0],[0,0,1,0],[0,1,1,1]],
        '2': [[1,1,1,1],[0,0,0,1],[1,1,1,1],[1,0,0,0],[1,0,0,0],[1,1,1,1]],
        '3': [[1,1,1,1],[0,0,0,1],[1,1,1,1],[0,0,0,1],[0,0,0,1],[1,1,1,1]],
        '4': [[0,0,1,0],[0,1,1,0],[1,0,1,0],[1,1,1,1],[0,0,1,0],[0,0,1,0]],
        '5': [[1,1,1,1],[1,0,0,0],[1,1,1,0],[0,0,0,1],[1,0,0,1],[0,1,1,0]],
        '6': [[0,1,1,0],[1,0,0,0],[1,1,1,0],[1,0,0,1],[1,0,0,1],[0,1,1,0]],
        '7': [[1,1,1,1],[0,0,0,1],[0,0,1,0],[0,0,1,0],[0,1,0,0],[0,1,0,0]],
        '8': [[0,1,1,0],[1,0,0,1],[0,1,1,0],[1,0,0,1],[1,0,0,1],[0,1,1,0]],
        '9': [[0,1,1,0],[1,0,0,1],[1,0,0,1],[0,1,1,1],[0,0,0,1],[0,1,1,0]],
        '-': [[0,0,0,0],[0,0,0,0],[1,1,1,1],[1,1,1,1],[0,0,0,0],[0,0,0,0]],
        # Letters (5px wide)
        'A': [[0,1,1,0],[1,0,0,1],[1,0,0,1],[1,1,1,1],[1,0,0,1],[1,0,0,1]],
        'M': [[1,0,0,0,1],[1,1,0,1,1],[1,0,1,0,1],[1,0,0,0,1],[1,0,0,0,1],[1,0,0,0,1]],
        'O': [[0,1,1,0],[1,0,0,1],[1,0,0,1],[1,0,0,1],[1,0,0,1],[0,1,1,0]],
        'N': [[1,0,0,1],[1,1,0,1],[1,1,1,1],[1,0,1,1],[1,0,1,1],[1,0,0,1]],
        'T': [[1,1,1],[0,1,0],[0,1,0],[0,1,0],[0,1,0],[0,1,0]],  # 3px wide
        'U': [[1,0,0,1],[1,0,0,1],[1,0,0,1],[1,0,0,1],[1,0,0,1],[0,1,1,0]],
        'E': [[1,1,1,1],[1,0,0,0],[1,1,1,0],[1,0,0,0],[1,0,0,0],[1,1,1,1]],  # 4px wide
        'W': [[1,0,0,0,1],[1,0,0,0,1],[1,0,0,0,1],[1,0,1,0,1],[1,1,0,1,1],[1,0,0,0,1]],
        'S': [[0,1,1,0],[1,0,0,1],[0,1,1,0],[0,0,0,1],[1,0,0,1],[0,1,1,0]],  # 4px wide
        'F': [[1,1,1,1],[1,0,0,0],[1,1,1,0],[1,0,0,0],[1,0,0,0],[1,0,0,0]],  # 4px wide
        'R': [[1,1,1,1],[1,0,0,1],[1,1,1,0],[1,0,1,0],[1,0,0,1],[1,0,0,1]],  # 4px wide
        'I': [[1,1,1],[0,1,0],[0,1,0],[0,1,0],[0,1,0],[1,1,1]],  # 3px wide
        'D': [[1,1,1,0],[1,0,0,1],[1,0,0,1],[1,0,0,1],[1,0,0,1],[1,1,1,0]],
        'Y': [[1,0,1],[1,0,1],[0,1,0],[0,1,0],[0,1,0],[0,1,0]],
    }
    
    if char in patterns:
        pattern = patterns[char]
        width = len(pattern[0])  # Get width from pattern (4 or 5)
        for y in range(6):
            for x in range(width):
                if pattern[y][x]:
                    bitmap[x + x_offset, y + y_offset] = 1
        return width  # Return width for proper spacing
    return 0

# Create tile grids for the custom fonts
day_tile = displayio.TileGrid(day_bitmap, pixel_shader=day_palette)
day_tile.x = 2
day_tile.y = 24

temp_tile = displayio.TileGrid(temp_bitmap, pixel_shader=temp_palette)
temp_tile.x = 50  # Positioned for 4px font + spacing + degree (13px wide)
temp_tile.y = 15  # Moved up to make room for feels like temp

feels_tile = displayio.TileGrid(feels_bitmap, pixel_shader=feels_palette)
feels_tile.x = 50  # Same x position as temp_tile
feels_tile.y = 23  # Below temp_tile

# Initialize bitmaps with default content so they're visible
# Show current day of week
now = time.localtime()
day_str = DAYS[now.tm_wday]
x_pos = 0
for char in day_str:
    width = draw_char(day_bitmap, char, x_pos)
    x_pos += width + 1  # Add 1px space between letters

# Show placeholder temperature
x_pos = 0
for char in "--":
    width = draw_char(temp_bitmap, char, x_pos, 1)
    x_pos += width + 1  # Add 1px space between numbers
draw_degree_3x3(temp_bitmap, x_pos, 0)  # Position degree after last digit + space

# ---------- Weather Bitmap from Arduino Data ----------

print("Creating weather bitmaps...")
try:
    # Import bitmap data from assets
    from assets.rain import cloud_data as rain_cloud_data, rain_data1, rain_data2
    from assets.wind import cloud_data as wind_cloud_data, wind_data1, wind_data2, wind_data3, wind_data4
    from assets.cloud import cloud_data
    from assets.sun import sun_data
    from assets.fewclouds import fewsun_data, fewclouds_data

    # Create rain cloud bitmap (brown) - 64x32
    rain_cloud_bitmap = displayio.Bitmap(64, 32, 2)
    rain_cloud_palette = displayio.Palette(2)
    rain_cloud_palette[0] = 0x000000  # Black background (transparent)
    rain_cloud_palette[1] = 0x302015  # Brown cloud
    rain_cloud_palette.make_transparent(0)
    
    # Create wind cloud bitmap (brown) - 64x32
    wind_cloud_bitmap = displayio.Bitmap(64, 32, 2)
    wind_cloud_palette = displayio.Palette(2)
    wind_cloud_palette[0] = 0x000000  # Black background (transparent)
    wind_cloud_palette[1] = 0x302015  # Brown cloud
    wind_cloud_palette.make_transparent(0)
    
    # Create wind bitmaps (brown) - 64x32 - Four frames for animation
    wind_bitmap1 = displayio.Bitmap(64, 32, 2)
    wind_palette1 = displayio.Palette(2)
    wind_palette1[0] = 0x000000  # Black background (transparent)
    wind_palette1[1] = 0x231A14  # Brown wind streaks
    wind_palette1.make_transparent(0)
    
    wind_bitmap2 = displayio.Bitmap(64, 32, 2)
    wind_palette2 = displayio.Palette(2)
    wind_palette2[0] = 0x000000  # Black background (transparent)
    wind_palette2[1] = 0x231A14  # Brown wind streaks
    wind_palette2.make_transparent(0)
    
    wind_bitmap3 = displayio.Bitmap(64, 32, 2)
    wind_palette3 = displayio.Palette(2)
    wind_palette3[0] = 0x000000  # Black background (transparent)
    wind_palette3[1] = 0x231A14  # Brown wind streaks
    wind_palette3.make_transparent(0)
    
    wind_bitmap4 = displayio.Bitmap(64, 32, 2)
    wind_palette4 = displayio.Palette(2)
    wind_palette4[0] = 0x000000  # Black background (transparent)
    wind_palette4[1] = 0x231A14  # Brown wind streaks
    wind_palette4.make_transparent(0)
    
    # Create sun bitmap (yellow) - 64x32
    sun_bitmap = displayio.Bitmap(64, 32, 2)
    sun_palette = displayio.Palette(2)
    sun_palette[0] = 0x000000  # Black background (transparent)
    sun_palette[1] = 0x513E06  # Yellow sun
    sun_palette.make_transparent(0)

    # Create few sun bitmap (yellow) - 64x32
    fewsun_bitmap = displayio.Bitmap(64, 32, 2)
    fewsun_palette = displayio.Palette(2)
    fewsun_palette[0] = 0x000000  # Black background (transparent)
    fewsun_palette[1] = 0x513E06  # Yellow sun
    fewsun_palette.make_transparent(0)

    # Create few clouds bitmap (light gray) - 64x32
    fewclouds_bitmap = displayio.Bitmap(64, 32, 2)
    fewclouds_palette = displayio.Palette(2)
    fewclouds_palette[0] = 0x000000  # Black background (transparent)
    fewclouds_palette[1] = 0x302015  # Light gray clouds
    fewclouds_palette.make_transparent(0)

    # Create cloud bitmap (brown) - 64x32
    cloud_bitmap = displayio.Bitmap(64, 32, 2)
    cloud_palette = displayio.Palette(2)
    cloud_palette[0] = 0x000000  # Black background (transparent)
    cloud_palette[1] = 0x302015  # Brown cloud
    cloud_palette.make_transparent(0)
    
    # Create raindrop bitmaps (blue) - 64x32 - Two frames for animation
    rain_bitmap1 = displayio.Bitmap(64, 32, 2)
    rain_palette1 = displayio.Palette(2)
    rain_palette1[0] = 0x000000  # Black background (transparent)
    rain_palette1[1] = 0x131231 # Blue raindrops
    rain_palette1.make_transparent(0)
    
    rain_bitmap2 = displayio.Bitmap(64, 32, 2)
    rain_palette2 = displayio.Palette(2)
    rain_palette2[0] = 0x000000  # Black background (transparent)
    rain_palette2[1] = 0x131231 # Blue raindrops
    rain_palette2.make_transparent(0)
    
    print("Bitmaps created successfully")

    # Convert rain cloud bitmap data to pixels
    byte_index = 0
    for y in range(32):
        for x in range(0, 64, 8):
            if byte_index < len(rain_cloud_data):
                byte_value = rain_cloud_data[byte_index]
                for bit in range(8):
                    pixel_x = x + bit
                    if pixel_x < 64:
                        if byte_value & (0x80 >> bit):
                            rain_cloud_bitmap[pixel_x, y] = 1
                byte_index += 1
    
    # Convert wind cloud bitmap data to pixels
    byte_index = 0
    for y in range(32):
        for x in range(0, 64, 8):
            if byte_index < len(wind_cloud_data):
                byte_value = wind_cloud_data[byte_index]
                for bit in range(8):
                    pixel_x = x + bit
                    if pixel_x < 64:
                        if byte_value & (0x80 >> bit):
                            wind_cloud_bitmap[pixel_x, y] = 1
                byte_index += 1
    
    # Convert wind frame 1 bitmap data to pixels
    byte_index = 0
    for y in range(32):
        for x in range(0, 64, 8):
            if byte_index < len(wind_data1):
                byte_value = wind_data1[byte_index]
                for bit in range(8):
                    pixel_x = x + bit
                    if pixel_x < 64:
                        if byte_value & (0x80 >> bit):
                            wind_bitmap1[pixel_x, y] = 1
                byte_index += 1
                
    # Convert wind frame 2 bitmap data to pixels
    byte_index = 0
    for y in range(32):
        for x in range(0, 64, 8):
            if byte_index < len(wind_data2):
                byte_value = wind_data2[byte_index]
                for bit in range(8):
                    pixel_x = x + bit
                    if pixel_x < 64:
                        if byte_value & (0x80 >> bit):
                            wind_bitmap2[pixel_x, y] = 1
                byte_index += 1
                
    # Convert wind frame 3 bitmap data to pixels
    byte_index = 0
    for y in range(32):
        for x in range(0, 64, 8):
            if byte_index < len(wind_data3):
                byte_value = wind_data3[byte_index]
                for bit in range(8):
                    pixel_x = x + bit
                    if pixel_x < 64:
                        if byte_value & (0x80 >> bit):
                            wind_bitmap3[pixel_x, y] = 1
                byte_index += 1
                
    # Convert wind frame 4 bitmap data to pixels
    byte_index = 0
    for y in range(32):
        for x in range(0, 64, 8):
            if byte_index < len(wind_data4):
                byte_value = wind_data4[byte_index]
                for bit in range(8):
                    pixel_x = x + bit
                    if pixel_x < 64:
                        if byte_value & (0x80 >> bit):
                            wind_bitmap4[pixel_x, y] = 1
                byte_index += 1
                
    # Convert sun bitmap data to pixels
    byte_index = 0
    for y in range(32):
        for x in range(0, 64, 8):
            if byte_index < len(sun_data):
                byte_value = sun_data[byte_index]
                for bit in range(8):
                    pixel_x = x + bit
                    if pixel_x < 64:
                        if byte_value & (0x80 >> bit):
                            sun_bitmap[pixel_x, y] = 1
                byte_index += 1

    # Convert few sun bitmap data to pixels
    byte_index = 0
    for y in range(32):
        for x in range(0, 64, 8):
            if byte_index < len(fewsun_data):
                byte_value = fewsun_data[byte_index]
                for bit in range(8):
                    pixel_x = x + bit
                    if pixel_x < 64:
                        if byte_value & (0x80 >> bit):
                            fewsun_bitmap[pixel_x, y] = 1
                byte_index += 1

    # Convert few clouds bitmap data to pixels
    byte_index = 0
    for y in range(32):
        for x in range(0, 64, 8):
            if byte_index < len(fewclouds_data):
                byte_value = fewclouds_data[byte_index]
                for bit in range(8):
                    pixel_x = x + bit
                    if pixel_x < 64:
                        if byte_value & (0x80 >> bit):
                            fewclouds_bitmap[pixel_x, y] = 1
                byte_index += 1

    # Convert cloud bitmap data to pixels
    byte_index = 0
    for y in range(32):
        for x in range(0, 64, 8):
            if byte_index < len(cloud_data):
                byte_value = cloud_data[byte_index]
                for bit in range(8):
                    pixel_x = x + bit
                    if pixel_x < 64:
                        if byte_value & (0x80 >> bit):
                            cloud_bitmap[pixel_x, y] = 1
                byte_index += 1
    
    # Convert rain frame 1 bitmap data to pixels
    byte_index = 0
    for y in range(32):
        for x in range(0, 64, 8):
            if byte_index < len(rain_data1):
                byte_value = rain_data1[byte_index]
                for bit in range(8):
                    pixel_x = x + bit
                    if pixel_x < 64:
                        if byte_value & (0x80 >> bit):
                            rain_bitmap1[pixel_x, y] = 1
                byte_index += 1
    
    # Convert rain frame 2 bitmap data to pixels
    byte_index = 0
    for y in range(32):
        for x in range(0, 64, 8):
            if byte_index < len(rain_data2):
                byte_value = rain_data2[byte_index]
                for bit in range(8):
                    pixel_x = x + bit
                    if pixel_x < 64:
                        if byte_value & (0x80 >> bit):
                            rain_bitmap2[pixel_x, y] = 1
                byte_index += 1
    
    print("Bitmap pixels processed")

    # Position the cloud and weather bitmaps
    sun_tile = displayio.TileGrid(sun_bitmap, pixel_shader=sun_palette)
    sun_tile.x = 0
    sun_tile.y = 0
    sun_tile.hidden = True  # Start hidden

    fewsun_tile = displayio.TileGrid(fewsun_bitmap, pixel_shader=fewsun_palette)
    fewsun_tile.x = 0
    fewsun_tile.y = 0
    fewsun_tile.hidden = True  # Start hidden

    fewclouds_tile = displayio.TileGrid(fewclouds_bitmap, pixel_shader=fewclouds_palette)
    fewclouds_tile.x = 0
    fewclouds_tile.y = 0
    fewclouds_tile.hidden = True  # Start hidden

    rain_cloud_tile = displayio.TileGrid(rain_cloud_bitmap, pixel_shader=rain_cloud_palette)
    rain_cloud_tile.x = 0
    rain_cloud_tile.y = 0
    rain_cloud_tile.hidden = True  # Start hidden
    
    wind_cloud_tile = displayio.TileGrid(wind_cloud_bitmap, pixel_shader=wind_cloud_palette)
    wind_cloud_tile.x = 0
    wind_cloud_tile.y = 0
    wind_cloud_tile.hidden = True  # Start hidden
    
    cloud_tile = displayio.TileGrid(cloud_bitmap, pixel_shader=cloud_palette)
    cloud_tile.x = 0
    cloud_tile.y = 0
    cloud_tile.hidden = True  # Start hidden
    
    wind_tile1 = displayio.TileGrid(wind_bitmap1, pixel_shader=wind_palette1)
    wind_tile1.x = 0
    wind_tile1.y = 0
    wind_tile1.hidden = True  # Start hidden
    
    wind_tile2 = displayio.TileGrid(wind_bitmap2, pixel_shader=wind_palette2)
    wind_tile2.x = 0
    wind_tile2.y = 0
    wind_tile2.hidden = True  # Start hidden
    
    wind_tile3 = displayio.TileGrid(wind_bitmap3, pixel_shader=wind_palette3)
    wind_tile3.x = 0
    wind_tile3.y = 0
    wind_tile3.hidden = True  # Start hidden
    
    wind_tile4 = displayio.TileGrid(wind_bitmap4, pixel_shader=wind_palette4)
    wind_tile4.x = 0
    wind_tile4.y = 0
    wind_tile4.hidden = True  # Start hidden
    
    rain_tile1 = displayio.TileGrid(rain_bitmap1, pixel_shader=rain_palette1)
    rain_tile1.x = 0
    rain_tile1.y = 0
    rain_tile1.hidden = True  # Start hidden
    
    rain_tile2 = displayio.TileGrid(rain_bitmap2, pixel_shader=rain_palette2)
    rain_tile2.x = 0
    rain_tile2.y = 0
    rain_tile2.hidden = True  # Start hidden
    
    print("Adding bitmaps to display...")

    # Add all elements in order: bitmaps first, then text on top
    root.append(sun_tile)
    root.append(fewsun_tile)
    root.append(fewclouds_tile)
    root.append(rain_cloud_tile)
    root.append(wind_cloud_tile)
    root.append(cloud_tile)
    root.append(wind_tile1)
    root.append(wind_tile2)
    root.append(wind_tile3)
    root.append(wind_tile4)
    root.append(rain_tile1)
    root.append(rain_tile2)
    root.append(day_tile)
    root.append(temp_tile)
    root.append(feels_tile)
    
    print("Display elements added successfully")
    
except Exception as e:
    print(f"Error creating weather bitmaps: {e}")
    import traceback
    traceback.print_exception(e, e, e.__traceback__)
    # Add text elements anyway so something shows
    root.append(day_tile)
    root.append(temp_tile)

# ---------- Weather Configuration ----------
# Get settings from settings.toml
API_KEY = os.getenv("OPENWEATHER_API_KEY")
CITY = os.getenv("WEATHER_CITY")
UNITS = os.getenv("WEATHER_UNITS")
UPDATE_INTERVAL = 300  # 5 minutes (free tier allows 60 calls/min, 1M calls/month)
print(f"Weather will update every {UPDATE_INTERVAL/60:.1f} minutes")

# ---------- WiFi Setup ----------
def connect_wifi():
    if not NETWORK_AVAILABLE:
        print("Network libraries not available")
        return False
        
    try:
        ssid = os.getenv("CIRCUITPY_WIFI_SSID")
        password = os.getenv("CIRCUITPY_WIFI_PASSWORD")
        if not ssid:
            print("WiFi credentials not found in settings.toml")
            return False
            
        # Try to connect multiple times
        for attempt in range(3):
            try:
                print(f"WiFi connection attempt {attempt + 1}...")
                wifi.radio.connect(ssid, password)
                print("WiFi connected successfully!")
                return True
            except Exception as e:
                print(f"Connection attempt {attempt + 1} failed: {e}")
                time.sleep(1)  # Wait a bit before retrying
                
        return False
    except Exception as e:
        print(f"WiFi error: {e}")
        return False

# ---------- Fetch Weather ----------
def fetch_weather():
    if not NETWORK_AVAILABLE:
        print("Network libraries not available")
        return None
    
    pool = None
    requests = None
    response = None
        
    try:
        # Connect if not connected
        print(f"WiFi connected: {wifi.radio.connected}")
        if not wifi.radio.connected:
            print("Connecting to WiFi...")
            if not connect_wifi():
                print("WiFi connection failed")
                return None
            print("WiFi connected!")
        
        print("Creating socket pool...")
        pool = socketpool.SocketPool(wifi.radio)
        requests = adafruit_requests.Session(pool)
        
        # Check if CITY is a zip code (5 digits followed by optional country code)
        if CITY.split(',')[0].isdigit() and len(CITY.split(',')[0]) == 5:
            zip_code, country = CITY.split(',')
            url = f"http://api.openweathermap.org/data/2.5/weather?zip={zip_code},{country.strip()}&appid={API_KEY}&units={UNITS}"
        # Check if CITY contains coordinates (contains a comma with non-digits)
        elif "," in CITY and not CITY.split(',')[0].isdigit():
            lat, lon = CITY.split(",")
            url = f"http://api.openweathermap.org/data/2.5/weather?lat={lat}&lon={lon}&appid={API_KEY}&units={UNITS}"
        else:
            url = f"http://api.openweathermap.org/data/2.5/weather?q={CITY}&appid={API_KEY}&units={UNITS}"
        print(f"Fetching weather from: {url[:60]}...")
        response = requests.get(url)
        print(f"Response status: {response.status_code}")
        
        if response.status_code == 200:
            print("Parsing weather data...")
            data = response.json()
            response.close()
            print(f"Weather data received: {data.get('name', 'Unknown')}, {data.get('main', {}).get('temp', '?')}F")
            return data
        else:
            print(f"API error: {response.status_code}")
            try:
                error_text = response.text
                print(f"Full error response: {error_text}")
                print(f"URL used: {url}")
            except:
                pass
            return None
    except ImportError as e:
        print(f"Import error: {e}")
        print("Missing library! Install adafruit_requests.mpy")
        return None
    except Exception as e:
        print(f"Weather fetch error: {e}")
        import traceback
        traceback.print_exception(e, e, e.__traceback__)
        return None
    finally:
        # Clean up all network resources
        if response:
            try:
                response.close()
            except:
                pass
        if requests:
            try:
                requests.close()
            except:
                pass
        if pool:
            try:
                pool.close()
            except:
                pass

# ---------- Parse & Display ----------
def update_display(weather_data):
    if not weather_data:
        print("No weather data")
        return
    
    try:
        # Actual temperature (numbers are 4px wide) + degree symbol
        temp = round(float(weather_data["main"]["temp"]))  # Round to nearest integer
        temp_str = str(temp)
        print(f"\n=== Weather Update ===")
        print(f"Time: {time.localtime().tm_hour:02d}:{time.localtime().tm_min:02d}")
        print(f"Location: {weather_data.get('name', 'Unknown')}")
        print(f"Raw temp data: {weather_data['main']}")
        print(f"Setting temperature to: {temp}°C (rounded from {weather_data['main']['temp']})")
        
        # Clear the temperature bitmap
        for y in range(7):
            for x in range(13):
                temp_bitmap[x, y] = 0
        # Draw temperature digits (moved up by 1px) with variable width
        x_pos = 0
        for char in temp_str:
            width = draw_char(temp_bitmap, char, x_pos, 1)  # Pass y_offset=1 to move digits up
            x_pos += width + 1  # Add 1px space between numbers
        # Draw degree symbol after last digit + space
        draw_degree_3x3(temp_bitmap, x_pos, 0)
        
        # Feels like temperature
        feels_like = round(float(weather_data["main"]["feels_like"]))  # Round to nearest integer
        feels_str = str(feels_like)
        print(f"Setting feels like to: {feels_like}°C (rounded from {weather_data['main']['feels_like']})")
        # Clear the feels like bitmap
        for y in range(7):
            for x in range(13):
                feels_bitmap[x, y] = 0
        # Draw feels like digits (moved up by 1px) with variable width
        x_pos = 0
        for char in feels_str:
            width = draw_char(feels_bitmap, char, x_pos, 1)  # Pass y_offset=1 to move digits up
            x_pos += width + 1  # Add 1px space between numbers
        # Draw degree symbol after last digit + space
        draw_degree_3x3(feels_bitmap, x_pos, 0)
        print(f"Feels like temperature updated to: {feels_like}")
        
        # Day of week (letters are 5px wide)
        now = time.localtime()
        day_str = DAYS[now.tm_wday]  # 0=Monday, 6=Sunday
        # Clear the day bitmap
        for y in range(6):
            for x in range(17):
                day_bitmap[x, y] = 0
        # Draw each character with variable width
        x_pos = 0
        for char in day_str:
            width = draw_char(day_bitmap, char, x_pos)
            x_pos += width + 1  # Add 1px space between letters
            
        # Update weather state based on conditions
        try:
            weather_id = weather_data["weather"][0]["id"]
            wind_speed = weather_data["wind"]["speed"]
            
            # Hide all weather tiles first
            sun_tile.hidden = True
            fewsun_tile.hidden = True
            fewclouds_tile.hidden = True
            rain_cloud_tile.hidden = True
            wind_cloud_tile.hidden = True
            cloud_tile.hidden = True
            wind_tile1.hidden = True
            wind_tile2.hidden = True
            wind_tile3.hidden = True
            wind_tile4.hidden = True
            rain_tile1.hidden = True
            rain_tile2.hidden = True
            
            # Get weather description
            weather_desc = weather_data["weather"][0]["description"].lower()
            
            # Check for rain first (2xx: Thunderstorm, 3xx: Drizzle, 5xx: Rain)
            if weather_id < 600:
                # If extremely windy (> 10 m/s or ~22mph), show wind instead
                if wind_speed > 10:
                    print("Showing wind condition (extreme wind)")
                    wind_cloud_tile.hidden = False
                    wind_tile1.hidden = False  # Show first frame, animation will handle the rest
                else:
                    print("Showing rain condition")
                    rain_cloud_tile.hidden = False
                    rain_tile1.hidden = False  # Rain animation will handle toggling between frames
            # If not raining, check for normal wind condition (> 5.5 m/s or ~12mph)
            elif wind_speed > 5.5:
                print("Showing wind condition")
                wind_cloud_tile.hidden = False
                wind_tile1.hidden = False  # Show first frame, animation will handle the rest
            # Check for clear sky
            elif weather_id == 800:
                print("Showing clear sky condition")
                sun_tile.hidden = False
            # Check for few clouds (801)
            elif weather_id == 801:
                print("Showing few clouds condition")
                fewsun_tile.hidden = False
                fewclouds_tile.hidden = False
            # Check for scattered or broken clouds (802-803)
            elif weather_id in [802, 803]:
                print("Showing scattered/broken clouds condition")
                cloud_tile.hidden = False
            # Check for other cloudy conditions (804 and others)
            elif weather_id > 803:
                print("Showing overcast condition")
                cloud_tile.hidden = False
            else:
                # Default to clear sky if no specific condition matches
                print("Defaulting to clear sky condition")
                sun_tile.hidden = False
        except Exception as e:
            print(f"Error updating weather state: {e}")
            # Default to rain display on error
            rain_cloud_tile.hidden = False
            rain_tile1.hidden = False
        
    except Exception as e:
        print(f"Parse error: {e}")

# ---------- Main Loop ----------
global last_status_minute
last_update = 0
last_rain_anim = 0
last_wind_anim = 0
last_status_minute = -1  # Track last minute we showed status
rain_frame = 1  # Track which rain frame is showing (1 or 2)
wind_frame = 1  # Track which wind frame is showing (1-4)
weather_data = None
RAIN_ANIM_INTERVAL = 1  # Toggle rain animation every 1 second
WIND_ANIM_INTERVAL = 0.25  # Toggle wind animation every 0.25 seconds

print("Starting weather loop...")

# Try initial fetch with retries
for attempt in range(3):
    print(f"Initial weather fetch attempt {attempt + 1}...")
    if connect_wifi():
        weather_data = fetch_weather()
        if weather_data:
            update_display(weather_data)
            last_update = time.monotonic()
            last_rain_anim = time.monotonic()
            break
    time.sleep(2)  # Wait between attempts

while True:
    check_toggle()
    
    # Animate rain (toggle between frames every 1 second)
    try:
        if time.monotonic() - last_rain_anim >= RAIN_ANIM_INTERVAL:
            # Only animate if rain is currently showing (check cloud visibility)
            if not rain_cloud_tile.hidden:
                if rain_frame == 1:
                    rain_tile1.hidden = True
                    rain_tile2.hidden = False
                    rain_frame = 2
                else:
                    rain_tile1.hidden = False
                    rain_tile2.hidden = True
                    rain_frame = 1
            last_rain_anim = time.monotonic()
    except:
        pass  # If rain tiles don't exist, skip animation
        
    # Animate wind (toggle between frames every 0.25 seconds)
    try:
        if time.monotonic() - last_wind_anim >= WIND_ANIM_INTERVAL:
            # Only animate if wind is currently showing (check cloud visibility)
            if not wind_cloud_tile.hidden:
                # Show next frame before hiding current frame
                if wind_frame == 1:
                    wind_tile2.hidden = False  # Show next frame
                    wind_tile3.hidden = True   # Make sure others are hidden
                    wind_tile4.hidden = True
                    wind_tile1.hidden = True   # Hide current frame last
                    wind_frame = 2
                elif wind_frame == 2:
                    wind_tile3.hidden = False
                    wind_tile4.hidden = True
                    wind_tile1.hidden = True
                    wind_tile2.hidden = True
                    wind_frame = 3
                elif wind_frame == 3:
                    wind_tile4.hidden = False
                    wind_tile1.hidden = True
                    wind_tile2.hidden = True
                    wind_tile3.hidden = True
                    wind_frame = 4
                else:  # wind_frame == 4
                    wind_tile1.hidden = False
                    wind_tile2.hidden = True
                    wind_tile3.hidden = True
                    wind_tile4.hidden = True
                    wind_frame = 1
            last_wind_anim = time.monotonic()
    except:
        pass  # If wind tiles don't exist, skip animation
    
    # Update weather periodically (this also updates day of week)
    time_since_update = time.monotonic() - last_update
    if time_since_update >= UPDATE_INTERVAL:
        now = time.localtime()
        print(f"\n=== Weather Update Check ===")
        print(f"Current time: {now.tm_hour:02d}:{now.tm_min:02d}:{now.tm_sec:02d}")
        print(f"Time since last update: {time_since_update/60:.1f} minutes")
        
        # Try to update with retries
        for attempt in range(3):
            print(f"Weather update attempt {attempt + 1}...")
            if not wifi.radio.connected and not connect_wifi():
                print("WiFi reconnection failed")
                time.sleep(2)
                continue
                
            weather_data = fetch_weather()
            if weather_data:
                update_display(weather_data)
                last_update = time.monotonic()
                break
            time.sleep(2)  # Wait between attempts
    
    # Show status every minute (but avoid duplicate prints)
    current_minute = int(time.monotonic()) // 60
    if current_minute != last_status_minute:
        now = time.localtime()
        minutes_until_update = (UPDATE_INTERVAL - (time.monotonic() - last_update)) / 60
        print(f"\nStatus at {now.tm_hour:02d}:{now.tm_min:02d}:{now.tm_sec:02d}")
        print(f"Next update in: {minutes_until_update:.1f} minutes")
        last_status_minute = current_minute
    
    time.sleep(0.1)

