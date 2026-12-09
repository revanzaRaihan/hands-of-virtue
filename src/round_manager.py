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
        self.state = "INTRO"

    def calculate_bill(self):
        return int(BASE_BILL * (BILL_SCALE ** (self.round_number - 1)))

    def current_funds(self):
        return self.total_coins + self.round_coins

    def add_coins(self, amount):
        self.round_coins += amount

    def start_playing(self):
        self.state = "PLAYING"

    def update(self, dt):
        if self.state != "PLAYING":
            return
        self.time_left -= dt
        if self.time_left <= 0:
            self.time_left = 0
            self.total_coins += self.round_coins
            if self.total_coins >= self.bill:
                self.total_coins -= self.bill
                self.state = "ROUND_END"
            else:
                self.state = "GAME_OVER"

    def next_round(self):
        self.round_number += 1
        self.time_left = self.duration
        self.round_coins = 0
        self.bill = self.calculate_bill()
        self.state = "INTRO"