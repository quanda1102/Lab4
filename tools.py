from langchain_core.tools import tool
import logging
from typing import Any

logger = logging.getLogger(__name__)


# ============================================================
# MOCK DATA — Dữ liệu giả lập hệ thống du lịch
# ============================================================

FLIGHTS_DB = {
    ("Hà Nội", "Đà Nẵng"): [
        {"airline": "Vietnam Airlines", "departure": "06:00", "arrival": "07:20", "price": 1_450_000, "class": "economy"},
        {"airline": "Vietnam Airlines", "departure": "14:00", "arrival": "15:20", "price": 2_800_000, "class": "business"},
        {"airline": "VietJet Air", "departure": "08:30", "arrival": "09:50", "price": 890_000, "class": "economy"},
        {"airline": "Bamboo Airways", "departure": "11:00", "arrival": "12:20", "price": 1_200_000, "class": "economy"},
    ],
    ("Hà Nội", "Phú Quốc"): [
        {"airline": "Vietnam Airlines", "departure": "07:00", "arrival": "09:15", "price": 2_100_000, "class": "economy"},
        {"airline": "VietJet Air", "departure": "10:00", "arrival": "12:15", "price": 1_350_000, "class": "economy"},
        {"airline": "VietJet Air", "departure": "16:00", "arrival": "18:15", "price": 1_100_000, "class": "economy"},
    ],
    ("Hà Nội", "Hồ Chí Minh"): [
        {"airline": "Vietnam Airlines", "departure": "06:00", "arrival": "08:10", "price": 1_600_000, "class": "economy"},
        {"airline": "VietJet Air", "departure": "07:30", "arrival": "09:40", "price": 950_000, "class": "economy"},
        {"airline": "Bamboo Airways", "departure": "12:00", "arrival": "14:10", "price": 1_300_000, "class": "economy"},
        {"airline": "Vietnam Airlines", "departure": "18:00", "arrival": "20:10", "price": 3_200_000, "class": "business"},
    ],
    ("Hồ Chí Minh", "Đà Nẵng"): [
        {"airline": "Vietnam Airlines", "departure": "09:00", "arrival": "10:20", "price": 1_300_000, "class": "economy"},
        {"airline": "VietJet Air", "departure": "13:00", "arrival": "14:20", "price": 780_000, "class": "economy"},
    ],
    ("Hồ Chí Minh", "Phú Quốc"): [
        {"airline": "Vietnam Airlines", "departure": "08:00", "arrival": "09:00", "price": 1_100_000, "class": "economy"},
        {"airline": "VietJet Air", "departure": "15:00", "arrival": "16:00", "price": 650_000, "class": "economy"},
    ],
}

HOTELS_DB = {
    "Đà Nẵng": [
        {"name": "Mường Thanh Luxury", "stars": 5, "price_per_night": 1_800_000, "area": "Mỹ Khê", "rating": 4.5},
        {"name": "Sala Danang Beach", "stars": 4, "price_per_night": 1_200_000, "area": "Mỹ Khê", "rating": 4.3},
        {"name": "Fivitel Danang", "stars": 3, "price_per_night": 650_000, "area": "Sơn Trà", "rating": 4.1},
        {"name": "Memory Hostel", "stars": 2, "price_per_night": 250_000, "area": "Hải Châu", "rating": 4.6},
        {"name": "Christina's Homestay", "stars": 2, "price_per_night": 350_000, "area": "An Thượng", "rating": 4.7},
    ],
    "Phú Quốc": [
        {"name": "Vinpearl Resort", "stars": 5, "price_per_night": 3_500_000, "area": "Bãi Dài", "rating": 4.4},
        {"name": "Sol by Meliá", "stars": 4, "price_per_night": 1_500_000, "area": "Bãi Trường", "rating": 4.2},
        {"name": "Lahana Resort", "stars": 3, "price_per_night": 800_000, "area": "Dương Đông", "rating": 4.0},
        {"name": "9Station Hostel", "stars": 2, "price_per_night": 200_000, "area": "Dương Đông", "rating": 4.5},
    ],
    "Hồ Chí Minh": [
        {"name": "Rex Hotel", "stars": 5, "price_per_night": 2_800_000, "area": "Quận 1", "rating": 4.3},
        {"name": "Liberty Central", "stars": 4, "price_per_night": 1_400_000, "area": "Quận 1", "rating": 4.1},
        {"name": "Cochin Zen Hotel", "stars": 3, "price_per_night": 550_000, "area": "Quận 3", "rating": 4.4},
        {"name": "The Common Room", "stars": 2, "price_per_night": 180_000, "area": "Quận 1", "rating": 4.6},
    ],
}


