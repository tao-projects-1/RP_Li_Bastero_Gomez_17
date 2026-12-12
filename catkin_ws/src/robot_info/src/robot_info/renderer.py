"""Renderer: composes every screen of the ROS version.

The original screens (language menu, welcome, game, game over) are drawn by the
unchanged game object; this module adds the two new screens (player selection
and profile form) plus the small overlays required by the assignment
(the player's name on the Welcome screen, username/age on the Final screen).
"""

import pygame

from .ddr import (GREY, GREEN, PURPLE_LIGHT, RED, SCREEN_HEIGHT,
                  SCREEN_WIDTH, WHITE, YELLOW)
from .sprites import label_value, panel

UI_TEXTS = {
    "en": {
        "menu_hint": "UP / DOWN select      ENTER confirm",
        "select_title": "CHOOSE PLAYER",
        "select_empty": "no player yet - choose NEW PLAYER",
        "select_new": "+ NEW PLAYER",
        "select_hint": "UP / DOWN choose      ENTER confirm      ESC quit",
        "select_columns": "{name} / {username}   ·   age {age}",
        "form_title": "NEW PLAYER",
        "label_name": "Name",
        "label_username": "Username",
        "label_age": "Age",
        "form_hint": "type  ·  TAB next  ·  ENTER next / send  ·  ESC clear",
        "sending": "sending to info_user_node ...",
        "hello": "Hello, {name}!",
        "user_line": "Username: {username}    Age: {age}",
        "stats_line": "Total: {total}   ·   Best: {best}   ·   Rank: #{rank} / {players}",
        "result_published": "Result published",
        "play_again": "ENTER: play again      ESC: quit",
        "err_name": "The name cannot be empty.",
        "err_username": "The username cannot be empty or contain spaces.",
        "err_age": "The age must be a number between 1 and 120.",
        "err_service": "info_user_node is not running (service unavailable).",
        "err_player": "That player is not in the database anymore.",
        "waiting_node": "waiting for info_user_node ...",
        "difficulty_label": "Difficulty: {difficulty}",
    },
    "es": {
        "menu_hint": "ARRIBA / ABAJO elegir      ENTER confirmar",
        "select_title": "ELEGIR JUGADOR",
        "select_empty": "no hay jugadores - elige NUEVO JUGADOR",
        "select_new": "+ NUEVO JUGADOR",
        "select_hint": "ARRIBA / ABAJO elegir      ENTER confirmar      ESC salir",
        "select_columns": "{name} / {username}   ·   edad {age}",
        "form_title": "NUEVO JUGADOR",
        "label_name": "Nombre",
        "label_username": "Usuario",
        "label_age": "Edad",
        "form_hint": "escribe  ·  TAB siguiente  ·  ENTER siguiente / enviar  ·  ESC borrar",
        "sending": "enviando a info_user_node ...",
        "hello": "¡Hola, {name}!",
        "user_line": "Usuario: {username}    Edad: {age}",
        "stats_line": "Total: {total}   ·   Mejor: {best}   ·   Puesto: #{rank} / {players}",
        "result_published": "Resultado publicado",
        "play_again": "ENTER: jugar otra vez      ESC: salir",
        "err_name": "El nombre no puede estar vacío.",
        "err_username": "El usuario no puede estar vacío ni tener espacios.",
        "err_age": "La edad debe ser un número entre 1 y 120.",
        "err_service": "info_user_node no está en ejecución (servicio no disponible).",
        "err_player": "Ese jugador ya no está en la base de datos.",
        "waiting_node": "esperando a info_user_node ...",
        "difficulty_label": "Dificultad: {difficulty}",
    },
}


def text(language, key, *args, **kwargs):
    """Localised text; never raises because of a bad format string."""
    table = UI_TEXTS.get(language, UI_TEXTS["en"])
    template = table.get(key) or UI_TEXTS["en"].get(key, key)
    if args or kwargs:
        try:
            return template.format(*args, **kwargs)
        except (KeyError, IndexError):
            return template
    return template


