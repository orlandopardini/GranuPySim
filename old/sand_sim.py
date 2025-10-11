#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Falling Sand Simulator (Python + Pygame)
----------------------------------------
Este arquivo reimplementa, em Python, o simulador de física baseado em autômato
celular descrito no projeto C++/SDL2 (materials.h, simulation.h/cpp, main.cpp).
Objetivo: replicar "exatamente as mesmas coisas" em termos de materiais, regras 
de atualização e controles de entrada, usando Pygame para renderização.

Principais recursos:
- Materiais: EMPTY (ar), SAND (areia), WATER (água), WALL (parede)
- Cores e enum valores equivalentes aos do C++
- Pintura com pincel circular (tamanho ajustável) e borracha
- Atualização bottom-up com pequena aleatoriedade (reduz viés esquerda/direita)
- Água escoa lateralmente até 2 células (efeito mais líquido)
- UI simples: pré-visualização do pincel, indicador de tamanho e cor atual
- Taxa alvo de 60 FPS e 2 steps de simulação por frame, como no C++

Controles (iguais ao README do projeto C++):
    1: SAND
    2: WATER
    3: WALL
    4: EMPTY (borracha)
    ↑ / + : aumenta pincel
    ↓ / - : diminui pincel
    Mouse Esq (arrastar): pintar
    Mouse Dir (arrastar): apagar (define EMPTY temporariamente)
    C: limpar tela
    ESC: sair

Requisitos:
    pip install pygame

Execução:
    python sand_sim.py
