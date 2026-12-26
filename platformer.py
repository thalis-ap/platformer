import pygame as pg
import json
from pathlib import Path
from random import randint
from threading import Timer, Thread
from time import sleep, time
from math import sqrt

class Math:
    G = 9.81
    FPS = 60
    ETPF = 1 / FPS
    MAX_JUMP = -12
    MAX_SLIDE = 24

    INCREASE_JUMP = -0.2
    INCREASE_SLIDE = 0.2

    INITIAL_JUMP = -5
    INITIAL_SLIDE = 3

    def sign(x):
        return 1 if x > 0 else -1
    
    def closest_even(x):
        return x if x % 2 == 1 else x+1
    
    def dist(pos1, pos2):
        return sqrt((pos1[0]-pos2[0])**2 + (pos1[1]-pos2[1])**2)

class Color:
    bg = (255, 255, 255)
    player = (45, 63, 124)
    platform = (255, 0, 0)
    enemy = (0, 0, 0)
    golden = (255, 215, 0)
    blueish = (0, 20, 240)
    red = (255, 0, 0)

class WindowManager:
    def __init__(self):
        self.dimensions = pg.display.get_desktop_sizes()[0]
        self.dimensions = (self.dimensions[0], self.dimensions[1]-80)
        self.width, self.height = self.dimensions

        self.player_radius = Math.closest_even(self.width//70)
        self.enemy_radius = Math.closest_even(self.player_radius // 2)

        self.max_enemies = (self.width - 4 * self.player_radius) // (2*self.enemy_radius)

        self.center = (self.width // 2, self.height // 2)
        self.width_center, self.height_center = self.center

        self.small_font = self.height // 40
        self.big_font = self.height // 20

        self.left = 0
        self.right = self.width
        self.top = 0
        self.bottom = self.height

class CircularObject:
    def __init__(self, surface, radius, color, init_pos=(0,0)):
        self.surface = surface
        self.radius = radius
        self.color = color
        self.pos = init_pos

        self.dropping_speed = 0

    def draw(self):
        pg.draw.circle(self.surface, self.color, self.pos, self.radius)

    def go_vertical(self, px):
        self.pos = (self.pos[0], self.pos[1] + px)

    def go_horizontal(self, px):
        self.pos = (self.pos[0] + px, self.pos[1])

    def fall(self):
        self.dropping_speed += Math.G * Math.ETPF
        self.go_vertical(self.dropping_speed)

class Player(CircularObject):
    def __init__(self, surface, radius, color, init_pos=(0,0)):
        super().__init__(surface, radius, color, init_pos)
        self.jumping_speed = Math.INITIAL_JUMP
        self.horizontal_speed = Math.INITIAL_SLIDE

    def draw(self, fall=True):
        super().draw()
        if fall: super().fall()

    def move_right(self):
        self.go_horizontal(self.horizontal_speed)

    def move_left(self):
        self.go_horizontal(-self.horizontal_speed)

    def move_down(self):
        self.go_vertical(self.horizontal_speed)

    def jump(self):
        # if self.dropping_speed >= 0: 
        self.dropping_speed = self.jumping_speed

        self.increase_speeds()

    
    def increase_speeds(self):
        self.jumping_speed = max(self.jumping_speed + Math.INCREASE_JUMP, Math.MAX_JUMP) # using max due to negative numbers
        self.horizontal_speed = min(self.horizontal_speed + Math.INCREASE_SLIDE, Math.MAX_SLIDE)

class Enemy(CircularObject):
    def __init__(self, surface, radius, color, init_pos=(0, 0)):
        super().__init__(surface, radius, color, init_pos)

    def draw(self, fall=True):
        super().draw()
        if fall: super().fall()

class Prize(CircularObject):
    def __init__(self, surface, radius, color, action='', value=0, init_pos=(0, 0)):
        self.action = action
        self.value = value
        super().__init__(surface, radius, color, init_pos)

    def draw(self):
        super().draw()
        self.fall()

class Platform:
    height = 20

    def __init__(self, surface, pos):
        self.surface = surface
        self.pos = pos

    def draw(self):
        pg.draw.rect(self.surface, Color.platform, self.pos)

class Game:
    def __init__(self):
        self.config()

        self.warn_txt = ''
        self.reset()

    def reset(self):
        self.state = 1
        self.score = 0
        self.highscore = 0

        self.bombs = []
        self.bombs_total = 1
        self.bomb_thread = None  # Reset the bomb thread to avoid duplication

        self.invisible = False
        self.invisible_duration = -1
        self.invisible_time = -1

        self.load_data()
        self.state = 1
        self.start_game()

    def config(self):
        pg.init()
        pg.display.set_caption("Platform Game")

        self.wm = WindowManager()

        self.small_font = pg.font.SysFont("monospace", self.wm.small_font)
        self.big_font = pg.font.SysFont("monospace", self.wm.big_font)

        self.screen = pg.display.set_mode(self.wm.dimensions, flags=pg.WINDOWMAXIMIZED)
        self.clock = pg.time.Clock()

    def start_game(self):
        self.running = True

        # Create one time objects
        self.create_one_time_objects()

        while self.running:
            for event in pg.event.get():
                if event.type == pg.QUIT:
                    self.stop_game()
                elif event.type == pg.KEYDOWN:
                    if event.key == pg.K_SPACE or event.key == pg.K_UP:
                        if self.state == 1:
                            self.player.jump()
                        else:
                            self.reset()

                    elif event.key == pg.K_ESCAPE:
                        self.stop_game()

            keys_pressed = pg.key.get_pressed()
            if self.state == 1:      
                if keys_pressed[pg.K_RIGHT]:
                    self.player.move_right()
                if keys_pressed[pg.K_LEFT]:
                    self.player.move_left()
                if keys_pressed[pg.K_DOWN]:
                    self.player.move_down()

                self.check_collisions()
                            
            self.draw_everything()

            pg.display.flip()  
            self.clock.tick(Math.FPS) # 60 fps    

    def stop_game(self):
        self.running = False
        pg.quit()

    def player_lost(self):
        self.state = 0
        self.send_score()

    def generate_bombs(self):    
        if self.state == 1:
            rand_prize = randint(0, 5)
            if rand_prize == 0 and not self.invisible:
                self.bombs.append(Prize(self.screen, self.wm.enemy_radius, Color.blueish, 'mi', 10, (min(self.wm.right - self.wm.enemy_radius, max(self.wm.enemy_radius, randint(int(self.player.pos[0] - self.bombs_total * self.wm.enemy_radius), int(self.player.pos[0] + self.bombs_total * self.wm.enemy_radius)))), -self.wm.enemy_radius)))
            elif rand_prize >= 3:
                self.bombs.append(Prize(self.screen, self.wm.enemy_radius, Color.golden, 'gs', self.score, (min(self.wm.right - self.wm.enemy_radius, max(self.wm.enemy_radius, randint(int(self.player.pos[0] - self.bombs_total * self.wm.enemy_radius), int(self.player.pos[0] + self.bombs_total * self.wm.enemy_radius)))), -self.wm.enemy_radius)))
            self.bombs_total = min(self.score//2+1, self.wm.max_enemies)
            for i in range(self.bombs_total):
                self.bombs.append(Enemy(self.screen, self.wm.enemy_radius, Color.enemy, (min(self.wm.right - self.wm.enemy_radius, max(self.wm.enemy_radius, randint(int(self.player.pos[0] - self.bombs_total * self.wm.enemy_radius), int(self.player.pos[0] + self.bombs_total * self.wm.enemy_radius)))), -self.wm.enemy_radius)))
                sleep(randint(1,10) / (self.score+10))

    def create_one_time_objects(self):
        self.player = Player(self.screen, self.wm.player_radius, Color.player, (self.wm.width_center-self.wm.player_radius//2, self.wm.height_center-self.wm.player_radius//2))
        self.platforms = [
            Platform(self.screen, (self.wm.left, self.wm.bottom-Platform.height, self.wm.width, Platform.height)),
            Platform(self.screen, (self.wm.left, self.wm.top, self.wm.width, Platform.height)),
        ]

        self.bombs = [Enemy(self.screen, self.wm.enemy_radius, Color.enemy, (min(self.wm.right - self.wm.enemy_radius, max(self.wm.enemy_radius, randint(int(self.player.pos[0] - self.bombs_total * self.wm.enemy_radius), int(self.player.pos[0] + self.bombs_total * self.wm.enemy_radius)))), -self.wm.enemy_radius))]

    def draw_everything(self):
        self.screen.fill(Color.bg)
        
        if self.state == 1:
            labels = [
                self.big_font.render(f"Score: {self.score}", 1, Color.player),
                self.big_font.render(f"Highscore: {self.highscore}", 1, Color.player),
            ]
            self.player.draw()

            for b in self.bombs:
                b.draw()

            for p in self.platforms:
                p.draw()

            if self.invisible:
                labels.insert(0, self.big_font.render(f"You are invisible for {max(0, int(self.invisible_duration - time() + self.invisible_time))} seconds", 1, Color.blueish))
        elif self.state == 0:
            labels = [
                self.big_font.render("You lost!", 1, Color.enemy),
                self.big_font.render(f"Your score was: {self.score}", 1, Color.enemy),
                self.big_font.render(f"Highscore: {self.highscore}", 1, Color.player),
                self.big_font.render("Press Space to play again!", 1, Color.enemy),
            ]
        else:
            labels = [self.big_font.render("Ready!", 1, Color.player)]

        dist = -self.wm.big_font
        for label in labels:
            self.screen.blit(label, (self.wm.width_center - label.get_width() / 2,
                                     self.wm.height_center - label.get_height() / 2 + 2 * dist))
            dist += self.wm.big_font

        warn_label = self.big_font.render(self.warn_txt, 1, Color.red)
        self.screen.blit(warn_label, (self.wm.width_center - warn_label.get_width() / 2,
                                      self.wm.height_center - warn_label.get_height() / 2 + 2 * dist))

        
    def check_collisions(self):
        if self.player_collides_with_platform() or self.player_collides_with_bomb():
            self.player_lost()
        self.player_leaves_edge()

    def player_collides_with_platform(self):
        for p in self.platforms:
            if self.player.pos[1] + self.player.radius >= self.wm.height - p.height or self.player.pos[1] - self.player.radius <= p.height:
                return True        

    def player_collides_with_bomb(self):
        bombs_copy = self.bombs.copy()

        for b in bombs_copy:
            if Math.dist(self.player.pos, b.pos) < self.wm.player_radius + self.wm.enemy_radius:
                if isinstance(b, Prize):
                    self.reward_player(b)
                    continue
                # dont lose if you are invisible
                return not self.invisible
            
        for b in bombs_copy:
            if b.pos[1] > self.wm.height:
                self.score += 1
                self.bombs.remove(b)
        
        if len(self.bombs) == 0 and self.state == 1:
            self.bomb_thread = Thread(target=self.generate_bombs)
            self.bomb_thread.daemon = True
            self.bomb_thread.start()

    def player_leaves_edge(self):
        if self.player.pos[0] >= self.wm.width or self.player.pos[0] < 0:
            self.player.go_horizontal(Math.sign(self.player.pos[0])*(5-self.wm.width))

    def make_invisible(self, seconds):
        self.invisible = True
        self.invisible_duration = seconds
        self.invisible_time = time()
        Timer(seconds, self.make_visible).start()

    def make_visible(self):
        self.invisible = False
        self.invisible_time = -1

    def reward_player(self, b):
        # Give score
        if b.action == 'gs':
            self.score += b.value
        elif b.action == 'mi':
            self.make_invisible(b.value)
        self.bombs.remove(b)

    def load_data(self):
        save_path = Path(__file__).with_name('save_data.json')
        try:
            with save_path.open('r', encoding='utf-8') as f:
                data = json.load(f)
                self.highscore = data.get('highscore', 0)
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            self.highscore = 0

    def save_data(self):
        save_path = Path(__file__).with_name('save_data.json')
        with save_path.open('w', encoding='utf-8') as f:
            json.dump({'highscore': self.highscore}, f)

    def send_score(self):
        if self.highscore < self.score:
            self.highscore = self.score
            self.save_data()

    def get_highscore(self):
        return self.highscore

    def get_leaderboard(self):
        return {'Local': self.highscore}

if __name__ == '__main__':
    Game()
