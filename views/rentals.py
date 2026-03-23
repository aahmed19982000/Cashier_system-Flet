import flet as ft

def RentalsView(page: ft.Page, current_user: dict):
    return ft.Column([
        ft.Text("الإيجار", size=26, weight="bold"),
        ft.Divider(height=10, color="transparent"),
        ft.Text("هذه الصفحة قيد الإنشاء...", color=ft.Colors.GREY_500, size=16),
    ])