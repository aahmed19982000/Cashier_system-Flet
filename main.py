import flet as ft
from database.connection import SessionLocal, engine, Base
from database.models import User
from components.sidebar import build_sidebar
from views.users import has_permission
import constants as C

def create_admin_if_not_exists():
    db = SessionLocal()
    admin = db.query(User).filter(User.username == "admin").first()
    if not admin:
        db.add(User(username="admin", password="123", role="admin", full_name="مدير النظام"))
        db.commit()
    db.close()

def main(page: ft.Page):
    page.title              = C.APP_NAME
    page.window.width       = C.WINDOW_WIDTH
    page.window.height      = C.WINDOW_HEIGHT
    page.window.min_width   = C.WINDOW_MIN_WIDTH
    page.window.min_height  = C.WINDOW_MIN_HEIGHT
    page.rtl                = True
    page.padding            = 0
    page.fonts              = C.FONTS
    page.theme              = C.get_theme()
    page.dark_theme         = C.get_dark_theme()
    page.theme_mode         = ft.ThemeMode.DARK   # ← Dark Mode

    page.bgcolor            = C.BG_MAIN           # ← خلفية داكنة

    # انشاء جميع الجداول إذا لم تكن موجودة (يشمل expenses بعد الإضافة)
    Base.metadata.create_all(bind=engine)

    create_admin_if_not_exists()

    current_user = {"id": None, "full_name": None, "role": None}

    def get_page_content(route):
        from views.dashboard import DashboardView
        from views.inventory import InventoryView
        from views.suppliers import SuppliersView
        from views.customers import CustomersView
        from views.pos       import PosView
        from views.rentals   import RentalsView
        from views.reports   import ReportsView
        from views.users        import UsersView
        from views.rental_items import RentalItemsView
        from views.expenses     import ExpensesView

        pages = {
            "dashboard": DashboardView,
            "inventory": InventoryView,
            "suppliers": SuppliersView,
            "customers": CustomersView,
            "pos":       PosView,
            "rentals":   RentalsView,
            "reports":   ReportsView,
            "users":        UsersView,
            "rental_items": RentalItemsView,
            "expenses":     ExpensesView,
        }
        return pages.get(route, DashboardView)(page, current_user)

    def show_page(route):
        if not has_permission(current_user.get("role", ""), route):
            route = "dashboard"
        page.controls.clear()
        page.add(
            ft.Row([
                build_sidebar(page, current_user, route, show_page, logout),
                ft.VerticalDivider(width=1, color=C.DIVIDER_COLOR),
                ft.Container(
                    content=get_page_content(route),
                    expand=True,
                    padding=C.PADDING_LG,
                    bgcolor=C.BG_MAIN,
                ),
            ], expand=True, spacing=0)
        )
        page.update()

    def show_login():
        txt_user = ft.TextField(
            label="اسم المستخدم",
            prefix_icon=ft.Icons.PERSON,
            border_radius=C.RADIUS_MD,
            text_style=ft.TextStyle(font_family=C.FONT_REGULAR, color=C.TEXT_PRIMARY),
            label_style=ft.TextStyle(font_family=C.FONT_REGULAR, color=C.TEXT_SECONDARY),
            bgcolor=C.BG_INPUT,
            border_color=C.BORDER_COLOR,
            focused_border_color=C.PRIMARY,
            cursor_color=C.PRIMARY,
        )
        txt_pass = ft.TextField(
            label="كلمة المرور",
            password=True,
            can_reveal_password=True,
            prefix_icon=ft.Icons.LOCK,
            border_radius=C.RADIUS_MD,
            text_style=ft.TextStyle(font_family=C.FONT_REGULAR, color=C.TEXT_PRIMARY),
            label_style=ft.TextStyle(font_family=C.FONT_REGULAR, color=C.TEXT_SECONDARY),
            bgcolor=C.BG_INPUT,
            border_color=C.BORDER_COLOR,
            focused_border_color=C.PRIMARY,
            cursor_color=C.PRIMARY,
        )
        lbl_error = ft.Text("", color=C.COLOR_ERROR, weight="bold", font_family=C.FONT_REGULAR)

        def btn_login_click(e):
            db = SessionLocal()
            try:
                user = db.query(User).filter(
                    User.username == txt_user.value,
                    User.password == txt_pass.value
                ).first()
                if user:
                    current_user.update({"id": user.id, "full_name": user.full_name, "role": user.role})
                    show_page("dashboard")
                else:
                    lbl_error.value = "❌ خطأ في البيانات، حاول مرة أخرى!"
                    page.update()
            except Exception as ex:
                lbl_error.value = f"خطأ: {str(ex)}"
                page.update()
            finally:
                db.close()

        page.controls.clear()
        page.add(
            ft.Container(
                bgcolor=C.BG_MAIN,
                expand=True,
                alignment=ft.Alignment(0, 0),
                content=ft.Container(
                    width=400,
                    bgcolor=C.BG_CARD,
                    border_radius=C.RADIUS_LG,
                    padding=C.PADDING_XL,
                    content=ft.Column([
                        ft.Icon(ft.Icons.ACCOUNT_CIRCLE, size=80, color=C.PRIMARY),
                        ft.Text(C.APP_NAME,   size=C.TEXT_LG,  weight="bold",
                                font_family=C.FONT_BOLD,    color=C.TEXT_PRIMARY,
                                text_align=ft.TextAlign.CENTER),
                        ft.Text(C.APP_AUTHOR, size=C.TEXT_SM,
                                font_family=C.FONT_REGULAR, color=C.TEXT_SECONDARY,
                                text_align=ft.TextAlign.CENTER),
                        ft.Text(C.APP_PHONE,  size=C.TEXT_XS,
                                font_family=C.FONT_REGULAR, color=C.TEXT_HINT,
                                text_align=ft.TextAlign.CENTER),
                        ft.Divider(height=20, color=C.DIVIDER_COLOR),
                        txt_user,
                        txt_pass,
                        ft.Divider(height=10, color="transparent"),
                        ft.Container(
                            content=ft.FilledButton(
                                "دخول النظام",
                                icon=ft.Icons.LOGIN,
                                on_click=btn_login_click,
                                style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN),
                            ),
                            width=300,
                            alignment=ft.Alignment(0, 0),
                        ),
                        lbl_error,
                        ft.Divider(height=10, color="transparent"),
                        ft.Text(f"الإصدار {C.APP_VERSION}", size=C.TEXT_XS,
                                color=C.TEXT_HINT, font_family=C.FONT_REGULAR,
                                text_align=ft.TextAlign.CENTER),
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                       alignment=ft.MainAxisAlignment.CENTER,
                       spacing=8),
                ),
            )
        )

    def logout():
        current_user.update({"id": None, "full_name": None, "role": None})
        show_login()

    show_login()

if __name__ == "__main__":
    ft.run(main)