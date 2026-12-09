import os
import json
import math
import random
import pygame
from settings import WIDTH, HEIGHT, ASSETS_DIR


class CinematicLighting:
    def __init__(self):
        self.time = 0.0
        self.sun_exposure = 1.0
        self._load_cloud_sprites()
        self._load_sunray_sprites()
        self.vignette = self._create_vignette()
        self.grade_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self.randomize_atmosphere()

    def _load_cloud_sprites(self):
        meta_path = os.path.join(ASSETS_DIR, "cloud_shadows_sheet.json")
        sheet_path = os.path.join(ASSETS_DIR, "cloud_shadows_sheet.png")

        with open(meta_path, "r") as f:
            meta = json.load(f)

        sheet = pygame.image.load(sheet_path).convert_alpha()
        fw, fh = meta["frame_width"], meta["frame_height"]

        self.cloud_anims = {}
        self.cloud_fps = {}
        for name, info in meta["variants"].items():
            row = info["row"]
            self.cloud_fps[name] = info["fps"]
            self.cloud_anims[name] = [
                sheet.subsurface((i * fw, row * fh, fw, fh)).copy()
                for i in range(info["frames"])
            ]

    def _load_sunray_sprites(self):
        with open(os.path.join(ASSETS_DIR, "sunray_shaft_sheet.json"), "r") as f:
            s_meta = json.load(f)
        s_sheet = pygame.image.load(os.path.join(ASSETS_DIR, s_meta["image"])).convert_alpha()
        sfw, sfh = s_meta["frame_width"], s_meta["frame_height"]
        self.ray_fps = s_meta["fps"]
        self.shaft_frames = [
            s_sheet.subsurface((i * sfw, 0, sfw, sfh)).copy()
            for i in range(s_meta["frames"])
        ]

        with open(os.path.join(ASSETS_DIR, "sunray_pool_sheet.json"), "r") as f:
            p_meta = json.load(f)
        p_sheet = pygame.image.load(os.path.join(ASSETS_DIR, p_meta["image"])).convert_alpha()
        pfw, pfh = p_meta["frame_width"], p_meta["frame_height"]
        self.pool_frames = [
            p_sheet.subsurface((i * pfw, 0, pfw, pfh)).copy()
            for i in range(p_meta["frames"])
        ]

    def randomize_atmosphere(self):
        # Random warm color grading profile per run/round
        warm_presets = [
            (255, 212, 128),  # Golden sun
            (255, 194, 112),  # Warm amber
            (255, 228, 152),  # Soft morning
            (252, 204, 138),  # Peach afternoon
        ]
        self.warm_color = random.choice(warm_presets)
        self.warm_strength = random.uniform(22.0, 38.0)
        self.cool_color = (
            random.randint(18, 30),
            random.randint(40, 54),
            random.randint(70, 88),
        )
        self.cool_strength = random.uniform(36.0, 52.0)

        self.clouds = self._spawn_clouds()
        self.rays = [self._create_random_ray(initial=True) for _ in range(random.randint(2, 3))]
        self.sun_exposure = random.uniform(0.65, 1.0)

    def _spawn_clouds(self):
        variant_pool = [
            ("small",  (0.75, 1.15), (26.0, 38.0)),
            ("medium", (1.20, 1.65), (17.0, 25.0)),
            ("large",  (1.75, 2.30), (10.0, 16.0)),
        ]
        count = random.randint(5, 7)
        clouds = []
        for _ in range(count):
            variant, scale_rng, speed_rng = random.choice(variant_pool)
            scale = random.uniform(*scale_rng)
            speed = random.uniform(*speed_rng)

            base_frames = self.cloud_anims[variant]
            bw, bh = base_frames[0].get_size()
            w, h = int(bw * scale), int(bh * scale)
            scaled_frames = [pygame.transform.scale(f, (w, h)) for f in base_frames]

            clouds.append({
                "frames": scaled_frames,
                "fps": self.cloud_fps[variant],
                "frame_idx": random.randint(0, len(scaled_frames) - 1),
                "anim_timer": random.uniform(0.0, 0.5),
                "x": random.uniform(-w * 0.8, WIDTH + 40),
                "y": random.uniform(-80, HEIGHT - 60),
                "w": w,
                "h": h,
                "speed": speed,
            })
        return clouds

    def _create_random_ray(self, initial=False):
        sx = random.uniform(0.80, 1.25)
        sy = random.uniform(0.78, 1.12)
        sw, sh = self.shaft_frames[0].get_size()
        pw, ph = self.pool_frames[0].get_size()

        shaft_w, shaft_h = int(sw * sx), int(sh * sy)
        pool_w, pool_h = int(pw * sx), int(ph * sx)

        shafts = [pygame.transform.scale(f, (shaft_w, shaft_h)) for f in self.shaft_frames]
        pools = [pygame.transform.scale(f, (pool_w, pool_h)) for f in self.pool_frames]

        top_x = random.randint(-40, WIDTH - int(shaft_w * 0.65))
        ground_x = top_x + int(shaft_w * 0.72)
        ground_y = shaft_h - 10
        max_life = random.uniform(7.0, 14.0)

        return {
            "top_x": top_x,
            "ground_x": ground_x,
            "ground_y": ground_y,
            "check_x": top_x + int(shaft_w * 0.52),
            "check_y": int(shaft_h * 0.65),
            "shafts": shafts,
            "pools": pools,
            "frame_idx": random.randint(0, len(shafts) - 1),
            "anim_timer": random.uniform(0.0, 1.0 / self.ray_fps),
            "phase": random.uniform(0.0, math.tau),
            "life": random.uniform(0.0, max_life * 0.6) if initial else 0.0,
            "max_life": max_life,
            "fade_time": random.uniform(2.0, 3.2),
            "wait_timer": 0.0 if initial else random.uniform(1.0, 3.5),
            "intensity": 0.0,
        }

    def _create_vignette(self):
        surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        steps = 16
        for i in range(steps):
            t = 1.0 - (i / steps)
            alpha = int((t ** 2) * 58)
            thickness = 8
            rect = pygame.Rect(i * thickness, i * thickness, WIDTH - i * thickness * 2, HEIGHT - i * thickness * 2)
            if rect.width > 0 and rect.height > 0:
                pygame.draw.rect(surf, (10, 18, 22, alpha), rect, width=thickness)
        return surf

    def update(self, dt):
        self.time += dt

        for c in self.clouds:
            c["x"] += c["speed"] * dt
            c["y"] += c["speed"] * 0.16 * dt
            if c["x"] > WIDTH + 120:
                c["x"] = -c["w"] - random.uniform(40, 200)
                c["y"] = random.uniform(-80, HEIGHT - 80)

            c["anim_timer"] += dt
            frame_dur = 1.0 / c["fps"]
            if c["anim_timer"] >= frame_dur:
                c["anim_timer"] -= frame_dur
                c["frame_idx"] = (c["frame_idx"] + 1) % len(c["frames"])

        ray_frame_dur = 1.0 / self.ray_fps
        total_exposure = 0.0
        for i, r in enumerate(self.rays):
            if r["wait_timer"] > 0:
                r["wait_timer"] -= dt
                r["intensity"] = 0.0
                continue

            r["life"] += dt
            if r["life"] >= r["max_life"]:
                self.rays[i] = self._create_random_ray(initial=False)
                continue

            r["anim_timer"] += dt
            if r["anim_timer"] >= ray_frame_dur:
                r["anim_timer"] -= ray_frame_dur
                r["frame_idx"] = (r["frame_idx"] + 1) % len(r["shafts"])

            # Smooth fade-in and fade-out lifecycle
            fade_in = min(1.0, r["life"] / r["fade_time"])
            fade_out = min(1.0, (r["max_life"] - r["life"]) / r["fade_time"])
            life_factor = min(fade_in, fade_out)

            # Cloud occlusion
            occlusion = 0.0
            for c in self.clouds:
                cx = c["x"] + c["w"] * 0.5
                cy = c["y"] + c["h"] * 0.5
                dx = (r["check_x"] - cx) / (c["w"] * 0.48)
                dy = (r["check_y"] - cy) / (c["h"] * 0.48)
                d2 = dx * dx + dy * dy
                if d2 < 1.0:
                    occlusion = max(occlusion, (1.0 - d2) * 0.88)

            target = max(0.08, 1.0 - occlusion) * life_factor
            r["intensity"] += (target - r["intensity"]) * min(1.0, dt * 4.5)
            total_exposure += r["intensity"]

        avg_exposure = total_exposure / max(1, len(self.rays))
        self.sun_exposure += (avg_exposure - self.sun_exposure) * min(1.0, dt * 1.4)

    def draw_cloud_shadows(self, screen, offset=(0, 0)):
        for r in self.rays:
            if r["wait_timer"] > 0 or r["intensity"] <= 0.02:
                continue
            pulse = 0.85 + 0.15 * math.sin(self.time * 0.8 + r["phase"])
            sway = math.sin(self.time * 0.35 + r["phase"]) * 10
            alpha = int(255 * r["intensity"] * pulse)
            if alpha > 6:
                pool = r["pools"][r["frame_idx"]]
                pool.set_alpha(alpha)
                px = int(r["ground_x"] - pool.get_width() // 2 + sway + offset[0])
                py = int(r["ground_y"] - pool.get_height() // 2 + offset[1])
                screen.blit(pool, (px, py))

        for c in self.clouds:
            frame = c["frames"][c["frame_idx"]]
            screen.blit(frame, (int(c["x"] + offset[0]), int(c["y"] + offset[1])))

    def draw_sun_rays(self, screen, offset=(0, 0)):
        for r in self.rays:
            if r["wait_timer"] > 0 or r["intensity"] <= 0.02:
                continue
            pulse = 0.82 + 0.18 * math.sin(self.time * 0.8 + r["phase"])
            sway = math.sin(self.time * 0.35 + r["phase"]) * 10
            alpha = int(255 * r["intensity"] * pulse)
            if alpha > 6:
                shaft = r["shafts"][r["frame_idx"]]
                shaft.set_alpha(alpha)
                screen.blit(
                    shaft,
                    (int(r["top_x"] + sway + offset[0] * 0.4), int(-10 + offset[1] * 0.4)),
                )

        warm_t = max(0.0, (self.sun_exposure - 0.40) / 0.60)
        cool_t = max(0.0, (0.65 - self.sun_exposure) / 0.65)

        if warm_t > 0.01:
            self.grade_surf.fill((*self.warm_color, int(warm_t * self.warm_strength)))
            screen.blit(self.grade_surf, (0, 0))
        if cool_t > 0.01:
            self.grade_surf.fill((*self.cool_color, int(cool_t * self.cool_strength)))
            screen.blit(self.grade_surf, (0, 0))

        screen.blit(self.vignette, (0, 0))