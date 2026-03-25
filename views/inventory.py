import flet as ft
from database.connection import SessionLocal
from database.models import InventoryItem, Supplier, Category, Size, Color, SupplyLog
from decimal import Decimal
import constants as C

def _clean(val, default=0.0):
    try:
        return float(str(val).replace(",", "").strip()) if val else default
    except:
        return default

def InventoryView(page: ft.Page, current_user: dict):
    dlg = ft.AlertDialog(modal=True)

    def load_items(search="", category_id=None, low_stock_only=False):
        db = SessionLocal()
        try:
            q = db.query(InventoryItem)
            if search:
                q = q.filter(InventoryItem.name.ilike(f"%{search}%"))
            if category_id:
                q = q.filter(InventoryItem.category_id == category_id)
            if low_stock_only:
                q = q.filter(InventoryItem.quantity <= InventoryItem.min_limit)
            return q.order_by(InventoryItem.id.desc()).all()
        finally:
            db.close()

    def load_stats():
        db = SessionLocal()
        try:
            items   = db.query(InventoryItem).all()
            total   = len(items)
            low     = sum(1 for i in items if float(i.quantity or 0) <= float(i.min_limit or 0))
            inv_val = sum(float(i.quantity or 0) * float(i.unit_cost or 0) for i in items)
            profit  = sum(float(i.profit or 0) * float(i.quantity or 0) for i in items)
            return total, low, inv_val, profit
        finally:
            db.close()

    def load_ref(model):
        db = SessionLocal()
        try:
            return db.query(model).all()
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
                        ft.Text(str(value), size=C.TEXT_XL, weight="bold",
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

    def build_item_row(item, on_refresh):
        qty    = float(item.quantity or 0)
        minlim = float(item.min_limit or 0)
        is_low = qty <= minlim

        # جلب اسم المقاس واللون
        db = SessionLocal()
        try:
            size_name  = ""
            color_name = ""
            if item.size_id:
                s = db.query(Size).filter(Size.id == item.size_id).first()
                size_name = s.name if s else ""
            if item.color_id:
                c = db.query(Color).filter(Color.id == item.color_id).first()
                color_name = c.name if c else ""
        finally:
            db.close()

        subtitle = " | ".join(filter(None, [size_name, color_name]))

        return ft.Container(
            content=ft.Row([
                ft.Column([
                    ft.Text(item.name, weight="bold", size=C.TEXT_MD,
                            color=C.TEXT_PRIMARY),
                    ft.Row([
                        ft.Text(f"#{item.id}", size=C.TEXT_XS, color=C.TEXT_HINT),
                        ft.Text(subtitle, size=C.TEXT_XS, color=C.TEXT_SECONDARY)
                        if subtitle else ft.Container(),
                    ], spacing=6),
                ], expand=3, spacing=2),
                ft.Text(f"{qty:.0f}", size=C.TEXT_MD, weight="bold",
                        color=C.COLOR_ERROR if is_low else C.COLOR_SUCCESS,
                        expand=1, text_align=ft.TextAlign.CENTER),
                ft.Text(f"{float(item.unit_cost or 0):.2f} {C.CURRENCY}",
                        size=C.TEXT_SM, color=C.TEXT_PRIMARY,
                        expand=1, text_align=ft.TextAlign.CENTER),
                ft.Text(f"{float(item.supply_cost or 0):.2f} {C.CURRENCY}",
                        size=C.TEXT_SM, color=C.TEXT_SECONDARY,
                        expand=1, text_align=ft.TextAlign.CENTER),
                ft.Text(f"{float(item.profit or 0):.2f} {C.CURRENCY}",
                        size=C.TEXT_SM, color=C.COLOR_SUCCESS,
                        expand=1, text_align=ft.TextAlign.CENTER),
                ft.Container(
                    content=ft.Text("⚠ منخفض", color="white", size=10,
                                    weight="bold"),
                    bgcolor=C.COLOR_ERROR, border_radius=20,
                    padding=ft.padding.symmetric(horizontal=8, vertical=3),
                    visible=is_low,
                ),
                ft.Row([
                    ft.IconButton(ft.Icons.ADD, icon_color=C.COLOR_SUCCESS,
                                  tooltip="إضافة كمية",
                                  on_click=lambda e, i=item: open_stock_add_dialog(i, on_refresh)),
                    ft.IconButton(ft.Icons.EDIT_OUTLINED, icon_color=C.COLOR_INFO,
                                  tooltip="تعديل",
                                  on_click=lambda e, i=item: open_item_dialog(i, on_refresh)),
                    ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_color=C.COLOR_ERROR,
                                  tooltip="حذف",
                                  on_click=lambda e, i=item: confirm_delete(i, on_refresh)),
                ], spacing=0),
            ], vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=8),
            padding=ft.padding.symmetric(horizontal=16, vertical=10),
            border=ft.border.all(1, C.BORDER_COLOR),
            border_radius=C.RADIUS_MD, bgcolor=C.BG_CARD,
        )

    def open_stock_add_dialog(item, on_refresh):
        suppliers = load_ref(Supplier)
        supplier_options = [ft.dropdown.Option("new", "مورد جديد")] + [
            ft.dropdown.Option(str(s.id), s.name) for s in suppliers
        ]

        dd_supplier = ft.Dropdown(
            label="المورد", value=str(suppliers[0].id) if suppliers else "new",
            options=supplier_options,
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
        )
        txt_supplier_name = ft.TextField(
            label="اسم المورد", value="",
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
        )
        txt_supplier_phone = ft.TextField(
            label="هاتف المورد", value="",
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
            keyboard_type=ft.KeyboardType.PHONE,
        )
        qty_field = ft.TextField(
            label="الكمية المضافة", value="0",
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        unit_price_field = ft.TextField(
            label="سعر الوحدة الجديد (اختياري)", value=str(float(item.unit_cost or 0)),
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        supply_price_field = ft.TextField(
            label="سعر التوريد الجديد (اختياري)", value=str(float(item.supply_cost or 0)),
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        chk_paid_full = ft.Checkbox(label="دفع كامل", value=True, active_color=C.PRIMARY)
        paid_amount_field = ft.TextField(
            label="المبلغ المدفوع", value="0",
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        lbl_msg = ft.Text("", size=C.TEXT_SM)

        def confirm(e):
            try:
                added = Decimal(str(qty_field.value or "0"))
            except:
                added = Decimal("0")

            if added <= 0:
                lbl_msg.value = "⚠ أدخل كمية صحيحة أكبر من صفر"
                lbl_msg.color = C.COLOR_ERROR
                page.update(); return

            new_unit = None
            new_supply = None
            try:
                new_unit = Decimal(str(unit_price_field.value)) if unit_price_field.value else None
            except:
                new_unit = None
            try:
                new_supply = Decimal(str(supply_price_field.value)) if supply_price_field.value else None
            except:
                new_supply = None

            if dd_supplier.value == "new":
                supplier_name = txt_supplier_name.value.strip()
                supplier_phone = txt_supplier_phone.value.strip()
                if not supplier_name:
                    lbl_msg.value = "⚠ اكتب اسم مورد جديد"
                    lbl_msg.color = C.COLOR_ERROR
                    page.update(); return
                db = SessionLocal()
                try:
                    sup = Supplier(name=supplier_name, phone=supplier_phone)
                    db.add(sup); db.flush();
                    supplier_id = sup.id
                finally:
                    db.close()
            else:
                supplier_id = int(dd_supplier.value) if dd_supplier.value else None

            db = SessionLocal()
            try:
                inv = db.query(InventoryItem).filter(InventoryItem.id == item.id).with_for_update().first()
                if not inv:
                    lbl_msg.value = "⚠ الصنف غير موجود في المخزون"
                    lbl_msg.color = C.COLOR_ERROR
                    page.update(); return

                inv.quantity += added
                if new_unit is not None and new_unit > 0:
                    inv.unit_cost = new_unit
                if new_supply is not None and new_supply > 0:
                    inv.supply_cost = new_supply
                if inv.unit_cost is not None and inv.supply_cost is not None:
                    inv.profit = Decimal(str(inv.unit_cost or 0)) - Decimal(str(inv.supply_cost or 0))

                cost = new_supply if (new_supply is not None and new_supply > 0) else Decimal(str(inv.supply_cost or 0))
                total_cost = cost * added
                if chk_paid_full.value:
                    paid_amount = total_cost
                else:
                    try:
                        paid_amount = Decimal(str(paid_amount_field.value or "0"))
                    except:
                        paid_amount = Decimal("0")
                remaining_amount = total_cost - paid_amount

                if supplier_id:
                    log = SupplyLog(
                        supplier_id=supplier_id,
                        item_id=inv.id,
                        quantity_added=added,
                        cost_at_time=cost,
                        paid_amount=paid_amount,
                        total_amount=total_cost,
                        remaining_amount=remaining_amount,
                    )
                    db.add(log)

                db.commit()
                lbl_msg.value = f"✅ تمت إضافة {added} إلى {inv.name}"
                lbl_msg.color = C.COLOR_SUCCESS
            except Exception as ex:
                db.rollback()
                lbl_msg.value = f"خطأ: {str(ex)}"
                lbl_msg.color = C.COLOR_ERROR
            finally:
                db.close()

            stock_dlg.open = False
            on_refresh()

        def cancel(e):
            stock_dlg.open = False
            page.update()

        stock_dlg = ft.AlertDialog(
            modal=True, bgcolor=C.BG_CARD,
            title=ft.Text(f"⬆️ إضافة كمية إلى {item.name}", weight="bold", color=C.TEXT_PRIMARY),
            content=ft.Container(width=360, padding=10,
                content=ft.Column([
                    dd_supplier,
                    txt_supplier_name,
                    txt_supplier_phone,
                    qty_field,
                    unit_price_field,
                    supply_price_field,
                    chk_paid_full,
                    paid_amount_field,
                    lbl_msg], spacing=10)),
            actions=[
                ft.FilledButton("حفظ", icon=ft.Icons.CHECK,
                                style=ft.ButtonStyle(bgcolor=C.COLOR_SUCCESS, color="white"),
                                on_click=confirm),
                ft.TextButton("إلغاء", on_click=cancel,
                              style=ft.ButtonStyle(color=C.TEXT_SECONDARY)),
            ],
        )
        stock_dlg.open = True
        page.overlay.append(stock_dlg)
        page.update()

    # ========== نافذة إضافة / تعديل ==========
    def open_item_dialog(item, on_refresh):
        is_edit    = item is not None
        suppliers  = load_ref(Supplier)
        categories = load_ref(Category)
        sizes      = load_ref(Size)
        colors     = load_ref(Color)

        def tf(label, value="", icon=None, kb=ft.KeyboardType.TEXT,
               hint="", read_only=False):
            return ft.TextField(
                label=label, value=value, border_radius=C.RADIUS_SM,
                prefix_icon=icon, keyboard_type=kb,
                hint_text=hint, hint_style=ft.TextStyle(color=C.TEXT_HINT),
                bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
                label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
                border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
                read_only=read_only,
            )

        def mkdd(label, options, value=None, width=None):
            return ft.Dropdown(
                label=label, value=value,
                border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT,
                border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
                label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
                options=options, width=width,
            )

        # ── الحقول الأساسية ──
        txt_name = tf("اسم الصنف الأساسي",
                      item.name if is_edit else "",
                      ft.Icons.INVENTORY_2, hint="مثال: فستان سهرة")

        # ── المورد ──
        supplier_state = {"id": None, "is_new": False}
        txt_supplier_phone = tf("رقم هاتف المورد",
                                hint="أدخل الرقم ثم اضغط بحث")
        txt_supplier_name  = tf("اسم المورد",
                                hint="يُملأ تلقائياً أو أدخله للإنشاء")
        lbl_supplier_result = ft.Text("", size=C.TEXT_SM, weight="bold")

        dd_supplier = mkdd(
            "المورد المختار",
            [ft.dropdown.Option("", "-- اختار من القائمة أو ابحث بالهاتف --")] +
            [ft.dropdown.Option(str(s.id), s.name) for s in suppliers],
            str(item.supplier_id) if is_edit and item.supplier_id else "",
        )

        def on_supplier_dd_change(e):
            if dd_supplier.value:
                s = next((s for s in suppliers
                           if str(s.id) == dd_supplier.value), None)
                if s:
                    supplier_state.update({"id": s.id, "is_new": False})
                    txt_supplier_name.value   = s.name
                    lbl_supplier_result.value = f"✅ تم اختيار: {s.name}"
                    lbl_supplier_result.color = C.COLOR_SUCCESS
                    page.update()

        dd_supplier.on_change = on_supplier_dd_change

        def search_supplier(e):
            phone = txt_supplier_phone.value.strip()
            name  = txt_supplier_name.value.strip()
            if not phone and not name:
                lbl_supplier_result.value = "⚠ أدخل رقم الهاتف أو الاسم للبحث"
                lbl_supplier_result.color = C.COLOR_WARNING
                page.update(); return
            db = SessionLocal()
            try:
                s = None
                if phone:
                    s = db.query(Supplier).filter(
                        Supplier.name.ilike(f"%{phone}%")).first()
                if not s and name:
                    s = db.query(Supplier).filter(
                        Supplier.name.ilike(f"%{name}%")).first()
                if s:
                    supplier_state.update({"id": s.id, "is_new": False})
                    dd_supplier.value         = str(s.id)
                    txt_supplier_name.value   = s.name
                    lbl_supplier_result.value = f"✅ مورد موجود: {s.name}"
                    lbl_supplier_result.color = C.COLOR_SUCCESS
                else:
                    supplier_state.update({"id": None, "is_new": True})
                    dd_supplier.value         = ""
                    lbl_supplier_result.value = "🆕 مورد جديد — سيتم إنشاؤه عند الحفظ"
                    lbl_supplier_result.color = C.COLOR_INFO
            finally:
                db.close()
            page.update()

        btn_search_supplier = ft.FilledButton(
            "بحث / إنشاء", icon=ft.Icons.SEARCH,
            style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN),
            on_click=search_supplier,
        )

        # ── الفئة ──
        dd_category = mkdd(
            "الفئة",
            [ft.dropdown.Option(str(c.id), c.name) for c in categories],
            str(item.category_id) if is_edit and item.category_id else None,
        )

        # ── متغيرات (مقاس + لون + كمية) ──
        variants_col = ft.Column(spacing=8)
        size_opts    = [ft.dropdown.Option(str(s.id), s.name) for s in sizes]
        color_opts   = [ft.dropdown.Option(str(c.id), c.name) for c in colors]

        lbl_total_due = ft.Text("0.00 " + C.CURRENCY, size=C.TEXT_XL,
                                weight="bold", color=C.TEXT_PRIMARY)
        lbl_remaining = ft.Text("المتبقي: 0.00 " + C.CURRENCY,
                                size=C.TEXT_SM, color=C.COLOR_SUCCESS)

        txt_supply_cost = tf("تكلفة التوريد (للوحدة)",
                             str(float(item.supply_cost or 0)) if is_edit else "",
                             ft.Icons.ATTACH_MONEY, ft.KeyboardType.NUMBER)
        txt_unit_cost   = tf("سعر البيع المقترح",
                             str(float(item.unit_cost or 0)) if is_edit else "",
                             ft.Icons.SELL, ft.KeyboardType.NUMBER)
        txt_profit      = tf("الربح المتوقع (تلقائي)",
                             str(float(item.profit or 0)) if is_edit else "",
                             read_only=True)
        txt_min_limit   = tf("حد الطلب (الحد الأدنى)",
                             str(float(item.min_limit or 5)) if is_edit else "5",
                             ft.Icons.WARNING_AMBER, ft.KeyboardType.NUMBER)
        txt_paid        = tf("المبلغ المدفوع فعلياً",
                             hint="اتركه للدفع الكامل",
                             kb=ft.KeyboardType.NUMBER)

        # ── مقاس ولون للتعديل (يظهر فقط في حالة التعديل) ──
        dd_size_edit  = mkdd(
            "المقاس",
            [ft.dropdown.Option("", "-- بدون --")] + size_opts,
            str(item.size_id) if is_edit and item.size_id else "",
        )
        dd_color_edit = mkdd(
            "اللون",
            [ft.dropdown.Option("", "-- بدون --")] + color_opts,
            str(item.color_id) if is_edit and item.color_id else "",
        )

        def update_totals(e=None):
            try:
                supply = _clean(txt_supply_cost.value)
                unit   = _clean(txt_unit_cost.value)
                profit = unit - supply
                txt_profit.value = f"{profit:.2f} {C.CURRENCY}"
                txt_profit.color = C.COLOR_SUCCESS if profit >= 0 else C.COLOR_ERROR
                total_qty = sum(
                    _clean(row.controls[2].value)
                    for row in variants_col.controls
                    if len(row.controls) >= 3
                )
                total_due           = total_qty * supply
                lbl_total_due.value = f"{total_due:.2f} {C.CURRENCY}"
                paid                = _clean(txt_paid.value) or total_due
                remaining           = total_due - paid
                lbl_remaining.value = f"المتبقي: {remaining:.2f} {C.CURRENCY}"
                lbl_remaining.color = C.COLOR_ERROR if remaining > 0 else C.COLOR_SUCCESS
                page.update()
            except:
                pass

        def build_variant_row(size_val=None, color_val=None, qty_val=""):
            row_size  = mkdd("المقاس", size_opts,  size_val,  width=160)
            row_color = mkdd("اللون",  color_opts, color_val, width=160)
            row_qty   = ft.TextField(
                label="الكمية", value=qty_val, width=110,
                keyboard_type=ft.KeyboardType.NUMBER,
                border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT,
                color=C.TEXT_PRIMARY, border_color=C.BORDER_COLOR,
                label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            )
            row_qty.on_change = update_totals

            row_container = ft.Row([], spacing=8,
                                   vertical_alignment=ft.CrossAxisAlignment.CENTER)

            def remove_row(e):
                if row_container in variants_col.controls:
                    variants_col.controls.remove(row_container)
                update_totals()
                page.update()

            row_container.controls = [
                row_size, row_color, row_qty,
                ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_color=C.COLOR_ERROR,
                              tooltip="حذف", on_click=remove_row),
            ]
            return row_container

        variants_col.controls.append(build_variant_row())

        def add_variant(e):
            variants_col.controls.append(build_variant_row())
            page.update()

        txt_supply_cost.on_change = update_totals
        txt_unit_cost.on_change   = update_totals
        txt_paid.on_change        = update_totals

        chk_rental      = ft.Checkbox(
            label="هل الصنف للإيجار؟",
            value=item.is_rental if is_edit else False,
            active_color=C.PRIMARY,
        )
        txt_rental_code = tf(
            "كود الإيجار (rental_code)",
            item.rental_code if is_edit and item.rental_code else "",
            ft.Icons.QR_CODE,
        )

        lbl_err = ft.Text("", color=C.COLOR_ERROR, size=C.TEXT_SM)

        # ── حفظ ──
        def save(e):
            if not txt_name.value.strip():
                lbl_err.value = "⚠ اسم الصنف مطلوب"
                page.update(); return

            db = SessionLocal()
            try:
                supply = _clean(txt_supply_cost.value)
                unit   = _clean(txt_unit_cost.value)
                profit = unit - supply
                cat_id = int(dd_category.value) if dd_category.value else None

                # get_or_create المورد
                sup_id = None
                if supplier_state["is_new"] and txt_supplier_name.value.strip():
                    new_sup = Supplier(name=txt_supplier_name.value.strip())
                    db.add(new_sup); db.flush()
                    sup_id = new_sup.id
                elif supplier_state["id"]:
                    sup_id = supplier_state["id"]
                elif dd_supplier.value:
                    sup_id = int(dd_supplier.value)

                if is_edit:
                    it = db.query(InventoryItem).filter(
                        InventoryItem.id == item.id).first()
                    it.name        = txt_name.value.strip()
                    it.min_limit   = _clean(txt_min_limit.value, 5)
                    it.supply_cost = supply
                    it.unit_cost   = unit
                    it.profit      = profit
                    it.is_rental   = chk_rental.value
                    it.rental_code = txt_rental_code.value.strip() or None
                    it.supplier_id = sup_id
                    it.category_id = cat_id
                    # ✅ حفظ المقاس واللون
                    it.size_id  = int(dd_size_edit.value)  if dd_size_edit.value  else None
                    it.color_id = int(dd_color_edit.value) if dd_color_edit.value else None
                    db.commit()
                else:
                    total_qty     = 0
                    created_items = []

                    for row in variants_col.controls:
                        if len(row.controls) < 3:
                            continue
                        size_val  = row.controls[0].value
                        color_val = row.controls[1].value
                        qty       = _clean(row.controls[2].value)
                        if qty <= 0:
                            continue

                        size_name  = next((s.name for s in sizes
                                           if str(s.id) == size_val),  "")
                        color_name = next((c.name for c in colors
                                           if str(c.id) == color_val), "")
                        full_name  = txt_name.value.strip()
                        if size_name:  full_name += f" - {size_name}"
                        if color_name: full_name += f" - {color_name}"

                        new_item = InventoryItem(
                            name        = full_name,
                            quantity    = qty,
                            min_limit   = _clean(txt_min_limit.value, 5),
                            supply_cost = supply,
                            unit_cost   = unit,
                            profit      = profit,
                            is_rental   = chk_rental.value,
                            rental_code = txt_rental_code.value.strip() or None,
                            supplier_id = sup_id,
                            category_id = cat_id,
                            # ✅ حفظ المقاس واللون مع كل متغير
                            size_id     = int(size_val)  if size_val  else None,
                            color_id    = int(color_val) if color_val else None,
                        )
                        db.add(new_item); db.flush()
                        created_items.append((new_item, qty))
                        total_qty += qty

                    if sup_id and created_items:
                        paid = _clean(txt_paid.value) or (total_qty * supply)
                        for new_item, qty in created_items:
                            item_total = qty * supply
                            item_paid  = (qty / total_qty) * paid if total_qty > 0 else 0
                            db.add(SupplyLog(
                                supplier_id      = sup_id,
                                item_id          = new_item.id,
                                quantity_added   = qty,
                                cost_at_time     = supply,
                                total_amount     = item_total,
                                paid_amount      = item_paid,
                                remaining_amount = item_total - item_paid,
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
            "تعديل صنف" if is_edit else "إضافة صنف جديد وحساب مبالغ المورد",
            weight="bold", color=C.TEXT_PRIMARY, font_family=C.FONT_BOLD,
        )
        dlg.content = ft.Container(
            width=560, padding=10,
            content=ft.Column([
                txt_name,
                ft.Divider(color=C.DIVIDER_COLOR),

                # المورد
                ft.Text("🔍 المورد", weight="bold",
                        color=C.TEXT_SECONDARY, size=C.TEXT_SM),
                ft.Row([
                    ft.Container(txt_supplier_phone, expand=True),
                    ft.Container(txt_supplier_name,  expand=True),
                ], spacing=8),
                ft.Row([btn_search_supplier, lbl_supplier_result], spacing=12,
                       vertical_alignment=ft.CrossAxisAlignment.CENTER),
                dd_supplier,
                ft.Divider(color=C.DIVIDER_COLOR),

                # الفئة
                dd_category,
                ft.Divider(color=C.DIVIDER_COLOR),

                # ── متغيرات (إضافة فقط) ──
                ft.Container(
                    visible=not is_edit,
                    content=ft.Column([
                        ft.Row([
                            ft.Icon(ft.Icons.STYLE, color=C.ACCENT, size=16),
                            ft.Text("تحديد الكميات لكل (مقاس + لون)",
                                    weight="bold", color=C.ACCENT, size=C.TEXT_SM),
                        ], spacing=6),
                        variants_col,
                        ft.TextButton("+ إضافة متغير آخر", icon=ft.Icons.ADD,
                                      on_click=add_variant,
                                      style=ft.ButtonStyle(color=C.ACCENT)),
                    ], spacing=8),
                    bgcolor=ft.Colors.with_opacity(0.08, C.ACCENT),
                    border_radius=C.RADIUS_MD, padding=C.PADDING_MD,
                    border=ft.border.all(1, ft.Colors.with_opacity(0.3, C.ACCENT)),
                ),

                # ── مقاس ولون (تعديل فقط) ──
                ft.Container(
                    visible=is_edit,
                    content=ft.Column([
                        ft.Row([
                            ft.Icon(ft.Icons.STYLE, color=C.ACCENT, size=16),
                            ft.Text("المقاس واللون",
                                    weight="bold", color=C.ACCENT, size=C.TEXT_SM),
                        ], spacing=6),
                        ft.Row([dd_size_edit, dd_color_edit], spacing=10),
                    ], spacing=8),
                    bgcolor=ft.Colors.with_opacity(0.08, C.ACCENT),
                    border_radius=C.RADIUS_MD, padding=C.PADDING_MD,
                    border=ft.border.all(1, ft.Colors.with_opacity(0.3, C.ACCENT)),
                ),

                ft.Divider(color=C.DIVIDER_COLOR),
                ft.Row([txt_min_limit, txt_supply_cost], spacing=10),
                ft.Row([txt_unit_cost, txt_profit], spacing=10),
                ft.Divider(color=C.DIVIDER_COLOR),
                ft.Row([chk_rental, txt_rental_code], spacing=10,
                       vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.Divider(color=C.DIVIDER_COLOR),

                # ملخص الفاتورة (إضافة فقط)
                ft.Container(
                    visible=not is_edit,
                    content=ft.Column([
                        ft.Row([
                            ft.Icon(ft.Icons.RECEIPT_LONG, color=C.ACCENT, size=16),
                            ft.Text("ملخص الفاتورة الإجمالية للمورد",
                                    weight="bold", color=C.ACCENT, size=C.TEXT_SM),
                        ], spacing=6),
                        ft.Row([
                            ft.Column([
                                ft.Text("إجمالي المستحق (جميع الكميات)",
                                        size=C.TEXT_XS, color=C.TEXT_SECONDARY),
                                lbl_total_due,
                            ], expand=True),
                            ft.Container(txt_paid, expand=True),
                        ], spacing=12),
                        lbl_remaining,
                    ], spacing=8),
                    bgcolor=ft.Colors.with_opacity(0.08, C.ACCENT),
                    border_radius=C.RADIUS_MD, padding=C.PADDING_MD,
                    border=ft.border.all(1, ft.Colors.with_opacity(0.3, C.ACCENT)),
                ),

                lbl_err,
            ], spacing=10, scroll=ft.ScrollMode.AUTO),
        )
        dlg.actions = [
            ft.FilledButton(
                "حفظ وتسجيل الحركة المالية" if not is_edit else "حفظ التعديلات",
                icon=ft.Icons.SAVE, on_click=save,
                style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN),
            ),
            ft.TextButton("إلغاء", on_click=cancel,
                          style=ft.ButtonStyle(color=C.TEXT_SECONDARY)),
        ]
        dlg.open = True
        if dlg not in page.overlay:
            page.overlay.append(dlg)
        page.update()

    def confirm_delete(item, on_refresh):
        def do_delete(e):
            db = SessionLocal()
            try:
                it = db.query(InventoryItem).filter(InventoryItem.id == item.id).first()
                if it:
                    db.delete(it); db.commit()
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
            content=ft.Text(f"هل تريد حذف '{item.name}'؟\nلا يمكن التراجع.",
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

    # ========== بناء الصفحة ==========
    search_field = ft.TextField(
        hint_text="🔍 بحث باسم الصنف...",
        border_radius=C.RADIUS_MD, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
        hint_style=ft.TextStyle(color=C.TEXT_HINT),
        border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
        prefix_icon=ft.Icons.SEARCH, expand=True,
    )
    dd_cat_filter = ft.Dropdown(
        hint_text="كل التصنيفات", border_radius=C.RADIUS_MD,
        bgcolor=C.BG_INPUT, border_color=C.BORDER_COLOR, width=180,
        options=[ft.dropdown.Option("", "كل التصنيفات")] +
                [ft.dropdown.Option(str(c.id), c.name) for c in load_ref(Category)],
    )
    chk_low    = ft.Checkbox(label="مخزون منخفض فقط", active_color=C.COLOR_ERROR)
    items_list = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)
    stats_row  = ft.Row(spacing=12)

    def refresh(e=None):
        total, low, inv_val, profit = load_stats()
        stats_row.controls = [
            stat_card("إجمالي الأصناف",   total,
                      ft.Icons.INVENTORY_2,            C.COLOR_INFO),
            stat_card("مخزون منخفض",      low,
                      ft.Icons.WARNING_AMBER,           C.COLOR_ERROR, "تحتاج إعادة طلب"),
            stat_card("قيمة المخزون",      f"{inv_val:,.0f} {C.CURRENCY}",
                      ft.Icons.ACCOUNT_BALANCE_WALLET, C.COLOR_WARNING),
            stat_card("الأرباح المتوقعة",  f"{profit:,.0f} {C.CURRENCY}",
                      ft.Icons.TRENDING_UP,             C.COLOR_SUCCESS),
        ]
        items = load_items(
            search         = search_field.value or "",
            category_id    = int(dd_cat_filter.value) if dd_cat_filter.value else None,
            low_stock_only = chk_low.value,
        )
        items_list.controls.clear()
        if not items:
            items_list.controls.append(
                ft.Container(
                    content=ft.Column([
                        ft.Icon(ft.Icons.INBOX, size=60, color=C.TEXT_HINT),
                        ft.Text("لا توجد أصناف", color=C.TEXT_HINT, size=C.TEXT_LG),
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                    alignment=ft.Alignment(0, 0), padding=40,
                )
            )
        else:
            for it in items:
                items_list.controls.append(build_item_row(it, refresh))
        page.update()

    search_field.on_change  = refresh
    dd_cat_filter.on_change = refresh
    chk_low.on_change       = refresh
    refresh()

    table_header = ft.Container(
        content=ft.Row([
            ft.Text("الصنف",     expand=3, weight="bold",
                    color=C.TEXT_SECONDARY, size=C.TEXT_SM),
            ft.Text("الكمية",    expand=1, weight="bold",
                    color=C.TEXT_SECONDARY, size=C.TEXT_SM,
                    text_align=ft.TextAlign.CENTER),
            ft.Text("سعر البيع", expand=1, weight="bold",
                    color=C.TEXT_SECONDARY, size=C.TEXT_SM,
                    text_align=ft.TextAlign.CENTER),
            ft.Text("التوريد",   expand=1, weight="bold",
                    color=C.TEXT_SECONDARY, size=C.TEXT_SM,
                    text_align=ft.TextAlign.CENTER),
            ft.Text("الربح",     expand=1, weight="bold",
                    color=C.TEXT_SECONDARY, size=C.TEXT_SM,
                    text_align=ft.TextAlign.CENTER),
            ft.Container(width=80),
            ft.Container(width=90),
        ], spacing=8),
        padding=ft.padding.symmetric(horizontal=16, vertical=8),
        bgcolor=C.BG_SIDEBAR,
        border_radius=ft.border_radius.only(
            top_left=C.RADIUS_MD, top_right=C.RADIUS_MD),
    )

    return ft.Column([
        ft.Row([
            ft.Column([
                ft.Text("إدارة المخزون", size=C.TEXT_XL, weight="bold",
                        color=C.TEXT_PRIMARY, font_family=C.FONT_BOLD),
                ft.Text("عرض وإدارة جميع أصناف المخزون",
                        size=C.TEXT_SM, color=C.TEXT_SECONDARY),
            ], expand=True),
            ft.FilledButton("➕ إضافة صنف", icon=ft.Icons.ADD,
                            on_click=lambda e: open_item_dialog(None, refresh),
                            style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN)),
        ]),
        ft.Divider(height=16, color="transparent"),
        stats_row,
        ft.Divider(height=16, color="transparent"),
        ft.Row([search_field, dd_cat_filter, chk_low], spacing=12,
               vertical_alignment=ft.CrossAxisAlignment.CENTER),
        ft.Divider(height=8, color="transparent"),
        table_header,
        ft.Container(
            content=items_list, expand=True,
            border=ft.border.all(1, C.BORDER_COLOR),
            border_radius=ft.border_radius.only(
                bottom_left=C.RADIUS_MD, bottom_right=C.RADIUS_MD),
            padding=8, bgcolor=C.BG_MAIN,
        ),
    ], spacing=4, expand=True)