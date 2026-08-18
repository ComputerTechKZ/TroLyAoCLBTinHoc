import pygame, random, math

class Character:
    def __init__(self, asset_dir, pose_name="marin happy pose2 outfit1", scale=0.4):
        self.dir = asset_dir
        self.scale = scale
        self.base = self._load(f"{pose_name}.webp")
        self.eyes = [self._load(f"{pose_name} eye{i}.webp") for i in range(4)]  # 0=mở → 3=nhắm
        self.mouths = [self._load(f"{pose_name} mouth{i}.webp") for i in range(4)]

        self.eye_index = 0
        self.is_blinking = False
        self.blink_stage = 0
        self.blink_step_time = 0
        self.next_blink_time = pygame.time.get_ticks() / 1000 + random.uniform(3, 6)

        self.is_talking = False
        self.mouth_index = 0
        self.last_talk_switch = 0

    def _load(self, filename):
        img = pygame.image.load(f"{self.dir}/{filename}").convert_alpha()
        if self.scale != 1.0:
            w, h = img.get_size()
            img = pygame.transform.smoothscale(img, (int(w * self.scale), int(h * self.scale)))
        return img

    def update(self, now):
        if not self.is_blinking and now >= self.next_blink_time:
            self.is_blinking = True
            self.blink_stage = 0
            self.blink_step_time = now

        if self.is_blinking and now - self.blink_step_time > 0.04:
            self.blink_step_time = now
            self.blink_stage += 1
            sequence = [0, 1, 2, 3, 2, 1, 0]
            if self.blink_stage >= len(sequence):
                self.is_blinking = False
                self.eye_index = 0
                self.next_blink_time = now + random.uniform(3, 6)
            else:
                self.eye_index = sequence[self.blink_stage]

        if self.is_talking and now - self.last_talk_switch > 0.1:
            self.mouth_index = random.randint(1, 3)  # đã verify: mouth0 = miệng đóng/mặc định, mouth1-3 = các khung miệng mở khi nói
            self.last_talk_switch = now
        elif not self.is_talking:
            self.mouth_index = 0

    def draw(self, surface, x, y, now):
        dy = y + math.sin(now * 2) * 3
        surface.blit(self.base, (x, dy))
        surface.blit(self.eyes[self.eye_index], (x, dy))
        surface.blit(self.mouths[self.mouth_index], (x, dy))
    def get_frame(self):
        """Ghép base+eyes+mouth thành 1 surface, không tự thêm hiệu ứng thở nữa."""
        frame = pygame.Surface(self.base.get_size(), pygame.SRCALPHA)
        frame.blit(self.base, (0, 0))
        frame.blit(self.eyes[self.eye_index], (0, 0))
        frame.blit(self.mouths[self.mouth_index], (0, 0))
        return frame