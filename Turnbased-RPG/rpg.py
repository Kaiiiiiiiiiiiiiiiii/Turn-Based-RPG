"""
Pixel Character — a simple moving pixel-art sprite in a window.
==================================================================
A small hooded pixel character (Void Reaper palette) you move around
with the arrow keys. Walks with a leg-wobble animation, faces the
direction it's moving, and idles when still.

Run it:
    python3 pixel_character.py

Requirements:
    pip install Pillow
    (tkinter is standard library; on Linux if missing: sudo apt install python3-tk)
"""

import tkinter as tk
from PIL import Image, ImageDraw, ImageTk

# ---- palette (matches the Void Reaper theme) --------------------------
BLACK = (28, 19, 48, 255)
GOLD = (212, 175, 55, 255)
PURPLE = (139, 47, 201, 255)
FACE = (205, 191, 230, 255)
EYE = (20, 10, 30, 255)
BG = "#0c0616"

SCALE = 8          # how big each "pixel" is drawn on screen
STEP = 6            # movement speed in real pixels per key tick
FRAME_MS = 130       # walk-animation frame speed


def build_frame(leg_offset: int) -> Image.Image:
    """Draw one 16x24 pixel-grid frame of the character."""
    img = Image.new("RGBA", (16, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([5, 0, 10, 2], fill=BLACK)          # hood top
    d.rectangle([3, 3, 12, 5], fill=BLACK)          # hood brim
    d.line([3, 5, 12, 5], fill=GOLD)                # gold trim
    d.rectangle([6, 4, 9, 5], fill=FACE)            # face
    d.point((7, 4), fill=EYE)
    d.point((8, 4), fill=EYE)
    d.rectangle([4, 6, 11, 15], fill=BLACK)         # cloak body
    d.rectangle([7, 6, 8, 15], fill=PURPLE)         # center accent stripe
    d.rectangle([4, 13, 11, 14], fill=GOLD)         # belt
    d.rectangle([2, 7, 3, 12], fill=BLACK)          # left arm
    d.rectangle([12, 7, 13, 12], fill=BLACK)        # right arm
    left_x, right_x = 5 + leg_offset, 9 - leg_offset
    d.rectangle([left_x, 16, left_x + 2, 23], fill=BLACK)
    d.rectangle([right_x, 16, right_x + 2, 23], fill=BLACK)
    return img.resize((16 * SCALE, 24 * SCALE), Image.NEAREST)


class PixelCharacterApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Void Reaper — Pixel Character")
        self.configure(bg=BG)
        self.resizable(False, False)

        self.canvas = tk.Canvas(self, width=480, height=320, bg=BG, highlightthickness=0)
        self.canvas.pack()
        self.canvas.create_rectangle(0, 260, 480, 320, fill="#1a0e2e", outline="")
        self.canvas.create_line(0, 260, 480, 260, fill="#3a2a55")
        self.canvas.create_text(240, 300, text="Move with the Arrow Keys",
                                 fill="#d4af37", font=("Georgia", 10, "bold"))

        # pre-render walk-cycle frames (right-facing) and mirror for left-facing
        right_frames_pil = [build_frame(o) for o in (0, -2, 0, 2)]
        left_frames_pil = [f.transpose(Image.FLIP_LEFT_RIGHT) for f in right_frames_pil]
        self.frames = {
            "right": [ImageTk.PhotoImage(f) for f in right_frames_pil],
            "left": [ImageTk.PhotoImage(f) for f in left_frames_pil],
        }

        self.x, self.y = 240, 160
        self.facing = "right"
        self.frame_index = 0
        self.moving = False
        self.dx, self.dy = 0, 0

        self.sprite = self.canvas.create_image(self.x, self.y, image=self.frames["right"][0])

        self.bind("<KeyPress-Left>", lambda e: self.set_move(-STEP, 0, "left"))
        self.bind("<KeyPress-Right>", lambda e: self.set_move(STEP, 0, "right"))
        self.bind("<KeyPress-Up>", lambda e: self.set_move(0, -STEP, self.facing))
        self.bind("<KeyPress-Down>", lambda e: self.set_move(0, STEP, self.facing))
        self.bind("<KeyRelease>", self.stop_move)

        self.update_loop()

    def set_move(self, dx, dy, facing):
        self.dx, self.dy = dx, dy
        self.facing = facing
        self.moving = True

    def stop_move(self, event):
        self.dx, self.dy = 0, 0
        self.moving = False

    def update_loop(self):
        # move + clamp to the walkable area
        self.x = max(20, min(460, self.x + self.dx))
        self.y = max(60, min(240, self.y + self.dy))

        # cycle walk frames while moving, hold frame 0 (idle) when still
        if self.moving:
            self.frame_index = (self.frame_index + 1) % len(self.frames[self.facing])
        else:
            self.frame_index = 0

        img = self.frames[self.facing][self.frame_index]
        self.canvas.itemconfig(self.sprite, image=img)
        self.canvas.coords(self.sprite, self.x, self.y)

        self.after(FRAME_MS, self.update_loop)


if __name__ == "__main__":
    app = PixelCharacterApp()
    app.mainloop()