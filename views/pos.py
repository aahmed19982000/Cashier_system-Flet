import flet as ft
from database.connection import SessionLocal
from database.models import InventoryItem, Customer, Order, OrderItem, Category, RentalItem, RentalOrder, Rental_status_choices, Status_order
import constants as C
from decimal import Decimal
from services.inventory_tracking_service import InventoryTracker

def _clean(val, default=0.0):
    try:
        return float(str(val).replace(",", "").strip()) if val else default
    except:
        return default

def PosView(page: ft.Page, current_user: dict):

    # ========== تحميل البيانات ==========
    def load_products(search="", category_id=None):
        db = SessionLocal()
        try:
            q = db.query(InventoryItem).filter(
                InventoryItem.quantity > 0
            )
            if search:
                q = q.filter(InventoryItem.name.ilike(f"%{search}%"))
            if category_id:
                q = q.filter(InventoryItem.category_id == category_id)
            items = q.order_by(InventoryItem.name).all()
            
            products = []
            for i in items:
                breakdown = InventoryTracker.get_quantity_breakdown(i.id, db)
                # اعرض العنصر فقط إذا كان متاحاً للبيع (لا يكون محجوزاً كاملاً للإيجار)
                if breakdown and breakdown["available_for_sale"] > 0:
                    products.append({
                        "id": i.id,
                        "name": i.name,
                        "price": float(i.unit_cost or 0),
                        "qty": breakdown["available_for_sale"],  # الكمية المتاحة للبيع فقط
                        "total_qty": float(i.quantity or 0),  # الكمية الكلية
                        "reserved_for_rental": breakdown["reserved_for_rental"],
                        "category_id": i.category_id,
                        "is_rental_item": breakdown["is_rental_item"],
                    })
            return products
        finally:
            db.close()

    def load_categories():
        db = SessionLocal()
        try:
            return db.query(Category).all()
        finally:
            db.close()

    def search_customer_by_phone(phone):
        db = SessionLocal()
        try:
            c = db.query(Customer).filter(Customer.phone == phone).first()
            if c:
                return {"id": c.id, "name": c.name, "found": True}
            return {"found": False}
        finally:
            db.close()

    # ========== الحالة ==========
    cart            = []
    customer_state  = {"id": None, "name": None}
    discount_state  = {"value": 0.0}
    view_mode       = {"mode": "grid"}  # grid | list
    categories      = load_categories()
    selected_cat    = {"id": None}

    # ========== عناصر الواجهة ==========
    cart_list        = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, expand=True)
    lbl_total        = ft.Text("0.00 " + C.CURRENCY, size=26, weight="bold",
                                color=C.ACCENT, font_family=C.FONT_BOLD)
    lbl_items_count  = ft.Text("0 صنف", size=C.TEXT_SM, color=C.TEXT_SECONDARY)
    lbl_customer     = ft.Text("بدون عميل", size=C.TEXT_SM, color=C.TEXT_HINT)
    products_area    = ft.Container(expand=True)
    search_field     = ft.TextField(
        hint_text="🔍 ابحث عن صنف...",
        border_radius=C.RADIUS_MD, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
        hint_style=ft.TextStyle(color=C.TEXT_HINT),
        border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
        prefix_icon=ft.Icons.SEARCH, expand=True,
    )
    cat_row = ft.Row(scroll=ft.ScrollMode.AUTO, spacing=4)

    # ========== تحديث الإجمالي ==========
    def update_totals():
        subtotal = sum(i["subtotal"] for i in cart)
        total    = max(0, subtotal - discount_state["value"])
        lbl_total.value       = f"{total:,.2f} {C.CURRENCY}"
        lbl_items_count.value = f"{len(cart)} صنف"
        page.update()

    # ========== السلة ==========
    def add_to_cart(product):
        # تحذير إذا كان العنصر مؤجراً
        if product.get("reserved_for_rental", 0) > 0:
            show_snack(
                f"⚠️ {int(product['reserved_for_rental'])} وحدات محجوزة للإيجار",
                C.COLOR_WARNING
            )
        
        for item in cart:
            if item["id"] == product["id"]:
                if item["qty"] < product["qty"]:
                    item["qty"]     += 1
                    item["subtotal"] = item["qty"] * item["price"]
                    rebuild_cart()
                else:
                    show_snack("⚠ لا يوجد مخزون كافٍ", C.COLOR_WARNING)
                return
        cart.append({"id": product["id"], "name": product["name"],
                     "price": product["price"], "qty": 1,
                     "max_qty": product["qty"], "subtotal": product["price"]})
        rebuild_cart()
        refresh_products()

    def rebuild_cart():
        cart_list.controls.clear()
        if not cart:
            cart_list.controls.append(
                ft.Container(
                    content=ft.Column([
                        ft.Icon(ft.Icons.SHOPPING_CART_OUTLINED, size=50, color=C.TEXT_HINT),
                        ft.Text("السلة فارغة", color=C.TEXT_HINT),
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                    alignment=ft.Alignment(0, 0), padding=30,
                )
            )
        else:
            for item in cart:
                cart_list.controls.append(build_cart_row(item))
        update_totals()

    def build_cart_row(item):
        def inc(e):
            if item["qty"] < item["max_qty"]:
                item["qty"] += 1; item["subtotal"] = item["qty"] * item["price"]
                rebuild_cart(); refresh_products()
            else:
                show_snack(f"⚠ الحد الأقصى {int(item['max_qty'])}", C.COLOR_WARNING)

        def dec(e):
            if item["qty"] > 1:
                item["qty"] -= 1; item["subtotal"] = item["qty"] * item["price"]
                rebuild_cart(); refresh_products()
            else:
                cart.remove(item); rebuild_cart(); refresh_products()

        # حقل تعديل السعر
        price_field = ft.TextField(
            value=f"{item['price']:.2f}", width=80,
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.ACCENT,
            border_color=C.BORDER_COLOR, text_align=ft.TextAlign.CENTER,
            keyboard_type=ft.KeyboardType.NUMBER,
            content_padding=ft.padding.symmetric(horizontal=6, vertical=4),
        )
        def on_price_change(e, it=item, pf=price_field):
            new_price = _clean(pf.value)
            if new_price > 0:
                it["price"]    = new_price
                it["subtotal"] = it["qty"] * new_price
                update_totals()

        price_field.on_blur = on_price_change

        return ft.Container(
            content=ft.Row([
                ft.Column([
                    ft.Text(item["name"], size=C.TEXT_SM, weight="bold",
                            color=C.TEXT_PRIMARY,
                            overflow=ft.TextOverflow.ELLIPSIS, max_lines=1),
                    ft.Row([
                        ft.Text("السعر:", size=C.TEXT_XS, color=C.TEXT_HINT),
                        price_field,
                    ], spacing=4),
                ], expand=True, spacing=2),
                ft.Row([
                    ft.IconButton(ft.Icons.REMOVE_CIRCLE_OUTLINE,
                                  icon_color=C.COLOR_ERROR, icon_size=18, on_click=dec),
                    ft.Text(str(int(item["qty"])), size=C.TEXT_MD, weight="bold",
                            color=C.TEXT_PRIMARY, width=24,
                            text_align=ft.TextAlign.CENTER),
                    ft.IconButton(ft.Icons.ADD_CIRCLE_OUTLINE,
                                  icon_color=C.COLOR_SUCCESS, icon_size=18, on_click=inc),
                ], spacing=0),
                ft.Text(f"{item['subtotal']:.2f}", size=C.TEXT_SM,
                        weight="bold", color=C.ACCENT, width=60,
                        text_align=ft.TextAlign.LEFT),
                ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_color=C.COLOR_ERROR,
                              icon_size=16,
                              on_click=lambda e, i=item: (
                                  cart.remove(i), rebuild_cart(), refresh_products()
                              )),
            ], vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=4),
            padding=ft.padding.symmetric(horizontal=10, vertical=8),
            border=ft.border.all(1, C.BORDER_COLOR),
            border_radius=C.RADIUS_SM, bgcolor=C.BG_CARD,
        )

    # ========== عرض المنتجات ==========
    def build_product_card(product):
        in_cart = any(i["id"] == product["id"] for i in cart)
        cart_qty = next((i["qty"] for i in cart if i["id"] == product["id"]), 0)
        
        # عرض معلومات الحجز إذا كانت موجودة
        reserved_text = ""
        if product.get("reserved_for_rental", 0) > 0:
            reserved_text = f"\n🔒 {int(product['reserved_for_rental'])} محجوز"
        
        return ft.Container(
            content=ft.Column([
                ft.Container(
                    content=ft.Icon(ft.Icons.CHECKROOM,
                                    color=C.ACCENT if in_cart else C.TEXT_SECONDARY,
                                    size=26),
                    bgcolor=ft.Colors.with_opacity(0.15, C.ACCENT if in_cart else C.TEXT_HINT),
                    border_radius=C.RADIUS_MD, padding=10,
                    alignment=ft.Alignment(0, 0),
                ),
                ft.Text(product["name"], size=C.TEXT_SM, color=C.TEXT_PRIMARY,
                        weight="bold", text_align=ft.TextAlign.CENTER,
                        overflow=ft.TextOverflow.ELLIPSIS, max_lines=2),
                ft.Text(f"{product['price']:.2f} {C.CURRENCY}",
                        size=C.TEXT_MD, color=C.ACCENT, weight="bold",
                        text_align=ft.TextAlign.CENTER),
                ft.Text(f"{'✓ '+str(int(cart_qty))+' في السلة' if in_cart else 'متبقي: '+str(int(product['qty']))}{reserved_text}",
                        size=C.TEXT_XS,
                        color=C.COLOR_SUCCESS if in_cart else (C.COLOR_WARNING if product.get("reserved_for_rental", 0) > 0 else C.TEXT_HINT),
                        text_align=ft.TextAlign.CENTER),
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER,
               alignment=ft.MainAxisAlignment.CENTER, spacing=4),
            bgcolor=ft.Colors.with_opacity(0.15, C.ACCENT) if in_cart else C.BG_CARD,
            border_radius=C.RADIUS_LG,
            border=ft.border.all(2, C.ACCENT) if in_cart else ft.border.all(1, C.BORDER_COLOR),
            padding=8, on_click=lambda e, p=product: add_to_cart(p), ink=True,
        )

    def build_product_list_row(product):
        in_cart  = any(i["id"] == product["id"] for i in cart)
        cart_qty = next((i["qty"] for i in cart if i["id"] == product["id"]), 0)
        reserved = product.get("reserved_for_rental", 0)
        return ft.Container(
            content=ft.Row([
                ft.Icon(ft.Icons.CHECKROOM,
                        color=C.ACCENT if in_cart else C.TEXT_SECONDARY, size=20),
                ft.Column([
                    ft.Text(product["name"], size=C.TEXT_SM, weight="bold",
                            color=C.TEXT_PRIMARY, overflow=ft.TextOverflow.ELLIPSIS),
                    ft.Text(f"متبقي: {int(product['qty'])}" + 
                            (f" | 🔒 {int(reserved)} محجوز" if reserved > 0 else ""),
                            size=C.TEXT_XS, color=C.TEXT_HINT),
                ], expand=True, spacing=2),
                ft.Text(f"{product['price']:.2f} {C.CURRENCY}",
                        size=C.TEXT_SM, color=C.ACCENT, weight="bold", width=80),
                ft.Text(f"✓ {int(cart_qty)}" if in_cart else "",
                        size=C.TEXT_XS, color=C.COLOR_SUCCESS, width=40),
                ft.FilledButton("إضافة", icon=ft.Icons.ADD,
                                style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN),
                                on_click=lambda e, p=product: add_to_cart(p)),
            ], vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=8),
            padding=ft.padding.symmetric(horizontal=12, vertical=10),
            border=ft.border.all(1, C.ACCENT if in_cart else C.BORDER_COLOR),
            border_radius=C.RADIUS_SM,
            bgcolor=ft.Colors.with_opacity(0.05, C.ACCENT) if in_cart else C.BG_CARD,
        )

    def refresh_products(e=None):
        products = load_products(search=search_field.value or "",
                                  category_id=selected_cat["id"])
        if view_mode["mode"] == "grid":
            grid = ft.GridView(runs_count=3, max_extent=190,
                               spacing=8, run_spacing=8, expand=True)
            for p in products:
                grid.controls.append(build_product_card(p))
            if not products:
                grid.controls.append(
                    ft.Container(content=ft.Text("لا توجد أصناف", color=C.TEXT_HINT),
                                 alignment=ft.Alignment(0, 0), padding=40))
            products_area.content = grid
        else:
            lst = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, expand=True)
            for p in products:
                lst.controls.append(build_product_list_row(p))
            if not products:
                lst.controls.append(
                    ft.Container(content=ft.Text("لا توجد أصناف", color=C.TEXT_HINT),
                                 alignment=ft.Alignment(0, 0), padding=40))
            products_area.content = lst
        page.update()

    search_field.on_change = refresh_products

    # ========== أزرار الفئات ==========
    def build_cat_buttons():
        btns = []
        for label, cid in [("الكل", None)] + [(c.name, c.id) for c in categories]:
            active = selected_cat["id"] == cid
            btns.append(ft.Container(
                content=ft.Text(label, size=C.TEXT_SM,
                                color=C.BG_MAIN if active else C.TEXT_SECONDARY,
                                weight="bold" if active else "normal"),
                bgcolor=C.ACCENT if active else ft.Colors.with_opacity(0.1, C.TEXT_HINT),
                border_radius=20,
                padding=ft.padding.symmetric(horizontal=14, vertical=6),
                on_click=lambda e, c=cid: select_cat(c), ink=True,
            ))
        return btns

    def select_cat(cid):
        selected_cat["id"] = cid
        cat_row.controls   = build_cat_buttons()
        refresh_products()

    cat_row.controls = build_cat_buttons()

    # ========== تبديل العرض Grid/List ==========
    btn_toggle_view = ft.IconButton(
        ft.Icons.VIEW_LIST, icon_color=C.TEXT_SECONDARY, tooltip="تبديل العرض",
    )
    def toggle_view(e):
        if view_mode["mode"] == "grid":
            view_mode["mode"]        = "list"
            btn_toggle_view.icon     = ft.Icons.GRID_VIEW
        else:
            view_mode["mode"]        = "grid"
            btn_toggle_view.icon     = ft.Icons.VIEW_LIST
        refresh_products()

    btn_toggle_view.on_click = toggle_view

    # ========== بحث العميل ==========
    def open_customer_dialog():
        txt_phone  = ft.TextField(
            label="رقم الهاتف", prefix_icon=ft.Icons.PHONE,
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
            keyboard_type=ft.KeyboardType.PHONE,
        )
        txt_name   = ft.TextField(
            label="اسم العميل",
            prefix_icon=ft.Icons.PERSON, border_radius=C.RADIUS_SM,
            bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
        )
        lbl_result = ft.Text("", size=C.TEXT_SM)

        def do_search(e):
            result = search_customer_by_phone(txt_phone.value.strip())
            if result["found"]:
                customer_state.update({"id": result["id"], "name": result["name"]})
                txt_name.value   = result["name"]
                lbl_result.value = f"✅ موجود: {result['name']}"
                lbl_result.color = C.COLOR_SUCCESS
            else:
                customer_state["id"] = None
                lbl_result.value = "🆕 غير موجود — سيتم الإنشاء عند التأكيد"
                lbl_result.color = C.COLOR_INFO
            page.update()

        def confirm(e):
            phone = txt_phone.value.strip()
            name  = txt_name.value.strip()
            if not customer_state["id"] and name and phone:
                db = SessionLocal()
                try:
                    c = Customer(name=name, phone=phone)
                    db.add(c); db.commit(); db.refresh(c)
                    customer_state.update({"id": c.id, "name": c.name})
                finally:
                    db.close()
            elif customer_state["id"] and name:
                customer_state["name"] = name

            lbl_customer.value = customer_state["name"] or "بدون عميل"
            lbl_customer.color = C.COLOR_SUCCESS if customer_state["id"] else C.TEXT_HINT
            cust_dlg.open = False
            page.update()

        def cancel(e):
            cust_dlg.open = False
            page.update()

        cust_dlg = ft.AlertDialog(
            modal=True, bgcolor=C.BG_CARD,
            title=ft.Text("بحث عن عميل أو إنشاء جديد",
                          weight="bold", color=C.TEXT_PRIMARY),
            content=ft.Container(width=400, padding=10,
                content=ft.Column([
                    ft.Row([
                        ft.Container(txt_phone, expand=True),
                        ft.FilledButton("بحث", icon=ft.Icons.SEARCH,
                                        style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN),
                                        on_click=do_search),
                    ], spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    lbl_result, txt_name,
                ], spacing=10)),
            actions=[
                ft.FilledButton("تأكيد", icon=ft.Icons.CHECK, on_click=confirm,
                                style=ft.ButtonStyle(bgcolor=C.COLOR_SUCCESS, color="white")),
                ft.TextButton("إلغاء", on_click=cancel,
                              style=ft.ButtonStyle(color=C.TEXT_SECONDARY)),
            ],
        )
        cust_dlg.open = True
        page.overlay.append(cust_dlg)
        page.update()

    # ========== خصم ==========
    def open_discount_dialog():
        subtotal = sum(i["subtotal"] for i in cart)
        txt_disc = ft.TextField(
            label="قيمة الخصم", prefix_icon=ft.Icons.DISCOUNT,
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
            keyboard_type=ft.KeyboardType.NUMBER,
            value=str(discount_state["value"]) if discount_state["value"] else "",
            hint_text=f"الإجمالي: {subtotal:.2f} {C.CURRENCY}",
            hint_style=ft.TextStyle(color=C.TEXT_HINT),
        )
        def apply(e):
            discount_state["value"] = _clean(txt_disc.value)
            disc_dlg.open = False
            update_totals()

        disc_dlg = ft.AlertDialog(
            modal=True, bgcolor=C.BG_CARD,
            title=ft.Text("تطبيق خصم", weight="bold", color=C.TEXT_PRIMARY),
            content=ft.Container(width=340, padding=10,
                                  content=ft.Column([txt_disc], spacing=10)),
            actions=[
                ft.FilledButton("تطبيق", icon=ft.Icons.CHECK, on_click=apply,
                                style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN)),
                ft.TextButton("إلغاء",
                              on_click=lambda e: setattr(disc_dlg, "open", False) or page.update(),
                              style=ft.ButtonStyle(color=C.TEXT_SECONDARY)),
            ],
        )
        disc_dlg.open = True
        page.overlay.append(disc_dlg)
        page.update()

    # ========== إتمام البيع ==========
    def open_checkout_dialog():
        if not cart:
            show_snack("⚠ السلة فارغة!", C.COLOR_WARNING)
            return

        subtotal = sum(i["subtotal"] for i in cart)
        discount = discount_state["value"]
        total    = max(0, subtotal - discount)

        dd_payment   = ft.Dropdown(
            label="طريقة الدفع", value="cash",
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT,
            border_color=C.BORDER_COLOR, label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            options=C.PAYMENT_METHODS,
        )
        txt_received = ft.TextField(
            label="المبلغ المستلم", value=str(round(total, 2)),
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
            prefix_icon=ft.Icons.PAYMENTS, keyboard_type=ft.KeyboardType.NUMBER,
        )
        lbl_change = ft.Text("الباقي: 0.00 " + C.CURRENCY,
                              size=C.TEXT_MD, color=C.COLOR_SUCCESS, weight="bold")

        def calc_change(e):
            ch = _clean(txt_received.value) - total
            lbl_change.value = f"الباقي: {ch:,.2f} {C.CURRENCY}"
            lbl_change.color = C.COLOR_SUCCESS if ch >= 0 else C.COLOR_ERROR
            page.update()

        txt_received.on_change = calc_change
        lbl_err = ft.Text("", color=C.COLOR_ERROR, size=C.TEXT_SM)

        # حفظ order_id للطباعة
        saved_order = {"id": None}

        def confirm_sale(e):
            db = SessionLocal()
            try:
                # التحقق من العناصر قبل البيع
                for item in cart:
                    inv = db.query(InventoryItem).filter(
                        InventoryItem.id == item["id"]
                    ).first()
                    
                    if not inv:
                        lbl_err.value = f"❌ المنتج غير موجود: {item['name']}"
                        page.update(); return
                    
                    # التحقق من الكمية المتاحة
                    breakdown = InventoryTracker.get_quantity_breakdown(item["id"], db)
                    if not breakdown or breakdown["available_for_sale"] < item["qty"]:
                        lbl_err.value = (
                            f"❌ الكمية غير متاحة: {item['name']}\n"
                            f"متاح للبيع: {breakdown['available_for_sale']:.0f}"
                        )
                        page.update(); db.rollback(); return

                # إنشاء الفاتورة
                order = Order(
                    user_id=current_user["id"], customer_id=customer_state["id"],
                    payment_method=dd_payment.value,
                    total_price=Decimal(str(total)), status_id=2,
                )
                db.add(order); db.flush()

                for item in cart:
                    inv = db.query(InventoryItem).filter(
                        InventoryItem.id == item["id"]
                    ).with_for_update().first()
                    
                    if not inv or float(inv.quantity) < item["qty"]:
                        lbl_err.value = f"⚠ كمية غير كافية: {item['name']}"
                        page.update(); db.rollback(); return

                    inv.quantity -= Decimal(str(item["qty"]))
                    db.add(OrderItem(
                        order_id=order.id, product_id=item["id"],
                        price=Decimal(str(item["price"])),
                        quantity=Decimal(str(item["qty"])),
                    ))

                    # تغيير حالة RentalItems إلى "مباع" بدلاً من الحذف
                    available_rental_status = db.query(Rental_status_choices).filter(
                        Rental_status_choices.status == "متاح"
                    ).first()
                    sold_status = db.query(Rental_status_choices).filter(
                        Rental_status_choices.status == "مباع"
                    ).first()
                    if not sold_status:
                        sold_status = Rental_status_choices(status="مباع")
                        db.add(sold_status)
                        db.flush()

                    if available_rental_status and sold_status:
                        rental_items_to_sell = db.query(RentalItem).filter(
                            RentalItem.item_id == item["id"],
                            RentalItem.status_id == available_rental_status.id
                        ).limit(int(item["qty"]))

                        sold_count = 0
                        for ri in rental_items_to_sell:
                            ri.status_id = sold_status.id
                            sold_count += 1

                        # إذا لم تكن الكمية المتاحة في RentalItem كافية، نبيع من المحجوز/مؤجر للأمان
                        if sold_count < int(item["qty"]):
                            extra_needed = int(item["qty"]) - sold_count
                            reserved_status_ids = [s.id for s in db.query(Rental_status_choices).filter(
                                Rental_status_choices.status.in_(["محجوز", "مؤجر"]) ).all()]
                            rental_items_to_sell = db.query(RentalItem).filter(
                                RentalItem.item_id == item["id"],
                                RentalItem.status_id.in_(reserved_status_ids)
                            ).limit(extra_needed)
                            for ri in rental_items_to_sell:
                                ri.status_id = sold_status.id
                db.commit()
                saved_order["id"] = order.id

            except Exception as ex:
                lbl_err.value = f"خطأ: {str(ex)}"
                page.update(); db.rollback(); return
            finally:
                db.close()

            check_dlg.open = False
            cart.clear()
            customer_state.update({"id": None, "name": None})
            discount_state["value"] = 0.0
            lbl_customer.value = "بدون عميل"
            lbl_customer.color = C.TEXT_HINT
            rebuild_cart(); refresh_products()
            show_snack(f"✅ تم البيع! رقم الفاتورة #{saved_order['id']}", C.COLOR_SUCCESS)
            # فتح نافذة الطباعة
            open_print_dialog(saved_order["id"])

        check_dlg = ft.AlertDialog(
            modal=True, bgcolor=C.BG_CARD,
            title=ft.Text("🧾 إتمام عملية البيع", weight="bold", color=C.TEXT_PRIMARY),
            content=ft.Container(
                width=440, padding=10,
                content=ft.Column([
                    ft.Container(
                        content=ft.Column([
                            ft.Row([
                                ft.Text(i["name"], expand=True, size=C.TEXT_SM,
                                        color=C.TEXT_SECONDARY,
                                        overflow=ft.TextOverflow.ELLIPSIS),
                                ft.Text(f"{i['qty']} × {i['price']:.2f}",
                                        size=C.TEXT_SM, color=C.TEXT_HINT),
                                ft.Text(f"{i['subtotal']:.2f}", size=C.TEXT_SM,
                                        color=C.TEXT_PRIMARY, width=65,
                                        text_align=ft.TextAlign.LEFT),
                            ]) for i in cart
                        ], spacing=6),
                        bgcolor=C.BG_MAIN, border_radius=C.RADIUS_SM,
                        padding=10, border=ft.border.all(1, C.BORDER_COLOR),
                    ),
                    ft.Divider(color=C.DIVIDER_COLOR),
                    ft.Row([ft.Text("المجموع:", color=C.TEXT_SECONDARY),
                            ft.Text(f"{subtotal:.2f} {C.CURRENCY}", color=C.TEXT_PRIMARY,
                                    weight="bold")],
                           alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.Row([ft.Text("الخصم:", color=C.TEXT_SECONDARY),
                            ft.Text(f"- {discount:.2f} {C.CURRENCY}",
                                    color=C.COLOR_ERROR if discount > 0 else C.TEXT_HINT)],
                           alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.Row([ft.Text("الإجمالي:", color=C.TEXT_PRIMARY,
                                    weight="bold", size=C.TEXT_LG),
                            ft.Text(f"{total:.2f} {C.CURRENCY}", color=C.ACCENT,
                                    weight="bold", size=C.TEXT_LG)],
                           alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.Divider(color=C.DIVIDER_COLOR),
                    ft.Row([ft.Icon(ft.Icons.PERSON, color=C.TEXT_HINT, size=16),
                            ft.Text(customer_state["name"] or "بدون عميل",
                                    color=C.TEXT_SECONDARY, size=C.TEXT_SM)], spacing=6),
                    ft.Divider(color=C.DIVIDER_COLOR),
                    dd_payment, txt_received, lbl_change, lbl_err,
                ], spacing=10, scroll=ft.ScrollMode.AUTO),
            ),
            actions=[
                ft.FilledButton("✅ تأكيد البيع", on_click=confirm_sale,
                                style=ft.ButtonStyle(bgcolor=C.COLOR_SUCCESS, color="white")),
                ft.TextButton("إلغاء",
                              on_click=lambda e: setattr(check_dlg, "open", False) or page.update(),
                              style=ft.ButtonStyle(color=C.TEXT_SECONDARY)),
            ],
        )
        check_dlg.open = True
        page.overlay.append(check_dlg)
        page.update()

    # ========== طباعة الفاتورة ==========
    def open_print_dialog(order_id):
        db = SessionLocal()
        try:
            from sqlalchemy.orm import joinedload
            order = db.query(Order).options(
                joinedload(Order.items).joinedload(OrderItem.product)
            ).filter(Order.id == order_id).first()

            if not order:
                return

            customer_name = "عميل نقدي"
            if order.customer_id:
                c = db.query(Customer).filter(Customer.id == order.customer_id).first()
                if c:
                    customer_name = c.name

            items_data = [{
                "name":     oi.product.name if oi.product else "—",
                "qty":      float(oi.quantity),
                "price":    float(oi.price),
                "subtotal": float(oi.quantity) * float(oi.price),
            } for oi in order.items]

            total     = float(order.total_price)
            order_date = order.created_at.strftime("%Y-%m-%d %I:%M %p") \
                if order.created_at else "—"
            payment   = {"cash": "نقدي", "card": "بطاقة",
                         "transfer": "تحويل"}.get(order.payment_method, "نقدي")

        finally:
            db.close()

        # بناء محتوى الفاتورة (نمط قريب من التصميم المرجعي)
        invoice_content = ft.Column([
            ft.Container(
                content=ft.Column([
                    ft.Text(C.APP_NAME, size=18, weight="bold",
                            color=C.TEXT_PRIMARY, text_align=ft.TextAlign.CENTER,
                            font_family=C.FONT_BOLD),
                    ft.Text("فاتورة مبيعات", size=14, weight="bold",
                            color=C.TEXT_ACCENT, text_align=ft.TextAlign.CENTER),
                    ft.Text(C.APP_PHONE, size=12, color=C.TEXT_SECONDARY,
                            text_align=ft.TextAlign.CENTER),
                    ft.Text("شارع السوق - المنطقة التجارية", size=11,
                            color=C.TEXT_HINT, text_align=ft.TextAlign.CENTER),
                ], spacing=2),
                padding=ft.padding.symmetric(vertical=12),
                bgcolor=ft.Colors.with_opacity(0.06, C.BG_CARD),
                border_radius=C.RADIUS_MD,
            ),
            ft.Divider(thickness=2, color=C.DIVIDER_COLOR),
            ft.Row([
                ft.Column([
                    ft.Text(f"فاتورة #: {order_id}", size=12,
                            color=C.TEXT_PRIMARY, weight="bold"),
                    ft.Text(f"التاريخ: {order_date}", size=11,
                            color=C.TEXT_SECONDARY),
                ]),
                ft.Column([
                    ft.Text(f"العميل: {customer_name}", size=11,
                            color=C.TEXT_SECONDARY),
                    ft.Text(f"طريقة الدفع: {payment}", size=11,
                            color=C.TEXT_SECONDARY),
                ], alignment=ft.MainAxisAlignment.END)
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.Divider(color=C.DIVIDER_COLOR),
            # عناوين الأعمدة
            ft.Row([
                ft.Text("الصنف", expand=True, size=12,
                        color=C.TEXT_SECONDARY, weight="bold"),
                ft.Text("السعر", width=70, size=12,
                        color=C.TEXT_SECONDARY, text_align=ft.TextAlign.CENTER,
                        weight="bold"),
                ft.Text("الكمية", width=60, size=12,
                        color=C.TEXT_SECONDARY, text_align=ft.TextAlign.CENTER,
                        weight="bold"),
                ft.Text("الإجمالي", width=70, size=12,
                        color=C.TEXT_SECONDARY, text_align=ft.TextAlign.RIGHT,
                        weight="bold"),
            ], spacing=6),
            ft.Divider(height=2, color=C.DIVIDER_COLOR),
            # بنود الفاتورة
            *[
                ft.Row([
                    ft.Text(i["name"], expand=True, size=12,
                            color=C.TEXT_PRIMARY,
                            overflow=ft.TextOverflow.ELLIPSIS),
                    ft.Text(f"{i['price']:.2f}", width=70, size=12,
                            color=C.TEXT_PRIMARY, text_align=ft.TextAlign.CENTER),
                    ft.Text(str(int(i["qty"])), width=60, size=12,
                            color=C.TEXT_PRIMARY, text_align=ft.TextAlign.CENTER),
                    ft.Text(f"{i['subtotal']:.2f}", width=70, size=12,
                            color=C.TEXT_PRIMARY, text_align=ft.TextAlign.RIGHT),
                ], spacing=6)
                for i in items_data
            ],
            ft.Divider(color=C.DIVIDER_COLOR),
            # ملخص الحساب
            ft.Column([
                ft.Row([
                    ft.Text("المجموع الفرعي:", color=C.TEXT_SECONDARY,
                            size=12),
                    ft.Text(f"{sum(i['subtotal'] for i in items_data):.2f} {C.CURRENCY}",
                            color=C.TEXT_PRIMARY, size=12, weight="bold"),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.Row([
                    ft.Text("الخصم:", color=C.TEXT_SECONDARY, size=12),
                    ft.Text(f"{(sum(i['subtotal'] for i in items_data)-total):.2f} {C.CURRENCY}",
                            color=C.COLOR_ERROR if total < sum(i['subtotal'] for i in items_data) else C.TEXT_PRIMARY,
                            size=12, weight="bold"),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.Divider(color=C.DIVIDER_COLOR),
                ft.Row([
                    ft.Text("الإجمالي النهائي:", color=C.TEXT_PRIMARY,
                            size=14, weight="bold"),
                    ft.Text(f"{total:.2f} {C.CURRENCY}", color=C.ACCENT,
                            size=16, weight="bold"),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ], spacing=4),
            ft.Divider(color=C.DIVIDER_COLOR),
            ft.Text("✅ شكراً لتعاملكم. نتمنى لكم يوماً موفقاً.", size=12,
                    color=C.TEXT_HINT, text_align=ft.TextAlign.CENTER),
            ft.Text("رقم الخدمة: 010-9943-7596 | واتساب: 010-9943-7596", size=10,
                    color=C.TEXT_HINT, text_align=ft.TextAlign.CENTER),
        ], spacing=8)

        def close(e):
            print_dlg.open = False
            page.update()

        print_dlg = ft.AlertDialog(
            modal=True, bgcolor=C.BG_CARD,
            title=ft.Row([
                ft.Icon(ft.Icons.RECEIPT, color=C.ACCENT),
                ft.Text(f"فاتورة #{order_id}", weight="bold", color=C.TEXT_PRIMARY),
            ]),
            content=ft.Container(
                width=480, height=500, padding=10,
                content=ft.Column([invoice_content], scroll=ft.ScrollMode.AUTO),
            ),
            actions=[
                ft.FilledButton("🖨 طباعة", icon=ft.Icons.PRINT,
                                style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN),
                                on_click=lambda e: show_snack(
                                    "جاري الطباعة... (اضغط Ctrl+P)", C.COLOR_INFO
                                )),
                ft.TextButton("إغلاق", on_click=close,
                              style=ft.ButtonStyle(color=C.TEXT_SECONDARY)),
            ],
        )
        print_dlg.open = True
        page.overlay.append(print_dlg)
        page.update()

    # ========== إرجاع الطلب ==========
    def open_return_dialog():
        txt_order_id = ft.TextField(
            label="رقم الطلب", prefix_icon=ft.Icons.RECEIPT,
            border_radius=C.RADIUS_SM, bgcolor=C.BG_INPUT, color=C.TEXT_PRIMARY,
            label_style=ft.TextStyle(color=C.TEXT_SECONDARY),
            border_color=C.BORDER_COLOR, focused_border_color=C.PRIMARY,
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        lbl_result = ft.Text("", size=C.TEXT_SM)
        order_details = ft.Column(spacing=6, visible=False)
        lbl_err = ft.Text("", color=C.COLOR_ERROR, size=C.TEXT_SM)

        def do_search(e):
            order_id = txt_order_id.value.strip()
            if not order_id.isdigit():
                lbl_result.value = "❌ رقم الطلب غير صحيح"
                lbl_result.color = C.COLOR_ERROR
                order_details.visible = False
                page.update()
                return

            db = SessionLocal()
            try:
                from sqlalchemy.orm import joinedload
                order = db.query(Order).options(
                    joinedload(Order.items).joinedload(OrderItem.product)
                ).filter(Order.id == int(order_id)).first()

                if not order:
                    lbl_result.value = "❌ الطلب غير موجود"
                    lbl_result.color = C.COLOR_ERROR
                    order_details.visible = False
                else:
                    customer_name = "عميل نقدي"
                    if order.customer_id:
                        c = db.query(Customer).filter(Customer.id == order.customer_id).first()
                        if c:
                            customer_name = c.name

                    items_data = [{
                        "id": oi.product_id,
                        "name": oi.product.name if oi.product else "—",
                        "qty": float(oi.quantity),
                        "price": float(oi.price),
                        "subtotal": float(oi.quantity) * float(oi.price),
                    } for oi in order.items]

                    total = float(order.total_price)
                    order_date = order.created_at.strftime("%Y-%m-%d %I:%M %p") if order.created_at else "—"
                    payment = {"cash": "نقدي", "card": "بطاقة", "transfer": "تحويل"}.get(order.payment_method, "نقدي")

                    order_details.controls.clear()
                    order_details.controls.append(
                        ft.Container(
                            content=ft.Column([
                                ft.Row([
                                    ft.Text(f"طلب رقم: #{order_id}", size=C.TEXT_SM, color=C.ACCENT, weight="bold"),
                                    ft.Container(expand=True),
                                    ft.Text(order_date, size=C.TEXT_XS, color=C.TEXT_HINT),
                                ]),
                                ft.Row([
                                    ft.Text("العميل:", size=C.TEXT_SM, color=C.TEXT_SECONDARY),
                                    ft.Text(customer_name, size=C.TEXT_SM, color=C.TEXT_PRIMARY, weight="bold"),
                                ], spacing=8),
                                ft.Row([
                                    ft.Text("الدفع:", size=C.TEXT_SM, color=C.TEXT_SECONDARY),
                                    ft.Text(payment, size=C.TEXT_SM, color=C.COLOR_SUCCESS, weight="bold"),
                                ], spacing=8),
                                ft.Divider(color=C.DIVIDER_COLOR),
                                ft.Container(
                                    content=ft.Column([
                                        ft.Row([
                                            ft.Text("الصنف", expand=True, weight="bold", color=C.TEXT_SECONDARY, size=C.TEXT_SM),
                                            ft.Text("الكمية", width=50, weight="bold", color=C.TEXT_SECONDARY, size=C.TEXT_SM, text_align=ft.TextAlign.CENTER),
                                            ft.Text("السعر", width=60, weight="bold", color=C.TEXT_SECONDARY, size=C.TEXT_SM, text_align=ft.TextAlign.CENTER),
                                            ft.Text("الإجمالي", width=70, weight="bold", color=C.TEXT_SECONDARY, size=C.TEXT_SM, text_align=ft.TextAlign.LEFT),
                                        ]),
                                        ft.Divider(height=4, color=C.DIVIDER_COLOR),
                                    ] + [
                                        ft.Row([
                                            ft.Text(i["name"], expand=True, size=C.TEXT_SM, color=C.TEXT_PRIMARY, overflow=ft.TextOverflow.ELLIPSIS),
                                            ft.Text(str(int(i["qty"])), width=50, size=C.TEXT_SM, color=C.TEXT_PRIMARY, text_align=ft.TextAlign.CENTER),
                                            ft.Text(f"{i['price']:.2f}", width=60, size=C.TEXT_SM, color=C.TEXT_PRIMARY, text_align=ft.TextAlign.CENTER),
                                            ft.Text(f"{i['subtotal']:.2f}", width=70, size=C.TEXT_SM, color=C.ACCENT, weight="bold", text_align=ft.TextAlign.LEFT),
                                        ]) for i in items_data
                                    ], spacing=6),
                                    bgcolor=C.BG_MAIN, border_radius=C.RADIUS_SM, padding=10, border=ft.border.all(1, C.BORDER_COLOR),
                                ),
                                ft.Row([
                                    ft.Text("الإجمالي:", color=C.TEXT_PRIMARY, weight="bold", size=C.TEXT_LG),
                                    ft.Text(f"{total:.2f} {C.CURRENCY}", color=C.ACCENT, weight="bold", size=C.TEXT_LG),
                                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                            ], spacing=6),
                            bgcolor=C.BG_CARD, border_radius=C.RADIUS_SM, padding=10,
                        )
                    )
                    lbl_result.value = "✅ تم العثور على الطلب"
                    lbl_result.color = C.COLOR_SUCCESS
                    order_details.visible = True
                    # حفظ البيانات للإرجاع
                    return_dlg.data = {"order": order, "items": items_data}

            finally:
                db.close()
            page.update()

        def confirm_return(e):
            if not hasattr(return_dlg, 'data') or not return_dlg.data:
                lbl_err.value = "❌ لا توجد بيانات طلب للإرجاع"
                page.update()
                return

            order_id = return_dlg.data["order"].id
            items = return_dlg.data["items"]

            db = SessionLocal()
            try:
                # إرجاع الكميات إلى المخزون
                for item in items:
                    inv = db.query(InventoryItem).filter(InventoryItem.id == item["id"]).with_for_update().first()
                    if inv:
                        inv.quantity += Decimal(str(item["qty"]))

                    # إعادة RentalItems المباعة إلى "متاح"
                    sold_status = db.query(Rental_status_choices).filter(Rental_status_choices.status == "مباع").first()
                    available_status = db.query(Rental_status_choices).filter(Rental_status_choices.status == "متاح").first()
                    if sold_status and available_status:
                        rental_items_to_return = db.query(RentalItem).filter(
                            RentalItem.item_id == item["id"],
                            RentalItem.status_id == sold_status.id
                        ).limit(int(item["qty"]))
                        for ri in rental_items_to_return:
                            ri.status_id = available_status.id

                # جلب الطلب من session الجديدة وتحديث حالته إلى "مرتجع"
                order = db.query(Order).filter(Order.id == order_id).first()
                if order:
                    returned_status = db.query(Status_order).filter(Status_order.status == "مرتجع").first()
                    if returned_status:
                        order.status_id = returned_status.id

                db.commit()

            except Exception as ex:
                lbl_err.value = f"خطأ: {str(ex)}"
                page.update()
                db.rollback()
                return
            finally:
                db.close()

            return_dlg.open = False
            refresh_products()
            show_snack(f"✅ تم إرجاع الطلب #{order_id}", C.COLOR_SUCCESS)

        return_dlg = ft.AlertDialog(
            modal=True, bgcolor=C.BG_CARD,
            title=ft.Text("🔄 إرجاع طلب", weight="bold", color=C.TEXT_PRIMARY),
            content=ft.Container(width=500, padding=10,
                content=ft.Column([
                    ft.Row([
                        ft.Container(txt_order_id, expand=True),
                        ft.FilledButton("بحث", icon=ft.Icons.SEARCH,
                                        style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN),
                                        on_click=do_search),
                    ], spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    lbl_result,
                    order_details,
                    lbl_err,
                ], spacing=10, scroll=ft.ScrollMode.AUTO)),
            actions=[
                ft.FilledButton("✅ تأكيد الإرجاع", on_click=confirm_return,
                                style=ft.ButtonStyle(bgcolor=C.COLOR_SUCCESS, color="white")),
                ft.TextButton("إلغاء",
                              on_click=lambda e: setattr(return_dlg, "open", False) or page.update(),
                              style=ft.ButtonStyle(color=C.TEXT_SECONDARY)),
            ],
        )
        return_dlg.open = True
        page.overlay.append(return_dlg)
        page.update()

    # ========== Snackbar ==========
    def show_snack(msg, color=C.COLOR_INFO):
        snack = ft.SnackBar(
            content=ft.Text(msg, color="white"), bgcolor=color, duration=3000)
        page.overlay.append(snack)
        snack.open = True
        page.update()

    # ========== تهيئة ==========
    rebuild_cart()
    refresh_products()

    # ========== التخطيط ==========
    return ft.Row([
        # يسار: المنتجات
        ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Text("نقطة البيع", size=C.TEXT_XL, weight="bold",
                            color=C.TEXT_PRIMARY, font_family=C.FONT_BOLD),
                    ft.Container(expand=True),
                    btn_toggle_view,
                ]),
                ft.Row([search_field], spacing=8),
                ft.Container(content=cat_row, height=44),
                ft.Container(content=products_area, expand=True),
            ], spacing=8, expand=True),
            expand=True,
            padding=ft.padding.only(left=8, top=8, bottom=8, right=4),
        ),

        ft.VerticalDivider(width=1, color=C.DIVIDER_COLOR),

        # يمين: السلة
        ft.Container(
            width=320, bgcolor=C.BG_CARD,
            border=ft.border.all(1, C.BORDER_COLOR),
            border_radius=C.RADIUS_MD,
            content=ft.Column([
                # هيدر السلة
                ft.Container(
                    content=ft.Row([
                        ft.Icon(ft.Icons.SHOPPING_CART, color=C.ACCENT),
                        ft.Text("السلة", size=C.TEXT_LG, weight="bold",
                                color=C.TEXT_PRIMARY, font_family=C.FONT_BOLD),
                        ft.Container(expand=True),
                        lbl_items_count,
                    ], spacing=8),
                    padding=ft.padding.symmetric(horizontal=16, vertical=12),
                    border=ft.border.only(bottom=ft.BorderSide(1, C.BORDER_COLOR)),
                ),
                # العميل
                ft.Container(
                    content=ft.Row([
                        ft.Icon(ft.Icons.PERSON_OUTLINE, color=C.TEXT_HINT, size=16),
                        lbl_customer,
                        ft.Container(expand=True),
                        ft.TextButton("تغيير",
                                      style=ft.ButtonStyle(color=C.ACCENT),
                                      on_click=lambda e: open_customer_dialog()),
                    ], spacing=6),
                    padding=ft.padding.symmetric(horizontal=16, vertical=8),
                    bgcolor=ft.Colors.with_opacity(0.05, C.ACCENT),
                    border=ft.border.only(bottom=ft.BorderSide(1, C.BORDER_COLOR)),
                ),
                # السلة
                ft.Container(content=cart_list, expand=True, padding=8),
                # الإجمالي وأزرار
                ft.Container(
                    content=ft.Column([
                        ft.Divider(color=C.DIVIDER_COLOR),
                        ft.Row([
                            ft.Text("الإجمالي:", size=C.TEXT_MD,
                                    color=C.TEXT_SECONDARY, weight="bold"),
                            ft.Container(expand=True),
                            lbl_total,
                        ]),
                        ft.Divider(height=6, color="transparent"),
                        ft.Row([
                            ft.OutlinedButton(
                                "خصم", icon=ft.Icons.DISCOUNT,
                                style=ft.ButtonStyle(
                                    color=C.COLOR_WARNING,
                                    side=ft.BorderSide(1, C.COLOR_WARNING)),
                                on_click=lambda e: open_discount_dialog(),
                                expand=True,
                            ),
                            ft.OutlinedButton(
                                "مسح", icon=ft.Icons.CLEAR_ALL,
                                style=ft.ButtonStyle(
                                    color=C.COLOR_ERROR,
                                    side=ft.BorderSide(1, C.COLOR_ERROR)),
                                on_click=lambda e: (
                                    cart.clear(),
                                    discount_state.update({"value": 0.0}),
                                    rebuild_cart(),
                                    refresh_products(),
                                ),
                                expand=True,
                            ),
                        ], spacing=8),
                        ft.Divider(height=4, color="transparent"),
                        ft.FilledButton(
                            "💳 إتمام البيع",
                            on_click=lambda e: open_checkout_dialog(),
                            style=ft.ButtonStyle(bgcolor=C.ACCENT, color=C.BG_MAIN),
                            width=float("inf"),
                        ),
                        ft.OutlinedButton(
                            "🔄 إرجاع طلب",
                            icon=ft.Icons.UNDO,
                            style=ft.ButtonStyle(
                                color=C.COLOR_INFO,
                                side=ft.BorderSide(1, C.COLOR_INFO)),
                            on_click=lambda e: open_return_dialog(),
                            width=float("inf"),
                        ),
                    ], spacing=6),
                    padding=ft.padding.symmetric(horizontal=16, vertical=12),
                    border=ft.border.only(top=ft.BorderSide(1, C.BORDER_COLOR)),
                ),
            ], spacing=0, expand=True),
        ),
    ], expand=True, spacing=0)