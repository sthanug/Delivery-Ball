import asyncio
import sys
import pygame
import random
import json
import importlib
from pathlib import Path

WEB = sys.platform == "emscripten"

HIGH_SCORE_KEY = "high_score"
HIGH_SCORE_FILE = Path(__file__).resolve().parent / "high_score"


def load_high_score():
    try:
        if WEB:
            browser_js = importlib.import_module("js")
            saved = browser_js.localStorage.getItem(HIGH_SCORE_KEY)
            return int(saved) if saved is not None else 0
        if HIGH_SCORE_FILE.exists():
            return int(json.loads(HIGH_SCORE_FILE.read_text()).get("high_score", 0))
    except Exception:
        pass
    return 0


def save_high_score(value):
    try:
        if WEB:
            browser_js = importlib.import_module("js")
            browser_js.localStorage.setItem(HIGH_SCORE_KEY, str(value))
        else:
            HIGH_SCORE_FILE.write_text(json.dumps({"high_score": value}))
    except Exception as error:
        print("Could not save high score:", error)


def update_milestones():
    global ball_milestone_unlocked, background_milestone_unlocked
    global shake_timer

    if score >= BALL_MILESTONE and not ball_milestone_unlocked:
        ball_milestone_unlocked = True
        shake_timer = 0.15
        add_notification("BALL RGB UNLOCKED!", rainbow=True)

    if score >= BACKGROUND_MILESTONE and not background_milestone_unlocked:
        background_milestone_unlocked = True
        shake_timer = 0.2
        add_notification("CITY RGB UNLOCKED!", rainbow=True)


def check_high_score():
    global new_high_score

    # Compare against the saved record, but don't save until game over.
    if score > high_score and not new_high_score:
        new_high_score = True
        add_notification("NEW HIGHSCORE!", duration=4.0, rainbow=True)


high_score = load_high_score()
new_high_score = False

TILE = 16
SPACING = 1
SCALE = 3
BIG = TILE * SCALE
GRID_COLS = 20
GRID_ROWS = 15

try:
    ASSET_DIR = Path(__file__).resolve().parent / "assets"
except NameError:
    ASSET_DIR = Path("assets")

pygame.init()
if WEB:
    screen = pygame.display.set_mode((960, 720))
else:
    screen = pygame.display.set_mode((960, 720), pygame.SCALED | pygame.FULLSCREEN)
pygame.display.set_caption("Delivery Ball")
clock = pygame.time.Clock()
WIDTH, HEIGHT = screen.get_size()


def load_tiles(path):
    sheet = pygame.image.load(str(path)).convert_alpha()
    cols = (sheet.get_width() + SPACING) // (TILE + SPACING)
    rows = (sheet.get_height() + SPACING) // (TILE + SPACING)

    tiles = []
    for row in range(rows):
        for col in range(cols):
            x = col * (TILE + SPACING)
            y = row * (TILE + SPACING)
            tile = sheet.subsurface((x, y, TILE, TILE))
            tile = pygame.transform.scale(tile, (BIG, BIG))
            tiles.append(tile)
    return tiles, cols


tiles, cols = load_tiles(ASSET_DIR / "images" / "tilemap.png")

PACKAGE_SIZE = 28

package_image = pygame.image.load(str(ASSET_DIR / "images" / "packages.png")).convert_alpha()
package_image = pygame.transform.scale(package_image, (PACKAGE_SIZE, PACKAGE_SIZE))

AUDIO_DIR = ASSET_DIR / "audio"

pickup_sound = pygame.mixer.Sound(str(AUDIO_DIR / "PackageCollected.ogg"))
deliver_sound = pygame.mixer.Sound(str(AUDIO_DIR / "PackageDelivered.ogg"))
car_sound = pygame.mixer.Sound(str(AUDIO_DIR / "HitCar.ogg"))
bounce_sound = pygame.mixer.Sound(str(AUDIO_DIR / "Bounce.ogg"))

pickup_sound.set_volume(1.0)
deliver_sound.set_volume(1.0)
car_sound.set_volume(1.0)
bounce_sound.set_volume(0.45)

pygame.mixer.music.load(str(AUDIO_DIR / "Music.ogg"))
pygame.mixer.music.set_volume(0.5)
pygame.mixer.music.play(-1)

FONT_FILE = ASSET_DIR / "fonts" / "ARCADECLASSIC.TTF"
FONT_PATH = str(FONT_FILE) if FONT_FILE.exists() else None

if FONT_PATH is None:
    print("FONT NOT FOUND:", FONT_FILE)

hud_font = pygame.font.Font(FONT_PATH, 40)
big_font = pygame.font.Font(FONT_PATH, 96)
button_font = pygame.font.Font(FONT_PATH, 44)


ROAD_COLOR = (62, 70, 92)
SIDEWALK_CLEAN = 88
SIDEWALK_CRACKED = 100

ROAD_H_TOP = 63
ROAD_H_BOT = 75
CROSSWALK_H_TOP = 64
CROSSWALK_H_BOT = 76

ROOF_STYLES = {
    "brown": {
        "grid": [
            [0, 1, 2],
            [12, 13, 14],
            [24, 25, 26],
        ],
        "v_strip": (3, 15, 27),
        "h_strip": (4, 16, 5),
        "single": 17,
        "details": (28, 29),
    },
    "blue": {
        "grid": [
            [6, 7, 8],
            [18, 19, 20],
            [30, 31, 32],
        ],
        "v_strip": (9, 21, 33),
        "h_strip": (10, 22, 11),
        "single": 23,
        "details": (34, 35),
    },
}

