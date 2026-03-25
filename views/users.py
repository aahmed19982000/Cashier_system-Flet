import flet as ft
from database.connection import SessionLocal
from database.models import User

# ========== تعريف الصلاحيات لكل دور ==========
ROLES = {
    "admin": {
        "label": "مدير النظام",
        "color": ft.Colors.RED_600,
        "permissions": ["dashboard", "inventory", "suppliers", "customers", "pos", "rentals", "reports", "users" , "rental_items", "expenses"],
    },
    "manager": {
        "label": "مدير",
        "color": ft.Colors.ORANGE_600,
        "permissions": ["dashboard", "inventory", "suppliers", "customers", "pos", "rentals", "reports", "expenses"],
    },
    "staff": {
        "label": "موظف",
        "color": ft.Colors.BLUE_600,
        "permissions": ["dashboard", "inventory", "pos", "expenses"],
    },
    "viewer": {
        "label": "مشاهد فقط",
        "color": ft.Colors.GREY_600,
        "permissions": ["dashboard", "reports"],
    },
}

PERMISSIONS_LABELS = {
    "dashboard":  ("لوحة التحكم",  ft.Icons.DASHBOARD),
    "inventory":  ("المخزون",       ft.Icons.INVENTORY_2),
    "suppliers":  ("الموردين",      ft.Icons.LOCAL_SHIPPING),
    "customers":  ("العملاء",       ft.Icons.PEOPLE),
    "pos":        ("نقطة البيع",    ft.Icons.POINT_OF_SALE),
    "rentals":    ("الإيجار",       ft.Icons.CHAIR),
    "expenses":   ("المصروفات",     ft.Icons.RECEIPT_LONG),
    "reports":    ("التقارير",      ft.Icons.BAR_CHART),
    "users":      ("إدارة المستخدمين", ft.Icons.MANAGE_ACCOUNTS),
}

def has_permission(user_role: str, page_key: str) -> bool:
    return page_key in ROLES.get(user_role, {}).get("permissions", [])

