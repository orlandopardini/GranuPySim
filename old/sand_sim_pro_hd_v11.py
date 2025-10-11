#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Falling Sand PRO HD v1.1 (Python + Pygame + NumPy)
--------------------------------------------------
Novidades:
- HUD corrigido e com quebra de linha (evita corte) + paleta posicionada com espaçamento seguro.
- Tela grande 1440x810 (480x270 @ 3x).
- Novos materiais: FIRE (fogo) e WOOD (madeira) com combustão simples gerando SMOKE.
- Ferramentas de desenho: Freehand (V), Line (L), Rect (Q), Circle (W).
- Stamps (carimbos): 7, 8, 9 (parede, árvore, “casinha” simples).
- Eyedropper (E), Mirror paint (M), Fullscreen (F11), HUD side (H), etc.

Controles principais:
  1=SAND  2=WATER  3=WALL  4=EMPTY  5=OIL  6=SMOKE  0=FIRE  9=WOOD (também há stamps 7/8/9)
  Ferramenta: V=Freehand  L=Line  Q=Rect  W=Circle
  Mouse Esq pinta | Dir apaga (EMPTY) | Scroll +/- raio
  P pausa | . step | [ ] steps/frame | B alterna pincel circular/quadrado (freehand)
  C limpar | R refaz chao | F12 screenshot | T seed deterministica
  H HUD lado | F11 fullscreen | E conta-gotas | M mirror paint
  ESC sair