WALL_STYLES = {
    "red": {
        "upper_left": 36,
        "upper_mids": (37, 38, 39),
        "upper_right": 41,
        "upper_single": 60,
        "window_1": 40,
        "lower_left": 48,
        "lower_mid": 49,
        "lower_right": 53,
        "lower_single": 72,
        "door_1": 52,
        "double_2": (50, 51),  # double doors
    },
    "brown": {
        "upper_left": 42,
        "upper_mids": (43, 44, 45),
        "upper_right": 47,
        "upper_single": 66,
        "window_1": 46,
        "lower_left": 54,
        "lower_mid": 55,
        "lower_right": 59,
        "lower_single": 78,
        "door_1": 58,
        "double_2": (56, 57),  # wide shop window
    },
}

# Multi-tile props grouped together so we don't have to place them tile by tile
PREFABS = {
    "bus_shelter": [
        [91, 92],
        [103, 104],
    ],
    "wood_fence_yard": [
        [105, 107],
        [129, 131],
    ],
    "chain_fence_3": [
        [126, 127, 128],
    ],
    "wood_fence_3": [
        [129, 130, 131],
    ],
    "bush_planter_2": [
        [81, 83],
    ],
    "bush_planter_3": [
        [81, 82, 83],
    ],
    "wood_bench_2": [
        [93, 95],
    ],
    "wood_bench_3": [
        [93, 94, 95],
    ],
}

TALL_PROPS = {
    "tree_yellow": (67, 79),
    "tree_green": (68, 80),
    "pipe_pole": (85, 97),
    "lamp": (86, 98),
    "utility_pole": (87, 99),
}

SINGLE_PROPS = {
    "planter_empty": 69,
    "shrub_yellow": 70,
    "shrub_green": 71,
    "sign_stop": 84,
    "sign_car": 96,
    "wire": 90,
    "hydrant": 102,
    "barrel": 109,
    "trash_bag": 118,
}

CAR_ROADS = [(4, 1), (11, -1)]
CAR_DESIGNS = [((110, 111), (122, 123)), ((112, 113), (124, 125))]


