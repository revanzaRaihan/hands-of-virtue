from settings import (
    ROUND_DURATION,
    BASE_COMBO_DURATION,
    COMBO_MULT_STEP,
    COMBO_MULT_CAP,
    BASE_BILL,
    BILL_SCALE,
    BILL_LATE_SCALE,
    BILL_LATE_DAY,
)
from audio import audio


class RoundManager:
    def __init__(self):
        self.reset()

    def reset(self):
        self.round_number = 1
        self.duration = ROUND_DURATION
        self.time_left = self.duration
        self.round_coins = 0
        self.total_coins = 0
        self.bill = self.calculate_bill()
        self.combo = 0
        self.combo_coins = 0
        self.combo_timer = 0.0
        self.combo_duration = BASE_COMBO_DURATION
        self.combo_pop = 0.0
        self.state = "INTRO"
        self._last_warn_sec = None

    def calculate_bill(self):
        r = max(0, self.round_number - 1)
        early = min(r, BILL_LATE_DAY - 1)
        late = max(0, r - (BILL_LATE_DAY - 1))
        return int(round(BASE_BILL * (BILL_SCALE ** early) * (BILL_LATE_SCALE ** late)))

    def current_funds(self):
        return self.total_coins + self.round_coins

    def add_coins(self, amount):
        self.round_coins += amount
        if self.combo > 0:
            self.combo_coins += amount

    def register_kill(self):
        self.combo += 1
        self.combo_timer = self.combo_duration
        self.combo_pop = 1.0

    def reset_combo(self):
        self.combo = 0
        self.combo_coins = 0
        self.combo_timer = 0.0
        self.combo_pop = 0.0

    def get_multiplier(self):
        if self.combo <= 1:
            return 1.0
        return min(COMBO_MULT_CAP, round(1.0 + (self.combo - 1) * COMBO_MULT_STEP, 1))

    def start_playing(self):
        self.state = "PLAYING"

    def update(self, dt):
        if self.state != "PLAYING":
            return

        if self.combo > 0:
            self.combo_timer -= dt
            if self.combo_timer <= 0:
                if self.combo >= 2:
                    audio.play_combo_break()
                self.reset_combo()

        if self.combo_pop > 0:
            self.combo_pop = max(0.0, self.combo_pop - dt * 6.0)

        self.time_left -= dt
        if 0.0 < self.time_left <= 10.0:
            sec = int(self.time_left + 0.999)
            if sec != self._last_warn_sec and sec >= 1:
                self._last_warn_sec = sec
                audio.play_timer_tick(sec)

        if self.time_left <= 0:
            self.time_left = 0
            self.reset_combo()
            self.state = "DAY_ENDING"
            audio.play("day_end_bell")

    def settle_day(self):
        self.total_coins += self.round_coins
        if self.total_coins >= self.bill:
            self.total_coins -= self.bill
            self.state = "ROUND_END"
            audio.play("bill_paid")
        else:
            self.state = "GAME_OVER"
            audio.play("bill_failed")

    def next_round(self, duration=None, combo_duration=None):
        self.round_number += 1
        if duration is not None:
            self.duration = duration
        if combo_duration is not None:
            self.combo_duration = combo_duration
        self.time_left = self.duration
        self.round_coins = 0
        self.bill = self.calculate_bill()
        self.reset_combo()
        self.state = "INTRO"
        self._last_warn_sec = None

    def can_skip_day(self):
        return self.current_funds() >= self.bill

    def skip_day(self):
        if not self.can_skip_day():
            return False
        self.time_left = 0.0
        self.reset_combo()
        self.state = "DAY_ENDING"
        audio.play("day_end_bell")
        return True

    def load_progress(self, round_number, total_coins, duration=None, combo_duration=None):
        self.round_number = max(1, int(round_number))
        self.total_coins = max(0, int(total_coins))
        self.round_coins = 0
        self.duration = ROUND_DURATION if duration is None else float(duration)
        self.combo_duration = BASE_COMBO_DURATION if combo_duration is None else float(combo_duration)
        self.time_left = self.duration
        self.bill = self.calculate_bill()
        self.reset_combo()
        self.state = "INTRO"
        self._last_warn_sec = None