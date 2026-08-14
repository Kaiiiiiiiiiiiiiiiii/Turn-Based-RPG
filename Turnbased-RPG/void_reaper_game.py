"""
Void Reaper — RPG Game (windowed edition, with pixel-art sprites)
====================================================================
A small turn-based RPG with a party system, equippable gear, animated
pixel-art sprites, and a Tkinter GUI, themed after a hooded void-sorcerer
wielding twin crescent blades and a glowing amethyst core.

Run it:
    python3 void_reaper_game.py

Requirements:
    pip install Pillow
    (tkinter is standard library; on Linux if missing: sudo apt install python3-tk)
"""

import math
import os
import random
import tkinter as tk
from tkinter import ttk
from dataclasses import dataclass, field
from PIL import Image, ImageDraw, ImageTk

# Folder holding portrait art, next to this script.
ASSET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

# Map a character's name (lowercase) to a portrait image file in ASSET_DIR.
# Drop in your own PNG/JPG and add an entry here to give any character
# or enemy a real portrait on their stat card.
PORTRAIT_FILES = {
    "serik": "serik_portrait.png",
    # "vex": "vex_portrait.png",
}


def load_portrait(name, size=None):
    """Load a portrait image for a character's stat card, if art exists."""
    filename = PORTRAIT_FILES.get(name.lower())
    if not filename:
        return None
    path = os.path.join(ASSET_DIR, filename)
    if not os.path.exists(path):
        return None
    img = Image.open(path).convert("RGBA")
    if size:
        img = img.resize(size, Image.LANCZOS)
    return ImageTk.PhotoImage(img)


# ----------------------------------------------------------------------
# Core data model
# ----------------------------------------------------------------------

@dataclass
class Item:
    name: str
    slot: str            # "weapon" | "cloak" | "accessory"
    description: str
    bonus_attack: int = 0
    bonus_defense: int = 0
    bonus_speed: int = 0
    bonus_max_hp: int = 0
    bonus_max_mp: int = 0
    bonus_crit: float = 0.0


@dataclass
class Ability:
    name: str
    mp_cost: int
    power: int
    description: str
    crit_bonus: float = 0.0

    def use(self, caster: "Character", target: "Character", log) -> bool:
        if caster.mp < self.mp_cost:
            log(f"{caster.name} doesn't have enough MP to cast {self.name}!")
            return False
        caster.mp -= self.mp_cost
        is_crit = random.random() < (caster.crit_chance + self.crit_bonus)
        raw = self.power + caster.attack
        dmg = max(1, raw * (2 if is_crit else 1) - target.defense)
        target.hp = max(0, target.hp - dmg)
        tag = " CRITICAL!" if is_crit else ""
        log(f"{caster.name} casts {self.name} -> {target.name} takes {dmg} dmg.{tag}")
        return True


@dataclass
class Character:
    name: str
    title: str
    base_max_hp: int
    base_max_mp: int
    base_attack: int
    base_defense: int
    base_speed: int
    base_crit: float = 0.10
    level: int = 1
    xp: int = 0
    xp_to_next: int = 100
    abilities: list = field(default_factory=list)
    equipment: dict = field(default_factory=lambda: {"weapon": None, "cloak": None, "accessory": None})
    hp: int = field(init=False)
    mp: int = field(init=False)

    def __post_init__(self):
        self.hp = self.max_hp
        self.mp = self.max_mp
        self.sprite = None  # attached later by the GUI

    def _gear_bonus(self, attr):
        total = 0
        for item in self.equipment.values():
            if item:
                total += getattr(item, attr)
        return total

    @property
    def max_hp(self):
        return self.base_max_hp + self._gear_bonus("bonus_max_hp")

    @property
    def max_mp(self):
        return self.base_max_mp + self._gear_bonus("bonus_max_mp")

    @property
    def attack(self):
        return self.base_attack + self._gear_bonus("bonus_attack")

    @property
    def defense(self):
        return self.base_defense + self._gear_bonus("bonus_defense")

    @property
    def speed(self):
        return self.base_speed + self._gear_bonus("bonus_speed")

    @property
    def crit_chance(self):
        return min(0.9, self.base_crit + self._gear_bonus("bonus_crit"))

    @property
    def is_alive(self):
        return self.hp > 0

    def equip(self, item: Item):
        self.equipment[item.slot] = item
        self.hp = min(self.hp, self.max_hp)
        self.mp = min(self.mp, self.max_mp)

    def basic_attack(self, target: "Character", log):
        is_crit = random.random() < self.crit_chance
        dmg = max(1, self.attack * (2 if is_crit else 1) - target.defense)
        target.hp = max(0, target.hp - dmg)
        tag = " CRITICAL!" if is_crit else ""
        log(f"{self.name} strikes -> {target.name} takes {dmg} dmg.{tag}")

    def gain_xp(self, amount, log):
        self.xp += amount
        while self.xp >= self.xp_to_next:
            self.xp -= self.xp_to_next
            self.level_up(log)

    def level_up(self, log):
        self.level += 1
        self.base_max_hp += 16
        self.base_max_mp += 9
        self.base_attack += 3
        self.base_defense += 2
        self.base_speed += 1
        self.base_crit = min(0.75, self.base_crit + 0.02)
        self.xp_to_next = int(self.xp_to_next * 1.3)
        self.hp, self.mp = self.max_hp, self.max_mp
        log(f"*** {self.name} reached Level {self.level}! ***")


