#!/usr/bin/env python3
"""Draws the app icon ("Fajr window": a sunrise inside a mihrab-shaped window) and writes every size.

One drawing, in the 108x108 grid Android uses for adaptive icons (safe zone: a circle of radius 33
around the center). Run from the repo root after changing it: python3 tools/make-icons.py
Needs rsvg-convert (librsvg). Writes the web icons, the Play Store icon and store/icon.svg;
the Android launcher and notification icons are vector drawables kept in step by hand below.
"""
import os
import subprocess

NIGHT = "#0E1330"
ARCH = "M38,80 V50 C38,38.5 45.5,30.5 54,25 C62.5,30.5 70,38.5 70,50 V80 Z"
MARK = f"""
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#1F1A52"/><stop offset=".55" stop-color="#5A3F8C"/><stop offset="1" stop-color="#F29A7B"/>
    </linearGradient>
  </defs>
  <path d="{ARCH}" fill="url(#sky)"/>
  <path d="M39,80 A15,15 0 0,1 69,80 Z" fill="#FFB38A" opacity=".3"/>
  <path d="M43,80 A11,11 0 0,1 65,80 Z" fill="#FFB38A"/>
  <path d="M54,38.5 L55.2,41.8 L58.5,43 L55.2,44.2 L54,47.5 L52.8,44.2 L49.5,43 L52.8,41.8 Z" fill="#FFE3C4"/>
  <path d="{ARCH}" fill="none" stroke="#FFD2A8" stroke-width="3" stroke-linejoin="round"/>
  <path d="M34,80 H74" stroke="#FFD2A8" stroke-width="3.5" stroke-linecap="round"/>
"""


def svg(view):
    """view: the part of the 108 grid to show. The full grid keeps the adaptive-icon safe zone;
    a tighter view fills a plain square icon."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}" width="512" height="512">'
            f'<rect x="-10" y="-10" width="128" height="128" fill="{NIGHT}"/>{MARK}</svg>')


def render(svg_text, out, size):
    tmp = out + ".svg"
    with open(tmp, "w") as f:
        f.write(svg_text)
    subprocess.run(["rsvg-convert", "-w", str(size), "-h", str(size), "-o", out, tmp], check=True)
    os.remove(tmp)


if __name__ == "__main__":
    tight = "17 17 74 74"   # square icons: the mark fills the tile
    full = "0 0 108 108"    # maskable: launchers may crop to a circle, so keep the safe zone
    with open("store/icon.svg", "w") as f:
        f.write(svg(tight))
    render(svg(tight), "store/icon-512.png", 512)
    render(svg(tight), "icon-512.png", 512)
    render(svg(tight), "icon-192.png", 192)
    render(svg(tight), "apple-touch-icon.png", 180)
    render(svg(full), "icon-maskable-512.png", 512)
    print("icons written")
