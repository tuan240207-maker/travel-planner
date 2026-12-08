"""
Travel Planner - Ứng dụng lên kế hoạch du lịch
Chạy: streamlit run app.py
"""
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from xml.sax.saxutils import escape as xml_escape
import unicodedata
import html
import streamlit as st
import json
import os
import uuid
from datetime import datetime, date, timedelta
from io import BytesIO

# PDF
try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    from reportlab.lib.units import cm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False

st.set_page_config(page_title="Travel Planner", page_icon="✈️", layout="wide")

DATA_FILE = "travel_data.json"

# ==================== DATA ====================
def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {"trips": []}
    return {"trips": []}

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def time_to_min(t):
    h, m = map(int, t.split(":"))
    return h * 60 + m

def has_conflict(activities, new_start, new_end, exclude_id=None):
    ns, ne = time_to_min(new_start), time_to_min(new_end)
    for a in activities:
        if a.get("id") == exclude_id:
            continue
        s, e = time_to_min(a["start_time"]), time_to_min(a["end_time"])
        if ns < e and ne > s:
            return True
    return False

def get_trip_days(trip):
    start = datetime.strptime(trip["start_date"], "%Y-%m-%d").date()
    end = datetime.strptime(trip["end_date"], "%Y-%m-%d").date()
    days, d = [], start
    while d <= end:
        days.append(str(d))
        d += timedelta(days=1)
    return days

# ==================== DESTINATIONS DB ====================
BAC = "Miền Bắc"
TRUNG = "Miền Trung & Tây Nguyên"
NAM = "Miền Nam"


def _d(region, aka, attractions, food, entertainment, resorts):
    return {
        "region": region,
        "aka": aka,
        "attractions": attractions,
        "food": food,
        "entertainment": entertainment,
        "resorts": resorts,
    }