class CityMapBuilder:
    def __init__(self, width, height):
        self.surface = pygame.Surface((width, height))
        self.surface.fill(ROAD_COLOR)
        self.walls = []
        self.person_spots = []
        self.overhead_draws = []

    def blit_tile(self, tile_index, gx, gy):
        if 0 <= gx < GRID_COLS and 0 <= gy < GRID_ROWS:
            self.surface.blit(tiles[tile_index], (gx * BIG, gy * BIG))

    def stamp_roof_detail(self, detail_tile_index, gx, gy):
        # Trim the outer edges so roof patches don't overwrite the roof borders
        if 0 <= gx < GRID_COLS and 0 <= gy < GRID_ROWS:
            margin = 3 * SCALE
            inner_size = BIG - margin * 2
            patch = tiles[detail_tile_index].subsurface((margin, margin, inner_size, inner_size))
            self.surface.blit(patch, (gx * BIG + margin, gy * BIG + margin))

    def add_collider(self, gx, gy, gw=1, gh=1, shrink=0):
        rect = pygame.Rect(gx * BIG, gy * BIG, gw * BIG, gh * BIG)
        if shrink:
            rect = rect.inflate(-shrink, -shrink)
        self.walls.append(rect)

    def add_person_spot(self, gx, gy):
        self.person_spots.append(pygame.Rect(gx * BIG, gy * BIG, BIG, BIG))

    def fill_sidewalks(self):
        for gy in range(GRID_ROWS):
            for gx in range(GRID_COLS):
                cracked = ((gx * 11 + gy * 7 + (gx ^ gy)) % 31 == 0)
                self.blit_tile(SIDEWALK_CRACKED if cracked else SIDEWALK_CLEAN, gx, gy)

    def place_horizontal_road(self, top_row, crosswalk_cols=()):
        crosswalk_set = set(crosswalk_cols)
        for gx in range(GRID_COLS):
            is_cross = gx in crosswalk_set
            self.blit_tile(CROSSWALK_H_TOP if is_cross else ROAD_H_TOP, gx, top_row)
            self.blit_tile(CROSSWALK_H_BOT if is_cross else ROAD_H_BOT, gx, top_row + 1)

    def place_roof(self, gx, gy, w, h, style_name, details=()):
        style = ROOF_STYLES[style_name]
        if w == 1 and h == 1:
            self.blit_tile(style["single"], gx, gy)
        elif w == 1:
            t_top, t_mid, t_bot = style["v_strip"]
            for dy in range(h):
                tile_id = t_top if dy == 0 else (t_bot if dy == h - 1 else t_mid)
                self.blit_tile(tile_id, gx, gy + dy)
        elif h == 1:
            t_left, t_mid, t_right = style["h_strip"]
            for dx in range(w):
                tile_id = t_left if dx == 0 else (t_right if dx == w - 1 else t_mid)
                self.blit_tile(tile_id, gx + dx, gy)
        else:
            grid = style["grid"]
            for dy in range(h):
                r_idx = 0 if dy == 0 else (2 if dy == h - 1 else 1)
                for dx in range(w):
                    c_idx = 0 if dx == 0 else (2 if dx == w - 1 else 1)
                    self.blit_tile(grid[r_idx][c_idx], gx + dx, gy + dy)

        detail_tiles = style["details"]
        for dx, dy, variant in details:
            self.stamp_roof_detail(detail_tiles[variant % len(detail_tiles)], gx + dx, gy + dy)

    def place_building(
        self,
        gx,
        gy,
        w,
        roof_rows,
        roof_style,
        wall_style=None,
        windows_1=(),
        doors_1=(),
        doubles_2=(),
        roof_details=(),
    ):
        self.place_roof(gx, gy, w, roof_rows, roof_style, details=roof_details)
        total_rows = roof_rows

        if wall_style is not None:
            style = WALL_STYLES[wall_style]
            upper_y = gy + roof_rows
            lower_y = gy + roof_rows + 1
            total_rows += 2

            if w == 1:
                self.blit_tile(style["upper_single"], gx, upper_y)
                self.blit_tile(style["lower_single"], gx, lower_y)
            else:
                mids = style["upper_mids"]
                for dx in range(w):
                    if dx == 0:
                        u_tile = style["upper_left"]
                        l_tile = style["lower_left"]
                    elif dx == w - 1:
                        u_tile = style["upper_right"]
                        l_tile = style["lower_right"]
                    else:
                        u_tile = mids[(gx + dx) % len(mids)]
                        l_tile = style["lower_mid"]
                    self.blit_tile(u_tile, gx + dx, upper_y)
                    self.blit_tile(l_tile, gx + dx, lower_y)

                for dx in windows_1:
                    if 0 < dx < w - 1:
                        self.blit_tile(style["window_1"], gx + dx, upper_y)

                for dx in doors_1:
                    if 0 < dx < w - 1:
                        self.blit_tile(style["door_1"], gx + dx, lower_y)

                left_2, right_2 = style["double_2"]
                for dx in doubles_2:
                    if 0 < dx < w - 2:
                        self.blit_tile(left_2, gx + dx, lower_y)
                        self.blit_tile(right_2, gx + dx + 1, lower_y)

        self.add_collider(gx, gy, w, total_rows)

    def place_prefab(self, gx, gy, prefab_name, solid=True, shrink=8):
        grid = PREFABS[prefab_name]
        h = len(grid)
        w = len(grid[0])
        for dy, row in enumerate(grid):
            for dx, tile_id in enumerate(row):
                self.blit_tile(tile_id, gx + dx, gy + dy)
        if solid:
            self.add_collider(gx, gy, w, h, shrink=shrink)

    def place_prop(self, gx, gy, prop_name, solid=True, shrink=16, overhead=False):
        tile_id = SINGLE_PROPS[prop_name]
        if overhead:
            self.overhead_draws.append((tile_id, gx, gy))
        else:
            self.blit_tile(tile_id, gx, gy)
        if solid:
            self.add_collider(gx, gy, 1, 1, shrink=shrink)

    def place_tall_prop(self, gx, gy_base, prop_name, solid=True, shrink=16):
        # Draw the top half later so it overlaps whatever is behind it
        top_id, bot_id = TALL_PROPS[prop_name]
        self.blit_tile(bot_id, gx, gy_base)
        if gy_base > 0:
            self.overhead_draws.append((top_id, gx, gy_base - 1))
        if solid:
            collider_top = max(gy_base - 1, 0)
            collider_height = 2 if gy_base > 0 else 1
            self.add_collider(gx, collider_top, 1, collider_height, shrink=shrink)

    def finalize(self):
        for tile_id, gx, gy in self.overhead_draws:
            self.blit_tile(tile_id, gx, gy)
        return self.surface, self.walls, self.person_spots


