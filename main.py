# -*- coding: utf-8 -*-
"""
تطبيق إدارة المحل - Shop Manager
المطوّر: يوسف دغيش | 779979331
"""
import json
import os
import re
import shutil
import sqlite3
import urllib.error
import urllib.request
import uuid
import webbrowser
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from kivy.metrics import dp
from kivy.graphics import Color, Rectangle
from kivy.graphics.texture import Texture
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivymd.app import MDApp
from kivymd.uix.button import MDFlatButton, MDRaisedButton
from kivymd.uix.card import MDCard
from kivymd.uix.dialog import MDDialog
from kivymd.uix.label import MDLabel
from kivymd.uix.tab import MDTabs, MDTabsBase
from kivymd.uix.textfield import MDTextField

# ==================== بيانات المطوّر ====================
DEVELOPER_NAME = "يوسف دغيش"
DEVELOPER_PHONE = "779979331"
GOLD_COLOR = (1.0, 0.84, 0.0, 1.0)  # ذهبي

# ==================== مسارات التخزين (تعمل على أندرويد والحاسوب) ====================

def _resolve_app_dir() -> str:
    """دليل تخزين آمن يعمل على كل الأجهزة."""
    try:
        from android.storage import app_storage_path  # type: ignore
        return app_storage_path()
    except Exception:
        return os.path.abspath(os.getcwd())

APP_DIR = _resolve_app_dir()
DEFAULT_DB_PATH = os.path.join(APP_DIR, "shop_manager.db")
DEFAULT_CACHE_PATH = os.path.join(APP_DIR, "network_cache.json")
SETTINGS_PATH = os.path.join(APP_DIR, "app_settings.json")


def normalize_phone(phone: str, default_country_code: str = "") -> str:
    digits = re.sub(r"\D+", "", phone or "")
    if not digits:
        return ""
    if digits.startswith("00"):
        digits = digits[2:]
    elif default_country_code and digits.startswith("0"):
        digits = default_country_code.lstrip("+") + digits[1:]
    return digits


def build_debt_message(
    customer_name: str,
    total_debt: float,
    shop_name: str = "المحل",
    currency: str = "",
) -> str:
    amount_str = f"{total_debt:,.2f}".rstrip("0").rstrip(".")
    curr_part = f" {currency}" if currency else ""
    return (
        f"السلام عليكم {customer_name}،\n"
        f"تذكير ودي من {shop_name} بأن رصيد الدين المتبقي عليكم هو: {amount_str}{curr_part}.\n"
        f"شاكرين تعاونكم معنا."
    )


def build_whatsapp_url(phone: str, message: str, default_country_code: str = "") -> str:
    clean_phone = normalize_phone(phone, default_country_code=default_country_code)
    encoded_msg = quote(message or "")
    return f"https://wa.me/{clean_phone}?text={encoded_msg}"


def build_sms_uri(phone: str, message: str = "") -> str:
    clean_phone = re.sub(r"[^\d+]+", "", phone or "")
    if message:
        return f"smsto:{clean_phone}?body={quote(message)}"
    return f"smsto:{clean_phone}"


def open_reminder_channel(
    channel: str,
    phone: str,
    message: str,
    default_country_code: str = "",
) -> str:
    ch = (channel or "").upper()
    if ch == "WHATSAPP":
        uri = build_whatsapp_url(phone, message, default_country_code=default_country_code)
    elif ch == "SMS":
        uri = build_sms_uri(phone, message)
    else:
        raise ValueError("Invalid channel. Choose 'WHATSAPP' or 'SMS'.")

    try:
        from jnius import autoclass  # type: ignore

        Intent = autoclass("android.content.Intent")
        Uri = autoclass("android.net.Uri")
        PythonActivity = autoclass("org.kivy.android.PythonActivity")

        intent = Intent(Intent.ACTION_VIEW)
        intent.setData(Uri.parse(uri))
        if ch == "SMS" and message:
            intent.putExtra("sms_body", message)

        PythonActivity.mActivity.startActivity(intent)
    except Exception:
        webbrowser.open(uri)

    return uri


def get_previous_ym(period_ym: Optional[str] = None) -> str:
    target = period_ym or datetime.now().strftime("%Y-%m")
    year_str, month_str = target.split("-")
    year = int(year_str)
    month = int(month_str)
    if month == 1:
        return f"{year - 1:04d}-12"
    return f"{year:04d}-{month - 1:02d}"


# ==================== الخلفيات المتعددة الاحترافية (تدرّج لوني) ====================

BACKGROUNDS: Dict[str, List[tuple]] = {
    "أزرق ملكي وذهبي": [(5, 10, 40), (18, 50, 120), (32, 90, 175), (212, 175, 55)],
    "ليل وذهب":        [(0, 0, 0), (12, 20, 45), (42, 72, 132), (212, 175, 55)],
    "زمرد وذهبي":      [(2, 30, 25), (10, 82, 70), (32, 132, 102), (212, 175, 55)],
    "عنابي ملكي":      [(25, 5, 35), (72, 16, 82), (142, 42, 102), (230, 180, 80)],
    "غروب وذهب":       [(40, 8, 10), (122, 30, 25), (202, 92, 42), (245, 195, 90)],
    "محيط عميق":       [(3, 18, 35), (10, 60, 95), (25, 122, 152), (200, 212, 222)],
    "فضاء ذهبي":       [(10, 5, 25), (35, 20, 70), (92, 60, 140), (212, 175, 55)],
    "رمال وذهب":       [(30, 22, 12), (82, 60, 35), (162, 125, 70), (240, 215, 150)],
}


def build_gradient_buffer(colors: List[tuple], height: int = 512) -> bytearray:
    """ينتج بايتات تدرّج لوني عمودي متعدد الألوان."""
    if not colors:
        colors = [(0, 0, 0), (40, 40, 40)]
    if len(colors) == 1:
        colors = [colors[0], colors[0]]
    n = len(colors)
    buf = bytearray()
    for i in range(height):
        t = i / (height - 1)
        seg = t * (n - 1)
        idx = min(int(seg), n - 2)
        frac = seg - idx
        c1, c2 = colors[idx], colors[idx + 1]
        buf += bytes([
            int(c1[0] + (c2[0] - c1[0]) * frac),
            int(c1[1] + (c2[1] - c1[1]) * frac),
            int(c1[2] + (c2[2] - c1[2]) * frac),
        ])
    return buf


def make_gradient_texture(colors: List[tuple], height: int = 512):
    """ينشئ خامة Kivy بتدرّج لوني (بدون مكتبات خارجية)."""
    buf = build_gradient_buffer(colors, height)
    texture = Texture.create(size=(1, height))
    texture.blit_buffer(bytes(buf), colorfmt="rgb", bufferfmt="ubyte")
    texture.wrap = "repeat"
    return texture