DESTINATIONS = {
    # ===================== MIỀN BẮC =====================
    "Hà Nội": _d(
        BAC, ["Thăng Long"],
        ["Hồ Hoàn Kiếm", "Văn Miếu Quốc Tử Giám", "Lăng Chủ tịch Hồ Chí Minh",
         "Phố cổ Hà Nội", "Hồ Tây", "Hoàng thành Thăng Long", "Chùa Hương"],
        ["Phở Thìn", "Bún chả Hương Liên", "Bánh mì 25", "Chả cá Lã Vọng",
         "Bún bò Nam Bộ", "Cà phê trứng Giảng", "Bún đậu mắm tôm"],
        ["Công viên Thủ Lệ", "Vincom Mega Mall Times City", "Nhà hát lớn Hà Nội",
         "Múa rối nước Thăng Long", "Phố đi bộ Hồ Gươm"],
        ["InterContinental Hanoi Westlake", "Sofitel Legend Metropole",
         "Hanoi La Siesta", "Sheraton Hanoi Hotel"],
    ),
    "Hải Phòng": _d(
        BAC, ["Hải Dương", "Cát Bà", "Đồ Sơn", "Lan Hạ"],
        ["Vườn quốc gia Cát Bà", "Vịnh Lan Hạ", "Bãi biển Đồ Sơn",
         "Nhà hát lớn Hải Phòng", "Khu di tích Côn Sơn - Kiếp Bạc",
         "Văn miếu Mao Điền"],
        ["Bánh đa cua", "Bánh mì cay Hải Phòng", "Nem cua bể",
         "Bánh đậu xanh Hải Dương"],
        ["Chèo kayak Vịnh Lan Hạ", "Lễ hội chọi trâu Đồ Sơn", "Công viên Tam Bạc"],
        ["Cát Bà Island Resort & Spa", "Flamingo Cát Bà Beach Resort"],
    ),
    "Tuyên Quang": _d(
        BAC, ["Hà Giang", "Đồng Văn", "Mã Pí Lèng", "Na Hang"],
        ["Cao nguyên đá Đồng Văn", "Đèo Mã Pí Lèng", "Cột cờ Lũng Cú",
         "Dinh thự họ Vương", "Cổng trời Quản Bạ", "Khu di tích Tân Trào",
         "Hồ Na Hang - Lâm Bình"],
        ["Thắng cố", "Mèn mén", "Cháo ấu tẩu", "Thịt trâu gác bếp",
         "Bánh tam giác mạch"],
        ["Lễ hội hoa tam giác mạch", "Chợ phiên Đồng Văn", "Chợ tình Khâu Vai",
         "Chèo thuyền hồ Na Hang"],
        ["Panhou Village Resort", "Homestay Thôn Tha (Quản Bạ)",
         "Homestay Mèo Vạc"],
    ),
    "Lào Cai": _d(
        BAC, ["Yên Bái", "Sa Pa", "Sapa", "Mù Cang Chải", "Y Tý"],
        ["Fansipan", "Bản Cát Cát", "Thác Bạc", "Nhà thờ đá Sa Pa",
         "Bản Tả Van", "Ruộng bậc thang Mù Cang Chải", "Đèo Khau Phạ",
         "Hồ Thác Bà"],
        ["Thắng cố", "Lợn cắp nách", "Cá hồi Sa Pa", "Rượu táo mèo",
         "Xôi ngũ sắc", "Cốm Tú Lệ"],
        ["Cáp treo Fansipan", "Trekking bản làng", "Chợ tình Sa Pa",
         "Chợ đêm Sa Pa", "Quảng trường Sa Pa"],
        ["Hotel de la Coupole - MGallery", "Victoria Sapa Resort & Spa",
         "Topas Ecolodge", "Pao's Sapa Leisure Hotel"],
    ),
    "Thái Nguyên": _d(
        BAC, ["Bắc Kạn", "Ba Bể", "Hồ Núi Cốc"],
        ["Hồ Ba Bể", "Hồ Núi Cốc", "Bảo tàng Văn hóa các dân tộc Việt Nam",
         "Đồi chè Tân Cương", "Thác Đầu Đẳng", "An toàn khu ATK Định Hóa"],
        ["Chè Thái Nguyên", "Bánh chưng Bờ Đậu", "Cá suối nướng Ba Bể",
         "Cơm lam"],
        ["Khu du lịch hồ Núi Cốc", "Chèo thuyền hồ Ba Bể", "Hái chè và thưởng trà"],
        ["Homestay Pác Ngòi (Ba Bể)", "Khu nghỉ dưỡng ven hồ Núi Cốc"],
    ),
    "Phú Thọ": _d(
        BAC, ["Vĩnh Phúc", "Hòa Bình", "Tam Đảo", "Mai Châu", "Đền Hùng"],
        ["Đền Hùng", "Tam Đảo", "Thiền viện Trúc Lâm Tây Thiên",
         "Vườn quốc gia Xuân Sơn", "Thung lũng Mai Châu", "Hồ Hòa Bình",
         "Thung Nai"],
        ["Thịt chua Thanh Sơn", "Gà đồi Tam Đảo", "Cá thính Lâm Thao",
         "Cơm lam Mai Châu", "Bê chao Mai Châu"],
        ["Flamingo Đại Lải", "Khu nước khoáng nóng Thanh Thủy",
         "Lễ hội Đền Hùng", "Bản Lác Mai Châu"],
        ["Flamingo Đại Lải Resort", "Tam Đảo Belvedere Resort",
         "Mai Châu Lodge", "Mai Châu Ecolodge"],
    ),
    "Bắc Ninh": _d(
        BAC, ["Bắc Giang", "Tây Yên Tử", "Quan họ", "Lục Ngạn"],
        ["Chùa Dâu", "Chùa Bút Tháp", "Đền Đô", "Chùa Phật Tích",
         "Khu di tích Tây Yên Tử", "Chùa Vĩnh Nghiêm", "Hồ Cấm Sơn"],
        ["Bánh phu thê Đình Bảng", "Nem Bùi", "Bánh đa Kế", "Vải thiều Lục Ngạn",
         "Gà đồi Yên Thế"],
        ["Hát dân ca Quan họ", "Làng tranh Đông Hồ", "Làng gốm Phù Lãng",
         "Làng đúc đồng Đại Bái"],
        ["Khu du lịch sinh thái Suối Mỡ", "Homestay vườn vải Lục Ngạn"],
    ),
    "Quảng Ninh": _d(
        BAC, ["Hạ Long", "Vân Đồn", "Cô Tô", "Móng Cái", "Yên Tử"],
        ["Vịnh Hạ Long", "Động Thiên Cung", "Đảo Tuần Châu", "Hang Sửng Sốt",
         "Yên Tử", "Vịnh Bái Tử Long", "Đảo Cô Tô", "Đảo Quan Lạn"],
        ["Chả mực Hạ Long", "Bún bề bề", "Sá sùng", "Ngán Vân Đồn",
         "Bánh cuốn chả mực"],
        ["Sun World Hạ Long", "Cáp treo Nữ Hoàng", "Du thuyền ngủ đêm",
         "Kayak vịnh Hạ Long", "Phố đi bộ Bãi Cháy"],
        ["Vinpearl Resort & Spa Hạ Long", "Paradise Cruise",
         "Wyndham Legend Hạ Long", "Novotel Hạ Long Bay"],
    ),
    "Ninh Bình": _d(
        BAC, ["Hà Nam", "Nam Định", "Tràng An", "Tam Cốc", "Cúc Phương"],
        ["Tràng An", "Tam Cốc - Bích Động", "Cố đô Hoa Lư", "Chùa Bái Đính",
         "Vườn quốc gia Cúc Phương", "Đầm Vân Long", "Hang Múa",
         "Nhà thờ đá Phát Diệm", "Phủ Dầy", "Vườn quốc gia Xuân Thủy"],
        ["Dê núi Ninh Bình", "Cơm cháy Ninh Bình", "Gỏi nhệch", "Phở bò Nam Định",
         "Chuối ngự Đại Hoàng", "Bánh cuốn Phủ Lý"],
        ["Chèo thuyền Tràng An", "Đạp xe Tam Cốc", "Leo Hang Múa",
         "Khu du lịch Tam Chúc", "Làng thêu Văn Lâm"],
        ["Emeralda Resort Ninh Bình", "Tam Cốc Garden Resort",
         "Hidden Charm Ninh Bình"],
    ),
    "Hưng Yên": _d(
        BAC, ["Thái Bình", "Phố Hiến", "Đồng Châu", "Ecopark"],
        ["Phố Hiến", "Đền Đa Hòa - Chử Đồng Tử", "Văn miếu Xích Đằng",
         "Chùa Keo", "Đền Trần Thái Bình", "Biển Đồng Châu"],
        ["Nhãn lồng Hưng Yên", "Gà Đông Tảo", "Chả gà Mễ Sở",
         "Bánh cáy làng Nguyễn"],
        ["Ecopark", "Lễ hội Chử Đồng Tử", "Khu du lịch sinh thái Đồng Châu"],
        ["Khu nghỉ dưỡng biển Đồng Châu"],
    ),
    "Cao Bằng": _d(
        BAC, ["Bản Giốc", "Pác Bó", "Trùng Khánh"],
        ["Thác Bản Giốc", "Động Ngườm Ngao", "Hồ Thang Hen",
         "Khu di tích Pác Bó", "Núi Mắt Thần", "Phja Oắc - Phja Đén"],
        ["Bánh cuốn Trùng Khánh", "Vịt quay 7 vị", "Hạt dẻ Trùng Khánh",
         "Phở chua Cao Bằng"],
        ["Suối Lê Nin", "Chèo bè sông Quây Sơn", "Chợ phiên Cao Bằng"],
        ["Homestay Pác Bó", "Homestay Bản Giốc"],
    ),
    "Lạng Sơn": _d(
        BAC, ["Mẫu Sơn", "Kỳ Lừa", "Hữu Nghị"],
        ["Chùa Tam Thanh", "Động Nhị Thanh", "Thành nhà Mạc", "Khu du lịch Mẫu Sơn",
         "Ải Chi Lăng", "Khu du lịch Bắc Sơn"],
        ["Phở chua Lạng Sơn", "Vịt quay Lạng Sơn", "Khâu nhục", "Lợn quay Lạng Sơn",
         "Mác mật"],
        ["Chợ đêm Kỳ Lừa", "Săn mây Mẫu Sơn", "Lễ hội Lồng Tồng"],
        ["Khu nghỉ dưỡng Mẫu Sơn"],
    ),
    "Điện Biên": _d(
        BAC, ["Điện Biên Phủ", "Mường Thanh"],
        ["Đồi A1", "Hầm Đờ Cát", "Bảo tàng Chiến thắng Điện Biên Phủ",
         "Cánh đồng Mường Thanh", "Hồ Pá Khoang", "Thành Bản Phủ"],
        ["Pa pỉnh tộp", "Xôi nếp nương", "Thịt trâu gác bếp",
         "Gạo Điện Biên"],
        ["Lễ hội hoa ban", "Hồ Pá Khoang chèo thuyền", "Chợ phiên Điện Biên"],
        ["Mường Thanh Grand Điện Biên Phủ"],
    ),
    "Lai Châu": _d(
        BAC, ["Sìn Hồ", "Ô Quy Hồ", "Putaleng", "Rồng Mây"],
        ["Đèo Ô Quy Hồ", "Cầu kính Rồng Mây", "Thác Tác Tình",
         "Đỉnh Putaleng", "Cao nguyên Sìn Hồ"],
        ["Thịt trâu gác bếp", "Gà đen Sìn Hồ", "Cá hồi Tam Đường"],
        ["Trekking Putaleng", "Săn mây Ô Quy Hồ", "Check-in Cầu kính Rồng Mây"],
        ["Homestay Sìn Hồ"],
    ),
    "Sơn La": _d(
        BAC, ["Mộc Châu", "Bản Áng", "Mường La"],
        ["Cao nguyên Mộc Châu", "Đồi chè trái tim", "Thác Dải Yếm",
         "Rừng thông Bản Áng", "Nhà tù Sơn La", "Động Sơn Mộc Hương"],
        ["Sữa bò Mộc Châu", "Chẩm chéo", "Pa pỉnh tộp", "Thịt trâu gác bếp",
         "Mận hậu Mộc Châu"],
        ["Mộc Châu Island", "Cầu kính Bạch Long", "Lễ hội hoa mận"],
        ["Homestay Bản Áng", "Homestay Mộc Châu"],
    ),

    # ===================== MIỀN TRUNG & TÂY NGUYÊN =====================
    "Thanh Hóa": _d(
        TRUNG, ["Sầm Sơn", "Pù Luông", "Thành nhà Hồ"],
        ["Thành nhà Hồ", "Biển Sầm Sơn", "Vườn quốc gia Bến En",
         "Suối cá thần Cẩm Lương", "Khu di tích Lam Kinh", "Pù Luông"],
        ["Nem chua Thanh Hóa", "Bánh gai Tứ Trụ", "Bánh răng bừa",
         "Hải sản Sầm Sơn"],
        ["FLC Sầm Sơn", "Quảng trường biển Sầm Sơn", "Hòn Trống Mái",
         "Trekking Pù Luông"],
        ["FLC Grand Hotel Sầm Sơn", "Pù Luông Retreat"],
    ),
    "Nghệ An": _d(
        TRUNG, ["Vinh", "Cửa Lò", "Pù Mát"],
        ["Khu di tích Kim Liên (Làng Sen)", "Biển Cửa Lò", "Vườn quốc gia Pù Mát",
         "Đảo Chè", "Thác Khe Kèm", "Đền Cuông"],
        ["Cháo lươn Vinh", "Súp lươn Nghệ An", "Nhút Thanh Chương",
         "Bánh mướt Nghệ An"],
        ["Quảng trường Hồ Chí Minh (Vinh)", "Bãi biển Cửa Lò", "Biển Quỳnh"],
        ["Khu nghỉ dưỡng ven biển Cửa Lò"],
    ),
    "Hà Tĩnh": _d(
        TRUNG, ["Thiên Cầm", "Đồng Lộc", "Vũ Quang"],
        ["Ngã ba Đồng Lộc", "Chùa Hương Tích", "Biển Thiên Cầm",
         "Khu lưu niệm Nguyễn Du", "Hồ Kẻ Gỗ", "Vườn quốc gia Vũ Quang"],
        ["Kẹo cu đơ", "Mực nhảy Vũng Áng", "Cam bù Hương Sơn"],
        ["Chèo thuyền hồ Kẻ Gỗ", "Biển Xuân Thành", "Biển Thiên Cầm"],
        ["Khu nghỉ dưỡng biển Thiên Cầm"],
    ),
    "Quảng Trị": _d(
        TRUNG, ["Quảng Bình", "Phong Nha", "Đồng Hới", "Kẻ Bàng", "Sơn Đoòng"],
        ["Động Phong Nha", "Động Thiên Đường", "Hang Sơn Đoòng",
         "Thành cổ Quảng Trị", "Địa đạo Vịnh Mốc",
         "Cầu Hiền Lương - sông Bến Hải", "Biển Nhật Lệ"],
        ["Cháo canh Quảng Bình", "Bánh ướt Đông Hà", "Bánh xèo Quảng Bình"],
        ["Hang Tối - Sông Chày", "Suối nước Moọc", "Biển Đá Nhảy",
         "Biển Cửa Việt"],
        ["Phong Nha Farmstay", "Chày Lập Farmstay", "Sun Spa Resort Đồng Hới"],
    ),
    "Huế": _d(
        TRUNG, ["Thừa Thiên Huế", "Lăng Cô", "Sông Hương"],
        ["Đại Nội Huế", "Chùa Thiên Mụ", "Lăng Khải Định", "Lăng Tự Đức",
         "Cầu Trường Tiền", "Sông Hương", "Đầm Lập An"],
        ["Bún bò Huế", "Bánh bèo - nậm - lọc", "Cơm hến", "Chè Huế",
         "Bánh khoái"],
        ["Nghe ca Huế trên sông Hương", "Chợ Đông Ba", "Biển Thuận An",
         "Suối khoáng nóng Thanh Tân"],
        ["Azerai La Residence", "Banyan Tree Lăng Cô", "Angsana Lăng Cô",
         "Vedana Lagoon Resort & Spa"],
    ),
    "Đà Nẵng": _d(
        TRUNG, ["Quảng Nam", "Hội An", "Mỹ Sơn", "Cù Lao Chàm", "Sơn Trà"],
        ["Cầu Rồng", "Bà Nà Hills", "Bãi biển Mỹ Khê", "Ngũ Hành Sơn",
         "Phố cổ Hội An", "Thánh địa Mỹ Sơn", "Bán đảo Sơn Trà", "Cù Lao Chàm"],
        ["Mì Quảng", "Bánh xèo", "Bánh tráng cuốn thịt heo", "Cao lầu Hội An",
         "Cơm gà Hội An", "Bánh mì Phượng"],
        ["Asia Park", "Công viên nước Núi Thần Tài", "Cầu Vàng",
         "Cầu Tình Yêu", "Chợ đêm Hội An", "Thả đèn hoa đăng sông Hoài"],
        ["Furama Resort Đà Nẵng", "InterContinental Danang Sun Peninsula",
         "TIA Wellness Resort", "Hyatt Regency Danang Resort",
         "Four Seasons Resort The Nam Hải", "Anantara Hội An"],
    ),
    "Quảng Ngãi": _d(
        TRUNG, ["Kon Tum", "Lý Sơn", "Măng Đen", "Sơn Mỹ"],
        ["Đảo Lý Sơn", "Thiên Ấn niêm hà", "Khu chứng tích Sơn Mỹ",
         "Cổng Tò Vò", "Nhà rông Kon Tum", "Cầu treo Kon Klor",
         "Khu du lịch Măng Đen"],
        ["Don Quảng Ngãi", "Cá bống sông Trà", "Tỏi Lý Sơn", "Gà nướng cơm lam"],
        ["Rừng thông Măng Đen", "Hồ Đăk Ke", "Lặn ngắm san hô Lý Sơn"],
        ["Homestay Lý Sơn", "Khu nghỉ dưỡng Măng Đen"],
    ),
    "Gia Lai": _d(
        TRUNG, ["Bình Định", "Quy Nhơn", "Pleiku", "Biển Hồ"],
        ["Eo Gió", "Kỳ Co", "Tháp Đôi", "Ghềnh Ráng Tiên Sa", "Biển Hồ (Pleiku)",
         "Thác Phú Cường", "Núi lửa Chư Đăng Ya", "Tháp Bánh Ít"],
        ["Bún chả cá Quy Nhơn", "Bánh xèo tôm nhảy", "Nem chợ Huyện",
         "Bánh ít lá gai", "Phở khô Gia Lai"],
        ["Bãi Xép", "Hòn Khô", "Quảng trường Đại Đoàn Kết (Pleiku)",
         "Lặn ngắm san hô Kỳ Co"],
        ["Anantara Quy Nhơn Villas", "AVANI Quy Nhơn Resort", "Casa Marina Resort",
         "FLC Luxury Resort Quy Nhơn"],
    ),
    "Khánh Hòa": _d(
        TRUNG, ["Nha Trang", "Ninh Thuận", "Phan Rang", "Cam Ranh", "Vĩnh Hy"],
        ["Tháp Bà Ponagar", "Hòn Mun", "Bãi biển Nha Trang", "Vịnh Vĩnh Hy",
         "Vườn quốc gia Núi Chúa", "Tháp Po Klong Garai", "Đồi cát Nam Cương",
         "Hang Rái"],
        ["Nem nướng Ninh Hòa", "Bún chả cá", "Bánh căn", "Bún sứa",
         "Nho Ninh Thuận", "Cừu nướng Ninh Thuận"],
        ["Vinpearl Land Nha Trang", "Tắm bùn khoáng Tháp Bà", "I-Resort",
         "Lặn biển Hòn Mun", "Dù lượn trên biển"],
        ["Vinpearl Resort Nha Trang", "Amiana Resort", "Six Senses Ninh Vân Bay",
         "Alma Resort Cam Ranh"],
    ),
    "Lâm Đồng": _d(
        TRUNG, ["Đà Lạt", "Bình Thuận", "Phan Thiết", "Mũi Né", "Đắk Nông",
                "Gia Nghĩa"],
        ["Hồ Xuân Hương", "Thung lũng Tình Yêu", "Dinh Bảo Đại", "Chợ Đà Lạt",
         "Đồi chè Cầu Đất", "Thác Datanla", "Đồi cát Mũi Né", "Suối Tiên Mũi Né",
         "Tháp Chàm Pôshanu", "Công viên địa chất Đắk Nông", "Thác Dray Sap",
         "Hải đăng Kê Gà"],
        ["Bánh căn", "Bánh mì xíu mại", "Lẩu gà lá é", "Bánh ướt lòng gà",
         "Nem nướng Bà Hùng", "Lẩu thả Phan Thiết"],
        ["Làng Cù Lần", "Máng trượt Datanla", "Quảng trường Lâm Viên",
         "Trượt cát Mũi Né", "Lướt ván diều Mũi Né"],
        ["Ana Mandara Villas Dalat", "Dalat Palace Heritage Hotel",
         "Terracotta Hotel & Resort", "Pandanus Resort Mũi Né",
         "Sea Links Beach Hotel"],
    ),
    "Đắk Lắk": _d(
        TRUNG, ["Phú Yên", "Buôn Ma Thuột", "Tuy Hòa", "Hồ Lắk", "Buôn Đôn"],
        ["Buôn Đôn", "Thác Dray Nur", "Hồ Lắk", "Bảo tàng Thế giới Cà phê",
         "Gành Đá Đĩa", "Mũi Điện (Đại Lãnh)", "Bãi Xép Phú Yên", "Vịnh Xuân Đài"],
        ["Cà phê Buôn Ma Thuột", "Cơm lam gà nướng", "Mắt cá ngừ đại dương",
         "Bánh hỏi lòng heo", "Sò huyết Ô Loan"],
        ["Lễ hội Cà phê Buôn Ma Thuột", "Đầm Ô Loan", "Bãi Môn"],
        ["Lak Resort", "Lak Tented Camp"],
    ),

    # ===================== MIỀN NAM =====================
    "Hồ Chí Minh": _d(
        NAM, ["Sài Gòn", "Bình Dương", "Bà Rịa - Vũng Tàu", "Vũng Tàu",
              "Côn Đảo", "Hồ Tràm"],
        ["Dinh Độc Lập", "Chợ Bến Thành", "Nhà thờ Đức Bà",
         "Bitexco Financial Tower", "Bảo tàng Chứng tích Chiến tranh",
         "Bưu điện Trung tâm Sài Gòn", "Địa đạo Củ Chi",
         "Tượng Chúa Kitô Vũng Tàu", "Nhà tù Côn Đảo", "Bạch Dinh"],
        ["Bánh mì Huỳnh Hoa", "Phở Lệ", "Cơm tấm Sài Gòn", "Bánh xèo 46A",
         "Hủ tiếu Nam Vang", "Bánh khọt Vũng Tàu", "Lẩu cá đuối Vũng Tàu"],
        ["Landmark 81", "Suối Tiên", "Phố đi bộ Nguyễn Huệ", "Đầm Sen",
         "Thảo Cầm Viên Sài Gòn", "Đại Nam Văn Hiến"],
        ["Rex Hotel", "Caravelle Saigon", "Park Hyatt Saigon",
         "The Grand Hồ Tràm", "Six Senses Côn Đảo"],
    ),
    "Cần Thơ": _d(
        NAM, ["Sóc Trăng", "Hậu Giang", "Ninh Kiều", "Cái Răng"],
        ["Bến Ninh Kiều", "Chợ nổi Cái Răng", "Nhà cổ Bình Thủy", "Chùa Ông",
         "Thiền viện Trúc Lâm Phương Nam", "Chùa Dơi (Sóc Trăng)",
         "Chợ nổi Ngã Bảy", "Khu bảo tồn Lung Ngọc Hoàng"],
        ["Lẩu mắm", "Bánh cống Sóc Trăng", "Bún nước lèo Sóc Trăng",
         "Bánh pía Sóc Trăng", "Nem nướng Cái Răng"],
        ["Vườn cò Bằng Lăng", "Du thuyền sông Hậu", "Làng du lịch Mỹ Khánh",
         "Chợ đêm Ninh Kiều"],
        ["Victoria Cần Thơ Resort", "Azerai Cần Thơ",
         "Mường Thanh Luxury Cần Thơ"],
    ),
    "Đồng Nai": _d(
        NAM, ["Bình Phước", "Biên Hòa", "Cát Tiên", "Trị An", "Bà Rá"],
        ["Vườn quốc gia Cát Tiên", "Khu du lịch Bửu Long", "Văn miếu Trấn Biên",
         "Núi Bà Rá", "Hồ Trị An", "Chiến khu Đ"],
        ["Bưởi Tân Triều", "Cá lăng Trị An", "Hạt điều Bình Phước"],
        ["Thác Giang Điền", "Chèo thuyền hồ Trị An", "Làng bưởi Tân Triều"],
        ["Khu sinh thái Cát Tiên"],
    ),
    "Tây Ninh": _d(
        NAM, ["Long An", "Núi Bà Đen", "Đồng Tháp Mười", "Dầu Tiếng"],
        ["Núi Bà Đen", "Tòa thánh Cao Đài", "Hồ Dầu Tiếng",
         "Vườn quốc gia Lò Gò - Xa Mát", "Khu đất ngập nước Láng Sen"],
        ["Bánh tráng phơi sương", "Bánh canh Trảng Bàng", "Muối tôm Tây Ninh",
         "Bò tơ Tây Ninh"],
        ["Cáp treo Núi Bà Đen", "Sun World Núi Bà Đen", "Khu du lịch Ma Thiên Lãnh"],
        ["Khu nghỉ dưỡng hồ Dầu Tiếng"],
    ),
    "Vĩnh Long": _d(
        NAM, ["Bến Tre", "Trà Vinh", "Cồn Phụng", "An Bình"],
        ["Cù lao An Bình", "Ao Bà Om", "Chùa Âng", "Cồn Phụng", "Biển Ba Động"],
        ["Bánh tét Trà Cuốn", "Bún nước lèo Trà Vinh", "Kẹo dừa Bến Tre",
         "Chôm chôm Vĩnh Long"],
        ["Đi xuồng ba lá", "Du thuyền sông Cổ Chiên",
         "Tham quan lò kẹo dừa", "Vườn trái cây Vĩnh Long"],
        ["Homestay Cù lao An Bình"],
    ),
    "Đồng Tháp": _d(
        NAM, ["Tiền Giang", "Mỹ Tho", "Sa Đéc", "Cái Bè", "Tràm Chim"],
        ["Vườn quốc gia Tràm Chim", "Làng hoa Sa Đéc", "Khu du lịch Gáo Giồng",
         "Khu di tích Xẻo Quýt", "Cồn Thới Sơn", "Chùa Vĩnh Tràng",
         "Chợ nổi Cái Bè"],
        ["Hủ tiếu Mỹ Tho", "Nem Lai Vung", "Cá lóc nướng trui",
         "Xoài cát Hòa Lộc"],
        ["Đi xuồng Cồn Thới Sơn", "Nghe đờn ca tài tử", "Vườn trái cây Cái Bè"],
        ["Mekong Lodge", "Homestay Cái Bè"],
    ),
    "An Giang": _d(
        NAM, ["Kiên Giang", "Phú Quốc", "Rạch Giá", "Hà Tiên", "Châu Đốc",
              "Trà Sư"],
        ["Bãi Sao", "Bãi Dài", "Làng chài Hàm Ninh", "Cáp treo Hòn Thơm",
         "Núi Sam", "Miếu Bà Chúa Xứ", "Rừng tràm Trà Sư", "Núi Cấm",
         "Mũi Nai Hà Tiên"],
        ["Gỏi cá trích", "Bún quậy", "Nhum biển", "Hải sản tươi sống",
         "Bún cá Châu Đốc", "Mắm Châu Đốc"],
        ["VinWonders Phú Quốc", "Grand World Phú Quốc", "Vinpearl Safari",
         "Chợ đêm Dinh Cậu", "Sun World Hòn Thơm", "Chèo xuồng rừng tràm Trà Sư"],
        ["JW Marriott Phú Quốc Emerald Bay", "Vinpearl Resort & Spa Phú Quốc",
         "Salinda Resort Phú Quốc", "InterContinental Phu Quoc Long Beach"],
    ),
    "Cà Mau": _d(
        NAM, ["Bạc Liêu", "Đất Mũi", "U Minh"],
        ["Mũi Cà Mau", "Vườn quốc gia U Minh Hạ", "Hòn Đá Bạc",
         "Nhà Công tử Bạc Liêu", "Vườn chim Bạc Liêu", "Chùa Xiêm Cán"],
        ["Cua Cà Mau", "Bánh tằm bì", "Mật ong U Minh", "Lẩu mắm"],
        ["Cột mốc tọa độ quốc gia GPS 0001", "Cánh đồng điện gió Bạc Liêu",
         "Chèo xuồng rừng tràm U Minh"],
        ["Homestay Đất Mũi"],
    ),
}

