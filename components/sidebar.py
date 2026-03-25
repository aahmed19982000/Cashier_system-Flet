import flet as ft
from views.users import ROLES, has_permission

NAV_ITEMS = [
    ("لوحة التحكم",   ft.Icons.DASHBOARD,       "dashboard"),
    ("المخزون",        ft.Icons.INVENTORY_2,     "inventory"),
    ("الموردين",       ft.Icons.LOCAL_SHIPPING,  "suppliers"),
    ("العملاء",        ft.Icons.PEOPLE,          "customers"),
    ("نقطة البيع",     ft.Icons.POINT_OF_SALE,   "pos"),
    ("الإيجار",        ft.Icons.CHAIR,           "rentals"),
    ("المصروفات",      ft.Icons.RECEIPT_LONG,    "expenses"),
    ("التقارير",       ft.Icons.BAR_CHART,       "reports"),
    ("المستخدمين",     ft.Icons.MANAGE_ACCOUNTS, "users"),
    ("بدل الإيجار",     ft.Icons.CHAIR,            "rental_items"),
]

def build_sidebar(page: ft.Page, current_user: dict, active_page: str, on_navigate, on_logout):
    role_info = ROLES.get(current_user.get("role", "staff"), ROLES["staff"])

    def nav_click(route):
        def handler(e):
            on_navigate(route)
        return handler

    buttons = []
    for label, icon, route in NAV_ITEMS:
        if not has_permission(current_user.get("role", ""), route):
            continue
        is_active = active_page == route
        buttons.append(
            ft.Container(
                content=ft.Row([
                    ft.Icon(icon,
                            color="white" if is_active else ft.Colors.BLUE_100,
                            size=20),
                    ft.Text(label,
                            color="white" if is_active else ft.Colors.BLUE_100,
                            size=14),
                ], spacing=10),
                padding=ft.padding.symmetric(horizontal=16, vertical=12),
                border_radius=10,
                bgcolor=ft.Colors.BLUE_700 if is_active else None,
                on_click=nav_click(route),
                ink=True,
            )
        )

    return ft.Container(
        content=ft.Column([
            # --- Header / User Info ---
            ft.Container(
                content=ft.Column([
                    ft.Icon(ft.Icons.STORE, color="white", size=40),
                    ft.Text("CRM", color="white", size=20, weight="bold"),
                    ft.Text(current_user.get("full_name") or "",
                            color=ft.Colors.BLUE_200, size=12),
                    ft.Container(
                        content=ft.Text(role_info["label"],
                                        color="white", size=10, weight="bold"),
                        bgcolor=role_info["color"],
                        border_radius=20,
                        padding=ft.padding.symmetric(horizontal=8, vertical=2),
                    ),
                ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4),
                padding=ft.padding.symmetric(vertical=20),
            ),

            ft.Divider(color=ft.Colors.BLUE_700),

            # --- Nav Buttons ---
            ft.Column(
                buttons,
                spacing=4,
                expand=True,
                scroll=ft.ScrollMode.AUTO,
            ),

            ft.Divider(color=ft.Colors.BLUE_700),

            # --- Logout ---
            ft.Container(
                content=ft.Row([
                    ft.Icon(ft.Icons.LOGOUT, color=ft.Colors.RED_200, size=18),
                    ft.Text("تسجيل الخروج", color=ft.Colors.RED_200, size=13),
                ], spacing=8),
                padding=ft.padding.symmetric(horizontal=16, vertical=12),
                border_radius=10,
                on_click=lambda e: on_logout(),
                ink=True,
            ),
        ], expand=True),
        width=200,
        bgcolor=ft.Colors.BLUE_GREY_900,
        padding=ft.padding.symmetric(horizontal=8, vertical=8),
    )