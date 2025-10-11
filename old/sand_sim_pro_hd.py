#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Falling Sand PRO HD (Python + Pygame + NumPy)
=============================================
(Ver cabeçalho do arquivo para recursos e controles.)
"""
import math
import random
import sys
import time
from dataclasses import dataclass
from typing import Tuple

import pygame
import numpy as np

# ===== Materiais =====
EMPTY = 0
SAND  = 1
WATER = 2
WALL  = 3
OIL   = 4
SMOKE = 5

COLOR_EMPTY = (0, 0, 0, 255)
COLOR_SAND  = (255, 204, 102, 255)
COLOR_WATER = (102, 204, 255, 255)
COLOR_WALL  = (136, 136, 136, 255)
COLOR_OIL   = (160, 120,  40, 255)
COLOR_SMOKE = (200, 200, 200, 255)

PALETTE = {
    EMPTY: ("EMPTY", COLOR_EMPTY),
    SAND:  ("SAND",  COLOR_SAND),
    WATER: ("WATER", COLOR_WATER),
    WALL:  ("WALL",  COLOR_WALL),
    OIL:   ("OIL",   COLOR_OIL),
    SMOKE: ("SMOKE", COLOR_SMOKE),
}

def color_rgb(material: int) -> Tuple[int, int, int]:
    return PALETTE.get(material, ("", COLOR_EMPTY))[1][:3]

# ===== Config HD =====
GRID_W = 480
GRID_H = 270
SCALE  = 3
WINDOW_W = GRID_W * SCALE
WINDOW_H = GRID_H * SCALE

TARGET_FPS = 60
DEFAULT_STEPS_PER_FRAME = 2
MAX_STEPS_PER_FRAME = 8

# ===== Pintura =====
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

# ===== Simulacao =====
@dataclass
class SimState:
    W: int
    H: int
    grid: np.ndarray
    next_grid: np.ndarray

class Simulation:
    def __init__(self, w: int, h: int, seed: int | None = None):
        if seed is not None:
            random.seed(seed)
            np.random.seed(seed)
        self.state = SimState(
            W=w, H=h,
            grid=np.zeros((h, w), dtype=np.int32),
            next_grid=np.zeros((h, w), dtype=np.int32),
        )
        self.brush_radius = 8
        self.brush_shape = "circle"
        self.paint_material = SAND
        self.mirror_paint = False
        self.reset_floor()

    def reset_floor(self):
        self.state.grid[-1, :] = WALL

    def clear(self):
        self.state.grid[:, :] = EMPTY

    def set_seed(self, seed: int | None):
        if seed is None:
            random.seed()
            np.random.seed(None)
        else:
            random.seed(seed)
            np.random.seed(seed)

    def paint_at(self, x: int, y: int, mat: int | None = None):
        mat = self.paint_material if mat is None else mat
        if self.brush_shape == "circle":
            draw_disc(self.state.grid, x, y, self.brush_radius, mat)
        else:
            draw_square(self.state.grid, x, y, self.brush_radius, mat)

    def paint_at_mirrored(self, x: int, y: int, mat: int | None = None):
        self.paint_at(x, y, mat)
        if self.mirror_paint:
            mirror_x = (self.state.W - 1) - x
            self.paint_at(mirror_x, y, mat)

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
                        if below in (EMPTY, WATER, OIL):
                            ng[y+1, x] = SAND
                            ng[y, x] = (WATER if below == WATER else (OIL if below == OIL else EMPTY))
                            continue
                    dir_choice = -1 if random.getrandbits(1) else 1
                    for i in (0, 1):
                        dx = dir_choice if i == 0 else -dir_choice
                        nx, ny = x + dx, y + 1
                        if 0 <= nx < W and ny < H:
                            target = ng[ny, nx]
                            if target in (EMPTY, WATER, OIL):
                                ng[ny, nx] = SAND
                                ng[y, x] = (WATER if target == WATER else (OIL if target == OIL else EMPTY))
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

        self.state.grid, self.state.next_grid = ng, g

# ===== Renderizacao =====
def upload_pixels(surface: pygame.Surface, grid: np.ndarray):
    LUT = np.array([
        color_rgb(EMPTY),
        color_rgb(SAND),
        color_rgb(WATER),
        color_rgb(WALL),
        color_rgb(OIL),
        color_rgb(SMOKE),
    ], dtype=np.uint8)
    rgb = LUT[np.clip(grid, 0, LUT.shape[0]-1)]
    arr = pygame.surfarray.pixels3d(surface)  # (W,H,3)
    arr[...] = np.transpose(rgb, (1, 0, 2))
    del arr

# ===== HUD/UI =====
def fps_color(fps: float) -> Tuple[int, int, int]:
    if fps >= 50: return (100, 255, 120)
    if fps >= 30: return (255, 220, 120)
    return (255, 120, 120)

def draw_rounded_rect(surf, rect, color, radius=10, width=0):
    pygame.draw.rect(surf, color, rect, border_radius=radius, width=width)

def draw_hud(screen: pygame.Surface, sim: Simulation, steps_per_frame: int, fps: float, right_side: bool):
    panel_w, panel_h = 360, 130
    margin = 16
    x = WINDOW_W - panel_w - margin if right_side else margin
    y = margin
    panel = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
    draw_rounded_rect(panel, panel.get_rect(), (0, 0, 0, 190), radius=12, width=0)
    screen.blit(panel, (x, y))
    draw_rounded_rect(screen, pygame.Rect(x, y, panel_w, panel_h), (255, 255, 255), radius=12, width=2)

    font = pygame.font.SysFont("consolas,sans", 22)
    mf, mc = PALETTE.get(sim.paint_material, ("?", (255,255,255,255)))
    lines = [
        ("FPS:", f"{fps:5.1f}", fps_color(fps)),
        ("Steps/frame:", str(steps_per_frame), (255,255,255)),
        ("Brush:", f"r={sim.brush_radius}  shape={sim.brush_shape}", (255,255,255)),
        ("Material:", f"{mf} (1..6)", mc[:3]),
        ("Keys:", "P pause | . step | [ ] speed", (200,200,200)),
        ("Mouse:", "Scroll brush | B shape", (200,200,200)),
    ]
    ty = y + 12
    for label, value, col in lines:
        txt1 = font.render(label, True, (230,230,230))
        txt2 = font.render(value, True, col)
        screen.blit(txt1, (x + 14, ty))
        screen.blit(txt2, (x + 160, ty))
        ty += 22

def draw_palette(screen: pygame.Surface, sim: Simulation, right_side: bool):
    sw, sh = 40, 40
    cols = 3
    mats = (SAND, WATER, WALL, EMPTY, OIL, SMOKE)
    rows = (len(mats) + cols - 1) // cols
    box_w = cols * (sw + 48)
    box_h = rows * (sh + 10) + 12
    margin = 16
    x = WINDOW_W - box_w - margin if right_side else margin
    y = 16 + 130 + 10

    draw_rounded_rect(screen, pygame.Rect(x-4, y-4, box_w+8, box_h+8), (255,255,255), radius=10, width=2)
    panel = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
    draw_rounded_rect(panel, panel.get_rect(), (0,0,0,180), radius=10, width=0)
    screen.blit(panel, (x, y))

    font = pygame.font.SysFont("consolas,sans", 20)
    for i, mat in enumerate(mats):
        name, col = PALETTE[mat]
        cx = x + (i % cols) * (sw + 48) + 12
        cy = y + (i // cols) * (sh + 10) + 10
        pygame.draw.rect(screen, col[:3], pygame.Rect(cx, cy, sw, sh), border_radius=6)
        label = font.render(f"{i+1}:{name}", True, (230,230,230))
        screen.blit(label, (cx + sw + 8, cy + 8))
        if mat == sim.paint_material:
            pygame.draw.rect(screen, (255,255,255), pygame.Rect(cx-2, cy-2, sw+4, sh+4), width=2, border_radius=8)

# ===== Main =====
def main():
    pygame.init()
    flags = 0
    screen = pygame.display.set_mode((WINDOW_W, WINDOW_H), flags)
    pygame.display.set_caption("Falling Sand PRO HD - F11 Fullscreen | H HUD | E Eyedropper | M Mirror")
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
                elif k == pygame.K_b:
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

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    mouse_left = True
                elif event.button == 3:
                    mouse_right = True
                elif event.button == 4:
                    sim.brush_radius = min(64, sim.brush_radius + 1)
                elif event.button == 5:
                    sim.brush_radius = max(1, sim.brush_radius - 1)

            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    mouse_left = False; last_grid_pos = None
                elif event.button == 3:
                    mouse_right = False; last_grid_pos = None

        mx, my = pygame.mouse.get_pos()
        gx, gy = mx // SCALE, my // SCALE
        gx = int(np.clip(gx, 0, GRID_W-1))
        gy = int(np.clip(gy, 0, GRID_H-1))

        if mouse_left or mouse_right:
            mat = sim.paint_material if mouse_left else EMPTY
            if last_grid_pos is None:
                sim.paint_at_mirrored(gx, gy, mat)
                last_grid_pos = (gx, gy)
            else:
                x0, y0 = last_grid_pos
                paint_line(sim.state.grid, x0, y0, gx, gy, sim.brush_radius, mat, sim.brush_shape)
                if sim.mirror_paint:
                    mx0 = (sim.state.W - 1) - x0
                    mx1 = (sim.state.W - 1) - gx
                    paint_line(sim.state.grid, mx0, y0, mx1, gy, sim.brush_radius, mat, sim.brush_shape)
                last_grid_pos = (gx, gy)

        if not paused:
            for _ in range(steps_per_frame):
                sim.update()

        upload_pixels(grid_surface, sim.state.grid)
        scaled_surface = pygame.transform.scale(grid_surface, (WINDOW_W, WINDOW_H))
        screen.blit(scaled_surface, (0, 0))

        draw_hud(screen, sim, steps_per_frame, fps=clock.get_fps(), right_side=hud_right_side)
        draw_palette(screen, sim, right_side=hud_right_side)

        brush_px = sim.brush_radius * SCALE
        pygame.draw.circle(screen, color_rgb(sim.paint_material), (mx, my), brush_px, 2)

        pygame.display.flip()
        clock.tick(TARGET_FPS)

if __name__ == "__main__":
    sys.exit(main())
