import flet as ft
from database.connection import SessionLocal
from database.models import Supplier, SupplyLog, InventoryItem
import constants as C
from sqlalchemy import func

def _clean(val, default=0.0):
    try:
        return float(str(val).replace(",", "").strip()) if val else default
    except:
        return default

def SuppliersView(page: ft.Page, current_user: dict):
    dlg = ft.AlertDialog(modal=True)

    # ========== تحميل البيانات ==========
    def load_suppliers(search=""):
        db = SessionLocal()
        try:
            q = db.query(Supplier)
            if search:
                q = q.filter(Supplier.name.ilike(f"%{search}%"))
            return q.order_by(Supplier.id.desc()).all()
        finally:
            db.close()

    def load_stats():
        db = SessionLocal()
        try:
            total_suppliers = db.query(Supplier).count()
            total_debts     = db.query(func.sum(SupplyLog.remaining_amount)).scalar() or 0
            total_paid      = db.query(func.sum(SupplyLog.paid_amount)).scalar() or 0
            total_supply    = db.query(func.sum(SupplyLog.total_amount)).scalar() or 0
            return total_suppliers, float(total_debts), float(total_paid), float(total_supply)
        finally:
            db.close()

    def load_supplier_logs(supplier_id):
        db = SessionLocal()
        try:
            from sqlalchemy.orm import joinedload
            logs = db.query(SupplyLog).options(
                joinedload(SupplyLog.item)
            ).filter(
                SupplyLog.supplier_id == supplier_id
            ).order_by(SupplyLog.created_at.desc()).all()

            # تحويل لـ dict قبل إغلاق الـ session لتجنب lazy load error
            result = []
            for log in logs:
                result.append({
                    "id":               log.id,
                    "item_name":        log.item.name if log.item else None,
                    "item_id":          log.item_id,
                    "quantity_added":   float(log.quantity_added or 0),
                    "cost_at_time":     float(log.cost_at_time or 0),
                    "total_amount":     float(log.total_amount or 0),
                    "paid_amount":      float(log.paid_amount or 0),
                    "remaining_amount": float(log.remaining_amount or 0),
                    "created_at":       log.created_at,
                })
            return result
        finally:
            db.close()

    def get_supplier_debt(supplier_id):
        db = SessionLocal()
        try:
            result = db.query(func.sum(SupplyLog.remaining_amount)).filter(
                SupplyLog.supplier_id == supplier_id
            ).scalar()
            return float(result or 0)
        finally:
            db.close()

    # ========== بطاقة إحصائية ==========
    def stat_card(title, value, icon, color, subtitle=""):
        return ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Container(content=ft.Icon(icon, color="white", size=22),
                                 bgcolor=color, border_radius=10, padding=8),
                    ft.Column([
                        ft.Text(title, size=C.TEXT_SM, color=C.TEXT_SECONDARY),
                        ft.Text(str(value), size=C.TEXT_LG, weight="bold", color=C.TEXT_PRIMARY),
                    ], spacing=0, expand=True),
                ], spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.Text(subtitle, size=C.TEXT_XS, color=C.TEXT_HINT) if subtitle else ft.Container(),
            ], spacing=6),
            bgcolor=C.BG_CARD, border_radius=C.RADIUS_LG,
            padding=C.PADDING_MD, border=ft.border.all(1, C.BORDER_COLOR), expand=True,
        )

    # ========== صف مورد ==========
    def build_supplier_row(supplier, on_refresh):
        debt = get_supplier_debt(supplier.id)
        debt_color = C.COLOR_ERROR if debt > 0 else C.COLOR_SUCCESS

        return ft.Container(
            content=ft.Row([
                # أيقونة + الاسم
                ft.Row([
                    ft.Container(
                        content=ft.Text(supplier.name[0].upper(),
                                        color="white", weight="bold", size=16),
                        bgcolor=C.PRIMARY, border_radius=50,
                        width=42, height=42, alignment=ft.Alignment(0, 0),
                    ),
                    ft.Column([
                        ft.Text(supplier.name, weight="bold",
                                size=C.TEXT_MD, color=C.TEXT_PRIMARY),
                        ft.Text(f"#{supplier.id}", size=C.TEXT_XS, color=C.TEXT_HINT),
                    ], spacing=2),
                ], spacing=10, expand=3),

                # المديونية
                ft.Column([
                    ft.Text(f"{debt:,.2f} {C.CURRENCY}",
                            size=C.TEXT_MD, weight="bold", color=debt_color),
                    ft.Text("المديونية", size=C.TEXT_XS, color=C.TEXT_HINT),
                ], expand=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2),

                # شارة الحالة
                ft.Container(
                    content=ft.Text("مسدد ✓" if debt <= 0 else f"متبقي {debt:,.0f}",
                                    color="white", size=10, weight="bold"),
                    bgcolor=C.COLOR_SUCCESS if debt <= 0 else C.COLOR_ERROR,
                    border_radius=20,
                    padding=ft.padding.symmetric(horizontal=10, vertical=4),
                    expand=1,
                ),

                # أزرار
                ft.Row([
                    ft.IconButton(ft.Icons.RECEIPT_LONG, icon_color=C.COLOR_INFO,
                                  tooltip="كشف الحساب",
                                  on_click=lambda e, s=supplier: show_logs_dialog(s)),
                    ft.IconButton(ft.Icons.PAYMENTS, icon_color=C.COLOR_SUCCESS,
                                  tooltip="تسجيل سداد",
                                  on_click=lambda e, s=supplier: open_pay_dialog(s, on_refresh)),
                    ft.IconButton(ft.Icons.EDIT_OUTLINED, icon_color=C.COLOR_WARNING,
                                  tooltip="تعديل",
                                  on_click=lambda e, s=supplier: open_supplier_dialog(s, on_refresh)),
                    ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_color=C.COLOR_ERROR,
                                  tooltip="حذف",
                                  on_click=lambda e, s=supplier: confirm_delete(s, on_refresh)),
                ], spacing=0),
            ], vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=8),
            padding=ft.padding.symmetric(horizontal=16, vertical=12),
            border=ft.border.all(1, C.BORDER_COLOR),
            border_radius=C.RADIUS_MD, bgcolor=C.BG_CARD,
        )

    # ========== نافذة إضافة / تعديل مورد ==========
    def open_supplier_dialog(supplier, on_refresh):
        is_edit  = supplier is not None
        txt_name = ft.TextField(
            label="اسم المورد", border_radius=C.RADIUS_SM,
            value=supplier.name if is_edit else "",
            prefix_icon=ft.Icons.LOCAL_SHIPPING,
            bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
        )
        lbl_err = ft.Text("", color=C.COLOR_ERROR, size=C.TEXT_SM)

        def save(e):
            if not txt_name.value.strip():
                lbl_err.value = "⚠ اسم المورد مطلوب"
                page.update()
                return
            db = SessionLocal()
            try:
                if is_edit:
                    s = db.query(Supplier).filter(Supplier.id == supplier.id).first()
                    s.name = txt_name.value.strip()
                else:
                    db.add(Supplier(name=txt_name.value.strip()))
                db.commit()
            except Exception as ex:
                lbl_err.value = f"خطأ: {str(ex)}"
                page.update()
                db.rollback()
                return
            finally:
                db.close()
            dlg.open = False
            on_refresh()

        def cancel(e):
            dlg.open = False
            page.update()

        dlg.bgcolor = C.BG_CARD
        dlg.title   = ft.Text(
            "تعديل مورد" if is_edit else "➕ إضافة مورد جديد",
            weight="bold", color=C.TEXT_PRIMARY,
        )
        dlg.content = ft.Container(
            width=380, padding=10,
            content=ft.Column([txt_name, lbl_err], spacing=10),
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

    # ========== نافذة تسجيل سداد ==========
    def open_pay_dialog(supplier, on_refresh):
        debt = get_supplier_debt(supplier.id)
        txt_amount = ft.TextField(
            label="المبلغ المدفوع",
            hint_text=f"المديونية الحالية: {debt:,.2f} {C.CURRENCY}",
            hint_style=ft.TextStyle(color=C.TEXT_HINT),
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
            prefix_icon=ft.Icons.PAYMENTS, keyboard_type=ft.KeyboardType.NUMBER,
        )
        lbl_err = ft.Text("", color=C.COLOR_ERROR, size=C.TEXT_SM)

        def save_payment(e):
            amount = _clean(txt_amount.value)
            if amount <= 0:
                lbl_err.value = "⚠ أدخل مبلغاً صحيحاً أكبر من الصفر"
                page.update()
                return
            db = SessionLocal()
            try:
                # تسجيل سداد — نفس منطق Django pay_supplier_debt
                db.add(SupplyLog(
                    supplier_id      = supplier.id,
                    item_id          = None,
                    quantity_added   = 0,
                    cost_at_time     = 0,
                    total_amount     = 0,
                    paid_amount      = amount,
                    remaining_amount = -amount,  # سالب يخفض الدين
                ))
                db.commit()
            except Exception as ex:
                lbl_err.value = f"خطأ: {str(ex)}"
                page.update()
                db.rollback()
                return
            finally:
                db.close()
            pay_dlg.open = False
            on_refresh()

        def cancel(e):
            pay_dlg.open = False
            page.update()

        pay_dlg = ft.AlertDialog(
            modal=True, bgcolor=C.BG_CARD,
            title=ft.Text(f"تسجيل سداد — {supplier.name}",
                          weight="bold", color=C.COLOR_SUCCESS),
            content=ft.Container(
                width=380, padding=10,
                content=ft.Column([
                    ft.Container(
                        content=ft.Row([
                            ft.Icon(ft.Icons.WARNING_AMBER, color=C.COLOR_WARNING),
                            ft.Text(f"المديونية الحالية: {debt:,.2f} {C.CURRENCY}",
                                    color=C.COLOR_WARNING, weight="bold"),
                        ], spacing=8),
                        bgcolor=ft.Colors.with_opacity(0.1, C.COLOR_WARNING),
                        border_radius=C.RADIUS_SM, padding=10,
                    ),
                    txt_amount,
                    lbl_err,
                ], spacing=10),
            ),
            actions=[
                ft.FilledButton("تسجيل السداد", icon=ft.Icons.PAYMENTS,
                                on_click=save_payment,
                                style=ft.ButtonStyle(bgcolor=C.COLOR_SUCCESS, color="white")),
                ft.TextButton("إلغاء", on_click=cancel,
                              style=ft.ButtonStyle(color=C.TEXT_SECONDARY)),
            ],
        )
        pay_dlg.open = True
        page.overlay.append(pay_dlg)
        page.update()

    # ========== نافذة كشف الحساب ==========
    def show_logs_dialog(supplier):
        logs = load_supplier_logs(supplier.id)
        debt = get_supplier_debt(supplier.id)

        def log_row(log):
            # log هنا dict وليس object
            is_payment = (log["item_id"] is None and log["paid_amount"] > 0
                          and log["total_amount"] == 0)
            icon      = ft.Icons.PAYMENTS        if is_payment else ft.Icons.ADD_SHOPPING_CART
            color     = C.COLOR_SUCCESS          if is_payment else C.COLOR_INFO
            label     = "سداد مالي"              if is_payment else (
                f"توريد: {log['item_name']}"     if log["item_name"] else "توريد"
            )
            remaining = log["remaining_amount"]

            return ft.Container(
                content=ft.Row([
                    ft.Icon(icon, color=color, size=18),
                    ft.Column([
                        ft.Text(label, size=C.TEXT_SM, color=C.TEXT_PRIMARY, weight="bold"),
                        ft.Text(
                            log["created_at"].strftime("%Y-%m-%d %I:%M %p")
                            if log["created_at"] else "—",
                            size=C.TEXT_XS, color=C.TEXT_HINT,
                        ),
                    ], expand=True, spacing=2),
                    ft.Column([
                        ft.Text(f"{log['total_amount']:,.2f} {C.CURRENCY}",
                                size=C.TEXT_SM, color=C.TEXT_PRIMARY),
                        ft.Text("الإجمالي", size=C.TEXT_XS, color=C.TEXT_HINT),
                    ], horizontal_alignment=ft.CrossAxisAlignment.END, spacing=2),
                    ft.Column([
                        ft.Text(f"{log['paid_amount']:,.2f} {C.CURRENCY}",
                                size=C.TEXT_SM, color=C.COLOR_SUCCESS),
                        ft.Text("المدفوع", size=C.TEXT_XS, color=C.TEXT_HINT),
                    ], horizontal_alignment=ft.CrossAxisAlignment.END, spacing=2),
                    ft.Column([
                        ft.Text(f"{remaining:,.2f} {C.CURRENCY}",
                                size=C.TEXT_SM,
                                color=C.COLOR_ERROR if remaining > 0 else C.COLOR_SUCCESS),
                        ft.Text("المتبقي", size=C.TEXT_XS, color=C.TEXT_HINT),
                    ], horizontal_alignment=ft.CrossAxisAlignment.END, spacing=2),
                ], vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=12),
                padding=ft.padding.symmetric(horizontal=12, vertical=10),
                border=ft.border.all(1, C.BORDER_COLOR),
                border_radius=C.RADIUS_SM, bgcolor=C.BG_MAIN,
            )

        def close(e):
            logs_dlg.open = False
            page.update()

        logs_dlg = ft.AlertDialog(
            modal=True, bgcolor=C.BG_CARD,
            title=ft.Row([
                ft.Icon(ft.Icons.RECEIPT_LONG, color=C.COLOR_INFO),
                ft.Text(f"كشف حساب — {supplier.name}",
                        weight="bold", color=C.TEXT_PRIMARY),
                ft.Container(expand=True),
                ft.Container(
                    content=ft.Text(
                        f"إجمالي المديونية: {debt:,.2f} {C.CURRENCY}",
                        color="white", size=C.TEXT_SM, weight="bold",
                    ),
                    bgcolor=C.COLOR_ERROR if debt > 0 else C.COLOR_SUCCESS,
                    border_radius=C.RADIUS_SM,
                    padding=ft.padding.symmetric(horizontal=10, vertical=4),
                ),
            ]),
            content=ft.Container(
                width=620, height=400, padding=10,
                content=ft.Column(
                    [log_row(log) for log in logs] if logs else [
                        ft.Container(
                            content=ft.Column([
                                ft.Icon(ft.Icons.INBOX, size=50, color=C.TEXT_HINT),
                                ft.Text("لا توجد حركات لهذا المورد",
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
        logs_dlg.open = True
        page.overlay.append(logs_dlg)
        page.update()

    # ========== حذف مورد ==========
    def confirm_delete(supplier, on_refresh):
        def do_delete(e):
            db = SessionLocal()
            try:
                s = db.query(Supplier).filter(Supplier.id == supplier.id).first()
                if s:
                    db.delete(s)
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
                f"هل تريد حذف المورد '{supplier.name}'؟\n"
                "سيتم حذف جميع سجلات التوريد المرتبطة به.",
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
        hint_text="🔍 بحث باسم المورد...",
        border_radius=C.RADIUS_MD, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
        hint_style=ft.TextStyle(color=C.TEXT_HINT),
        border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
        prefix_icon=ft.Icons.SEARCH, expand=True,
    )

    suppliers_list = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)
    stats_row      = ft.Row(spacing=12)

    def refresh(e=None):
        total, debts, paid, supply = load_stats()
        stats_row.controls = [
            stat_card("إجمالي الموردين",   total,
                      ft.Icons.LOCAL_SHIPPING,         C.COLOR_INFO),
            stat_card("إجمالي المشتريات",  f"{supply:,.0f} {C.CURRENCY}",
                      ft.Icons.SHOPPING_CART,          C.COLOR_WARNING),
            stat_card("إجمالي المدفوع",    f"{paid:,.0f} {C.CURRENCY}",
                      ft.Icons.PAYMENTS,               C.COLOR_SUCCESS),
            stat_card("إجمالي الديون",     f"{debts:,.0f} {C.CURRENCY}",
                      ft.Icons.ACCOUNT_BALANCE_WALLET, C.COLOR_ERROR,
                      "المبالغ المستحقة"),
        ]
        suppliers = load_suppliers(search=search_field.value or "")
        suppliers_list.controls.clear()
        if not suppliers:
            suppliers_list.controls.append(
                ft.Container(
                    content=ft.Column([
                        ft.Icon(ft.Icons.LOCAL_SHIPPING, size=60, color=C.TEXT_HINT),
                        ft.Text("لا يوجد موردون", color=C.TEXT_HINT, size=C.TEXT_LG),
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                    alignment=ft.Alignment(0, 0), padding=40,
                )
            )
        else:
            for s in suppliers:
                suppliers_list.controls.append(build_supplier_row(s, refresh))
        page.update()

    search_field.on_change = refresh
    refresh()

    table_header = ft.Container(
        content=ft.Row([
            ft.Text("المورد",    expand=3, weight="bold", color=C.TEXT_SECONDARY, size=C.TEXT_SM),
            ft.Text("المديونية", expand=2, weight="bold", color=C.TEXT_SECONDARY, size=C.TEXT_SM, text_align=ft.TextAlign.CENTER),
            ft.Text("الحالة",   expand=1, weight="bold", color=C.TEXT_SECONDARY, size=C.TEXT_SM, text_align=ft.TextAlign.CENTER),
            ft.Container(width=160),
        ], spacing=8),
        padding=ft.padding.symmetric(horizontal=16, vertical=8),
        bgcolor=C.BG_SIDEBAR,
        border_radius=ft.border_radius.only(top_left=C.RADIUS_MD, top_right=C.RADIUS_MD),
    )

    return ft.Column([
        ft.Row([
            ft.Column([
                ft.Text("إدارة الموردين", size=C.TEXT_XL, weight="bold",
                        color=C.TEXT_PRIMARY, font_family=C.FONT_BOLD),
                ft.Text("متابعة الموردين والمديونيات وكشف الحساب",
                        size=C.TEXT_SM, color=C.TEXT_SECONDARY),
            ], expand=True),
            ft.FilledButton("➕ مورد جديد", icon=ft.Icons.ADD,
                            on_click=lambda e: open_supplier_dialog(None, refresh),
                            style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN)),
        ]),
        ft.Divider(height=16, color="transparent"),
        stats_row,
        ft.Divider(height=16, color="transparent"),
        ft.Row([search_field], spacing=12),
        ft.Divider(height=8, color="transparent"),
        table_header,
        ft.Container(
            content=suppliers_list, expand=True,
            border=ft.border.all(1, C.BORDER_COLOR),
            border_radius=ft.border_radius.only(
                bottom_left=C.RADIUS_MD, bottom_right=C.RADIUS_MD),
            padding=8, bgcolor=C.BG_MAIN,
        ),
    ], spacing=4, expand=True)