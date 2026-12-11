import os
import sys
import math
import random

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

import pygame
from settings import *
from fonts import get_font
from start_screen import StartScreen
from environment import Environment
from statue import Statue
from round_manager import RoundManager
from intro import RoundIntro
from transition import DayEndTransition, DawnTransition
from hand import PunchHand
from lighting import CinematicLighting
from loot import spawn_slime_loot
from skill_tree import SkillTree
from guild import GuildMenu
from gameover_cutscene import GameOverCutscene
from effects import FloatingText, ImpactRing, Particle, ScreenShake, SpriteVFX
from ui import draw_hud, get_coin_ui_pos, get_settings_ui_rect
from audio import audio
from settings_menu import UserSettings, SettingsMenu
from save_manager import SaveManager
from prologue_cutscene import PrologueCutscene
from merged_encounter import Day3EncounterController, compute_camera_crop
from web_preview import TARGET_WEB_FPS, WebPreviewBridge, should_use_web_preview


def blit_zoomed(screen, world_surf, zoom, focus=None):
    if zoom <= 1.001:
        screen.blit(world_surf, (0, 0))
        return
    fx = WIDTH * 0.5 if focus is None else focus[0]
    fy = HEIGHT * 0.5 if focus is None else focus[1]
    crop_x, crop_y, crop_w, crop_h = compute_camera_crop(WIDTH, HEIGHT, zoom, fx, fy)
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
    web_bridge = WebPreviewBridge(WIDTH, HEIGHT)
    if should_use_web_preview():
        web_bridge.configure_headless_env()
        web_bridge.start()

    audio.pre_init()
    pygame.init()
    audio.init()

    user_settings = UserSettings()
    user_settings.load()
    user_settings.apply_to_audio()

    def create_display(fullscreen):
        if web_bridge.active:
            return pygame.display.set_mode((WIDTH, HEIGHT))
        if fullscreen:
            try:
                return pygame.display.set_mode((WIDTH, HEIGHT), pygame.FULLSCREEN | pygame.SCALED)
            except Exception:
                try:
                    return pygame.display.set_mode((WIDTH, HEIGHT), pygame.FULLSCREEN)
                except Exception:
                    return pygame.display.set_mode((WIDTH, HEIGHT))
        return pygame.display.set_mode((WIDTH, HEIGHT))

    screen = create_display(user_settings.fullscreen)
    pygame.display.set_caption("Hands of Virtue")
    pygame.mouse.set_visible(False)
    screen.fill((0, 0, 0))
    pygame.display.flip()
    web_bridge.publish_frame(pygame, screen)
    clock = pygame.time.Clock()
    font = get_font(FONT_SIZE, bold=True)

    world_surf = pygame.Surface((WIDTH, HEIGHT)).convert()

    save_mgr = SaveManager()
    start_screen = StartScreen(save_summary=save_mgr.get_summary())
    in_start_screen = True
    prologue_scene = PrologueCutscene()
    in_prologue = False

    env = Environment()
    lighting = CinematicLighting()
    round_mgr = RoundManager()
    skill_tree = SkillTree()
    guild = GuildMenu()
    gameover_scene = GameOverCutscene()
    mobs = spawn_wave(round_mgr.round_number)
    intro = RoundIntro()
    intro.reset(round_mgr.round_number, round_mgr.bill)
    day_end_trans = DayEndTransition()
    dawn_trans = DawnTransition()
    hand = PunchHand()
    shake = ScreenShake()
    shake.set_enabled(user_settings.screen_shake)
    day3_encounter = Day3EncounterController()

    def handle_fullscreen_toggle(enabled):
        nonlocal screen
        screen = create_display(enabled)

    settings_menu = SettingsMenu(
        user_settings,
        on_fullscreen_toggle=handle_fullscreen_toggle,
        on_shake_toggle=shake.set_enabled,
    )

    effects = []
    rings = []
    particles = []
    vfx_list = []
    coins = []
    rapid_punch_cd = 0.0
    hud_settings_hovered = False
    prev_hud_settings_hovered = False

    def persist_progress(phase):
        save_mgr.save_state(
            round_mgr.round_number,
            round_mgr.total_coins,
            skill_tree.get_bought_ids(),
            phase=phase,
        )

    def maybe_save_before_exit():
        if in_start_screen or in_prologue or round_mgr.state == "GAME_OVER":
            return
        has_progress = (
            round_mgr.state == "ROUND_END"
            or round_mgr.round_number > 1
            or round_mgr.total_coins > 0
            or len(skill_tree.get_bought_ids()) > 0
        )
        if has_progress:
            phase = "GUILD" if round_mgr.state == "ROUND_END" else "DAY_START"
            persist_progress(phase)

    def reset_run():
        nonlocal mobs, rapid_punch_cd, hud_settings_hovered, prev_hud_settings_hovered
        skill_tree.reset()
        round_mgr.reset()
        mobs = spawn_wave(round_mgr.round_number)
        lighting.randomize_atmosphere()
        intro.reset(round_mgr.round_number, round_mgr.bill)
        day_end_trans.state = "IDLE"
        dawn_trans.state = "IDLE"
        effects.clear()
        rings.clear()
        particles.clear()
        vfx_list.clear()
        coins.clear()
        rapid_punch_cd = 0.0
        hud_settings_hovered = False
        prev_hud_settings_hovered = False
        day3_encounter.reset_for_day(round_mgr.round_number)

    def load_saved_run():
        nonlocal mobs, rapid_punch_cd, hud_settings_hovered, prev_hud_settings_hovered
        data = save_mgr.load()
        if data is None:
            reset_run()
            return
        skill_tree.set_bought_ids(data["bought_nodes"])
        round_mgr.load_progress(
            data["round_number"],
            data["total_coins"],
            duration=skill_tree.get_round_duration(ROUND_DURATION),
            combo_duration=skill_tree.get_combo_duration(),
        )
        day_end_trans.state = "IDLE"
        dawn_trans.state = "IDLE"
        effects.clear()
        rings.clear()
        particles.clear()
        vfx_list.clear()
        coins.clear()
        rapid_punch_cd = 0.0
        hud_settings_hovered = False
        prev_hud_settings_hovered = False
        lighting.randomize_atmosphere()
        mobs = spawn_wave(round_mgr.round_number)
        day3_encounter.reset_for_day(round_mgr.round_number)

        if data["phase"] == "GUILD":
            round_mgr.state = "ROUND_END"
            intro.active = False
            guild.on_enter(round_mgr)
        else:
            intro.reset(round_mgr.round_number, round_mgr.bill)

    def return_to_home(save_before_exit=False):
        nonlocal in_start_screen, in_prologue
        if save_before_exit:
            maybe_save_before_exit()
        reset_run()
        start_screen.reset(save_summary=save_mgr.get_summary())
        in_prologue = False
        in_start_screen = True
        audio.set_bgm_duck(1.0)
        audio.play_bgm("title", fade_sec=0.6)

    def execute_punch(pos, is_rapid=False):
        rapid_rate = skill_tree.get_rapid_punch_rate()
        jitter = (random.randint(-5, 5), random.randint(-5, 5)) if is_rapid else (0, 0)
        hand.punch(rapid_rate=rapid_rate, flurry_jitter=jitter)

        strike_pos = (pos[0] + jitter[0], pos[1] + jitter[1])
        base_dmg = skill_tree.get_damage()
        is_crit = random.random() < skill_tree.get_crit_chance()
        dmg = base_dmg * 2 if is_crit else base_dmg
        splash_r = skill_tree.get_splash_radius()
        impact_r = skill_tree.get_impact_radius()

        if impact_r > 0:
            ring_col = GOLD_COLOR if is_crit else (232, 106, 82)
            rings.append(
                ImpactRing(
                    strike_pos[0],
                    strike_pos[1],
                    max_radius=24 + impact_r,
                    color=ring_col,
                    duration=0.17,
                    width=3 if is_crit else 2,
                )
            )

        clicked_mobs = [
            m for m in sorted(mobs, key=lambda m: m.y, reverse=True)
            if m.is_clicked(strike_pos, bonus_radius=impact_r)
        ]

        if clicked_mobs:
            # Without impact radius upgrade, punch hits single front-most target; with impact radius, smashes all in strike zone
            direct_mobs = clicked_mobs if impact_r > 0 else clicked_mobs[:1]
            shake.trigger(7 if is_crit else 4, 0.10 if is_crit else 0.08)
            vfx_scale = (1.25 if is_crit else 1.0) * (1.15 if impact_r >= 50 else 1.0)
            vfx_list.append(SpriteVFX(strike_pos[0], strike_pos[1], variant="hit", scale=vfx_scale))

            targets = [(m, dmg, True) for m in direct_mobs]
            if splash_r > 0:
                splash_dmg = max(1, dmg // 2)
                direct_set = set(direct_mobs)
                for other in mobs:
                    if other not in direct_set and other.is_alive():
                        if any(math.hypot(other.x - dm.x, other.y - dm.y) <= splash_r for dm in direct_mobs):
                            targets.append((other, splash_dmg, False))

            has_splash = (impact_r > 0) or (len(targets) > len(direct_mobs))
            audio.play_punch_hit(is_crit=is_crit, is_rapid=is_rapid, has_splash=has_splash)

            for target_mob, dealt, is_direct in targets:
                was_shiny = getattr(target_mob, "is_shiny", False)
                was_elite = getattr(target_mob, "is_elite", False)
                reward = target_mob.take_damage(dealt)
                txt = f"{dealt}!" if (is_direct and is_crit) else f"-{dealt}"
                col = GOLD_COLOR if (is_direct and is_crit) else TEXT_COLOR
                effects.append(FloatingText(txt, target_mob.x, target_mob.y - 16, col))

                if reward > 0:
                    round_mgr.register_kill()
                    if was_elite:
                        audio.play_merged_defy()
                        audio.play_shiny_kill(combo=round_mgr.combo)
                    elif was_shiny:
                        audio.play_shiny_kill(combo=round_mgr.combo)
                    else:
                        audio.play_slime_kill(combo=round_mgr.combo)
                    final_reward = max(
                        1,
                        int(round(reward * round_mgr.get_multiplier() * skill_tree.get_coin_mult())),
                    )
                    coins.extend(spawn_slime_loot(target_mob.x, target_mob.y, final_reward))
                    if was_elite:
                        shake.trigger(18, 0.34)
                        rings.append(
                            ImpactRing(
                                target_mob.x,
                                target_mob.y,
                                max_radius=96,
                                color=(198, 64, 62),
                                duration=0.32,
                                width=4,
                            )
                        )
                        rings.append(
                            ImpactRing(
                                target_mob.x,
                                target_mob.y,
                                max_radius=68,
                                color=GOLD_COLOR,
                                duration=0.28,
                                width=3,
                            )
                        )
                        for _ in range(18):
                            particles.append(
                                Particle(
                                    target_mob.x,
                                    target_mob.y - 12,
                                    random.choice([GOLD_COLOR, (112, 218, 92), (192, 54, 56)]),
                                    speed_range=(110, 290),
                                    size_range=(3, 7),
                                    life_range=(0.26, 0.58),
                                )
                            )
                        vfx_list.append(SpriteVFX(target_mob.x, target_mob.y, variant="kill", scale=1.95))
                        effects.append(
                            FloatingText(f"THE MERGED SLAIN! +{final_reward}g", target_mob.x, target_mob.y - 52, GOLD_COLOR)
                        )
                    elif was_shiny:
                        shake.trigger(15, 0.26)
                        rings.append(
                            ImpactRing(
                                target_mob.x,
                                target_mob.y,
                                max_radius=62,
                                color=GOLD_COLOR,
                                duration=0.26,
                                width=3,
                            )
                        )
                        for _ in range(10):
                            particles.append(
                                Particle(
                                    target_mob.x,
                                    target_mob.y - 6,
                                    random.choice([GOLD_COLOR, (255, 246, 170), (235, 182, 48)]),
                                    speed_range=(95, 250),
                                    size_range=(3, 6),
                                    life_range=(0.24, 0.52),
                                )
                            )
                        vfx_list.append(SpriteVFX(target_mob.x, target_mob.y, variant="kill", scale=1.65))
                        effects.append(
                            FloatingText(f"SHINY! +{final_reward}g", target_mob.x, target_mob.y - 44, GOLD_COLOR)
                        )
                    else:
                        shake.trigger(12, 0.22)
                        vfx_list.append(SpriteVFX(target_mob.x, target_mob.y, variant="kill", scale=1.45))
                        effects.append(FloatingText(f"+{final_reward}g", target_mob.x, target_mob.y - 40, GOLD_COLOR))
                elif was_shiny:
                    # Punching a coin-stuffed Shiny Slime rattles coins inside & knocks out gold glints
                    audio.play_shiny_hit()
                    for _ in range(3):
                        particles.append(
                            Particle(
                                target_mob.x,
                                target_mob.y - 8,
                                random.choice([GOLD_COLOR, (255, 248, 186)]),
                                speed_range=(60, 150),
                                size_range=(2, 4),
                                life_range=(0.16, 0.34),
                            )
                        )
        else:
            audio.play_punch_whiff(is_rapid=is_rapid)
            vfx_list.append(SpriteVFX(strike_pos[0], strike_pos[1], variant="whiff", scale=0.85))

    loop_fps = TARGET_WEB_FPS if web_bridge.active else FPS
    audio.play_bgm("title", fade_sec=3.2)
    clock.tick(loop_fps)

    while True:
        dt = clock.tick(loop_fps) / 1000.0
        web_bridge.pump_events(pygame)
        mouse_pos = web_bridge.get_mouse_pos(pygame)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                maybe_save_before_exit()
                pygame.quit()
                sys.exit()

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_m:
                    audio.toggle_mute()
                    user_settings.sync_from_audio(save=True)
                    continue
                elif event.key == pygame.K_n:
                    audio.toggle_bgm_mute()
                    continue
                elif event.key in (pygame.K_MINUS, pygame.K_LEFTBRACKET):
                    audio.adjust_master_volume(-0.1)
                    user_settings.sync_from_audio(save=True)
                    audio.play_click()
                    continue
                elif event.key in (pygame.K_EQUALS, pygame.K_RIGHTBRACKET):
                    audio.adjust_master_volume(0.1)
                    user_settings.sync_from_audio(save=True)
                    audio.play_click()
                    continue

            if settings_menu.is_open:
                hand.set_mode("ui")
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    hand.click()
                s_action = settings_menu.handle_event(event)
                if s_action == "QUIT":
                    maybe_save_before_exit()
                    if web_bridge.active:
                        return_to_home(save_before_exit=False)
                    else:
                        pygame.quit()
                        sys.exit()
                elif s_action == "TITLE":
                    return_to_home(save_before_exit=True)
                continue

            if in_start_screen:
                hand.set_mode("ui")
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    hand.click()
                action = start_screen.handle_event(event)
                if action == "CLICK":
                    hand.punch()
                elif action == "SETTINGS":
                    settings_menu.open("start")
                elif action == "QUIT":
                    if not web_bridge.active:
                        pygame.quit()
                        sys.exit()
                continue

            if in_prologue:
                hand.set_mode("ui")
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    hand.click()
                prologue_scene.handle_event(event)
                continue

            if day_end_trans.is_blocking_input() or dawn_trans.is_blocking_input():
                continue

            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                if not (round_mgr.state == "ROUND_END" and guild.mode == "BOOK_OPEN"):
                    settings_menu.open("ingame")
                    continue

            if round_mgr.state == "INTRO":
                if (
                    event.type == pygame.MOUSEBUTTONDOWN
                    and event.button == 1
                    and intro.get_hud_progress() >= 0.85
                    and get_settings_ui_rect().collidepoint(event.pos)
                ):
                    hand.click()
                    settings_menu.open("ingame")
                    continue
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and intro.phase == "NOTE":
                    hand.click()
                if intro.handle_event(event):
                    hand.punch()

            elif round_mgr.state == "PLAYING":
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
                    if not day3_encounter.is_cutscene_active() and not hand.is_stunned():
                        day3_encounter.trigger_right_click_block()
                        hand.set_blocking(True)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if get_settings_ui_rect().collidepoint(event.pos):
                        hand.set_mode("ui")
                        hand.click()
                        settings_menu.open("ingame")
                        continue
                    if day3_encounter.is_cutscene_active():
                        continue
                    if day3_encounter.handle_left_click(
                        event.pos, shake=shake, effects=effects, rings=rings, particles=particles
                    ):
                        hand.punch(rapid_rate=skill_tree.get_rapid_punch_rate())
                        continue
                    if not hand.is_stunned() and not hand.blocking:
                        execute_punch(event.pos, is_rapid=False)
                        rapid_rate = skill_tree.get_rapid_punch_rate()
                        rapid_punch_cd = (1.0 / rapid_rate) if rapid_rate > 0.0 else 0.0

            elif round_mgr.state == "ROUND_END":
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    hand.click()
                action = guild.handle_event(event, round_mgr, skill_tree)
                if action == "BOUGHT":
                    hand.punch()
                    persist_progress("GUILD")
                elif action == "CLICK":
                    hand.punch()
                elif action == "SETTINGS":
                    settings_menu.open("ingame")
                elif action == "NEXT_DAY":
                    dawn_trans.start(round_mgr.round_number + 1)

            elif round_mgr.state == "GAME_OVER":
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    hand.click()
                action = gameover_scene.handle_event(event)
                if action == "CLICK":
                    hand.punch()
                elif action == "HOME":
                    return_to_home(save_before_exit=False)

        if in_start_screen:
            audio.update(dt)
            hand.set_mode("ui")
            if settings_menu.is_open:
                settings_menu.update(dt, mouse_pos)
            else:
                start_res = start_screen.update(dt, mouse_pos)
                if start_res == "START":
                    save_mgr.clear()
                    reset_run()
                    in_start_screen = False
                    in_prologue = True
                    prologue_scene.start()
                elif start_res == "CONTINUE":
                    load_saved_run()
                    in_start_screen = False
                    in_prologue = False
            hand.update(dt)
            start_screen.draw(screen)
            if settings_menu.is_open:
                settings_menu.draw(screen, mouse_pos)
            if settings_menu.is_open or start_screen.fade_alpha < 210.0:
                hand.draw(screen, mouse_pos)
            pygame.display.flip()
            web_bridge.publish_frame(pygame, screen)
            continue

        if in_prologue:
            audio.update(dt)
            hand.set_mode("ui")
            if prologue_scene.update(dt, mouse_pos) == "DONE":
                in_prologue = False
                intro.reset(round_mgr.round_number, round_mgr.bill)
            hand.update(dt)
            prologue_scene.draw(screen)
            if prologue_scene.fade_alpha < 210.0:
                hand.draw(screen, mouse_pos)
            pygame.display.flip()
            web_bridge.publish_frame(pygame, screen)
            continue

        audio.update(dt)

        if settings_menu.is_open:
            settings_menu.update(dt, mouse_pos)
            hand.set_mode("ui")
            hand.update(dt)
        else:
            if day3_encounter.is_cutscene_active():
                _, cam_fx, cam_fy = day3_encounter.get_camera_state()
                env.update(dt, (cam_fx, cam_fy))
            else:
                env.update(dt, mouse_pos)
            lighting.update(dt)

            prev_state = round_mgr.state
            if round_mgr.state == "INTRO":
                if not dawn_trans.is_active():
                    if intro.update(dt, mouse_pos):
                        round_mgr.start_playing()
                is_combat_intro = (not dawn_trans.is_active()) and intro.phase == "COUNTDOWN"
                hud_ready = intro.get_hud_progress() >= 0.85
                hud_settings_hovered = hud_ready and get_settings_ui_rect().collidepoint(mouse_pos)
                if hud_settings_hovered and not prev_hud_settings_hovered:
                    audio.play_hover()
                prev_hud_settings_hovered = hud_settings_hovered
                hand.set_mode("ui" if (hud_settings_hovered or not is_combat_intro) else "combat")
                impact_r = skill_tree.get_impact_radius() if is_combat_intro else 0
                rapid_rate_intro = skill_tree.get_rapid_punch_rate() if is_combat_intro else 0.0
                hovering_mob = is_combat_intro and not hud_settings_hovered and any(
                    m.is_clicked(mouse_pos, bonus_radius=impact_r) for m in mobs
                )
                hand.update(
                    dt,
                    hovering_target=hovering_mob,
                    impact_radius=impact_r,
                    rapid_rate=rapid_rate_intro,
                    rapid_holding=False,
                )
            elif round_mgr.state == "PLAYING":
                mouse_buttons = web_bridge.get_mouse_pressed(pygame)
                left_held = bool(mouse_buttons[0]) if len(mouse_buttons) >= 1 else False
                right_held = bool(mouse_buttons[2]) if len(mouse_buttons) >= 3 else False

                day3_encounter.update(
                    dt,
                    round_mgr,
                    mobs,
                    right_mouse_held=right_held,
                    hand=hand,
                    shake=shake,
                    effects=effects,
                    rings=rings,
                    particles=particles,
                )

                hud_settings_hovered = get_settings_ui_rect().collidepoint(mouse_pos)
                if hud_settings_hovered and not prev_hud_settings_hovered:
                    audio.play_hover()
                prev_hud_settings_hovered = hud_settings_hovered

                if day3_encounter.is_cutscene_active():
                    rapid_punch_cd = 0.0
                    hand.set_blocking(False)
                    hand.set_mode("ui" if hud_settings_hovered else "combat")
                    hand.update(dt, hovering_target=False, impact_radius=0, rapid_rate=0.0, rapid_holding=False)
                else:
                    round_mgr.update(dt)
                    for mob in mobs:
                        if not getattr(mob, "is_elite", False):
                            mob.update(dt)

                    blocking_now = (
                        day3_encounter.is_blocking_active(right_held)
                        and not hud_settings_hovered
                        and not day3_encounter.is_grabbing_screen()
                    )
                    hand.set_mode("ui" if hud_settings_hovered else "combat")
                    hand.set_blocking(blocking_now)

                    rapid_rate = skill_tree.get_rapid_punch_rate()
                    rapid_holding = (
                        rapid_rate > 0.0
                        and left_held
                        and not hud_settings_hovered
                        and not blocking_now
                        and not hand.is_stunned()
                        and not day3_encounter.is_grabbing_screen()
                    )
                    if rapid_holding:
                        rapid_punch_cd -= dt
                        if rapid_punch_cd <= 0.0:
                            execute_punch(mouse_pos, is_rapid=True)
                            rapid_punch_cd = max(0.03, rapid_punch_cd + 1.0 / rapid_rate)
                    else:
                        rapid_punch_cd = 0.0

                    impact_r = skill_tree.get_impact_radius()
                    hovering_mob = (not hud_settings_hovered) and any(
                        m.is_clicked(mouse_pos, bonus_radius=impact_r) for m in mobs
                    )
                    hand.update(
                        dt,
                        hovering_target=hovering_mob,
                        impact_radius=impact_r,
                        rapid_rate=rapid_rate,
                        rapid_holding=rapid_holding,
                    )
            elif round_mgr.state == "DAY_ENDING":
                hud_settings_hovered = False
                prev_hud_settings_hovered = False
                hand.set_mode("combat")
                hand.update(
                    dt,
                    hovering_target=False,
                    rapid_rate=skill_tree.get_rapid_punch_rate(),
                    rapid_holding=False,
                )
            elif round_mgr.state == "ROUND_END":
                hud_settings_hovered = False
                prev_hud_settings_hovered = False
                if not dawn_trans.is_active() and not day_end_trans.is_active():
                    if guild.update(dt, mouse_pos, skill_tree) == "NEXT_DAY":
                        dawn_trans.start(round_mgr.round_number + 1)
                hand.set_mode("ui")
                hand.update(dt)
            elif round_mgr.state == "GAME_OVER":
                hud_settings_hovered = False
                prev_hud_settings_hovered = False
                if not day_end_trans.is_active():
                    if gameover_scene.update(dt, mouse_pos) == "HOME":
                        return_to_home(save_before_exit=False)
                hand.set_mode("ui")
                hand.update(dt)

            if prev_state == "PLAYING" and round_mgr.state == "DAY_ENDING":
                for c in coins:
                    if not c.is_collected():
                        round_mgr.add_coins(c.value)
                coins.clear()
                day_end_trans.start(round_mgr.round_number)

            if day_end_trans.is_active():
                if day_end_trans.update(dt) == "MIDPOINT":
                    round_mgr.settle_day()
                    if round_mgr.state == "ROUND_END":
                        guild.on_enter(round_mgr)
                        persist_progress("GUILD")
                    elif round_mgr.state == "GAME_OVER":
                        save_mgr.clear()
                        gameover_scene.on_enter(round_mgr)

            if dawn_trans.is_active():
                if dawn_trans.update(dt) == "MIDPOINT":
                    round_mgr.next_round(
                        duration=skill_tree.get_round_duration(ROUND_DURATION),
                        combo_duration=skill_tree.get_combo_duration(),
                    )
                    mobs = spawn_wave(round_mgr.round_number)
                    day3_encounter.reset_for_day(round_mgr.round_number)
                    lighting.randomize_atmosphere()
                    intro.reset(round_mgr.round_number, round_mgr.bill)
                    coins.clear()
                    persist_progress("DAY_START")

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

            coin_target = get_coin_ui_pos()
            magnet_dt = dt * skill_tree.get_magnet_mult()
            for c in coins[:]:
                gained = c.update(magnet_dt if c.state in ("REST", "FLY") else dt, coin_target)
                if gained > 0:
                    round_mgr.add_coins(gained)
                    audio.play_coin_collect(c.tier)
                if c.is_collected():
                    coins.remove(c)

        if round_mgr.state == "ROUND_END":
            guild.draw(screen, round_mgr, skill_tree)
        elif round_mgr.state == "GAME_OVER":
            gameover_scene.draw(screen, round_mgr)
        else:
            offset = shake.get_offset()

            env.draw_ground(world_surf, offset)
            for mob in sorted(mobs, key=lambda m: m.y):
                mob.draw(world_surf, offset)
            day3_encounter.draw_world_layer(world_surf, offset)
            for c in coins:
                if c.state != "FLY":
                    c.draw(world_surf, offset)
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

            if day3_encounter.is_cutscene_active():
                cam_zoom, cam_fx, cam_fy = day3_encounter.get_camera_state()
                blit_zoomed(screen, world_surf, cam_zoom, focus=(cam_fx, cam_fy))
            else:
                blit_zoomed(screen, world_surf, intro.get_zoom())

            for c in coins:
                if c.state == "FLY":
                    c.draw(screen)

            draw_hud(
                screen,
                font,
                round_mgr,
                skill_tree.get_damage(),
                intro.get_hud_progress(),
                settings_hovered=(hud_settings_hovered and not settings_menu.is_open),
            )
            day3_encounter.draw_fourth_wall_overlay(screen)
            if round_mgr.state == "INTRO" and not dawn_trans.is_active():
                intro.draw(screen)

        day_end_trans.draw(screen)
        dawn_trans.draw(screen)
        if settings_menu.is_open:
            settings_menu.draw(screen, mouse_pos)
        if settings_menu.is_open or not day3_encounter.is_cutscene_active() or hud_settings_hovered:
            hand.draw(screen, mouse_pos, get_nearest_target(mouse_pos, mobs))

        pygame.display.flip()
        web_bridge.publish_frame(pygame, screen)


if __name__ == "__main__":
    main()