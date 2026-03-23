import flet as ft

# ========================================
#           معلومات التطبيق
# ========================================
APP_NAME        = "نظام إدارة التوريد والإيجار"
APP_AUTHOR      = "تصميم وبرمجة احمد ابراهيم"
APP_PHONE       = "01099437596"
APP_VERSION     = "1.0.0"

# ========================================
#           إعدادات النافذة
# ========================================
WINDOW_WIDTH      = 1100
WINDOW_HEIGHT     = 750
WINDOW_MIN_WIDTH  = 900
WINDOW_MIN_HEIGHT = 600

# ========================================
#           الخطوط
# ========================================
FONT_REGULAR = "Cairo"
FONT_BOLD    = "Cairo Bold"

FONTS = {
    "Cairo":      "https://fonts.gstatic.com/s/cairo/v28/SLXgc1nY6HkvangtZmpQdkhzfH5lkSs2SgRjCAGMQ1z0hGA-W1ToLQ.woff2",
    "Cairo Bold": "https://fonts.gstatic.com/s/cairo/v28/SLXgc1nY6HkvangtZmpQdkhzfH5lkSs2SgRjCAGMQ1z0hOO-W1ToLQ.woff2",
}

# ========================================
#           ألوان الواجهة الداكنة
# ========================================

# خلفيات
BG_MAIN         = "#1a1a2e"   # خلفية الصفحة الرئيسية (كحلي داكن جداً)
BG_SIDEBAR      = "#16213e"   # خلفية الـ Sidebar (كحلي داكن)
BG_CARD         = "#0f3460"   # خلفية البطاقات (كحلي متوسط)
BG_CARD_HOVER   = "#1a4a7a"   # بطاقة عند التمرير
BG_INPUT        = "#1e2a45"   # خلفية حقول الإدخال
BG_HEADER       = "#16213e"   # خلفية الهيدر

# الألوان الأساسية
PRIMARY         = "#e94560"   # أحمر/وردي — اللون الرئيسي
PRIMARY_LIGHT   = "#ff6b6b"   # أحمر فاتح
ACCENT          = "#f5a623"   # برتقالي — لون التمييز (زر إنشاء فاتورة)
ACCENT_LIGHT    = "#ffc107"   # برتقالي فاتح

# النصوص
TEXT_PRIMARY    = "#ffffff"   # أبيض — النصوص الرئيسية
TEXT_SECONDARY  = "#a0aec0"   # رمادي فاتح — النصوص الثانوية
TEXT_HINT       = "#718096"   # رمادي — النصوص الخافتة
TEXT_ACCENT     = "#f5a623"   # برتقالي — النصوص المميزة

# الحدود
BORDER_COLOR    = "#2d3748"   # حدود البطاقات
DIVIDER_COLOR   = "#2d3748"   # فواصل

# الحالات
COLOR_SUCCESS   = "#48bb78"   # أخضر — نجاح
COLOR_WARNING   = "#f5a623"   # برتقالي — تحذير
COLOR_ERROR     = "#e94560"   # أحمر — خطأ
COLOR_INFO      = "#4299e1"   # أزرق — معلومة

# ========================================
#     ألوان بطاقات الإحصائيات
#     (مطابقة للصورة)
# ========================================
CARD_COLORS = {
    "sales":      "#e94560",   # أحمر — مبيعات اليوم
    "avg_order":  "#48bb78",   # أخضر — متوسط الطلب
    "suppliers":  "#e53e3e",   # أحمر داكن — ديون الموردين
    "inventory":  "#dd6b20",   # برتقالي — قيمة المخزون
    "customers":  "#4299e1",   # أزرق — العملاء
    "rentals":    "#9f7aea",   # بنفسجي — الإيجار
    "revenue":    "#38b2ac",   # تيل — الإيرادات
}

# ========================================
#           أحجام النصوص
# ========================================
TEXT_XS   = 10
TEXT_SM   = 12
TEXT_MD   = 14
TEXT_LG   = 18
TEXT_XL   = 24
TEXT_XXL  = 30

# ========================================
#           المسافات والحواف
# ========================================
RADIUS_SM   = 8
RADIUS_MD   = 10
RADIUS_LG   = 14
RADIUS_FULL = 50

PADDING_SM  = 8
PADDING_MD  = 16
PADDING_LG  = 24
PADDING_XL  = 40

# ========================================
#           الثيم (Dark Mode)
# ========================================
def get_theme():
    return ft.Theme(
        font_family=FONT_REGULAR,
        color_scheme_seed=ft.Colors.BLUE,
        visual_density=ft.VisualDensity.COMFORTABLE,
    )

def get_dark_theme():
    return ft.Theme(
        font_family=FONT_REGULAR,
        color_scheme_seed=ft.Colors.BLUE,
    )

# ========================================
#           إعدادات قاعدة البيانات
# ========================================
DB_NAME = "system.db"

# ========================================
#           وسائل الدفع
# ========================================
PAYMENT_METHODS = [
    ft.dropdown.Option("cash",     "نقدي"),
    ft.dropdown.Option("card",     "بطاقة"),
    ft.dropdown.Option("transfer", "تحويل"),
]

# ========================================
#           الحالات
# ========================================
ORDER_STATUSES = {
    1: ("معلق",   COLOR_WARNING),
    2: ("مكتمل",  COLOR_SUCCESS),
    3: ("ملغي",   COLOR_ERROR),
}

RENTAL_STATUSES = {
    1: ("متاح",   COLOR_SUCCESS),
    2: ("مؤجر",   "#4299e1"),
    3: ("متأخر",  COLOR_WARNING),
    4: ("تالف",   COLOR_ERROR),
}

# ========================================
#           العملة
# ========================================
CURRENCY = "ج.م"