# ==================== PDF ====================
def _get_font():
    paths = [
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ]
    for p in paths:
        if os.path.exists(p):
            try:
                pdfmetrics.registerFont(TTFont("VNFont", p))
                return "VNFont"
            except Exception:
                pass
    return "Helvetica"

def export_trip_pdf(trip):
    if not HAS_REPORTLAB:
        return None
    font = _get_font()
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    y = height - 2 * cm

    def line(text, size=11):
        nonlocal y
        if y < 2 * cm:
            c.showPage()
            y = height - 2 * cm
        c.setFont(font, size)
        c.drawString(2 * cm, y, text)
        y -= size + 5

    line(f"CHUYẾN ĐI: {trip['name']}", 16)
    line(f"Địa điểm: {trip['destination']}", 12)
    line(f"Thời gian: {trip['start_date']} -> {trip['end_date']}", 12)
    line(f"Ngân sách: {trip.get('budget', 0):,.0f} VNĐ | Thành viên: {trip.get('members', 1)}", 12)
    y -= 10

    line("LỊCH TRÌNH", 14)
    schedule = trip.get("schedule", {})
    for day in sorted(schedule.keys()):
        line(f"--- {day} ---", 12)
        for a in sorted(schedule[day], key=lambda x: x.get("start_time", "")):
            line(f"  {a.get('start_time','')} - {a.get('end_time','')}: "
                 f"{a.get('name','')} @ {a.get('location','')}", 10)
    y -= 10

    line("CHI PHÍ", 14)
    expenses = trip.get("expenses", [])
    total = sum(e["amount"] for e in expenses)
    for e in expenses:
        line(f"  [{e['category']}] {e['note']}: {e['amount']:,.0f} VNĐ", 10)
    line(f"  TONG CONG: {total:,.0f} VNĐ", 11)

    c.save()
    buf.seek(0)
    return buf.getvalue()

