#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Falling Sand Simulator PRO (Python + Pygame + NumPy)
===================================================

Melhorias principais sobre a versão básica:
- Desempenho: upload de pixels acelerado com NumPy (surfarray.pixels3d).
- Novos materiais:
    - OIL: liquido menos denso que agua, flutua sobre WATER e escoa mais lentamente.
    - SMOKE: gas que sobe, difunde-se lateralmente e atravessa gaps estreitos.
- UX:
    - Pausar (P), Step unico (.), controle de passos por frame ([ diminui, ] aumenta).
    - Mouse wheel ajusta pincel; B alterna pincel circular/quadrado.
    - Paleta visual com labels; F12 salva screenshot PNG; R recria o chao de WALL.
    - T alterna semente deterministica para reproduzir cenarios.
- Pintura avancada: interpolacao de linha entre ultimo e atual ponto (sem buracos).

Controles (resumo):
    1: SAND   2: WATER   3: WALL
    4: EMPTY  5: OIL     6: SMOKE
    Mouse Esq: pintar    | Mouse Dir: borracha (EMPTY)
    Scroll: +/- pincel   | B: alterna forma (circulo/quadrado)
    P: pausa             | .: step unico (quando pausado)
    [: -1 step/frame     | ]: +1 step/frame
    C: limpar            | R: refaz chao
    F12: screenshot      | T: seed deterministica on/off
    ESC: sair