def set_gradient_background(widget, colors: List[tuple]) -> None:
    """يطبّق تدرّجاً لونياً على خلفية أي ودجت، مع تنظيف القديم."""
    old = getattr(widget, "_bg_instrs", None)
    if old:
        try:
            widget.canvas.before.remove(old[0])
            widget.canvas.before.remove(old[1])
        except Exception:
            pass
    old_upd = getattr(widget, "_bg_upd", None)
    if old_upd:
        try:
            widget.unbind(pos=old_upd, size=old_upd)
        except Exception:
            pass

    texture = make_gradient_texture(colors)
    with widget.canvas.before:
        color_instr = Color(1, 1, 1, 1)
        rect = Rectangle(texture=texture, pos=widget.pos, size=widget.size)

    def _update(*_):
        rect.pos = widget.pos
        rect.size = widget.size

    widget.bind(pos=_update, size=_update)
    widget._bg_instrs = (color_instr, rect)
    widget._bg_upd = _update
    widget._bg_texture = texture


# ==================== الإعدادات والخط العربي ====================

def load_settings() -> Dict[str, Any]:
    try:
        with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def save_settings(data: Dict[str, Any]) -> None:
    try:
        with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


FONT_CANDIDATES = (
    "fonts/Cairo-Regular.ttf",
    "fonts/NotoSansArabic-Regular.ttf",
    "fonts/NotoKufiArabic-Regular.ttf",
    "/system/fonts/NotoSansArabic-Regular.ttf",
    "/system/fonts/NotoNaskhArabic-Regular.ttf",
    "/system/fonts/NotoKufiArabic-Regular.ttf",
    "/system/fonts/DroidSansArabic.ttf",
)


def detect_arabic_font() -> Optional[str]:
    """يكتشف خطاً يدعم العربية على أي جهاز (سامسونج/شاومي/موتورولا/هواوي...)."""
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return path
    return None


ARABIC_FONT = detect_arabic_font()


def apply_arabic_font(widget) -> None:
    """يضبط خطاً عربياً على الودجت وجميع أبنائه (حماية من المربعات الفارغة)."""
    if ARABIC_FONT and hasattr(widget, "font_name"):
        try:
            widget.font_name = ARABIC_FONT
        except Exception:
            pass
    for child in getattr(widget, "children", []):
        apply_arabic_font(child)


# ==================== المرحلة 1 و 5: قاعدة البيانات والنسخ الاحتياطي ====================