# ==================== PAGE 1: HOME ====================

def go_to_trips():
    st.session_state.nav_page = "📋 Chuyến đi của tôi"


def go_to_explore():
    city = st.session_state.get("home_city", "")
    st.session_state.explore_search = city
    st.session_state.nav_page = "🔍 Khám phá địa điểm"


def go_to_schedule():
    st.session_state.nav_page = "📅 Lập lịch trình"



def page_home(data):
    # ==================== CSS ====================
    st.markdown("""
    <style>
    .stApp {
        background-color: #f3f7fd;
    }

    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
    }

    .hero {
        background: linear-gradient(120deg, #0756a8, #1688e8);
        padding: 35px;
        border-radius: 20px;
        color: white;
        margin-bottom: 25px;
        box-shadow: 0 8px 25px rgba(0, 80, 160, 0.15);
    }

    .hero h1 {
        color: white;
        font-size: 35px;
        font-weight: 800;
    }

    .hero p {
        color: #e5f2ff;
        font-size: 16px;
    }

    .stat-card {
        background: white;
        padding: 22px;
        border-radius: 16px;
        border: 1px solid #e1eaf5;
        box-shadow: 0 3px 12px rgba(0, 50, 100, 0.05);
        min-height: 120px;
    }

    .stat-title {
        color: #64748b;
        font-size: 14px;
    }

    .stat-number {
        color: #0756a8;
        font-size: 28px;
        font-weight: 800;
        margin-top: 8px;
    }

    .section-title {
        color: #123b66;
        font-size: 22px;
        font-weight: 750;
        margin-top: 25px;
        margin-bottom: 12px;
    }

    .trip-card {
        background: white;
        padding: 18px;
        border-radius: 15px;
        border: 1px solid #e1eaf5;
        margin-bottom: 10px;
    }

    div.stButton > button {
        border-radius: 10px;
        font-weight: 600;
    }

/* ===== FIX TOÀN BỘ CHỮ BỊ MỜ TRONG NỘI DUNG ===== */

/* Chữ trong nội dung Markdown */
.stApp [data-testid="stMarkdownContainer"] p,
.stApp [data-testid="stMarkdownContainer"] span,
.stApp [data-testid="stMarkdownContainer"] div,
.stApp [data-testid="stMarkdownContainer"] strong {
    color: #344054 !important;
}

/* Tiêu đề */
.stApp [data-testid="stMarkdownContainer"] h1,
.stApp [data-testid="stMarkdownContainer"] h2,
.stApp [data-testid="stMarkdownContainer"] h3 {
    color: #0756a8 !important;
}

/* Chữ hiển thị số liệu */
.stApp [data-testid="stMetricLabel"],
.stApp [data-testid="stMetricValue"] {
    color: #123b66 !important;
}

/* Giữ chữ trắng trong phần banner xanh */
.stApp .hero,
.stApp .hero h1,
.stApp .hero p {
    color: white !important;
}



/* ===== FIX CHỮ TRANG CHỦ - ƯU TIÊN CAO ===== */

/* Chữ tất cả các nút */
.stApp div.stButton > button,
.stApp div.stButton > button *,
.stApp div.stButton > button p {
    color: #FFFFFF !important;
    font-weight: 700 !important;
    opacity: 1 !important;
    -webkit-text-fill-color: #FFFFFF !important;
}

/* Nút tạo chuyến đi */
.stApp div.stButton > button[kind="primary"] {
    background-color: #D64050 !important;
    color: #FFFFFF !important;
}

/* Nút khám phá và lập lịch trình */
.stApp div.stButton > button[kind="secondary"] {
    background-color: #292724 !important;
    color: #FFFFFF !important;
}

/* Khung thông báo chuyến đi gần đây */
.stApp [data-testid="stAlert"] {
    background-color: #1E293B !important;
}

/* Ép chữ bên trong thông báo thành trắng sáng */
.stApp [data-testid="stAlert"] *,
.stApp [data-testid="stAlert"] p,
.stApp [data-testid="stAlert"] span {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    font-weight: 600 !important;
    opacity: 1 !important;
}

/* Chữ phụ */
.stApp [data-testid="stCaptionContainer"] {
    color: #475569 !important;
    opacity: 1 !important;
}



    </style>
    """, unsafe_allow_html=True)

    trips = sorted(
        data.get("trips", []),
        key=lambda t: t.get("created_at", ""),
        reverse=True
    )

    # ==================== HERO ====================
    st.markdown("""
    <div class="hero">
        <p>YOUR JOURNEY STARTS HERE</p>
        <h1>✈️ Travel Planner</h1>
        <p>
            Lên kế hoạch, khám phá những vùng đất mới
            và quản lý chuyến đi của bạn tại một nơi.
        </p>
    </div>
    """, unsafe_allow_html=True)

    # ==================== STATISTICS ====================
    total_trips = len(trips)

    total_places = sum(
        len(day_activities)
        for trip in trips
        for day_activities in trip.get("schedule", {}).values()
    )

    total_budget = sum(
        trip.get("budget", 0)
        for trip in trips
    )

    total_members = sum(
        trip.get("members", 1)
        for trip in trips
    )

    st.markdown('<div class="section-title">📊 Tổng quan hoạt động</div>',
                unsafe_allow_html=True)

    c1, c2, c3, c4 = st.columns(4)

    stats = [
        (c1, "✈️ Tổng chuyến đi", total_trips),
        (c2, "📍 Hoạt động đã lên lịch", total_places),
        (c3, "👥 Tổng thành viên", total_members),
        (c4, "💰 Tổng ngân sách", f"{total_budget:,.0f} đ")
    ]

    for col, label, value in stats:
        with col:
            st.markdown(f"""
            <div class="stat-card">
                <div class="stat-title">{label}</div>
                <div class="stat-number">{value}</div>
            </div>
            """, unsafe_allow_html=True)

    # ==================== QUICK ACTIONS ====================
    st.markdown('<div class="section-title">⚡ Truy cập nhanh</div>',
                unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3)

    with c1:
        st.button(
            "➕ Tạo chuyến đi mới",
            use_container_width=True,
            type="primary",
            on_click=go_to_trips
        )

    with c2:
        st.button(
            "🔍 Khám phá địa điểm",
            use_container_width=True,
            on_click=go_to_explore
        )

    with c3:
        st.button(
            "📅 Lập lịch trình",
            use_container_width=True,
            on_click=go_to_schedule
        )

    # ==================== RECENT TRIPS ====================
    st.markdown('<div class="section-title">🧳 Chuyến đi gần đây</div>',
                unsafe_allow_html=True)

    if trips:
        for trip in trips[:3]:
            with st.container(border=True):
                c1, c2 = st.columns([4, 1])

                with c1:
                    st.markdown(f"### ✈️ {trip['name']}")
                    st.write(f"📍 {trip['destination']}")
                    st.caption(
                        f"📅 {trip['start_date']} → {trip['end_date']}"
                    )
                    st.write(
                        f"💰 Ngân sách: {trip.get('budget', 0):,.0f} VNĐ"
                    )

                with c2:
                    st.write("")
                    st.write("")
                    st.button(
                        "📅 Xem lịch trình",
                        key=f"home_schedule_{trip['id']}",
                        use_container_width=True,
                        on_click=go_to_schedule
                    )
    else:
        st.info("Bạn chưa có chuyến đi nào. Hãy tạo chuyến đi đầu tiên!")

    # ==================== EXPLORE DESTINATIONS ====================
    st.markdown('<div class="section-title">🌍 Khám phá điểm đến</div>',
                unsafe_allow_html=True)

    st.write("Chọn một thành phố để tìm kiếm các địa điểm thú vị.")

    cities = list(DESTINATIONS.keys())

    st.selectbox(
        "📍 Chọn thành phố",
        cities,
        key="home_city"
    )

    st.button(
        "🔎 Khám phá thành phố này",
        use_container_width=True,
        type="primary",
        on_click=go_to_explore
    )

    # ==================== FOOTER ====================
    st.markdown("---")
    st.markdown(
        "<center style='color:#718096;'>"
        "✈️ Travel Planner | Plan your trip, enjoy your journey!"
        "</center>",
        unsafe_allow_html=True
    )



# ==================== PAGE 2: EXPLORE ====================
EXPLORE_CSS = """
<style>
.stApp { background-color: #f3f7fd; }
.block-container { padding-top: 2rem; padding-bottom: 2rem; }

.hero {
    background: linear-gradient(120deg, #0756a8, #1688e8);
    padding: 35px; border-radius: 20px; color: white;
    margin-bottom: 25px; box-shadow: 0 8px 25px rgba(0, 80, 160, 0.15);
}
.hero h1 { color: white; font-size: 35px; font-weight: 800; }
.hero p { color: #e5f2ff; font-size: 16px; }

.stat-card {
    background: white; padding: 22px; border-radius: 16px;
    border: 1px solid #e1eaf5; box-shadow: 0 3px 12px rgba(0, 50, 100, 0.05);
    min-height: 120px;
}
.stat-title { color: #64748b; font-size: 14px; }
.stat-number { color: #0756a8; font-size: 28px; font-weight: 800; margin-top: 8px; }

.section-title {
    color: #123b66; font-size: 22px; font-weight: 750;
    margin-top: 25px; margin-bottom: 12px;
}

.phead {
    background: linear-gradient(120deg, #0756a8, #1688e8);
    color: white; border-radius: 16px; padding: 16px 22px;
    margin: 26px 0 12px; display: flex; justify-content: space-between;
    align-items: center; box-shadow: 0 6px 18px rgba(0, 80, 160, 0.14);
}
.phead .pn { font-size: 20px; font-weight: 800; }
.phead .pa { font-size: 13px; color: #d6e9ff; margin-top: 3px; }
.phead .pr { text-align: right; font-size: 13px; color: #e5f2ff; }
.phead .rb {
    display: inline-block; background: rgba(255,255,255,.18);
    padding: 3px 12px; border-radius: 999px; font-weight: 700; margin-bottom: 4px;
}

.pcard {
    background: white; border: 1px solid #e1eaf5; border-radius: 14px;
    padding: 14px 16px; display: flex; gap: 12px; align-items: center;
    box-shadow: 0 2px 8px rgba(0, 50, 100, 0.05); margin-top: 6px;
    min-height: 74px;
}
.pemoji {
    width: 42px; height: 42px; border-radius: 12px; flex: 0 0 42px;
    display: flex; align-items: center; justify-content: center; font-size: 21px;
}
.pname { color: #123b66; font-weight: 700; font-size: 15px; line-height: 1.3; }
.pcat { display: inline-block; margin-top: 4px; padding: 2px 10px;
        border-radius: 999px; font-size: 11px; font-weight: 700; }

/* Nhãn ô nhập liệu: ép màu đậm để không chìm trên nền sáng */
[data-testid="stWidgetLabel"],
[data-testid="stWidgetLabel"] p,
[data-testid="stWidgetLabel"] label,
.stTextInput label, .stNumberInput label, .stDateInput label,
.stSelectbox label, .stTextArea label, .stTimeInput label {
    color: #123b66 !important;
    font-weight: 600;
}

div.stButton > button { border-radius: 10px; font-weight: 600; }
</style>
"""

