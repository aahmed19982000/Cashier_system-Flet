import flet as ft
from database.connection import SessionLocal
from database.models import (
    Order, OrderItem, RentalOrder, InventoryItem,
    Supplier, SupplyLog, Customer, Expenses, Status_order
)
import constants as C
from sqlalchemy import func, and_
from datetime import datetime, date, timedelta

def ReportsView(page: ft.Page, current_user: dict):

    # ========== حالة الفلترة ==========
    filter_state = {
        "range":      "today",   # today | week | month | custom
        "start_date": None,
        "end_date":   None,
    }

    # ========== جلب البيانات ==========
    def get_date_range():
        today = date.today()
        r = filter_state["range"]
        if r == "today":
            return today, today
        elif r == "week":
            return today - timedelta(days=7), today
        elif r == "month":
            return date(today.year, today.month, 1), today
        elif r == "custom":
            s = filter_state["start_date"]
            e = filter_state["end_date"]
            if s and e:
                return s, e
        return today, today

    def load_sales_stats():
        db = SessionLocal()
        try:
            start, end = get_date_range()
            complete_status = db.query(Status_order).filter(Status_order.status == "مكتمل").first()
            returned_status = db.query(Status_order).filter(Status_order.status == "مرتجع").first()
            complete_id = complete_status.id if complete_status else None
            returned_id = returned_status.id if returned_status else None

            sales = db.query(func.sum(Order.total_price)).filter(
                func.date(Order.created_at) >= start,
                func.date(Order.created_at) <= end,
                Order.status_id == complete_id,
            ).scalar() or 0
            orders_count = db.query(Order).filter(
                func.date(Order.created_at) >= start,
                func.date(Order.created_at) <= end,
                Order.status_id == complete_id,
            ).count()
            returns = db.query(func.sum(Order.total_price)).filter(
                func.date(Order.created_at) >= start,
                func.date(Order.created_at) <= end,
                Order.status_id == returned_id,
            ).scalar() or 0
            returns_count = db.query(Order).filter(
                func.date(Order.created_at) >= start,
                func.date(Order.created_at) <= end,
                Order.status_id == returned_id,
            ).count()
            rentals = db.query(func.sum(RentalOrder.total_price)).filter(
                RentalOrder.rental_date >= start,
                RentalOrder.rental_date <= end,
            ).scalar() or 0
            rentals_count = db.query(RentalOrder).filter(
                RentalOrder.rental_date >= start,
                RentalOrder.rental_date <= end,
            ).count()
            avg = float(sales) / orders_count if orders_count > 0 else 0
            return {
                "sales":          float(sales),
                "orders_count":   orders_count,
                "returns":        float(returns),
                "returns_count":  returns_count,
                "rentals":        float(rentals),
                "rentals_count":  rentals_count,
                "grand_total":    float(sales) + float(rentals) - float(returns),
                "avg_order":      avg,
            }
        finally:
            db.close()

    def load_recent_orders():
        db = SessionLocal()
        try:
            start, end = get_date_range()
            complete_status = db.query(Status_order).filter(Status_order.status == "مكتمل").first()
            returned_status = db.query(Status_order).filter(Status_order.status == "مرتجع").first()
            complete_id = complete_status.id if complete_status else None
            returned_id = returned_status.id if returned_status else None

            sales = db.query(Order).filter(
                func.date(Order.created_at) >= start,
                func.date(Order.created_at) <= end,
                Order.status_id == complete_id,
            ).order_by(Order.created_at.desc()).limit(10).all()

            returned = db.query(Order).filter(
                func.date(Order.created_at) >= start,
                func.date(Order.created_at) <= end,
                Order.status_id == returned_id,
            ).order_by(Order.created_at.desc()).limit(10).all()

            rentals = db.query(RentalOrder).filter(
                RentalOrder.rental_date >= start,
                RentalOrder.rental_date <= end,
            ).order_by(RentalOrder.rental_date.desc()).limit(10).all()

            result = []
            for o in sales:
                cname = ""
                if o.customer_id:
                    c = db.query(Customer).filter(Customer.id == o.customer_id).first()
                    cname = c.name if c else ""
                result.append({
                    "id":       o.id,
                    "type":     "بيع",
                    "date":     o.created_at.strftime("%Y-%m-%d") if o.created_at else "—",
                    "customer": cname or "نقدي",
                    "total":    float(o.total_price or 0),
                    "color":    C.COLOR_SUCCESS,
                })
            for ret in returned:
                cname = ""
                if ret.customer_id:
                    c = db.query(Customer).filter(Customer.id == ret.customer_id).first()
                    cname = c.name if c else ""
                result.append({
                    "id":       ret.id,
                    "type":     "مرتجع",
                    "date":     ret.created_at.strftime("%Y-%m-%d") if ret.created_at else "—",
                    "customer": cname or "نقدي",
                    "total":    float(ret.total_price or 0),
                    "color":    C.COLOR_ERROR,
                })

            for r in rentals:
                cname = ""
                if r.customer_id:
                    c = db.query(Customer).filter(Customer.id == r.customer_id).first()
                    cname = c.name if c else ""
                result.append({
                    "id":       r.id,
                    "type":     "إيجار",
                    "date":     str(r.rental_date),
                    "customer": cname or "—",
                    "total":    float(r.total_price or 0),
                    "color":    C.COLOR_INFO,
                })

            expenses = db.query(Expenses).filter(
                Expenses.date >= start,
                Expenses.date <= end,
            ).order_by(Expenses.date.desc()).limit(10).all()

            for e in expenses:
                result.append({
                    "id":       e.id,
                    "type":     "مصروف",
                    "date":     e.date.strftime("%Y-%m-%d"),
                    "customer": "—",
                    "total":    float(e.amount or 0),
                    "color":    C.COLOR_ERROR,
                })

            result.sort(key=lambda x: x["date"], reverse=True)
            return result[:15]
        finally:
            db.close()

    def load_best_sellers():
        db = SessionLocal()
        try:
            start, end = get_date_range()
            rows = db.query(
                InventoryItem.name,
                func.sum(OrderItem.quantity).label("total_qty"),
                func.sum(OrderItem.price * OrderItem.quantity).label("total_rev"),
            ).join(OrderItem, OrderItem.product_id == InventoryItem.id
            ).join(Order, Order.id == OrderItem.order_id
            ).filter(
                func.date(Order.created_at) >= start,
                func.date(Order.created_at) <= end,
            ).group_by(InventoryItem.id
            ).order_by(func.sum(OrderItem.quantity).desc()
            ).limit(8).all()
            return [{"name": r[0], "qty": float(r[1] or 0),
                     "revenue": float(r[2] or 0)} for r in rows]
        finally:
            db.close()

    def load_low_stock():
        db = SessionLocal()
        try:
            items = db.query(InventoryItem).filter(
                InventoryItem.quantity <= InventoryItem.min_limit
            ).order_by(InventoryItem.quantity).limit(8).all()
            return [{"name": i.name, "qty": float(i.quantity or 0),
                     "min": float(i.min_limit or 0)} for i in items]
        finally:
            db.close()

    def load_rental_stats():
        db = SessionLocal()
        try:
            start, end = get_date_range()
            active   = db.query(RentalOrder).filter(
                RentalOrder.rental_date >= start,
                RentalOrder.rental_date <= end,
            ).count()
            revenue  = db.query(func.sum(RentalOrder.total_price)).filter(
                RentalOrder.rental_date >= start,
                RentalOrder.rental_date <= end,
            ).scalar() or 0
            deposits = db.query(func.sum(RentalOrder.deposit_amount)).filter(
                RentalOrder.rental_date >= start,
                RentalOrder.rental_date <= end,
            ).scalar() or 0
            penalties = db.query(func.sum(RentalOrder.late_damage_penalty)).filter(
                RentalOrder.rental_date >= start,
                RentalOrder.rental_date <= end,
            ).scalar() or 0
            return {
                "count":    active,
                "revenue":  float(revenue),
                "deposits": float(deposits),
                "penalties":float(penalties),
            }
        finally:
            db.close()

    def load_expenses_stats():
        db = SessionLocal()
        try:
            start, end = get_date_range()
            total = db.query(func.sum(Expenses.amount)).filter(
                Expenses.date >= start,
                Expenses.date <= end,
            ).scalar() or 0
            count = db.query(Expenses).filter(
                Expenses.date >= start,
                Expenses.date <= end,
            ).count()
            return {
                "total": float(total),
                "count": count,
            }
        finally:
            db.close()

    def load_supplier_debts():
        db = SessionLocal()
        try:
            rows = db.query(
                Supplier.name,
                func.sum(SupplyLog.remaining_amount).label("debt"),
                func.sum(SupplyLog.paid_amount).label("paid"),
                func.sum(SupplyLog.total_amount).label("total"),
            ).join(SupplyLog, SupplyLog.supplier_id == Supplier.id
            ).group_by(Supplier.id
            ).order_by(func.sum(SupplyLog.remaining_amount).desc()
            ).all()
            return [{"name": r[0], "debt": float(r[1] or 0),
                     "paid": float(r[2] or 0), "total": float(r[3] or 0)} for r in rows]
        finally:
            db.close()

    # ========== مكونات الواجهة ==========
    content_area = ft.Column(spacing=16, scroll=ft.ScrollMode.AUTO, expand=True)

    def stat_card(title, value, icon, color, subtitle=""):
        return ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Container(
                        content=ft.Icon(icon, color="white", size=20),
                        bgcolor=color, border_radius=10, padding=8,
                    ),
                    ft.Column([
                        ft.Text(title, size=C.TEXT_XS, color=C.TEXT_SECONDARY),
                        ft.Text(str(value), size=C.TEXT_LG, weight="bold",
                                color=C.TEXT_PRIMARY),
                    ], spacing=0, expand=True),
                ], spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.Text(subtitle, size=C.TEXT_XS, color=C.TEXT_HINT) if subtitle
                else ft.Container(height=0),
            ], spacing=4),
            bgcolor=C.BG_CARD, border_radius=C.RADIUS_LG,
            padding=C.PADDING_MD, border=ft.border.all(1, C.BORDER_COLOR),
            expand=True,
        )

    def section_title(title, icon):
        return ft.Row([
            ft.Icon(icon, color=C.ACCENT, size=18),
            ft.Text(title, size=C.TEXT_LG, weight="bold",
                    color=C.TEXT_PRIMARY, font_family=C.FONT_BOLD),
            ft.Container(expand=True),
        ])

    # ========== بناء التقرير ==========
    def build_report():
        content_area.controls.clear()
        stats    = load_sales_stats()
        orders   = load_recent_orders()
        sellers  = load_best_sellers()
        low      = load_low_stock()
        rentals  = load_rental_stats()
        expenses = load_expenses_stats()
        debts    = load_supplier_debts()
        start, end = get_date_range()

        # ── 1. بطاقات ملخص المبيعات ──
        content_area.controls.append(section_title("ملخص المبيعات", ft.Icons.BAR_CHART))
        content_area.controls.append(
            ft.Row([
                stat_card("إجمالي المبيعات",
                          f"{stats['grand_total']:,.2f} {C.CURRENCY}",
                          ft.Icons.ATTACH_MONEY, C.ACCENT),
                stat_card("مبيعات مباشرة",
                          f"{stats['sales']:,.2f} {C.CURRENCY}",
                          ft.Icons.SHOPPING_CART, C.COLOR_SUCCESS),
                stat_card("مرتجعات",
                          f"{stats['returns']:,.2f} {C.CURRENCY}",
                          ft.Icons.UNDO, C.COLOR_ERROR),
                stat_card("إيرادات الإيجار",
                          f"{stats['rentals']:,.2f} {C.CURRENCY}",
                          ft.Icons.CHAIR, C.COLOR_INFO),
                stat_card("عدد الطلبات",
                          f"{stats['orders_count'] + stats['rentals_count']}",
                          ft.Icons.RECEIPT, C.COLOR_WARNING),
                stat_card("متوسط الطلب",
                          f"{stats['avg_order']:,.2f} {C.CURRENCY}",
                          ft.Icons.TRENDING_UP, "#9f7aea"),
            ], spacing=12)
        )

        # ── 2. آخر الطلبات ──
        content_area.controls.append(ft.Divider(color=C.DIVIDER_COLOR))
        content_area.controls.append(
            section_title("آخر المعاملات", ft.Icons.RECEIPT_LONG))

        if orders:
            # هيدر الجدول
            content_area.controls.append(
                ft.Container(
                    content=ft.Row([
                        ft.Text("النوع",    width=60,  weight="bold",
                                color=C.TEXT_SECONDARY, size=C.TEXT_SM),
                        ft.Text("#",        width=40,  weight="bold",
                                color=C.TEXT_SECONDARY, size=C.TEXT_SM),
                        ft.Text("العميل",   expand=True, weight="bold",
                                color=C.TEXT_SECONDARY, size=C.TEXT_SM),
                        ft.Text("التاريخ",  width=100, weight="bold",
                                color=C.TEXT_SECONDARY, size=C.TEXT_SM),
                        ft.Text("الإجمالي", width=110, weight="bold",
                                color=C.TEXT_SECONDARY, size=C.TEXT_SM,
                                text_align=ft.TextAlign.LEFT),
                    ], spacing=8),
                    bgcolor=C.BG_SIDEBAR, border_radius=C.RADIUS_SM,
                    padding=ft.padding.symmetric(horizontal=16, vertical=8),
                )
            )
            rows_col = ft.Column(spacing=4)
            for o in orders:
                rows_col.controls.append(
                    ft.Container(
                        content=ft.Row([
                            ft.Container(
                                content=ft.Text(o["type"], color="white",
                                                size=10, weight="bold"),
                                bgcolor=o["color"], border_radius=20, width=60,
                                padding=ft.padding.symmetric(horizontal=6, vertical=3),
                                alignment=ft.Alignment(0, 0),
                            ),
                            ft.Text(f"#{o['id']}", width=40, size=C.TEXT_SM,
                                    color=C.TEXT_HINT),
                            ft.Text(o["customer"], expand=True, size=C.TEXT_SM,
                                    color=C.TEXT_PRIMARY,
                                    overflow=ft.TextOverflow.ELLIPSIS),
                            ft.Text(o["date"], width=100, size=C.TEXT_SM,
                                    color=C.TEXT_HINT),
                            ft.Text(f"{o['total']:,.2f} {C.CURRENCY}", width=110,
                                    size=C.TEXT_SM, weight="bold", color=C.ACCENT,
                                    text_align=ft.TextAlign.LEFT),
                        ], spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                        padding=ft.padding.symmetric(horizontal=16, vertical=10),
                        border=ft.border.all(1, C.BORDER_COLOR),
                        border_radius=C.RADIUS_SM, bgcolor=C.BG_CARD,
                    )
                )
            content_area.controls.append(rows_col)
        else:
            content_area.controls.append(
                ft.Text("لا توجد معاملات في هذه الفترة",
                        color=C.TEXT_HINT, size=C.TEXT_MD))

        # ── 3. الأصناف الأكثر مبيعاً vs المخزون المنخفض ──
        content_area.controls.append(ft.Divider(color=C.DIVIDER_COLOR))
        content_area.controls.append(
            ft.Row([
                # الأكثر مبيعاً
                ft.Container(
                    content=ft.Column([
                        section_title("ترند المنتجات 🔥", ft.Icons.TRENDING_UP),
                        ft.Divider(height=8, color="transparent"),
                        ft.Column([
                            ft.Container(
                                content=ft.Row([
                                    ft.Text(f"{i+1}.", width=20, size=C.TEXT_SM,
                                            color=C.TEXT_HINT),
                                    ft.Text(s["name"], expand=True, size=C.TEXT_SM,
                                            color=C.TEXT_PRIMARY,
                                            overflow=ft.TextOverflow.ELLIPSIS),
                                    ft.Text(f"{s['qty']:.0f} قطعة",
                                            width=70, size=C.TEXT_SM,
                                            color=C.COLOR_SUCCESS, weight="bold"),
                                    ft.Text(f"{s['revenue']:,.0f}",
                                            width=80, size=C.TEXT_SM,
                                            color=C.ACCENT,
                                            text_align=ft.TextAlign.LEFT),
                                ], spacing=6),
                                padding=ft.padding.symmetric(horizontal=10, vertical=8),
                                border=ft.border.all(1, C.BORDER_COLOR),
                                border_radius=C.RADIUS_SM, bgcolor=C.BG_CARD,
                            )
                            for i, s in enumerate(sellers)
                        ] if sellers else [
                            ft.Text("لا توجد مبيعات", color=C.TEXT_HINT)
                        ], spacing=4),
                    ], spacing=4),
                    expand=True, bgcolor=C.BG_MAIN,
                    border_radius=C.RADIUS_LG, padding=C.PADDING_MD,
                    border=ft.border.all(1, C.BORDER_COLOR),
                ),

                ft.Container(width=12),

                # مخزون منخفض
                ft.Container(
                    content=ft.Column([
                        section_title("مخزون منخفض ⚠", ft.Icons.WARNING_AMBER),
                        ft.Divider(height=8, color="transparent"),
                        ft.Column([
                            ft.Container(
                                content=ft.Row([
                                    ft.Text(l["name"], expand=True, size=C.TEXT_SM,
                                            color=C.TEXT_PRIMARY,
                                            overflow=ft.TextOverflow.ELLIPSIS),
                                    ft.Container(
                                        content=ft.Text(
                                            f"{l['qty']:.0f} / {l['min']:.0f}",
                                            color="white", size=10, weight="bold"),
                                        bgcolor=C.COLOR_ERROR if l["qty"] == 0
                                                else C.COLOR_WARNING,
                                        border_radius=20,
                                        padding=ft.padding.symmetric(
                                            horizontal=8, vertical=3),
                                    ),
                                ], spacing=8),
                                padding=ft.padding.symmetric(horizontal=10, vertical=8),
                                border=ft.border.all(1, C.BORDER_COLOR),
                                border_radius=C.RADIUS_SM, bgcolor=C.BG_CARD,
                            )
                            for l in low
                        ] if low else [
                            ft.Text("المخزون في الحد الطبيعي ✓",
                                    color=C.COLOR_SUCCESS)
                        ], spacing=4),
                    ], spacing=4),
                    expand=True, bgcolor=C.BG_MAIN,
                    border_radius=C.RADIUS_LG, padding=C.PADDING_MD,
                    border=ft.border.all(1, C.BORDER_COLOR),
                ),
            ], spacing=0)
        )

        # ── 4. تقرير الإيجار ──
        content_area.controls.append(ft.Divider(color=C.DIVIDER_COLOR))
        content_area.controls.append(
            section_title("تقرير الإيجار", ft.Icons.CHAIR))
        content_area.controls.append(
            ft.Row([
                stat_card("عدد عقود الإيجار",
                          rentals["count"],
                          ft.Icons.ASSIGNMENT,      C.COLOR_INFO),
                stat_card("إيرادات الإيجار",
                          f"{rentals['revenue']:,.2f} {C.CURRENCY}",
                          ft.Icons.ATTACH_MONEY,    C.COLOR_SUCCESS),
                stat_card("مصروفات", 
                          f"{expenses['total']:,.2f} {C.CURRENCY}",
                          ft.Icons.MONEY_OFF,       C.COLOR_ERROR),
                stat_card("صافى الربح",
                          f"{(stats['grand_total'] - expenses['total']):,.2f} {C.CURRENCY}",
                          ft.Icons.AUTORENEW,       C.COLOR_SUCCESS),
                stat_card("التأمينات المحصلة",
                          f"{rentals['deposits']:,.2f} {C.CURRENCY}",
                          ft.Icons.SECURITY,         C.COLOR_WARNING),
                stat_card("غرامات التأخير/التلف",
                          f"{rentals['penalties']:,.2f} {C.CURRENCY}",
                          ft.Icons.REPORT,           C.COLOR_ERROR),
            ], spacing=12)
        )

        # ── 5. ديون الموردين ──
        content_area.controls.append(ft.Divider(color=C.DIVIDER_COLOR))
        content_area.controls.append(
            section_title("ديون الموردين", ft.Icons.LOCAL_SHIPPING))

        if debts:
            content_area.controls.append(
                ft.Container(
                    content=ft.Column([
                        ft.Row([
                            ft.Text("المورد",       expand=True, weight="bold",
                                    color=C.TEXT_SECONDARY, size=C.TEXT_SM),
                            ft.Text("إجمالي المشتريات", width=140, weight="bold",
                                    color=C.TEXT_SECONDARY, size=C.TEXT_SM,
                                    text_align=ft.TextAlign.CENTER),
                            ft.Text("المدفوع",     width=120, weight="bold",
                                    color=C.TEXT_SECONDARY, size=C.TEXT_SM,
                                    text_align=ft.TextAlign.CENTER),
                            ft.Text("المتبقي",     width=120, weight="bold",
                                    color=C.TEXT_SECONDARY, size=C.TEXT_SM,
                                    text_align=ft.TextAlign.CENTER),
                            ft.Text("نسبة السداد", width=100, weight="bold",
                                    color=C.TEXT_SECONDARY, size=C.TEXT_SM,
                                    text_align=ft.TextAlign.CENTER),
                        ], spacing=8),
                        ft.Divider(color=C.DIVIDER_COLOR, height=4),
                        ft.Column([
                            ft.Container(
                                content=ft.Row([
                                    ft.Text(d["name"], expand=True, size=C.TEXT_SM,
                                            color=C.TEXT_PRIMARY, weight="bold",
                                            overflow=ft.TextOverflow.ELLIPSIS),
                                    ft.Text(f"{d['total']:,.2f} {C.CURRENCY}",
                                            width=140, size=C.TEXT_SM,
                                            color=C.TEXT_PRIMARY,
                                            text_align=ft.TextAlign.CENTER),
                                    ft.Text(f"{d['paid']:,.2f} {C.CURRENCY}",
                                            width=120, size=C.TEXT_SM,
                                            color=C.COLOR_SUCCESS,
                                            text_align=ft.TextAlign.CENTER),
                                    ft.Text(f"{d['debt']:,.2f} {C.CURRENCY}",
                                            width=120, size=C.TEXT_SM,
                                            color=C.COLOR_ERROR if d["debt"] > 0
                                                  else C.COLOR_SUCCESS,
                                            weight="bold",
                                            text_align=ft.TextAlign.CENTER),
                                    ft.Container(
                                        content=ft.Text(
                                            f"{(d['paid']/d['total']*100):.0f}%"
                                            if d["total"] > 0 else "—",
                                            color="white", size=10, weight="bold"),
                                        bgcolor=C.COLOR_SUCCESS
                                                if d["debt"] <= 0 else C.COLOR_WARNING,
                                        border_radius=20, width=100,
                                        padding=ft.padding.symmetric(
                                            horizontal=8, vertical=3),
                                        alignment=ft.Alignment(0, 0),
                                    ),
                                ], spacing=8,
                                   vertical_alignment=ft.CrossAxisAlignment.CENTER),
                                padding=ft.padding.symmetric(
                                    horizontal=16, vertical=10),
                                border=ft.border.all(1, C.BORDER_COLOR),
                                border_radius=C.RADIUS_SM, bgcolor=C.BG_CARD,
                            )
                            for d in debts
                        ], spacing=4),
                    ], spacing=6),
                    bgcolor=C.BG_MAIN, border_radius=C.RADIUS_LG,
                    padding=C.PADDING_MD, border=ft.border.all(1, C.BORDER_COLOR),
                )
            )
        else:
            content_area.controls.append(
                ft.Text("لا توجد ديون للموردين ✓",
                        color=C.COLOR_SUCCESS, size=C.TEXT_MD))

        page.update()

    # ========== فلاتر التاريخ ==========
    filter_btns = {}

    def make_filter_btn(label, key):
        def on_click(e):
            filter_state["range"] = key
            for k, b in filter_btns.items():
                b.style = ft.ButtonStyle(
                    color=C.BG_MAIN if k == key else C.TEXT_SECONDARY,
                    bgcolor=C.ACCENT if k == key else
                            ft.Colors.with_opacity(0.1, C.TEXT_HINT),
                )
            build_report()

        btn = ft.FilledButton(
            label,
            style=ft.ButtonStyle(
                color=C.BG_MAIN if filter_state["range"] == key else C.TEXT_SECONDARY,
                bgcolor=C.ACCENT if filter_state["range"] == key else
                        ft.Colors.with_opacity(0.1, C.TEXT_HINT),
            ),
            on_click=on_click,
        )
        filter_btns[key] = btn
        return btn

    # فلترة مخصصة
    date_picker_start = ft.TextField(
        label="من تاريخ", hint_text="YYYY-MM-DD",
        border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
        label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
        border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
        width=140,
    )
    date_picker_end = ft.TextField(
        label="إلى تاريخ", hint_text="YYYY-MM-DD",
        border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
        label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
        border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
        width=140,
    )

    def apply_custom(e):
        try:
            s = datetime.strptime(date_picker_start.value.strip(), "%Y-%m-%d").date()
            en = datetime.strptime(date_picker_end.value.strip(), "%Y-%m-%d").date()
            filter_state.update({"range": "custom", "start_date": s, "end_date": en})
            for k, b in filter_btns.items():
                b.style = ft.ButtonStyle(
                    color=C.TEXT_SECONDARY,
                    bgcolor=ft.Colors.with_opacity(0.1, C.TEXT_HINT),
                )
            build_report()
        except ValueError:
            page.snack_bar = ft.SnackBar(
                content=ft.Text("⚠ تنسيق التاريخ غير صحيح (YYYY-MM-DD)",
                                color="white"),
                bgcolor=C.COLOR_ERROR)
            page.snack_bar.open = True
            page.update()

    # ========== بناء الصفحة ==========
    build_report()

    return ft.Column([
        # هيدر
        ft.Row([
            ft.Column([
                ft.Text("التقرير التحليلي الشامل", size=C.TEXT_XL,
                        weight="bold", color=C.TEXT_PRIMARY,
                        font_family=C.FONT_BOLD),
                ft.Text(f"{date.today().strftime('%A، %d %B %Y')}",
                        size=C.TEXT_SM, color=C.TEXT_SECONDARY),
            ], expand=True),
            ft.FilledButton("🔄 تحديث", icon=ft.Icons.REFRESH,
                            style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN),
                            on_click=lambda e: build_report()),
        ]),

        ft.Divider(height=12, color="transparent"),

        # أزرار الفلترة
        ft.Container(
            content=ft.Row([
                make_filter_btn("اليوم",    "today"),
                make_filter_btn("الأسبوع",  "week"),
                make_filter_btn("الشهر",    "month"),
                ft.VerticalDivider(width=1, color=C.DIVIDER_COLOR),
                date_picker_start,
                date_picker_end,
                ft.FilledButton("تطبيق", icon=ft.Icons.FILTER_ALT,
                                style=ft.ButtonStyle(bgcolor=C.COLOR_INFO,
                                                      color="white"),
                                on_click=apply_custom),
            ], spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER,
               scroll=ft.ScrollMode.AUTO),
            bgcolor=C.BG_CARD, border_radius=C.RADIUS_MD,
            padding=ft.padding.symmetric(horizontal=16, vertical=10),
            border=ft.border.all(1, C.BORDER_COLOR),
        ),

        ft.Divider(height=12, color="transparent"),

        # المحتوى
        ft.Container(content=content_area, expand=True),

    ], spacing=4, expand=True, scroll=ft.ScrollMode.AUTO)