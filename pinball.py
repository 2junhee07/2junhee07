import json
import math
import os
import random
import sys
import urllib.request
from datetime import date

W, H, G = 1200, 400, 760
L, R, LANE, T = 24, 896, 866, 16
SUB, FPS = 600, 60
FLEN = 78
SANS = '-apple-system,BlinkMacSystemFont,&quot;Segoe UI&quot;,&quot;Helvetica Neue&quot;,Arial,sans-serif'
MONO = 'ui-monospace,SFMono-Regular,Menlo,Consolas,monospace'

TIERS = [
    dict(v=1, name='Silver', r=7, c=('#ffffff', '#dfe5ec', '#8a95a3', '#2a3038'), glow='#cfd8e3', m=1),
    dict(v=10, name='Gold', r=8, c=('#fffbe0', '#ffd23f', '#c98a00', '#4d3300'), glow='#ffd23f', m=2),
    dict(v=100, name='Ruby', r=8.5, c=('#ffe1ea', '#ff3d7f', '#a3003c', '#3d0016'), glow='#ff3d7f', m=5),
    dict(v=1000, name='Diamond', r=9, c=('#ffffff', '#9ff3ff', '#3b6cf0', '#10205a'), glow='#7fe7ff', m=10),
]

SEGS = []


def seg(ax, ay, bx, by, e=0.55, rad=0):
    SEGS.append((ax, ay, bx, by, e, rad))


def arc(cx, cy, r, a0, a1, n, e=0.55):
    p = None
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        q = (cx + r * math.cos(a), cy + r * math.sin(a))
        if p:
            seg(*p, *q, e)
        p = q


arc(84, 76, 60, math.pi, 1.5 * math.pi, 16)
seg(84, T, 836, T)
arc(836, 76, 60, 1.5 * math.pi, 2 * math.pi, 16, 0.8)
seg(R, 76, R, 392, 0.3)
seg(LANE, 392, R, 392, 0.1)
seg(LANE, 130, LANE, 392)
seg(L, 76, L, 262)
seg(L, 262, 354, 338, 0.3)
seg(LANE, 262, 532, 338, 0.3)
LANE_X = [370, 420, 470, 520]
for _x in LANE_X:
    seg(_x, 40, _x, 76, 0.4, 5)
LANES = [((LANE_X[i] + LANE_X[i + 1]) / 2, ch) for i, ch in enumerate('GIT')]
BUMPERS = [(305, 132, 24, '#ff4fa3'), (445, 118, 24, '#2fd3ff'), (585, 132, 24, '#ffd23f'),
           (445, 190, 20, '#9b7bff'), (165, 200, 20, '#2fd3ff'), (725, 200, 20, '#ff4fa3')]
POSTS = [(352, 346, 8), (534, 346, 8), (240, 262, 6), (640, 262, 6)]
FLIPPERS = [(352, 346, 0.52, -0.45), (534, 346, math.pi - 0.52, math.pi + 0.45)]

