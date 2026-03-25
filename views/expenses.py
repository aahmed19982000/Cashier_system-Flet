import flet as ft
from database.connection import SessionLocal
from database.models import Expenses
import constants as C
from decimal import Decimal
from datetime import datetime

def _clean(val, default=0.0):
    try:
        return float(str(val).replace(",", "").strip()) if val else default
    except:
        return default

def ExpensesView(page: ft.Page, current_user: dict):
    dlg = ft.AlertDialog(modal=True)

    def load_expenses(search="", start_date=None, end_date=None):
        db = SessionLocal()
        try:
            q = db.query(Expenses)
            if search:
                q = q.filter(Expenses.description.ilike(f"%{search}%"))
            if start_date:
                q = q.filter(Expenses.date >= start_date)
            if end_date:
                q = q.filter(Expenses.date <= end_date)

            expenses = q.order_by(Expenses.date.desc()).all()
            return [{
                "id": e.id,
                "description": e.description,
                "amount": float(e.amount or 0),
                "date": e.date,
            } for e in expenses]
        finally:
            db.close()

    def load_stats():
        db = SessionLocal()
        try:
            today = datetime.now().date()
            this_month = today.replace(day=1)

            total_expenses = db.query(Expenses).count()
            total_amount = db.query(Expenses).all()
            total_amount = sum(float(e.amount or 0) for e in total_amount)

            monthly_expenses = db.query(Expenses).filter(
                Expenses.date >= this_month
            ).all()
            monthly_amount = sum(float(e.amount or 0) for e in monthly_expenses)

            today_expenses = db.query(Expenses).filter(
                Expenses.date == today
            ).all()
            today_amount = sum(float(e.amount or 0) for e in today_expenses)

            return total_expenses, total_amount, len(monthly_expenses), monthly_amount, len(today_expenses), today_amount
        finally:
            db.close()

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
                ft.Text(subtitle, size=C.TEXT_XS, color=C.TEXT_HINT) if subtitle else ft.Container(height=0),
            ], spacing=6),
            bgcolor=C.BG_CARD, border_radius=C.RADIUS_LG,
            padding=C.PADDING_MD, border=ft.border.all(1, C.BORDER_COLOR), expand=True,
        )

    def build_expense_row(expense, on_refresh):
        return ft.Container(
            content=ft.Row([
                ft.Column([
                    ft.Text(expense["description"], weight="bold", size=C.TEXT_MD,
                            color=C.TEXT_PRIMARY),
                    ft.Text(f"#{expense['id']}", size=C.TEXT_XS, color=C.TEXT_HINT),
                ], expand=2, spacing=2),
                ft.Text(f"{expense['amount']:.2f} {C.CURRENCY}",
                        size=C.TEXT_MD, weight="bold", color=C.COLOR_ERROR,
                        expand=1, text_align=ft.TextAlign.CENTER),
                ft.Text(expense["date"].strftime("%Y-%m-%d"),
                        size=C.TEXT_SM, color=C.TEXT_SECONDARY,
                        expand=1, text_align=ft.TextAlign.CENTER),
                ft.Row([
                    ft.IconButton(ft.Icons.EDIT_OUTLINED, icon_color=C.COLOR_INFO,
                                  tooltip="تعديل",
                                  on_click=lambda e, ex=expense: open_expense_dialog(ex, on_refresh)),
                    ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_color=C.COLOR_ERROR,
                                  tooltip="حذف",
                                  on_click=lambda e, ex=expense: confirm_delete(ex, on_refresh)),
                ], spacing=0),
            ], vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=8),
            padding=ft.padding.symmetric(horizontal=16, vertical=10),
            border=ft.border.all(1, C.BORDER_COLOR),
            border_radius=C.RADIUS_MD, bgcolor=C.BG_CARD,
        )

    def open_expense_dialog(expense=None, on_refresh=None):
        is_edit = expense is not None

        txt_description = ft.TextField(
            label="وصف المصروف", value=expense["description"] if is_edit else "",
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
        )

        txt_amount = ft.TextField(
            label="المبلغ", value=f"{expense['amount']:.2f}" if is_edit else "",
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
            keyboard_type=ft.KeyboardType.NUMBER,
        )

        txt_date = ft.TextField(
            label="التاريخ (YYYY-MM-DD)",
            value=expense["date"].strftime("%Y-%m-%d") if is_edit else datetime.now().strftime("%Y-%m-%d"),
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
        )

        lbl_err = ft.Text("", color=C.COLOR_ERROR, size=C.TEXT_SM)

        def save(e):
            if not txt_description.value.strip():
                lbl_err.value = "⚠ الوصف مطلوب"; page.update(); return
            if not txt_amount.value.strip():
                lbl_err.value = "⚠ المبلغ مطلوب"; page.update(); return

            try:
                amount = Decimal(str(_clean(txt_amount.value)))
                if amount <= 0:
                    lbl_err.value = "⚠ المبلغ يجب أن يكون أكبر من صفر"; page.update(); return
            except:
                lbl_err.value = "⚠ مبلغ غير صحيح"; page.update(); return

            try:
                date_obj = datetime.strptime(txt_date.value.strip(), "%Y-%m-%d").date()
            except:
                lbl_err.value = "⚠ صيغة التاريخ غير صحيحة (يجب أن تكون YYYY-MM-DD)"; page.update(); return

            db = SessionLocal()
            try:
                if is_edit:
                    exp = db.query(Expenses).filter(Expenses.id == expense["id"]).first()
                    exp.description = txt_description.value.strip()
                    exp.amount = amount
                    exp.date = date_obj
                else:
                    exp = Expenses(
                        description=txt_description.value.strip(),
                        amount=amount,
                        date=date_obj,
                    )
                    db.add(exp)
                db.commit()
            except Exception as ex:
                lbl_err.value = f"خطأ: {str(ex)}"; page.update(); db.rollback(); return
            finally:
                db.close()

            dlg.open = False
            if on_refresh:
                on_refresh()

        def cancel(e):
            dlg.open = False
            page.update()

        dlg.bgcolor = C.BG_CARD
        dlg.title = ft.Text("تعديل مصروف" if is_edit else "إضافة مصروف جديد",
                           weight="bold", color=C.TEXT_PRIMARY, font_family=C.FONT_BOLD)
        dlg.content = ft.Container(width=400, padding=10,
            content=ft.Column([
                txt_description, txt_amount, txt_date, lbl_err,
            ], spacing=10))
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

    def confirm_delete(expense, on_refresh):
        def do_delete(e):
            db = SessionLocal()
            try:
                exp = db.query(Expenses).filter(Expenses.id == expense["id"]).first()
                if exp:
                    db.delete(exp); db.commit()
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
            content=ft.Text(f"هل تريد حذف '{expense['description']}'؟\nلا يمكن التراجع.",
                            color=C.TEXT_SECONDARY),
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

    # ========== عناصر الواجهة ==========
    search_field = ft.TextField(
        hint_text="🔍 بحث في الوصف...",
        border_radius=C.RADIUS_MD, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
        hint_style=ft.TextStyle(color=C.TEXT_HINT),
        border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
        prefix_icon=ft.Icons.SEARCH, expand=True,
    )

    expenses_list = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)
    stats_row = ft.Row(spacing=12)

    def refresh(e=None):
        total_count, total_amount, monthly_count, monthly_amount, today_count, today_amount = load_stats()
        stats_row.controls = [
            stat_card("إجمالي المصروفات", total_count,
                      ft.Icons.RECEIPT_LONG, C.COLOR_ERROR),
            stat_card("المبلغ الإجمالي", f"{total_amount:,.0f} {C.CURRENCY}",
                      ft.Icons.ACCOUNT_BALANCE_WALLET, C.COLOR_ERROR),
            stat_card("مصروفات الشهر", f"{monthly_amount:,.0f} {C.CURRENCY}",
                      ft.Icons.CALENDAR_MONTH, C.COLOR_WARNING),
            stat_card("مصروفات اليوم", f"{today_amount:,.0f} {C.CURRENCY}",
                      ft.Icons.TODAY, C.COLOR_INFO),
        ]

        expenses = load_expenses(search=search_field.value or "")
        expenses_list.controls.clear()
        if not expenses:
            expenses_list.controls.append(
                ft.Container(
                    content=ft.Column([
                        ft.Icon(ft.Icons.INBOX, size=60, color=C.TEXT_HINT),
                        ft.Text("لا توجد مصروفات", color=C.TEXT_HINT, size=C.TEXT_LG),
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                    alignment=ft.Alignment(0, 0), padding=40,
                )
            )
        else:
            for exp in expenses:
                expenses_list.controls.append(build_expense_row(exp, refresh))
        page.update()

    search_field.on_change = refresh
    refresh()

    table_header = ft.Container(
        content=ft.Row([
            ft.Text("الوصف", expand=2, weight="bold",
                    color=C.TEXT_SECONDARY, size=C.TEXT_SM),
            ft.Text("المبلغ", expand=1, weight="bold",
                    color=C.TEXT_SECONDARY, size=C.TEXT_SM,
                    text_align=ft.TextAlign.CENTER),
            ft.Text("التاريخ", expand=1, weight="bold",
                    color=C.TEXT_SECONDARY, size=C.TEXT_SM,
                    text_align=ft.TextAlign.CENTER),
            ft.Container(width=80),
        ], spacing=8),
        padding=ft.padding.symmetric(horizontal=16, vertical=8),
        bgcolor=C.BG_SIDEBAR,
        border_radius=ft.border_radius.only(
            top_left=C.RADIUS_MD, top_right=C.RADIUS_MD),
    )

    return ft.Column([
        ft.Row([
            ft.Column([
                ft.Text("إدارة المصروفات", size=C.TEXT_XL, weight="bold",
                        color=C.TEXT_PRIMARY, font_family=C.FONT_BOLD),
                ft.Text("تسجيل وتتبع جميع المصروفات",
                        size=C.TEXT_SM, color=C.TEXT_SECONDARY),
            ], expand=True),
            ft.FilledButton("➕ إضافة مصروف", icon=ft.Icons.ADD,
                            on_click=lambda e: open_expense_dialog(None, refresh),
                            style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN)),
        ]),
        ft.Divider(height=16, color="transparent"),
        stats_row,
        ft.Divider(height=16, color="transparent"),
        search_field,
        ft.Divider(height=8, color="transparent"),
        table_header,
        ft.Container(
            content=expenses_list, expand=True,
            border=ft.border.all(1, C.BORDER_COLOR),
            border_radius=ft.border_radius.only(
                bottom_left=C.RADIUS_MD, bottom_right=C.RADIUS_MD),
            padding=8, bgcolor=C.BG_MAIN,
        ),
    ], spacing=4, expand=True)
