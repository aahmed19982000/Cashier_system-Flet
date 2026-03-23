import flet as ft
from database.connection import SessionLocal
from database.models import InventoryItem, Order, RentalOrder, Customer

def DashboardView(page: ft.Page, current_user: dict):
    db = SessionLocal()
    try:
        total_items     = db.query(InventoryItem).count()
        total_orders    = db.query(Order).count()
        total_rentals   = db.query(RentalOrder).count()
        total_customers = db.query(Customer).count()
    finally:
        db.close()

    def stat_card(title, value, icon, color):
        return ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Icon(icon, color="white", size=28),
                    ft.Text(title, color="white", size=13),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.Text(str(value), color="white", size=36, weight="bold"),
            ], spacing=8),
            bgcolor=color,
            border_radius=14,
            padding=20,
            expand=True,
        )

    return ft.Column([
        ft.Text(f"مرحباً، {current_user['full_name']} 👋", size=24, weight="bold"),
        ft.Text("لوحة التحكم الرئيسية", size=14, color=ft.Colors.GREY_600),
        ft.Divider(height=20, color="transparent"),
        ft.Row([
            stat_card("عناصر المخزون", total_items,      ft.Icons.INVENTORY_2,   ft.Colors.BLUE_600),
            stat_card("الطلبات",        total_orders,    ft.Icons.SHOPPING_CART, ft.Colors.GREEN_600),
            stat_card("عقود الإيجار",   total_rentals,   ft.Icons.CHAIR,         ft.Colors.ORANGE_600),
            stat_card("العملاء",         total_customers, ft.Icons.PEOPLE,        ft.Colors.PURPLE_600),
        ], spacing=16),
    ], spacing=4)