def UsersView(page: ft.Page, current_user: dict):
    # فقط Admin يستطيع الدخول
    if current_user.get("role") != "admin":
        return ft.Column([
            ft.Icon(ft.Icons.LOCK, size=80, color=ft.Colors.RED_400),
            ft.Text("غير مصرح لك بالدخول", size=22, weight="bold", color=ft.Colors.RED_400),
            ft.Text("هذه الصفحة للمدير فقط", color=ft.Colors.GREY_500),
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER,
           alignment=ft.MainAxisAlignment.CENTER, expand=True)

    selected_user_id = {"value": None}
    dlg = ft.AlertDialog(modal=True)

    def load_users():
        db = SessionLocal()
        try:
            return db.query(User).all()
        finally:
            db.close()

    def role_badge(role):
        info = ROLES.get(role, ROLES["staff"])
        return ft.Container(
            content=ft.Text(info["label"], color="white", size=11, weight="bold"),
            bgcolor=info["color"],
            border_radius=20,
            padding=ft.padding.symmetric(horizontal=10, vertical=4),
        )

    def permission_chips(role):
        perms = ROLES.get(role, {}).get("permissions", [])
        chips = []
        for p in perms:
            label, icon = PERMISSIONS_LABELS.get(p, (p, ft.Icons.CIRCLE))
            chips.append(
                ft.Container(
                    content=ft.Row([
                        ft.Icon(icon, size=12, color=ft.Colors.BLUE_700),
                        ft.Text(label, size=11, color=ft.Colors.BLUE_700),
                    ], spacing=4, tight=True),
                    bgcolor=ft.Colors.BLUE_50,
                    border_radius=20,
                    padding=ft.padding.symmetric(horizontal=8, vertical=3),
                )
            )
        return ft.Row(chips, wrap=True, spacing=6)

    def build_user_row(user, table_container):
        info = ROLES.get(user.role, ROLES["staff"])
        return ft.Container(
            content=ft.Row([
                ft.Container(
                    content=ft.Text(user.full_name[0] if user.full_name else "U",
                                    color="white", weight="bold", size=16),
                    bgcolor=info["color"], border_radius=50,
                    width=40, height=40,
                    alignment=ft.Alignment(0, 0),
                ),
                ft.Column([
                    ft.Text(user.full_name or "—", weight="bold", size=14),
                    ft.Text(f"@{user.username}", color=ft.Colors.GREY_500, size=12),
                ], spacing=2, expand=True),
                role_badge(user.role),
                ft.Row([
                    ft.IconButton(ft.Icons.EDIT, icon_color=ft.Colors.BLUE_600,
                                  tooltip="تعديل", on_click=lambda e, u=user: open_edit_dialog(u, table_container)),
                    ft.IconButton(ft.Icons.DELETE, icon_color=ft.Colors.RED_400,
                                  tooltip="حذف",
                                  on_click=lambda e, u=user: confirm_delete(u, table_container),
                                  disabled=(user.username == "admin")),
                ], spacing=0),
            ], alignment=ft.MainAxisAlignment.START, vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=12),
            padding=ft.padding.symmetric(horizontal=16, vertical=10),
            border=ft.border.all(1, ft.Colors.GREY_200),
            border_radius=10,
            bgcolor="white",
        )

    def refresh_table(table_container):
        users = load_users()
        table_container.controls.clear()
        for u in users:
            table_container.controls.append(build_user_row(u, table_container))
        page.update()

    # ========== نافذة إضافة/تعديل ==========
    def open_add_dialog(table_container):
        open_user_dialog(None, table_container)

    def open_edit_dialog(user, table_container):
        open_user_dialog(user, table_container)

    def open_user_dialog(user, table_container):
        is_edit = user is not None
        txt_name = ft.TextField(label="الاسم الكامل", value=user.full_name if is_edit else "",
                                border_radius=8, prefix_icon=ft.Icons.PERSON)
        txt_user = ft.TextField(label="اسم المستخدم", value=user.username if is_edit else "",
                                border_radius=8, prefix_icon=ft.Icons.ALTERNATE_EMAIL,
                                read_only=is_edit)
        txt_pass = ft.TextField(label="كلمة المرور" + (" (اتركها فارغة للإبقاء)" if is_edit else ""),
                                password=True, can_reveal_password=True,
                                border_radius=8, prefix_icon=ft.Icons.LOCK)
        role_dd = ft.Dropdown(
            label="الدور",
            border_radius=8,
            value=user.role if is_edit else "staff",
            options=[ft.dropdown.Option(k, v["label"]) for k, v in ROLES.items()],
        )
        perm_preview = ft.Container()

        def update_preview(e=None):
            role = role_dd.value or "staff"
            perm_preview.content = ft.Column([
                ft.Text("الصلاحيات المرتبطة بهذا الدور:", size=12, color=ft.Colors.GREY_600),
                permission_chips(role),
            ], spacing=6)
            page.update()

        role_dd.on_change = update_preview
        update_preview()

        lbl_err = ft.Text("", color="red", size=12)

        def save(e):
            if not txt_name.value.strip() or not txt_user.value.strip():
                lbl_err.value = "الاسم واسم المستخدم مطلوبان"
                page.update()
                return
            if not is_edit and not txt_pass.value.strip():
                lbl_err.value = "كلمة المرور مطلوبة"
                page.update()
                return

            db = SessionLocal()
            try:
                if is_edit:
                    u = db.query(User).filter(User.id == user.id).first()
                    u.full_name = txt_name.value.strip()
                    u.role = role_dd.value
                    if txt_pass.value.strip():
                        u.password = txt_pass.value.strip()
                else:
                    exists = db.query(User).filter(User.username == txt_user.value.strip()).first()
                    if exists:
                        lbl_err.value = "اسم المستخدم مستخدم بالفعل"
                        page.update()
                        db.close()
                        return
                    new_u = User(
                        full_name=txt_name.value.strip(),
                        username=txt_user.value.strip(),
                        password=txt_pass.value.strip(),
                        role=role_dd.value,
                    )
                    db.add(new_u)
                db.commit()
            finally:
                db.close()

            dlg.open = False
            refresh_table(table_container)

        def cancel(e):
            dlg.open = False
            page.update()

        dlg.title = ft.Text("تعديل مستخدم" if is_edit else "إضافة مستخدم جديد", weight="bold")
        dlg.content = ft.Container(
            content=ft.Column([
                txt_name, txt_user, txt_pass, role_dd,
                ft.Divider(height=8, color="transparent"),
                perm_preview,
                lbl_err,
            ], spacing=10, scroll=ft.ScrollMode.AUTO),
            width=420, padding=10,
        )
        dlg.actions = [
            ft.FilledButton("حفظ", icon=ft.Icons.SAVE, on_click=save),
            ft.TextButton("إلغاء", on_click=cancel),
        ]
        dlg.open = True
        page.overlay.append(dlg)
        page.update()

    # ========== حذف ==========
    def confirm_delete(user, table_container):
        def do_delete(e):
            db = SessionLocal()
            try:
                u = db.query(User).filter(User.id == user.id).first()
                if u:
                    db.delete(u)
                    db.commit()
            finally:
                db.close()
            confirm_dlg.open = False
            refresh_table(table_container)

        def cancel(e):
            confirm_dlg.open = False
            page.update()

        confirm_dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text("تأكيد الحذف", color=ft.Colors.RED_600, weight="bold"),
            content=ft.Text(f"هل تريد حذف المستخدم '{user.full_name}'؟\nهذا الإجراء لا يمكن التراجع عنه."),
            actions=[
                ft.FilledButton("حذف", icon=ft.Icons.DELETE,
                                style=ft.ButtonStyle(bgcolor=ft.Colors.RED_500),
                                on_click=do_delete),
                ft.TextButton("إلغاء", on_click=cancel),
            ],
        )
        confirm_dlg.open = True
        page.overlay.append(confirm_dlg)
        page.update()

    # ========== بناء الصفحة ==========
    table_container = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)
    refresh_table(table_container)

    # بطاقات الأدوار
    role_cards = []
    for role_key, role_info in ROLES.items():
        role_cards.append(
            ft.Container(
                content=ft.Column([
                    ft.Row([
                        ft.Icon(ft.Icons.SHIELD, color="white", size=20),
                        ft.Text(role_info["label"], color="white", weight="bold", size=14),
                    ], spacing=8),
                    ft.Text(f"{len(role_info['permissions'])} صلاحية", color="white", size=12),
                    ft.Divider(color=ft.Colors.with_opacity(0.3, "white"), height=8),
                    permission_chips(role_key),
                ], spacing=6),
                bgcolor=role_info["color"],
                border_radius=12,
                padding=14,
                expand=True,
            )
        )

    return ft.Column([
        # Header
        ft.Row([
            ft.Column([
                ft.Text("إدارة المستخدمين والصلاحيات", size=24, weight="bold"),
                ft.Text("RBAC — Role Based Access Control", size=12, color=ft.Colors.GREY_500),
            ], expand=True),
            ft.FilledButton("مستخدم جديد", icon=ft.Icons.PERSON_ADD,
                            on_click=lambda e: open_add_dialog(table_container)),
        ]),
        ft.Divider(height=16, color="transparent"),

        # Role Cards
        ft.Text("الأدوار والصلاحيات", size=15, weight="bold", color=ft.Colors.GREY_700),
        ft.Row(role_cards, spacing=12),
        ft.Divider(height=16, color="transparent"),

        # Users Table
        ft.Text("المستخدمون", size=15, weight="bold", color=ft.Colors.GREY_700),
        ft.Container(content=table_container, expand=True),
    ], spacing=6, expand=True, scroll=ft.ScrollMode.AUTO)