class Party:
    def __init__(self, members):
        self.members = members

    @property
    def alive(self):
        return [m for m in self.members if m.is_alive]

    @property
    def is_wiped(self):
        return len(self.alive) == 0


# ----------------------------------------------------------------------
# Content: characters, gear, enemies
# ----------------------------------------------------------------------

WEAPONS = [
    Item("Twin Void Crescents", "weapon", "Curved violet blades that trail shadow.", bonus_attack=8, bonus_crit=0.05),
    Item("Ash Cantor Rod", "weapon", "A charred rod humming with old magic.", bonus_attack=5, bonus_max_mp=15),
    Item("Rusted Cleaver", "weapon", "Crude but heavy.", bonus_attack=10, bonus_speed=-2),
]

CLOAKS = [
    Item("Nightfall Cloak", "cloak", "The hooded cloak from the reference art -- light as smoke.", bonus_defense=8, bonus_speed=4),
    Item("Bone Ward Plate", "cloak", "Heavy plating scavenged from a fallen guardian.", bonus_defense=15, bonus_speed=-3),
    Item("Traveler's Wrap", "cloak", "Plain but reliable.", bonus_defense=4, bonus_max_hp=10),
]

ACCESSORIES = [
    Item("Amethyst Core", "accessory", "The glowing purple crystal set into the chest.", bonus_max_mp=20, bonus_crit=0.05),
    Item("Grave Sigil", "accessory", "A cracked medallion humming with old death-magic.", bonus_max_hp=20),
    Item("Quickstep Charm", "accessory", "A faint charm that lightens the wearer's step.", bonus_speed=5),
]


def make_serik():
    c = Character("Serik", "the Void Reaper", 110, 80, 14, 7, 13, base_crit=0.15)
    c.abilities = [
        Ability("Crescent Void Slash", 15, 18, "Twin crescent blades sweep from the cloak.", crit_bonus=0.10),
        Ability("Cloak of Nightfall", 10, 8, "The hood billows into living shadow."),
        Ability("Amethyst Core Pulse", 25, 30, "The chest crystal detonates with void energy.", crit_bonus=0.05),
        Ability("Shadow Step", 8, 10, "Serik vanishes and reappears behind the target."),
    ]
    c.equip(WEAPONS[0])
    c.equip(CLOAKS[0])
    c.equip(ACCESSORIES[0])
    return c


def make_vex():
    c = Character("Vex", "the Hollow Blade", 90, 50, 12, 6, 16, base_crit=0.18)
    c.abilities = [
        Ability("Backstep Strike", 8, 14, "A quick lunge from an unseen angle."),
        Ability("Fading Mark", 12, 10, "Marks the target, guaranteeing the next hit lands true.", crit_bonus=0.20),
    ]
    c.equip(WEAPONS[2])
    c.equip(CLOAKS[2])
    return c


ENEMY_POOL = [
    ("Bone Warden", "Guardian of the Broken Crest", 130, 30, 13, 9, 8, 0.08,
     [Ability("Bone Slam", 10, 16, "A crushing blow."), Ability("Grave Roar", 15, 12, "A resolve-shaking bellow.")]),
    ("Ash Wraith", "Wandering Cinder", 90, 40, 15, 5, 14, 0.15,
     [Ability("Cinder Burst", 12, 18, "A burst of smoldering ash.")]),
]


