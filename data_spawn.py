"""
Каноничные данные Pet Simulator X (2021) — Мир 1: Spawn World.
  • 9 биомов с точными ценами открытия + секретные Dominus Gate (100K 💎)
  • 16 обычных яиц + 16 Golden яиц (x9) + Dominus Egg (1B 💰)
  • 57 уникальных питомцев + 3 постоянных Хуга + 3 лимитированных Exclusive Хуга
  • 7 рангов (Noob -> Impossible), 6 апгрейдов, 4 буста
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

# -------------------- РЕДКОСТИ И ВАРИАНТЫ --------------------

RARITIES: Dict[str, Dict[str, Any]] = {
    "basic":     {"name": "Basic",     "ico": "⚪️", "w": 1},
    "rare":      {"name": "Rare",      "ico": "🔵", "w": 2},
    "epic":      {"name": "Epic",      "ico": "🟣", "w": 3},
    "legendary": {"name": "Legendary", "ico": "🟡", "w": 4},
    "mythical":  {"name": "Mythical",  "ico": "🔴", "w": 5},
    "exclusive": {"name": "Exclusive", "ico": "🩷", "w": 6},
    "huge":      {"name": "Huge",      "ico": "👑", "w": 7},
}

TIERS: Dict[str, Dict[str, Any]] = {
    "normal":  {"name": "Обычный",  "ico": "",   "mult": 1.0},
    "golden":  {"name": "Golden",   "ico": "🌟", "mult": 3.0},
    "rainbow": {"name": "Rainbow",  "ico": "🌈", "mult": 7.0},
}

# Шансы в Golden и Rainbow машинах по числу отданных копий (1..6)
MACHINE_ODDS: Dict[int, int] = {
    1: 13,
    2: 29,
    3: 47,
    4: 63,
    5: 88,
    6: 100,
}

# -------------------- 9 БИОМОВ SPAWN WORLD (ПО СКРИНШОТАМ WIKI) --------------------
# (id, name, ico, unlock_coins, facility_hint, breakables[(name, hp, coins, gems)])

BIOMES: List[Dict[str, Any]] = [
    {
        "id": "town", "name": "Town", "ico": "🏡", "cost": 0,
        "facility": "Старт фарма + Shop (Golden / Ranks)",
        "targets": [
            {"name": "🪙 Кучка монет", "hp": 30,     "coins": 45,       "gems": 2},
            {"name": "📦 Ящик Города", "hp": 120,    "coins": 190,      "gems": 6},
            {"name": "🔐 Сейф Города", "hp": 450,    "coins": 750,      "gems": 20},
        ],
    },
    {
        "id": "forest", "name": "Forest", "ico": "🌲", "cost": 10_000,
        "facility": "⬆️ Upgrades (Улучшения игрока)",
        "targets": [
            {"name": "🪙 Лесные монеты", "hp": 260,   "coins": 420,     "gems": 12},
            {"name": "📦 Лесной ящик",   "hp": 1_100, "coins": 1_850,   "gems": 35},
            {"name": "🔐 Лесной сейф",   "hp": 4_200, "coins": 7_400,   "gems": 95},
        ],
    },
    {
        "id": "beach", "name": "Beach", "ico": "🏖", "cost": 75_000,
        "facility": "🧬 Fusing Machine (Слияние петов)",
        "targets": [
            {"name": "🪙 Ракушки монет", "hp": 1_600,  "coins": 2_800,   "gems": 45},
            {"name": "📦 Пляжный ящик",  "hp": 6_800,  "coins": 12_500,  "gems": 120},
            {"name": "🔐 Пляжный сейф",  "hp": 25_000, "coins": 48_000,  "gems": 320},
        ],
    },
    {
        "id": "mine", "name": "Mine", "ico": "⛏", "cost": 400_000,
        "facility": "🌈 Rainbow Machine + 💎 Дроп Huge Crystal Dog",
        "targets": [
            {"name": "🪙 Самородки",     "hp": 8_500,   "coins": 16_000,  "gems": 160},
            {"name": "📦 Вагонетка",     "hp": 36_000,  "coins": 72_000,  "gems": 420},
            {"name": "🔐 Кристал. сейф", "hp": 140_000, "coins": 290_000, "gems": 1_200},
        ],
    },
    {
        "id": "winter", "name": "Winter", "ico": "❄️", "cost": 1_250_000,
        "facility": "Зимние сундуки и сейфы",
        "targets": [
            {"name": "🪙 Снежные монеты", "hp": 45_000,  "coins": 95_000,    "gems": 420},
            {"name": "📦 Зимний ящик",    "hp": 190_000, "coins": 410_000,   "gems": 1_100},
            {"name": "🔐 Зимний сейф",    "hp": 720_000, "coins": 1_650_000, "gems": 3_000},
        ],
    },
    {
        "id": "glacier", "name": "Glacier", "ico": "🧊", "cost": 5_500_000,
        "facility": "Ледяные сундуки (портал в Tech World в v3.0)",
        "targets": [
            {"name": "🪙 Льдинки монет", "hp": 220_000,   "coins": 480_000,   "gems": 950},
            {"name": "📦 Ледяной ящик",  "hp": 920_000,   "coins": 2_100_000, "gems": 2_600},
            {"name": "🔐 Ледяной сейф",  "hp": 3_400_000, "coins": 8_200_000, "gems": 6_800},
        ],
    },
    {
        "id": "desert", "name": "Desert", "ico": "🏜", "cost": 16_500_000,
        "facility": "Пирамиды и золотые сейфы",
        "targets": [
            {"name": "🪙 Песчаные монеты", "hp": 900_000,    "coins": 2_100_000,  "gems": 2_200},
            {"name": "📦 Ящик Фараона",    "hp": 3_800_000,  "coins": 9_400_000,  "gems": 5_800},
            {"name": "🔐 Сейф Пирамиды",   "hp": 14_000_000, "coins": 36_000_000, "gems": 15_000},
        ],
    },
    {
        "id": "volcano", "name": "Volcano", "ico": "🌋", "cost": 50_000_000,
        "facility": "🔥 Magma Chest (Босс-сундук Вулкана!)",
        "targets": [
            {"name": "🪙 Лавовые монеты", "hp": 3_500_000,  "coins": 8_500_000,   "gems": 5_500},
            {"name": "📦 Обсидиан. ящик", "hp": 15_000_000, "coins": 39_000_000,  "gems": 14_000},
            {"name": "🔐 Сейф Вулкана",   "hp": 55_000_000, "coins": 155_000_000, "gems": 35_000},
        ],
    },
    {
        "id": "cave", "name": "Cave", "ico": "🕳", "cost": 250_000_000,
        "facility": "Финал Spawn World + путь к 👑 Dominus Egg (1B 💰)",
        "targets": [
            {"name": "🪙 Пещерные монеты", "hp": 12_000_000,  "coins": 34_000_000,  "gems": 12_000},
            {"name": "📦 Древний ящик",    "hp": 52_000_000,  "coins": 155_000_000, "gems": 32_000},
            {"name": "🔐 Древний сейф",    "hp": 190_000_000, "coins": 620_000_000, "gems": 85_000},
        ],
    },
]

BIOME_MAP: Dict[str, Dict[str, Any]] = {b["id"]: b for b in BIOMES}
BIOME_ORDER: List[str] = [b["id"] for b in BIOMES]
DOMINUS_GATE_COST_GEMS = 100_000


# -------------------- ПИТОМЦЫ SPAWN WORLD + ЭКСКЛЮЗИВЫ + ХУГИ --------------------
# id -> {name, rar, ico, power, huge_mult (для Huge/Exclusive Best Friend)}

PETS: Dict[str, Dict[str, Any]] = {
    # Town (Cracked / Spotted)
    "cat":             {"name": "Cat",             "rar": "basic",     "ico": "🐱", "power": 10},
    "dog":             {"name": "Dog",             "rar": "basic",     "ico": "🐶", "power": 12},
    "bunny":           {"name": "Bunny",           "rar": "basic",     "ico": "🐰", "power": 18},
    "chick":           {"name": "Chick",           "rar": "rare",      "ico": "🐥", "power": 26},
    "dalmatian":       {"name": "Dalmatian",       "rar": "rare",      "ico": "🐕", "power": 42},
    "corgi":           {"name": "Corgi",           "rar": "epic",      "ico": "🦊", "power": 65},
    # Forest (Wood / Grass)
    "squirrel":        {"name": "Squirrel",        "rar": "basic",     "ico": "🐿", "power": 95},
    "piggy":           {"name": "Piggy",           "rar": "basic",     "ico": "🐷", "power": 120},
    "deer":            {"name": "Deer",            "rar": "rare",      "ico": "🦌", "power": 185},
    "fox":             {"name": "Forest Fox",      "rar": "epic",      "ico": "🦊", "power": 280},
    "raccoon":         {"name": "Raccoon",         "rar": "rare",      "ico": "🦝", "power": 340},
    "owl":             {"name": "Forest Owl",      "rar": "epic",      "ico": "🦉", "power": 520},
    "bear":            {"name": "Grizzly Bear",    "rar": "legendary", "ico": "🐻", "power": 950},
    # Beach (Beachball / Coconut)
    "crab":            {"name": "Crab",            "rar": "basic",     "ico": "🦀", "power": 1_200},
    "turtle":          {"name": "Sea Turtle",      "rar": "rare",      "ico": "🐢", "power": 1_850},
    "ducky":           {"name": "Rubber Ducky",    "rar": "epic",      "ico": "🦆", "power": 2_900},
    "shark":           {"name": "Baby Shark",      "rar": "rare",      "ico": "🦈", "power": 4_100},
    "monkey":          {"name": "Beach Monkey",    "rar": "epic",      "ico": "🐒", "power": 6_500},
    "parrot":          {"name": "Tropical Parrot", "rar": "legendary", "ico": "🦜", "power": 12_500},
    # Mine (Rock / Geode)
    "bat":             {"name": "Cave Bat",        "rar": "basic",     "ico": "🦇", "power": 15_500},
    "mole":            {"name": "Miner Mole",      "rar": "rare",      "ico": "🐹", "power": 23_000},
    "golem":           {"name": "Rock Golem",      "rar": "epic",      "ico": "🪨", "power": 38_000},
    "geode_cat":       {"name": "Geode Cat",       "rar": "rare",      "ico": "💎", "power": 52_000},
    "crystal_fox":     {"name": "Crystal Fox",     "rar": "epic",      "ico": "🔷", "power": 82_000},
    "amethyst_dragon": {"name": "Amethyst Dragon", "rar": "legendary", "ico": "🐉", "power": 160_000},
    # Winter (Snow / Ice)
    "penguin":         {"name": "Penguin",         "rar": "basic",     "ico": "🐧", "power": 210_000},
    "snow_cat":        {"name": "Snow Cat",        "rar": "rare",      "ico": "🐱", "power": 320_000},
    "polar_bear":      {"name": "Polar Bear",      "rar": "epic",      "ico": "🐻‍❄️", "power": 540_000},
    "arctic_fox":      {"name": "Arctic Fox",      "rar": "rare",      "ico": "🦊", "power": 740_000},
    "husky":           {"name": "Frost Husky",     "rar": "epic",      "ico": "🐺", "power": 1_200_000},
    "ice_griffin":     {"name": "Ice Griffin",     "rar": "legendary", "ico": "🦅", "power": 2_350_000},
    # Glacier (Icicle / Yeti)
    "walrus":          {"name": "Walrus",          "rar": "basic",     "ico": "🦭", "power": 3_100_000},
    "icicle_dog":      {"name": "Icicle Dog",      "rar": "rare",      "ico": "🐶", "power": 4_800_000},
    "frost_wolf":      {"name": "Frost Wolf",      "rar": "epic",      "ico": "🐺", "power": 7_800_000},
    "snow_leopard":    {"name": "Snow Leopard",    "rar": "rare",      "ico": "🐆", "power": 11_000_000},
    "yeti":            {"name": "Yeti",            "rar": "epic",      "ico": "🦍", "power": 18_000_000},
    "glacier_dragon":  {"name": "Glacier Dragon",  "rar": "legendary", "ico": "🐲", "power": 36_000_000},
    # Desert (Cactus / Spiked)
    "camel":           {"name": "Camel",           "rar": "basic",     "ico": "🐪", "power": 48_000_000},
    "scorpion":        {"name": "Scorpion",        "rar": "rare",      "ico": "🦂", "power": 74_000_000},
    "desert_cat":      {"name": "Desert Cat",      "rar": "epic",      "ico": "🐱", "power": 120_000_000},
    "cobra":           {"name": "Royal Cobra",     "rar": "rare",      "ico": "🐍", "power": 170_000_000},
    "anubis":          {"name": "Anubis Jackal",   "rar": "epic",      "ico": "🐺", "power": 280_000_000},
    "sphinx":          {"name": "Golden Sphinx",   "rar": "legendary", "ico": "🦁", "power": 560_000_000},
    # Volcano (Obsidian / Magma)
    "fire_slime":      {"name": "Fire Slime",      "rar": "basic",     "ico": "🔥", "power": 780_000_000},
    "lava_dog":        {"name": "Lava Dog",        "rar": "rare",      "ico": "🐶", "power": 1_200_000_000},
    "obsidian_cat":    {"name": "Obsidian Cat",    "rar": "epic",      "ico": "🐈‍⬛", "power": 2_000_000_000},
    "magma_fox":       {"name": "Magma Fox",       "rar": "rare",      "ico": "🦊", "power": 2_900_000_000},
    "inferno_hound":   {"name": "Inferno Hound",   "rar": "epic",      "ico": "🐺", "power": 4_800_000_000},
    "phoenix":         {"name": "Volcano Phoenix", "rar": "legendary", "ico": "🐦‍🔥", "power": 9_500_000_000},
    "hell_dragon":     {"name": "Hellfire Dragon", "rar": "mythical",  "ico": "🐉", "power": 24_000_000_000},
    # Secret Dominus Egg (1B Coins + Dominus Gate 100K Gems)
    "dom_frigidus":    {"name": "Dominus Frigidus",  "rar": "epic",      "ico": "💠", "power": 14_000_000_000},
    "dom_empyreus":    {"name": "Dominus Empyreus",  "rar": "legendary", "ico": "⚜️", "power": 32_000_000_000},
    "dom_infernus":    {"name": "Dominus Infernus",  "rar": "mythical",  "ico": "🔥", "power": 75_000_000_000},
    "dom_astra":       {"name": "Dominus Astra",     "rar": "mythical",  "ico": "🌌", "power": 140_000_000_000},
    # Exclusive Pets (Companion 85%–95% of best pet, из лимитированного Exclusive Egg)
    "ex_storm_cat":    {"name": "Storm Agony Cat",   "rar": "exclusive", "ico": "⚡", "power": 100, "bf_mult": 0.85},
    "ex_nebula_dog":   {"name": "Nebula Astro Dog",  "rar": "exclusive", "ico": "🌠", "power": 100, "bf_mult": 0.90},
    "ex_galaxy_drag":  {"name": "Galaxy Dominus",    "rar": "exclusive", "ico": "🌌", "power": 100, "bf_mult": 0.95},
    # 3 Постоянных ХУГА (Spawn World, пассивка Best Friend: всегда сильнее лучшего пета!)
    "huge_cat":        {"name": "Huge Cat",          "rar": "huge",      "ico": "🐱", "power": 500, "bf_mult": 1.25, "perm": True},
    "huge_hell_rock":  {"name": "Huge Hell Rock",    "rar": "huge",      "ico": "🌋", "power": 500, "bf_mult": 1.35, "perm": True},
    "huge_crystal_dog":{"name": "Huge Crystal Dog",  "rar": "huge",      "ico": "💎", "power": 500, "bf_mult": 1.30, "perm": True},
    # 3 Лимитированных ХУГА (Exclusive Egg / Тиражный Limited Stock из Админки!)
    "huge_pegasus":    {"name": "Huge Pegasus",      "rar": "huge",      "ico": "🦄", "power": 500, "bf_mult": 1.45, "limited": True},
    "huge_pumpkin_cat":{"name": "Huge Pumpkin Cat",  "rar": "huge",      "ico": "🎃", "power": 500, "bf_mult": 1.50, "limited": True},
    "huge_festive_cat":{"name": "Huge Festive Cat",  "rar": "huge",      "ico": "🎅", "power": 500, "bf_mult": 1.50, "limited": True},
}

LIMITED_HUGE_IDS: Tuple[str, ...] = ("huge_pegasus", "huge_pumpkin_cat", "huge_festive_cat")

# -------------------- 16 ОБЫЧНЫХ ЯИЦ (+16 GOLDEN x9) + DOMINUS EGG --------------------

EGGS: List[Dict[str, Any]] = [
    {"id": "cracked",   "name": "Cracked Egg",   "ico": "🥚", "biome": "town",    "cost": 300,           "drops": [("cat", 50.0), ("dog", 35.0), ("bunny", 14.99), ("huge_cat", 0.01)]},
    {"id": "spotted",   "name": "Spotted Egg",   "ico": "🐣", "biome": "town",    "cost": 1_000,         "drops": [("bunny", 45.0), ("chick", 32.0), ("dalmatian", 18.0), ("corgi", 4.99), ("huge_cat", 0.01)]},
    {"id": "wood",      "name": "Wood Egg",      "ico": "🪵", "biome": "forest",  "cost": 5_000,         "drops": [("squirrel", 48.0), ("piggy", 34.0), ("deer", 14.0), ("fox", 4.0)]},
    {"id": "grass",     "name": "Grass Egg",     "ico": "🌿", "biome": "forest",  "cost": 15_000,        "drops": [("deer", 45.0), ("raccoon", 33.0), ("owl", 17.5), ("bear", 4.5)]},
    {"id": "beachball", "name": "Beachball Egg", "ico": "🏖", "biome": "beach",   "cost": 50_000,        "drops": [("crab", 50.0), ("turtle", 34.0), ("ducky", 16.0)]},
    {"id": "coconut",   "name": "Coconut Egg",   "ico": "🥥", "biome": "beach",   "cost": 150_000,       "drops": [("turtle", 44.0), ("shark", 34.0), ("monkey", 17.5), ("parrot", 4.5)]},
    {"id": "rock",      "name": "Rock Egg",      "ico": "🪨", "biome": "mine",    "cost": 350_000,       "drops": [("bat", 50.0), ("mole", 34.0), ("golem", 16.0)]},
    {"id": "geode",     "name": "Geode Egg",     "ico": "💎", "biome": "mine",    "cost": 900_000,       "drops": [("golem", 43.0), ("geode_cat", 35.0), ("crystal_fox", 17.5), ("amethyst_dragon", 4.5)]},
    {"id": "snow",      "name": "Snow Egg",      "ico": "⛄", "biome": "winter",  "cost": 2_200_000,     "drops": [("penguin", 50.0), ("snow_cat", 34.0), ("polar_bear", 16.0)]},
    {"id": "ice",       "name": "Ice Egg",       "ico": "❄️", "biome": "winter",  "cost": 5_000_000,     "drops": [("polar_bear", 44.0), ("arctic_fox", 34.0), ("husky", 17.5), ("ice_griffin", 4.5)]},
    {"id": "icicle",    "name": "Icicle Egg",    "ico": "🧊", "biome": "glacier", "cost": 11_000_000,    "drops": [("walrus", 50.0), ("icicle_dog", 34.0), ("frost_wolf", 16.0)]},
    {"id": "yeti",      "name": "Yeti Egg",      "ico": "🏔", "biome": "glacier", "cost": 24_000_000,    "drops": [("frost_wolf", 44.0), ("snow_leopard", 34.0), ("yeti", 17.5), ("glacier_dragon", 4.5)]},
    {"id": "cactus",    "name": "Cactus Egg",    "ico": "🌵", "biome": "desert",  "cost": 45_000_000,    "drops": [("camel", 50.0), ("scorpion", 34.0), ("desert_cat", 16.0)]},
    {"id": "spiked",    "name": "Spiked Egg",    "ico": "🏜", "biome": "desert",  "cost": 95_000_000,    "drops": [("desert_cat", 44.0), ("cobra", 34.0), ("anubis", 17.5), ("sphinx", 4.5)]},
    {"id": "obsidian",  "name": "Obsidian Egg",  "ico": "🖤", "biome": "volcano", "cost": 180_000_000,   "drops": [("fire_slime", 49.98), ("lava_dog", 34.0), ("obsidian_cat", 16.0), ("huge_hell_rock", 0.02)]},
    {"id": "magma",     "name": "Magma Egg",     "ico": "🌋", "biome": "volcano", "cost": 380_000_000,   "drops": [("magma_fox", 46.0), ("inferno_hound", 36.0), ("phoenix", 16.48), ("hell_dragon", 1.5), ("huge_hell_rock", 0.02)]},
    {"id": "dominus",   "name": "Dominus Egg",   "ico": "👑", "biome": "dominus", "cost": 1_000_000_000, "drops": [("dom_frigidus", 56.0), ("dom_empyreus", 34.0), ("dom_infernus", 8.95), ("dom_astra", 1.0), ("huge_hell_rock", 0.05)]},
]

EGG_MAP: Dict[str, Dict[str, Any]] = {e["id"]: e for e in EGGS}

# -------------------- РАНГИ И НАГРАДЫ (6-ЧАСОВОЙ СУНДУК) --------------------
# (key, title, ico, need_score, rew_coins, rew_gems, rew_boosts)

RANKS: List[Dict[str, Any]] = [
    {"k": "noob",       "name": "Noob",       "ico": "🟤", "need": 0,             "coins": 500,         "gems": 150,    "boosts": 1},
    {"k": "starter",    "name": "Starter",    "ico": "⚪️", "need": 25_000,        "coins": 6_000,       "gems": 500,    "boosts": 1},
    {"k": "pro",        "name": "Pro",        "ico": "🟢", "need": 500_000,       "coins": 85_000,      "gems": 2_000,  "boosts": 2},
    {"k": "master",     "name": "Master",     "ico": "🔵", "need": 15_000_000,    "coins": 1_500_000,   "gems": 8_000,  "boosts": 2},
    {"k": "godlike",    "name": "Godlike",    "ico": "🟣", "need": 250_000_000,   "coins": 25_000_000,  "gems": 25_000, "boosts": 3},
    {"k": "hacker",     "name": "Hacker",     "ico": "🔴", "need": 3_000_000_000, "coins": 220_000_000, "gems": 70_000, "boosts": 3},
    {"k": "impossible", "name": "Impossible", "ico": "👑", "need": 40_000_000_000,"coins": 1_500_000_000,"gems":180_000,"boosts": 4},
]

# -------------------- УЛУЧШЕНИЯ ИГРОКА (UPGRADES В FOREST) --------------------

UPGRADES_META: Dict[str, Dict[str, Any]] = {
    "equip_slots": {"name": "🐾 Слоты команды",  "max": 4, "costs": [1_500, 8_000, 35_000, 120_000],     "desc": "+1 питомец в команде (4 → 8)"},
    "inv_space":   {"name": "🎒 Инвентарь",      "max": 4, "costs": [800, 4_000, 18_000, 65_000],        "desc": "+50 мест в инвентаре (50 → 250)"},
    "pet_dmg":     {"name": "⚔️ Урон петов",     "max": 5, "costs": [1_000, 5_000, 20_000, 60_000, 180_000], "desc": "+15% урона за уровень"},
    "egg_luck":    {"name": "🍀 Удача яиц",      "max": 5, "costs": [1_200, 6_000, 25_000, 75_000, 220_000], "desc": "+15% удачи на редких петов"},
    "more_gems":   {"name": "💎 Больше гемов",   "max": 5, "costs": [1_000, 5_000, 20_000, 65_000, 190_000], "desc": "+20% 💎 за ломку целей"},
    "multi_hatch": {"name": "🥚 Мульти-яйца",    "max": 2, "costs": [5_000, 45_000],                     "desc": "Открывает x3 и x8 яиц за раз!"},
}

# -------------------- БУСТЫ (BOOSTS) --------------------

BOOSTS_META: Dict[str, Dict[str, Any]] = {
    "triple_coins":  {"name": "Triple Coins",  "ico": "💰", "dur_sec": 20 * 60, "desc": "x3 💰 Монет в боях/фарме (20м)"},
    "triple_damage": {"name": "Triple Damage", "ico": "⚔️", "dur_sec": 20 * 60, "desc": "x3 ⚔️ Урон команды (20м)"},
    "super_lucky":   {"name": "Super Lucky",   "ico": "🍀", "dur_sec": 20 * 60, "desc": "x2 🍀 Удача в яйцах (20м)"},
    "ultra_lucky":   {"name": "Ultra Lucky",   "ico": "🌟", "dur_sec": 15 * 60, "desc": "x4 🍀 Удача на Mythic/Huge (15м)"},
}

# -------------------- ВЕХИ PET COLLECTION (ИНДЕКСА) --------------------

COLLECTION_MILESTONES: List[Tuple[int, str, str]] = [
    (15, "slot", "+1 слот команды"),
    (35, "inv",  "+50 мест инвентаря"),
    (60, "luck", "+20% удачи в яйцах"),
]


def fmt_num(n: float) -> str:
    """Компактное форматирование больших чисел в стиле PSX (12.4K, 3.5M, 1.2B)."""
    val = float(n or 0)
    sign = "-" if val < 0 else ""
    a = abs(val)
    if a >= 1_000_000_000_000:
        return f"{sign}{a / 1_000_000_000_000:.2f}T"
    if a >= 1_000_000_000:
        return f"{sign}{a / 1_000_000_000:.2f}B"
    if a >= 1_000_000:
        return f"{sign}{a / 1_000_000:.2f}M"
    if a >= 10_000:
        return f"{sign}{a / 1_000:.1f}K"
    return f"{sign}{int(round(a)):,}".replace(",", " ")


def fmt_left(sec: int) -> str:
    s = max(0, int(sec))
    h, r = divmod(s, 3600)
    m, sc = divmod(r, 60)
    if h > 0:
        return f"{h}ч {m}м"
    if m > 0:
        return f"{m}м {sc}с"
    return f"{sc}с"


def get_rank_for_score(score: int) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
    cur = RANKS[0]
    nxt: Optional[Dict[str, Any]] = None
    for idx, r in enumerate(RANKS):
        if score >= r["need"]:
            cur = r
            nxt = RANKS[idx + 1] if idx + 1 < len(RANKS) else None
    return cur, nxt