"""
import math
import random
import sys
import time
from dataclasses import dataclass
from typing import Tuple, Optional

import pygame
import numpy as np

# ==============================
# Materiais e cores
# ==============================
EMPTY = 0
SAND  = 1
WATER = 2
WALL  = 3
OIL   = 4
SMOKE = 5
FIRE  = 6
WOOD  = 7

COLOR_EMPTY = (0, 0, 0, 255)
COLOR_SAND  = (255, 204, 102, 255)
COLOR_WATER = (102, 204, 255, 255)
COLOR_WALL  = (136, 136, 136, 255)
COLOR_OIL   = (160, 120,  40, 255)
COLOR_SMOKE = (200, 200, 200, 255)
COLOR_FIRE  = (255, 90,   20, 255)
COLOR_WOOD  = (120, 80,   40, 255)

PALETTE = {
    EMPTY: ("EMPTY", COLOR_EMPTY),
    SAND:  ("SAND",  COLOR_SAND),
    WATER: ("WATER", COLOR_WATER),
    WALL:  ("WALL",  COLOR_WALL),
    OIL:   ("OIL",   COLOR_OIL),
    SMOKE: ("SMOKE", COLOR_SMOKE),
    FIRE:  ("FIRE",  COLOR_FIRE),
    WOOD:  ("WOOD",  COLOR_WOOD),
}

def color_rgb(material: int) -> Tuple[int, int, int]:
    return PALETTE.get(material, ("", COLOR_EMPTY))[1][:3]

# ==============================
# Config HD
# ==============================
GRID_W = 480
GRID_H = 270
SCALE  = 3  # janela 1440x810
WINDOW_W = GRID_W * SCALE
WINDOW_H = GRID_H * SCALE

TARGET_FPS = 60
DEFAULT_STEPS_PER_FRAME = 2
MAX_STEPS_PER_FRAME = 8

# ==============================
# Pincel / desenho básico
# ==============================
def draw_disc(grid: np.ndarray, x: int, y: int, r: int, mat: int):
    y0 = max(0, y - r); y1 = min(grid.shape[0]-1, y + r)
    x0 = max(0, x - r); x1 = min(grid.shape[1]-1, x + r)
    rr = r*r
    for yy in range(y0, y1+1):
        dy = yy - y
        maxdx = int((rr - dy*dy) ** 0.5) if rr - dy*dy >= 0 else -1
        if maxdx >= 0:
            xa = max(x - maxdx, 0)
            xb = min(x + maxdx, grid.shape[1]-1)
            grid[yy, xa:xb+1] = mat

def draw_square(grid: np.ndarray, x: int, y: int, r: int, mat: int):
    y0 = max(0, y - r); y1 = min(grid.shape[0]-1, y + r)
    x0 = max(0, x - r); x1 = min(grid.shape[1]-1, x + r)
    grid[y0:y1+1, x0:x1+1] = mat

def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t

def paint_line(grid: np.ndarray, x0: int, y0: int, x1: int, y1: int, r: int, mat: int, shape: str):
    dx = x1 - x0
    dy = y1 - y0
    steps = max(abs(dx), abs(dy), 1)
    for i in range(steps + 1):
        t = i / steps
        xi = int(round(lerp(x0, x1, t)))
        yi = int(round(lerp(y0, y1, t)))
        if shape == "circle":
            draw_disc(grid, xi, yi, r, mat)
        else:
            draw_square(grid, xi, yi, r, mat)

def paint_rect(grid: np.ndarray, x0: int, y0: int, x1: int, y1: int, mat: int, filled: bool=True, thickness: int=1):
    xa, xb = sorted([x0, x1]); ya, yb = sorted([y0, y1])
    xa = max(0, xa); xb = min(grid.shape[1]-1, xb)
    ya = max(0, ya); yb = min(grid.shape[0]-1, yb)
    if filled:
        grid[ya:yb+1, xa:xb+1] = mat
    else:
        grid[ya:ya+thickness, xa:xb+1] = mat
        grid[yb-thickness+1:yb+1, xa:xb+1] = mat
        grid[ya:yb+1, xa:xa+thickness] = mat
        grid[ya:yb+1, xb-thickness+1:xb+1] = mat

def paint_circle(grid: np.ndarray, cx: int, cy: int, r: int, mat: int, filled: bool=True, thickness: int=1):
    y0 = max(0, cy - r); y1 = min(grid.shape[0]-1, cy + r)
    x0 = max(0, cx - r); x1 = min(grid.shape[1]-1, cx + r)
    rr = r*r
    if filled:
        for y in range(y0, y1+1):
            dy = y - cy
            maxdx = int((rr - dy*dy) ** 0.5) if rr - dy*dy >= 0 else -1
            if maxdx >= 0:
                xa = max(cx - maxdx, 0)
                xb = min(cx + maxdx, grid.shape[1]-1)
                grid[y, xa:xb+1] = mat
    else:
        for y in range(y0, y1+1):
            for x in range(x0, x1+1):
                d2 = (x - cx)*(x - cx) + (y - cy)*(y - cy)
                on = abs(d2 - rr) <= max(1, thickness*2)
                if on:
                    grid[y, x] = mat

# ==============================
# Stamps (carimbos)
# ==============================
def paste_stamp(grid: np.ndarray, x: int, y: int, stamp: np.ndarray):
    h, w = stamp.shape
    ys0 = max(0, y - h//2); xs0 = max(0, x - w//2)
    ys1 = min(grid.shape[0], ys0 + h); xs1 = min(grid.shape[1], xs0 + w)
    sy0 = 0; sx0 = 0
    if ys1 - ys0 < h: h = ys1 - ys0
    if xs1 - xs0 < w: w = xs1 - xs0
    sub = stamp[sy0:sy0+h, sx0:sx0+w]
    grid[ys0:ys0+h, xs0:xs0+w] = np.where(sub == -1, grid[ys0:ys0+h, xs0:xs0+w], sub)

STAMP_WALL_BAR = np.full((5, 21), WALL, dtype=np.int32)
# árvore simples: tronco WOOD + copa WOOD mais clara (mesmo WOOD para sim)
tree = np.full((15, 11), -1, dtype=np.int32)
tree[8:15, 5:6] = WOOD
tree[0:8, 2:9] = WOOD
STAMP_TREE = tree
# casinha: paredes WALL, telhado WOOD
house = np.full((14, 18), -1, dtype=np.int32)
house[6:14, 2:16] = WALL
for i in range(8):
    house[7-i, 3+i:15-i] = WOOD
STAMP_HOUSE = house

# ==============================
# Simulacao (inclui fogo)
# ==============================
@dataclass
class SimState:
    W: int
    H: int
    grid: np.ndarray
    next_grid: np.ndarray
    fire_age: np.ndarray      # idade do fogo
    wood_fuel: np.ndarray     # combustível residual da madeira

class Simulation:
    def __init__(self, w: int, h: int, seed: Optional[int] = None):
        if seed is not None:
            random.seed(seed)
            np.random.seed(seed)
        self.state = SimState(
            W=w, H=h,
            grid=np.zeros((h, w), dtype=np.int32),
            next_grid=np.zeros((h, w), dtype=np.int32),
            fire_age=np.zeros((h, w), dtype=np.int16),
            wood_fuel=np.zeros((h, w), dtype=np.int16),
        )
        self.brush_radius = 8
        self.brush_shape = "circle"
        self.paint_material = SAND
        self.mirror_paint = False
        self.tool = "freehand"  # freehand | line | rect | circle
        self.anchor: Optional[Tuple[int,int]] = None
        self.reset_floor()

    def reset_floor(self):
        self.state.grid[-1, :] = WALL

    def clear(self):
        self.state.grid[:, :] = EMPTY
        self.state.fire_age[:, :] = 0
        self.state.wood_fuel[:, :] = 0

    def set_seed(self, seed: Optional[int]):
        if seed is None:
            random.seed()
            np.random.seed(None)
        else:
            random.seed(seed)
            np.random.seed(seed)

    def paint_at(self, x: int, y: int, mat: int | None = None):
        mat = self.paint_material if mat is None else mat
        if self.tool == "freehand":
            if self.brush_shape == "circle":
                draw_disc(self.state.grid, x, y, self.brush_radius, mat)
            else:
                draw_square(self.state.grid, x, y, self.brush_radius, mat)
        else:
            # as ferramentas de forma são aplicadas no mouse-up via anchor
            pass

        # preparar buffers auxiliares se for WOOD/FIRE
        if mat == WOOD:
            self.state.wood_fuel[y, x] = max(self.state.wood_fuel[y, x], 8)
        elif mat == FIRE:
            self.state.fire_age[y, x] = 1

    def apply_shape_from_anchor(self, x: int, y: int, mat: int):
        ax, ay = self.anchor
        if self.tool == "line":
            paint_line(self.state.grid, ax, ay, x, y, max(1, self.brush_radius//2), mat, "circle")
        elif self.tool == "rect":
            paint_rect(self.state.grid, ax, ay, x, y, mat, filled=True)
        elif self.tool == "circle":
            r = int(math.hypot(x-ax, y-ay))
            paint_circle(self.state.grid, ax, ay, r, mat, filled=True)
        # buffers auxiliares (aproximado por um box ao redor)
        if mat == WOOD:
            xa, xb = sorted([ax, x]); ya, yb = sorted([ay, y])
            self.state.wood_fuel[ya:yb+1, xa:xb+1] = np.maximum(self.state.wood_fuel[ya:yb+1, xa:xb+1], 8)
        elif mat == FIRE:
            xa, xb = sorted([ax, x]); ya, yb = sorted([ay, y])
            self.state.fire_age[ya:yb+1, xa:xb+1] = np.maximum(self.state.fire_age[ya:yb+1, xa:xb+1], 1)

    def paint_at_mirrored(self, x: int, y: int, mat: int | None = None):
        self.paint_at(x, y, mat)
        if self.mirror_paint:
            mx = (self.state.W - 1) - x
            self.paint_at(mx, y, mat)

    # ---- regras de fogo/combustao simples ----
    def _update_fire_cell(self, ng, x, y, H, W):
        age = self.state.fire_age[y, x] + 1
        self.state.fire_age[y, x] = age
        # espalha para células adjacentes (von Neumann), que sejam WOOD ou OIL
        for dx, dy in ((0,1),(1,0),(0,-1),(-1,0)):
            nx, ny = x+dx, y+dy
            if 0 <= nx < W and 0 <= ny < H:
                t = ng[ny, nx]
                if t == WOOD and self.state.wood_fuel[ny, nx] > 0:
                    ng[ny, nx] = FIRE
                    self.state.fire_age[ny, nx] = 1
                elif t == OIL:
                    ng[ny, nx] = FIRE
                    self.state.fire_age[ny, nx] = 1
        # consome combustível de WOOD local
        if self.state.wood_fuel[y, x] > 0:
            self.state.wood_fuel[y, x] -= 1
        # extinção: vira SMOKE por um tempo e depois EMPTY
        if age > 12 or (self.state.wood_fuel[y, x] == 0 and age > 6):
            ng[y, x] = SMOKE if random.random() < 0.7 else EMPTY
            self.state.fire_age[y, x] = 0

    def update(self):
        g = self.state.grid
        ng = self.state.next_grid
        ng[:, :] = g
        H, W = g.shape
        lr = random.getrandbits(1) == 1
        x_range = range(W) if lr else range(W-1, -1, -1)

        for y in range(H-1, -1, -1):
            for x in x_range:
                cell = g[y, x]
                if cell == EMPTY or cell == WALL:
                    continue

                if cell == SAND:
                    if y+1 < H:
                        below = ng[y+1, x]
                        if below in (EMPTY, WATER, OIL, SMOKE):
                            ng[y+1, x] = SAND
                            ng[y, x] = (below if below in (WATER, OIL, SMOKE) else EMPTY)
                            continue
                    dir_choice = -1 if random.getrandbits(1) else 1
                    for i in (0, 1):
                        dx = dir_choice if i == 0 else -dir_choice
                        nx, ny = x + dx, y + 1
                        if 0 <= nx < W and ny < H:
                            target = ng[ny, nx]
                            if target in (EMPTY, WATER, OIL, SMOKE):
                                ng[ny, nx] = SAND
                                ng[y, x] = (target if target in (WATER, OIL, SMOKE) else EMPTY)
                                break

                elif cell == WATER:
                    if y+1 < H and ng[y+1, x] == EMPTY:
                        ng[y+1, x] = WATER; ng[y, x] = EMPTY; continue
                    moved = False
                    dir_choice = -1 if random.getrandbits(1) else 1
                    for i in (0, 1):
                        dx = dir_choice if i == 0 else -dir_choice
                        nx, ny = x + dx, y + 1
                        if 0 <= nx < W and ny < H and ng[ny, nx] == EMPTY:
                            ng[ny, nx] = WATER; ng[y, x] = EMPTY; moved = True; break
                    if moved: continue
                    for dist in (1, 2):
                        for d in (1, -1) if random.getrandbits(1) else (-1, 1):
                            nx = x + d*dist
                            if 0 <= nx < W and ng[y, nx] == EMPTY:
                                clear = True
                                step = 1 if d > 0 else -1
                                for r in range(x+step, nx, step):
                                    val = ng[y, r]
                                    if val not in (EMPTY, WATER, OIL, SMOKE):
                                        clear = False; break
                                if clear:
                                    ng[y, nx] = WATER; ng[y, x] = EMPTY; moved = True; break
                        if moved: break

                elif cell == OIL:
                    if y+1 < H and ng[y+1, x] == EMPTY:
                        ng[y+1, x] = OIL; ng[y, x] = EMPTY; continue
                    moved = False
                    for dx in (-1, 1) if random.getrandbits(1) else (1, -1):
                        nx, ny = x+dx, y+1
                        if 0 <= nx < W and ny < H:
                            target = ng[ny, nx]
                            if target == EMPTY:
                                ng[ny, nx] = OIL; ng[y, x] = EMPTY; moved = True; break
                            if target == WATER and ng[y, nx] == EMPTY:
                                ng[y, nx] = OIL; ng[y, x] = EMPTY; moved = True; break
                    if moved: continue
                    for d in (1, -1) if random.getrandbits(1) else (-1, 1):
                        nx = x + d
                        if 0 <= nx < W and ng[y, nx] == EMPTY:
                            ng[y, nx] = OIL; ng[y, x] = EMPTY; break

                elif cell == SMOKE:
                    if y-1 >= 0 and ng[y-1, x] == EMPTY:
                        ng[y-1, x] = SMOKE; ng[y, x] = EMPTY; continue
                    moved = False
                    dir_choice = -1 if random.getrandbits(1) else 1
                    for i in (0, 1):
                        dx = dir_choice if i == 0 else -dir_choice
                        nx, ny = x + dx, y - 1
                        if 0 <= nx < W and ny >= 0 and ng[ny, nx] == EMPTY:
                            ng[ny, nx] = SMOKE; ng[y, x] = EMPTY; moved = True; break
                    if moved: continue
                    for d in (1, -1) if random.getrandbits(1) else (-1, 1):
                        nx = x + d
                        if 0 <= nx < W and ng[y, nx] == EMPTY:
                            ng[y, nx] = SMOKE; ng[y, x] = EMPTY; break

                elif cell == FIRE:
                    self._update_fire_cell(ng, x, y, H, W)

                elif cell == WOOD:

                elif cell == WOOD:
                    # Buoyancy & gravity:
                    # 1) Falls in air (EMPTY) like a solid.
                    if y+1 < H and ng[y+1, x] == EMPTY:
                        ng[y+1, x] = WOOD
                        ng[y, x] = EMPTY
                        continue

                    # 2) If submerged (WATER below), try to rise:
                    if y+1 < H and ng[y+1, x] == WATER:
                        # (a) If there's EMPTY above, pop upward and displace with WATER.
                        if y-1 >= 0 and ng[y-1, x] == EMPTY:
                            ng[y-1, x] = WOOD
                            ng[y, x] = WATER
                            continue
                        # (b) Swap with WATER above if present (rises inside the fluid).
                        if y-1 >= 0 and ng[y-1, x] == WATER:
                            ng[y-1, x] = WOOD
                            ng[y, x] = WATER
                            continue
                        # (c) Try diagonals up-left/up-right to slip upward.
                        dir_choice = -1 if random.getrandbits(1) else 1
                        moved = False
                        for i in (0, 1):
                            dx = dir_choice if i == 0 else -dir_choice
                            nx, ny = x + dx, y - 1
                            if 0 <= nx < W and ny >= 0 and ng[ny, nx] in (WATER, EMPTY):
                                # move up-left/up-right, displacing with WATER if needed
                                ng[ny, nx] = WOOD
                                ng[y, x] = WATER
                                moved = True
                                break
                        if moved:
                            continue

                    # 3) If can't rise or fall straight, slide down diagonally in air (not through walls/liquids).
                    dir_choice = -1 if random.getrandbits(1) else 1
                    for i in (0, 1):
                        dx = dir_choice if i == 0 else -dir_choice
                        nx, ny = x + dx, y + 1
                        if 0 <= nx < W and ny < H and ng[ny, nx] == EMPTY:
                            ng[ny, nx] = WOOD
                            ng[y, x] = EMPTY
                            break



        self.state.grid, self.state.next_grid = ng, g

# ==============================
# Renderizacao
# ==============================
def upload_pixels(surface: pygame.Surface, grid: np.ndarray):
    LUT = np.array([
        color_rgb(EMPTY),
        color_rgb(SAND),
        color_rgb(WATER),
        color_rgb(WALL),
        color_rgb(OIL),
        color_rgb(SMOKE),
        color_rgb(FIRE),
        color_rgb(WOOD),
    ], dtype=np.uint8)
    rgb = LUT[np.clip(grid, 0, LUT.shape[0]-1)]
    arr = pygame.surfarray.pixels3d(surface)  # (W,H,3)
    arr[...] = np.transpose(rgb, (1, 0, 2))
    del arr

# ==============================
# HUD/UI
# ==============================
def fps_color(fps: float) -> Tuple[int, int, int]:
    if fps >= 50: return (100, 255, 120)
    if fps >= 30: return (255, 220, 120)
    return (255, 120, 120)

def draw_rounded_rect(surf, rect, color, radius=10, width=0):
    pygame.draw.rect(surf, color, rect, border_radius=radius, width=width)

def draw_text_lines(screen, x, y, lines, font):
    for s, color in lines:
        txt = font.render(s, True, color)
        screen.blit(txt, (x, y))
        y += txt.get_height() + 2
    return y

def draw_hud(screen: pygame.Surface, sim: Simulation, steps_per_frame: int, fps: float, right_side: bool):
    # Constrói as linhas com quebras curtas
    font = pygame.font.SysFont("consolas,sans", 22)
    lines = [
        (f"FPS: {fps:5.1f}", fps_color(fps)),
        (f"Steps/frame: {steps_per_frame}", (255,255,255)),
        (f"Brush: r={sim.brush_radius}  shape={sim.brush_shape}", (255,255,255)),
        (f"Material: {PALETTE[sim.paint_material][0]} (1..6,0,9)", color_rgb(sim.paint_material)),
        ("Keys: P pause  . step  [ ] speed", (210,210,210)),
        ("Mouse: Scroll +/- | B shape | H HUD side", (210,210,210)),
        ("Tools: V free  L line  Q rect  W circle", (210,210,210)),
        ("Other: E pick  M mirror  F11 fullscreen", (210,210,210)),
    ]
    # medir altura total
    h_sum = sum(font.size(t)[1] + 2 for t,_ in lines) + 16
    w_panel = 520
    margin = 16
    x = WINDOW_W - w_panel - margin if right_side else margin
    y = margin
    # painel fundo
    panel = pygame.Surface((w_panel, h_sum), pygame.SRCALPHA)
    draw_rounded_rect(panel, panel.get_rect(), (0,0,0,190), radius=12, width=0)
    screen.blit(panel, (x, y))
    draw_rounded_rect(screen, pygame.Rect(x, y, w_panel, h_sum), (255,255,255), radius=12, width=2)
    # texto
    draw_text_lines(screen, x+14, y+10, lines, font)

def draw_palette(screen: pygame.Surface, sim: Simulation, right_side: bool):
    sw, sh = 40, 40
    mats = (SAND, WATER, WALL, EMPTY, OIL, SMOKE, FIRE, WOOD)
    cols = 4
    rows = (len(mats) + cols - 1) // cols
    box_w = cols * (sw + 60)
    box_h = rows * (sh + 16) + 16
    margin = 16
    hud_height = 8 * (22 + 2) + 16  # aproximado pela função acima
    x = WINDOW_W - box_w - margin if right_side else margin
    y = margin + hud_height + 16  # sempre abaixo do HUD

    draw_rounded_rect(screen, pygame.Rect(x-4, y-4, box_w+8, box_h+8), (255,255,255), radius=10, width=2)
    panel = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
    draw_rounded_rect(panel, panel.get_rect(), (0,0,0,180), radius=10, width=0)
    screen.blit(panel, (x, y))

    font = pygame.font.SysFont("consolas,sans", 18)
    for i, mat in enumerate(mats):
        name, col = PALETTE[mat]
        cx = x + (i % cols) * (sw + 60) + 12
        cy = y + (i // cols) * (sh + 16) + 10
        pygame.draw.rect(screen, col[:3], pygame.Rect(cx, cy, sw, sh), border_radius=6)
        label = font.render(f"{name}", True, (230,230,230))
        screen.blit(label, (cx + sw + 8, cy + 8))
        if mat == sim.paint_material:
            pygame.draw.rect(screen, (255,255,255), pygame.Rect(cx-2, cy-2, sw+4, sh+4), width=2, border_radius=8)

# ==============================
# Main
# ==============================
def main():
    pygame.init()
    flags = 0
    screen = pygame.display.set_mode((WINDOW_W, WINDOW_H), flags)
    pygame.display.set_caption("Falling Sand PRO HD v1.1 — FIRE+WOOD | Shapes | Stamps")
    clock = pygame.time.Clock()

    grid_surface = pygame.Surface((GRID_W, GRID_H))
    scaled_surface = pygame.transform.scale(grid_surface, (WINDOW_W, WINDOW_H))

    det_seed = False
    current_seed = 42
    sim = Simulation(GRID_W, GRID_H, seed=(current_seed if det_seed else None))

    steps_per_frame = DEFAULT_STEPS_PER_FRAME
    paused = False
    mouse_left = False
    mouse_right = False
    last_grid_pos = None
    hud_right_side = True
    fullscreen = False
    last_screenshot_time = 0.0

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); return 0

            elif event.type == pygame.KEYDOWN:
                k = event.key
                if k == pygame.K_ESCAPE:
                    pygame.quit(); return 0
                elif k == pygame.K_p:
                    paused = not paused
                elif k == pygame.K_PERIOD:
                    if paused: sim.update()
                elif k == pygame.K_LEFTBRACKET:
                    steps_per_frame = max(1, steps_per_frame - 1)
                elif k == pygame.K_RIGHTBRACKET:
                    steps_per_frame = min(MAX_STEPS_PER_FRAME, steps_per_frame + 1)
                elif k == pygame.K_b and sim.tool == "freehand":
                    sim.brush_shape = "square" if sim.brush_shape == "circle" else "circle"
                elif k == pygame.K_c:
                    sim.clear()
                elif k == pygame.K_r:
                    sim.reset_floor()
                elif k == pygame.K_F12:
                    now = time.time()
                    if now - last_screenshot_time > 0.3:
                        pygame.image.save(scaled_surface, f"sandshot_{int(now)}.png")
                        last_screenshot_time = now
                elif k == pygame.K_t:
                    det_seed = not det_seed
                    sim.set_seed(current_seed if det_seed else None)
                elif k == pygame.K_F11:
                    fullscreen = not fullscreen
                    flags = pygame.FULLSCREEN if fullscreen else 0
                    screen = pygame.display.set_mode((WINDOW_W, WINDOW_H), flags)
                elif k == pygame.K_h:
                    hud_right_side = not hud_right_side
                elif k == pygame.K_m:
                    sim.mirror_paint = not sim.mirror_paint
                elif k == pygame.K_e:
                    mx, my = pygame.mouse.get_pos()
                    gx, gy = mx // SCALE, my // SCALE
                    gx = int(np.clip(gx, 0, GRID_W-1))
                    gy = int(np.clip(gy, 0, GRID_H-1))
                    sim.paint_material = int(sim.state.grid[gy, gx])
                # ferramentas
                elif k == pygame.K_v:
                    sim.tool = "freehand"; sim.anchor = None
                elif k == pygame.K_l:
                    sim.tool = "line"; sim.anchor = None
                elif k == pygame.K_q:
                    sim.tool = "rect"; sim.anchor = None
                elif k == pygame.K_w:
                    sim.tool = "circle"; sim.anchor = None
                # paleta rápida
                elif k == pygame.K_1:
                    sim.paint_material = SAND
                elif k == pygame.K_2:
                    sim.paint_material = WATER
                elif k == pygame.K_3:
                    sim.paint_material = WALL
                elif k == pygame.K_4:
                    sim.paint_material = EMPTY
                elif k == pygame.K_5:
                    sim.paint_material = OIL
                elif k == pygame.K_6:
                    sim.paint_material = SMOKE
                elif k == pygame.K_0:
                    sim.paint_material = FIRE
                elif k == pygame.K_9:
                    sim.paint_material = WOOD
                # stamps
                elif k == pygame.K_7:
                    mx, my = pygame.mouse.get_pos()
                    gx, gy = mx // SCALE, my // SCALE
                    paste_stamp(sim.state.grid, gx, gy, STAMP_WALL_BAR)
                elif k == pygame.K_8:
                    mx, my = pygame.mouse.get_pos()
                    gx, gy = mx // SCALE, my // SCALE
                    paste_stamp(sim.state.grid, gx, gy, STAMP_TREE)
                elif k == pygame.K_9 and pygame.key.get_mods() & pygame.KMOD_SHIFT:
                    mx, my = pygame.mouse.get_pos()
                    gx, gy = mx // SCALE, my // SCALE
                    paste_stamp(sim.state.grid, gx, gy, STAMP_HOUSE)

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    mouse_left = True
                    mx, my = pygame.mouse.get_pos()
                    gx, gy = mx // SCALE, my // SCALE
                    gx = int(np.clip(gx, 0, GRID_W-1))
                    gy = int(np.clip(gy, 0, GRID_H-1))
                    if sim.tool == "freehand":
                        sim.paint_at_mirrored(gx, gy, sim.paint_material)
                    else:
                        sim.anchor = (gx, gy)
                elif event.button == 3:
                    mouse_right = True
                    sim.anchor = None
                elif event.button == 4:
                    sim.brush_radius = min(64, sim.brush_radius + 1)
                elif event.button == 5:
                    sim.brush_radius = max(1, sim.brush_radius - 1)

            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    mouse_left = False
                    if sim.tool != "freehand" and sim.anchor is not None:
                        mx, my = pygame.mouse.get_pos()
                        gx, gy = mx // SCALE, my // SCALE
                        gx = int(np.clip(gx, 0, GRID_W-1))
                        gy = int(np.clip(gy, 0, GRID_H-1))
                        sim.apply_shape_from_anchor(gx, gy, sim.paint_material)
                        sim.anchor = None
                elif event.button == 3:
                    mouse_right = False

        # Pintura contínua (freehand)
        mx, my = pygame.mouse.get_pos()
        gx, gy = mx // SCALE, my // SCALE
        gx = int(np.clip(gx, 0, GRID_W-1))
        gy = int(np.clip(gy, 0, GRID_H-1))

        if mouse_left and sim.tool == "freehand":
            if last_grid_pos is None:
                if sim.brush_shape == "circle":
                    draw_disc(sim.state.grid, gx, gy, sim.brush_radius, sim.paint_material)
                else:
                    draw_square(sim.state.grid, gx, gy, sim.brush_radius, sim.paint_material)
                if sim.mirror_paint:
                    mx_m = (sim.state.W - 1) - gx
                    if sim.brush_shape == "circle":
                        draw_disc(sim.state.grid, mx_m, gy, sim.brush_radius, sim.paint_material)
                    else:
                        draw_square(sim.state.grid, mx_m, gy, sim.brush_radius, sim.paint_material)
                last_grid_pos = (gx, gy)
            else:
                x0, y0 = last_grid_pos
                paint_line(sim.state.grid, x0, y0, gx, gy, sim.brush_radius, sim.paint_material, sim.brush_shape)
                if sim.mirror_paint:
                    mx0 = (sim.state.W - 1) - x0
                    mx1 = (sim.state.W - 1) - gx
                    paint_line(sim.state.grid, mx0, y0, mx1, gy, sim.brush_radius, sim.paint_material, sim.brush_shape)
                last_grid_pos = (gx, gy)
        else:
            last_grid_pos = None

        # Simulacao
        if not paused:
            for _ in range(steps_per_frame):
                sim.update()

        # Render
        upload_pixels(grid_surface, sim.state.grid)
        scaled_surface = pygame.transform.scale(grid_surface, (WINDOW_W, WINDOW_H))
        screen.blit(scaled_surface, (0, 0))

        # HUD/Paleta
        draw_hud(screen, sim, steps_per_frame, fps=clock.get_fps(), right_side=hud_right_side)
        draw_palette(screen, sim, right_side=hud_right_side)

        # Prévia da âncora (formas): desenha overlay
        if sim.anchor is not None:
            ax, ay = sim.anchor
            axp, ayp = ax * SCALE, ay * SCALE
            color = color_rgb(sim.paint_material)
            if sim.tool == "line":
                pygame.draw.line(screen, color, (axp, ayp), (gx*SCALE, gy*SCALE), 2)
            elif sim.tool == "rect":
                rect = pygame.Rect(min(axp, gx*SCALE), min(ayp, gy*SCALE),
                                   abs(gx-ax)*SCALE, abs(gy-ay)*SCALE)
                pygame.draw.rect(screen, color, rect, 2, border_radius=3)
            elif sim.tool == "circle":
                r = int(math.hypot((gx-ax)*SCALE, (gy-ay)*SCALE))
                pygame.draw.circle(screen, color, (axp, ayp), r, 2)

        # Cursor do pincel (apenas em freehand)
        if sim.tool == "freehand":
            brush_px = sim.brush_radius * SCALE
            pygame.draw.circle(screen, color_rgb(sim.paint_material), (mx, my), brush_px, 2)

        pygame.display.flip()
        clock.tick(TARGET_FPS)

if __name__ == "__main__":
    sys.exit(main())