CELL = 32
GRID = {}
for _ax, _ay, _bx, _by, _e, _rad in SEGS:
    _m = _rad + 10
    _s = (_ax, _ay, _bx - _ax, _by - _ay, (_bx - _ax) ** 2 + (_by - _ay) ** 2, _e, _rad)
    for _cx in range(int((min(_ax, _bx) - _m) // CELL), int((max(_ax, _bx) + _m) // CELL) + 1):
        for _cy in range(int((min(_ay, _by) - _m) // CELL), int((max(_ay, _by) + _m) // CELL) + 1):
            GRID.setdefault((_cx, _cy), []).append(_s)

FONT = {
    '0': '01110100011001110101110011000101110', '1': '00100011000010000100001000010001110',
    '2': '01110100010000100010001000100011111', '3': '11110000010000101110000010000111110',
    '4': '00010001100101010010111110001000010', '5': '11111100001111000001000011000101110',
    '6': '00110010001000011110100011000101110', '7': '11111000010001000100010000100001000',
    '8': '01110100011000101110100011000101110', '9': '01110100011000101111000010001001100',
    'C': '01110100011000010000100001000101110', 'O': '01110100011000110001100011000101110',
    'M': '10001110111010110101100011000110001', 'I': '01110001000010000100001000010001110',
    'T': '11111001000010000100001000010000100', 'R': '11110100011000111110101001001010001',
    'E': '11111100001000011110100001000011111', 'S': '01111100001000001110000010000111110',
}


class Ball:
    __slots__ = ('t', 'r', 'x', 'y', 'vx', 'vy', 'counted', 'on')

    def __init__(self, t):
        self.t, self.r = t, t['r']
        self.x, self.y, self.vx, self.vy = 881.0, 380.0, 0.0, 0.0
        self.counted = self.on = False


def collide_seg(b, s):
    ax, ay, dx, dy, l2, e, rad = s
    u = ((b.x - ax) * dx + (b.y - ay) * dy) / l2
    u = 0.0 if u < 0 else 1.0 if u > 1 else u
    qx, qy = ax + u * dx, ay + u * dy
    nx, ny = b.x - qx, b.y - qy
    d, rr = math.hypot(nx, ny), b.r + rad
    if d >= rr or d == 0:
        return
    nx, ny = nx / d, ny / d
    b.x, b.y = qx + nx * rr, qy + ny * rr
    vn = b.vx * nx + b.vy * ny
    if vn < 0:
        b.vx -= (1 + e) * vn * nx
        b.vy -= (1 + e) * vn * ny
        if vn < -40:
            b.vx *= 0.98
            b.vy *= 0.98


def collide_circle(b, cx, cy, cr, kick, e):
    nx, ny = b.x - cx, b.y - cy
    d, m = math.hypot(nx, ny), cr + b.r
    if d >= m or d == 0:
        return False
    nx, ny = nx / d, ny / d
    b.x, b.y = cx + nx * m, cy + ny * m
    vn = b.vx * nx + b.vy * ny
    if vn < 0:
        b.vx -= (1 + e) * vn * nx
        b.vy -= (1 + e) * vn * ny
    if kick:
        vn2 = b.vx * nx + b.vy * ny
        if vn2 < kick:
            b.vx += (kick - vn2) * nx
            b.vy += (kick - vn2) * ny
    return True


def simulate(n, rng):
    digits = [n % 10, n // 10 % 10, n // 100 % 10, n // 1000]
    allb = [Ball(TIERS[i]) for i, d in enumerate(digits) for _ in range(d)]
    queue, balls = list(allb), []
    fl = [dict(px=px, py=py, rest=rest, up=up, a=rest, w=0.0, hold=0.0, cool=0.0) for px, py, rest, up in FLIPPERS]
    flash, lit = [0.0] * len(BUMPERS), [False] * len(LANES)
    rec = dict(t=[], ball=[[] for _ in allb], fl=[[] for _ in fl], flash=[[] for _ in BUMPERS],
               lane=[[] for _ in LANES], score=[], commits=[], pops=[])
    last = [(881.0, 380.0)] * len(allb)
    play_end = max(12.0, 0.4 + len(allb) * 0.3 + 8)
    dt, launch_t, bonus, score, shown, disp = 1 / SUB, 0.4, 0.0, 0, 0, 0.0
    end, i = None, 0

    def add(v, x=None, y=None, label=''):
        nonlocal score
        score += v
        if x is not None:
            rec['pops'].append((i / SUB, (label + ' ' if label else '') + '+' + str(v), x, y))

    while True:
        t = i / SUB
        if i % (SUB // FPS) == 0:
            disp += (shown - disp) * 0.12
            if abs(shown - disp) < 0.5:
                disp = shown
            rec['t'].append(t)
            for k, b in enumerate(allb):
                if b.on:
                    last[k] = (b.x, b.y)
                rec['ball'][k].append((b.on, *last[k]))
            for k, f in enumerate(fl):
                rec['fl'][k].append((math.degrees(f['a']),))
            for k in range(len(BUMPERS)):
                rec['flash'][k].append((min(1.0, flash[k] * 2),))
            blink = bonus > 0 and int(bonus * 8) % 2
            for k in range(len(LANES)):
                rec['lane'][k].append(lit[k] and not blink)
            rec['score'].append(score)
            rec['commits'].append(round(disp))
            if end is not None and t >= end + 1.2:
                break
        playing = t < play_end
        if end is None and not playing and ((not balls and not queue) or t > play_end + 12):
            end = t
            lit = [False] * len(LANES)
        i += 1

        launch_t -= dt
        if launch_t <= 0 and queue and not any(b.x > LANE and b.y > 330 for b in balls):
            b = queue.pop(0)
            b.x, b.y, b.vx, b.vy = 881.0, 380.0, 0.0, -(800 + rng.random() * 140)
            if not b.counted:
                b.counted = True
                shown += b.t['v']
            b.on = True
            balls.append(b)
            launch_t = 0.3

        for f in fl:
            f['cool'] -= dt
            f['hold'] -= dt
            tx = f['px'] + FLEN * math.cos(f['a'])
            x0, x1 = min(f['px'], tx) - 6, max(f['px'], tx) + 6
            if playing and f['cool'] <= 0 and any(
                    x0 < b.x < x1 and f['py'] - 46 < b.y < f['py'] + 42 and b.vy > -60 for b in balls) \
                    and rng.random() < 0.9:
                f['hold'], f['cool'] = 0.2, 0.38
            goal, sp = (f['up'], 24) if f['hold'] > 0 else (f['rest'], 13)
            prev, da = f['a'], goal - f['a']
            f['a'] += math.copysign(min(abs(da), sp * dt), da)
            f['w'] = (f['a'] - prev) / dt

        for b in balls:
            b.vy += G * dt
            b.x += b.vx * dt
            b.y += b.vy * dt
            for s in GRID.get((int(b.x // CELL), int(b.y // CELL)), ()):
                collide_seg(b, s)
            for k, (bx, by, br, _) in enumerate(BUMPERS):
                if collide_circle(b, bx, by, br, 540, 0.6):
                    if flash[k] < 0.6:
                        add(100 * b.t['m'], bx, by - br - 8)
                    flash[k] = 1.0
            for px, py, pr in POSTS:
                collide_circle(b, px, py, pr, 0, 0.5)
            for f in fl:
                ca, sa = math.cos(f['a']), math.sin(f['a'])
                dx, dy = FLEN * ca, FLEN * sa
                u = ((b.x - f['px']) * dx + (b.y - f['py']) * dy) / (FLEN * FLEN)
                u = 0.0 if u < 0 else 1.0 if u > 1 else u
                qx, qy = f['px'] + u * dx, f['py'] + u * dy
                nx, ny = b.x - qx, b.y - qy
                d, m = math.hypot(nx, ny), b.r + 8 - 3 * u
                if d >= m or d == 0:
                    continue
                nx, ny = nx / d, ny / d
                b.x, b.y = qx + nx * m, qy + ny * m
                cvx, cvy = -f['w'] * (qy - f['py']), f['w'] * (qx - f['px'])
                vn = (b.vx - cvx) * nx + (b.vy - cvy) * ny
                if vn < 0:
                    b.vx -= 1.6 * vn * nx
                    b.vy -= 1.6 * vn * ny
                    if vn < -150:
                        add(10 * b.t['m'])
            if bonus <= 0 and end is None and 40 < b.y < 76:
                for k, (lx, _) in enumerate(LANES):
                    if not lit[k] and abs(b.x - lx) < 18:
                        lit[k] = True
                        add(500 * b.t['m'], lx, 98)
                        if all(lit):
                            bonus = 1.4
                            add(5000 * b.t['m'], 445, 150, 'GIT BONUS')
            sp = math.hypot(b.vx, b.vy)
            if sp > 1500:
                b.vx *= 1500 / sp
                b.vy *= 1500 / sp

        balls.sort(key=lambda b: b.x)
        for a_i, a in enumerate(balls):
            for c in balls[a_i + 1:]:
                if c.x - a.x > 20:
                    break
                nx, ny = c.x - a.x, c.y - a.y
                d, m = math.hypot(nx, ny), a.r + c.r
                if d >= m or d == 0:
                    continue
                nx, ny = nx / d, ny / d
                o = (m - d) / 2
                a.x -= nx * o
                a.y -= ny * o
                c.x += nx * o
                c.y += ny * o
                vn = (c.vx - a.vx) * nx + (c.vy - a.vy) * ny
                if vn < 0:
                    k = -0.92 * vn
                    a.vx -= k * nx
                    a.vy -= k * ny
                    c.vx += k * nx
                    c.vy += k * ny

        for b in list(balls):
            if b.y > H + 30:
                balls.remove(b)
                b.on = False
                if playing:
                    queue.append(b)
            elif b.x > LANE and b.y > 368 and abs(b.vy) < 40:
                balls.remove(b)
                b.on = False
                queue.insert(0, b)
        flash = [max(0.0, v - dt * 4) for v in flash]
        if bonus > 0:
            bonus -= dt
            if bonus <= 0:
                lit = [False] * len(LANES)
    return rec, len(allb)


def simplify(ts, vals, tol):
    n = len(ts)
    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        ta, va, vb = ts[a], vals[a], vals[b]
        span = ts[b] - ta
        worst, wi = tol, -1
        for i in range(a + 1, b):
            f = (ts[i] - ta) / span
            err = max(abs(va[k] + (vb[k] - va[k]) * f - vals[i][k]) for k in range(len(va)))
            if err > worst:
                worst, wi = err, i
        if wi >= 0:
            keep[wi] = True
            stack += [(a, wi), (wi, b)]
    return [i for i in range(n) if keep[i]]


def num(x, d=1):
    s = f'{x:.{d}f}'.rstrip('0').rstrip('.')
    return '0' if s in ('', '-0') else s


def render(n, user):
    rec, nballs = simulate(n, random.Random(n))
    ts = rec['t']
    D = ts[-1]
    A = f'dur="{num(D, 4)}s" repeatCount="indefinite"'

    def kt(t):
        return num(t / D, 4)

    def lin(attr, tt, vals, tol, fmt):
        idx = simplify(tt, vals, tol)
        return (f'<animate attributeName="{attr}" values="{";".join(fmt(vals[i]) for i in idx)}" '
                f'keyTimes="{";".join(kt(tt[i]) for i in idx)}" {A}/>')

    def disc(attr, vals, on='1', off='0'):
        ch = [0] + [i for i in range(1, len(vals)) if vals[i] != vals[i - 1]]
        return (f'<animate attributeName="{attr}" calcMode="discrete" '
                f'values="{";".join(on if vals[i] else off for i in ch)}" '
                f'keyTimes="{";".join(kt(ts[i]) for i in ch)}" {A}/>')

    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
         f'<style>.s{{font-family:{SANS}}}.m{{font-family:{MONO}}}</style><defs>',
         '<linearGradient id="pf" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#131d33"/>'
         '<stop offset="1" stop-color="#0a0f1c"/></linearGradient>',
         '<linearGradient id="lf" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2f81f7" stop-opacity=".22"/>'
         '<stop offset="1" stop-color="#2f81f7" stop-opacity="0"/></linearGradient>',
         '<linearGradient id="cr" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#8b949e"/>'
         '<stop offset=".4" stop-color="#f0f6fc"/><stop offset="1" stop-color="#6e7681"/></linearGradient>',
         '<pattern id="dots" patternUnits="userSpaceOnUse" x="19" y="11" width="22" height="22">'
         '<circle cx="11" cy="11" r="1" fill="#7896dc" fill-opacity=".08"/></pattern>',
         '<filter id="gl" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="4"/></filter>',
         '<filter id="gs" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2"/></filter>',
         '<filter id="dg" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="1.4" result="b"/>'
         '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>',
         '<clipPath id="cp"><path id="pfp" d="M24 392V76A60 60 0 0 1 84 16H836A60 60 0 0 1 896 76V392Z"/></clipPath>']
    for i, t in enumerate(TIERS):
        c = t['c']
        o.append(f'<radialGradient id="s{i}" cx=".5" cy=".5" r=".5" fx=".325" fy=".3" fr=".05">'
                 f'<stop offset="0" stop-color="{c[0]}"/><stop offset=".35" stop-color="{c[1]}"/>'
                 f'<stop offset=".85" stop-color="{c[2]}"/><stop offset="1" stop-color="{c[3]}"/></radialGradient>'
                 f'<radialGradient id="h{i}"><stop offset=".35" stop-color="{t["glow"]}" stop-opacity="{".35" if i == 0 else ".6"}"/>'
                 f'<stop offset="1" stop-color="{t["glow"]}" stop-opacity="0"/></radialGradient>')
        r = t['r']
        o.append(f'<g id="b{i}"><circle r="{num(r * (1.7 if i == 0 else 2.3))}" fill="url(#h{i})"/>'
                 f'<circle r="{r}" fill="url(#s{i})"/>'
                 f'<circle cx="{num(-r * .38)}" cy="{num(-r * .42)}" r="{num(r * .22)}" fill="#fff" fill-opacity=".9"/></g>')
    for k, (bx, by, br, col) in enumerate(BUMPERS):
        o.append(f'<radialGradient id="k{k}" gradientUnits="userSpaceOnUse" cx="{bx}" cy="{by}" r="{num(br * .55)}" '
                 f'fx="{bx - 4}" fy="{by - 5}" fr="1"><stop offset="0" stop-color="#fff"/>'
                 f'<stop offset="1" stop-color="{col}"/></radialGradient>')
    for pid, col in (('lo', '#ff9a1f'), ('lg', '#39d353')):
        o.append(f'<pattern id="{pid}" patternUnits="userSpaceOnUse" width="3" height="3">'
                 f'<circle cx="1.5" cy="1.5" r="1.35" fill="{col}"/></pattern>')
    for pid, col, y0 in (('oo', '#2a1606', 28), ('og', '#0b2213', 152)):
        o.append(f'<pattern id="{pid}" patternUnits="userSpaceOnUse" x="924" y="{y0}" width="3" height="3">'
                 f'<circle cx="1.5" cy="1.5" r=".9" fill="{col}"/></pattern>')
    for ch, bits in FONT.items():
        for sc in (1, 2):
            rects = []
            for y in range(7):
                x = 0
                while x < 5:
                    if bits[y * 5 + x] == '1':
                        x2 = x
                        while x2 < 5 and bits[y * 5 + x2] == '1':
                            x2 += 1
                        rects.append(f'<rect x="{x * 3 * sc}" y="{y * 3 * sc}" width="{(x2 - x) * 3 * sc}" height="{3 * sc}"/>')
                        x = x2
                    else:
                        x += 1
            o.append(f'<g id="g{ch}{sc}">{"".join(rects)}</g>')
    o.append('</defs>')

    o.append('<rect width="1200" height="400" rx="14" fill="#0d1117"/>')
    o.append('<g clip-path="url(#cp)"><use href="#pfp" fill="url(#pf)"/><rect width="1200" height="400" fill="url(#dots)"/>'
             f'<text x="445" y="262" text-anchor="middle" class="s" font-size="64" font-weight="900" fill="none" '
             f'stroke="#2f81f7" stroke-opacity=".22" stroke-width="2">{user.upper()}</text>'
             '<text x="445" y="288" text-anchor="middle" class="m" font-size="13" font-weight="700" '
             'fill="#8b949e" fill-opacity=".45">EVERY COMMIT IS A BALL</text>')
    for cx, cy in ((300, 220), (560, 220), (430, 236)):
        for k in range(3):
            y = cy + k * 10
            o.append(f'<path d="M{cx - 10} {y + 8}L{cx} {y}L{cx + 10} {y + 8}" fill="none" stroke="#ff4fa3" '
                     f'stroke-opacity="{num(.18 + k * .1, 2)}" stroke-width="3"/>')
    o.append('<path d="M24 262L354 338V400H24ZM866 262L532 338V400H866Z" fill="#070a12"/>'
             '<rect x="866" y="130" width="30" height="262" fill="#2f81f7" fill-opacity=".07"/></g>')
    walls = 'M24 262V76A60 60 0 0 1 84 16H836A60 60 0 0 1 896 76V392H866V130M24 262L354 338M866 262L532 338'
    o.append(f'<path d="{walls}" fill="none" stroke="#2f81f7" stroke-width="5" filter="url(#gl)"/>'
             f'<path d="{walls}" fill="none" stroke="#4c8dff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>')
    for i in range(3):
        o.append(f'<rect x="{LANE_X[i] + 5}" y="30" width="{LANE_X[i + 1] - LANE_X[i] - 10}" height="52" fill="url(#lf)"/>')
    for x in LANE_X:
        o.append(f'<path d="M{x} 40V76" stroke="#2f81f7" stroke-width="12" stroke-linecap="round" filter="url(#gs)"/>'
                 f'<rect x="{x - 4.5}" y="35.5" width="9" height="45" rx="4.5" fill="url(#cr)"/>')
    for y in range(360, 390, 5):
        o.append(f'<rect x="872" y="{y}" width="18" height="3" fill="{"#8b949e" if y % 10 else "#30363d"}"/>')
    for px, py, pr in POSTS:
        o.append(f'<circle cx="{px}" cy="{py}" r="{pr}" fill="#c9d1d9" stroke="#2f81f7" stroke-width="2"/>')

    for k, (lx, ch) in enumerate(LANES):
        shape = (f'<text x="{lx}" y="50" text-anchor="middle" dominant-baseline="middle" class="m" font-size="17" '
                 f'font-weight="900">{ch}</text><path d="M{lx - 8} 63H{lx + 8}L{lx} 73Z"/>')
        o.append(f'<g fill="#8a7230">{shape}</g>')
        if any(rec['lane'][k]):
            o.append(f'<g fill="#ffd23f" opacity="0">{disc("opacity", rec["lane"][k])}'
                     f'<g filter="url(#gs)">{shape}</g>{shape}</g>')

    for k, (bx, by, br, col) in enumerate(BUMPERS):
        o.append(f'<circle cx="{bx}" cy="{by}" r="{br}" fill="none" stroke="{col}" stroke-width="6" filter="url(#gl)"/>'
                 f'<circle cx="{bx}" cy="{by}" r="{br}" fill="#161b22" stroke="{col}" stroke-width="4"/>')
        fv = rec['flash'][k]
        if any(v[0] for v in fv):
            o.append(f'<g opacity="0">{lin("opacity", ts, fv, 0.04, lambda v: num(v[0], 2))}'
                     f'<circle cx="{bx}" cy="{by}" r="{br + 6}" fill="{col}" filter="url(#gl)"/>'
                     f'<circle cx="{bx}" cy="{by}" r="{num(br * 1.06)}" fill="{col}" stroke="{col}" stroke-width="4"/></g>')
        o.append(f'<circle cx="{bx}" cy="{by}" r="{br * .5}" fill="url(#k{k})"/>')

    flip = f'M0 9A9 9 0 0 1 0-9L{FLEN}-5A5 5 0 0 1 {FLEN} 5Z'
    for k, (px, py, rest, _) in enumerate(FLIPPERS):
        av = rec['fl'][k]
        idx = simplify(ts, av, 0.5)
        o.append(f'<g transform="translate({px} {py})"><g transform="rotate({num(math.degrees(rest))})">'
                 f'<animateTransform attributeName="transform" type="rotate" '
                 f'values="{";".join(num(av[i][0]) for i in idx)}" keyTimes="{";".join(kt(ts[i]) for i in idx)}" {A}/>'
                 f'<path d="{flip}" fill="#ff4fa3" filter="url(#gs)"/>'
                 f'<path d="{flip}" fill="#f0f6fc" stroke="#ff4fa3" stroke-width="2.5"/></g></g>')

    o.append(f'<g><animate attributeName="opacity" values="1;1;0;0" '
             f'keyTimes="0;{kt(D - 0.7)};{kt(D - 0.3)};1" {A}/>')
    tiers_of = [i for i, d in enumerate([n % 10, n // 10 % 10, n // 100 % 10, n // 1000]) for _ in range(d)]
    for k in range(nballs):
        bv = rec['ball'][k]
        pos = [(x, y) for _, x, y in bv]
        idx = simplify(ts, pos, 0.7)
        o.append(f'<use href="#b{tiers_of[k]}" opacity="0">'
                 f'<animateMotion values="{";".join(f"{round(pos[i][0])},{round(pos[i][1])}" for i in idx)}" '
                 f'keyTimes="{";".join(kt(ts[i]) for i in idx)}" {A}/>'
                 f'{disc("opacity", [v[0] for v in bv])}</use>')
    o.append('</g>')

    pools = {}
    for t, txt, x, y in rec['pops']:
        pools.setdefault((txt, x, y), []).append(t)
    o.append(f'<g class="m" font-size="13" font-weight="800" text-anchor="middle" fill="#ffb547" '
             f'stroke="#ff7a00" stroke-opacity=".35" stroke-width="4" paint-order="stroke">')
    for (txt, x, y), hits in pools.items():
        kf = [(0.0, 0.0, 0.0)]
        for j, t in enumerate(hits):
            stop = min(t + 0.9, hits[j + 1] if j + 1 < len(hits) else D, D)
            life = stop - t
            kf += [(t, 0.0, 0.0), (t, 1.0, 0.0)]
            if life > 0.3:
                kf.append((t + 0.3, 1.0, -8.4))
            kf.append((stop, max(0.0, 1 - max(0.0, life - 0.3) / 0.6), -28 * life))
            kf.append((stop, 0.0, -28 * life))
        if kf[-1][0] < D:
            kf.append((D, 0.0, 0.0))
        keys = ";".join(kt(f[0]) for f in kf)
        o.append(f'<text x="{num(x)}" y="{num(y)}" opacity="0">{txt}'
                 f'<animate attributeName="opacity" values="{";".join(num(f[1], 2) for f in kf)}" keyTimes="{keys}" {A}/>'
                 f'<animateTransform attributeName="transform" type="translate" '
                 f'values="{";".join("0," + num(f[2]) for f in kf)}" keyTimes="{keys}" {A}/></text>')
    o.append('</g>')

    o.append('<rect x="912" y="16" width="272" height="376" rx="14" fill="#0b0f17" stroke="#30363d" stroke-width="1.5"/>'
             '<rect x="922" y="26" width="252" height="116" rx="6" fill="#000"/>'
             '<rect x="922" y="150" width="252" height="40" rx="6" fill="#000"/>'
             '<rect x="924" y="28" width="249" height="111" fill="url(#oo)"/>'
             '<rect x="924" y="152" width="249" height="36" fill="url(#og)"/>')

    def text_at(x0, y0, col, row, sc, s):
        return ''.join(f'<use href="#g{ch}{sc}" x="{x0 + (col + j * 6 * sc) * 3}" y="{y0 + row * 3}"/>'
                       for j, ch in enumerate(s) if ch != ' ')

    def counter(x0, y0, col, row, sc, vals):
        width = len(str(max(vals)))
        strs = [str(v).rjust(width) for v in vals]
        out = []
        for j in range(width):
            x, y = x0 + (col + j * 6 * sc) * 3, y0 + row * 3
            for d in '0123456789':
                on = [s[j] == d for s in strs]
                if not any(on):
                    continue
                if all(on):
                    out.append(f'<use href="#g{d}{sc}" x="{x}" y="{y}"/>')
                else:
                    out.append(f'<use href="#g{d}{sc}" x="{x}" y="{y}" opacity="0">{disc("opacity", on)}</use>')
        return ''.join(out)

    sw = len(str(max(rec['score'])))
    sc = 2 if sw <= 7 else 1
    o.append('<g fill="url(#lo)" filter="url(#dg)">' + text_at(924, 28, 39, 4, 1, 'SCORE')
             + counter(924, 28, (83 - (sw * 6 * sc - sc)) // 2, 16 if sc == 2 else 19, sc, rec['score']) + '</g>')
    label = 'COMMITS ' + ' ' * len(str(n))
    c0 = (83 - (len(label) * 6 - 1)) // 2
    o.append('<g fill="url(#lg)" filter="url(#dg)">' + text_at(924, 152, c0, 2, 1, label)
             + counter(924, 152, c0 + 48, 2, 1, rec['commits']) + '</g>')

    counts = [n % 10, n // 10 % 10, n // 100 % 10, n // 1000]
    for i, t in enumerate(TIERS):
        y, active = 216 + i * 42, counts[i] > 0
        o.append(f'<g{"" if active else " opacity=" + chr(34) + ".35" + chr(34)}>')
        if active:
            o.append(f'<circle cx="942" cy="{y}" r="17" fill="url(#h{i})"/>')
        o.append(f'<circle cx="942" cy="{y}" r="10" fill="url(#s{i})"/>'
                 f'<circle cx="938.2" cy="{y - 4.2}" r="2.2" fill="#fff" fill-opacity=".9"/>'
                 f'<text x="964" y="{y - 7}" dominant-baseline="middle" class="s" font-size="15" font-weight="700" '
                 f'fill="#e6edf3">{t["name"]}</text>'
                 f'<text x="964" y="{y + 10}" dominant-baseline="middle" class="s" font-size="12" fill="#8b949e">'
                 f'{t["v"]:,} commit{"s" if t["v"] > 1 else ""}</text>'
                 f'<text x="1168" y="{y}" dominant-baseline="middle" text-anchor="end" class="m" font-size="24" '
                 f'font-weight="800" fill="{"#ff9a1f" if active else "#484f58"}">×{counts[i]}</text></g>')
    o.append(f'<text x="1048" y="382" dominant-baseline="middle" text-anchor="middle" class="m" font-size="12" '
             f'fill="#484f58">{user.upper()} · {date.today().year}</text></svg>')
    return ''.join(o)


def fetch_count(user):
    req = urllib.request.Request(f'https://api.github.com/search/commits?q=author:{user}',
                                 headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'pinball-svg'})
    token = os.environ.get('GITHUB_TOKEN')
    if token:
        req.add_header('Authorization', f'Bearer {token}')
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)['total_count']


if __name__ == '__main__':
    owner = os.environ.get('GITHUB_REPOSITORY_OWNER', '2junhee07')
    count = int(sys.argv[1]) if len(sys.argv) > 1 else fetch_count(owner)
    sys.stdout.write(render(max(0, min(count, 9999)), owner))