"""
import math
import random
import sys
import time
from dataclasses import dataclass
from typing import List, Tuple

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

# RGBA
COLOR_EMPTY = (0, 0, 0, 255)
COLOR_SAND  = (255, 204, 102, 255)
COLOR_WATER = (102, 204, 255, 255)
COLOR_WALL  = (136, 136, 136, 255)
COLOR_OIL   = (160, 120, 40, 255)
COLOR_SMOKE = (200, 200, 200, 255)

PALETTE = {
    EMPTY: ("EMPTY", COLOR_EMPTY),
    SAND:  ("SAND",  COLOR_SAND),
    WATER: ("WATER", COLOR_WATER),
    WALL:  ("WALL",  COLOR_WALL),
    OIL:   ("OIL",   COLOR_OIL),
    SMOKE: ("SMOKE", COLOR_SMOKE),
}

def color_rgb(material: int):
    return PALETTE.get(material, ("", COLOR_EMPTY))[1][:3]

# ==============================
# Config
# ==============================
GRID_W = 420
GRID_H = 270
SCALE  = 3
TARGET_FPS = 60
DEFAULT_STEPS_PER_FRAME = 2
MAX_STEPS_PER_FRAME = 8

# ==============================
# Utilidades de pincel/pintura
# ==============================
def draw_disc(grid: np.ndarray, x: int, y: int, r: int, mat: int):
    y0 = max(0, y - r); y1 = min(grid.shape[0]-1, y + r)
    x0 = max(0, x - r); x1 = min(grid.shape[1]-1, x + r)
    rr = r*r
    for yy in range(y0, y1+1):
        dy = yy - y
        maxdx = int((rr - dy*dy)**0.5) if rr - dy*dy >= 0 else -1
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

# ==============================
# Simulacao
# ==============================
from dataclasses import dataclass

@dataclass
class SimState:
    W: int
    H: int
    grid: np.ndarray  # (H, W) int32
    next_grid: np.ndarray  # (H, W) int32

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
        self.brush_radius = 6
        self.brush_shape = "circle"  # "circle" | "square"
        self.paint_material = SAND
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
                    for i in (0,1):
                        dx = dir_choice if i == 0 else -dir_choice
                        nx, ny = x+dx, y+1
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
                    for i in (0,1):
                        dx = dir_choice if i == 0 else -dir_choice
                        nx, ny = x+dx, y+1
                        if 0 <= nx < W and ny < H and ng[ny, nx] == EMPTY:
                            ng[ny, nx] = WATER; ng[y, x] = EMPTY; moved = True; break
                    if moved: continue
                    for dist in (1, 2):
                        for d in (1, -1) if random.getrandbits(1) else (-1, 1):
                            nx = x + d*dist
                            if 0 <= nx < W and ng[y, nx] == EMPTY:
                                clear = True
                                step = 1 if d>0 else -1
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
                    for i in (0,1):
                        dx = dir_choice if i == 0 else -dir_choice
                        nx, ny = x+dx, y-1
                        if 0 <= nx < W and ny >= 0 and ng[ny, nx] == EMPTY:
                            ng[ny, nx] = SMOKE; ng[y, x] = EMPTY; moved = True; break
                    if moved: continue
                    for d in (1, -1) if random.getrandbits(1) else (-1, 1):
                        nx = x + d
                        if 0 <= nx < W and ng[y, nx] == EMPTY:
                            ng[y, nx] = SMOKE; ng[y, x] = EMPTY; break

        self.state.grid, self.state.next_grid = ng, g

# ==============================
# Renderizacao acelerada
# ==============================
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
    arr[...] = np.transpose(rgb, (1,0,2))
    del arr

# ==============================
# HUD e UI
# ==============================
def draw_hud(screen: pygame.Surface, sim: Simulation, steps_per_frame: int, fps: float):
    panel = pygame.Surface((260, 100), pygame.SRCALPHA)
    panel.fill((0,0,0,160))
    screen.blit(panel, (10, 10))
    pygame.draw.rect(screen, (255,255,255), pygame.Rect(10,10,260,100), 1)
    font = pygame.font.SysFont("consolas,sans", 16)
    material_name, color = PALETTE.get(sim.paint_material, ("?", (255,255,255,255)))
    lines = [
        f"FPS: {fps:5.1f}",
        f"Steps/frame: {steps_per_frame}",
        f"Brush: r={sim.brush_radius} shape={sim.brush_shape}",
        f"Material: {material_name} (1..6)",
        "P pause | . step | [ ] speed",
        "Scroll brush | B shape",
    ]
    y = 15
    for s in lines:
        txt = font.render(s, True, (255,255,255))
        screen.blit(txt, (20, y))
        y += 16
    pygame.draw.rect(screen, color[:3], pygame.Rect(230, 70, 20, 20))

def draw_palette(screen: pygame.Surface):
    font = pygame.font.SysFont("consolas,sans", 14)
    base_x, base_y = 10, 120
    pygame.draw.rect(screen, (255,255,255), pygame.Rect(base_x-2, base_y-2, 230, 62), 1)
    mats = (SAND, WATER, WALL, EMPTY, OIL, SMOKE)
    for i, mat in enumerate(mats):
        name, col = PALETTE[mat]
        x = base_x + (i % 3) * 76
        y = base_y + (i // 3) * 30
        pygame.draw.rect(screen, col[:3], pygame.Rect(x, y, 24, 24))
        label = font.render(f"{i+1}:{name}", True, (255,255,255))
        screen.blit(label, (x+28, y+4))

# ==============================
# Main
# ==============================
def main():
    pygame.init()
    pygame.display.set_caption("Falling Sand PRO - 1..6 materials | P pause | F12 screenshot")

    window_w = GRID_W * SCALE
    window_h = GRID_H * SCALE
    screen = pygame.display.set_mode((window_w, window_h))
    clock = pygame.time.Clock()

    grid_surface = pygame.Surface((GRID_W, GRID_H))
    scaled_surface = pygame.transform.scale(grid_surface, (window_w, window_h))

    det_seed = False
    current_seed = 42
    sim = Simulation(GRID_W, GRID_H, seed=(current_seed if det_seed else None))

    steps_per_frame = DEFAULT_STEPS_PER_FRAME
    paused = False
    mouse_left = False
    mouse_right = False
    last_grid_pos = None

    running = True
    last_screenshot_time = 0.0

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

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

            elif event.type == pygame.KEYDOWN:
                k = event.key
                if k == pygame.K_ESCAPE:
                    running = False
                elif k == pygame.K_p:
                    paused = not paused
                elif k == pygame.K_PERIOD:
                    if paused:
                        sim.update()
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

        mx, my = pygame.mouse.get_pos()
        gx, gy = mx // SCALE, my // SCALE
        gx = int(np.clip(gx, 0, GRID_W-1))
        gy = int(np.clip(gy, 0, GRID_H-1))

        if mouse_left or mouse_right:
            mat = sim.paint_material if mouse_left else EMPTY
            if last_grid_pos is None:
                if sim.brush_shape == "circle":
                    draw_disc(sim.state.grid, gx, gy, sim.brush_radius, mat)
                else:
                    draw_square(sim.state.grid, gx, gy, sim.brush_radius, mat)
                last_grid_pos = (gx, gy)
            else:
                x0, y0 = last_grid_pos
                paint_line(sim.state.grid, x0, y0, gx, gy, sim.brush_radius, mat, sim.brush_shape)
                last_grid_pos = (gx, gy)

        if not paused:
            for _ in range(steps_per_frame):
                sim.update()

        upload_pixels(grid_surface, sim.state.grid)
        scaled_surface = pygame.transform.scale(grid_surface, (window_w, window_h))
        screen.blit(scaled_surface, (0, 0))

        draw_hud(screen, sim, steps_per_frame, fps=clock.get_fps())
        draw_palette(screen)
        brush_px = sim.brush_radius * SCALE
        pygame.draw.circle(screen, color_rgb(sim.paint_material), (mx, my), brush_px, 1)

        pygame.display.flip()
        clock.tick(TARGET_FPS)

    pygame.quit()
    return 0

if __name__ == "__main__":
    sys.exit(main())