"""
import math
import random
import sys
from typing import List, Tuple

import pygame

# ==============================
# "materials.h" (equivalente)
# ==============================
# IDs dos materiais (valores iguais aos do C++)
EMPTY: int = 0
SAND:  int = 1
WATER: int = 2
WALL:  int = 3

# Cores ARGB (no C++: 0xAARRGGBB); aqui usaremos RGBA separados para pygame
COLOR_EMPTY = (0x00, 0x00, 0x00, 0xFF)  # fundo preto
COLOR_SAND  = (0xFF, 0xCC, 0x66, 0xFF)  # areia
COLOR_WATER = (0x66, 0xCC, 0xFF, 0xFF)  # água (azul claro)
COLOR_WALL  = (0x88, 0x88, 0x88, 0xFF)  # parede (cinza)

def material_color(m: int) -> Tuple[int, int, int, int]:
    """Retorna a cor RGBA do material (equivalente a material_color do C++)."""
    if m == SAND:
        return COLOR_SAND
    if m == WATER:
        return COLOR_WATER
    if m == WALL:
        return COLOR_WALL
    return COLOR_EMPTY  # EMPTY / padrão


# ==============================
# "simulation.h / simulation.cpp"
# ==============================
class Simulation:
    """Simulação CA com regras equivalentes ao simulation.cpp do C++/SDL2.

    - grid:     estado atual (mat IDs)
    - next_grid:próximo estado
    - inclusion:buffer opcional (não usado ativamente aqui, mantido para paridade)
    """
    def __init__(self, w: int, h: int):
        self.W = w
        self.H = h
        self.grid: List[int] = [EMPTY] * (w * h)
        self.next_grid: List[int] = [EMPTY] * (w * h)
        self.inclusion: List[int] = [0] * (w * h)

        # Config do pincel
        self.brush_radius: int = 4
        self.paint_material: int = SAND  # default

        random.seed()

    def idx(self, x: int, y: int) -> int:
        return y * self.W + x

    def set_brush_radius(self, r: int) -> None:
        """Ajusta o raio do pincel (com limites aplicados no main)."""
        self.brush_radius = r

    def set_paint_material(self, m: int) -> None:
        """Ajusta o material ativo de pintura."""
        self.paint_material = m

    def paint_at(self, gx: int, gy: int) -> None:
        """Pinta um círculo sólido de material na grade (não toca next_grid)."""
        r2 = self.brush_radius * self.brush_radius
        for dy in range(-self.brush_radius, self.brush_radius + 1):
            yy = gy + dy
            if yy < 0 or yy >= self.H:
                continue
            for dx in range(-self.brush_radius, self.brush_radius + 1):
                xx = gx + dx
                if xx < 0 or xx >= self.W:
                    continue
                if dx * dx + dy * dy <= r2:
                    self.grid[self.idx(xx, yy)] = int(self.paint_material)

    def step_once(self) -> None:
        """Executa uma iteração do autômato celular (bottom-up + aleatoriedade lateral)."""
        # 1) Copiamos o estado atual para o próximo
        self.next_grid[:] = self.grid[:]

        # 2) Varremos de baixo para cima (y decrescendo) para simular gravidade
        for y in range(self.H - 1, -1, -1):
            # Aleatoriedade para escolher ordem esquerda/direita e reduzir viés
            lr = (random.getrandbits(1) == 1)
            xs = range(self.W) if lr else range(self.W - 1, -1, -1)
            for x in xs:
                cell = self.grid[self.idx(x, y)]
                if cell == EMPTY or cell == WALL:
                    continue

                # ======= Regras da AREIA (SAND) =======
                if cell == SAND:
                    # Queda vertical
                    if y + 1 < self.H:
                        below = self.next_grid[self.idx(x, y + 1)]
                        if below == EMPTY:
                            self.next_grid[self.idx(x, y + 1)] = SAND
                            self.next_grid[self.idx(x, y)] = EMPTY
                            continue
                        elif below == WATER:
                            # Areia afunda na água
                            self.next_grid[self.idx(x, y + 1)] = SAND
                            self.next_grid[self.idx(x, y)] = WATER
                            continue

                    # Queda diagonal (direção aleatória primeiro)
                    dir_choice = -1 if (random.getrandbits(1) == 1) else 1
                    for i in range(2):
                        dx = dir_choice if i == 0 else -dir_choice
                        nx, ny = x + dx, y + 1
                        if 0 <= nx < self.W and ny < self.H:
                            target = self.next_grid[self.idx(nx, ny)]
                            if target == EMPTY:
                                self.next_grid[self.idx(nx, ny)] = SAND
                                self.next_grid[self.idx(x, y)] = EMPTY
                                break
                            elif target == WATER:
                                self.next_grid[self.idx(nx, ny)] = SAND
                                self.next_grid[self.idx(x, y)] = WATER
                                break

                # ======= Regras da ÁGUA (WATER) =======
                elif cell == WATER:
                    # Queda vertical
                    if y + 1 < self.H and self.next_grid[self.idx(x, y + 1)] == EMPTY:
                        self.next_grid[self.idx(x, y + 1)] = WATER
                        self.next_grid[self.idx(x, y)] = EMPTY
                        continue

                    # Queda diagonal
                    dir_choice = -1 if (random.getrandbits(1) == 1) else 1
                    moved = False
                    for i in range(2):
                        dx = dir_choice if i == 0 else -dir_choice
                        nx, ny = x + dx, y + 1
                        if 0 <= nx < self.W and ny < self.H:
                            if self.next_grid[self.idx(nx, ny)] == EMPTY:
                                self.next_grid[self.idx(nx, ny)] = WATER
                                self.next_grid[self.idx(x, y)] = EMPTY
                                moved = True
                                break
                    if moved:
                        continue

                    # Escoamento horizontal (até 2 células), mantendo caminho "livre"
                    dirs = [-1, 1]
                    if random.getrandbits(1):
                        dirs.reverse()

                    for dist in (1, 2):
                        for d in dirs:
                            nx = x + d * dist
                            if 0 <= nx < self.W and self.next_grid[self.idx(nx, y)] == EMPTY:
                                # Confere caminho livre entre x e nx (ignora água no trajeto)
                                clear = True
                                step = 1 if d > 0 else -1
                                for r in range(x + step, nx, step):
                                    val = self.next_grid[self.idx(r, y)]
                                    if val != EMPTY and val != WATER:
                                        clear = False
                                        break
                                if clear:
                                    self.next_grid[self.idx(nx, y)] = WATER
                                    self.next_grid[self.idx(x, y)] = EMPTY
                                    moved = True
                                    break
                        if moved:
                            break

        # 3) Confirma o próximo estado
        self.grid, self.next_grid = self.next_grid, self.grid


# ==============================
# "main.cpp" (equivalente)
# ==============================
# Parâmetros de grade/escala como no C++
GRID_W = 320
GRID_H = 180
SCALE  = 3   # cada célula -> 3x3 pixels
TARGET_FPS = 60
STEP_PER_FRAME = 2

# ---------- Utilitários de desenho (UI) ----------
def draw_filled_circle(surface, cx: int, cy: int, radius: int, color, alpha=255):
    """Desenha um círculo sólido (pré-visualização do pincel)."""
    # Usamos uma surface temporária para suportar alpha
    temp = pygame.Surface((radius * 2 + 2, pygame.SRCALPHA), pygame.SRCALPHA)
    pygame.draw.circle(temp, (*color[:3], alpha), (radius + 1, radius + 1), radius)
    surface.blit(temp, (cx - radius - 1, cy - radius - 1))

def draw_circle_outline(surface, cx: int, cy: int, radius: int, color, alpha=255, width=1):
    """Desenha circunferência do pincel (contorno)."""
    col = (*color[:3], alpha)
    pygame.draw.circle(surface, col, (cx, cy), radius, width)

# Sete segmentos simples para mostrar tamanho do pincel (0-99)
SEGMENTS = {
    0: (1,1,1,1,1,1,0), 1: (0,1,1,0,0,0,0), 2: (1,1,0,1,1,0,1),
    3: (1,1,1,1,0,0,1), 4: (0,1,1,0,0,1,1), 5: (1,0,1,1,0,1,1),
    6: (1,0,1,1,1,1,1), 7: (1,1,1,0,0,0,0), 8: (1,1,1,1,1,1,1),
    9: (1,1,1,1,0,1,1)
}

def draw_digit(surface, x: int, y: int, digit: int, size: int, color=(255,255,255)):
    """Desenha um dígito (0-9) no estilo 7 segmentos."""
    if digit < 0 or digit > 9:
        return
    w = size * 2
    h = size * 3
    seg = SEGMENTS[digit]
    # segmentos (aprox. ao layout do C++)
    rects = [
        pygame.Rect(x, y, w, size//2),                      # topo
        pygame.Rect(x + w - size//2, y, size//2, h//2),     # topo dir
        pygame.Rect(x + w - size//2, y + h//2, size//2, h//2), # baixo dir
        pygame.Rect(x, y + h - size//2, w, size//2),        # base
        pygame.Rect(x, y + h//2, size//2, h//2),            # baixo esq
        pygame.Rect(x, y, size//2, h//2),                   # topo esq
        pygame.Rect(x, y + h//2 - size//4, w, size//2)      # meio
    ]
    for on, r in zip(seg, rects):
        if on:
            pygame.draw.rect(surface, color, r)

def draw_number(surface, x: int, y: int, num: int, size: int, color=(255,255,255)):
    """Desenha número 0-99 com dois dígitos (ou um só)."""
    num = max(0, min(99, num))
    if num >= 10:
        draw_digit(surface, x, y, num // 10, size, color)
        draw_digit(surface, x + size * 3, y, num % 10, size, color)
    else:
        draw_digit(surface, x, y, num, size, color)


def main():
    pygame.init()
    pygame.display.set_caption("Physics Sim [1-Sand 2-Water 3-Wall 4-Erase C-Clear]")

    window_w = GRID_W * SCALE
    window_h = GRID_H * SCALE
    screen = pygame.display.set_mode((window_w, window_h))

    clock = pygame.time.Clock()

    sim = Simulation(GRID_W, GRID_H)

    # Textura: representaremos a grade como uma Surface do tamanho da grade,
    # depois escalamos para a janela (como no SDL_RenderCopy com dst)
    grid_surface = pygame.Surface((sim.W, sim.H), pygame.SRCALPHA)

    running = True
    mouse_left = False
    mouse_right = False

    # Material padrão
    sim.set_paint_material(SAND)

    # Chão inicial (última linha como WALL), como no C++
    for x in range(sim.W):
        sim.grid[sim.W * (sim.H - 1) + x] = WALL

    while running:
        # ===== Eventos =====
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    mouse_left = True
                elif event.button == 3:
                    mouse_right = True
            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    mouse_left = False
                elif event.button == 3:
                    mouse_right = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_1:
                    sim.set_paint_material(SAND)
                elif event.key == pygame.K_2:
                    sim.set_paint_material(WATER)
                elif event.key == pygame.K_3:
                    sim.set_paint_material(WALL)
                elif event.key == pygame.K_4:
                    sim.set_paint_material(EMPTY)
                elif event.key in (pygame.K_UP, pygame.K_EQUALS, pygame.K_PLUS):
                    sim.set_brush_radius(min(50, sim.brush_radius + 1))
                elif event.key in (pygame.K_DOWN, pygame.K_MINUS):
                    sim.set_brush_radius(max(1, sim.brush_radius - 1))
                elif event.key == pygame.K_c:
                    sim.grid[:] = [EMPTY] * (sim.W * sim.H)

        # ===== Pintura com o mouse =====
        mx, my = pygame.mouse.get_pos()
        gx, gy = mx // SCALE, my // SCALE

        if mouse_left:
            sim.paint_at(gx, gy)
        elif mouse_right:
            prev = sim.paint_material
            sim.set_paint_material(EMPTY)
            sim.paint_at(gx, gy)
            sim.set_paint_material(prev)

        # ===== Steps da simulação por frame =====
        for _ in range(STEP_PER_FRAME):
            sim.step_once()

        # ===== "upload_texture" equivalente: desenhar grade em grid_surface =====
        # Preenchemos pixel a pixel conforme a cor do material
        pxarray = pygame.PixelArray(grid_surface)
        # OBS: este loop é simples e legível; caso deseje máximo desempenho, pode usar numpy.
        for y in range(sim.H):
            base = y * sim.W
            for x in range(sim.W):
                m = sim.grid[base + x]
                r, g, b, a = material_color(m)
                pxarray[x, y] = grid_surface.map_rgb((r, g, b))
        del pxarray  # libera o lock da superfície

        # ===== Render =====
        screen.fill((0, 0, 0))
        # Escala a grade para o tamanho da janela
        scaled = pygame.transform.scale(grid_surface, (sim.W * SCALE, sim.H * SCALE))
        screen.blit(scaled, (0, 0))

        # Pré-visualização do pincel (cor atual com alpha 60)
        r, g, b, _ = material_color(sim.paint_material)
        brush_px = sim.brush_radius * SCALE
        draw_filled_circle(screen, mx, my, brush_px, (r, g, b), alpha=60)
        draw_circle_outline(screen, mx, my, brush_px, (255, 255, 255), alpha=200, width=1)
        draw_circle_outline(screen, mx, my, brush_px + 1, (0, 0, 0), alpha=200, width=1)

        # UI: caixa com tamanho do pincel
        ui_bg = pygame.Surface((60, 40), pygame.SRCALPHA)
        ui_bg.fill((0, 0, 0, 180))
        screen.blit(ui_bg, (10, 10))
        pygame.draw.rect(screen, (255, 255, 255), pygame.Rect(10, 10, 60, 40), 1)
        draw_number(screen, 20, 18, sim.brush_radius, 3, color=(255, 255, 255))

        # UI: indicador de cor do material atual
        ui_bg2 = pygame.Surface((80, 25), pygame.SRCALPHA)
        ui_bg2.fill((0, 0, 0, 180))
        screen.blit(ui_bg2, (10, 60))
        pygame.draw.rect(screen, (r, g, b), pygame.Rect(15, 65, 15, 15))

        pygame.display.flip()

        # ===== Timing =====
        clock.tick(TARGET_FPS)

    pygame.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
