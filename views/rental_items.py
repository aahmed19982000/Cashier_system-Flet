import flet as ft
from database.connection import SessionLocal
from database.models import RentalItem, InventoryItem, Rental_status_choices, RentalOrder, Customer, Size, Color
import constants as C
from sqlalchemy import func
import qrcode
import io
import base64
from decimal import Decimal

def _clean(val, default=0.0):
    try:
        return float(str(val).replace(",", "").strip()) if val else default
    except:
        return default

def RentalItemsView(page: ft.Page, current_user: dict):
    dlg = ft.AlertDialog(modal=True)

    def load_items(search="", status_id=None):
        db = SessionLocal()
        try:
            q = db.query(RentalItem)
            if search:
                inv_ids = [i.id for i in db.query(InventoryItem).filter(
                    InventoryItem.name.ilike(f"%{search}%")).all()]
                from sqlalchemy import or_
                q = q.filter(or_(RentalItem.uid.ilike(f"%{search}%"),
                                 RentalItem.item_id.in_(inv_ids)))

            sold_status = db.query(Rental_status_choices).filter(Rental_status_choices.status == "مباع").first()

            if status_id:
                # عرض حسب حالة محددة (بما في ذلك مباع إذا اخترت)
                q = q.filter(RentalItem.status_id == status_id)
            else:
                # العرض الافتراضي: استبعاد العناصر المباعة
                if sold_status:
                    q = q.filter(RentalItem.status_id != sold_status.id)

            items = q.order_by(RentalItem.id.desc()).all()
            result = []
            for ri in items:
                inv    = db.query(InventoryItem).filter(InventoryItem.id == ri.item_id).first() if ri.item_id else None
                status = db.query(Rental_status_choices).filter(Rental_status_choices.id == ri.status_id).first() if ri.status_id else None
                times_rented  = db.query(RentalOrder).filter(RentalOrder.rental_item_id == ri.id).count()
                total_revenue = db.query(func.sum(RentalOrder.total_price)).filter(RentalOrder.rental_item_id == ri.id).scalar() or 0
                result.append({
                    "id":            ri.id,
                    "uid":           ri.uid,
                    "item_name":     inv.name if inv else "—",
                    "item_id":       ri.item_id,
                    "rental_count":  ri.rental_count or 0,
                    "profit":        float(ri.profit or 0),
                    "status":        status.status if status else "—",
                    "status_id":     ri.status_id,
                    "times_rented":  times_rented,
                    "total_revenue": float(total_revenue),
                })
            return result
        finally:
            db.close()

    def load_stats():
        db = SessionLocal()
        try:
            sold_status = db.query(Rental_status_choices).filter(Rental_status_choices.status == "مباع").first()
            total_q = db.query(RentalItem)
            if sold_status:
                total_q = total_q.filter(RentalItem.status_id != sold_status.id)
            total = total_q.count()

            available = db.query(RentalItem).join(Rental_status_choices, RentalItem.status_id == Rental_status_choices.id).filter(Rental_status_choices.status == "متاح").count()
            rented = db.query(RentalItem).join(Rental_status_choices, RentalItem.status_id == Rental_status_choices.id).filter(Rental_status_choices.status.in_(["مؤجر", "محجوز"])).count()
            revenue = db.query(func.sum(RentalOrder.total_price)).scalar() or 0
            return total, available, rented, float(revenue)
        finally:
            db.close()

    def load_ref(model):
        db = SessionLocal()
        try:
            return db.query(model).all()
        finally:
            db.close()

    def get_status_color(status):
        return {"متاح": C.COLOR_SUCCESS, "محجوز": C.COLOR_INFO, "مؤجر": C.COLOR_WARNING,
                "تم الاستلام": "#9f7aea", "تالف": C.COLOR_ERROR, "مباع": C.COLOR_ERROR}.get(status, C.TEXT_HINT)

    def generate_qr(uid, item_name):
        qr = qrcode.QRCode(version=1, box_size=8, border=4,
                           error_correction=qrcode.constants.ERROR_CORRECT_M)
        qr.add_data(uid)
        qr.make(fit=True)
        img    = qr.make_image()
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        return base64.b64encode(buffer.getvalue()).decode()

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

    def build_item_card(item, on_refresh):
        status_color = get_status_color(item["status"])
        return ft.Container(
            content=ft.Column([
                # ── هيدر: الاسم + UID ──
                ft.Row([
                    ft.Container(
                        content=ft.Icon(ft.Icons.CHAIR, color="white", size=18),
                        bgcolor=status_color, border_radius=C.RADIUS_SM, padding=6,
                    ),
                    ft.Column([
                        ft.Text(item["item_name"], weight="bold", size=C.TEXT_XS,
                                color=C.TEXT_PRIMARY, overflow=ft.TextOverflow.ELLIPSIS,
                                max_lines=1),
                        ft.Text(item["uid"], color=C.ACCENT, size=9, weight="bold"),
                    ], expand=True, spacing=2),
                    ft.Container(
                        content=ft.Text(item["status"], color="white", size=9,
                                        weight="bold"),
                        bgcolor=status_color, border_radius=20,
                        padding=ft.padding.symmetric(horizontal=6, vertical=2),
                    ),
                ], spacing=6),

                # ── إحصائيات ──
                ft.Row([
                    ft.Column([
                        ft.Text(str(item["times_rented"]), size=C.TEXT_MD,
                                weight="bold", color=C.ACCENT),
                        ft.Text("إيجار", size=9, color=C.TEXT_HINT),
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, expand=True, spacing=1),
                    ft.VerticalDivider(width=1, color=C.DIVIDER_COLOR),
                    ft.Column([
                        ft.Text(f"{item['total_revenue']:,.0f}", size=C.TEXT_SM,
                                weight="bold", color=C.COLOR_SUCCESS),
                        ft.Text(C.CURRENCY, size=9, color=C.TEXT_HINT),
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, expand=True, spacing=1),
                ], spacing=0),

                ft.Divider(color=C.DIVIDER_COLOR, height=4),

                # ── أزرار تأجير واسترجاع ──
                ft.Row([
                    ft.Container(
                        content=ft.FilledButton(
                            "تأجير",
                            style=ft.ButtonStyle(
                                bgcolor=C.COLOR_SUCCESS if item["status"] == "متاح"
                                        else ft.Colors.with_opacity(0.2, C.TEXT_HINT),
                                color="white", padding=ft.padding.symmetric(horizontal=4),
                            ),
                            disabled=item["status"] != "متاح",
                            on_click=lambda e, i=item: open_rent_dialog(i, on_refresh),
                        ),
                        expand=True,
                    ),
                    ft.Container(
                        content=ft.FilledButton(
                            "استرجاع",
                            style=ft.ButtonStyle(
                                bgcolor=C.COLOR_INFO if item["status"] in ["مؤجر", "محجوز"]
                                        else ft.Colors.with_opacity(0.2, C.TEXT_HINT),
                                color="white", padding=ft.padding.symmetric(horizontal=4),
                            ),
                            disabled=item["status"] not in ["مؤجر", "محجوز"],
                            on_click=lambda e, i=item: open_return_dialog(i, on_refresh),
                        ),
                        expand=True,
                    ),
                ], spacing=4),

                # ── أزرار QR / تعديل / سجل / حذف ──
                ft.Row([
                    ft.IconButton(ft.Icons.QR_CODE_2, icon_color=C.ACCENT,
                                  tooltip="QR", icon_size=18,
                                  on_click=lambda e, i=item: show_qr_dialog(i)),
                    ft.IconButton(ft.Icons.EDIT_OUTLINED, icon_color=C.COLOR_INFO,
                                  tooltip="تعديل", icon_size=18,
                                  on_click=lambda e, i=item: open_edit_dialog(i, on_refresh)),
                    ft.IconButton(ft.Icons.HISTORY, icon_color=C.COLOR_WARNING,
                                  tooltip="السجل", icon_size=18,
                                  on_click=lambda e, i=item: show_history_dialog(i)),
                    ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_color=C.COLOR_ERROR,
                                  tooltip="حذف", icon_size=18,
                                  on_click=lambda e, i=item: confirm_delete(i, on_refresh)),
                ], spacing=0, alignment=ft.MainAxisAlignment.CENTER, tight=True),

            ], spacing=4),
            bgcolor=C.BG_CARD, border_radius=C.RADIUS_LG,
            border=ft.border.all(1, C.BORDER_COLOR),
            padding=ft.padding.all(10),
        )

    def show_qr_dialog(item):
        try:
            qr_b64 = generate_qr(item["uid"], item["item_name"])
            qr_img = ft.Image(src_base64=qr_b64, width=200, height=200, fit=ft.ImageFit.CONTAIN)
        except Exception as qr_err:
            qr_img = ft.Container(
                content=ft.Text(f"خطأ: {str(qr_err)}", color=C.COLOR_ERROR,
                                text_align=ft.TextAlign.CENTER, size=11),
                width=200, height=200, alignment=ft.Alignment(0, 0),
            )

        def show_print_snack():
            snack = ft.SnackBar(content=ft.Text("🖨 Ctrl+P للطباعة", color="white"),
                                bgcolor=C.COLOR_INFO, duration=3000)
            page.overlay.append(snack); snack.open = True; page.update()

        def close(e):
            qr_dlg.open = False; page.update()

        qr_dlg = ft.AlertDialog(
            modal=True, bgcolor=C.BG_CARD,
            title=ft.Row([ft.Icon(ft.Icons.QR_CODE_2, color=C.ACCENT),
                          ft.Text(f"QR Code — {item['uid']}", weight="bold", color=C.TEXT_PRIMARY)]),
            content=ft.Container(width=340, padding=20,
                content=ft.Column([
                    ft.Container(content=qr_img, alignment=ft.Alignment(0,0),
                                 bgcolor=C.BG_MAIN, border_radius=C.RADIUS_MD, padding=16),
                    ft.Divider(color=C.DIVIDER_COLOR),
                    ft.Column([
                        ft.Text(item["item_name"], weight="bold", color=C.TEXT_PRIMARY,
                                size=C.TEXT_MD, text_align=ft.TextAlign.CENTER),
                        ft.Text(item["uid"], color=C.ACCENT, size=C.TEXT_LG, weight="bold",
                                text_align=ft.TextAlign.CENTER, font_family=C.FONT_BOLD),
                        ft.Text(f"أُجِّرت {item['times_rented']} مرة", color=C.TEXT_HINT,
                                size=C.TEXT_SM, text_align=ft.TextAlign.CENTER),
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4),
                ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=8),
            ),
            actions=[
                ft.FilledButton("🖨 طباعة", icon=ft.Icons.PRINT,
                                style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN),
                                on_click=lambda e: show_print_snack()),
                ft.TextButton("إغلاق", on_click=close,
                              style=ft.ButtonStyle(color=C.TEXT_SECONDARY)),
            ],
        )
        qr_dlg.open = True; page.overlay.append(qr_dlg); page.update()

    def open_add_dialog(on_refresh):
        inv_items = load_ref(InventoryItem)
        statuses  = load_ref(Rental_status_choices)

        active_status_ids = [s.id for s in statuses if s.status in ["متاح", "محجوز", "مؤجر"]]

        all_inv_options = []
        db = SessionLocal()
        try:
            for i in inv_items:
                total_qty = float(i.quantity or 0)
                if total_qty <= 0:
                    continue
                if active_status_ids:
                    rented_count = db.query(RentalItem).filter(
                        RentalItem.item_id == i.id,
                        RentalItem.status_id.in_(active_status_ids)
                    ).count()
                else:
                    rented_count = 0

                available_qty = max(0.0, total_qty - float(rented_count))
                if available_qty <= 0:
                    continue

                all_inv_options.append({
                    "id": str(i.id),
                    "label": f"{'✅ إيجار' if i.is_rental else '📦'} | {i.name} | متاح: {available_qty:.0f}",
                    "is_rental": i.is_rental,
                    "available": available_qty,
                })
        finally:
            db.close()
        selected_item = {"id": None}

        search_inv   = ft.TextField(hint_text="🔍 ابحث عن صنف...",
                                     border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT,
                                     color=C.TEXT_PRIMARY,
                                     hint_style=ft.TextStyle(color=C.TEXT_HINT),
                                     border_color=C.BORDER_COLOR,
                                     focused_border_color=C.PRIMARY,
                                     prefix_icon=ft.Icons.SEARCH)
        lbl_selected = ft.Text("", size=C.TEXT_SM, color=C.ACCENT, weight="bold")
        results_col  = ft.Column(spacing=4, scroll=ft.ScrollMode.AUTO)

        def on_search(e):
            q = search_inv.value.strip().lower()
            results_col.controls.clear()
            filtered = ([o for o in all_inv_options if q in o["label"].lower()] if q
                        else sorted(all_inv_options, key=lambda x: not x.get("is_rental")))
            for opt in filtered[:8]:
                is_r = opt.get("is_rental", False)
                def make_select(o=opt):
                    def select(e):
                        selected_item["id"] = o["id"]
                        lbl_selected.value  = f"✅ {o['label']}"
                        results_col.controls.clear()
                        update_available()
                        page.update()
                    return select
                results_col.controls.append(
                    ft.Container(
                        content=ft.Row([
                            ft.Container(
                                content=ft.Text("إيجار" if is_r else "بيع",
                                                color="white", size=9, weight="bold"),
                                bgcolor=C.COLOR_SUCCESS if is_r else C.COLOR_INFO,
                                border_radius=20,
                                padding=ft.padding.symmetric(horizontal=6, vertical=2),
                            ),
                            ft.Text(opt["label"].split(" | ")[1], size=C.TEXT_SM,
                                    color=C.TEXT_PRIMARY, expand=True,
                                    overflow=ft.TextOverflow.ELLIPSIS),
                            ft.Text(opt["label"].split("متاح: ")[-1],
                                    size=C.TEXT_XS, color=C.TEXT_HINT),
                        ], spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                        padding=ft.padding.symmetric(horizontal=10, vertical=8),
                        border_radius=C.RADIUS_SM,
                        bgcolor=ft.Colors.with_opacity(0.1, C.COLOR_SUCCESS) if is_r else C.BG_CARD,
                        border=ft.border.all(1, C.COLOR_SUCCESS if is_r else C.BORDER_COLOR),
                        on_click=make_select(), ink=True,
                    )
                )
            page.update()

        search_inv.on_change = on_search
        search_inv.on_focus  = on_search

        dd_status = ft.Dropdown(
            label="الحالة الابتدائية", border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT,
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            value=str(statuses[0].id) if statuses else None,
            options=[ft.dropdown.Option(str(s.id), s.status) for s in statuses],
        )
        txt_quantity = ft.TextField(
            label="عدد القطع المراد إضافتها", value="1",
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        lbl_available = ft.Text("", size=C.TEXT_SM, color=C.TEXT_HINT)
        lbl_err = ft.Text("", color=C.COLOR_ERROR, size=C.TEXT_SM)

        def update_available():
            if selected_item["id"]:
                db = SessionLocal()
                try:
                    inv = db.query(InventoryItem).filter(InventoryItem.id == int(selected_item["id"])).first()
                    if inv:
                        active_status_ids = [s.id for s in statuses if s.status in ["متاح", "محجوز", "مؤجر"]]
                        rented_count = db.query(RentalItem).filter(
                            RentalItem.item_id == inv.id,
                            RentalItem.status_id.in_(active_status_ids)
                        ).count() if active_status_ids else 0
                        available = max(0.0, float(inv.quantity or 0) - float(rented_count))
                        lbl_available.value = f"متاح: {available:.0f} قطعة"
                        txt_quantity.value = "1"
                    else:
                        lbl_available.value = ""
                finally:
                    db.close()
            else:
                lbl_available.value = ""
            page.update()

        def set_all(e):
            if selected_item["id"]:
                db = SessionLocal()
                try:
                    inv = db.query(InventoryItem).filter(InventoryItem.id == int(selected_item["id"])).first()
                    if inv:
                        active_status_ids = [s.id for s in statuses if s.status in ["متاح", "محجوز", "مؤجر"]]
                        rented_count = db.query(RentalItem).filter(
                            RentalItem.item_id == inv.id,
                            RentalItem.status_id.in_(active_status_ids)
                        ).count() if active_status_ids else 0
                        available = int(max(0.0, float(inv.quantity or 0) - float(rented_count)))
                        txt_quantity.value = str(available)
                finally:
                    db.close()
            page.update()

        def save(e):
            if not selected_item["id"]:
                lbl_err.value = "⚠ اختر صنفاً من المخزون"; page.update(); return
            try:
                qty_to_add = int(txt_quantity.value.strip())
                if qty_to_add <= 0:
                    lbl_err.value = "⚠ العدد يجب أن يكون أكبر من صفر"; page.update(); return
            except ValueError:
                lbl_err.value = "⚠ أدخل رقماً صحيحاً للعدد"; page.update(); return

            db = SessionLocal()
            try:
                inv_id = int(selected_item["id"])
                inv = db.query(InventoryItem).filter(InventoryItem.id == inv_id).with_for_update().first()
                if not inv:
                    lbl_err.value = "⚠ الصنف غير موجود"; page.update(); db.rollback(); return

                active_status_ids = [s.id for s in statuses if s.status in ["متاح", "محجوز", "مؤجر"]]
                rented_count = db.query(RentalItem).filter(
                    RentalItem.item_id == inv.id,
                    RentalItem.status_id.in_(active_status_ids)
                ).count() if active_status_ids else 0

                available = max(0.0, float(inv.quantity or 0) - float(rented_count))
                if qty_to_add > available:
                    lbl_err.value = f"⚠ لا يمكن إضافة {qty_to_add} قطعة، متاح فقط {available:.0f}"; page.update(); db.rollback(); return

                added_items = []
                for _ in range(qty_to_add):
                    new_item = RentalItem(item_id=inv_id,
                                          status_id=int(dd_status.value) if dd_status.value else None,
                                          rental_count=0, profit=0)
                    db.add(new_item)
                    added_items.append(new_item)

                inv.is_rental = True
                db.commit()

                # refresh للحصول على UIDs
                for item in added_items:
                    db.refresh(item)

                first_uid = added_items[0].uid if added_items else ""
                item_name = inv.name

            except Exception as ex:
                lbl_err.value = f"خطأ: {str(ex)}"; page.update(); db.rollback(); return
            finally:
                db.close()

            dlg.open = False; on_refresh()

            if qty_to_add == 1:
                show_qr_dialog({"uid": first_uid, "item_name": item_name,
                                "times_rented": 0, "total_revenue": 0})
            else:
                # إشعار بإضافة متعددة
                snack = ft.SnackBar(content=ft.Text(f"✅ تم إضافة {qty_to_add} قطعة من '{item_name}'",
                                                    color="white"),
                                    bgcolor=C.COLOR_SUCCESS, duration=3000)
                page.overlay.append(snack); snack.open = True; page.update()

        def cancel(e):
            dlg.open = False; page.update()

        dlg.bgcolor = C.BG_CARD
        dlg.title   = ft.Text("➕ إضافة بدل للإيجار", weight="bold",
                               color=C.TEXT_PRIMARY, font_family=C.FONT_BOLD)
        dlg.content = ft.Container(width=420, padding=10,
            content=ft.Column([
                ft.Container(
                    content=ft.Row([ft.Icon(ft.Icons.INFO_OUTLINE, color=C.COLOR_INFO, size=16),
                                    ft.Text("سيتم توليد كود UID فريد لكل قطعة تلقائياً",
                                            size=C.TEXT_SM, color=C.TEXT_SECONDARY)], spacing=8),
                    bgcolor=ft.Colors.with_opacity(0.1, C.COLOR_INFO),
                    border_radius=C.RADIUS_SM, padding=10,
                ),
                search_inv,
                ft.Container(content=results_col, height=160),
                lbl_selected,
                lbl_available,
                ft.Row([
                    txt_quantity,
                    ft.FilledButton("إضافة الكل", icon=ft.Icons.ADD, on_click=set_all,
                                    style=ft.ButtonStyle(bgcolor=C.COLOR_INFO, color="white")),
                ], spacing=8),
                dd_status, lbl_err,
            ], spacing=10),
        )
        dlg.actions = [
            ft.FilledButton("حفظ وإضافة", icon=ft.Icons.SAVE, on_click=save,
                            style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN)),
            ft.TextButton("إلغاء", on_click=cancel,
                          style=ft.ButtonStyle(color=C.TEXT_SECONDARY)),
        ]
        dlg.open = True
        if dlg not in page.overlay:
            page.overlay.append(dlg)
        page.update()

    def open_edit_dialog(item, on_refresh):
        statuses  = load_ref(Rental_status_choices)
        dd_status = ft.Dropdown(
            label="الحالة الجديدة", border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT,
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            value=str(item["status_id"]) if item["status_id"] else None,
            options=[ft.dropdown.Option(str(s.id), s.status) for s in statuses],
        )
        lbl_err = ft.Text("", color=C.COLOR_ERROR, size=C.TEXT_SM)

        def save(e):
            db = SessionLocal()
            try:
                ri = db.query(RentalItem).filter(RentalItem.id == item["id"]).first()
                ri.status_id = int(dd_status.value) if dd_status.value else ri.status_id
                db.commit()
            except Exception as ex:
                lbl_err.value = f"خطأ: {str(ex)}"; page.update(); db.rollback(); return
            finally:
                db.close()
            edit_dlg.open = False; on_refresh()

        def cancel(e):
            edit_dlg.open = False; page.update()

        edit_dlg = ft.AlertDialog(
            modal=True, bgcolor=C.BG_CARD,
            title=ft.Text(f"تعديل حالة — {item['uid']}", weight="bold", color=C.TEXT_PRIMARY),
            content=ft.Container(width=360, padding=10,
                content=ft.Column([ft.Text(item["item_name"], size=C.TEXT_MD,
                                           color=C.TEXT_SECONDARY), dd_status, lbl_err], spacing=10)),
            actions=[
                ft.FilledButton("حفظ", icon=ft.Icons.SAVE, on_click=save,
                                style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN)),
                ft.TextButton("إلغاء", on_click=cancel,
                              style=ft.ButtonStyle(color=C.TEXT_SECONDARY)),
            ],
        )
        edit_dlg.open = True; page.overlay.append(edit_dlg); page.update()

    def show_history_dialog(item):
        db = SessionLocal()
        try:
            orders = db.query(RentalOrder).filter(
                RentalOrder.rental_item_id == item["id"]
            ).order_by(RentalOrder.rental_date.desc()).all()
            history = []
            for o in orders:
                c = db.query(Customer).filter(Customer.id == o.customer_id).first() if o.customer_id else None
                history.append({
                    "id": o.id, "customer": c.name if c else "—",
                    "rental_date": str(o.rental_date), "return_date": str(o.return_date),
                    "total": float(o.total_price or 0), "penalty": float(o.late_damage_penalty or 0),
                })
        finally:
            db.close()

        def close(e):
            hist_dlg.open = False; page.update()

        hist_dlg = ft.AlertDialog(
            modal=True, bgcolor=C.BG_CARD,
            title=ft.Row([
                ft.Icon(ft.Icons.HISTORY, color=C.COLOR_INFO),
                ft.Text(f"سجل إيجارات — {item['uid']}", weight="bold", color=C.TEXT_PRIMARY),
                ft.Container(expand=True),
                ft.Container(
                    content=ft.Text(f"إجمالي: {item['total_revenue']:,.0f} {C.CURRENCY}",
                                    color="white", size=C.TEXT_SM, weight="bold"),
                    bgcolor=C.ACCENT, border_radius=C.RADIUS_SM,
                    padding=ft.padding.symmetric(horizontal=10, vertical=4),
                ),
            ]),
            content=ft.Container(width=560, height=400, padding=10,
                content=ft.Column(
                    [ft.Container(
                        content=ft.Row([
                            ft.Text(f"#{h['id']}", width=40, size=C.TEXT_SM, color=C.TEXT_HINT),
                            ft.Text(h["customer"], expand=True, size=C.TEXT_SM,
                                    color=C.TEXT_PRIMARY, weight="bold",
                                    overflow=ft.TextOverflow.ELLIPSIS),
                            ft.Text(h["rental_date"], width=90, size=C.TEXT_XS, color=C.TEXT_HINT),
                            ft.Text(h["return_date"], width=90, size=C.TEXT_XS, color=C.TEXT_HINT),
                            ft.Text(f"{h['total']:,.0f} {C.CURRENCY}", width=90,
                                    size=C.TEXT_SM, color=C.ACCENT, weight="bold"),
                            ft.Text(f"+{h['penalty']:,.0f}" if h["penalty"] > 0 else "—",
                                    width=60, size=C.TEXT_XS, color=C.COLOR_ERROR),
                        ], spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                        padding=ft.padding.symmetric(horizontal=12, vertical=10),
                        border=ft.border.all(1, C.BORDER_COLOR),
                        border_radius=C.RADIUS_SM, bgcolor=C.BG_CARD,
                    ) for h in history] if history else [
                        ft.Container(
                            content=ft.Column([
                                ft.Icon(ft.Icons.INBOX, size=50, color=C.TEXT_HINT),
                                ft.Text("لم تُؤجَّر هذه البدلة بعد", color=C.TEXT_HINT),
                            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                            alignment=ft.Alignment(0, 0), padding=40,
                        )
                    ],
                    spacing=6, scroll=ft.ScrollMode.AUTO,
                ),
            ),
            actions=[ft.TextButton("إغلاق", on_click=close,
                                   style=ft.ButtonStyle(color=C.TEXT_SECONDARY))],
        )
        hist_dlg.open = True; page.overlay.append(hist_dlg); page.update()

    def open_rent_dialog(item, on_refresh):
        sizes    = load_ref(Size)
        colors   = load_ref(Color)
        statuses = load_ref(Rental_status_choices)

        def tf(label, value="", icon=None, kb=ft.KeyboardType.TEXT, hint="", read_only=False):
            return ft.TextField(
                label=label, value=value, border_radius=C.RADIUS_SM,
                prefix_icon=icon, keyboard_type=kb,
                hint_text=hint, hint_style=ft.TextStyle(color=C.TEXT_HINT),
                bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
                label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
                border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
                read_only=read_only,
            )

        def mkdd(label, options, value=None):
            return ft.Dropdown(
                label=label, value=value, border_radius=C.RADIUS_SM,
                bgcolor=C.BG_INPUT, border_color=C.BORDER_COLOR,
                focused_border_color=C.PRIMARY,
                label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
                options=options,
            )

        customer_id_state = {"id": None}

        # ── جلب بيانات البدلة مباشرة من البطاقة ──
        db_init = SessionLocal()
        try:
            inv_linked = db_init.query(InventoryItem).filter(
                InventoryItem.id == item["item_id"]
            ).first() if item.get("item_id") else None

            init_size_id   = str(inv_linked.size_id)  if inv_linked and inv_linked.size_id  else ""
            init_color_id  = str(inv_linked.color_id) if inv_linked and inv_linked.color_id else ""
            init_price     = str(float(inv_linked.unit_cost or 0)) if inv_linked else "0"
            init_size_name = ""
            init_color_name= ""
            if inv_linked and inv_linked.size_id:
                s = db_init.query(Size).filter(Size.id == inv_linked.size_id).first()
                init_size_name = s.name if s else ""
            if inv_linked and inv_linked.color_id:
                c = db_init.query(Color).filter(Color.id == inv_linked.color_id).first()
                init_color_name = c.name if c else ""
            rental_code_display = inv_linked.rental_code if inv_linked and inv_linked.rental_code else item["uid"]
            inv_qty = float(inv_linked.quantity or 0) if inv_linked else 0
        finally:
            db_init.close()

        # ── الحقول مُعبَّأة مسبقاً من البدلة ──
        dd_size  = mkdd("مقاس الجاكيت",
                        [ft.dropdown.Option("", "-- اختار --")] +
                        [ft.dropdown.Option(str(s.id), s.name) for s in sizes],
                        value=init_size_id)
        dd_color = mkdd("اللون",
                        [ft.dropdown.Option("", "-- اختار --")] +
                        [ft.dropdown.Option(str(c.id), c.name) for c in colors],
                        value=init_color_id)
        txt_price   = tf("قيمة الإيجار", value=init_price,
                         icon=ft.Icons.ATTACH_MONEY, kb=ft.KeyboardType.NUMBER)
        txt_deposit = tf("مبلغ التأمين", hint="0.00",
                         icon=ft.Icons.SECURITY, kb=ft.KeyboardType.NUMBER)

        # ── بطاقة معلومات البدلة (للعرض فقط — بدون بحث) ──
        item_info = ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Icon(ft.Icons.CHAIR, color=C.ACCENT, size=20),
                    ft.Text(item["item_name"], weight="bold",
                            color=C.TEXT_PRIMARY, size=C.TEXT_MD, expand=True),
                    ft.Container(
                        content=ft.Text(rental_code_display, color=C.ACCENT,
                                        size=12, weight="bold"),
                        bgcolor=ft.Colors.with_opacity(0.15, C.ACCENT), border_radius=20,
                        padding=ft.padding.symmetric(horizontal=8, vertical=2),
                    ),
                ], spacing=10),
                ft.Row([
                    ft.Container(
                        content=ft.Row([
                            ft.Icon(ft.Icons.STRAIGHTEN, size=12, color="white"),
                            ft.Text(f"المقاس: {init_size_name or 'غير محدد'}",
                                    size=C.TEXT_XS, color="white", weight="bold"),
                        ], spacing=4),
                        bgcolor=C.COLOR_INFO, border_radius=20,
                        padding=ft.padding.symmetric(horizontal=8, vertical=3),
                    ),
                    ft.Container(
                        content=ft.Row([
                            ft.Icon(ft.Icons.PALETTE, size=12, color="white"),
                            ft.Text(f"اللون: {init_color_name or 'غير محدد'}",
                                    size=C.TEXT_XS, color="white", weight="bold"),
                        ], spacing=4),
                        bgcolor=C.COLOR_WARNING, border_radius=20,
                        padding=ft.padding.symmetric(horizontal=8, vertical=3),
                    ),
                    ft.Text(f"متاح: {inv_qty:.0f} | سعر: {init_price} {C.CURRENCY}",
                            size=C.TEXT_XS, color=C.COLOR_SUCCESS, weight="bold"),
                ], spacing=8, wrap=True),
            ], spacing=8),
            bgcolor=ft.Colors.with_opacity(0.1, C.ACCENT),
            border_radius=C.RADIUS_SM, padding=12,
            border=ft.border.all(1, ft.Colors.with_opacity(0.3, C.ACCENT)),
        )

        txt_phone   = tf("رقم هاتف العميل", icon=ft.Icons.PHONE,
                         kb=ft.KeyboardType.PHONE, hint="أدخل الرقم ثم اضغط بحث")
        txt_cname   = tf("اسم العميل")
        lbl_cresult = ft.Text("", size=C.TEXT_SM)

        def search_customer(e):
            db = SessionLocal()
            try:
                c = db.query(Customer).filter(Customer.phone == txt_phone.value.strip()).first()
                if c:
                    customer_id_state["id"] = c.id
                    txt_cname.value         = c.name
                    lbl_cresult.value       = f"✅ {c.name}"
                    lbl_cresult.color       = C.COLOR_SUCCESS
                else:
                    customer_id_state["id"] = None
                    lbl_cresult.value       = "🆕 عميل جديد"
                    lbl_cresult.color       = C.COLOR_INFO
            finally:
                db.close()
            page.update()

        txt_pants = tf("مقاس البنطلون", hint="مثال: 52")

        from datetime import date
        today_str  = date.today().strftime("%Y-%m-%d")
        txt_rental = tf("تاريخ الخروج", value=today_str,
                         icon=ft.Icons.CALENDAR_TODAY, hint="YYYY-MM-DD")
        txt_return = tf("تاريخ العودة", hint="YYYY-MM-DD",
                         icon=ft.Icons.EVENT_AVAILABLE)

        default_status = next((str(s.id) for s in statuses if s.status in ["محجوز", "مؤجر"]),
                               str(statuses[0].id) if statuses else None)
        dd_status_rent = mkdd("حالة الطلب",
                              [ft.dropdown.Option(str(s.id), s.status) for s in statuses],
                              value=default_status)

        txt_notes = ft.TextField(
            label="ملاحظات التعديلات", hint_text="مقاسات تقصير...",
            hint_style=ft.TextStyle(color=C.TEXT_HINT),
            multiline=True, min_lines=2, max_lines=3,
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY), border_color=C.BORDER_COLOR,
        )
        lbl_err = ft.Text("", color=C.COLOR_ERROR, size=C.TEXT_SM)

        def save(e):
            if not txt_rental.value.strip() or not txt_return.value.strip():
                lbl_err.value = "⚠ التواريخ مطلوبة"; page.update(); return
            if not txt_price.value.strip():
                lbl_err.value = "⚠ قيمة الإيجار مطلوبة"; page.update(); return

            # التحقق من صيغة التاريخ
            from datetime import datetime
            from decimal import Decimal
            
            rental_date_str = txt_rental.value.strip()
            return_date_str = txt_return.value.strip()
            
            try:
                rental_date = datetime.strptime(rental_date_str, "%Y-%m-%d").date()
                return_date = datetime.strptime(return_date_str, "%Y-%m-%d").date()
            except ValueError as ve:
                lbl_err.value = f"⚠ صيغة التاريخ غير صحيحة (يجب أن يكون: YYYY-MM-DD)\nمثال: 2026-03-28"
                page.update()
                return

            db = SessionLocal()
            try:
                cust_id = customer_id_state["id"]
                if not cust_id:
                    name = txt_cname.value.strip(); phone = txt_phone.value.strip()
                    if name and phone:
                        c = Customer(name=name, phone=phone)
                        db.add(c); db.flush(); cust_id = c.id

                rent_item_id = item["id"]

                order = RentalOrder(
                    customer_id    = cust_id,
                    rental_item_id = rent_item_id,
                    rental_date    = rental_date,
                    return_date    = return_date,
                    size_id        = int(dd_size.value)       if dd_size.value       else None,
                    color_id       = int(dd_color.value)      if dd_color.value      else None,
                    pants_size     = txt_pants.value.strip()  or None,
                    total_price    = Decimal(str(_clean(txt_price.value))),
                    deposit_amount = Decimal(str(_clean(txt_deposit.value))),
                    status_id      = int(dd_status_rent.value) if dd_status_rent.value else None,
                    notes          = txt_notes.value.strip()  or None,
                )
                db.add(order)

                ri = db.query(RentalItem).filter(RentalItem.id == item["id"]).first()
                if ri and dd_status_rent.value:
                    ri.status_id    = int(dd_status_rent.value)
                    ri.rental_count = (ri.rental_count or 0) + 1
                db.commit()

                # إنشاء الفاتورة
                from utils.pdf_generator import generate_rental_invoice
                import os

                # احصل على أسماء المقاس واللون من القوائم
                size_name = ""
                color_name = ""
                if dd_size.value:
                    size_obj = db.query(Size).filter(Size.id == int(dd_size.value)).first()
                    size_name = size_obj.name if size_obj else ""
                if dd_color.value:
                    color_obj = db.query(Color).filter(Color.id == int(dd_color.value)).first()
                    color_name = color_obj.name if color_obj else ""

                order_data = {
                    "customer_name": txt_cname.value or "—",
                    "customer_phone": txt_phone.value,
                    "item_name": item["item_name"],
                    "uid": item["uid"],
                    "size": size_name,
                    "color": color_name,
                    "pants_size": txt_pants.value,
                    "rental_date": txt_rental.value,
                    "return_date": txt_return.value,
                    "total_price": float(order.total_price),
                    "deposit_amount": float(order.deposit_amount),
                    "penalty": 0.0,
                    "notes": txt_notes.value,
                }

                output_path = f"rental_invoice_{order.id}.pdf"
                try:
                    generate_rental_invoice(order_data, output_path)
                    # افتح الفاتورة إذا تم إنشاؤها بنجاح
                    if os.path.exists(output_path):
                        page.launch_url(f"file://{os.path.abspath(output_path)}")
                except Exception as pdf_err:
                    print(f"PDF generation warning: {pdf_err}")
                    # لا نرجع خطأ - الفاتورة ليست حرجة

            except Exception as ex:
                lbl_err.value = f"❌ خطأ: {str(ex)}"; page.update(); db.rollback(); return
            finally:
                db.close()

            rent_dlg.open = False; on_refresh()

        def cancel(e):
            rent_dlg.open = False; page.update()

        rent_dlg = ft.AlertDialog(
            modal=True, bgcolor=C.BG_CARD,
            title=ft.Text("تسجيل عملية تأجير", weight="bold",
                          color=C.TEXT_PRIMARY, font_family=C.FONT_BOLD),
            content=ft.Container(width=520, padding=10,
                content=ft.Column([
                    item_info,
                    ft.Divider(color=C.DIVIDER_COLOR),
                    ft.Text("👤 العميل", weight="bold", color=C.TEXT_SECONDARY, size=C.TEXT_SM),
                    ft.Row([ft.Container(txt_phone, expand=True),
                            ft.FilledButton("بحث", icon=ft.Icons.SEARCH,
                                            style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN),
                                            on_click=search_customer)],
                           spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    ft.Row([lbl_cresult, txt_cname], spacing=8),
                    ft.Divider(color=C.DIVIDER_COLOR),
                    ft.Text("📐 المقاسات", weight="bold", color=C.TEXT_SECONDARY, size=C.TEXT_SM),
                    ft.Row([dd_size, dd_color], spacing=10),
                    txt_pants,
                    ft.Divider(color=C.DIVIDER_COLOR),
                    ft.Text("📅 التواريخ", weight="bold", color=C.TEXT_SECONDARY, size=C.TEXT_SM),
                    ft.Row([txt_rental, txt_return], spacing=10),
                    ft.Divider(color=C.DIVIDER_COLOR),
                    ft.Text("💰 المالية", weight="bold", color=C.TEXT_SECONDARY, size=C.TEXT_SM),
                    ft.Row([txt_price, txt_deposit], spacing=10),
                    ft.Divider(color=C.DIVIDER_COLOR),
                    dd_status_rent, txt_notes, lbl_err,
                ], spacing=10, scroll=ft.ScrollMode.AUTO),
            ),
            actions=[
                ft.Container(
                    content=ft.FilledButton("تنفيذ العملية وحفظ", icon=ft.Icons.SAVE,
                                            on_click=save,
                                            style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN)),
                    expand=True,
                ),
                ft.TextButton("إلغاء", on_click=cancel,
                              style=ft.ButtonStyle(color=C.TEXT_SECONDARY)),
            ],
        )
        rent_dlg.open = True; page.overlay.append(rent_dlg); page.update()

    def open_return_dialog(item, on_refresh):
        statuses = load_ref(Rental_status_choices)

        # جلب آخر طلب إيجار نشط لهذه البدلة
        db = SessionLocal()
        try:
            from database.models import Customer
            active_order = db.query(RentalOrder).filter(
                RentalOrder.rental_item_id == item["id"]
            ).order_by(RentalOrder.id.desc()).first()

            order_info = {}
            if active_order:
                c = db.query(Customer).filter(Customer.id == active_order.customer_id).first() if active_order.customer_id else None
                order_info = {
                    "id":           active_order.id,
                    "customer":     c.name if c else "—",
                    "rental_date":  str(active_order.rental_date),
                    "return_date":  str(active_order.return_date),
                    "total":        float(active_order.total_price or 0),
                    "deposit":      float(active_order.deposit_amount or 0),
                    "penalty":      float(active_order.late_damage_penalty or 0),
                }
        finally:
            db.close()

        from datetime import date
        today      = date.today()
        is_late    = (active_order and active_order.return_date < today)
        days_late  = (today - active_order.return_date).days if is_late else 0

        # حقل الغرامة
        txt_penalty = ft.TextField(
            label="غرامة تأخير/تلف (اختياري)",
            value=str(order_info.get("penalty", 0)) if order_info.get("penalty", 0) > 0 else "",
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
            prefix_icon=ft.Icons.REPORT, keyboard_type=ft.KeyboardType.NUMBER,
            hint_text="0.00",
        )

        # الحالة الجديدة بعد الاسترجاع
        dd_new_status = ft.Dropdown(
            label="حالة البدلة بعد الاسترجاع",
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT,
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            value=next((str(s.id) for s in statuses if s.status == "متاح"), None),
            options=[ft.dropdown.Option(str(s.id), s.status) for s in statuses],
        )

        lbl_err = ft.Text("", color=C.COLOR_ERROR, size=C.TEXT_SM)

        def confirm_return(e):
            db = SessionLocal()
            try:
                from decimal import Decimal

                # 1. تحديث طلب الإيجار
                if active_order:
                    o = db.query(RentalOrder).filter(RentalOrder.id == active_order.id).first()
                    if o:
                        o.actual_return_date = today
                        # تحديث الغرامة إذا أُدخلت
                        new_penalty = Decimal(str(_clean(txt_penalty.value)))
                        if new_penalty != (o.late_damage_penalty or 0):
                            diff = new_penalty - (o.late_damage_penalty or Decimal("0"))
                            o.total_price = (o.total_price or Decimal("0")) + diff
                        o.late_damage_penalty = new_penalty
                        # تحديث حالة الطلب → تم الاستلام
                        received_status = next(
                            (s for s in statuses if s.status == "تم الاستلام"), None)
                        if received_status:
                            o.status_id = received_status.id
                        # حذف التأمين
                        o.deposit_amount = Decimal("0.00")

                # 2. تحديث حالة البدلة → متاح
                ri = db.query(RentalItem).filter(RentalItem.id == item["id"]).first()
                if ri:
                    ri.status_id = int(dd_new_status.value) if dd_new_status.value else ri.status_id
                    ri.profit    = (ri.profit or Decimal("0")) + Decimal(str(order_info.get("total", 0)))

                # 3. لا نحتاج لتحديث الكمية عند الاسترجاع لأننا لم نقللها عند الإيجار

                db.commit()
            except Exception as ex:
                lbl_err.value = f"خطأ: {str(ex)}"
                page.update(); db.rollback(); return
            finally:
                db.close()

            ret_dlg.open = False
            on_refresh()

        def cancel(e):
            ret_dlg.open = False; page.update()

        # محتوى النافذة
        late_warning = ft.Container(
            visible=is_late,
            content=ft.Row([
                ft.Icon(ft.Icons.WARNING_AMBER, color=C.COLOR_ERROR, size=18),
                ft.Text(f"⚠ متأخر {days_late} يوم عن موعد الإرجاع ({order_info.get('return_date', '')})",
                        color=C.COLOR_ERROR, weight="bold", size=C.TEXT_SM),
            ], spacing=8),
            bgcolor=ft.Colors.with_opacity(0.1, C.COLOR_ERROR),
            border_radius=C.RADIUS_SM, padding=10,
        )

        order_summary = ft.Container(
            visible=bool(order_info),
            content=ft.Column([
                ft.Row([
                    ft.Icon(ft.Icons.PERSON, color=C.TEXT_HINT, size=16),
                    ft.Text(order_info.get("customer", "—"), weight="bold",
                            color=C.TEXT_PRIMARY, size=C.TEXT_SM),
                    ft.Container(expand=True),
                    ft.Text(f"#{order_info.get('id', '')}", color=C.TEXT_HINT, size=C.TEXT_XS),
                ], spacing=6),
                ft.Row([
                    ft.Text(f"من: {order_info.get('rental_date', '—')}",
                            size=C.TEXT_XS, color=C.TEXT_SECONDARY),
                    ft.Text(f"إلى: {order_info.get('return_date', '—')}",
                            size=C.TEXT_XS, color=C.TEXT_SECONDARY),
                    ft.Text(f"المبلغ: {order_info.get('total', 0):,.2f} {C.CURRENCY}",
                            size=C.TEXT_XS, color=C.ACCENT, weight="bold"),
                ], spacing=12),
            ], spacing=6),
            bgcolor=C.BG_MAIN, border_radius=C.RADIUS_SM, padding=10,
            border=ft.border.all(1, C.BORDER_COLOR),
        )

        ret_dlg = ft.AlertDialog(
            modal=True, bgcolor=C.BG_CARD,
            title=ft.Row([
                ft.Icon(ft.Icons.ASSIGNMENT_RETURN, color=C.COLOR_INFO),
                ft.Text(f"استرجاع البدلة — {item['uid']}",
                        weight="bold", color=C.TEXT_PRIMARY),
            ]),
            content=ft.Container(
                width=440, padding=10,
                content=ft.Column([
                    late_warning,
                    order_summary,
                    ft.Divider(color=C.DIVIDER_COLOR),
                    txt_penalty,
                    dd_new_status,
                    ft.Text("سيتم تلقائياً: تسجيل تاريخ الاستلام + حذف التأمين + تحديث الأرباح",
                            size=C.TEXT_XS, color=C.TEXT_HINT),
                    lbl_err,
                ], spacing=10),
            ),
            actions=[
                ft.FilledButton("✅ تأكيد الاسترجاع", icon=ft.Icons.ASSIGNMENT_RETURN,
                                on_click=confirm_return,
                                style=ft.ButtonStyle(bgcolor=C.COLOR_INFO, color="white")),
                ft.TextButton("إلغاء", on_click=cancel,
                              style=ft.ButtonStyle(color=C.TEXT_SECONDARY)),
            ],
        )
        ret_dlg.open = True; page.overlay.append(ret_dlg); page.update()

    def confirm_delete(item, on_refresh):
        def do_delete(e):
            db = SessionLocal()
            try:
                ri = db.query(RentalItem).filter(RentalItem.id == item["id"]).first()
                if ri:
                    db.delete(ri); db.commit()
            finally:
                db.close()
            del_dlg.open = False; on_refresh()

        def cancel(e):
            del_dlg.open = False; page.update()

        del_dlg = ft.AlertDialog(
            modal=True, bgcolor=C.BG_CARD,
            title=ft.Text("تأكيد الحذف", color=C.COLOR_ERROR, weight="bold"),
            content=ft.Text(f"حذف البدلة '{item['uid']}'؟", color=C.TEXT_SECONDARY),
            actions=[
                ft.FilledButton("حذف", icon=ft.Icons.DELETE,
                                style=ft.ButtonStyle(bgcolor=C.COLOR_ERROR), on_click=do_delete),
                ft.TextButton("إلغاء", on_click=cancel,
                              style=ft.ButtonStyle(color=C.TEXT_SECONDARY)),
            ],
        )
        del_dlg.open = True; page.overlay.append(del_dlg); page.update()

    search_field     = ft.TextField(
        hint_text="🔍 بحث بالاسم أو UID...",
        border_radius=C.RADIUS_MD, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
        hint_style=ft.TextStyle(color=C.TEXT_HINT),
        border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
        prefix_icon=ft.Icons.SEARCH, expand=True,
    )
    statuses_list    = load_ref(Rental_status_choices)
    dd_status_filter = ft.Dropdown(
        hint_text="كل الحالات", border_radius=C.RADIUS_MD,
        bgcolor=C.BG_INPUT, border_color=C.BORDER_COLOR, width=160,
        options=[ft.dropdown.Option("", "كل الحالات")] +
                [ft.dropdown.Option(str(s.id), s.status) for s in statuses_list],
    )
    items_grid = ft.GridView(runs_count=4, max_extent=260,
                              spacing=12, run_spacing=12, expand=True)
    stats_row  = ft.Row(spacing=12)

    def refresh(e=None):
        total, available, rented, revenue = load_stats()
        stats_row.controls = [
            stat_card("إجمالي البدل",    total,     ft.Icons.CHAIR,         C.COLOR_INFO),
            stat_card("متاحة للإيجار",   available, ft.Icons.CHECK_CIRCLE,  C.COLOR_SUCCESS),
            stat_card("مؤجرة / محجوزة",  rented,    ft.Icons.LOCK_CLOCK,    C.COLOR_WARNING),
            stat_card("إجمالي الإيرادات", f"{revenue:,.0f} {C.CURRENCY}",
                      ft.Icons.ATTACH_MONEY, C.ACCENT),
        ]
        items = load_items(search=search_field.value or "",
                           status_id=int(dd_status_filter.value)
                                     if dd_status_filter.value else None)
        items_grid.controls.clear()
        if not items:
            items_grid.controls.append(
                ft.Container(
                    content=ft.Column([
                        ft.Icon(ft.Icons.CHAIR, size=60, color=C.TEXT_HINT),
                        ft.Text("لا توجد بدل مسجلة", color=C.TEXT_HINT, size=C.TEXT_LG),
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                    alignment=ft.Alignment(0, 0), padding=60,
                )
            )
        else:
            for it in items:
                items_grid.controls.append(build_item_card(it, refresh))
        page.update()

    search_field.on_change     = refresh
    dd_status_filter.on_change = refresh
    refresh()

    return ft.Column([
        ft.Row([
            ft.Column([
                ft.Text("بدل الإيجار", size=C.TEXT_XL, weight="bold",
                        color=C.TEXT_PRIMARY, font_family=C.FONT_BOLD),
                ft.Text("إدارة البدل وتتبع الإيجارات وطباعة QR Code",
                        size=C.TEXT_SM, color=C.TEXT_SECONDARY),
            ], expand=True),
            ft.FilledButton("➕ إضافة بدلة", icon=ft.Icons.ADD,
                            on_click=lambda e: open_add_dialog(refresh),
                            style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN)),
        ]),
        ft.Divider(height=16, color="transparent"),
        stats_row,
        ft.Divider(height=16, color="transparent"),
        ft.Row([search_field, dd_status_filter], spacing=12,
               vertical_alignment=ft.CrossAxisAlignment.CENTER),
        ft.Divider(height=8, color="transparent"),
        ft.Container(content=items_grid, expand=True, bgcolor=C.BG_MAIN),
    ], spacing=4, expand=True)