EXPLORE_CATS = {
    "attractions": ("🏛️", "Tham quan", "#e6f1fd", "#0756a8"),
    "food": ("🍜", "Ăn uống", "#fdebed", "#d6404f"),
    "entertainment": ("🎢", "Vui chơi", "#fff4e0", "#b26a00"),
    "resorts": ("🏨", "Nghỉ dưỡng", "#e8eaf6", "#123b66"),
}
EXPLORE_CAT_FILTER = {
    "Tất cả": None,
    "🏛️ Tham quan": "attractions",
    "🍜 Ăn uống": "food",
    "🎢 Vui chơi": "entertainment",
    "🏨 Nghỉ dưỡng": "resorts",
}
EXPLORE_REGION_FILTER = ["Tất cả", "Miền Bắc", "Miền Trung & Tây Nguyên", "Miền Nam"]
EXPLORE_PER_PAGE = 4  # số tỉnh/thành mỗi trang


def _norm(text):
    """Bỏ dấu + chữ thường, để gõ 'da lat' vẫn ra 'Đà Lạt'."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def explore_search_results(query, cat_key, region):
    """Trả về {tỉnh: [(cat, place), ...]} theo thứ tự trong DESTINATIONS."""
    q = _norm(query.strip())
    cats = [cat_key] if cat_key else list(EXPLORE_CATS.keys())
    out = {}
    for prov, info in DESTINATIONS.items():
        if region != "Tất cả" and info.get("region") != region:
            continue
        prov_hit = bool(q) and (
            q in _norm(prov) or any(q in _norm(a) for a in info.get("aka", []))
        )
        items = []
        for cat in cats:
            for place in info.get(cat, []):
                if not q or prov_hit or q in _norm(place):
                    items.append((cat, place))
        if items:
            out[prov] = items
    return out



def _add_place_form(data, ap):
    """Form thêm địa điểm và chi phí vào lịch trình."""
    trips = data["trips"]

    names = [f"{t['name']} ({t['destination']})" for t in trips]

    idx = st.selectbox(
        "✈️ Chọn chuyến đi",
        range(len(names)),
        format_func=lambda i: names[i],
        key="explore_trip_sel"
    )

    trip = trips[idx]
    days = get_trip_days(trip)

    st.markdown(
        f"Thêm **{ap['place']}** ({ap['city']}) "
        f"vào chuyến **{trip['name']}**"
    )

    with st.form("add_from_explore"):

        day = st.selectbox(
            "📅 Ngày",
            days,
            format_func=lambda d: f"Ngày {days.index(d) + 1}: {d}"
        )

        c1, c2 = st.columns(2)

        with c1:
            st_time = st.time_input(
                "Bắt đầu",
                value=datetime.strptime("09:00", "%H:%M").time()
            )

        with c2:
            en_time = st.time_input(
                "Kết thúc",
                value=datetime.strptime("10:00", "%H:%M").time()
            )

        note = st.text_input(
            "📝 Ghi chú",
            placeholder="Không bắt buộc"
        )

        # ================= CHI PHÍ =================
        st.markdown("### 💰 Dự toán chi phí")

        # Số người tham gia
        so_nguoi = st.number_input(
            "👥 Số người tham gia",
            min_value=1,
            value=int(trip.get("members", 1)),
            step=1
        )

        # Giá tiền một người
        gia_moi_nguoi = st.number_input(
            "💵 Chi phí cho một người (VNĐ)",
            min_value=0,
            value=0,
            step=10000
        )

        tong_tien = int(so_nguoi * gia_moi_nguoi)

        st.info(
            f"🧮 Tổng chi phí: **{tong_tien:,.0f} VNĐ**"
        )

        ok = st.form_submit_button(
            "➕ Thêm vào lịch trình",
            type="primary",
            use_container_width=True
        )

    if ok:
        s_str = st_time.strftime("%H:%M")
        e_str = en_time.strftime("%H:%M")

        if time_to_min(s_str) >= time_to_min(e_str):
            st.error("Giờ kết thúc phải sau giờ bắt đầu!")
            return

        trip.setdefault("schedule", {}).setdefault(day, [])

        if has_conflict(trip["schedule"][day], s_str, e_str):
            st.error("⚠️ Trùng thời gian với hoạt động khác!")
            return

        # Lưu số người của chuyến đi
        

        # Lưu hoạt động và chi phí
        trip["schedule"][day].append({
    "id": str(uuid.uuid4()),
    "start_time": s_str,
    "end_time": e_str,
    "name": ap["place"],
    "location": ap["city"],
    "note": note,
    "category": ap.get("category", ""),
    "price_per_person": int(gia_moi_nguoi),
    "total_cost": int(gia_moi_nguoi * so_nguoi)
})

        save_data(data)

        st.session_state.pop("add_place", None)

        st.session_state["explore_msg"] = (
            f"✅ Đã thêm {ap['place']} vào chuyến "
            f"{trip['name']} ({day}). "
            f"Chi phí dự kiến: {tong_tien:,.0f} VNĐ."
        )

        st.rerun()



# st.dialog có từ Streamlit 1.37+. Bản cũ hơn sẽ dùng form hiển thị trực tiếp.
if hasattr(st, "dialog"):
    @st.dialog("➕ Thêm vào lịch trình")
    def _add_place_dialog(data, ap):
        _add_place_form(data, ap)
else:
    _add_place_dialog = None


def page_explore(data):
    st.markdown(EXPLORE_CSS, unsafe_allow_html=True)
    trips = data["trips"]

    # ==================== HERO ====================
    st.markdown("""
    <div class="hero">
        <p>DISCOVER VIETNAM</p>
        <h1>🔍 Khám phá địa điểm</h1>
        <p>Tìm điểm tham quan, món ngon, khu vui chơi và nơi nghỉ dưỡng
        ở khắp các tỉnh thành Việt Nam, rồi thêm thẳng vào lịch trình của bạn.</p>
    </div>
    """, unsafe_allow_html=True)

    if "explore_msg" in st.session_state:
        st.success(st.session_state.pop("explore_msg"))

    # ==================== FILTERS ====================
    f1, f2, f3 = st.columns([2, 1, 1])
    with f1:
        search = st.text_input(
            "🔎 Tìm theo tỉnh/thành, địa danh hoặc tên địa điểm",
            key="explore_search",
            placeholder="VD: Đà Lạt, Phong Nha, bánh mì, resort..."
        )
    with f2:
        category = st.selectbox("Phân loại", list(EXPLORE_CAT_FILTER.keys()),
                                key="explore_category")
    with f3:
        region = st.selectbox("Khu vực", EXPLORE_REGION_FILTER,
                              key="explore_region")

    results = explore_search_results(search, EXPLORE_CAT_FILTER[category], region)
    n_places = sum(len(v) for v in results.values())

    # ==================== STATS ====================
    stats = [
        ("🗺️ Tỉnh/thành trong cơ sở dữ liệu", len(DESTINATIONS)),
        ("📍 Tổng số địa điểm",
         sum(len(info.get(c, [])) for info in DESTINATIONS.values()
             for c in EXPLORE_CATS)),
        ("🔎 Kết quả phù hợp", f"{n_places} / {len(results)} tỉnh"),
    ]
    for col, (label, value) in zip(st.columns(3), stats):
        with col:
            st.markdown(f"""
            <div class="stat-card">
                <div class="stat-title">{label}</div>
                <div class="stat-number">{value}</div>
            </div>
            """, unsafe_allow_html=True)

    if not trips:
        st.info("💡 Bạn chưa có chuyến đi nào. Hãy tạo chuyến đi ở mục "
                "**Chuyến đi của tôi** để thêm địa điểm vào lịch trình.")

    # Fallback cho Streamlit cũ không có st.dialog
    if _add_place_dialog is None and "add_place" in st.session_state and trips:
        with st.container(border=True):
            _add_place_form(data, st.session_state.add_place)
            if st.button("Hủy", key="cancel_add_place"):
                del st.session_state.add_place
                st.rerun()

    if not results:
        st.info("Không tìm thấy địa điểm nào. Thử từ khóa khác hoặc bỏ bộ lọc nhé!")
        return

    # ==================== PAGINATION ====================
    provs = list(results.keys())
    total_pages = max(1, -(-len(provs) // EXPLORE_PER_PAGE))
    page_no = 1
    if total_pages > 1:
        p1, p2 = st.columns([3, 1])
        with p2:
            page_no = st.selectbox("Trang", list(range(1, total_pages + 1)),
                                   key=f"explore_page_{total_pages}")
        first = (page_no - 1) * EXPLORE_PER_PAGE
        with p1:
            st.markdown(
                f'<div class="section-title">Hiển thị tỉnh/thành '
                f'{first + 1}–{min(first + EXPLORE_PER_PAGE, len(provs))} '
                f'trên {len(provs)}</div>', unsafe_allow_html=True)
    page_provs = provs[(page_no - 1) * EXPLORE_PER_PAGE: page_no * EXPLORE_PER_PAGE]

    # ==================== RESULTS ====================
    for prov in page_provs:
        info = DESTINATIONS[prov]
        items = results[prov]
        aka = info.get("aka", [])
        aka_html = (f'<div class="pa">Gồm cả: {html.escape(", ".join(aka))}</div>'
                    if aka else "")
        st.markdown(f"""
        <div class="phead">
            <div>
                <div class="pn">📍 {html.escape(prov)}</div>
                {aka_html}
            </div>
            <div class="pr">
                <div class="rb">{html.escape(info.get('region', ''))}</div>
                <div>{len(items)} địa điểm</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        for row in range(0, len(items), 3):
            cols = st.columns(3)
            for col, (cat, place) in zip(cols, items[row:row + 3]):
                emoji, cat_label, bg, fg = EXPLORE_CATS[cat]
                with col:
                    st.markdown(f"""
                    <div class="pcard">
                        <div class="pemoji" style="background:{bg}">{emoji}</div>
                        <div>
                            <div class="pname">{html.escape(place)}</div>
                            <span class="pcat" style="background:{bg};color:{fg}">{cat_label}</span>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    if st.button("➕ Thêm vào lịch trình",
                                 key=f"add_{prov}_{cat}_{place}",
                                 use_container_width=True,
                                 disabled=not trips):
                        ap = {
    "city": prov,
    "place": place,
    "category": cat
}
                        if _add_place_dialog is not None:
                            _add_place_dialog(data, ap)
                        else:
                            st.session_state.add_place = ap
                            st.rerun()

# ==================== PAGE 3: MY TRIPS ====================
TRIPS_CSS = """
<style>
.stApp { background-color: #f3f7fd; }
.block-container { padding-top: 2rem; padding-bottom: 2rem; }

.hero {
    background: linear-gradient(120deg, #0756a8, #1688e8);
    padding: 35px; border-radius: 20px; color: white;
    margin-bottom: 25px; box-shadow: 0 8px 25px rgba(0, 80, 160, 0.15);
}
.hero h1 { color: white; font-size: 35px; font-weight: 800; }
.hero p { color: #e5f2ff; font-size: 16px; }

.stat-card {
    background: white; padding: 22px; border-radius: 16px;
    border: 1px solid #e1eaf5; box-shadow: 0 3px 12px rgba(0, 50, 100, 0.05);
    min-height: 120px;
}
.stat-title { color: #64748b; font-size: 14px; }
.stat-number { color: #0756a8; font-size: 28px; font-weight: 800; margin-top: 8px; }

.section-title {
    color: #123b66; font-size: 22px; font-weight: 750;
    margin-top: 25px; margin-bottom: 12px;
}

.tcard {
    background: white; border-radius: 18px; overflow: hidden;
    border: 1px solid #e1eaf5; box-shadow: 0 3px 12px rgba(0, 50, 100, 0.06);
    margin-top: 6px;
}
.tcard-cover {
    padding: 18px 20px; color: white;
    display: flex; justify-content: space-between; align-items: flex-start;
}
.tcard-cover .dest { font-size: 17px; font-weight: 700; }
.tcard-cover .days { font-size: 13px; opacity: .9; margin-top: 4px; }
.tbadge {
    padding: 4px 12px; border-radius: 999px; font-size: 12px;
    font-weight: 700; white-space: nowrap;
}
.tcard-body { padding: 16px 20px 14px; }
.tcard-body h3 { margin: 0 0 10px; font-size: 19px; color: #123b66; }
.trow {
    display: flex; justify-content: space-between;
    color: #64748b; font-size: 14px; margin: 6px 0;
}
.trow b { color: #123b66; }
.tmoney { color: #d6404f; font-weight: 800; }
.tbar { background: #e8eff9; border-radius: 99px; height: 8px;
        overflow: hidden; margin-top: 12px; }
.tbar > div { height: 100%; border-radius: 99px; }
.tbar-label { color: #64748b; font-size: 12px; margin-top: 6px; }
[data-testid="stWidgetLabel"],
[data-testid="stWidgetLabel"] p,
[data-testid="stWidgetLabel"] label,
.stTextInput label, .stNumberInput label, .stDateInput label,
.stSelectbox label, .stTextArea label, .stTimeInput label {
    color: #123b66 !important;
    font-weight: 600;
}
div.stButton > button { border-radius: 10px; font-weight: 600; }
</style>
"""

TRIP_COVERS = [
    "linear-gradient(120deg, #0756a8, #1688e8)",
    "linear-gradient(120deg, #0a4585, #2a9df4)",
    "linear-gradient(120deg, #d6404f, #f0707b)",
    "linear-gradient(120deg, #123b66, #1688e8)",
]

TRIP_STATUS_STYLE = {
    "Sắp tới": ("#e6f1fd", "#0756a8"),
    "Đang diễn ra": ("#e4f7ec", "#168a4a"),
    "Đã kết thúc": ("#eceef2", "#5b6270"),
}


def _trip_dates(trip):
    return (datetime.strptime(trip["start_date"], "%Y-%m-%d").date(),
            datetime.strptime(trip["end_date"], "%Y-%m-%d").date())


def trip_status(trip):
    s, e = _trip_dates(trip)
    today = date.today()
    if today < s:
        return "Sắp tới"
    if today > e:
        return "Đã kết thúc"
    return "Đang diễn ra"


def trip_card_html(trip, cover_idx):
    s, e = _trip_dates(trip)
    n_days = (e - s).days + 1
    status = trip_status(trip)
    bg, fg = TRIP_STATUS_STYLE[status]
    budget = trip.get("budget", 0)
    spent = sum(x.get("amount", 0) for x in trip.get("expenses", []))
    n_acts = sum(len(v) for v in trip.get("schedule", {}).values())
    pct = min(100, spent / budget * 100) if budget else 0
    bar_color = "#d6404f" if budget and spent > budget else "#1688e8"
    name = html.escape(trip["name"])
    dest = html.escape(trip["destination"])

    return f"""
    <div class="tcard">
        <div class="tcard-cover" style="background:{TRIP_COVERS[cover_idx % len(TRIP_COVERS)]}">
            <div>
                <div class="dest">📍 {dest}</div>
                <div class="days">{n_days} ngày</div>
            </div>
            <span class="tbadge" style="background:{bg};color:{fg}">{status}</span>
        </div>
        <div class="tcard-body">
            <h3>✈️ {name}</h3>
            <div class="trow"><span>📅 Thời gian</span>
                <b>{s:%d/%m/%Y} → {e:%d/%m/%Y}</b></div>
            <div class="trow"><span>👥 Thành viên</span>
                <b>{trip.get('members', 1)} người</b></div>
            <div class="trow"><span>📍 Hoạt động</span><b>{n_acts}</b></div>
            <div class="trow"><span>💰 Ngân sách</span>
                <span class="tmoney">{budget:,.0f} đ</span></div>
            <div class="tbar"><div style="width:{pct:.0f}%;background:{bar_color}"></div></div>
            <div class="tbar-label">Đã chi {spent:,.0f} đ ({pct:.0f}% ngân sách)</div>
        </div>
    </div>
    """


def page_trips(data):
    st.markdown(TRIPS_CSS, unsafe_allow_html=True)
    trips = data["trips"]

    # ==================== HERO ====================
    st.markdown("""
    <div class="hero">
        <p>QUẢN LÝ HÀNH TRÌNH</p>
        <h1>📋 Chuyến đi của tôi</h1>
        <p>Tạo mới, chỉnh sửa và theo dõi tất cả chuyến đi của bạn tại một nơi.</p>
    </div>
    """, unsafe_allow_html=True)

    # ==================== STATS ====================
    upcoming = sum(1 for t in trips if trip_status(t) == "Sắp tới")
    total_members = sum(t.get("members", 1) for t in trips)
    total_budget = sum(t.get("budget", 0) for t in trips)

    stats = [
        ("✈️ Tổng chuyến đi", len(trips)),
        ("🗓️ Chuyến sắp tới", upcoming),
        ("👥 Tổng thành viên", total_members),
        ("💰 Tổng ngân sách", f"{total_budget:,.0f} đ"),
    ]
    for col, (label, value) in zip(st.columns(4), stats):
        with col:
            st.markdown(f"""
            <div class="stat-card">
                <div class="stat-title">{label}</div>
                <div class="stat-number">{value}</div>
            </div>
            """, unsafe_allow_html=True)

    # ==================== CREATE ====================
    st.markdown('<div class="section-title">➕ Tạo chuyến đi mới</div>',
                unsafe_allow_html=True)
    with st.expander("Nhập thông tin chuyến đi", expanded=not trips):
        with st.form("create_trip"):
            c1, c2 = st.columns(2)
            with c1:
                name = st.text_input("Tên chuyến đi *")
                destination = st.text_input("Địa điểm *")
            with c2:
                start = st.date_input("Ngày đi", value=date.today())
                end = st.date_input("Ngày về", value=date.today() + timedelta(days=2))
            c3, c4 = st.columns(2)
            with c3:
                budget = st.number_input("Ngân sách (VNĐ)", min_value=0,
                                         value=5_000_000, step=500_000)
            with c4:
                members = st.number_input("Số thành viên", min_value=1, value=1, step=1)
            if st.form_submit_button("Tạo chuyến đi", type="primary"):
                if not name or not destination:
                    st.error("Vui lòng nhập tên và địa điểm!")
                elif start > end:
                    st.error("Ngày về phải sau ngày đi!")
                else:
                    data["trips"].append({
                        "id": str(uuid.uuid4()),
                        "name": name, "destination": destination,
                        "start_date": str(start), "end_date": str(end),
                        "budget": float(budget), "members": int(members),
                        "schedule": {}, "expenses": [],
                        "packing": [], "documents": [], "tasks": [],
                        "created_at": datetime.now().isoformat()
                    })
                    save_data(data)
                    st.success("Đã tạo chuyến đi!")
                    st.rerun()

    # ==================== LIST ====================
    st.markdown('<div class="section-title">🗺️ Danh sách chuyến đi đã lưu</div>',
                unsafe_allow_html=True)

    if not trips:
        st.info("Chưa có chuyến đi nào. Hãy tạo chuyến đi đầu tiên!")
        return

    f1, f2 = st.columns([2, 1])
    with f1:
        keyword = st.text_input("🔎 Tìm theo tên hoặc địa điểm",
                                key="trip_search").strip().lower()
    with f2:
        status_filter = st.selectbox(
            "Trạng thái",
            ["Tất cả", "Sắp tới", "Đang diễn ra", "Đã kết thúc"],
            key="trip_status_filter"
        )

    shown = [
        (i, t) for i, t in enumerate(trips)
        if (status_filter == "Tất cả" or trip_status(t) == status_filter)
        and keyword in f"{t['name']} {t['destination']}".lower()
    ]
    shown.sort(key=lambda p: p[1]["start_date"])

    if not shown:
        st.info("Không có chuyến đi nào khớp bộ lọc.")

    for row in range(0, len(shown), 2):
        cols = st.columns(2)
        for col, (i, trip) in zip(cols, shown[row:row + 2]):
            with col:
                st.markdown(trip_card_html(trip, i), unsafe_allow_html=True)
                b1, b2, b3 = st.columns(3)
                with b1:
                    st.button("📅 Lịch trình", key=f"sched_{trip['id']}",
                              use_container_width=True, on_click=go_to_schedule)
                with b2:
                    if st.button("✏️ Sửa", key=f"edit_{trip['id']}",
                                 use_container_width=True):
                        st.session_state.edit_trip_id = trip["id"]
                with b3:
                    if st.button("🗑️ Xóa", key=f"del_trip_{trip['id']}",
                                 use_container_width=True):
                        data["trips"] = [t for t in data["trips"]
                                         if t["id"] != trip["id"]]
                        if st.session_state.get("edit_trip_id") == trip["id"]:
                            del st.session_state["edit_trip_id"]
                        save_data(data)
                        st.rerun()

    # ==================== EDIT ====================
    if "edit_trip_id" in st.session_state:
        trip = next((t for t in data["trips"]
                     if t["id"] == st.session_state.edit_trip_id), None)
        if trip:
            st.markdown(
                f'<div class="section-title">✏️ Sửa chuyến đi: '
                f'{html.escape(trip["name"])}</div>',
                unsafe_allow_html=True)
            with st.container(border=True):
                with st.form("edit_trip"):
                    c1, c2 = st.columns(2)
                    with c1:
                        new_name = st.text_input("Tên", value=trip["name"])
                        new_dest = st.text_input("Địa điểm", value=trip["destination"])
                    with c2:
                        new_start = st.date_input(
                            "Ngày đi",
                            value=datetime.strptime(trip["start_date"], "%Y-%m-%d").date())
                        new_end = st.date_input(
                            "Ngày về",
                            value=datetime.strptime(trip["end_date"], "%Y-%m-%d").date())
                    c3, c4 = st.columns(2)
                    with c3:
                        new_budget = st.number_input(
                            "Ngân sách", min_value=0,
                            value=int(trip.get("budget", 0)), step=100_000)
                    with c4:
                        new_members = st.number_input(
                            "Thành viên", min_value=1,
                            value=int(trip.get("members", 1)))
                    if st.form_submit_button("💾 Lưu thay đổi", type="primary"):
                        if not new_name or not new_dest:
                            st.error("Vui lòng nhập tên và địa điểm!")
                        elif new_start > new_end:
                            st.error("Ngày về phải sau ngày đi!")
                        else:
                            trip["name"] = new_name
                            trip["destination"] = new_dest
                            trip["start_date"] = str(new_start)
                            trip["end_date"] = str(new_end)
                            trip["budget"] = float(new_budget)
                            trip["members"] = int(new_members)
                            save_data(data)
                            del st.session_state.edit_trip_id
                            st.success("Đã cập nhật!")
                            st.rerun()
                if st.button("Hủy", key="cancel_edit_trip"):
                    del st.session_state.edit_trip_id
                    st.rerun()



# ==================== PAGE 4: SCHEDULE ====================

SCHEDULE_CSS = """
<style>
.stApp {
    background-color: #f3f7fd;
}
.block-container {
    padding-top: 2rem;
    padding-bottom: 2rem;
}

.schedule-hero {
    background: linear-gradient(120deg, #0756a8, #1688e8);
    padding: 30px;
    border-radius: 20px;
    color: white;
    margin-bottom: 25px;
    box-shadow: 0 8px 25px rgba(0, 80, 160, 0.15);
}
.schedule-hero h1 {
    color: white;
    font-size: 32px;
    font-weight: 800;
    margin-bottom: 8px;
}
.schedule-hero p {
    color: #e5f2ff;
    font-size: 15px;
}

.schedule-section {
    color: #123b66;
    font-size: 22px;
    font-weight: 750;
    margin-top: 25px;
    margin-bottom: 15px;
}

.schedule-stat {
    background: white;
    padding: 20px;
    border-radius: 16px;
    border: 1px solid #e1eaf5;
    box-shadow: 0 3px 12px rgba(0, 50, 100, 0.05);
    min-height: 105px;
}
.schedule-stat-label {
    color: #64748b;
    font-size: 14px;
}
.schedule-stat-number {
    color: #0756a8;
    font-size: 27px;
    font-weight: 800;
    margin-top: 8px;
}

.activity-card {
    background: white;
    border: 1px solid #e1eaf5;
    border-left: 5px solid #1688e8;
    border-radius: 14px;
    padding: 16px 20px;
    margin: 8px 0;
    box-shadow: 0 3px 12px rgba(0, 50, 100, 0.05);
}
.activity-name {
    color: #123b66;
    font-size: 17px;
    font-weight: 750;
    margin-bottom: 8px;
}
.activity-info {
    color: #64748b;
    font-size: 14px;
    margin: 5px 0;
}
.activity-note {
    color: #0756a8;
    background: #eef6ff;
    padding: 9px 12px;
    border-radius: 8px;
    margin-top: 10px;
    font-size: 13px;
}

[data-testid="stWidgetLabel"],
[data-testid="stWidgetLabel"] p,
[data-testid="stWidgetLabel"] label,
.stTextInput label,
.stSelectbox label,
.stTextArea label,
.stTimeInput label {
    color: #123b66 !important;
    font-weight: 600;
}

div.stButton > button {
    border-radius: 10px;
    font-weight: 600;
}

/* ===== SỬA MÀU CHỮ LỊCH TRÌNH CHI TIẾT ===== */

/* Thanh tiêu đề Ngày 1, Ngày 2, Ngày 3 */
.stApp [data-testid="stExpander"] details > summary {
    background-color: #ffffff !important;
    color: #123b66 !important;
    border: 1px solid #d6e3f2 !important;
}

.stApp [data-testid="stExpander"] details > summary p,
.stApp [data-testid="stExpander"] details > summary span {
    color: #123b66 !important;
    font-weight: 600 !important;
}

/* Phần nội dung bên trong expander */
.stApp [data-testid="stExpander"] details > div {
    background-color: #ffffff !important;
    color: #344054 !important;
}

/* Khung thông báo chưa có hoạt động */
.stApp [data-testid="stAlert"] {
    background-color: #eaf3ff !important;
    border: 1px solid #c7dcf5 !important;
}

/* Chữ bên trong thông báo */

/* ===== LÀM NỔI CHỮ CẢNH BÁO VƯỢT NGÂN SÁCH ===== */

.stApp [data-testid="stAlert"] {
    background-color: #4b2424 !important;
    border: 1px solid #a94b4b !important;
}

.stApp [data-testid="stAlert"] [data-testid="stMarkdownContainer"],
.stApp [data-testid="stAlert"] [data-testid="stMarkdownContainer"] p,
.stApp [data-testid="stAlert"] [data-testid="stMarkdownContainer"] span {
    color: #ffffff !important;
    font-weight: 700 !important;
    opacity: 1 !important;
}



/* ===== SỬA MÀU CHỮ PHẦN QUẢN LÝ CHI PHÍ ===== */

/* Chữ số thành viên và nội dung */
.stApp [data-testid="stMarkdownContainer"] p {
    color: #344054 !important;
}

/* Nhãn ngân sách */
.stApp [data-testid="stMetricLabel"],
.stApp [data-testid="stMetricLabel"] p {
    color: #344054 !important;
}

/* Số tiền ngân sách */
.stApp [data-testid="stMetricValue"],
.stApp [data-testid="stMetricValue"] div {
    color: #123b66 !important;
}

/* Tiêu đề chi tiết chi phí và ngân sách */
.stApp h3 {
    color: #0756a8 !important;
}

/* Các dòng chi tiết khoản chi */
.stApp [data-testid="stMarkdownContainer"] strong {
    color: #123b66 !important;
}

/* Chữ chú thích phần ngân sách */
.stApp [data-testid="stCaptionContainer"],
.stApp [data-testid="stCaptionContainer"] p {
    color: #475569 !important;
}

/* ===== LÀM NỔI BẬT NÚT XÓA HOẠT ĐỘNG ===== */

/* Nút Xóa ở cột cuối của từng hoạt động */
.stApp [data-testid="stHorizontalBlock"]
[data-testid="column"]:last-child
div.stButton > button {
    background-color: #D64050 !important;
    color: #FFFFFF !important;
    border: 1px solid #D64050 !important;
    font-weight: 800 !important;
}

/* Chữ và biểu tượng bên trong nút */
.stApp [data-testid="stHorizontalBlock"]
[data-testid="column"]:last-child
div.stButton > button * {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    opacity: 1 !important;
}

/* Khi di chuột vào nút */
.stApp [data-testid="stHorizontalBlock"]
[data-testid="column"]:last-child
div.stButton > button:hover {
    background-color: #B42335 !important;
    border-color: #B42335 !important;
}


</style>
"""

# ==================== XUẤT LỊCH TRÌNH PDF ====================


def create_schedule_pdf(trip, days):

    buffer = BytesIO()

    # Font Arial hỗ trợ tiếng Việt
    font_regular = "C:/Windows/Fonts/arial.ttf"
    font_bold = "C:/Windows/Fonts/arialbd.ttf"

    if not os.path.exists(font_regular):
        raise FileNotFoundError("Không tìm thấy font Arial trên máy.")

    if "ArialPDF" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("ArialPDF", font_regular))

    if os.path.exists(font_bold):
        if "ArialPDF-Bold" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("ArialPDF-Bold", font_bold))
        bold_font = "ArialPDF-Bold"
    else:
        bold_font = "ArialPDF"

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=30,
        leftMargin=30,
        topMargin=40,
        bottomMargin=40
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "ScheduleTitle",
        parent=styles["Title"],
        fontName=bold_font,
        fontSize=20,
        textColor=colors.HexColor("#0756a8"),
        alignment=TA_CENTER,
        spaceAfter=15
    )

    normal_style = ParagraphStyle(
        "ScheduleNormal",
        parent=styles["Normal"],
        fontName="ArialPDF",
        fontSize=9,
        leading=13
    )

    heading_style = ParagraphStyle(
        "ScheduleHeading",
        parent=styles["Heading2"],
        fontName=bold_font,
        fontSize=13,
        textColor=colors.HexColor("#0756a8"),
        spaceBefore=15,
        spaceAfter=8
    )

    story = []

    # TIÊU ĐỀ
    story.append(Paragraph("LỊCH TRÌNH CHUYẾN ĐI", title_style))

    members = int(trip.get("members", 1) or 1)
    budget = float(trip.get("budget", 0) or 0)

    story.append(Paragraph(
        f"<b>Tên chuyến đi:</b> {xml_escape(str(trip.get('name', '')))}",
        normal_style
    ))

    story.append(Paragraph(
        f"<b>Điểm đến:</b> {xml_escape(str(trip.get('destination', '')))}",
        normal_style
    ))

    story.append(Paragraph(
        f"<b>Thời gian:</b> "
        f"{xml_escape(str(trip.get('start_date', '')))} - "
        f"{xml_escape(str(trip.get('end_date', '')))}",
        normal_style
    ))

    story.append(Paragraph(
        f"<b>Số thành viên:</b> {members} người",
        normal_style
    ))

    story.append(Paragraph(
        f"<b>Ngân sách ban đầu:</b> {budget:,.0f} VNĐ",
        normal_style
    ))

    story.append(Spacer(1, 15))

    # LỊCH TRÌNH TỪNG NGÀY
    schedule = trip.get("schedule", {})
    total_expense = 0

    for day_index, day in enumerate(days):

        story.append(Paragraph(
            f"NGÀY {day_index + 1}: {xml_escape(str(day))}",
            heading_style
        ))

        activities = schedule.get(day, [])

        if not activities:
            story.append(Paragraph(
                "Chưa có hoạt động nào.",
                normal_style
            ))
            continue

        table_data = [[
            "STT",
            "Thời gian",
            "Hoạt động",
            "Địa điểm",
            "Giá/người",
            "Tổng tiền",
            "Ghi chú"
        ]]

        for i, activity in enumerate(activities, start=1):

            time_display = activity.get(
                "time",
                activity.get("start_time", "")
            )

            if activity.get("end_time"):
                time_display += " - " + activity["end_time"]

            # Tính chi phí theo số thành viên hiện tại
            price = int(activity.get("price_per_person", 0) or 0)
            amount = price * members

            total_expense += amount

            table_data.append([
                str(i),

                Paragraph(
                    xml_escape(str(time_display)),
                    normal_style
                ),

                Paragraph(
                    xml_escape(str(activity.get("name", ""))),
                    normal_style
                ),

                Paragraph(
                    xml_escape(str(activity.get("location", ""))),
                    normal_style
                ),

                Paragraph(
                    f"{price:,.0f}",
                    normal_style
                ),

                Paragraph(
                    f"{amount:,.0f}",
                    normal_style
                ),

                Paragraph(
                    xml_escape(str(activity.get("note", ""))),
                    normal_style
                )
            ])

        table = Table(
            table_data,
            colWidths=[25, 55, 95, 75, 65, 75, 80],
            repeatRows=1
        )

        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0),
             colors.HexColor("#0756a8")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), bold_font),
            ("FONTNAME", (0, 1), (-1, -1), "ArialPDF"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5,
             colors.HexColor("#d6e3f2")),
            ("BACKGROUND", (0, 1), (-1, -1),
             colors.white),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))

        story.append(table)
        story.append(Spacer(1, 10))

    # TỔNG KẾT CHI PHÍ
    story.append(Paragraph(
        "TỔNG KẾT CHI PHÍ CHUYẾN ĐI",
        heading_style
    ))

    remaining = budget - total_expense

    summary_data = [
        ["Nội dung", "Số tiền (VNĐ)"],
        ["Ngân sách ban đầu", f"{budget:,.0f}"],
        ["Tổng chi phí hoạt động", f"{total_expense:,.0f}"],
        ["Ngân sách còn lại", f"{remaining:,.0f}"]
    ]

    summary_table = Table(
        summary_data,
        colWidths=[300, 170]
    )

    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0),
         colors.HexColor("#0756a8")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), bold_font),
        ("FONTNAME", (0, 1), (-1, -1), "ArialPDF"),
        ("GRID", (0, 0), (-1, -1), 0.5,
         colors.HexColor("#d6e3f2")),
        ("ALIGN", (1, 1), (1, -1), "RIGHT"),
        ("BACKGROUND", (0, 1), (-1, -1), colors.white),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
    ]))

    story.append(summary_table)

    doc.build(story)

    buffer.seek(0)
    return buffer.getvalue()



def page_schedule(data):

    st.markdown(SCHEDULE_CSS, unsafe_allow_html=True)

    # ==================== HERO ====================
    st.markdown("""
    <div class="schedule-hero">
        <p>PLAN YOUR JOURNEY</p>
        <h1>📅 Lập lịch trình</h1>
        <p>Sắp xếp hoạt động, thời gian và địa điểm cho từng ngày trong chuyến đi.</p>
    </div>
    """, unsafe_allow_html=True)

    if not data.get("trips"):
        st.info("Chưa có chuyến đi. Vui lòng tạo chuyến đi trước.")
        return

    # ==================== CHỌN CHUYẾN ĐI ====================
    trip_names = [
        f"{t['name']} ({t['destination']})"
        for t in data["trips"]
    ]

    idx = st.selectbox(
        "✈️ Chọn chuyến đi",
        range(len(trip_names)),
        format_func=lambda i: trip_names[i],
        key="schedule_trip_select"
    )

    trip = data["trips"][idx]
    days = get_trip_days(trip)

    if not days:
        st.warning("Chuyến đi chưa có ngày hợp lệ.")
        return

    if not isinstance(trip.get("schedule"), dict):
        trip["schedule"] = {}

    for day in days:
        if not isinstance(trip["schedule"].get(day), list):
            trip["schedule"][day] = []

    # ==================== THỐNG KÊ ====================
    total_activities = sum(
        len(trip["schedule"][day]) for day in days
    )

    total_days = len(days)
    planned_days = sum(
        1 for day in days if trip["schedule"][day]
    )

    stats = [
        ("📅 Tổng số ngày", total_days),
        ("📍 Tổng hoạt động", total_activities),
        ("✅ Ngày đã lên lịch", planned_days),
    ]

    for col, (label, value) in zip(st.columns(3), stats):
        with col:
            st.markdown(f"""
            <div class="schedule-stat">
                <div class="schedule-stat-label">{label}</div>
                <div class="schedule-stat-number">{value}</div>
            </div>
            """, unsafe_allow_html=True)

    
    # ==================== TỔNG HỢP CHI PHÍ ====================
    st.markdown(
        '<div class="schedule-section">💰 Quản lý chi phí chuyến đi</div>',
        unsafe_allow_html=True
    )

    budget = float(trip.get("budget", 0) or 0)
    members = int(trip.get("members", 1) or 1)

    expense_categories = {
        "attractions": "🏛️ Tham quan",
        "food": "🍜 Ăn uống",
        "entertainment": "🎢 Vui chơi",
        "resorts": "🏨 Nghỉ dưỡng"
    }

    expense_totals = {
        cat: 0 for cat in expense_categories
    }

    total_expense = 0

    for day in days:
        for activity in trip["schedule"][day]:

            price = int(
                activity.get("price_per_person", 0) or 0
            )

            # Tính theo số thành viên hiện tại
            amount = price * members

            total_expense += amount

            cat = activity.get("category", "")

            if cat in expense_totals:
                expense_totals[cat] += amount

    remaining = budget - total_expense

    # ==================== THÔNG TIN CHI PHÍ ====================
    st.markdown(f"👥 **Số thành viên:** {members} người")

    c1, c2, c3 = st.columns(3)

    with c1:
        st.metric(
            "💰 Ngân sách ban đầu",
            f"{budget:,.0f} đ"
        )

    with c2:
        st.metric(
            "💸 Tổng chi phí dự kiến",
            f"{total_expense:,.0f} đ"
        )

    with c3:
        st.metric(
            "💵 Ngân sách còn lại",
            f"{remaining:,.0f} đ"
        )

    # ==================== CHI TIẾT TỪNG LOẠI ====================
    st.markdown("### 📊 Chi tiết các khoản chi")

    for cat, label in expense_categories.items():
        st.write(
            f"**{label}:** {expense_totals[cat]:,.0f} VNĐ"
        )

    # ==================== SO SÁNH NGÂN SÁCH ====================
    st.markdown("### 📈 Tình hình ngân sách")

    if budget > 0:

        progress = min(total_expense / budget, 1.0)

        st.progress(progress)

        st.caption(
            f"Đã sử dụng {progress * 100:.1f}% ngân sách"
        )

        if total_expense > budget:
            st.error(
                f"⚠️ Vượt ngân sách "
                f"{total_expense - budget:,.0f} VNĐ!"
            )
        else:
            st.success(
                f"✅ Còn dư {remaining:,.0f} VNĐ."
            )

    else:
        st.warning("Chuyến đi chưa có ngân sách.")

    st.markdown("---")


    # ==================== XUẤT FILE PDF ====================
    st.markdown(
        '<div class="schedule-section">📄 Xuất lịch trình</div>',
        unsafe_allow_html=True
    )

    try:
        pdf_file = create_schedule_pdf(trip, days)

        st.download_button(
            label="📥 Tải toàn bộ lịch trình (PDF)",
            data=pdf_file,
            file_name=f"Lich_trinh_chuyen_di_{idx + 1}.pdf",
            mime="application/pdf",
            use_container_width=True,
            type="primary"
        )

    except Exception as e:
        st.error(f"Không thể tạo file PDF: {e}")
    # ==================== THÊM HOẠT ĐỘNG ====================
    st.markdown(
        '<div class="schedule-section">➕ Thêm hoạt động mới</div>',
        unsafe_allow_html=True
    )

    selected_day = st.selectbox(
        "📅 Chọn ngày",
        days,
        format_func=lambda d: f"Ngày {days.index(d) + 1}: {d}",
        key=f"schedule_day_{idx}"
    )

    with st.container(border=True):
        with st.form("add_activity_form"):
            c1, c2 = st.columns(2)

            with c1:
                activity_name = st.text_input(
                    "Tên hoạt động *",
                    placeholder="VD: Tham quan Hồ Gươm"
                )

                activity_location = st.text_input(
                    "Địa điểm",
                    placeholder="VD: Hồ Gươm, Hà Nội"
                )

            with c2:
                activity_time = st.time_input(
                    "Thời gian",
                    value=datetime.strptime(
                        "08:00", "%H:%M"
                    ).time()
                )

            activity_note = st.text_area(
                "Ghi chú",
                placeholder="Nhập nội dung cần lưu ý..."
            )

            submitted = st.form_submit_button(
                "➕ Thêm vào lịch trình",
                use_container_width=True,
                type="primary"
            )

            if submitted:
                if activity_name.strip():
                    trip["schedule"][selected_day].append({
                        "name": activity_name.strip(),
                        "location": activity_location.strip(),
                        "time": activity_time.strftime("%H:%M"),
                        "note": activity_note.strip()
                    })

                    save_data(data)
                    st.success("Đã thêm hoạt động vào lịch trình!")
                    st.rerun()
                else:
                    st.warning("Vui lòng nhập tên hoạt động.")

    # ==================== LỊCH TRÌNH CHI TIẾT ====================
    st.markdown(
        '<div class="schedule-section">📋 Lịch trình chi tiết</div>',
        unsafe_allow_html=True
    )

    for day_index, day in enumerate(days):
        activities = trip["schedule"][day]

        with st.expander(
            f"📅 Ngày {day_index + 1}: {day} "
            f"({len(activities)} hoạt động)",
            expanded=True
        ):

            if not activities:
                st.info("Chưa có hoạt động nào trong ngày này.")
                continue

            for i, activity in enumerate(activities):

                col1, col2 = st.columns([5, 1])

                with col1:
                    time_display = activity.get(
                        "time",
                        activity.get("start_time", "")
                    )

                    if activity.get("end_time"):
                        time_display += " - " + activity["end_time"]

                    name = html.escape(
                        str(activity.get("name", "Hoạt động"))
                    )
                    location = html.escape(
                        str(activity.get("location", ""))
                    )
                    note = html.escape(
                        str(activity.get("note", ""))
                    )

                    st.markdown(f"""
                    <div class="activity-card">
                        <div class="activity-name">
                            🕒 {html.escape(str(time_display))} — {name}
                        </div>
                        <div class="activity-info">
                            📍 {location if location else "Chưa có địa điểm"}
                        </div>
                        {f'<div class="activity-note">📝 {note}</div>' if note else ''}
                    </div>
                    """, unsafe_allow_html=True)

                with col2:
                    if st.button(
    "🗑️ Xóa",
    key=f"delete_{idx}_{day}_{i}",
    type="primary"
):
                        activities.pop(i)
                        save_data(data)
                        st.rerun()




# ==================== MAIN APP ====================

data = load_data()

# Giao diện điều hướng
st.sidebar.title("✈️ Travel Planner")
st.sidebar.markdown("---")

page = st.sidebar.radio(
    "MENU",
    [
        "🏠 Trang chủ",
        "🔍 Khám phá địa điểm",
        "📋 Chuyến đi của tôi",
        "📅 Lập lịch trình"
    ],
    key="nav_page"
)

if page == "🏠 Trang chủ":
    page_home(data)

elif page == "🔍 Khám phá địa điểm":
    page_explore(data)

elif page == "📋 Chuyến đi của tôi":
    page_trips(data)

elif page == "📅 Lập lịch trình":
    page_schedule(data)
