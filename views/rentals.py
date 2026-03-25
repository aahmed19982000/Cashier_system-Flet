import flet as ft
from database.connection import SessionLocal
from database.models import RentalOrder, RentalItem, InventoryItem, Customer, Rental_status_choices
import constants as C
from datetime import datetime, timedelta

def RentalsView(page: ft.Page, current_user: dict):
    dlg = ft.AlertDialog(modal=True)

    def load_orders(search="", status_filter=None):
        db = SessionLocal()
        try:
            q = db.query(RentalOrder).join(RentalItem).join(InventoryItem).join(Customer)
            if search:
                q = q.filter(
                    (Customer.name.ilike(f"%{search}%")) |
                    (InventoryItem.name.ilike(f"%{search}%")) |
                    (RentalItem.uid.ilike(f"%{search}%"))
                )
            if status_filter:
                q = q.filter(RentalOrder.status_id == status_filter)

            orders = q.order_by(RentalOrder.return_date).all()

            result = []
            for order in orders:
                status = db.query(Rental_status_choices).filter(
                    Rental_status_choices.id == order.status_id
                ).first()
                result.append({
                    "id": order.id,
                    "customer_name": order.customer.name,
                    "item_name": order.rental_item.item.name,
                    "uid": order.rental_item.uid,
                    "rental_item_id": order.rental_item_id,
                    "rental_date": order.rental_date,
                    "return_date": order.return_date,
                    "actual_return_date": order.actual_return_date,
                    "total_price": float(order.total_price or 0),
                    "deposit_amount": float(order.deposit_amount or 0),
                    "late_damage_penalty": float(order.late_damage_penalty or 0),
                    "status": status.status if status else "غير محدد",
                    "notes": order.notes or "",
                })
            return result
        finally:
            db.close()

    def get_upcoming_returns():
        """احصل على الطلبات التي ستعود خلال يومين"""
        db = SessionLocal()
        try:
            today = datetime.now().date()
            two_days_later = today + timedelta(days=2)

            upcoming = db.query(RentalOrder).filter(
                RentalOrder.return_date >= today,
                RentalOrder.return_date <= two_days_later,
                RentalOrder.actual_return_date == None  # لم تُعاد بعد
            ).all()

            return len(upcoming), upcoming
        finally:
            db.close()

    def show_return_dialog(order):
        # نافذة إرجاع البدلة
        db = SessionLocal()
        try:
            rental_order = db.query(RentalOrder).filter(RentalOrder.id == order["id"]).first()
            rental_item = db.query(RentalItem).filter(RentalItem.id == order["rental_item_id"]).first()
            if rental_order and rental_item:
                # تحديث تاريخ الإرجاع الفعلي
                rental_order.actual_return_date = datetime.now().date()
                
                # إعادة الحالة إلى متاح
                available_status = db.query(Rental_status_choices).filter(
                    Rental_status_choices.status == "متاح"
                ).first()
                if available_status:
                    rental_item.status_id = available_status.id
                
                db.commit()
        finally:
            db.close()

        # إعادة تحميل البيانات
        refresh()

    def build_order_card(order):
        today = datetime.now().date()
        return_date = order["return_date"]
        days_until_return = (return_date - today).days

        # تحديد لون البطاقة حسب القرب من تاريخ العودة
        if days_until_return < 0:
            card_color = C.COLOR_ERROR  # متأخر
            status_text = "متأخر"
        elif days_until_return == 0:
            card_color = C.COLOR_WARNING  # اليوم
            status_text = "يعود اليوم"
        elif days_until_return == 1:
            card_color = C.COLOR_INFO  # غداً
            status_text = "يعود غداً"
        elif days_until_return == 2:
            card_color = ft.Colors.ORANGE  # بعد غد
            status_text = "يعود بعد غد"
        else:
            card_color = C.BG_CARD  # عادي
            status_text = ""

        return ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Container(
                        content=ft.Text(status_text, color="white", size=C.TEXT_XS, weight="bold"),
                        bgcolor=card_color, border_radius=C.RADIUS_SM,
                        padding=ft.padding.symmetric(horizontal=8, vertical=4),
                        visible=bool(status_text),
                    ),
                    ft.Container(expand=True),
                    ft.Text(f"#{order['id']}", size=C.TEXT_XS, color=C.TEXT_HINT),
                ]),
                ft.Text(order["customer_name"], weight="bold", size=C.TEXT_MD, color=C.TEXT_PRIMARY),
                ft.Text(f"{order['item_name']} ({order['uid']})", size=C.TEXT_SM, color=C.TEXT_SECONDARY),
                ft.Row([
                    ft.Text(f"تأجير: {order['rental_date']}", size=C.TEXT_XS, color=C.TEXT_HINT),
                    ft.Text(f"عودة: {order['return_date']}", size=C.TEXT_XS, color=C.TEXT_HINT),
                ], spacing=12),
                ft.Text(f"المبلغ: {order['total_price']:.0f} {C.CURRENCY}", size=C.TEXT_SM, color=C.ACCENT, weight="bold"),
                ft.Text(f"العربون: {order['deposit_amount']:.0f} {C.CURRENCY}", size=C.TEXT_XS, color=C.TEXT_HINT),
                ft.Container(
                    content=ft.FilledButton(
                        "تم الإرجاع" if order.get("actual_return_date") else "إرجاع البدلة",
                        icon=ft.Icons.CHECK_CIRCLE if order.get("actual_return_date") else ft.Icons.UNDO,
                        style=ft.ButtonStyle(
                            bgcolor=C.COLOR_SUCCESS if not order.get("actual_return_date") else C.COLOR_INFO,
                            color="white"
                        ),
                        on_click=lambda e, o=order: show_return_dialog(o) if not o.get("actual_return_date") else None,
                        disabled=order.get("actual_return_date") is not None,
                    ),
                    margin=ft.margin.only(top=8),
                ),
            ], spacing=6),
            bgcolor=C.BG_CARD, border_radius=C.RADIUS_LG,
            border=ft.border.all(1, C.BORDER_COLOR),
            padding=C.PADDING_MD,
        )

    # عناصر الواجهة
    search_field = ft.TextField(
        hint_text="🔍 بحث بالعميل أو الصنف أو UID...",
        border_radius=C.RADIUS_MD, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
        hint_style=ft.TextStyle(color=C.TEXT_HINT),
        border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
        prefix_icon=ft.Icons.SEARCH, expand=True,
    )

    statuses = []
    db = SessionLocal()
    try:
        statuses = db.query(Rental_status_choices).all()
    finally:
        db.close()

    dd_status_filter = ft.Dropdown(
        hint_text="كل الحالات", border_radius=C.RADIUS_MD,
        bgcolor=C.BG_INPUT, border_color=C.BORDER_COLOR, width=160,
        options=[ft.dropdown.Option("", "كل الحالات")] +
                [ft.dropdown.Option(str(s.id), s.status) for s in statuses],
    )

    orders_grid = ft.GridView(runs_count=3, max_extent=320,
                              spacing=12, run_spacing=12, expand=True)

    alert_banner = ft.Container()

    def refresh(e=None):
        # تحديث التنبيه
        count, upcoming = get_upcoming_returns()
        if count > 0:
            alert_banner.content = ft.Container(
                content=ft.Row([
                    ft.Icon(ft.Icons.WARNING_AMBER, color="white", size=20),
                    ft.Text(f"⚠️ {count} بدلة ستعود خلال يومين", color="white", weight="bold"),
                ], spacing=8),
                bgcolor=C.COLOR_WARNING, border_radius=C.RADIUS_MD,
                padding=C.PADDING_MD, margin=ft.margin.only(bottom=16),
            )
        else:
            alert_banner.content = ft.Container(height=0)

        # تحميل الطلبات
        orders = load_orders(
            search=search_field.value or "",
            status_filter=int(dd_status_filter.value) if dd_status_filter.value else None,
        )
        orders_grid.controls.clear()
        if not orders:
            orders_grid.controls.append(
                ft.Container(
                    content=ft.Column([
                        ft.Icon(ft.Icons.INBOX, size=60, color=C.TEXT_HINT),
                        ft.Text("لا توجد طلبات إيجار", color=C.TEXT_HINT, size=C.TEXT_LG),
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                    alignment=ft.Alignment(0, 0), padding=40,
                )
            )
        else:
            for order in orders:
                orders_grid.controls.append(build_order_card(order))
        page.update()

    search_field.on_change = refresh
    dd_status_filter.on_change = refresh
    refresh()

    return ft.Column([
        ft.Row([
            ft.Column([
                ft.Text("طلبات الإيجار", size=C.TEXT_XL, weight="bold",
                        color=C.TEXT_PRIMARY, font_family=C.FONT_BOLD),
                ft.Text("عرض وإدارة طلبات تأجير البدل",
                        size=C.TEXT_SM, color=C.TEXT_SECONDARY),
            ], expand=True),
        ]),
        ft.Divider(height=16, color="transparent"),
        alert_banner,
        ft.Row([search_field, dd_status_filter], spacing=12,
               vertical_alignment=ft.CrossAxisAlignment.CENTER),
        ft.Divider(height=8, color="transparent"),
        ft.Container(content=orders_grid, expand=True, bgcolor=C.BG_MAIN),
    ], spacing=4, expand=True)