def make_enemy():
    name, title, hp, mp, atk, dfn, spd, crit, abilities = random.choice(ENEMY_POOL)
    e = Character(name, title, hp, mp, atk, dfn, spd, base_crit=crit)
    e.abilities = abilities
    return e


# ----------------------------------------------------------------------
# Visual theme
# ----------------------------------------------------------------------

PURPLE_BG = "#150a24"
PANEL_BG = "#221238"
GOLD = "#d4af37"
TEXT = "#e6dcff"
HP_COLOR = "#8b2fc9"
MP_COLOR = "#3fa7d6"

# Pixel-sprite palettes: cloak (main body), trim (hood edge + belt),
# stripe (chest accent), face, eye. Add an entry per character/enemy name
# to give them their own colors.
PIXEL_PALETTES = {
    "serik": dict(cloak=(28, 19, 48, 255), trim=(212, 175, 55, 255), stripe=(139, 47, 201, 255),
                  face=(205, 191, 230, 255), eye=(20, 10, 30, 255)),
    "vex": dict(cloak=(36, 26, 51, 255), trim=(63, 167, 214, 255), stripe=(90, 60, 140, 255),
                face=(205, 191, 230, 255), eye=(20, 10, 30, 255)),
    "bone warden": dict(cloak=(75, 58, 42, 255), trim=(216, 201, 160, 255), stripe=(120, 100, 70, 255),
                         face=(220, 210, 190, 255), eye=(40, 30, 20, 255)),
    "ash wraith": dict(cloak=(58, 35, 24, 255), trim=(255, 127, 50, 255), stripe=(120, 60, 30, 255),
                        face=(230, 200, 180, 255), eye=(40, 20, 10, 255)),
}
DEFAULT_PALETTE = PIXEL_PALETTES["serik"]
DEAD_PALETTE = dict(cloak=(40, 40, 40, 255), trim=(90, 90, 90, 255), stripe=(60, 60, 60, 255),
                     face=(90, 90, 90, 255), eye=(20, 20, 20, 255))

SPRITE_SCALE = 5  # size of each pixel-art "pixel" on screen


