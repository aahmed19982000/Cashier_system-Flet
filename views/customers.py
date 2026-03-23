import flet as ft
from database.connection import SessionLocal
from database.models import Customer, Order, RentalOrder
import constants as C
from sqlalchemy import func

def CustomersView(page: ft.Page, current_user: dict):
    dlg = ft.AlertDialog(modal=True)

    # ========== تحميل البيانات ==========
    def load_customers(search=""):
        db = SessionLocal()
        try:
            q = db.query(Customer)
            if search:
                q = q.filter(
                    Customer.name.ilike(f"%{search}%") |
                    Customer.phone.ilike(f"%{search}%")
                )
            customers = q.order_by(Customer.id.desc()).all()
            result = []
            for c in customers:
                sales   = db.query(func.sum(Order.total_price)).filter(
                    Order.customer_id == c.id).scalar() or 0
                rentals = db.query(func.sum(RentalOrder.total_price)).filter(
                    RentalOrder.customer_id == c.id).scalar() or 0
                orders_count  = db.query(Order).filter(Order.customer_id == c.id).count()
                rentals_count = db.query(RentalOrder).filter(
                    RentalOrder.customer_id == c.id).count()
                result.append({
                    "id":            c.id,
                    "name":          c.name,
                    "phone":         c.phone or "—",
                    "total_spent":   float(sales) + float(rentals),
                    "orders_count":  orders_count,
                    "rentals_count": rentals_count,
                })
            return result
        finally:
            db.close()

    def load_stats():
        db = SessionLocal()
        try:
            total     = db.query(Customer).count()
            active    = db.query(Customer).join(
                Order, Order.customer_id == Customer.id
            ).distinct().count()
            top = db.query(
                Customer,
                func.sum(Order.total_price).label("spent")
            ).join(Order, Order.customer_id == Customer.id
            ).group_by(Customer.id).order_by(
                func.sum(Order.total_price).desc()
            ).first()
            top_name = top[0].name if top else "—"
            total_revenue = db.query(func.sum(Order.total_price)).scalar() or 0
            return total, active, top_name, float(total_revenue)
        finally:
            db.close()

    def load_customer_history(customer_id):
        db = SessionLocal()
        try:
            from sqlalchemy.orm import joinedload
            sales = db.query(Order).filter(
                Order.customer_id == customer_id
            ).order_by(Order.created_at.desc()).all()

            rentals = db.query(RentalOrder).filter(
                RentalOrder.customer_id == customer_id
            ).order_by(RentalOrder.rental_date.desc()).all()

            history = []
            for o in sales:
                history.append({
                    "id":      o.id,
                    "type":    "بيع",
                    "date":    o.created_at.strftime("%Y-%m-%d") if o.created_at else "—",
                    "total":   float(o.total_price or 0),
                    "status":  "مكتمل",
                    "color":   C.COLOR_SUCCESS,
                })
            for r in rentals:
                history.append({
                    "id":      r.id,
                    "type":    "إيجار",
                    "date":    str(r.rental_date) if r.rental_date else "—",
                    "total":   float(r.total_price or 0),
                    "status":  "إيجار",
                    "color":   C.COLOR_INFO,
                })
            history.sort(key=lambda x: x["date"], reverse=True)
            return history
        finally:
            db.close()

    # ========== بطاقة إحصائية ==========
    def stat_card(title, value, icon, color, subtitle=""):
        return ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Container(
                        content=ft.Icon(icon, color="white", size=22),
                        bgcolor=color, border_radius=10, padding=8,
                    ),
                    ft.Column([
                        ft.Text(title, size=C.TEXT_SM, color=C.TEXT_SECONDARY),
                        ft.Text(str(value), size=C.TEXT_LG, weight="bold",
                                color=C.TEXT_PRIMARY),
                    ], spacing=0, expand=True),
                ], spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.Text(subtitle, size=C.TEXT_XS, color=C.TEXT_HINT) if subtitle
                else ft.Container(),
            ], spacing=6),
            bgcolor=C.BG_CARD, border_radius=C.RADIUS_LG,
            padding=C.PADDING_MD, border=ft.border.all(1, C.BORDER_COLOR),
            expand=True,
        )

    # ========== صف عميل ==========
    def build_customer_row(c, on_refresh):
        initials = c["name"][0].upper() if c["name"] else "?"
        colors_list = [C.PRIMARY, C.COLOR_SUCCESS, C.COLOR_INFO,
                       C.COLOR_WARNING, "#9f7aea"]
        avatar_color = colors_list[c["id"] % len(colors_list)]

        return ft.Container(
            content=ft.Row([
                # الأفاتار
                ft.Container(
                    content=ft.Text(initials, color="white",
                                    weight="bold", size=16),
                    bgcolor=avatar_color, border_radius=50,
                    width=44, height=44, alignment=ft.Alignment(0, 0),
                ),
                # الاسم والهاتف
                ft.Column([
                    ft.Text(c["name"], weight="bold",
                            size=C.TEXT_MD, color=C.TEXT_PRIMARY),
                    ft.Row([
                        ft.Icon(ft.Icons.PHONE, size=12, color=C.TEXT_HINT),
                        ft.Text(c["phone"], size=C.TEXT_XS, color=C.TEXT_HINT),
                    ], spacing=4),
                ], expand=3, spacing=2),

                # الإحصائيات
                ft.Column([
                    ft.Text(f"{c['orders_count']} طلب",
                            size=C.TEXT_SM, color=C.TEXT_PRIMARY),
                    ft.Text("مبيعات", size=C.TEXT_XS, color=C.TEXT_HINT),
                ], expand=1, horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2),

                ft.Column([
                    ft.Text(f"{c['rentals_count']} عقد",
                            size=C.TEXT_SM, color=C.TEXT_PRIMARY),
                    ft.Text("إيجار", size=C.TEXT_XS, color=C.TEXT_HINT),
                ], expand=1, horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2),

                ft.Column([
                    ft.Text(f"{c['total_spent']:,.2f} {C.CURRENCY}",
                            size=C.TEXT_SM, weight="bold", color=C.ACCENT),
                    ft.Text("إجمالي الإنفاق", size=C.TEXT_XS, color=C.TEXT_HINT),
                ], expand=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2),

                # شارة العميل المميز
                ft.Container(
                    content=ft.Text("⭐ مميز", color="white", size=10, weight="bold"),
                    bgcolor=C.COLOR_WARNING, border_radius=20,
                    padding=ft.padding.symmetric(horizontal=8, vertical=3),
                    visible=c["total_spent"] > 500,
                ),

                # أزرار
                ft.Row([
                    ft.IconButton(ft.Icons.HISTORY, icon_color=C.COLOR_INFO,
                                  tooltip="سجل المعاملات",
                                  on_click=lambda e, cid=c["id"], cn=c["name"]:
                                      show_history_dialog(cid, cn)),
                    ft.IconButton(ft.Icons.EDIT_OUTLINED, icon_color=C.COLOR_WARNING,
                                  tooltip="تعديل",
                                  on_click=lambda e, cdata=c:
                                      open_customer_dialog(cdata, on_refresh)),
                    ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_color=C.COLOR_ERROR,
                                  tooltip="حذف",
                                  on_click=lambda e, cdata=c:
                                      confirm_delete(cdata, on_refresh)),
                ], spacing=0),
            ], vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=8),
            padding=ft.padding.symmetric(horizontal=16, vertical=12),
            border=ft.border.all(1, C.BORDER_COLOR),
            border_radius=C.RADIUS_MD, bgcolor=C.BG_CARD,
        )

    # ========== نافذة إضافة / تعديل ==========
    def open_customer_dialog(customer_data, on_refresh):
        is_edit  = customer_data is not None
        txt_name = ft.TextField(
            label="اسم العميل",
            value=customer_data["name"] if is_edit else "",
            prefix_icon=ft.Icons.PERSON, border_radius=C.RADIUS_SM,
            bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
        )
        txt_phone = ft.TextField(
            label="رقم الهاتف",
            value=customer_data["phone"] if is_edit and customer_data["phone"] != "—" else "",
            prefix_icon=ft.Icons.PHONE, border_radius=C.RADIUS_SM,
            bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
            keyboard_type=ft.KeyboardType.PHONE,
        )
        lbl_err = ft.Text("", color=C.COLOR_ERROR, size=C.TEXT_SM)

        def save(e):
            if not txt_name.value.strip():
                lbl_err.value = "⚠ اسم العميل مطلوب"
                page.update()
                return
            db = SessionLocal()
            try:
                if is_edit:
                    c = db.query(Customer).filter(
                        Customer.id == customer_data["id"]).first()
                    c.name  = txt_name.value.strip()
                    c.phone = txt_phone.value.strip() or None
                else:
                    db.add(Customer(
                        name  = txt_name.value.strip(),
                        phone = txt_phone.value.strip() or None,
                    ))
                db.commit()
            except Exception as ex:
                lbl_err.value = f"خطأ: {str(ex)}"
                page.update(); db.rollback(); return
            finally:
                db.close()
            dlg.open = False
            on_refresh()

        def cancel(e):
            dlg.open = False
            page.update()

        dlg.bgcolor = C.BG_CARD
        dlg.title   = ft.Text(
            "تعديل عميل" if is_edit else "➕ إضافة عميل جديد",
            weight="bold", color=C.TEXT_PRIMARY,
        )
        dlg.content = ft.Container(
            width=380, padding=10,
            content=ft.Column([txt_name, txt_phone, lbl_err], spacing=10),
        )
        dlg.actions = [
            ft.FilledButton("حفظ", icon=ft.Icons.SAVE, on_click=save,
                            style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN)),
            ft.TextButton("إلغاء", on_click=cancel,
                          style=ft.ButtonStyle(color=C.TEXT_SECONDARY)),
        ]
        dlg.open = True
        if dlg not in page.overlay:
            page.overlay.append(dlg)
        page.update()

    # ========== سجل المعاملات ==========
    def show_history_dialog(customer_id, customer_name):
        history = load_customer_history(customer_id)
        total_spent = sum(h["total"] for h in history)

        def history_row(h):
            return ft.Container(
                content=ft.Row([
                    ft.Container(
                        content=ft.Text(h["type"], color="white",
                                        size=10, weight="bold"),
                        bgcolor=h["color"], border_radius=20,
                        padding=ft.padding.symmetric(horizontal=10, vertical=4),
                        width=60,
                    ),
                    ft.Column([
                        ft.Text(f"#{h['id']}", size=C.TEXT_SM,
                                color=C.TEXT_PRIMARY, weight="bold"),
                        ft.Text(h["date"], size=C.TEXT_XS, color=C.TEXT_HINT),
                    ], expand=True, spacing=2),
                    ft.Text(f"{h['total']:,.2f} {C.CURRENCY}",
                            size=C.TEXT_SM, weight="bold", color=C.ACCENT),
                ], vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=10),
                padding=ft.padding.symmetric(horizontal=12, vertical=10),
                border=ft.border.all(1, C.BORDER_COLOR),
                border_radius=C.RADIUS_SM, bgcolor=C.BG_MAIN,
            )

        def close(e):
            hist_dlg.open = False
            page.update()

        hist_dlg = ft.AlertDialog(
            modal=True, bgcolor=C.BG_CARD,
            title=ft.Row([
                ft.Icon(ft.Icons.HISTORY, color=C.COLOR_INFO),
                ft.Text(f"سجل معاملات — {customer_name}",
                        weight="bold", color=C.TEXT_PRIMARY),
                ft.Container(expand=True),
                ft.Container(
                    content=ft.Text(
                        f"إجمالي: {total_spent:,.2f} {C.CURRENCY}",
                        color="white", size=C.TEXT_SM, weight="bold",
                    ),
                    bgcolor=C.ACCENT, border_radius=C.RADIUS_SM,
                    padding=ft.padding.symmetric(horizontal=10, vertical=4),
                ),
            ]),
            content=ft.Container(
                width=520, height=420, padding=10,
                content=ft.Column(
                    [history_row(h) for h in history] if history else [
                        ft.Container(
                            content=ft.Column([
                                ft.Icon(ft.Icons.INBOX, size=50, color=C.TEXT_HINT),
                                ft.Text("لا توجد معاملات لهذا العميل",
                                        color=C.TEXT_HINT, size=C.TEXT_MD),
                            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                            alignment=ft.Alignment(0, 0), padding=40,
                        )
                    ],
                    spacing=6, scroll=ft.ScrollMode.AUTO,
                ),
            ),
            actions=[
                ft.TextButton("إغلاق", on_click=close,
                              style=ft.ButtonStyle(color=C.TEXT_SECONDARY)),
            ],
        )
        hist_dlg.open = True
        page.overlay.append(hist_dlg)
        page.update()

    # ========== حذف ==========
    def confirm_delete(customer_data, on_refresh):
        def do_delete(e):
            db = SessionLocal()
            try:
                c = db.query(Customer).filter(
                    Customer.id == customer_data["id"]).first()
                if c:
                    db.delete(c)
                    db.commit()
            finally:
                db.close()
            del_dlg.open = False
            on_refresh()

        def cancel(e):
            del_dlg.open = False
            page.update()

        del_dlg = ft.AlertDialog(
            modal=True, bgcolor=C.BG_CARD,
            title=ft.Text("تأكيد الحذف", color=C.COLOR_ERROR, weight="bold"),
            content=ft.Text(
                f"هل تريد حذف العميل '{customer_data['name']}'؟\n"
                "سيتم حذف جميع بياناته.",
                color=C.TEXT_SECONDARY,
            ),
            actions=[
                ft.FilledButton("حذف", icon=ft.Icons.DELETE,
                                style=ft.ButtonStyle(bgcolor=C.COLOR_ERROR),
                                on_click=do_delete),
                ft.TextButton("إلغاء", on_click=cancel,
                              style=ft.ButtonStyle(color=C.TEXT_SECONDARY)),
            ],
        )
        del_dlg.open = True
        page.overlay.append(del_dlg)
        page.update()

    # ========== بناء الصفحة ==========
    search_field = ft.TextField(
        hint_text="🔍 بحث بالاسم أو الهاتف...",
        border_radius=C.RADIUS_MD, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
        hint_style=ft.TextStyle(color=C.TEXT_HINT),
        border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
        prefix_icon=ft.Icons.SEARCH, expand=True,
    )

    customers_list = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)
    stats_row      = ft.Row(spacing=12)

    def refresh(e=None):
        total, active, top_name, revenue = load_stats()
        stats_row.controls = [
            stat_card("إجمالي العملاء",   total,
                      ft.Icons.PEOPLE,              C.COLOR_INFO),
            stat_card("العملاء النشطين",  active,
                      ft.Icons.PERSON_PIN,           C.COLOR_SUCCESS, "لديهم طلبات"),
            stat_card("العميل الأكثر إنفاقاً", top_name,
                      ft.Icons.STAR,                 C.COLOR_WARNING),
            stat_card("إجمالي الإيرادات", f"{revenue:,.0f} {C.CURRENCY}",
                      ft.Icons.ATTACH_MONEY,          C.ACCENT),
        ]

        customers = load_customers(search=search_field.value or "")
        customers_list.controls.clear()

        if not customers:
            customers_list.controls.append(
                ft.Container(
                    content=ft.Column([
                        ft.Icon(ft.Icons.PEOPLE_OUTLINE, size=60, color=C.TEXT_HINT),
                        ft.Text("لا يوجد عملاء", color=C.TEXT_HINT, size=C.TEXT_LG),
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                    alignment=ft.Alignment(0, 0), padding=40,
                )
            )
        else:
            for c in customers:
                customers_list.controls.append(build_customer_row(c, refresh))

        page.update()

    search_field.on_change = refresh
    refresh()

    table_header = ft.Container(
        content=ft.Row([
            ft.Container(width=44),
            ft.Text("العميل",         expand=3, weight="bold",
                    color=C.TEXT_SECONDARY, size=C.TEXT_SM),
            ft.Text("المبيعات",       expand=1, weight="bold",
                    color=C.TEXT_SECONDARY, size=C.TEXT_SM,
                    text_align=ft.TextAlign.CENTER),
            ft.Text("الإيجار",        expand=1, weight="bold",
                    color=C.TEXT_SECONDARY, size=C.TEXT_SM,
                    text_align=ft.TextAlign.CENTER),
            ft.Text("إجمالي الإنفاق", expand=2, weight="bold",
                    color=C.TEXT_SECONDARY, size=C.TEXT_SM,
                    text_align=ft.TextAlign.CENTER),
            ft.Container(width=50),
            ft.Container(width=110),
        ], spacing=8),
        padding=ft.padding.symmetric(horizontal=16, vertical=8),
        bgcolor=C.BG_SIDEBAR,
        border_radius=ft.border_radius.only(
            top_left=C.RADIUS_MD, top_right=C.RADIUS_MD),
    )

    return ft.Column([
        ft.Row([
            ft.Column([
                ft.Text("إدارة العملاء", size=C.TEXT_XL, weight="bold",
                        color=C.TEXT_PRIMARY, font_family=C.FONT_BOLD),
                ft.Text("عرض وإدارة بيانات العملاء وسجل معاملاتهم",
                        size=C.TEXT_SM, color=C.TEXT_SECONDARY),
            ], expand=True),
            ft.FilledButton("➕ عميل جديد", icon=ft.Icons.PERSON_ADD,
                            on_click=lambda e: open_customer_dialog(None, refresh),
                            style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN)),
        ]),
        ft.Divider(height=16, color="transparent"),
        stats_row,
        ft.Divider(height=16, color="transparent"),
        ft.Row([search_field], spacing=12),
        ft.Divider(height=8, color="transparent"),
        table_header,
        ft.Container(
            content=customers_list, expand=True,
            border=ft.border.all(1, C.BORDER_COLOR),
            border_radius=ft.border_radius.only(
                bottom_left=C.RADIUS_MD, bottom_right=C.RADIUS_MD),
            padding=8, bgcolor=C.BG_MAIN,
        ),
    ], spacing=4, expand=True)