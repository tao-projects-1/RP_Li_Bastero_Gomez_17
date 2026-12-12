"""Small drawing primitives used by the ROS screens (pygame only)."""

import pygame

from .ddr import (GREY, PURPLE_LIGHT, WHITE)


def panel(surface, rect, active=False, radius=10):
    """Rounded panel, highlighted when ``active``."""
    layer = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    layer.fill((72, 36, 122, 225) if active else (26, 22, 52, 200))
    surface.blit(layer, rect.topleft)
    pygame.draw.rect(surface, PURPLE_LIGHT if active else GREY, rect,
                     width=3 if active else 2, border_radius=radius)


def caret(surface, font, text, x, y):
    """Draw ``text`` followed by a blinking-style cursor bar."""
    rendered = font.render(text + "|", True, WHITE)
    surface.blit(rendered, (x, y))
    return rendered.get_width()


def label_value(surface, font, label, value, rect, x_offsets=(16, 175)):
    """Left label + value inside ``rect`` (offsets in pixels)."""
    label_surface = font.render(label + ":", True, GREY)
    surface.blit(label_surface, (rect.x + x_offsets[0], rect.y + 15))
    value_surface = font.render(value, True, WHITE)
    surface.blit(value_surface, (rect.x + x_offsets[1], rect.y + 15))