def build_city():
    builder = CityMapBuilder(WIDTH, HEIGHT)
    builder.fill_sidewalks()

    # Main roads with crosswalks
    builder.place_horizontal_road(4, crosswalk_cols=(5, 14))
    builder.place_horizontal_road(11, crosswalk_cols=(5, 14))

    # --- Top block ---
    builder.place_building(
        gx=0, gy=0, w=5, roof_rows=1,
        roof_style="brown", wall_style="red",
        windows_1=(1, 3), doubles_2=(1,),
    )

    builder.place_building(
        gx=7, gy=0, w=6, roof_rows=1,
        roof_style="blue", wall_style="brown",
        windows_1=(1, 4), doors_1=(1,), doubles_2=(2,),
    )

    builder.place_building(
        gx=15, gy=0, w=4, roof_rows=1,
        roof_style="brown", wall_style="red",
        windows_1=(1,), doors_1=(2,),
    )
    builder.place_building(
        gx=19, gy=0, w=1, roof_rows=1,
        roof_style="blue", wall_style="brown",
    )

    builder.place_prop(0, 3, "sign_stop")
    builder.place_prop(19, 3, "sign_car")

    # --- Middle block ---
    builder.place_building(
        gx=0, gy=6, w=5, roof_rows=2,
        roof_style="blue", wall_style="brown",
        windows_1=(1, 3), doubles_2=(1,), doors_1=(3,),
    )
    builder.place_tall_prop(6, 9, "lamp")

    builder.place_building(
        gx=7, gy=6, w=4, roof_rows=2,
        roof_style="brown", wall_style="red",
        windows_1=(1, 2), doubles_2=(1,),
    )

    # Bus stop and bench
    builder.place_prefab(11, 6, "bus_shelter", solid=True, shrink=8)
    builder.place_prefab(11, 8, "wood_bench_2", solid=True, shrink=10)
    builder.place_prop(12, 9, "planter_empty")

    builder.place_prop(15, 6, "shrub_yellow")
    builder.place_building(
        gx=15, gy=7, w=1, roof_rows=1,
        roof_style="brown", wall_style="red",
    )
    builder.place_building(
        gx=16, gy=6, w=4, roof_rows=2,
        roof_style="brown", wall_style="red",
        windows_1=(1,), doors_1=(1,),
    )

    builder.place_prop(0, 10, "hydrant")
    builder.place_prop(19, 10, "barrel")

    # --- Bottom edge (rooftops and park area) ---
    builder.place_building(
        gx=0, gy=13, w=3, roof_rows=2,
        roof_style="brown", wall_style=None,
    )
    builder.place_building(
        gx=3, gy=13, w=1, roof_rows=2,
        roof_style="blue", wall_style=None,
    )

    builder.place_tall_prop(4, 14, "tree_green")
    builder.place_prefab(5, 14, "chain_fence_3", solid=True, shrink=6)
    builder.place_tall_prop(8, 14, "utility_pole")
    builder.place_prop(9, 13, "wire", solid=False, overhead=True)
    builder.place_prop(9, 14, "trash_bag")
    builder.place_tall_prop(10, 14, "utility_pole")
    builder.place_prefab(11, 14, "bush_planter_3", solid=True, shrink=6)
    builder.place_tall_prop(14, 14, "lamp")
    builder.place_tall_prop(15, 14, "tree_yellow")

    builder.place_building(
        gx=16, gy=13, w=1, roof_rows=2,
        roof_style="brown", wall_style=None,
    )
    builder.place_building(
        gx=17, gy=13, w=3, roof_rows=2,
        roof_style="blue", wall_style=None,
    )

    # Spots where people can spawn for pickups and deliveries
    delivery_coords = [
        (2, 3), (5, 2), (8, 3), (14, 3), (17, 3),
        (3, 10), (6, 7), (8, 10), (11, 9), (13, 7), (17, 10),
        (5, 13), (9, 13), (13, 13),
    ]
    for gx, gy in delivery_coords:
        builder.add_person_spot(gx, gy)

    return builder.finalize()


city_surface, walls, person_spots = build_city()

BALL_RADIUS = 12
ACCEL = 1500
MAX_SPEED = 460
DRAG = 1.0
BOUNCE = 0.9
BOUNCE_SOUND_MIN_SPEED = 220
BALL_MILESTONE = 1000
BACKGROUND_MILESTONE = 2000

ball_milestone_unlocked = False
background_milestone_unlocked = False

ball_image = pygame.image.load(str(ASSET_DIR / "images" / "ball.png")).convert_alpha()
ball_image = pygame.transform.scale(ball_image, (BALL_RADIUS * 2 + 4, BALL_RADIUS * 2 + 4))
tint_color = (255, 19, 240)
ball_image.fill(tint_color, special_flags=pygame.BLEND_RGBA_MULT)

START_X = 6 * BIG + BIG / 2
START_Y = 3 * BIG + BIG / 2
ball_x = START_X
ball_y = START_Y
ball_vx = 0
ball_vy = 0
boost_timer = 0


def ball_rect():
    return pygame.Rect(
        int(ball_x - BALL_RADIUS),
        int(ball_y - BALL_RADIUS),
        BALL_RADIUS * 2,
        BALL_RADIUS * 2,
    )


