#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
  RAMO DE FLORES ASCII ANIMADO  ✿
==============================================================================
  Un ramo hecho 100% con caracteres que:
    • se arma solo (los tallos crecen, el papel se envuelve, las rosas florecen)
    • se mece con el viento, las rosas "respiran" y brillan
    • suelta pétalos, tiene estrellas titilando y destellos
    • escribe un mensaje tipo máquina de escribir
    • reacciona al mouse (las flores se apartan) y suelta corazones al hacer clic

  INSTALAR:
      pip install pygame numpy
      pip install pillow            (solo si vas a exportar a GIF)

  USAR:
      python ramo_ascii.py
      python ramo_ascii.py --para "Mi Amor" --mensaje "Eres mi flor favorita" --firma "Yilder"
      python ramo_ascii.py --papel rosa
      python ramo_ascii.py --exportar ramo.gif --segundos 10 --escala 0.6
      python ramo_ascii.py --exportar frames/          (guarda PNGs para hacer video)

  CONTROLES:
      Mouse ........ las flores se apartan del cursor
      Clic ......... explosión de corazones
      ESPACIO ...... pausa
      R ............ reiniciar animación
      F ............ pantalla completa
      S ............ captura de pantalla (PNG)
      ESC .......... salir
==============================================================================
"""

import argparse
import math
import os
import random
import sys
import time

import numpy as np

# =============================================================================
#  CONFIGURACIÓN (puedes cambiar esto directo aquí o con argumentos)
# =============================================================================
PARA = "Para ti"
MENSAJE = "Si cada flor fuera un te quiero, este ramo nunca se acabaria."
FIRMA = ""                      # ej: "Yilder"  -> "hecho con amor por Yilder ♥"
PAPEL = "kraft"                 # kraft | rosa | negro | lila

W, H = 1280, 760                # tamaño del lienzo interno
CX, CY = 7, 9                   # separación de la cuadrícula de caracteres
FPS = 60
DURACION_ARMADO = 1.2           # segundos que tarda cada partícula en llegar
CENTRO_X = W // 2
PUNTA_Y = 640                   # punta del cono de papel
FONDO = (5, 5, 9)

RAMPA = ".:-=+*oO#%@"           # de menos a más "denso"

# Paletas (oscuro, base, claro) para las rosas
PALETAS = {
    "rojo":    ((70, 0, 12),   (215, 20, 48),  (255, 140, 150)),
    "rosa":    ((90, 10, 50),  (240, 90, 160), (255, 205, 230)),
    "amarillo": ((95, 60, 0),  (245, 200, 30), (255, 245, 170)),
    "naranja": ((100, 35, 0),  (250, 130, 30), (255, 210, 150)),
    "lila":    ((45, 15, 80),  (165, 95, 235), (230, 205, 255)),
    "coral":   ((95, 25, 20),  (250, 105, 90), (255, 200, 185)),
    "blanco":  ((90, 85, 95),  (225, 220, 230), (255, 255, 255)),
    "fucsia":  ((80, 0, 60),   (230, 30, 150), (255, 160, 220)),
}

PAPELES = {
    #          trasero (oscuro, base, claro)                 delantero (oscuro, base, claro)
    "kraft": (((55, 38, 22), (130, 92, 55), (190, 150, 100)),
              ((85, 60, 35), (185, 140, 90), (240, 205, 155))),
    "rosa":  (((70, 25, 45), (160, 70, 110), (220, 140, 175)),
              ((100, 40, 70), (225, 120, 165), (255, 200, 225))),
    "negro": (((15, 15, 18), (45, 45, 52), (95, 95, 105)),
              ((25, 25, 30), (75, 75, 85), (150, 150, 165))),
    "lila":  (((45, 25, 70), (110, 75, 160), (180, 150, 225)),
              ((65, 40, 100), (160, 120, 215), (225, 205, 255))),
}

VERDES = ((10, 45, 15), (40, 150, 60), (150, 230, 140))
LAZO = ((80, 0, 15), (210, 25, 60), (255, 150, 170))

# Tipos de partícula
T_NORMAL, T_ESTRELLA, T_FLOR = 0, 1, 2


# =============================================================================
#  UTILIDADES
# =============================================================================
def clamp(v, a=0.0, b=1.0):
    return a if v < a else b if v > b else v


def mezclar(c1, c2, t):
    return tuple(c1[i] + (c2[i] - c1[i]) * t for i in range(3))


def tono(paleta, t):
    """t=0 -> oscuro, t=0.5 -> base, t=1 -> claro"""
    oscuro, base, claro = paleta
    t = clamp(t)
    if t < 0.5:
        return mezclar(oscuro, base, t * 2)
    return mezclar(base, claro, (t - 0.5) * 2)


def char_por_tono(t, rampa=RAMPA):
    return rampa[int(clamp(t) * (len(rampa) - 1))]


# =============================================================================
#  CONTENEDOR DE PARTÍCULAS
# =============================================================================
class Particulas:
    CAMPOS = ("tx", "ty", "ch", "rgb", "capa", "retraso", "sx", "sy",
              "peso", "fase", "cx", "cy", "respira", "tipo")

    def __init__(self):
        self.d = {k: [] for k in self.CAMPOS}

    def add(self, x, y, ch, rgb, capa, retraso, inicio=None, peso=1.0,
            centro=None, respira=0.0, tipo=T_NORMAL):
        if inicio is None:
            ang = random.uniform(0, math.tau)
            dist = random.uniform(80, 420)
            inicio = (x + math.cos(ang) * dist, y + math.sin(ang) * dist)
        if centro is None:
            centro = (x, y)
        d = self.d
        d["tx"].append(x); d["ty"].append(y)
        d["ch"].append(ch); d["rgb"].append(rgb)
        d["capa"].append(capa); d["retraso"].append(retraso)
        d["sx"].append(inicio[0]); d["sy"].append(inicio[1])
        d["peso"].append(peso); d["fase"].append(random.uniform(0, math.tau))
        d["cx"].append(centro[0]); d["cy"].append(centro[1])
        d["respira"].append(respira); d["tipo"].append(tipo)

    def finalizar(self):
        """Ordena por capa (lo de atrás se dibuja primero) y pasa a numpy."""
        orden = sorted(range(len(self.d["tx"])), key=lambda i: self.d["capa"][i])
        out = {}
        for k in self.CAMPOS:
            col = [self.d[k][i] for i in orden]
            if k == "ch":
                out[k] = col
            else:
                out[k] = np.array(col, dtype=np.float32)
        return out


# =============================================================================
#  CONSTRUCCIÓN DEL RAMO (geometría procedural)
# =============================================================================
def construir_estrellas(p, cantidad=230):
    for _ in range(cantidad):
        x, y = random.uniform(0, W), random.uniform(0, H)
        ch = random.choice("..,'`+*")
        c = random.choice([(255, 255, 255), (255, 200, 220), (200, 210, 255), (255, 240, 200)])
        p.add(x, y, ch, c, capa=0, retraso=random.uniform(0, 2.5),
              inicio=(x, y), peso=0.0, tipo=T_ESTRELLA)


def construir_tallos(p):
    """Tallos que salen por debajo del lazo."""
    y0, y1 = PUNTA_Y - 15, PUNTA_Y + 40
    for k in range(-3, 4):
        y = y0
        while y <= y1:
            abre = 1 + (y - y0) / 110.0
            x = CENTRO_X + k * CX * 0.9 * abre + random.uniform(-1, 1)
            t = 0.35 + 0.45 * random.random()
            ch = "|" if y < y1 - CY else random.choice("/=\\")
            p.add(x, y, ch, tono(VERDES, t), capa=2,
                  retraso=(y1 - y) / (y1 - y0) * 0.6 + random.uniform(0, 0.1),
                  inicio=(x, H + 60), peso=1.0)
            y += CY


def ancho_cono(y, y_top, ancho_top, y_punta=PUNTA_Y, ancho_punta=28):
    f = clamp((y - y_top) / (y_punta - y_top))
    return ancho_top + (ancho_punta - ancho_top) * f


def construir_papel(p, papel):
    trasero, delantero = PAPELES.get(papel, PAPELES["kraft"])

    # ---- papel TRASERO: abanico grande detrás de las flores ----
    y_top = 205
    y = y_top
    while y <= PUNTA_Y:
        hw = ancho_cono(y, y_top, 330)
        x = CENTRO_X - hw
        while x <= CENTRO_X + hw:
            rel = (x - CENTRO_X) / hw
            # borde superior ondulado (volantes del papel)
            borde = y_top + 18 * abs(math.sin(rel * 4.5)) + 25 * abs(rel) ** 2
            if y >= borde:
                pliegue = 0.5 + 0.5 * math.sin(rel * 11 + 0.6)
                t = 0.25 + 0.55 * pliegue - 0.15 * abs(rel)
                if abs(rel) > 0.94 or y < borde + CY:
                    ch, t = ("\\" if rel < 0 else "/"), t + 0.25
                elif pliegue > 0.8:
                    ch = "|"
                else:
                    ch = random.choice(".:'") if t < 0.45 else ("\\" if rel < -0.2 else "/" if rel > 0.2 else ":")
                p.add(x, y, ch, tono(trasero, t), capa=1,
                      retraso=0.5 + (PUNTA_Y - y) / (PUNTA_Y - y_top) * 1.1 + random.uniform(0, 0.15),
                      inicio=(CENTRO_X + random.uniform(-30, 30), PUNTA_Y + random.uniform(0, 80)))
            x += CX
        y += CY

    # ---- papel DELANTERO: el cono que envuelve los tallos ----
    y_top = 455
    y = y_top - 15
    while y <= PUNTA_Y:
        hw = ancho_cono(y, y_top, 255)
        x = CENTRO_X - hw
        while x <= CENTRO_X + hw:
            rel = (x - CENTRO_X) / hw
            borde = y_top + 11 * math.sin((x - CENTRO_X) * 0.05)
            if y >= borde:
                pliegue = 0.5 + 0.5 * math.sin(rel * 8 - 0.4)
                t = 0.3 + 0.5 * pliegue + 0.1 * (1 - abs(rel))
                if y < borde + CY:
                    ch, t = "~", 0.95
                elif abs(rel) > 0.92:
                    ch, t = ("\\" if rel < 0 else "/"), 0.85
                elif pliegue > 0.82:
                    ch = "|"
                elif t < 0.4:
                    ch = random.choice(".:")
                else:
                    ch = "\\" if rel < -0.15 else "/" if rel > 0.15 else "|"
                p.add(x, y, ch, tono(delantero, t), capa=6,
                      retraso=0.4 + (PUNTA_Y - y) / (PUNTA_Y - y_top) * 1.0 + random.uniform(0, 0.15),
                      inicio=(CENTRO_X + random.uniform(-20, 20), PUNTA_Y + random.uniform(0, 60)))
            x += CX
        y += CY


def construir_hoja(p, bx, by, ang, largo, ancho, retraso):
    """Hoja con forma de lanza que sale desde (bx,by) en dirección ang."""
    ux, uy = math.cos(ang), math.sin(ang)
    vx, vy = -uy, ux
    pasos_u = int(largo / 5)
    for i in range(pasos_u + 1):
        u = i / pasos_u
        w = ancho * math.sin(math.pi * u ** 0.8)
        pasos_v = max(1, int(w / 4))
        for j in range(-pasos_v, pasos_v + 1):
            v = j / pasos_v if pasos_v else 0
            x = bx + ux * largo * u + vx * w * v
            y = by + uy * largo * u + vy * w * v
            # snap suave a la cuadrícula para el look ASCII
            x = round(x / CX) * CX + random.uniform(-0.6, 0.6)
            y = round(y / CY) * CY
            if abs(v) < 0.15:
                ch, t = ":", 0.85                              # nervio central
            else:
                ch = random.choice("/\\" if (v * uy) > 0 else "~-")
                t = 0.25 + 0.5 * (1 - abs(v)) + 0.2 * u
            p.add(x, y, ch, tono(VERDES, t), capa=3,
                  retraso=retraso + u * 0.5 + random.uniform(0, 0.1),
                  inicio=(bx, by), peso=1.0, tipo=T_FLOR, respira=0.0)


def construir_hojas(p):
    cx, cy = CENTRO_X, 400
    angs = [-172, -155, -140, -118, -97, -82, -62, -40, -25, -8, 190, -350]
    for k, a in enumerate(angs):
        ang = math.radians(a + random.uniform(-6, 6))
        dist = random.uniform(95, 125)
        bx, by = cx + math.cos(ang) * dist, cy + math.sin(ang) * dist * 0.8
        construir_hoja(p, bx, by, ang, random.uniform(110, 160),
                       random.uniform(13, 20), retraso=1.3 + k * 0.05)


def construir_rosa(p, cx, cy, R, paleta, retraso_base):
    """Rosa vista desde arriba: espiral de pétalos con sombreado."""
    pal = PALETAS[paleta]
    giro = random.uniform(0, math.tau)
    sentido = random.choice((-1, 1))
    y = -R
    while y <= R:
        x = -R
        while x <= R:
            px = x + random.uniform(-0.8, 0.8)
            r = math.hypot(px, y)
            th = math.atan2(y, px) * sentido + giro
            # contorno festoneado (5 pétalos externos)
            r_max = R * (0.86 + 0.14 * abs(math.cos(2.5 * th)))
            if r <= r_max:
                rn = r / R
                espiral = 0.5 + 0.5 * math.sin(th - rn * 15)       # el rizo del centro
                petalo = 0.5 + 0.5 * math.cos(5 * th + rn * 4)     # pétalos externos
                t = 0.55 * espiral + 0.25 * petalo + 0.3 * (1 - rn) - 0.12
                if r > r_max - CX * 1.3:
                    t = t * 0.55 + 0.05                              # borde oscuro
                if rn < 0.12:
                    t = 0.95                                          # brillo central
                t = clamp(t)
                p.add(cx + px, cy + y, char_por_tono(t), tono(pal, t), capa=5,
                      retraso=retraso_base + rn * 0.7 + random.uniform(0, 0.08),
                      inicio=(cx + random.uniform(-6, 6), cy + random.uniform(-6, 6)),
                      peso=1.0, centro=(cx, cy), respira=0.035, tipo=T_FLOR)
            x += CX
        y += CY


def construir_rosas(p):
    y0 = 300
    disposicion = [
        # (dx, dy, radio, paleta)        fila trasera
        (-185, -5, 50, "lila"), (-70, -55, 58, "amarillo"),
        (70, -55, 58, "rosa"), (185, -5, 50, "naranja"),
        # fila del medio
        (-125, 55, 60, "coral"), (0, 5, 68, "rojo"), (125, 55, 60, "fucsia"),
        # fila delantera
        (-55, 110, 54, "blanco"), (60, 112, 54, "rojo"),
    ]
    for i, (dx, dy, R, pal) in enumerate(disposicion):
        construir_rosa(p, CENTRO_X + dx, y0 + dy, R, pal, retraso_base=1.8 + i * 0.13)


def construir_nube(p):
    """Florecitas blancas (nube / baby's breath) alrededor del ramo."""
    cx, cy = CENTRO_X, 330
    for _ in range(85):
        ang = math.radians(random.uniform(-178, -2))
        rad = random.uniform(205, 265)
        bx = cx + math.cos(ang) * rad * 1.05
        by = cy + math.sin(ang) * rad * 0.75
        # tallito
        for s in range(3):
            f = s / 3
            p.add(bx + (cx - bx) * 0.08 * f, by + 8 + s * CY * 0.8, ":",
                  tono(VERDES, 0.55), capa=4, retraso=2.6 + random.uniform(0, 0.4),
                  inicio=(cx, cy), peso=1.0, tipo=T_FLOR)
        for _ in range(random.randint(3, 7)):
            x = bx + random.uniform(-11, 11)
            y = by + random.uniform(-8, 8)
            c = random.choice([(255, 255, 255), (255, 245, 230), (250, 230, 245)])
            p.add(x, y, random.choice("*o.°"), c, capa=4,
                  retraso=2.8 + random.uniform(0, 0.6), inicio=(cx, cy),
                  peso=1.0, centro=(bx, by), respira=0.05, tipo=T_FLOR)


def construir_lazo(p):
    cx, cy = CENTRO_X, PUNTA_Y - 38
    # dos lazos (orejas)
    for s in (-1, 1):
        ex, ey, rx, ry = cx + s * 40, cy - 4, 38, 20
        y = ey - ry
        while y <= ey + ry:
            x = ex - rx
            while x <= ex + rx:
                d = ((x - ex) / rx) ** 2 + ((y - ey) / ry) ** 2
                if d <= 1.0:
                    t = 0.35 + 0.6 * d if d > 0.35 else 0.25
                    ch = "@" if d > 0.7 else ("(" if s < 0 else ")") if d > 0.35 else "."
                    p.add(x, y, ch, tono(LAZO, t), capa=7,
                          retraso=3.3 + random.uniform(0, 0.3), inicio=(cx, cy))
                x += CX
            y += CY
    # nudo
    for y in range(int(cy - 12), int(cy + 13), CY):
        for x in range(int(cx - 12), int(cx + 13), CX):
            if (x - cx) ** 2 + (y - cy) ** 2 <= 150:
                p.add(x, y, "#", tono(LAZO, 0.8), capa=8, retraso=3.6, inicio=(cx, cy))
    # colitas
    for s in (-1, 1):
        for i in range(10):
            f = i / 9
            x = cx + s * (8 + 45 * f) + math.sin(f * 5) * 6
            y = cy + 10 + 75 * f
            for w in (0, s * CX):
                p.add(x + w, y, "\\" if s < 0 else "/", tono(LAZO, 0.4 + 0.4 * (1 - f)),
                      capa=7, retraso=3.4 + f * 0.4, inicio=(cx, cy))


def construir_ramo(papel):
    p = Particulas()
    construir_estrellas(p)
    construir_tallos(p)
    construir_papel(p, papel)
    construir_hojas(p)
    construir_nube(p)
    construir_rosas(p)
    construir_lazo(p)
    return p.finalizar()


# =============================================================================
#  EFECTOS SUELTOS (pétalos que caen, destellos, corazones)
# =============================================================================
class Efecto:
    __slots__ = ("x", "y", "vx", "vy", "ch", "rgb", "vida", "max_vida", "g", "fase")

    def __init__(self, x, y, vx, vy, ch, rgb, vida, g=0.0):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.ch, self.rgb = ch, rgb
        self.vida = self.max_vida = vida
        self.g = g
        self.fase = random.uniform(0, math.tau)


class Efectos:
    def __init__(self):
        self.lista = []
        self.acum_petalo = 0.0
        self.acum_brillo = 0.0

    def limpiar(self):
        self.lista.clear()

    def corazones(self, x, y, n=22):
        for _ in range(n):
            a = random.uniform(0, math.tau)
            v = random.uniform(60, 260)
            c = random.choice([(255, 60, 110), (255, 120, 170), (255, 30, 60), (255, 190, 210)])
            self.lista.append(Efecto(x, y, math.cos(a) * v, math.sin(a) * v - 80,
                                     "♥", c, random.uniform(1.2, 2.0), g=220))

    def actualizar(self, dt, t):
        if t > 4.5:
            self.acum_petalo += dt
            while self.acum_petalo > 0.16:
                self.acum_petalo -= 0.16
                pal = PALETAS[random.choice(list(PALETAS))]
                self.lista.append(Efecto(
                    CENTRO_X + random.uniform(-230, 230), random.uniform(250, 420),
                    random.uniform(-15, 15), random.uniform(20, 45),
                    random.choice(",'`*o"), pal[1], 30.0))
        if t > 3.0:
            self.acum_brillo += dt
            while self.acum_brillo > 0.07:
                self.acum_brillo -= 0.07
                a = random.uniform(0, math.tau)
                r = random.uniform(0, 300)
                self.lista.append(Efecto(
                    CENTRO_X + math.cos(a) * r * 1.1, 330 + math.sin(a) * r * 0.75,
                    0, -6, random.choice("+*.x"), (255, 250, 220), random.uniform(0.4, 0.9)))

        vivos = []
        for e in self.lista:
            e.vida -= dt
            e.vy += e.g * dt
            e.x += (e.vx + math.sin(t * 2 + e.fase) * 18 * (e.g == 0)) * dt
            e.y += e.vy * dt
            if e.vida > 0 and -50 < e.y < H + 30:
                vivos.append(e)
        self.lista = vivos


# =============================================================================
#  ANIMACIÓN / RENDER
# =============================================================================
class Animacion:
    def __init__(self, pygame, datos, para, mensaje, firma):
        self.pg = pygame
        self.d = datos
        self.n = len(datos["ch"])
        self.para = para
        self.mensaje = mensaje
        self.firma = firma
        self.efectos = Efectos()
        self.desp = np.zeros((self.n, 2), dtype=np.float32)   # empuje del mouse
        self.cache = {}

        nombres = "dejavusansmono,consolas,menlo,couriernew,liberationmono,monospace"
        self.fuente = pygame.font.SysFont(nombres, 11, bold=True)
        self.fuente_titulo = pygame.font.SysFont(nombres, 22, bold=True)
        self.fuente_msg = pygame.font.SysFont(nombres, 17, bold=True)
        self.fuente_firma = pygame.font.SysFont(nombres, 13)
        gw, gh = self.fuente.size("@")
        self.off = (gw / 2, gh / 2)
        self.vineta = self._crear_vineta()

    # --- viñeta oscura en los bordes (le da look cinematográfico) ---
    def _crear_vineta(self):
        pg = self.pg
        s = pg.Surface((W, H), pg.SRCALPHA)
        yy, xx = np.mgrid[0:H, 0:W]
        dx = (xx - W / 2) / (W / 2)
        dy = (yy - H / 2) / (H / 2)
        a = np.clip((np.sqrt(dx ** 2 + dy ** 2) - 0.65) * 230, 0, 200).astype(np.uint8)
        s.fill((0, 0, 0, 255))
        alpha = pg.surfarray.pixels_alpha(s)
        alpha[:, :] = a.T
        del alpha
        return s

    def glifo(self, ch, r, g, b, fuente=None):
        fuente = fuente or self.fuente
        key = (ch, r, g, b, id(fuente))
        s = self.cache.get(key)
        if s is None:
            if len(self.cache) > 80000:
                self.cache.clear()
            s = fuente.render(ch, True, (r, g, b))
            self.cache[key] = s
        return s

    def dibujar(self, lienzo, t, mouse=None):
        pg, d = self.pg, self.d
        lienzo.fill(FONDO)

        # ---------- armado (ease-out cúbico) ----------
        prog = np.clip((t - d["retraso"]) / DURACION_ARMADO, 0, 1)
        e = 1 - (1 - prog) ** 3
        x = d["sx"] + (d["tx"] - d["sx"]) * e
        y = d["sy"] + (d["ty"] - d["sy"]) * e

        # ---------- respiración de las rosas ----------
        esf = 1 + d["respira"] * np.sin(t * 1.6 + d["cx"] * 0.01)
        x = d["cx"] + (x - d["cx"]) * esf
        y = d["cy"] + (y - d["cy"]) * esf

        # ---------- aleteo suave de flores/hojas ----------
        flor = d["tipo"] == T_FLOR
        x = x + flor * np.sin(t * 2.1 + d["fase"]) * 0.9
        y = y + flor * np.cos(t * 1.7 + d["fase"]) * 0.6

        # ---------- viento: el ramo se mece desde el tallo ----------
        entra = clamp((t - 3.5) / 2.5)
        ang = (0.024 * math.sin(t * 0.8) + 0.008 * math.sin(t * 1.9 + 1.0)) * entra
        altura = np.clip((PUNTA_Y - d["ty"]) / 450, 0, 1)
        a = ang * d["peso"] * (1 + 0.8 * altura)
        piv_x, piv_y = CENTRO_X, H - 20
        dx, dy = x - piv_x, y - piv_y
        x = x - dy * a
        y = y + dx * a * 0.4

        # ---------- el mouse aparta las partículas ----------
        obj = np.zeros_like(self.desp)
        if mouse is not None:
            mx, my = mouse
            vx, vy = x - mx, y - my
            dist = np.sqrt(vx * vx + vy * vy) + 0.001
            fuerza = np.clip((95 - dist) / 95, 0, 1) ** 2 * 32 * d["peso"]
            obj[:, 0] = vx / dist * fuerza
            obj[:, 1] = vy / dist * fuerza
        self.desp += (obj - self.desp) * 0.12
        x = x + self.desp[:, 0]
        y = y + self.desp[:, 1]

        # ---------- brillo ----------
        brillo = np.ones(self.n, dtype=np.float32)
        brillo = np.where(flor, 0.88 + 0.12 * np.sin(t * 2.0 + d["fase"]), brillo)
        est = d["tipo"] == T_ESTRELLA
        tw = 0.5 + 0.5 * np.sin(t * (1.2 + d["fase"] % 2.0) + d["fase"])
        brillo = np.where(est, 0.2 + 0.8 * tw ** 3, brillo)
        # ola de luz que recorre el ramo cada cierto tiempo
        if t > 4.5:
            ola_x = ((t - 4.5) * 260) % 2600 - 400
            brillo = brillo + (~est) * 0.45 * np.exp(-((x - ola_x) / 45.0) ** 2)

        alfa = np.sqrt(prog)
        col = d["rgb"] * (brillo * alfa)[:, None]
        q = (np.clip(col, 0, 255) // 6 * 6).astype(np.int32)

        visibles = np.nonzero(alfa > 0.02)[0]
        xi = (x - self.off[0]).astype(np.int32)
        yi = (y - self.off[1]).astype(np.int32)
        ch = d["ch"]
        glifo = self.glifo
        lote = [(glifo(ch[i], q[i, 0], q[i, 1], q[i, 2]), (xi[i], yi[i])) for i in visibles]
        lienzo.blits(lote, doreturn=False)

        # ---------- efectos ----------
        for ef in self.efectos.lista:
            f = clamp(ef.vida / ef.max_vida * 2)
            r, g, b = (int(c * f) // 6 * 6 for c in ef.rgb)
            lienzo.blit(glifo(ef.ch, r, g, b), (ef.x - self.off[0], ef.y - self.off[1]))

        self._textos(lienzo, t)
        lienzo.blit(self.vineta, (0, 0))

    def _texto_espaciado(self, lienzo, texto, fuente, cy, color, espacio=4):
        anchos = [fuente.size(c)[0] + espacio for c in texto]
        x = CENTRO_X - sum(anchos) / 2
        for c, w in zip(texto, anchos):
            r, g, b = (int(v) // 6 * 6 for v in color)
            s = self.glifo(c, r, g, b, fuente)
            lienzo.blit(s, (x, cy - s.get_height() / 2))
            x += w

    def _textos(self, lienzo, t):
        # título arriba
        f = clamp((t - 3.8) / 1.2)
        if f > 0:
            pulso = 0.8 + 0.2 * math.sin(t * 2.5)
            col = tuple(c * f * pulso for c in (255, 110, 160))
            self._texto_espaciado(lienzo, f"♥  {self.para.upper()}  ♥", self.fuente_titulo, 42, col, 6)

        # mensaje con efecto máquina de escribir
        inicio = 4.6
        if t > inicio:
            n = int((t - inicio) * 20)
            visible = self.mensaje[:n]
            cursor = "_" if (n < len(self.mensaje) or int(t * 2) % 2 == 0) else " "
            self._texto_espaciado(lienzo, visible + cursor, self.fuente_msg, H - 62,
                                  (255, 225, 235), 1)
            fin = inicio + len(self.mensaje) / 20
            if self.firma and t > fin + 0.4:
                f2 = clamp((t - fin - 0.4) / 1.5)
                self._texto_espaciado(lienzo, f"hecho con amor por {self.firma} ♥",
                                      self.fuente_firma, H - 34,
                                      tuple(c * f2 for c in (200, 120, 150)), 1)


# =============================================================================
#  PROGRAMA PRINCIPAL
# =============================================================================
def argumentos():
    ap = argparse.ArgumentParser(description="Ramo de flores ASCII animado")
    ap.add_argument("--para", default=PARA, help="texto del título")
    ap.add_argument("--mensaje", default=MENSAJE, help="mensaje de abajo")
    ap.add_argument("--firma", default=FIRMA, help="tu nombre (opcional)")
    ap.add_argument("--papel", default=PAPEL, choices=list(PAPELES), help="color del papel")
    ap.add_argument("--semilla", type=int, default=None, help="semilla para que salga igual siempre")
    ap.add_argument("--exportar", default=None, help="archivo .gif o carpeta/ para PNGs")
    ap.add_argument("--segundos", type=float, default=12.0, help="duración al exportar")
    ap.add_argument("--fps", type=int, default=24, help="fps al exportar")
    ap.add_argument("--escala", type=float, default=1.0, help="escala al exportar (ej 0.6)")
    return ap.parse_args()


def exportar(pygame, anim, lienzo, args):
    total = int(args.segundos * args.fps)
    tw, th = int(W * args.escala), int(H * args.escala)
    es_gif = args.exportar.lower().endswith(".gif")
    frames = []
    if not es_gif:
        os.makedirs(args.exportar, exist_ok=True)
    for i in range(total):
        t = i / args.fps
        anim.efectos.actualizar(1 / args.fps, t)
        anim.dibujar(lienzo, t)
        img = lienzo if args.escala == 1 else pygame.transform.smoothscale(lienzo, (tw, th))
        if es_gif:
            from PIL import Image
            raw = pygame.image.tobytes(img, "RGB")
            frames.append(Image.frombytes("RGB", (tw, th), raw).quantize(colors=128))
        else:
            pygame.image.save(img, os.path.join(args.exportar, f"frame_{i:05d}.png"))
        print(f"\rExportando {i + 1}/{total}", end="", flush=True)
    print()
    if es_gif:
        frames[0].save(args.exportar, save_all=True, append_images=frames[1:],
                       duration=int(1000 / args.fps), loop=0, optimize=True)
    print(f"Listo -> {args.exportar}")


def main():
    args = argumentos()
    if args.semilla is not None:
        random.seed(args.semilla)
    if args.exportar:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

    try:
        import pygame
    except ImportError:
        sys.exit("Falta pygame. Instálalo con:  pip install pygame numpy")

    pygame.init()
    print("Construyendo el ramo...")
    datos = construir_ramo(args.papel)
    print(f"{len(datos['ch'])} caracteres listos.")

    lienzo = pygame.Surface((W, H))
    if args.exportar:
        pygame.display.set_mode((1, 1))
        anim = Animacion(pygame, datos, args.para, args.mensaje, args.firma)
        exportar(pygame, anim, lienzo, args)
        return

    pantalla = pygame.display.set_mode((W, H), pygame.RESIZABLE)
    pygame.display.set_caption("Ramo de flores ✿")
    anim = Animacion(pygame, datos, args.para, args.mensaje, args.firma)
    reloj = pygame.time.Clock()
    t, pausa, completa = 0.0, False, False

    while True:
        dt = reloj.tick(FPS) / 1000.0
        sw, sh = pantalla.get_size()
        esc = min(sw / W, sh / H)
        ox, oy = (sw - W * esc) / 2, (sh - H * esc) / 2

        def a_lienzo(pos):
            return ((pos[0] - ox) / esc, (pos[1] - oy) / esc)

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT or (ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE):
                pygame.quit()
                return
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_SPACE:
                    pausa = not pausa
                elif ev.key == pygame.K_r:
                    t = 0.0
                    anim.efectos.limpiar()
                elif ev.key == pygame.K_f:
                    completa = not completa
                    pantalla = pygame.display.set_mode(
                        (0, 0) if completa else (W, H),
                        pygame.FULLSCREEN if completa else pygame.RESIZABLE)
                elif ev.key == pygame.K_s:
                    nombre = time.strftime("ramo_%Y%m%d_%H%M%S.png")
                    pygame.image.save(lienzo, nombre)
                    print("Captura guardada:", nombre)
            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                anim.efectos.corazones(*a_lienzo(ev.pos))

        if not pausa:
            t += dt
            anim.efectos.actualizar(dt, t)

        mouse = a_lienzo(pygame.mouse.get_pos()) if pygame.mouse.get_focused() else None
        anim.dibujar(lienzo, t, mouse)

        pantalla.fill((0, 0, 0))
        if esc == 1:
            pantalla.blit(lienzo, (0, 0))
        else:
            pantalla.blit(pygame.transform.smoothscale(lienzo, (int(W * esc), int(H * esc))), (ox, oy))
        pygame.display.flip()


if __name__ == "__main__":
    main()