class Renderer:
    """Draws one frame for the current screen of the game object."""

    ROW_HEIGHT = 62
    LIST_WIDTH = 620
    LIST_TOP = 210

    def __init__(self, display):
        self.display = display
        self.fonts = display.fonts
        self.surface = display.surface

    # ------------------------------------------------------------------ utils
    def _blit(self, font_key, value, color, center=None, midtop=None,
              topleft=None, topright=None):
        font = self.fonts[font_key]
        rendered = font.render(value, True, color)
        rect = rendered.get_rect()
        if center is not None:
            rect.center = center
        elif midtop is not None:
            rect.midtop = midtop
        elif topleft is not None:
            rect.topleft = topleft
        elif topright is not None:
            rect.topright = topright
        self.surface.blit(rendered, rect)
        return rect

    # ------------------------------------------------------------ entry point
    def render(self, game, players, language=None, stats=None):
        language = language or game.lang
        screen = game.ui
        if screen == "select":
            self.draw_player_select(game, players, language)
        elif screen == "form":
            self.draw_form(game, language)
        else:
            game.draw(flip=False)   # original screens; one single flip below
            if screen == "menu":
                self._blit("normal", text(language, "menu_hint"), YELLOW,
                           center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT - 36))
            elif game.state == "welcome":
                self._blit("small",
                           text(language, "difficulty_label",
                                difficulty=game.difficulty.upper()),
                           GREY, center=(SCREEN_WIDTH // 2, 624))
                self._blit("big", text(language, "hello", name=game.player_name),
                           YELLOW, center=(SCREEN_WIDTH // 2, 662))
            elif game.state == "playing":
                self._blit("small",
                           text(language, "difficulty_label",
                                difficulty=game.difficulty.upper()),
                           GREY, topleft=(20, 100))
            elif game.state == "game_over":
                self._blit("small",
                           text(language, "user_line", username=game.player_username,
                                age=game.player_age),
                           WHITE, center=(SCREEN_WIDTH // 2, 440))
                if stats:
                    self._blit("small",
                               text(language, "stats_line", total=stats["total"],
                                    best=stats["best"], rank=stats["rank"],
                                    players=max(1, stats["players"])),
                               YELLOW, center=(SCREEN_WIDTH // 2, 472))
                self._blit("small", text(language, "result_published"), GREY,
                           center=(SCREEN_WIDTH // 2, 605))
                self._blit("small", text(language, "play_again"), GREEN,
                           center=(SCREEN_WIDTH // 2, 645))
        self.display.flip()

    # ------------------------------------------------------- player selection
    def draw_player_select(self, game, players, language):
        game.draw_field()
        game.draw_overlay()
        cx = SCREEN_WIDTH // 2
        self._blit("big", text(language, "select_title"), PURPLE_LIGHT,
                   center=(cx, 150))

        rows = list(players) + [None]          # None = "new player"
        if not players:
            self._blit("small", text(language, "select_empty"), GREY,
                       center=(cx, self.LIST_TOP - 34))

        # how many rows fit on the screen, and which window of rows to show so
        # that the selected one is always visible
        step = self.ROW_HEIGHT + 10
        visible = max(1, (SCREEN_HEIGHT - 70 - self.LIST_TOP + 10) // step)
        start = 0
        if len(rows) > visible:
            start = min(max(game.select_index - visible + 1, 0),
                        len(rows) - visible)
        if start > 0:
            self._blit("small", "^", GREY, center=(cx, self.LIST_TOP - 26))
        if start + visible < len(rows):
            self._blit("small", "v", GREY,
                       center=(cx, self.LIST_TOP + visible * step - 4))

        for index in range(start, min(len(rows), start + visible)):
            player = rows[index]
            rect = pygame.Rect(cx - self.LIST_WIDTH // 2,
                               self.LIST_TOP + (index - start) * step,
                               self.LIST_WIDTH, self.ROW_HEIGHT)
            panel(self.surface, rect, active=index == game.select_index)
            if player is None:
                self._blit("normal", text(language, "select_new"), WHITE,
                           center=rect.center)
            else:
                self._blit("normal",
                           text(language, "select_columns", name=player["name"],
                                username=player["username"], age=player["age"]),
                           WHITE, center=rect.center)

        self._blit("small", text(language, "select_hint"), GREY,
                   center=(cx, SCREEN_HEIGHT - 36))

    # ------------------------------------------------------------- profile form
    def draw_form(self, game, language):
        game.draw_field()
        game.draw_overlay()
        cx = SCREEN_WIDTH // 2
        self._blit("big", text(language, "form_title"), PURPLE_LIGHT,
                   center=(cx, 150))

        labels = ("label_name", "label_username", "label_age")
        for index, label_key in enumerate(labels):
            rect = pygame.Rect(cx - 270, 235 + index * 100 - 28, 540, 56)
            active = index == game.form_index
            panel(self.surface, rect, active=active)
            value = game.form_values[index]
            if active:
                value += "|"
            label_value(self.surface, self.fonts["normal"],
                        text(language, label_key), value, rect)

        y_line = 235 + 3 * 100 - 10
        if game.form_error:
            self._blit("normal", text(language, game.form_error), RED,
                       center=(cx, y_line))
        elif game.form_note:
            self._blit("normal", text(language, game.form_note), GREEN,
                       center=(cx, y_line))
        self._blit("small", text(language, "form_hint"), GREY,
                   center=(cx, SCREEN_HEIGHT - 40))