def move_ball(dt):
    global ball_x, ball_y, ball_vx, ball_vy
    wall_hit = False
    wall_hit_speed = 0

    keys = pygame.key.get_pressed()
    right = keys[pygame.K_d] or keys[pygame.K_RIGHT]
    left = keys[pygame.K_a] or keys[pygame.K_LEFT]
    down = keys[pygame.K_s] or keys[pygame.K_DOWN]
    up = keys[pygame.K_w] or keys[pygame.K_UP]
    ball_vx += (right - left) * ACCEL * dt
    ball_vy += (down - up) * ACCEL * dt

    if boost_timer > 0:
        limit = MAX_SPEED * 2
    else:
        limit = MAX_SPEED
        ball_vx -= ball_vx * DRAG * dt
        ball_vy -= ball_vy * DRAG * dt

    speed = (ball_vx ** 2 + ball_vy ** 2) ** 0.5
    if speed > limit:
        ball_vx = ball_vx / speed * limit
        ball_vy = ball_vy / speed * limit

    ball_x += ball_vx * dt
    for wall in walls:
        if ball_rect().colliderect(wall):
            if ball_vx > 0:
                ball_x = wall.left - BALL_RADIUS
            else:
                ball_x = wall.right + BALL_RADIUS
            impact_speed = abs(ball_vx)
            ball_vx = -ball_vx * BOUNCE
            if impact_speed >= BOUNCE_SOUND_MIN_SPEED:
                wall_hit = True
                wall_hit_speed = max(wall_hit_speed, impact_speed)

    ball_y += ball_vy * dt
    for wall in walls:
        if ball_rect().colliderect(wall):
            if ball_vy > 0:
                ball_y = wall.top - BALL_RADIUS
            else:
                ball_y = wall.bottom + BALL_RADIUS
            impact_speed = abs(ball_vy)
            ball_vy = -ball_vy * BOUNCE
            if impact_speed >= BOUNCE_SOUND_MIN_SPEED:
                wall_hit = True
                wall_hit_speed = max(wall_hit_speed, impact_speed)

    if ball_x < BALL_RADIUS:
        ball_x = BALL_RADIUS
        impact_speed = abs(ball_vx)
        ball_vx = abs(ball_vx) * BOUNCE
        if impact_speed >= BOUNCE_SOUND_MIN_SPEED:
            wall_hit = True
            wall_hit_speed = max(wall_hit_speed, impact_speed)
    if ball_x > WIDTH - BALL_RADIUS:
        ball_x = WIDTH - BALL_RADIUS
        impact_speed = abs(ball_vx)
        ball_vx = -abs(ball_vx) * BOUNCE
        if impact_speed >= BOUNCE_SOUND_MIN_SPEED:
            wall_hit = True
            wall_hit_speed = max(wall_hit_speed, impact_speed)
    if ball_y < BALL_RADIUS:
        ball_y = BALL_RADIUS
        impact_speed = abs(ball_vy)
        ball_vy = abs(ball_vy) * BOUNCE
        if impact_speed >= BOUNCE_SOUND_MIN_SPEED:
            wall_hit = True
            wall_hit_speed = max(wall_hit_speed, impact_speed)
    if ball_y > HEIGHT - BALL_RADIUS:
        ball_y = HEIGHT - BALL_RADIUS
        impact_speed = abs(ball_vy)
        ball_vy = -abs(ball_vy) * BOUNCE
        if impact_speed >= BOUNCE_SOUND_MIN_SPEED:
            wall_hit = True
            wall_hit_speed = max(wall_hit_speed, impact_speed)

    if wall_hit:
        volume = min(1.0, wall_hit_speed / MAX_SPEED)
        volume = max(0.15, volume)

        bounce_sound.set_volume(0.45 * volume)
        bounce_sound.play()


