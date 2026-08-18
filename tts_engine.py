from datetime import timedelta
import requests

# URL mặc định của VOICEVOX local server
VOICEVOX_URL = "http://localhost:50021"
SPEAKER_ID = 2 


class Cue:
    """Class giả lập object Subtitle Cue tương thích với SubMaker.cues của edge-tts."""

    def __init__(self, start_ms: float, end_ms: float, content: str):
        self.start = timedelta(milliseconds=start_ms)
        self.end = timedelta(milliseconds=end_ms)
        self.content = content


def generate_speech(text, out_mp3="response.wav", speaker_id=SPEAKER_ID):
    """Hàm đồng bộ thay thế edge-tts bằng VOICEVOX.

    Giữ nguyên interface ban đầu: nhận text, xuất file âm thanh và return list
    cues.
    """
    # 1. Tạo Audio Query từ VOICEVOX Engine
    try:
        query_res = requests.post(
            f"{VOICEVOX_URL}/audio_query",
            params={"text": text, "speaker": speaker_id},
            timeout=15,
        )
    except requests.exceptions.ConnectionError:
        raise RuntimeError("Không kết nối được VOICEVOX ở localhost:50021 - kiểm tra đã bật engine chưa")
    except requests.exceptions.Timeout:
        raise RuntimeError("VOICEVOX không phản hồi sau 15s - có thể engine chưa load xong model")
    if query_res.status_code != 200:
        raise RuntimeError(f"Lỗi tạo Audio Query VOICEVOX: {query_res.text}")

    query_data = query_res.json()

    # 2. Tạo dữ liệu âm thanh (WAV) từ Audio Query
    try:
        synth_res = requests.post(
            f"{VOICEVOX_URL}/synthesis",
            params={"speaker": speaker_id},
            json=query_data,
            timeout=30,
        )
    except requests.exceptions.Timeout:
        raise RuntimeError("VOICEVOX tổng hợp âm thanh quá 30s - thử lại hoặc kiểm tra engine")
    if synth_res.status_code != 200:
        raise RuntimeError(f"Lỗi tổng hợp âm thanh VOICEVOX: {synth_res.text}")

    # Ghi file âm thanh (Lưu ý: VOICEVOX mặc định là WAV)
    with open(out_mp3, "wb") as f:
        f.write(synth_res.content)

    # 3. Chuyển đổi accent_phrases của VOICEVOX thành danh sách cues (submaker.cues)
    cues = []
    current_time_ms = 0.0

    # Cộng thời gian khoảng nghỉ đầu file (nếu có)
    current_time_ms += query_data.get("prePhonemeLength", 0.0) * 1000

    for phrase in query_data.get("accent_phrases", []):
        for mora in phrase.get("moras", []):
            mora_text = mora.get("text", "")

            # Tính tổng thời gian của âm tiết (Consonant + Vowel)
            consonant_len = mora.get("consonant_length") or 0.0
            vowel_len = mora.get("vowel_length") or 0.0
            duration_ms = (consonant_len + vowel_len) * 1000

            start_ms = current_time_ms
            end_ms = current_time_ms + duration_ms

            if mora_text:
                cues.append(Cue(start_ms, end_ms, mora_text))

            current_time_ms = end_ms

        # Cộng thời gian dừng nghỉ giữa các cụm từ (pause_mora)
        pause_mora = phrase.get("pause_mora")
        if pause_mora:
            vowel_len = pause_mora.get("vowel_length") or 0.0
            current_time_ms += vowel_len * 1000

    return cues