import flet as ft
from database.connection import SessionLocal
from database.models import User

def LoginView(page: ft.Page):
    txt_user = ft.TextField(
        label="اسم المستخدم",
        prefix_icon=ft.Icons.PERSON,
        border_radius=10
    )

    txt_pass = ft.TextField(
        label="كلمة المرور",
        password=True,
        can_reveal_password=True,
        prefix_icon=ft.Icons.LOCK,
        border_radius=10
    )

    lbl_error = ft.Text("", color="red", weight="bold")

    async def btn_login_click(e):
        db = SessionLocal()
        try:
            user = db.query(User).filter(
                User.username == txt_user.value,
                User.password == txt_pass.value
            ).first()

            if user:
                page.session.set("user_id", user.id)
                page.session.set("full_name", user.full_name)
                await page.push_route("/dashboard")  # ✅ await
            else:
                lbl_error.value = "❌ خطأ في البيانات، حاول مرة أخرى!"
                await page.update_async()
        except Exception as ex:
            lbl_error.value = f"خطأ في الاتصال: {str(ex)}"
            await page.update_async()
        finally:
            db.close()

    return ft.View(
        "/login",
        [
            ft.AppBar(
                title=ft.Text("نظام إدارة التوريد"),
                bgcolor=ft.Colors.BLUE_GREY_900,
                color="white"
            ),
            ft.Container(
                content=ft.Column(
                    [
                        ft.Icon(ft.Icons.ACCOUNT_CIRCLE, size=100, color=ft.Colors.BLUE_700),
                        ft.Text("تسجيل الدخول", size=30, weight="bold"),
                        ft.Divider(height=20, color="transparent"),
                        txt_user,
                        txt_pass,
                        ft.Divider(height=10, color="transparent"),
                        ft.ElevatedButton(
                            "دخول النظام",
                            on_click=btn_login_click,
                            width=300,
                            style=ft.ButtonStyle(
                                shape=ft.RoundedRectangleBorder(radius=10)
                            )
                        ),
                        lbl_error
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER
                ),
                padding=40,
                alignment=ft.Alignment(0, 0),
                expand=True
            )
        ]
    )