def format_currency(amount: int) -> str:
    return f"{amount:,}".replace(",", ".") + "đ"


def normalize_expense_name(name: str) -> str:
    cleaned = name.strip().replace("_", " ").replace("-", " ")
    if not cleaned:
        return "Khoản chi"
    return cleaned[:1].upper() + cleaned[1:]


def parse_money(value: str) -> int:
    cleaned = (
        value.strip()
        .replace("đ", "")
        .replace("vnđ", "")
        .replace("VND", "")
        .replace(".", "")
        .replace(",", "")
        .replace("_", "")
        .replace(" ", "")
    )
    if not cleaned:
        raise ValueError("Số tiền bị trống.")
    if not cleaned.isdigit():
        raise ValueError(f"Không thể đọc số tiền từ '{value}'.")
    return int(cleaned)


def parse_expenses(expenses: str) -> list[tuple[str, int]]:
    if not expenses or not expenses.strip():
        raise ValueError("Danh sách chi phí đang trống.")

    items: list[tuple[str, int]] = []
    raw_parts = [part.strip() for part in expenses.split(",") if part.strip()]

    if not raw_parts:
        raise ValueError("Không tìm thấy khoản chi hợp lệ nào.")

    for raw_part in raw_parts:
        if ":" not in raw_part:
            raise ValueError(
                f"Khoản chi '{raw_part}' sai định dạng. Dùng dạng tên_khoản:số_tiền."
            )

        name, amount_text = raw_part.split(":", 1)
        name = name.strip()

        if not name:
            raise ValueError(f"Khoản chi '{raw_part}' thiếu tên khoản chi.")

        amount = parse_money(amount_text)
        items.append((normalize_expense_name(name), amount))

    return items


@tool
def search_flights(origin: str, destination: str) -> str:
    """
    Tìm kiếm các chuyến bay giữa hai thành phố.

    Tham số:
    - origin: thành phố khởi hành (VD: 'Hà Nội', 'Hồ Chí Minh')
    - destination: thành phố đến (VD: 'Đà Nẵng', 'Phú Quốc')

    Trả về danh sách chuyến bay với hãng, giờ bay, giá vé.
    Nếu không tìm thấy chuyến bay, trả về thông báo không có chuyến.
    """
    origin = origin.strip()
    destination = destination.strip()

    logger.info("search_flights called: origin=%s, destination=%s", origin, destination)

    if not origin or not destination:
        logger.warning("search_flights missing origin or destination")
        return "Thiếu thông tin điểm đi hoặc điểm đến."

    direct_key = (origin, destination)
    reverse_key = (destination, origin)

    flights: list[dict[str, Any]] | None = None
    route_label = f"{origin} → {destination}"

    if direct_key in FLIGHTS_DB:
        flights = FLIGHTS_DB[direct_key]
        logger.info("Direct route found for %s", route_label)
    elif reverse_key in FLIGHTS_DB:
        flights = FLIGHTS_DB[reverse_key]
        logger.info("Direct route missing. Reverse route found for %s", route_label)
    else:
        logger.warning("No route found for %s", route_label)
        return f"Không tìm thấy chuyến bay từ {origin} đến {destination}."

    sorted_flights = sorted(
        flights,
        key=lambda f: (f["price"], f["departure"])
    )

    lines = [f"Các chuyến bay khả dụng cho chặng {route_label}:"]
    for idx, flight in enumerate(sorted_flights, start=1):
        lines.append(
            f"{idx}. {flight['airline']} | {flight['departure']} - {flight['arrival']} | "
            f"{flight['class']} | {format_currency(int(flight['price']))}"
        )

    if direct_key not in FLIGHTS_DB and reverse_key in FLIGHTS_DB:
        lines.append(
            f"Lưu ý: không có dữ liệu chiều {origin} → {destination}, "
            f"đang hiển thị chiều ngược lại để bạn tham khảo."
        )

    return "\n".join(lines)


