from settings import ROUND_DURATION, BASE_BILL, BILL_SCALE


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
        self.combo_duration = 3.2
        self.combo_pop = 0.0
        self.state = "INTRO"

    def calculate_bill(self):
        return int(BASE_BILL * (BILL_SCALE ** (self.round_number - 1)))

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
        return min(5.0, 1.0 + (self.combo - 1) * 0.5)

    def start_playing(self):
        self.state = "PLAYING"

    def update(self, dt):
        if self.state != "PLAYING":
            return

        if self.combo > 0:
            self.combo_timer -= dt
            if self.combo_timer <= 0:
                self.reset_combo()

        if self.combo_pop > 0:
            self.combo_pop = max(0.0, self.combo_pop - dt * 6.0)

        self.time_left -= dt
        if self.time_left <= 0:
            self.time_left = 0
            self.reset_combo()
            self.state = "DAY_ENDING"

    def settle_day(self):
        self.total_coins += self.round_coins
        if self.total_coins >= self.bill:
            self.total_coins -= self.bill
            self.state = "ROUND_END"
        else:
            self.state = "GAME_OVER"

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