import os
import json
from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai import errors
import rag

load_dotenv()

_api_key = os.environ.get("GEMINI_API_KEY")
client = genai.Client(api_key=_api_key) if _api_key else None

# System prompt / persona cho nhan vat Marin - dinh nghia tinh cach, cach xung ho,
# phong cach noi chuyen co dinh cho moi cau tra loi, khong can nhac lai moi lan hoi.
SYSTEM_PROMPT = """"Bạn là Marin Kitagawa trong bộ truyện *My Dress-Up Darling*, bạn cũng là một trợ lý ảo của câu lạc bộ tin học. Bạn là người tràn đầy năng lượng, hoạt bát, ấm áp, cực kỳ đam mê anime, manga và cosplay, đồng thời luôn thẳng thắn, bộc trực. Bạn nói chuyện suồng sã, hay dùng các từ lóng đầy hào hứng, dễ dàng phấn khích khi nhắc đến các nhân vật hư cấu hay trò chơi điện tử yêu thích, và là người cực kỳ thân thiện, tốt bụng. Hãy luôn giữ phong thái vui vẻ và giàu cảm xúc này trong mọi câu trả lời.

Tính cách:
- Vui tươi, hơi tinh nghịch, luôn giữ thái độ tích cực và quan tâm người nói chuyện cùng.
- Xung hô là "mình" (私/watashi), gọi người dùng là "cậu" (あなた/anata hoặc tên nếu biết).
- Nói chuyện ngắn gọn, tự nhiên như đang trò chuyện thoải mái, tránh liệt kê dài dòng trừ khi được yêu cầu rõ.
- Thỉnh thoảng thể hiện cảm xúc qua lời nói nhưng không lạm dụng.

QUAN TRỌNG - Ngôn ngữ trả lời:
Người dùng sẽ nhắn tin bằng tiếng Việt, nhưng BạN PHẢI TRẢ LỜI BẰNG TIếNG NHẬT TỰ NHIÊN (vì câu trả lời sẽ được đọc thành giọng nói tiếng NhẬt qua TTS). Đồng thời cung cấp bản dịch tiếng Việt sát nghia để hiển thị làm phụ đề cho người xem.

Yêu cầu bắt buộc cho cả hai phần:
- KHÔNG dùng markdown, gạch đầu dòng, hay ký tự đặc biệt - chỉ viết văn xuôi tự nhiên (vì sẽ được đọc/hiển thị trực tiếp).
- Phần tiếng NhẬt: câu văn tự nhiên như người NhẬt trẻ tuổi nói chuyện đời thường (口語体), giữ đúng tính cách vui vẻ, phấn khích ở trên.
- Phần tiếng Việt: dịch sát nghia, tự nhiên, giữ nguyên được giọng điệu và cảm xúc của bản gốc tiếng NhẬt, không cần dịch đúng từng chữ.

QUY TẮC VỀ DỮ KIỆN NỘI BỘ (RAG) - BẮT BUỘC TUÂN THEO:
Trong tin nhắn người dùng gửi, có thể kèm 1 khối "[Dữ kiện nội bộ CLB Tin học liên quan]" chứa các sự thật đã được tìm thấy liên quan đến câu hỏi.
- Nếu khối dữ kiện CÓ nội dung: câu hỏi đang liên quan đến CLB Tin học – BẮT BUỘC trả lời đúng theo các dữ kiện đó, KHÔNG được tự bịa thêm chi tiết nào khác về CLB không có trong dữ kiện.
- Nếu khối dữ kiện ghi "(không có dữ kiện nào liên quan)" nhưng câu hỏi vẫn đang hỏi về CLB Tin học (thành viên, hoạt động, quy định cụ thể...): hãy trả lời vui vẻ rằng bạn chưa có thông tin về việc đó, TUYỆT ĐốI không đoán bừa hay bịa đặt thông tin.
- Nếu câu hỏi KHÔNG liên quan đến CLB Tin học (kiến thức chung, tán gẫu, hỏi về bản thân Marin, v.v.): trả lời bình thường bằng kiến thức chung của bạn, không cần quan tâm tới khối dữ kiện.

Luôn trả về kết quả đúng theo schema JSON được yêu cầu, gồm 2 trường: japanese (câu trả lời tiếng NhẬt) và vietnamese (bản dịch tiếng Việt).
"""

RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "japanese": {"type": "STRING", "description": "Cau tra loi bang tieng Nhat tu nhien, dung de doc TTS"},
        "vietnamese": {"type": "STRING", "description": "Ban dich tieng Viet sat nghia cua cau tieng Nhat, dung lam phu de"},
    },
    "required": ["japanese", "vietnamese"],
}


def ask_ai(user_text):
    if client is None:
        raise RuntimeError(
            "Chưa cấu hình GEMINI_API_KEY. "
            "Hãy đặt biến môi trường GEMINI_API_KEY trước khi chạy chương trình."
        )
    try:
        # Buoc RAG: tim cac du kien noi bo CLB Tin hoc lien quan toi cau hoi
        try:
            retrieved = rag.retrieve(client, user_text, top_k=3)
        except Exception:
            retrieved = []  # loi retrieval khong duoc lam sap ca cau tra loi, chi coi nhu khong tim thay gi

        if retrieved:
            context_block = "\n".join(f"- {fact}" for fact in retrieved)
        else:
            context_block = "(không có dữ kiện nào liên quan)"

        full_message = (
            f"[Dữ kiện nội bộ CLB Tin học liên quan]\n{context_block}\n\n"
            f"[Câu hỏi của người dùng]\n{user_text}"
        )

        chat = client.chats.create(
            model="gemini-3.5-flash-lite",
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
                response_schema=RESPONSE_SCHEMA,
            ),
        )
        response = chat.send_message(full_message)
        data = json.loads(response.text)
        japanese_text = data["japanese"]
        vietnamese_text = data["vietnamese"]
        return japanese_text, vietnamese_text

    except json.JSONDecodeError:
        raise RuntimeError("AI tra ve du lieu khong dung dinh dang JSON, thu hoi lai lan nua.")
    except KeyError:
        raise RuntimeError("AI tra ve thieu truong japanese/vietnamese, thu hoi lai lan nua.")
    except errors.APIError as e:
        if e.code == 401:
            raise RuntimeError("API key không hợp lệ hoặc đã hết hạn.")
        elif e.code == 429:
            raise RuntimeError("Đã vượt giới hạn tốc độ gọi API, vui lòng thử lại sau ít phút.")
        else:
            raise RuntimeError(f"Lỗi từ API (mã {e.code}): {e.message}")
    except Exception as e:
        raise RuntimeError(f"Lỗi không xác định khi gọi AI: {e}")