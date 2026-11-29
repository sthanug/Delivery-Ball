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


ROOF = [
    [0, 1, 2],
    [12, 13, 14],
    [24, 25, 26],
]
BLUE_ROOF = [[6, 7, 8], [18, 19, 20], [30, 31, 32]]
WALL = 37
BROWN_WALL = 43
DOOR = 52
SHOP = 56
SHOP_RIGHT = 57
SIDEWALK = 88
SIDEWALK_CRACKED = 100
ROAD_TOP = 63
ROAD_BOTTOM = 75
CROSSWALK_TOP = 64
CROSSWALK_BOTTOM = 76
ROAD_COLOR = (62, 70, 92)

PROPS = {
    "T": 71,
    "O": 70,
    "H": 82,
    "L": 84,
    "K": 96,
    "t": 109,
    "R": 118,
    "F": 102,
    "f": 130,
    "<": 93,
    "=": 94,
    ">": 95,
}

TALL_PROPS = {
    "Y": (68, 80),
    "Z": (67, 79),
    "l": (86, 98),
    "p": (87, 99),
}

CITY_MAP = [
    ".####....BBBB...###L",
    ".####.Y..BBBB.Y.###.",
    ".wdww.t..bsSb.F.wdw.",
    "l.P.......P......P.l",
    "rrrrrrrzrrrrrrzrrrrr",
    "rrrrrrrzrrrrrrzrrrrr",
    "..H<=>....f.....<=>K",
    "...BBB..Y.####..BBB.",
    "...BBB.H..####..BBB.",
    "...sSb....wwdw..sSb.",
    "l...P.......P....P.l",
    "rrrrrrrrzrrrrrrzrrrr",
    "rrrrrrrrzrrrrrrzrrrr",
    "..P..F....P...t..P..",
    "T.f<=>.Y.ff.O.<=>.ZT",
]

ROADS = "rz"
SOLID = "#BwdbsS" + "".join(PROPS) + "".join(TALL_PROPS)
SMALL_SOLID = "LKtRFlp"

CAR_ROADS = [(4, 1), (11, -1)]
CAR_DESIGNS = [((110, 111), (122, 123)), ((112, 113), (124, 125))]


def is_roof(x, y, char):
    if y < 0 or y >= len(CITY_MAP) or x < 0 or x >= len(CITY_MAP[y]):
        return False
    return CITY_MAP[y][x] == char


def is_road(x, y):
    if y < 0 or y >= len(CITY_MAP):
        return False
    return CITY_MAP[y][x] in ROADS


def roof_tile(x, y, char, grid):
    if not is_roof(x, y - 1, char):
        row = 0
    elif not is_roof(x, y + 1, char):
        row = 2
    else:
        row = 1

    if not is_roof(x - 1, y, char):
        col = 0
    elif not is_roof(x + 1, y, char):
        col = 2
    else:
        col = 1

    return grid[row][col]


def build_city():
    city = pygame.Surface(screen.get_size())
    city.fill(ROAD_COLOR)

    for y, line in enumerate(CITY_MAP):
        for x, char in enumerate(line):
            pos = (x * BIG, y * BIG)

            if char in ROADS:
                top_lane = not is_road(x, y - 1)
                if char == "z":
                    city.blit(tiles[CROSSWALK_TOP if top_lane else CROSSWALK_BOTTOM], pos)
                else:
                    city.blit(tiles[ROAD_TOP if top_lane else ROAD_BOTTOM], pos)
                continue

            if (x * 7 + y * 3) % 9 == 0:
                city.blit(tiles[SIDEWALK_CRACKED], pos)
            else:
                city.blit(tiles[SIDEWALK], pos)

            if char == "#":
                city.blit(tiles[roof_tile(x, y, "#", ROOF)], pos)
            elif char == "B":
                city.blit(tiles[roof_tile(x, y, "B", BLUE_ROOF)], pos)
            elif char == "w":
                city.blit(tiles[WALL], pos)
            elif char == "d":
                city.blit(tiles[DOOR], pos)
            elif char == "b":
                city.blit(tiles[BROWN_WALL], pos)
            elif char == "s":
                city.blit(tiles[SHOP], pos)
            elif char == "S":
                city.blit(tiles[SHOP_RIGHT], pos)
            elif char in PROPS:
                city.blit(tiles[PROPS[char]], pos)
            elif char in TALL_PROPS:
                top, bottom = TALL_PROPS[char]
                city.blit(tiles[bottom], pos)
                if y > 0:
                    city.blit(tiles[top], (x * BIG, (y - 1) * BIG))

    return city


for row_number, line in enumerate(CITY_MAP):
    if len(line) != 20:
        print(f"MAP WARNING: row {row_number} has {len(line)} characters, not 20")

city_surface = build_city()


walls = []
for y, line in enumerate(CITY_MAP):
    for x, char in enumerate(line):
        if char in SOLID:
            rect = pygame.Rect(x * BIG, y * BIG, BIG, BIG)
            if char in SMALL_SOLID:
                rect = rect.inflate(-16, -16)
            walls.append(rect)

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
    return pygame.Rect(int(ball_x - BALL_RADIUS), int(ball_y - BALL_RADIUS),
                       BALL_RADIUS * 2, BALL_RADIUS * 2)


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

person_spots = []
for y, line in enumerate(CITY_MAP):
    for x, char in enumerate(line):
        if char == "P":
            person_spots.append(pygame.Rect(x * BIG, y * BIG, BIG, BIG))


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
            (255, 120, 30)
        ])
    })

def spawn_delivery_particles(x, y, colors=None, count=18, speed_range=(80, 250), lifetime=0.5, size_range=(3, 6)):
    if colors is None:
        colors = [
            (255, 220, 60),
            (255, 160, 40),
            (255, 255, 255)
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
            "color": random.choice(colors)
        })

def add_notification(text, duration=NOTIFICATION_DURATION, rainbow=False):
    notifications.append({
        "text": text,
        "timer": duration,
        "rainbow": rainbow
    })

def draw_particles():
    for particle in particles:
        pygame.draw.circle(
            screen,
            particle["color"],
            (int(particle["x"]), int(particle["y"])),
            particle["size"]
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
                    (255, 255, 255)
                ],
                count=8,
                speed_range=(50, 120),
                lifetime=0.12,
                size_range=(1, 3)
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
                spawn_delivery_particles(ball_x, ball_y,
                colors=[
                (255, 90, 50),
                (255, 140, 40),
                (255, 220, 100),
                (255, 255, 255)
            ],
                count=12,
                speed_range=(150, 350)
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
    global time_left, game_over, cars, car_timers, boost_timer, hit_cooldown, boost_trail_timer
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