def draw_ball():
    image = ball_image

    if ball_milestone_unlocked:
        image = ball_image.copy()

        tint = pygame.Surface(image.get_size())
        tint.fill(get_rainbow_color())

        image.blit(tint, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

    rect = image.get_rect(center=(int(ball_x), int(ball_y)))
    screen.blit(image, rect)


PERSON_TILES = [108, 120, 121]


def random_spot(avoid):
    spot = random.choice(person_spots)
    while spot == avoid:
        spot = random.choice(person_spots)
    return spot


sender = random_spot(None)
sender_look = random.choice(PERSON_TILES)
receiver = None
receiver_look = None
has_package = False
deliveries = 0
score = 0
delivery_streak = 0
notifications = []
NOTIFICATION_DURATION = 1.5
particles = []
boost_trail_timer = 0


def spawn_boost_trail():
    speed = (ball_vx ** 2 + ball_vy ** 2) ** 0.5

    if speed < 1:
        return

    direction = pygame.math.Vector2(ball_vx, ball_vy).normalize()
    behind = -direction

    x = ball_x + behind.x * 16
    y = ball_y + behind.y * 16

    particles.append({
        "x": x + random.uniform(-3, 3),
        "y": y + random.uniform(-3, 3),
        "vx": behind.x * random.uniform(30, 100) + random.uniform(-25, 25),
        "vy": behind.y * random.uniform(30, 100) + random.uniform(-25, 25),
        "timer": 0.2,
        "size": random.randint(2, 4),
        "color": random.choice([
            (255, 220, 60),
            (255, 160, 40),
            (255, 120, 30),
        ]),
    })


def spawn_delivery_particles(x, y, colors=None, count=18, speed_range=(80, 250), lifetime=0.5, size_range=(3, 6)):
    if colors is None:
        colors = [
            (255, 220, 60),
            (255, 160, 40),
            (255, 255, 255),
        ]

    for _ in range(count):
        angle = random.uniform(0, 6.28)
        speed = random.uniform(*speed_range)
        direction = pygame.math.Vector2(1, 0).rotate_rad(angle)

        particles.append({
            "x": x,
            "y": y,
            "vx": direction.x * speed,
            "vy": direction.y * speed,
            "timer": lifetime,
            "size": random.randint(*size_range),
            "color": random.choice(colors),
        })


def add_notification(text, duration=NOTIFICATION_DURATION, rainbow=False):
    notifications.append({
        "text": text,
        "timer": duration,
        "rainbow": rainbow,
    })


def draw_particles():
    for particle in particles:
        pygame.draw.circle(
            screen,
            particle["color"],
            (int(particle["x"]), int(particle["y"])),
            particle["size"],
        )


def update_particles(dt):
    for particle in particles:
        particle["x"] += particle["vx"] * dt
        particle["y"] += particle["vy"] * dt
        particle["timer"] -= dt

        particle["vx"] *= 0.96
        particle["vy"] *= 0.96

    particles[:] = [
        particle for particle in particles
        if particle["timer"] > 0
    ]


def update_people():
    global sender, sender_look, receiver, receiver_look
    global has_package, deliveries, score, delivery_streak

    if not has_package:
        if ball_rect().colliderect(sender):
            has_package = True
            pickup_sound.play()
            receiver = random_spot(sender)
            receiver_look = random.choice(PERSON_TILES)
    else:
        if ball_rect().colliderect(receiver):
            has_package = False
            deliveries += 1
            delivery_streak += 1

            streak_bonus = min((delivery_streak - 1) * 25, 100)
            delivery_reward = 100 + streak_bonus
            score += delivery_reward
            check_high_score()
            update_milestones()
            spawn_delivery_particles(
                receiver.centerx,
                receiver.centery,
                colors=[
                    (255, 215, 90),
                    (255, 240, 180),
                    (255, 255, 255),
                ],
                count=8,
                speed_range=(50, 120),
                lifetime=0.12,
                size_range=(1, 3),
            )

            add_notification(f"DELIVERY! GET {delivery_reward}")
            deliver_sound.play()
            sender = random_spot(receiver)
            sender_look = random.choice(PERSON_TILES)


def draw_box(cx, cy):
    rect = package_image.get_rect(center=(cx, cy))
    screen.blit(package_image, rect)


def draw_people():
    if has_package:
        screen.blit(tiles[receiver_look], receiver)
    else:
        screen.blit(tiles[sender_look], sender)
        draw_box(sender.centerx, sender.top - 4)


CAR_MIN_SPEED = 180
CAR_MAX_SPEED = 280
MIN_NEAR_MISS_SPEED = 300
CAR_WAIT_MIN = 1.0
CAR_WAIT_MAX = 4.0
BOOST_TIME = 2.0
HIT_COOLDOWN = 0.6
NEAR_MISS_DURATION = 0.25
SHAKE_DURATION = 0.12
SHAKE_AMOUNT = 4
shake_timer = 0


def make_car_image(design, going_right):
    (top_left, top_right), (bottom_left, bottom_right) = design
    image = pygame.Surface((BIG * 2, BIG * 2), pygame.SRCALPHA)
    image.blit(tiles[top_left], (0, 0))
    image.blit(tiles[top_right], (BIG, 0))
    image.blit(tiles[bottom_left], (0, BIG))
    image.blit(tiles[bottom_right], (BIG, BIG))
    if not going_right:
        image = pygame.transform.flip(image, True, False)
    return image


def spawn_car(row, direction):
    if direction == 1:
        x = -BIG * 2
    else:
        x = WIDTH
    return {
        "x": x,
        "y": row * BIG,
        "row": row,
        "direction": direction,
        "speed": random.randint(CAR_MIN_SPEED, CAR_MAX_SPEED),
        "image": make_car_image(random.choice(CAR_DESIGNS), direction == 1),
        "near_miss_awarded": False,
        "near_miss_timer": 0,
        "hit_player": False,
    }


cars = []
car_timers = [random.uniform(0.5, 2.0) for road in CAR_ROADS]
hit_cooldown = 0


def car_rect(car):
    return pygame.Rect(int(car["x"]) + 6, car["y"] + 30, BIG * 2 - 12, BIG * 2 - 36)


def update_cars(dt):
    global cars, ball_vx, ball_vy, boost_timer, hit_cooldown
    global score, delivery_streak, shake_timer

    for i in range(len(CAR_ROADS)):
        row, direction = CAR_ROADS[i]
        road_busy = False
        for car in cars:
            if car["row"] == row:
                road_busy = True
        if not road_busy:
            car_timers[i] -= dt
            if car_timers[i] <= 0:
                cars.append(spawn_car(row, direction))
                car_timers[i] = random.uniform(CAR_WAIT_MIN, CAR_WAIT_MAX)

    still_driving = []
    for car in cars:
        car["x"] += car["speed"] * car["direction"] * dt
        if -BIG * 2 <= car["x"] <= WIDTH:
            still_driving.append(car)
    cars = still_driving

    boost_timer = max(boost_timer - dt, 0)
    hit_cooldown = max(hit_cooldown - dt, 0)

    ball_speed = (ball_vx ** 2 + ball_vy ** 2) ** 0.5

    for car in cars:
        rect = car_rect(car)
        near_miss_rect = rect.inflate(100, 100)

        # If we hit the car, this takes priority
        if ball_rect().colliderect(rect):
            # Hitting it cancels any near-miss progress
            car["near_miss_timer"] = 0

            if hit_cooldown <= 0:
                away_x = ball_x - rect.centerx
                away_y = ball_y - rect.centery
                length = (away_x ** 2 + away_y ** 2) ** 0.5 or 1
                speed = (ball_vx ** 2 + ball_vy ** 2) ** 0.5
                new_speed = min(max(speed, 300) * 2, MAX_SPEED * 2)

                ball_vx = away_x / length * new_speed
                ball_vy = away_y / length * new_speed
                boost_timer = BOOST_TIME
                hit_cooldown = HIT_COOLDOWN
                shake_timer = SHAKE_DURATION
                score = max(score - 10, 0)
                delivery_streak = 0
                car["hit_player"] = True
                add_notification("CAR! LOSE 10")
                car_sound.play()
                spawn_delivery_particles(
                    ball_x,
                    ball_y,
                    colors=[
                        (255, 90, 50),
                        (255, 140, 40),
                        (255, 220, 100),
                        (255, 255, 255),
                    ],
                    count=12,
                    speed_range=(150, 350),
                )

            continue

        # Only count a near-miss if we're moving fast enough
        if (
            ball_speed >= MIN_NEAR_MISS_SPEED
            and ball_rect().colliderect(near_miss_rect)
            and not car["near_miss_awarded"]
            and not car["hit_player"]
        ):
            car["near_miss_timer"] += dt

            if car["near_miss_timer"] >= NEAR_MISS_DURATION:
                score += 25
                check_high_score()
                update_milestones()
                car["near_miss_awarded"] = True
                add_notification("NEAR MISS! GET 25")
        else:
            car["near_miss_timer"] = 0


def draw_cars():
    for car in cars:
        screen.blit(car["image"], (int(car["x"]), car["y"]))


ROUND_TIME = 60
time_left = ROUND_TIME
game_over = False
started = False

PLAY_AGAIN_BUTTON = pygame.Rect(0, 0, 300, 70)
PLAY_AGAIN_BUTTON.center = (WIDTH // 2, HEIGHT // 2 + 100)


def draw_hud():
    panel = pygame.Rect(0, 0, 540, 56)
    panel.midtop = (WIDTH // 2, 8)

    background = pygame.Surface(panel.size, pygame.SRCALPHA)
    pygame.draw.rect(background, (20, 20, 35, 190), background.get_rect(), border_radius=14)
    screen.blit(background, panel)
    pygame.draw.rect(screen, (255, 170, 60), panel, 3, border_radius=14)

    text = hud_font.render(f"SCORE  {score}", True, (255, 255, 255))
    screen.blit(text, text.get_rect(midleft=(panel.left + 22, panel.centery)))

    seconds = max(time_left, 0)
    color = (255, 80, 80) if seconds <= 10 else (255, 255, 255)
    text = hud_font.render(f"TIME  {seconds:.0f}", True, color)
    screen.blit(text, text.get_rect(midright=(panel.right - 18, panel.centery)))

    # Temporary rainbow notifications appear above the streak.
    popup_y = panel.bottom + 35
    for notification in notifications:
        if notification.get("rainbow", False):
            draw_rainbow_message(notification["text"], (WIDTH // 2, popup_y))
            popup_y += 42

    if delivery_streak > 0:
        draw_text(f"STREAK! {delivery_streak}", hud_font, (WIDTH // 2, popup_y))
        popup_y += 42

    # Regular notifications appear below the streak.
    for notification in notifications:
        if not notification.get("rainbow", False):
            draw_text(notification["text"], hud_font, (WIDTH // 2, popup_y))
            popup_y += 42


def draw_text(text, font, center):
    shadow = font.render(text, True, (20, 20, 30))
    image = font.render(text, True, (255, 255, 255))
    rect = image.get_rect(center=center)
    screen.blit(shadow, (rect.x + 3, rect.y + 3))
    screen.blit(image, rect)


def get_rainbow_color():
    hue = (pygame.time.get_ticks() * 0.08) % 360
    color = pygame.Color(0)
    color.hsva = (hue, 100, 100, 100)
    return color.r, color.g, color.b


def draw_rainbow_message(text, center):
    hue = (pygame.time.get_ticks() * 0.08) % 360
    color = pygame.Color(0)
    color.hsva = (hue, 100, 100, 100)
    image = hud_font.render(text, True, color)
    rect = image.get_rect(center=center)
    shadow = hud_font.render(text, True, (20, 20, 30))
    screen.blit(shadow, (rect.x + 3, rect.y + 3))
    screen.blit(image, rect)


def draw_game_over():
    shade = pygame.Surface((WIDTH, HEIGHT))
    shade.set_alpha(170)
    screen.blit(shade, (0, 0))

    if new_high_score:
        draw_rainbow_message("NEW HIGHSCORE!", (WIDTH // 2, HEIGHT // 2 - 145))

    draw_text("TIMES UP", big_font, (WIDTH // 2, HEIGHT // 2 - 90))
    draw_text(f"FINAL SCORE  {score}", hud_font, (WIDTH // 2, HEIGHT // 2))
    draw_text(f"DELIVERIES  {deliveries}", hud_font, (WIDTH // 2, HEIGHT // 2 + 45))

    mouse_over = PLAY_AGAIN_BUTTON.collidepoint(pygame.mouse.get_pos())
    color = (255, 170, 60) if mouse_over else (230, 120, 40)
    pygame.draw.rect(screen, color, PLAY_AGAIN_BUTTON, border_radius=12)
    pygame.draw.rect(screen, (40, 20, 10), PLAY_AGAIN_BUTTON, 4, border_radius=12)
    draw_text("PLAY AGAIN", button_font, PLAY_AGAIN_BUTTON.center)


def reset_game():
    global ball_x, ball_y, ball_vx, ball_vy
    global sender, sender_look, receiver, has_package, deliveries
    global score, delivery_streak, new_high_score
    global time_left, game_over, cars, car_timers, boost_timer, hit_cooldown, boost_trail_timer, shake_timer
    global ball_milestone_unlocked, background_milestone_unlocked
    ball_x = START_X
    ball_y = START_Y
    ball_vx = 0
    ball_vy = 0
    sender = random_spot(None)
    sender_look = random.choice(PERSON_TILES)
    receiver = None
    has_package = False
    deliveries = 0
    score = 0
    ball_milestone_unlocked = False
    background_milestone_unlocked = False
    delivery_streak = 0
    new_high_score = False
    notifications.clear()
    time_left = ROUND_TIME
    game_over = False
    cars = []
    car_timers = [random.uniform(0.5, 2.0) for road in CAR_ROADS]
    boost_timer = 0
    hit_cooldown = 0
    shake_timer = 0
    boost_trail_timer = 0


def draw_start_screen():
    shade = pygame.Surface((WIDTH, HEIGHT))
    shade.set_alpha(170)
    screen.blit(shade, (0, 0))

    draw_text("DELIVERY BALL", big_font, (WIDTH // 2, HEIGHT // 2 - 120))
    draw_text("60 SECONDS TO DELIVER PACKAGES", hud_font, (WIDTH // 2, HEIGHT // 2 - 30))
    draw_text("WASD OR ARROW KEYSTO MOVE", hud_font, (WIDTH // 2, HEIGHT // 2 + 15))

    mouse_over = PLAY_AGAIN_BUTTON.collidepoint(pygame.mouse.get_pos())
    color = (255, 170, 60) if mouse_over else (230, 120, 40)
    pygame.draw.rect(screen, color, PLAY_AGAIN_BUTTON, border_radius=12)
    pygame.draw.rect(screen, (40, 20, 10), PLAY_AGAIN_BUTTON, 4, border_radius=12)
    draw_text("PLAY", button_font, PLAY_AGAIN_BUTTON.center)
    if not WEB:
        draw_text("ESC TO QUIT", hud_font, (WIDTH // 2, PLAY_AGAIN_BUTTON.bottom + 35))


debug_font = pygame.font.Font(None, 24)
show_debug = False


def draw_debug():
    lines = [
        f"FPS: {clock.get_fps():.0f}",
        f"ball: ({ball_x:.0f}, {ball_y:.0f})",
        f"speed: ({ball_vx:.0f}, {ball_vy:.0f})",
        f"has_package: {has_package}",
        f"boost: {boost_timer:.1f}",
    ]
    for i, text in enumerate(lines):
        image = debug_font.render(text, True, (255, 255, 0))
        screen.blit(image, (8, 72 + i * 20))

    pygame.draw.rect(screen, (255, 0, 0), ball_rect(), 1)
    target = receiver if has_package else sender
    pygame.draw.rect(screen, (0, 255, 0), target, 2)
    for wall in walls:
        pygame.draw.rect(screen, (0, 200, 255), wall, 1)
    for car in cars:
        pygame.draw.rect(screen, (255, 0, 255), car_rect(car), 2)


async def main():
    global show_debug, started, game_over, time_left, shake_timer, boost_trail_timer, high_score, new_high_score
    global ball_milestone_unlocked, background_milestone_unlocked

    running = True
    while running:
        dt = min(clock.tick(60) / 1000, 1 / 30)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_F1:
                show_debug = not show_debug
            if event.type == pygame.KEYDOWN and event.key == pygame.K_F2:
                ball_milestone_unlocked = True
                background_milestone_unlocked = True
                add_notification("MILESTONES TEST UNLOCKED")
                shake_timer = 0.2
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE and not WEB:
                running = False
            if not started:
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if PLAY_AGAIN_BUTTON.collidepoint(event.pos):
                        started = True
                if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
                    started = True
            if game_over:
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if PLAY_AGAIN_BUTTON.collidepoint(event.pos):
                        reset_game()

        if started and not game_over:
            move_ball(dt)
            update_people()
            update_cars(dt)
            if boost_timer > 0:
                boost_trail_timer -= dt

                if boost_trail_timer <= 0:
                    spawn_boost_trail()
                    boost_trail_timer = 0.035
            else:
                boost_trail_timer = 0

            update_particles(dt)
            for notification in notifications:
                notification["timer"] -= dt

            notifications[:] = [
                notification for notification in notifications
                if notification["timer"] > 0
            ]
            time_left -= dt

            if time_left <= 0:
                time_left = 0
                if score > high_score:
                    high_score = score
                    save_high_score(high_score)
                else:
                    new_high_score = False
                game_over = True

        if background_milestone_unlocked:
            tinted_city = city_surface.copy()

            tint = pygame.Surface(screen.get_size())
            tint.fill(get_rainbow_color())
            tint.set_alpha(35)

            tinted_city.blit(tint, (0, 0))
            screen.blit(tinted_city, (0, 0))
        else:
            screen.blit(city_surface, (0, 0))

        draw_people()
        draw_ball()
        if has_package:
            draw_box(int(ball_x), int(ball_y) - 20)
        draw_cars()
        draw_particles()
        draw_hud()
        if show_debug:
            draw_debug()
        if game_over:
            draw_game_over()
        if not started:
            draw_start_screen()
        if shake_timer > 0:
            frame = screen.copy()
            screen.blit(city_surface, (0, 0))

            offset_x = random.randint(-SHAKE_AMOUNT, SHAKE_AMOUNT)
            offset_y = random.randint(-SHAKE_AMOUNT, SHAKE_AMOUNT)

            screen.blit(frame, (offset_x, offset_y))
            shake_timer = max(shake_timer - dt, 0)

        pygame.display.flip()
        await asyncio.sleep(0)

    pygame.quit()


asyncio.run(main())
