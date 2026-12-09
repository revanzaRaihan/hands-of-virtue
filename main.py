import os
import sys
import math

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

import pygame
from settings import *
from environment import Environment
from statue import Statue
from round_manager import RoundManager
from intro import RoundIntro
from hand import PunchHand
from lighting import CinematicLighting
from effects import FloatingText, ImpactRing, Particle, ScreenShake, SpriteVFX
from ui import draw_hud, draw_round_end, draw_game_over


def blit_zoomed(screen, world_surf, zoom):
    if zoom <= 1.001:
        screen.blit(world_surf, (0, 0))
        return
    crop_w = int(WIDTH / zoom)
    crop_h = int(HEIGHT / zoom)
    crop_x = (WIDTH - crop_w) // 2
    crop_y = (HEIGHT - crop_h) // 2
    sub = world_surf.subsurface((crop_x, crop_y, crop_w, crop_h))
    scaled = pygame.transform.smoothscale(sub, (WIDTH, HEIGHT))
    screen.blit(scaled, (0, 0))


def spawn_wave(round_number):
    count = min(5, 2 + round_number)
    mobs = []
    for i in range(count):
        mob = Statue()
        mob.set_round(round_number, spawn_delay=i * 0.45)
        mobs.append(mob)
    return mobs


def get_nearest_target(mouse_pos, mobs):
    alive = [m for m in mobs if m.is_alive()]
    if not alive:
        return (WIDTH // 2, HEIGHT // 2)
    nearest = min(alive, key=lambda m: math.hypot(m.x - mouse_pos[0], m.y - mouse_pos[1]))
    return (nearest.x, nearest.y)


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Statue Smasher")
    pygame.mouse.set_visible(False)
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("consolas", FONT_SIZE, bold=True)

    world_surf = pygame.Surface((WIDTH, HEIGHT)).convert()

    env = Environment()
    lighting = CinematicLighting()
    round_mgr = RoundManager()
    mobs = spawn_wave(round_mgr.round_number)
    intro = RoundIntro()
    hand = PunchHand()
    shake = ScreenShake()

    effects = []
    rings = []
    particles = []
    vfx_list = []

    damage = 2

    while True:
        dt = clock.tick(FPS) / 1000.0
        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if round_mgr.state == "PLAYING":
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    hand.punch()
                    hit_any = False

                    for mob in sorted(mobs, key=lambda m: m.y, reverse=True):
                        if mob.is_clicked(event.pos):
                            hit_any = True
                            shake.trigger(4, 0.08)
                            vfx_list.append(SpriteVFX(event.pos[0], event.pos[1], variant="hit", scale=1.0))

                            reward = mob.take_damage(damage)
                            effects.append(FloatingText(f"-{damage}", event.pos[0], event.pos[1], TEXT_COLOR))

                            if reward > 0:
                                round_mgr.add_coins(reward)
                                shake.trigger(12, 0.22)
                                vfx_list.append(SpriteVFX(mob.x, mob.y, variant="kill", scale=1.45))
                                effects.append(FloatingText(f"+{reward}g", mob.x, mob.y - 40, GOLD_COLOR))
                            break

                    if not hit_any:
                        vfx_list.append(SpriteVFX(event.pos[0], event.pos[1], variant="whiff", scale=0.85))

            elif round_mgr.state == "ROUND_END":
                if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
                    round_mgr.next_round()
                    mobs = spawn_wave(round_mgr.round_number)
                    lighting.randomize_atmosphere()
                    intro.reset()

            elif round_mgr.state == "GAME_OVER":
                if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                    round_mgr.reset()
                    mobs = spawn_wave(round_mgr.round_number)
                    lighting.randomize_atmosphere()
                    intro.reset()
                    effects.clear()
                    rings.clear()
                    particles.clear()
                    vfx_list.clear()

        env.update(dt, mouse_pos)
        lighting.update(dt)

        if round_mgr.state == "INTRO":
            if intro.update(dt):
                round_mgr.start_playing()
        elif round_mgr.state == "PLAYING":
            round_mgr.update(dt)
            for mob in mobs:
                mob.update(dt)
            hand.update(dt)

        shake.update(dt)

        for fx in effects[:]:
            fx.update()
            if fx.timer <= 0:
                effects.remove(fx)

        for r in rings[:]:
            r.update(dt)
            if r.is_dead():
                rings.remove(r)

        for p in particles[:]:
            p.update(dt)
            if p.is_dead():
                particles.remove(p)

        for v in vfx_list[:]:
            v.update(dt)
            if v.is_dead():
                vfx_list.remove(v)

        offset = shake.get_offset()

        env.draw_ground(world_surf, offset)
        for mob in sorted(mobs, key=lambda m: m.y):
            mob.draw(world_surf, offset)
        lighting.draw_cloud_shadows(world_surf, offset)
        for r in rings:
            r.draw(world_surf, offset)
        for p in particles:
            p.draw(world_surf, offset)
        for v in vfx_list:
            v.draw(world_surf, offset)
        for fx in effects:
            fx.draw(world_surf, font, offset)
        env.draw_foreground(world_surf, offset)
        lighting.draw_sun_rays(world_surf, offset)

        blit_zoomed(screen, world_surf, intro.get_zoom())

        draw_hud(screen, font, round_mgr, damage, intro.get_hud_progress())
        if round_mgr.state == "INTRO":
            intro.draw(screen)
        elif round_mgr.state == "ROUND_END":
            draw_round_end(screen, font, round_mgr)
        elif round_mgr.state == "GAME_OVER":
            draw_game_over(screen, font, round_mgr)

        hand.draw(screen, mouse_pos, get_nearest_target(mouse_pos, mobs))

        pygame.display.flip()


if __name__ == "__main__":
    main()