class DatabaseManager:
    def __init__(self, db_path: str = DEFAULT_DB_PATH) -> None:
        self.db_path = db_path
        parent_dir = os.path.dirname(os.path.abspath(self.db_path))
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir, exist_ok=True)
        self._init_db()

    def get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    @staticmethod
    def _now_str() -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    @staticmethod
    def _today_str() -> str:
        return datetime.now().strftime("%Y-%m-%d")

    @staticmethod
    def _current_ym() -> str:
        return datetime.now().strftime("%Y-%m")

    def _init_db(self) -> None:
        with self.get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    barcode TEXT DEFAULT '',
                    quantity REAL NOT NULL DEFAULT 0,
                    cost_price REAL NOT NULL DEFAULT 0,
                    sell_price REAL NOT NULL DEFAULT 0,
                    min_quantity REAL NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL
                );
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS customers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    phone TEXT NOT NULL DEFAULT '',
                    total_debt REAL NOT NULL DEFAULT 0,
                    reminder_period TEXT NOT NULL DEFAULT 'NONE',
                    last_reminder_at TEXT DEFAULT NULL
                );
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS sales (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER NOT NULL,
                    customer_id INTEGER DEFAULT NULL,
                    payment_type TEXT NOT NULL CHECK(payment_type IN ('CASH', 'CREDIT', 'GIFT')),
                    quantity REAL NOT NULL,
                    unit_price REAL NOT NULL,
                    total_amount REAL NOT NULL,
                    created_at TEXT NOT NULL,
                    sale_date TEXT NOT NULL,
                    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE RESTRICT,
                    FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE SET NULL
                );
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS product_cost_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER NOT NULL,
                    period_ym TEXT NOT NULL,
                    unit_cost REAL NOT NULL,
                    recorded_at TEXT NOT NULL,
                    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
                );
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS shop_identity (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    shop_id TEXT NOT NULL,
                    shop_name TEXT NOT NULL,
                    owner_phone TEXT NOT NULL,
                    location_area_or_coords TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS local_stock_signals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER DEFAULT NULL,
                    item_name TEXT NOT NULL,
                    signal_type TEXT NOT NULL CHECK(signal_type IN ('NEEDED', 'SURPLUS')),
                    quantity REAL NOT NULL DEFAULT 1,
                    notes TEXT DEFAULT '',
                    updated_at TEXT NOT NULL
                );
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS exchange_requests (
                    id TEXT PRIMARY KEY,
                    from_shop_id TEXT NOT NULL,
                    from_shop_name TEXT NOT NULL,
                    to_shop_id TEXT NOT NULL,
                    item_name TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    request_type TEXT NOT NULL CHECK(request_type IN ('REQUEST_ITEM', 'OFFER_SURPLUS')),
                    message TEXT DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'PENDING',
                    created_at TEXT NOT NULL
                );
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS shop_offers (
                    offer_id TEXT PRIMARY KEY,
                    shop_id TEXT NOT NULL,
                    shop_name TEXT NOT NULL,
                    shop_location TEXT NOT NULL,
                    owner_phone TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    price_or_discount TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL
                );
            """)

            cursor.execute("CREATE INDEX IF NOT EXISTS idx_products_name ON products(name);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_products_barcode ON products(barcode);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_customers_name ON customers(name);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_customers_phone ON customers(phone);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_customers_debt ON customers(total_debt DESC, name ASC);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_sales_date ON sales(sale_date);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_cost_history_prod_ym ON product_cost_history(product_id, period_ym);")
            conn.commit()

    def add_or_update_product(
        self,
        name: str,
        barcode: str = "",
        quantity: float = 0.0,
        cost_price: float = 0.0,
        sell_price: float = 0.0,
        min_quantity: float = 0.0,
        increment_if_exists: bool = False,
    ) -> int:
        clean_name = (name or "").strip()
        clean_barcode = (barcode or "").strip()
        now = self._now_str()
        ym = self._current_ym()

        with self.get_connection() as conn:
            cursor = conn.cursor()
            existing = None

            if clean_barcode:
                cursor.execute("SELECT * FROM products WHERE barcode = ? LIMIT 1;", (clean_barcode,))
                existing = cursor.fetchone()

            if existing is None:
                cursor.execute("SELECT * FROM products WHERE LOWER(name) = LOWER(?) LIMIT 1;", (clean_name,))
                existing = cursor.fetchone()

            if existing:
                prod_id = int(existing["id"])
                new_qty = (float(existing["quantity"]) + float(quantity)) if increment_if_exists else float(quantity)
                new_cost = float(cost_price) if cost_price > 0 else float(existing["cost_price"])
                new_sell = float(sell_price) if sell_price > 0 else float(existing["sell_price"])
                new_min = float(min_quantity) if min_quantity >= 0 else float(existing["min_quantity"])

                cursor.execute("""
                    UPDATE products
                    SET name = ?, barcode = ?, quantity = ?, cost_price = ?, sell_price = ?, min_quantity = ?, updated_at = ?
                    WHERE id = ?;
                """, (clean_name or existing["name"], clean_barcode or existing["barcode"], new_qty, new_cost, new_sell, new_min, now, prod_id))
            else:
                cursor.execute("""
                    INSERT INTO products (name, barcode, quantity, cost_price, sell_price, min_quantity, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?);
                """, (clean_name, clean_barcode, float(quantity), float(cost_price), float(sell_price), float(min_quantity), now))
                prod_id = int(cursor.lastrowid)
                new_cost = float(cost_price)

            if new_cost > 0:
                cursor.execute("""
                    INSERT INTO product_cost_history (product_id, period_ym, unit_cost, recorded_at)
                    VALUES (?, ?, ?, ?);
                """, (prod_id, ym, new_cost, now))

            conn.commit()
            return prod_id

    def search_products(self, query: str = "") -> List[Dict[str, Any]]:
        q = (query or "").strip()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if not q:
                cursor.execute("SELECT * FROM products ORDER BY name ASC;")
            else:
                like_q = f"%{q}%"
                cursor.execute("""
                    SELECT * FROM products
                    WHERE name LIKE ? OR barcode LIKE ?
                    ORDER BY name ASC;
                """, (like_q, like_q))
            return [dict(row) for row in cursor.fetchall()]

    def add_customer(
        self,
        name: str,
        phone: str = "",
        initial_debt: float = 0.0,
        reminder_period: str = "NONE",
    ) -> int:
        period = reminder_period.upper() if reminder_period.upper() in ("WEEKLY", "MONTHLY", "NONE") else "NONE"
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO customers (name, phone, total_debt, reminder_period, last_reminder_at)
                VALUES (?, ?, ?, ?, NULL);
            """, ((name or "").strip(), (phone or "").strip(), float(initial_debt), period))
            conn.commit()
            return int(cursor.lastrowid)

    def search_customers(self, query: str = "") -> List[Dict[str, Any]]:
        q = (query or "").strip()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if not q:
                cursor.execute("SELECT * FROM customers ORDER BY total_debt DESC, name ASC;")
            else:
                like_q = f"%{q}%"
                cursor.execute("""
                    SELECT * FROM customers
                    WHERE name LIKE ? OR phone LIKE ?
                    ORDER BY total_debt DESC, name ASC;
                """, (like_q, like_q))
            return [dict(row) for row in cursor.fetchall()]

    def mark_customer_reminded(self, customer_id: int) -> None:
        now = self._now_str()
        with self.get_connection() as conn:
            conn.execute("UPDATE customers SET last_reminder_at = ? WHERE id = ?;", (now, customer_id))
            conn.commit()

    def record_debt_payment(self, customer_id: int, amount: float) -> float:
        if amount <= 0:
            raise ValueError("Payment amount must be greater than zero.")
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT total_debt FROM customers WHERE id = ?;", (customer_id,))
            row = cursor.fetchone()
            if not row:
                raise ValueError("Customer not found.")
            new_debt = max(0.0, float(row["total_debt"]) - float(amount))
            cursor.execute("UPDATE customers SET total_debt = ? WHERE id = ?;", (new_debt, customer_id))
            conn.commit()
            return new_debt

    def record_sale(
        self,
        product_id: int,
        quantity: float,
        payment_type: str,
        customer_id: Optional[int] = None,
        unit_price_override: Optional[float] = None,
    ) -> Dict[str, Any]:
        p_type = (payment_type or "").upper()
        if p_type not in ("CASH", "CREDIT", "GIFT"):
            raise ValueError("payment_type must be CASH, CREDIT, or GIFT.")
        if quantity <= 0:
            raise ValueError("quantity must be greater than zero.")
        if p_type == "CREDIT" and customer_id is None:
            raise ValueError("customer_id is required for CREDIT sales.")

        now = self._now_str()
        today = self._today_str()

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM products WHERE id = ?;", (product_id,))
            prod = cursor.fetchone()
            if not prod:
                raise ValueError("Product not found.")

            current_qty = float(prod["quantity"])
            if current_qty < quantity:
                raise ValueError(f"Insufficient stock. Available: {current_qty}, Requested: {quantity}")

            unit_price = float(unit_price_override) if unit_price_override is not None else float(prod["sell_price"])
            total_amount = round(float(quantity) * unit_price, 2)
            new_stock = round(current_qty - float(quantity), 4)

            cursor.execute("""
                UPDATE products SET quantity = ?, updated_at = ? WHERE id = ?;
            """, (new_stock, now, product_id))

            if p_type == "CREDIT":
                cursor.execute("SELECT id, total_debt FROM customers WHERE id = ?;", (customer_id,))
                cust = cursor.fetchone()
                if not cust:
                    raise ValueError("Customer not found for CREDIT sale.")
                new_cust_debt = round(float(cust["total_debt"]) + total_amount, 2)
                cursor.execute("UPDATE customers SET total_debt = ? WHERE id = ?;", (new_cust_debt, customer_id))

            cursor.execute("""
                INSERT INTO sales (product_id, customer_id, payment_type, quantity, unit_price, total_amount, created_at, sale_date)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """, (product_id, customer_id, p_type, float(quantity), unit_price, total_amount, now, today))

            sale_id = int(cursor.lastrowid)
            conn.commit()
            return {
                "sale_id": sale_id,
                "product_id": product_id,
                "payment_type": p_type,
                "quantity": float(quantity),
                "total_amount": total_amount,
                "remaining_stock": new_stock,
            }

    def get_daily_breakdown(self, target_date: Optional[str] = None) -> Dict[str, float]:
        day = target_date or self._today_str()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT
                    COALESCE(SUM(total_amount), 0) AS total_sales,
                    COALESCE(SUM(CASE WHEN payment_type = 'CASH' THEN total_amount ELSE 0 END), 0) AS cash_sales,
                    COALESCE(SUM(CASE WHEN payment_type = 'CREDIT' THEN total_amount ELSE 0 END), 0) AS credit_sales,
                    COALESCE(SUM(CASE WHEN payment_type = 'GIFT' THEN total_amount ELSE 0 END), 0) AS gift_sales
                FROM sales
                WHERE sale_date = ?;
            """, (day,))
            row = cursor.fetchone()

            cursor.execute("SELECT COALESCE(SUM(total_debt), 0) AS total_all_debts FROM customers;")
            debt_row = cursor.fetchone()

            return {
                "date": day,
                "total_sales": round(float(row["total_sales"]), 2),
                "cash_sales": round(float(row["cash_sales"]), 2),
                "credit_sales": round(float(row["credit_sales"]), 2),
                "gift_sales": round(float(row["gift_sales"]), 2),
                "total_all_debts": round(float(debt_row["total_all_debts"]), 2),
            }

    def get_all_time_sales_total(self) -> float:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COALESCE(SUM(total_amount), 0) AS grand_total FROM sales;")
            row = cursor.fetchone()
            return round(float(row["grand_total"]), 2)

    def export_backup(self, destination_path: str) -> str:
        dest_dir = os.path.dirname(os.path.abspath(destination_path))
        if dest_dir and not os.path.exists(dest_dir):
            os.makedirs(dest_dir, exist_ok=True)
        with self.get_connection() as src_conn:
            with sqlite3.connect(destination_path) as dst_conn:
                src_conn.backup(dst_conn)
        return destination_path

    def restore_backup(self, backup_file_path: str) -> None:
        if not os.path.exists(backup_file_path):
            raise FileNotFoundError(f"Backup file not found: {backup_file_path}")
        shutil.copy2(backup_file_path, self.db_path)
        self._init_db()


# ==================== المرحلة 2: الفواتير OCR ومقارنة التكلفة الشهرية ====================

class InvoiceOCRService:
    def __init__(self, db_manager: DatabaseManager) -> None:
        self.db = db_manager

    def extract_text_from_image(self, image_path: str) -> str:
        if not image_path:
            raise ValueError("image_path is required for OCR extraction.")
        try:
            from PIL import Image  # type: ignore
            import pytesseract  # type: ignore

            img = Image.open(image_path)
            text = pytesseract.image_to_string(img, lang="ara+eng")
            if text and text.strip():
                return text
            return pytesseract.image_to_string(img) or ""
        except Exception:
            return ""

    @staticmethod
    def parse_invoice_lines(raw_text: str) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        if not raw_text:
            return items

        for raw_line in raw_text.splitlines():
            line = raw_line.strip()
            if not line or len(line) < 2:
                continue

            barcode_match = re.search(r"\b(\d{8,14})\b", line)
            barcode_optional = barcode_match.group(1) if barcode_match else ""
            cleaned_line = line.replace(barcode_optional, " ").strip() if barcode_optional else line

            numbers = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", cleaned_line)]
            name_part = re.sub(r"[\d.,:xX*×=\-|/]+", " ", cleaned_line)
            item_name = re.sub(r"\s+", " ", name_part).strip() or f"صنف {len(items) + 1}"

            if len(numbers) >= 2:
                quantity = numbers[0] if numbers[0] > 0 else 1.0
                unit_cost = numbers[1]
            elif len(numbers) == 1:
                quantity = 1.0
                unit_cost = numbers[0]
            else:
                quantity = 1.0
                unit_cost = 0.0

            items.append({
                "item_name": item_name,
                "quantity": float(quantity),
                "unit_cost": float(unit_cost),
                "barcode_optional": barcode_optional,
            })

        return items

    def scan_invoice_for_review(
        self,
        image_path: Optional[str] = None,
        raw_text_override: Optional[str] = None,
    ) -> Dict[str, Any]:
        raw_text = raw_text_override if raw_text_override is not None else self.extract_text_from_image(image_path or "")
        return {
            "raw_text": raw_text,
            "items": self.parse_invoice_lines(raw_text),
            "requires_user_review": True,
        }

    def confirm_and_apply_invoice(
        self,
        reviewed_items: List[Dict[str, Any]],
        period_ym: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        target_ym = period_ym or datetime.now().strftime("%Y-%m")
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        applied: List[Dict[str, Any]] = []

        for entry in reviewed_items:
            name = str(entry.get("item_name") or "").strip()
            if not name:
                continue
            qty = float(entry.get("quantity") or 0.0)
            unit_cost = float(entry.get("unit_cost") or 0.0)
            barcode = str(entry.get("barcode_optional") or "").strip()

            prod_id = self.db.add_or_update_product(
                name=name,
                barcode=barcode,
                quantity=qty,
                cost_price=unit_cost,
                increment_if_exists=True,
            )

            with self.db.get_connection() as conn:
                conn.execute("""
                    INSERT INTO product_cost_history (product_id, period_ym, unit_cost, recorded_at)
                    VALUES (?, ?, ?, ?);
                """, (prod_id, target_ym, unit_cost, now_str))
                conn.commit()

            applied.append(self.compare_product_monthly_cost(prod_id, current_ym=target_ym))

        return applied

    def compare_product_monthly_cost(
        self,
        product_id: int,
        current_ym: Optional[str] = None,
    ) -> Dict[str, Any]:
        curr_period = current_ym or datetime.now().strftime("%Y-%m")
        prev_period = get_previous_ym(curr_period)

        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, name, cost_price FROM products WHERE id = ?;", (product_id,))
            prod_row = cursor.fetchone()
            product_name = prod_row["name"] if prod_row else f"Product #{product_id}"
            fallback_cost = float(prod_row["cost_price"]) if prod_row else 0.0

            cursor.execute("""
                SELECT unit_cost FROM product_cost_history
                WHERE product_id = ? AND period_ym = ?
                ORDER BY id DESC LIMIT 1;
            """, (product_id, curr_period))
            curr_row = cursor.fetchone()
            current_cost = float(curr_row["unit_cost"]) if curr_row else fallback_cost

            cursor.execute("""
                SELECT unit_cost FROM product_cost_history
                WHERE product_id = ? AND period_ym = ?
                ORDER BY id DESC LIMIT 1;
            """, (product_id, prev_period))
            prev_row = cursor.fetchone()

        if prev_row is None:
            return {
                "product_id": product_id,
                "product_name": product_name,
                "current_period": curr_period,
                "previous_period": prev_period,
                "current_month_cost": round(current_cost, 2),
                "previous_month_cost": None,
                "price_difference_amount": 0.0,
                "price_difference_percent": 0.0,
                "trend_direction": "NO_PREVIOUS_DATA",
            }

        prev_cost = float(prev_row["unit_cost"])
        diff_amount = round(current_cost - prev_cost, 2)
        diff_percent = round(((current_cost - prev_cost) / prev_cost) * 100.0, 2) if prev_cost > 0 else 0.0
        trend = "UP" if diff_amount > 0 else ("DOWN" if diff_amount < 0 else "UNCHANGED")

        return {
            "product_id": product_id,
            "product_name": product_name,
            "current_period": curr_period,
            "previous_period": prev_period,
            "current_month_cost": round(current_cost, 2),
            "previous_month_cost": round(prev_cost, 2),
            "price_difference_amount": diff_amount,
            "price_difference_percent": diff_percent,
            "trend_direction": trend,
        }

    def get_all_products_monthly_comparison(self, current_ym: Optional[str] = None) -> List[Dict[str, Any]]:
        products = self.db.search_products("")
        return [self.compare_product_monthly_cost(int(p["id"]), current_ym=current_ym) for p in products]


# ==================== المرحلة 3 و 4: شبكة المحلات والعروض ====================

class ShopNetworkService:
    def __init__(
        self,
        db_manager: DatabaseManager,
        api_base_url: str = "",
        cache_file_path: str = DEFAULT_CACHE_PATH,
    ) -> None:
        self.db = db_manager
        self.api_base_url = (api_base_url or "").rstrip("/")
        self.cache_file_path = cache_file_path

    @staticmethod
    def _now_str() -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def get_shop_identity(self) -> Optional[Dict[str, str]]:
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM shop_identity WHERE id = 1;")
            row = cursor.fetchone()
            return dict(row) if row else None

    def build_local_shop_signals(self, fast_moving_min_qty_sold: float = 5.0) -> Dict[str, Any]:
        identity = self.get_shop_identity() or {
            "shop_id": "local_shop",
            "shop_name": "محلي",
            "owner_phone": "",
            "location_area_or_coords": "",
        }
        needed_items: List[Dict[str, Any]] = []
        fast_moving_items: List[Dict[str, Any]] = []
        surplus_items: List[Dict[str, Any]] = []

        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, name, quantity, min_quantity
                FROM products
                WHERE min_quantity > 0 AND quantity <= min_quantity;
            """)
            for row in cursor.fetchall():
                needed_items.append({
                    "product_id": int(row["id"]),
                    "item_name": row["name"],
                    "quantity": float(row["quantity"]),
                    "min_quantity": float(row["min_quantity"]),
                })

            cursor.execute("SELECT * FROM local_stock_signals ORDER BY id DESC;")
            for row in cursor.fetchall():
                entry = {
                    "item_name": row["item_name"],
                    "quantity": float(row["quantity"]),
                    "notes": row["notes"] or "",
                }
                if row["signal_type"] == "NEEDED":
                    needed_items.append(entry)
                elif row["signal_type"] == "SURPLUS":
                    surplus_items.append(entry)

            cursor.execute("""
                SELECT p.id, p.name, p.quantity, COALESCE(SUM(s.quantity), 0) AS total_sold
                FROM products p
                JOIN sales s ON s.product_id = p.id
                GROUP BY p.id, p.name, p.quantity
                HAVING total_sold >= ?
                ORDER BY total_sold DESC;
            """, (float(fast_moving_min_qty_sold),))
            for row in cursor.fetchall():
                fast_moving_items.append({
                    "product_id": int(row["id"]),
                    "item_name": row["name"],
                    "current_quantity": float(row["quantity"]),
                    "total_sold": float(row["total_sold"]),
                })

        return {
            "shop": identity,
            "needed_items": needed_items,
            "fast_moving_items": fast_moving_items,
            "available_surplus_for_exchange": surplus_items,
        }

    def _load_cache(self) -> Dict[str, Any]:
        if not os.path.exists(self.cache_file_path):
            return {"peer_shops": [], "offers": []}
        try:
            with open(self.cache_file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {"peer_shops": [], "offers": []}
        except Exception:
            return {"peer_shops": [], "offers": []}

    def _save_cache(self, payload: Dict[str, Any]) -> None:
        try:
            with open(self.cache_file_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _http_request(self, method: str, path: str, body: Optional[Dict[str, Any]] = None) -> Optional[Any]:
        if not self.api_base_url:
            return None
        url = f"{self.api_base_url}{path}"
        data_bytes = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data_bytes, headers={"Content-Type": "application/json"}, method=method.upper())
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except Exception:
            return None

    def upsert_offer(
        self,
        title: str,
        description: str,
        price_or_discount: str,
        is_active: bool = True,
        offer_id: Optional[str] = None,
        shop_name_override: Optional[str] = None,
        shop_location_override: Optional[str] = None,
        owner_phone_override: Optional[str] = None,
    ) -> Dict[str, Any]:
        identity = self.get_shop_identity() or {}
        resolved_offer_id = (offer_id or f"offer_{uuid.uuid4().hex[:10]}").strip()
        offer_data = {
            "offer_id": resolved_offer_id,
            "shop_id": identity.get("shop_id") or "local_shop",
            "shop_name": (shop_name_override or identity.get("shop_name") or "محلي").strip(),
            "shop_location": (shop_location_override or identity.get("location_area_or_coords") or "").strip(),
            "owner_phone": (owner_phone_override or identity.get("owner_phone") or "").strip(),
            "title": (title or "").strip(),
            "description": (description or "").strip(),
            "price_or_discount": str(price_or_discount or "").strip(),
            "is_active": bool(is_active),
            "updated_at": self._now_str(),
        }

        with self.db.get_connection() as conn:
            conn.execute("""
                INSERT INTO shop_offers (
                    offer_id, shop_id, shop_name, shop_location, owner_phone,
                    title, description, price_or_discount, is_active, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(offer_id) DO UPDATE SET
                    shop_name = excluded.shop_name,
                    shop_location = excluded.shop_location,
                    owner_phone = excluded.owner_phone,
                    title = excluded.title,
                    description = excluded.description,
                    price_or_discount = excluded.price_or_discount,
                    is_active = excluded.is_active,
                    updated_at = excluded.updated_at;
            """, (
                offer_data["offer_id"],
                offer_data["shop_id"],
                offer_data["shop_name"],
                offer_data["shop_location"],
                offer_data["owner_phone"],
                offer_data["title"],
                offer_data["description"],
                offer_data["price_or_discount"],
                1 if is_active else 0,
                offer_data["updated_at"],
            ))
            conn.commit()

        self._http_request("POST", "/offers", offer_data)
        return offer_data

    def get_customer_offers_grouped_by_shop(self, active_only: bool = True) -> List[Dict[str, Any]]:
        remote_offers = self._http_request("GET", "/offers")
        cache = self._load_cache()

        if isinstance(remote_offers, list):
            cache["offers"] = remote_offers
            self._save_cache(cache)
            rows_list = remote_offers
        else:
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                if active_only:
                    cursor.execute("SELECT * FROM shop_offers WHERE is_active = 1 ORDER BY updated_at DESC;")
                else:
                    cursor.execute("SELECT * FROM shop_offers ORDER BY updated_at DESC;")
                db_rows = [dict(r) for r in cursor.fetchall()]
            rows_list = db_rows if db_rows else cache.get("offers", [])

        grouped: Dict[str, Dict[str, Any]] = {}
        for item in rows_list:
            if active_only and (item.get("is_active") is False or item.get("is_active") == 0):
                continue
            s_id = str(item.get("shop_id") or item.get("shop_name") or "shop")
            phone = str(item.get("owner_phone") or "").strip()
            clean_tel = re.sub(r"[^\d+]+", "", phone)

            if s_id not in grouped:
                grouped[s_id] = {
                    "shop_id": s_id,
                    "shop_name": str(item.get("shop_name") or ""),
                    "shop_location": str(item.get("shop_location") or ""),
                    "owner_phone": phone,
                    "call_uri": f"tel:{clean_tel}" if clean_tel else "",
                    "offers": [],
                }

            detail_text = f"{item.get('title', '')} - {item.get('description', '')} ({item.get('price_or_discount', '')})".strip(" -")
            grouped[s_id]["offers"].append({
                "offer_id": item.get("offer_id"),
                "title": str(item.get("title") or ""),
                "description": str(item.get("description") or ""),
                "price_or_discount": str(item.get("price_or_discount") or ""),
                "offer_details": detail_text,
            })

        return list(grouped.values())

    @staticmethod
    def trigger_direct_phone_call(owner_phone: str) -> str:
        clean_phone = re.sub(r"[^\d+]+", "", owner_phone or "")
        if not clean_phone:
            raise ValueError("owner_phone is empty.")
        tel_uri = f"tel:{clean_phone}"
        try:
            from jnius import autoclass  # type: ignore

            Intent = autoclass("android.content.Intent")
            Uri = autoclass("android.net.Uri")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")

            intent = Intent(Intent.ACTION_DIAL)
            intent.setData(Uri.parse(tel_uri))
            PythonActivity.mActivity.startActivity(intent)
        except Exception:
            webbrowser.open(tel_uri)
        return tel_uri


# ==================== واجهة التطبيق الرئيسية ====================

class TabPanel(BoxLayout, MDTabsBase):
    pass


class ShopManagerApp(MDApp):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.db = DatabaseManager(DEFAULT_DB_PATH)
        self.ocr = InvoiceOCRService(self.db)
        self.network = ShopNetworkService(self.db)
        self._dialog: Optional[MDDialog] = None
        self._bg_dialog: Optional[MDDialog] = None

    # ---------- أدوات مساعدة ----------

    def show_dialog(self, title: str, text: str) -> None:
        if self._dialog:
            try:
                self._dialog.dismiss()
            except Exception:
                pass
        self._dialog = MDDialog(
            title=title,
            text=text,
            buttons=[MDFlatButton(text="حسناً", on_release=lambda *_: self._dialog.dismiss())],
        )
        apply_arabic_font(self._dialog)
        self._dialog.open()

    def _make_dialog(self, title: str, content, buttons) -> MDDialog:
        dlg = MDDialog(title=title, type="custom", content_cls=content, buttons=buttons)
        apply_arabic_font(dlg)
        return dlg

    # ---------- الخلفيات ----------

    def current_background_name(self) -> str:
        name = load_settings().get("background")
        if name in BACKGROUNDS:
            return name
        return "أزرق ملكي وذهبي"

    def apply_background(self) -> None:
        if not self.root:
            return
        colors = BACKGROUNDS.get(self.current_background_name()) or list(BACKGROUNDS.values())[0]
        try:
            set_gradient_background(self.root, colors)
        except Exception:
            pass

    def open_background_picker(self) -> None:
        box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))
        for name in BACKGROUNDS.keys():
            box.add_widget(MDRaisedButton(
                text=f"🎨 {name}",
                size_hint_y=None,
                height=dp(44),
                on_release=lambda *_, n=name: self._choose_background(n),
            ))
        scroll = ScrollView()
        scroll.add_widget(box)

        def close(*_):
            if self._bg_dialog:
                self._bg_dialog.dismiss()

        self._bg_dialog = self._make_dialog(
            "اختر خلفية التطبيق",
            scroll,
            [MDFlatButton(text="إغلاق", on_release=close)],
        )
        self._bg_dialog.open()

    def _choose_background(self, name: str) -> None:
        settings = load_settings()
        settings["background"] = name
        save_settings(settings)
        if self._bg_dialog:
            try:
                self._bg_dialog.dismiss()
            except Exception:
                pass
        self.apply_background()
        self.show_dialog("تم", f"تم اختيار خلفية: {name}")

    def open_about(self) -> None:
        self.show_dialog(
            "عن المطوّر",
            f"تم تطوير هذا التطبيق بواسطة:\n\n{DEVELOPER_NAME}\n\nرقم التواصل: {DEVELOPER_PHONE}",
        )

    # ---------- بناء الواجهة ----------

    def build(self):
        self.theme_cls.primary_palette = "Teal"
        self.theme_cls.theme_style = "Dark"

        root = BoxLayout(orientation="vertical")
        tabs = MDTabs()

        # تبويب 1: المخزون والمبيعات
        inv_tab = TabPanel(title="المخزون والمبيعات")
        inv_box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        self.summary_label = MDLabel(text="", halign="right", size_hint_y=None, height=dp(70))
        self.prod_search = MDTextField(hint_text="بحث بالاسم أو الباركود...", on_text=lambda *_: self.refresh_products())
        inv_btns = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
        inv_btns.add_widget(MDRaisedButton(text="إضافة صنف", on_release=lambda *_: self.open_add_product()))
        inv_btns.add_widget(MDRaisedButton(text="تسجيل بيع", on_release=lambda *_: self.open_record_sale()))
        self.prod_scroll = ScrollView()
        self.prod_list = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        self.prod_list.bind(minimum_height=self.prod_list.setter("height"))
        self.prod_scroll.add_widget(self.prod_list)

        inv_box.add_widget(self.summary_label)
        inv_box.add_widget(self.prod_search)
        inv_box.add_widget(inv_btns)
        inv_box.add_widget(self.prod_scroll)
        inv_tab.add_widget(inv_box)
        tabs.add_widget(inv_tab)

        # تبويب 2: الديون والتذكيرات
        debts_tab = TabPanel(title="الديون")
        debts_box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        self.cust_search = MDTextField(hint_text="بحث بالاسم أو الهاتف...", on_text=lambda *_: self.refresh_customers())
        debts_box.add_widget(self.cust_search)
        debts_box.add_widget(MDRaisedButton(text="إضافة عميل", size_hint_y=None, height=dp(42), on_release=lambda *_: self.open_add_customer()))
        self.cust_scroll = ScrollView()
        self.cust_list = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        self.cust_list.bind(minimum_height=self.cust_list.setter("height"))
        self.cust_scroll.add_widget(self.cust_list)
        debts_box.add_widget(self.cust_scroll)
        debts_tab.add_widget(debts_box)
        tabs.add_widget(debts_tab)

        # تبويب 3: الفواتير والمقارنة الشهرية
        ocr_tab = TabPanel(title="الفواتير والأسعار")
        ocr_box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        self.ocr_img_input = MDTextField(hint_text="مسار صورة الفاتورة...")
        self.ocr_txt_input = MDTextField(hint_text="نص الفاتورة (مثال: سكر 5 20)...", multiline=True, size_hint_y=None, height=dp(80))
        ocr_btns = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
        ocr_btns.add_widget(MDRaisedButton(text="ترحيل للمخزون", on_release=lambda *_: self.run_ocr_update()))
        ocr_btns.add_widget(MDRaisedButton(text="مقارنة الأسعار", on_release=lambda *_: self.refresh_price_comparison()))
        self.ocr_scroll = ScrollView()
        self.ocr_list = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        self.ocr_list.bind(minimum_height=self.ocr_list.setter("height"))
        self.ocr_scroll.add_widget(self.ocr_list)
        ocr_box.add_widget(self.ocr_img_input)
        ocr_box.add_widget(self.ocr_txt_input)
        ocr_box.add_widget(ocr_btns)
        ocr_box.add_widget(self.ocr_scroll)
        ocr_tab.add_widget(ocr_box)
        tabs.add_widget(ocr_tab)

        # تبويب 4: العروض والنسخ والإعدادات
        net_tab = TabPanel(title="العروض والنسخ")
        net_box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        net_btns_1 = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
        net_btns_1.add_widget(MDRaisedButton(text="إضافة عرض", on_release=lambda *_: self.open_add_offer()))
        net_btns_1.add_widget(MDRaisedButton(text="تغيير الخلفية 🎨", on_release=lambda *_: self.open_background_picker()))
        net_btns_2 = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
        net_btns_2.add_widget(MDFlatButton(text="نسخ احتياطي", on_release=lambda *_: self.backup_db()))
        net_btns_2.add_widget(MDFlatButton(text="استعادة", on_release=lambda *_: self.restore_db()))
        net_btns_2.add_widget(MDFlatButton(text="عن المطوّر", on_release=lambda *_: self.open_about()))
        self.offers_scroll = ScrollView()
        self.offers_list = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        self.offers_list.bind(minimum_height=self.offers_list.setter("height"))
        self.offers_scroll.add_widget(self.offers_list)
        net_box.add_widget(net_btns_1)
        net_box.add_widget(net_btns_2)
        net_box.add_widget(self.offers_scroll)
        net_tab.add_widget(net_box)
        tabs.add_widget(net_tab)

        root.add_widget(tabs)

        # شريط المطوّر الذهبي أسفل الشاشة (دائم الظهور)
        footer = BoxLayout(size_hint_y=None, height=dp(30), padding=(0, 0, 0, dp(2)))
        dev_label = MDLabel(
            text=f"المطوّر: {DEVELOPER_NAME}  |  {DEVELOPER_PHONE}",
            halign="center",
            valign="middle",
            theme_text_color="Custom",
            text_color=GOLD_COLOR,
            bold=True,
            size_hint_y=None,
            height=dp(26),
        )
        footer.add_widget(dev_label)
        root.add_widget(footer)

        self.refresh_products()
        self.refresh_customers()
        self.refresh_price_comparison()
        self.refresh_offers()
        apply_arabic_font(root)
        return root

    def on_start(self):
        self.apply_background()

    # ---------- المخزون والمبيعات ----------

    def refresh_products(self) -> None:
        daily = self.db.get_daily_breakdown()
        grand = self.db.get_all_time_sales_total()
        self.summary_label.text = (
            f"اليوم ({daily['date']}): إجمالي {daily['total_sales']} | نقدي {daily['cash_sales']} | آجل {daily['credit_sales']} | هدايا {daily['gift_sales']}\n"
            f"إجمالي المبيعات الكامل: {grand} | إجمالي كل الديون: {daily['total_all_debts']}"
        )
        self.prod_list.clear_widgets()
        for p in self.db.search_products(self.prod_search.text):
            card = MDCard(orientation="vertical", padding=dp(8), size_hint_y=None, height=dp(66), elevation=1)
            card.add_widget(MDLabel(text=f"#{p['id']} - {p['name']} | باركود: {p['barcode'] or '-'}", halign="right", bold=True))
            card.add_widget(MDLabel(text=f"الكمية: {p['quantity']} | تكلفة: {p['cost_price']} | بيع: {p['sell_price']}", halign="right"))
            self.prod_list.add_widget(card)

    def open_add_product(self) -> None:
        box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None, height=dp(370))
        f_name = MDTextField(hint_text="اسم الصنف")
        f_bar = MDTextField(hint_text="الباركود")
        f_qty = MDTextField(hint_text="الكمية", input_filter="float")
        f_cost = MDTextField(hint_text="سعر التكلفة", input_filter="float")
        f_sell = MDTextField(hint_text="سعر البيع", input_filter="float")
        f_min = MDTextField(hint_text="الحد الأدنى", input_filter="float")
        for w in (f_name, f_bar, f_qty, f_cost, f_sell, f_min):
            box.add_widget(w)

        def save(*_):
            if not f_name.text.strip():
                return
            self.db.add_or_update_product(
                name=f_name.text,
                barcode=f_bar.text,
                quantity=float(f_qty.text or 0),
                cost_price=float(f_cost.text or 0),
                sell_price=float(f_sell.text or 0),
                min_quantity=float(f_min.text or 0),
            )
            dlg.dismiss()
            self.refresh_products()

        dlg = self._make_dialog("إضافة صنف", box, [
            MDFlatButton(text="إلغاء", on_release=lambda *_: dlg.dismiss()),
            MDRaisedButton(text="حفظ", on_release=save),
        ])
        dlg.open()

    def open_record_sale(self) -> None:
        box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None, height=dp(240))
        f_pid = MDTextField(hint_text="رقم الصنف ID", input_filter="int")
        f_qty = MDTextField(hint_text="الكمية", input_filter="float", text="1")
        f_type = MDTextField(hint_text="CASH أو CREDIT أو GIFT", text="CASH")
        f_cid = MDTextField(hint_text="رقم العميل ID (للـ CREDIT)", input_filter="int")
        for w in (f_pid, f_qty, f_type, f_cid):
            box.add_widget(w)

        def submit(*_):
            try:
                res = self.db.record_sale(
                    product_id=int(f_pid.text),
                    quantity=float(f_qty.text or 1),
                    payment_type=(f_type.text or "CASH").strip().upper(),
                    customer_id=int(f_cid.text) if f_cid.text.strip() else None,
                )
                dlg.dismiss()
                self.refresh_products()
                self.refresh_customers()
                self.show_dialog("تم البيع", f"الإجمالي: {res['total_amount']} | المتبقي: {res['remaining_stock']}")
            except Exception as exc:
                self.show_dialog("خطأ", str(exc))

        dlg = self._make_dialog("تسجيل بيع", box, [
            MDFlatButton(text="إلغاء", on_release=lambda *_: dlg.dismiss()),
            MDRaisedButton(text="تأكيد", on_release=submit),
        ])
        dlg.open()

    # ---------- الديون والتذكيرات ----------

    def refresh_customers(self) -> None:
        self.cust_list.clear_widgets()
        for c in self.db.search_customers(self.cust_search.text):
            card = MDCard(orientation="vertical", padding=dp(8), size_hint_y=None, height=dp(106), elevation=1)
            card.add_widget(MDLabel(text=f"#{c['id']} - {c['name']} | هاتف: {c['phone'] or '-'}", halign="right", bold=True))
            card.add_widget(MDLabel(text=f"الدين: {c['total_debt']} | الفترة: {c['reminder_period']}", halign="right"))
            row = BoxLayout(size_hint_y=None, height=dp(34), spacing=dp(6))
            row.add_widget(MDRaisedButton(text="WhatsApp", on_release=lambda *_, cust=c: self._send_rem(cust, "WHATSAPP")))
            row.add_widget(MDRaisedButton(text="SMS", on_release=lambda *_, cust=c: self._send_rem(cust, "SMS")))
            card.add_widget(row)
            self.cust_list.add_widget(card)

    def _send_rem(self, cust: dict, ch: str) -> None:
        if not (cust.get("phone") or "").strip():
            self.show_dialog("تنبيه", "هذا العميل لا يملك رقم هاتف.")
            return
        msg = build_debt_message(cust["name"], float(cust["total_debt"]))
        try:
            open_reminder_channel(ch, cust["phone"], msg)
            self.db.mark_customer_reminded(int(cust["id"]))
        except Exception as exc:
            self.show_dialog("تنبيه", str(exc))
        self.refresh_customers()

    def open_add_customer(self) -> None:
        box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None, height=dp(250))
        f_name = MDTextField(hint_text="اسم العميل")
        f_phone = MDTextField(hint_text="رقم الهاتف")
        f_debt = MDTextField(hint_text="دين ابتدائي", input_filter="float", text="0")
        f_per = MDTextField(hint_text="WEEKLY / MONTHLY / NONE", text="NONE")
        for w in (f_name, f_phone, f_debt, f_per):
            box.add_widget(w)

        def save(*_):
            if not f_name.text.strip():
                return
            self.db.add_customer(f_name.text, f_phone.text, float(f_debt.text or 0), f_per.text or "NONE")
            dlg.dismiss()
            self.refresh_customers()

        dlg = self._make_dialog("إضافة عميل", box, [
            MDFlatButton(text="إلغاء", on_release=lambda *_: dlg.dismiss()),
            MDRaisedButton(text="حفظ", on_release=save),
        ])
        dlg.open()

    # ---------- الفواتير والأسعار ----------

    def run_ocr_update(self) -> None:
        raw_txt = self.ocr_txt_input.text.strip() or None
        img_p = self.ocr_img_input.text.strip() or None
        if not raw_txt and not img_p:
            self.show_dialog("تنبيه", "أدخل مسار صورة أو نص فاتورة.")
            return
        try:
            scan = self.ocr.scan_invoice_for_review(image_path=img_p, raw_text_override=raw_txt)
            applied = self.ocr.confirm_and_apply_invoice(scan.get("items", []))
            self.refresh_products()
            self.refresh_price_comparison()
            self.show_dialog("تم التحديث", f"تم ترحيل {len(applied)} بند وتحديث الأسعار.")
        except Exception as exc:
            self.show_dialog("خطأ", str(exc))

    def refresh_price_comparison(self) -> None:
        self.ocr_list.clear_widgets()
        for r in self.ocr.get_all_products_monthly_comparison():
            prev = r["previous_month_cost"] if r["previous_month_cost"] is not None else "-"
            card = MDCard(orientation="vertical", padding=dp(8), size_hint_y=None, height=dp(66), elevation=1)
            card.add_widget(MDLabel(text=f"{r['product_name']} | {r['trend_direction']}", halign="right", bold=True))
            card.add_widget(MDLabel(text=f"الحالي: {r['current_month_cost']} | السابق: {prev} | الفرق: {r['price_difference_amount']} ({r['price_difference_percent']}%)", halign="right"))
            self.ocr_list.add_widget(card)

    # ---------- العروض والنسخ الاحتياطي ----------

    def refresh_offers(self) -> None:
        self.offers_list.clear_widgets()
        for shop in self.network.get_customer_offers_grouped_by_shop(active_only=True):
            card = MDCard(orientation="vertical", padding=dp(8), size_hint_y=None, height=dp(112), elevation=1)
            card.add_widget(MDLabel(text=f"{shop['shop_name']} - {shop['shop_location']}", halign="right", bold=True))
            card.add_widget(MDLabel(text=" | ".join(o["offer_details"] for o in shop["offers"]), halign="right"))
            card.add_widget(MDRaisedButton(
                text=f"اتصال مباشر: {shop['owner_phone'] or 'لا يوجد رقم'}",
                size_hint_y=None,
                height=dp(34),
                on_release=lambda *_, ph=shop["owner_phone"]: self._safe_call(ph),
            ))
            self.offers_list.add_widget(card)

    def _safe_call(self, phone: str) -> None:
        if not (phone or "").strip():
            self.show_dialog("تنبيه", "لا يوجد رقم هاتف لهذا المحل.")
            return
        try:
            self.network.trigger_direct_phone_call(phone)
        except Exception as exc:
            self.show_dialog("تنبيه", str(exc))

    def open_add_offer(self) -> None:
        box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None, height=dp(370))
        f_shop = MDTextField(hint_text="اسم المحل")
        f_loc = MDTextField(hint_text="الموقع")
        f_ph = MDTextField(hint_text="رقم الهاتف")
        f_ti = MDTextField(hint_text="عنوان العرض")
        f_de = MDTextField(hint_text="تفاصيل العرض")
        f_pr = MDTextField(hint_text="السعر أو الخصم")
        for w in (f_shop, f_loc, f_ph, f_ti, f_de, f_pr):
            box.add_widget(w)

        def save(*_):
            if not f_ti.text.strip():
                return
            self.network.upsert_offer(
                title=f_ti.text,
                description=f_de.text,
                price_or_discount=f_pr.text,
                shop_name_override=f_shop.text or "محلي",
                shop_location_override=f_loc.text or "المدينة",
                owner_phone_override=f_ph.text or "",
            )
            dlg.dismiss()
            self.refresh_offers()

        dlg = self._make_dialog("إضافة عرض", box, [
            MDFlatButton(text="إلغاء", on_release=lambda *_: dlg.dismiss()),
            MDRaisedButton(text="حفظ", on_release=save),
        ])
        dlg.open()

    def backup_db(self) -> None:
        try:
            name = f"shop_manager_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
            path = os.path.join(APP_DIR, name)
            self.db.export_backup(path)
            self.show_dialog("نسخ احتياطي", f"تم حفظ النسخة في:\n{path}")
        except Exception as exc:
            self.show_dialog("خطأ", str(exc))

    def restore_db(self) -> None:
        try:
            files = sorted(f for f in os.listdir(APP_DIR) if f.startswith("shop_manager_backup_") and f.endswith(".db"))
            if not files:
                self.show_dialog("تنبيه", "لا يوجد ملف نسخة احتياطية.")
                return
            latest = os.path.join(APP_DIR, files[-1])
            self.db.restore_backup(latest)
            self.refresh_products()
            self.refresh_customers()
            self.refresh_price_comparison()
            self.refresh_offers()
            self.show_dialog("استعادة", f"تمت الاستعادة من:\n{latest}")
        except Exception as exc:
            self.show_dialog("خطأ", str(exc))


if __name__ == "__main__":
    try:
        ShopManagerApp().run()
    except Exception:
        # تسجيل أي عطل في ملف ليسهل تتبّعه بدلاً من توقف التطبيق بصمت
        import traceback
        try:
            with open(os.path.join(APP_DIR, "crash_log.txt"), "a", encoding="utf-8") as f:
                f.write("=" * 60 + "\n")
                f.write(traceback.format_exc())
        except Exception:
            pass
        raise
