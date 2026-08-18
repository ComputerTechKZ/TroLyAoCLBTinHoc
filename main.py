import pygame, threading, queue, time
from character import Character
from tts_engine import generate_speech
from llm_client import ask_ai
from breathing_shader import BreathingShader

pygame.init()
pygame.mixer.init()
screen = pygame.display.set_mode((900, 700))
pygame.display.set_caption("Trợ lý ảo của Câu Lạc Bộ Tin Học")

try:
    icon = pygame.image.load("assets/icon.png")
    pygame.display.set_icon(icon)
except (pygame.error, FileNotFoundError):
    icon = pygame.image.load("assets/marin happy pose5 outfit1.webp")
    pygame.display.set_icon(icon)

clock = pygame.time.Clock()

def create_vertical_gradient(width, height, top_color, bottom_color):
    """Tao 1 Surface gradient doc, mau chuyen muot tu top_color (tren cung)
    xuong bottom_color (duoi cung). Chi tinh 1 lan luc khoi dong, sau do chi
    blit lai moi frame - neu tinh gradient tung pixel moi frame se rat cham."""
    gradient = pygame.Surface((width, height))
    for y in range(height):
        ratio = y / (height - 1)
        r = int(top_color[0] + (bottom_color[0] - top_color[0]) * ratio)
        g = int(top_color[1] + (bottom_color[1] - top_color[1]) * ratio)
        b = int(top_color[2] + (bottom_color[2] - top_color[2]) * ratio)
        pygame.draw.line(gradient, (r, g, b), (0, y), (width, y))
    return gradient

# Mau tren toi nga xanh đen, mau duoi nga tím nhẹ - hợp tone anime/tro ly ao.
# Doi 2 tuple mau nay neu muon gradient khac.
background = create_vertical_gradient(
    screen.get_width(), screen.get_height(),
    top_color=(18, 20, 40),
    bottom_color=(55, 30, 75),
)

font = pygame.font.Font("assets/font/NotoSans-VariableFont_wdth,wght.ttf", 22)
pygame.key.start_text_input()

character = Character("assets", pose_name="marin happy pose2 outfit1", scale=0.4)
frame_size = character.base.get_size()
scale = 0.4  # phải trùng scale bạn truyền cho Character ở trên
breathing = BreathingShader(
    *frame_size,
    offset1=(490 * scale, 950 * scale),   # điểm ngực, lấy từ toạ độ gốc trong wave_shader.rpy
    offset2=(490 * scale, 1250 * scale),  # điểm bụng
)

result_queue = queue.Queue()
input_text = ""
STATE_IDLE, STATE_PROCESSING, STATE_TALKING = "idle", "processing", "talking"
state = STATE_IDLE

start_time = time.time()  # moc quy chieu de tinh elapsed time nho, tranh mat do chinh xac float32 khi gui cho GPU

current_cues = []
audio_start_time = 0
total_duration = 0.0
current_translation = ""
subtitle_text = ""

def worker(user_text):
    try:
        reply_ja, reply_vi = ask_ai(user_text)
        cues = generate_speech(reply_ja, "response.wav")
        result_queue.put(("ok", {"cues": cues, "translation": reply_vi}))
    except Exception as e:
        result_queue.put(("error", str(e)))

def get_current_subtitle(translation, elapsed_seconds, total_duration):
    """Hien phu de tieng Viet dan theo ti le thoi gian da phat, vi timing goc
    (tung mora tieng Nhat tu VOICEVOX) khong khop truc tiep voi tu tieng Viet
    da dich (khac ngon ngu, khong the dong bo chinh xac tung tu)."""
    if not translation:
        return ""
    if total_duration <= 0:
        return translation
    words = translation.split()
    if not words:
        return ""
    ratio = min(elapsed_seconds / total_duration, 1.0)
    n = max(1, int(len(words) * ratio))
    return " ".join(words[:n])

def wrap_text(text, font, max_width):
    """Tach text thanh nhieu dong sao cho moi dong khi render khong vuot qua
    max_width (pixel). Pygame khong tu xuong dong nen phai tu chia thu cong."""
    words = text.split()
    if not words:
        return []
    lines = []
    current_line = words[0]
    for word in words[1:]:
        candidate = current_line + " " + word
        if font.size(candidate)[0] <= max_width:
            current_line = candidate
        else:
            lines.append(current_line)
            current_line = word
    lines.append(current_line)
    return lines

running = True
while running:
    now = time.time()

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        if state == STATE_IDLE:
            if event.type == pygame.TEXTINPUT:
                input_text += event.text
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_BACKSPACE:
                    input_text = input_text[:-1]
                elif event.key == pygame.K_RETURN and input_text.strip():
                    state = STATE_PROCESSING
                    threading.Thread(target=worker, args=(input_text,), daemon=True).start()
                    input_text = ""

    if not result_queue.empty():
        status, payload = result_queue.get()
        if status == "ok":
            current_cues = payload["cues"]
            current_translation = payload["translation"]
            total_duration = current_cues[-1].end.total_seconds() if current_cues else 0.0
            pygame.mixer.music.load("response.wav")
            pygame.mixer.music.play()
            audio_start_time = time.time()
            character.is_talking = True
            state = STATE_TALKING
        else:
            subtitle_text = f"Lỗi: {payload}"
            state = STATE_IDLE

    if state == STATE_TALKING:
        elapsed = time.time() - audio_start_time
        subtitle_text = get_current_subtitle(current_translation, elapsed, total_duration)
        if not pygame.mixer.music.get_busy():
            pygame.mixer.music.unload()  # giai phong file response.mp3, neu khong Windows se khoa file gay loi Permission denied o lan hoi tiep theo
            character.is_talking = False
            subtitle_text = ""
            current_translation = ""
            state = STATE_IDLE

    screen.blit(background, (0, 0))
    character.update(now)
    frame = character.get_frame()
    # QUAN TRONG: KHONG truyen thang epoch time (now) vao shader - GPU dung float32
    # (chi ~7 chu so chinh xac), so epoch (~1.7 ty) se lam mat het phan thap phan
    # giua cac frame (delta 0.0167s bien mat), khien hieu ung "dong" tren GPU bi dung hinh.
    shader_time = now - start_time
    warped = breathing.render(frame, shader_time)
    screen.blit(warped, (300, 100))

    if state == STATE_IDLE:
        screen.blit(font.render(input_text + "|", True, (255, 255, 255)), (50, 630))
    if subtitle_text:
        max_width = screen.get_width() - 80  # chua le 40px moi ben
        lines = wrap_text(subtitle_text, font, max_width)
        line_height = font.get_linesize()
        block_height = len(lines) * line_height
        # neo day khoi phu de o y=610 va day len tren khi co nhieu dong,
        # tranh tran xuong duoi cua so khi cau dich dai phai xuong nhieu dong
        start_y = min(560, 610 - block_height)
        for i, line in enumerate(lines):
            surf = font.render(line, True, (255, 230, 150))
            x = screen.get_width() // 2 - surf.get_width() // 2
            y = start_y + i * line_height
            screen.blit(surf, (x, y))

    pygame.display.flip()
    clock.tick(60)

pygame.quit()