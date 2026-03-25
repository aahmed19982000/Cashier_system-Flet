from fpdf import FPDF
import os
from datetime import datetime

class RentalInvoicePDF(FPDF):
    def __init__(self):
        super().__init__()
        # UTF-8 encoding
        self.encoding = 'utf-8'

    def header(self):
        try:
            self.set_font('Arial', 'B', 16)
            self.cell(0, 10, 'Invoice', 0, 1, 'C')
            self.ln(10)
        except:
            pass

    def footer(self):
        try:
            self.set_y(-15)
            self.set_font('Arial', 'I', 8)
            self.cell(0, 10, f'Page {self.page_no()}', 0, 0, 'C')
        except:
            pass

    def add_invoice_details(self, order_data):
        try:
            self.set_font('Arial', '', 12)

            # Customer information
            customer_text = f"Customer: {order_data['customer_name']} | Phone: {order_data['customer_phone']}"
            self.cell(0, 10, customer_text, 0, 1)
            self.ln(5)

            # Item information
            item_text = f"Item: {order_data['item_name']} (UID: {order_data['uid']})"
            self.cell(0, 10, item_text, 0, 1)
            
            if order_data["size"]:
                self.cell(0, 10, f"Size: {order_data['size']}", 0, 1)
            if order_data["color"]:
                self.cell(0, 10, f"Color: {order_data['color']}", 0, 1)
            if order_data["pants_size"]:
                self.cell(0, 10, f"Pants Size: {order_data['pants_size']}", 0, 1)
            self.ln(5)

            # Dates
            self.cell(0, 10, f"Rental Date: {order_data['rental_date']}", 0, 1)
            self.cell(0, 10, f"Return Date: {order_data['return_date']}", 0, 1)
            self.ln(5)

            # Financial
            self.cell(0, 10, f"Rental Price: {order_data['total_price']:.2f} SR", 0, 1)
            self.cell(0, 10, f"Deposit: {order_data['deposit_amount']:.2f} SR", 0, 1)
            if order_data["penalty"] > 0:
                self.cell(0, 10, f"Penalty: {order_data['penalty']:.2f} SR", 0, 1)
            total = order_data["total_price"] + order_data["penalty"]
            self.cell(0, 10, f"Total: {total:.2f} SR", 0, 1)
            self.ln(5)

            # Notes
            if order_data["notes"]:
                self.cell(0, 10, f"Notes: {order_data['notes']}", 0, 1)
        except Exception as e:
            print(f"Error in add_invoice_details: {e}")

def generate_rental_invoice(order_data, output_path):
    try:
        pdf = RentalInvoicePDF()
        pdf.add_page()
        pdf.add_invoice_details(order_data)
        pdf.output(output_path)
        return output_path
    except Exception as e:
        print(f"Error generating invoice: {e}")
        # حتى لو حدث خطأ، لا نرفع الاستثناء لأن الفاتورة ليست حرجة
        return None