@tool
def search_hotels(city: str, max_price_per_night: int = 99999999) -> str:
    """
    Tìm kiếm khách sạn tại một thành phố, có thể lọc theo giá tối đa mỗi đêm.

    Tham số:
    - city: tên thành phố (VD: 'Đà Nẵng', 'Phú Quốc', 'Hồ Chí Minh')
    - max_price_per_night: giá tối đa mỗi đêm (VNĐ), mặc định không giới hạn

    Trả về danh sách khách sạn phù hợp với tên, số sao, giá, khu vực, rating.
    """
    city = city.strip()
    logger.info(
        "search_hotels called: city=%s, max_price_per_night=%s",
        city,
        max_price_per_night,
    )

    if not city:
        logger.warning("search_hotels missing city")
        return "Thiếu tên thành phố để tìm khách sạn."

    hotels = HOTELS_DB.get(city)
    if hotels is None:
        logger.warning("City not found in HOTELS_DB: %s", city)
        return f"Không tìm thấy dữ liệu khách sạn tại {city}."

    filtered_hotels = [
        hotel for hotel in hotels
        if int(hotel["price_per_night"]) <= max_price_per_night
    ]

    sorted_hotels = sorted(
        filtered_hotels,
        key=lambda h: (-float(h["rating"]), int(h["price_per_night"]))
    )

    if not sorted_hotels:
        logger.info(
            "No hotels under budget: city=%s, max_price_per_night=%s",
            city,
            max_price_per_night,
        )
        return (
            f"Không tìm thấy khách sạn tại {city} với giá dưới "
            f"{format_currency(max_price_per_night)}/đêm. Hãy thử tăng ngân sách."
        )

    lines = [
        f"Khách sạn phù hợp tại {city} "
        f"(tối đa {format_currency(max_price_per_night)}/đêm):"
    ]
    for idx, hotel in enumerate(sorted_hotels, start=1):
        lines.append(
            f"{idx}. {hotel['name']} | {hotel['stars']}★ | "
            f"{hotel['area']} | rating {hotel['rating']} | "
            f"{format_currency(int(hotel['price_per_night']))}/đêm"
        )

    return "\n".join(lines)


@tool
def calculate_budget(total_budget: int, expenses: str) -> str:
    """
    Tính toán ngân sách còn lại sau khi trừ các khoản chi phí.

    Tham số:
    - total_budget: tổng ngân sách ban đầu (VNĐ)
    - expenses: chuỗi mô tả các khoản chi, mỗi khoản cách nhau bởi dấu phẩy,
      định dạng 'tên_khoản:số_tiền' (VD:
      'vé_máy_bay:890000,khách_sạn:650000')

    Trả về bảng chi tiết các khoản chi và số tiền còn lại.
    Nếu vượt ngân sách, cảnh báo rõ ràng số tiền thiếu.
    """
    logger.info(
        "calculate_budget called: total_budget=%s, expenses=%s",
        total_budget,
        expenses,
    )

    if total_budget < 0:
        logger.warning("calculate_budget received negative total_budget=%s", total_budget)
        return "Tổng ngân sách không thể là số âm."

    try:
        parsed_expenses = parse_expenses(expenses)
    except ValueError as exc:
        logger.exception("Failed to parse expenses")
        return (
            "Lỗi định dạng expenses: "
            f"{exc} Ví dụ đúng: 'vé_máy_bay:890000,khách_sạn:650000'"
        )

    total_expense = sum(amount for _, amount in parsed_expenses)
    remaining = total_budget - total_expense

    lines = ["Bảng chi phí:"]
    for name, amount in parsed_expenses:
        lines.append(f"  - {name}: {format_currency(amount)}")

    lines.append("  ---")
    lines.append(f"  Tổng chi: {format_currency(total_expense)}")
    lines.append(f"  Ngân sách: {format_currency(total_budget)}")

    if remaining >= 0:
        lines.append(f"  Còn lại: {format_currency(remaining)}")
        logger.info("Budget OK. Remaining=%s", remaining)
    else:
        deficit = abs(remaining)
        lines.append(f"  Còn lại: -{format_currency(deficit)}")
        lines.append(f"Vượt ngân sách {format_currency(deficit)}! Cần điều chỉnh.")
        logger.warning("Budget exceeded by %s", deficit)

    return "\n".join(lines)