def build_pixel_frame(leg_offset: int, colors: dict) -> Image.Image:
    """Draw one 16x24 pixel-grid frame of a hooded character."""
    img = Image.new("RGBA", (16, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([5, 0, 10, 2], fill=colors["cloak"])          # hood top
    d.rectangle([3, 3, 12, 5], fill=colors["cloak"])          # hood brim
    d.line([3, 5, 12, 5], fill=colors["trim"])                # gold-style trim
    d.rectangle([6, 4, 9, 5], fill=colors["face"])            # face
    d.point((7, 4), fill=colors["eye"])
    d.point((8, 4), fill=colors["eye"])
    d.rectangle([4, 6, 11, 15], fill=colors["cloak"])         # cloak body
    d.rectangle([7, 6, 8, 15], fill=colors["stripe"])         # center accent stripe
    d.rectangle([4, 13, 11, 14], fill=colors["trim"])         # belt
    d.rectangle([2, 7, 3, 12], fill=colors["cloak"])          # left arm
    d.rectangle([12, 7, 13, 12], fill=colors["cloak"])        # right arm
    left_x, right_x = 5 + leg_offset, 9 - leg_offset
    d.rectangle([left_x, 16, left_x + 2, 23], fill=colors["cloak"])
    d.rectangle([right_x, 16, right_x + 2, 23], fill=colors["cloak"])
    return img.resize((16 * SPRITE_SCALE, 24 * SPRITE_SCALE), Image.NEAREST)


# ----------------------------------------------------------------------
# Animated pixel-art canvas sprite
# ----------------------------------------------------------------------

class Sprite:
    def __init__(self, canvas: tk.Canvas, x, y, name, label=""):
        self.canvas = canvas
        self.base_x = x
        self.base_y = y
        self.label = label
        self.tag = f"spr{id(self)}"
        self.alive = True
        self.sunk = False
        self.facing = "right"
        self.frame_index = 0
        self.phase = random.random() * 6.28
        self._last_bob = 0

        colors = PIXEL_PALETTES.get(name.lower(), DEFAULT_PALETTE)
        right_frames = [build_pixel_frame(o, colors) for o in (0, -2, 0, 2)]
        left_frames = [f.transpose(Image.FLIP_LEFT_RIGHT) for f in right_frames]
        dead_frame = build_pixel_frame(0, DEAD_PALETTE)

        self.frames_right = [ImageTk.PhotoImage(f) for f in right_frames]
        self.frames_left = [ImageTk.PhotoImage(f) for f in left_frames]
        self.dead_frame = ImageTk.PhotoImage(dead_frame)

        w, h = right_frames[0].size
        self.canvas.create_oval(x - w * 0.3, y - 4, x + w * 0.3, y + 6,
                                 fill="#000000", outline="", tags=self.tag)
        self.image_id = self.canvas.create_image(x, y, anchor="s", image=self.frames_right[0], tags=self.tag)
        self.canvas.create_text(x, y - h - 12, text=label, fill=GOLD, font=("Georgia", 9, "bold"), tags=self.tag)

    def _current_frames(self):
        return self.frames_right if self.facing == "right" else self.frames_left

    def idle_pose(self):
        self.frame_index = 0
        self.canvas.itemconfig(self.image_id, image=self._current_frames()[0])

    def step_walk(self, direction):
        self.facing = direction
        self.frame_index = (self.frame_index + 1) % 4
        self.canvas.itemconfig(self.image_id, image=self._current_frames()[self.frame_index])

    def bob(self, t):
        if not self.alive:
            return
        off = round(3 * math.sin(t + self.phase))
        delta = off - self._last_bob
        if delta:
            self.canvas.move(self.tag, 0, delta)
            self._last_bob = off

    def hit_flash(self):
        c = self.canvas
        bbox = c.bbox(self.image_id)
        overlay = c.create_rectangle(bbox, fill="#ffffff", outline="", stipple="gray50", tags=self.tag)
        c.after(120, lambda: c.delete(overlay))

    def shake(self):
        c = self.canvas
        deltas = [6, -10, 8, -6, 2]

        def step(i=0):
            if i < len(deltas):
                c.move(self.tag, deltas[i], 0)
                c.after(25, lambda: step(i + 1))
        step()

    def die(self):
        self.alive = False
        self.canvas.itemconfig(self.image_id, image=self.dead_frame)
        if not self.sunk:
            self.canvas.move(self.tag, 0, 14)
            self.sunk = True

    def revive(self):
        self.alive = True
        self.idle_pose()
        if self.sunk:
            self.canvas.move(self.tag, 0, -14)
            self.sunk = False

    def destroy(self):
        self.canvas.delete(self.tag)


# ----------------------------------------------------------------------
# Numeric stat panel (portrait + HP/MP bars)
# ----------------------------------------------------------------------

class CharacterPanel(tk.Frame):
    def __init__(self, master, character: Character):
        super().__init__(master, bg=PANEL_BG, bd=2, relief="ridge")
        self.character = character

        self.portrait_img = load_portrait(character.name, size=(110, 125))
        if self.portrait_img:
            tk.Label(self, image=self.portrait_img, bg=PANEL_BG, bd=0).pack(padx=8, pady=(8, 0))

        self.name_lbl = tk.Label(self, text="", bg=PANEL_BG, fg=GOLD, font=("Georgia", 11, "bold"))
        self.name_lbl.pack(anchor="w", padx=8, pady=(4, 0))

        self.hp_bar = ttk.Progressbar(self, style="HP.Horizontal.TProgressbar", length=170, maximum=100)
        self.hp_bar.pack(padx=8, pady=(4, 0))
        self.hp_lbl = tk.Label(self, text="", bg=PANEL_BG, fg=TEXT, font=("Consolas", 8))
        self.hp_lbl.pack(padx=8)

        self.mp_bar = ttk.Progressbar(self, style="MP.Horizontal.TProgressbar", length=170, maximum=100)
        self.mp_bar.pack(padx=8, pady=(4, 0))
        self.mp_lbl = tk.Label(self, text="", bg=PANEL_BG, fg=TEXT, font=("Consolas", 8))
        self.mp_lbl.pack(padx=8, pady=(0, 6))

        self.refresh()

    def refresh(self):
        c = self.character
        self.name_lbl.config(text=f"{c.name}  Lv.{c.level}", fg=GOLD if c.is_alive else "#555555")
        hp_pct = 100 * c.hp / c.max_hp if c.max_hp else 0
        mp_pct = 100 * c.mp / c.max_mp if c.max_mp else 0
        self.hp_bar["value"] = hp_pct
        self.mp_bar["value"] = mp_pct
        self.hp_lbl.config(text=f"HP {c.hp}/{c.max_hp}")
        self.mp_lbl.config(text=f"MP {c.mp}/{c.max_mp}")


class InventoryWindow(tk.Toplevel):
    def __init__(self, master, party: Party, on_change):
        super().__init__(master, bg=PURPLE_BG)
        self.title("Inventory - Equip Gear")
        self.configure(padx=12, pady=12)
        self.party = party
        self.on_change = on_change

        self.member_var = tk.StringVar(value=party.members[0].name)
        tk.Label(self, text="Character:", bg=PURPLE_BG, fg=TEXT).grid(row=0, column=0, sticky="w")
        member_menu = ttk.Combobox(self, textvariable=self.member_var,
                                    values=[m.name for m in party.members], state="readonly")
        member_menu.grid(row=0, column=1, sticky="ew", pady=4)
        member_menu.bind("<<ComboboxSelected>>", lambda e: self.refresh_slots())

        self.slot_vars = {}
        slots = [("weapon", WEAPONS), ("cloak", CLOAKS), ("accessory", ACCESSORIES)]
        for i, (slot, items) in enumerate(slots, start=1):
            tk.Label(self, text=slot.capitalize() + ":", bg=PURPLE_BG, fg=TEXT).grid(row=i, column=0, sticky="w")
            var = tk.StringVar()
            menu = ttk.Combobox(self, textvariable=var, values=[it.name for it in items], state="readonly", width=28)
            menu.grid(row=i, column=1, sticky="ew", pady=4)
            self.slot_vars[slot] = var

        tk.Button(self, text="Equip", command=self.do_equip, bg="#3a1f5c", fg=TEXT).grid(row=4, column=0, columnspan=2, pady=(8, 0))
        self.desc_lbl = tk.Label(self, text="", bg=PURPLE_BG, fg=GOLD, wraplength=280, justify="left")
        self.desc_lbl.grid(row=5, column=0, columnspan=2, pady=(8, 0))

        self.refresh_slots()

    def current_member(self):
        name = self.member_var.get()
        return next(m for m in self.party.members if m.name == name)

    def refresh_slots(self):
        m = self.current_member()
        for slot in ("weapon", "cloak", "accessory"):
            equipped = m.equipment[slot]
            self.slot_vars[slot].set(equipped.name if equipped else "")

    def do_equip(self):
        m = self.current_member()
        lines = []
        for slot, items in (("weapon", WEAPONS), ("cloak", CLOAKS), ("accessory", ACCESSORIES)):
            chosen_name = self.slot_vars[slot].get()
            item = next((it for it in items if it.name == chosen_name), None)
            if item:
                m.equip(item)
                lines.append(f"{m.name} equips {item.name}.")
        self.desc_lbl.config(text="\n".join(lines) if lines else "No changes.")
        self.on_change()


# ----------------------------------------------------------------------
# Main game window
# ----------------------------------------------------------------------

class GameWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Void Reaper - RPG")
        self.configure(bg=PURPLE_BG)
        self.geometry("780x840")
        self.resizable(False, False)

        style = ttk.Style(self)
        style.theme_use("default")
        style.configure("HP.Horizontal.TProgressbar", troughcolor=PANEL_BG, background=HP_COLOR, bordercolor=PANEL_BG)
        style.configure("MP.Horizontal.TProgressbar", troughcolor=PANEL_BG, background=MP_COLOR, bordercolor=PANEL_BG)

        self.party = Party([make_serik(), make_vex()])
        self.enemy = make_enemy()
        self.turn_queue = []
        self.battle_over = False
        self.tick = 0

        self._build_layout()
        self._spawn_sprites()
        self._idle_loop()
        self.log(f"A wild {self.enemy.name}, {self.enemy.title}, appears!")
        self.start_round()

    # ---- layout -------------------------------------------------
    def _build_layout(self):
        header_frame = tk.Frame(self, bg=PURPLE_BG)
        header_frame.pack(pady=(10, 4))

        self.banner_img = load_portrait("serik", size=(54, 61))
        if self.banner_img:
            tk.Label(header_frame, image=self.banner_img, bg=PURPLE_BG, bd=0).pack(side="left", padx=(0, 10))

        header = tk.Label(header_frame, text="VOID REAPER", bg=PURPLE_BG, fg=GOLD, font=("Georgia", 18, "bold"))
        header.pack(side="left")

        self.canvas = tk.Canvas(self, width=720, height=250, bg="#0c0616", highlightthickness=0)
        self.canvas.pack(pady=(2, 6))
        self.canvas.create_rectangle(0, 210, 720, 250, fill="#1a0e2e", outline="")
        self.canvas.create_line(20, 210, 700, 210, fill="#3a2a55")

        stats = tk.Frame(self, bg=PURPLE_BG)
        stats.pack(pady=2)
        self.party_panels = []
        for member in self.party.members:
            panel = CharacterPanel(stats, member)
            panel.pack(side="left", padx=10)
            self.party_panels.append(panel)
        self.enemy_panel = CharacterPanel(stats, self.enemy)
        self.enemy_panel.pack(side="left", padx=30)
        self.stats_frame = stats

        log_frame = tk.Frame(self, bg=PURPLE_BG)
        log_frame.pack(pady=8)
        self.log_box = tk.Text(log_frame, width=88, height=11, bg="#0c0616", fg=TEXT,
                                font=("Consolas", 9), bd=0, wrap="word", state="disabled")
        self.log_box.pack(padx=10)

        self.action_frame = tk.Frame(self, bg=PURPLE_BG)
        self.action_frame.pack(pady=6)

        self.turn_lbl = tk.Label(self, text="", bg=PURPLE_BG, fg=GOLD, font=("Georgia", 11, "bold"))
        self.turn_lbl.pack()

        bottom = tk.Frame(self, bg=PURPLE_BG)
        bottom.pack(pady=8)
        tk.Button(bottom, text="Inventory / Equip", command=self.open_inventory,
                  bg="#3a1f5c", fg=TEXT, padx=10).pack(side="left", padx=6)
        tk.Button(bottom, text="New Battle", command=self.new_battle,
                  bg="#3a1f5c", fg=TEXT, padx=10).pack(side="left", padx=6)

    def _spawn_sprites(self):
        positions = [(150, 190), (260, 190)]
        for member, pos in zip(self.party.members, positions):
            member.sprite = Sprite(self.canvas, pos[0], pos[1], member.name, label=member.name)
            member.sprite.facing = "right"
        self.enemy.sprite = Sprite(self.canvas, 570, 190, self.enemy.name, label=self.enemy.name)
        self.enemy.sprite.facing = "left"
        self.enemy.sprite.idle_pose()

    def _idle_loop(self):
        self.tick += 1
        for m in self.party.members:
            if m.sprite:
                m.sprite.bob(self.tick * 0.15)
        if self.enemy.sprite:
            self.enemy.sprite.bob(self.tick * 0.15)
        self.after(80, self._idle_loop)

    def log(self, text):
        self.log_box.config(state="normal")
        self.log_box.insert("end", text + "\n")
        self.log_box.see("end")
        self.log_box.config(state="disabled")

    def refresh_panels(self):
        for panel in self.party_panels:
            panel.refresh()
        self.enemy_panel.refresh()

    # ---- attack animation ------------------------------------------
    def animate_attack(self, attacker: Character, target: Character, effect_fn, after_fn):
        a_sprite, t_sprite = attacker.sprite, target.sprite
        lunge_dx = (t_sprite.base_x - a_sprite.base_x) * 0.55
        direction = "right" if lunge_dx >= 0 else "left"
        steps = 6
        step_dx = lunge_dx / steps

        def forward(i=0):
            if i < steps:
                self.canvas.move(a_sprite.tag, step_dx, 0)
                a_sprite.step_walk(direction)
                self.after(16, lambda: forward(i + 1))
            else:
                effect_fn()
                if target.is_alive:
                    t_sprite.hit_flash()
                    t_sprite.shake()
                else:
                    t_sprite.die()
                self.after(160, backward)

        def backward(i=0):
            if i < steps:
                self.canvas.move(a_sprite.tag, -step_dx, 0)
                a_sprite.step_walk(direction)
                self.after(16, lambda: backward(i + 1))
            else:
                a_sprite.idle_pose()
                after_fn()

        forward()

    # ---- battle flow ----------------------------------------------
    def start_round(self):
        if self.battle_over:
            return
        self.turn_queue = [m for m in self.party.alive]
        self.next_player_turn()

    def next_player_turn(self):
        self.clear_action_buttons()
        if not self.turn_queue:
            self.after(300, self.do_enemy_turn)
            return
        actor = self.turn_queue[0]
        if not actor.is_alive:
            self.turn_queue.pop(0)
            self.next_player_turn()
            return
        self.turn_lbl.config(text=f"{actor.name}'s turn - choose an action")
        self.build_action_buttons(actor)

    def clear_action_buttons(self):
        for w in self.action_frame.winfo_children():
            w.destroy()

    def build_action_buttons(self, actor: Character):
        tk.Button(self.action_frame, text="Attack", width=18, bg="#4a2470", fg=TEXT,
                  command=lambda: self.resolve_player_action(actor, None)).grid(row=0, column=0, padx=4, pady=2)
        for i, ab in enumerate(actor.abilities, start=1):
            label = f"{ab.name} ({ab.mp_cost} MP)"
            state = "normal" if actor.mp >= ab.mp_cost else "disabled"
            tk.Button(self.action_frame, text=label, width=24, bg="#33184f", fg=TEXT, state=state,
                      command=lambda a=ab: self.resolve_player_action(actor, a)).grid(
                row=i // 2, column=i % 2, padx=4, pady=2)

    def resolve_player_action(self, actor: Character, ability):
        if not self.enemy.is_alive:
            return
        self.clear_action_buttons()
        self.turn_lbl.config(text=f"{actor.name} attacks!")

        def effect():
            if ability is None:
                actor.basic_attack(self.enemy, self.log)
            else:
                ability.use(actor, self.enemy, self.log)
            self.refresh_panels()

        def after_anim():
            self.turn_queue.pop(0)
            if not self.enemy.is_alive:
                self.end_battle(victory=True)
            else:
                self.next_player_turn()

        self.animate_attack(actor, self.enemy, effect, after_anim)

    def do_enemy_turn(self):
        if self.battle_over or not self.enemy.is_alive:
            return
        targets = self.party.alive
        if not targets:
            self.end_battle(victory=False)
            return
        target = random.choice(targets)
        castable = [a for a in self.enemy.abilities if a.mp_cost <= self.enemy.mp]
        chosen = random.choice(castable) if (castable and random.random() < 0.6) else None
        self.turn_lbl.config(text=f"{self.enemy.name} attacks!")

        def effect():
            if chosen:
                chosen.use(self.enemy, target, self.log)
            else:
                self.enemy.basic_attack(target, self.log)
            self.refresh_panels()

        def after_anim():
            if self.party.is_wiped:
                self.end_battle(victory=False)
            else:
                self.start_round()

        self.animate_attack(self.enemy, target, effect, after_anim)

    def end_battle(self, victory: bool):
        self.battle_over = True
        self.clear_action_buttons()
        if victory:
            self.turn_lbl.config(text=f"Victory! {self.enemy.name} has fallen.")
            self.log(f"The party defeats {self.enemy.name}!")
            for m in self.party.alive:
                m.gain_xp(70, self.log)
            self.refresh_panels()
        else:
            self.turn_lbl.config(text="The party has fallen...")
            self.log("Your party has been wiped.")
        tk.Button(self.action_frame, text="Continue", bg="#4a2470", fg=TEXT,
                  command=self.new_battle).pack(pady=4)

    def new_battle(self):
        self.enemy.sprite.destroy()
        self.enemy = make_enemy()
        self.enemy.sprite = Sprite(self.canvas, 570, 190, self.enemy.name, label=self.enemy.name)
        self.enemy.sprite.facing = "left"
        self.enemy.sprite.idle_pose()

        for m in self.party.members:
            m.hp = m.max_hp
            m.mp = m.max_mp
            if m.sprite and not m.sprite.alive:
                m.sprite.revive()

        self.enemy_panel.destroy()
        self.enemy_panel = CharacterPanel(self.stats_frame, self.enemy)
        self.enemy_panel.pack(side="left", padx=30)

        self.battle_over = False
        self.log_box.config(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.config(state="disabled")
        self.log(f"A wild {self.enemy.name}, {self.enemy.title}, appears!")
        self.refresh_panels()
        self.start_round()

    def open_inventory(self):
        InventoryWindow(self, self.party, self.refresh_panels)


if __name__ == "__main__":
    app = GameWindow()
    app.mainloop()