#!/usr/bin/env python3

import tkinter as tk
from tkinter import messagebox, simpledialog

import cafe_order_manager as order_manager

MENU = {
    "Pizza": 160,
    "Burger": 120,
    "French Fries": 80,
    "Cold Coffee": 100
}

TABLES = [1, 2, 3]

BG = "#f4f4f4"
HEADER = "#263238"
GREEN = "#16803c"
RED = "#c62828"
BLUE = "#2196F3"
GREY = "#607d8b"


class CafeTouchscreen:

    def __init__(self, root):

        self.root = root
        self.root.title("Cafe Butler - Customer Ordering")
        self.root.geometry("900x700")
        self.root.minsize(760, 620)
        self.root.configure(bg=BG)

        self.root.protocol("WM_DELETE_WINDOW", self.close_gui)

        self.cart = {}
        self.selected_table = None
        self.current_order_id = None

        # Store every order placed during this GUI session.
        self.tracked_order_ids = []

        # Store separate widgets for every order.
        self.order_widgets = {}

        self.poll_job = None

        self.show_menu()

    # --------------------------------------------------
    # COMMON UI
    # --------------------------------------------------

    def clear_screen(self):

        if self.poll_job is not None:
            try:
                self.root.after_cancel(self.poll_job)
            except tk.TclError:
                pass

            self.poll_job = None

        for widget in self.root.winfo_children():
            widget.destroy()

        self.order_widgets = {}

    def make_header(self, right_text="CUSTOMER ORDERING"):

        header = tk.Frame(
            self.root,
            bg=HEADER,
            height=75
        )

        header.pack(fill="x")

        tk.Label(
            header,
            text="CAFE BUTLER",
            font=("Arial", 24, "bold"),
            fg="white",
            bg=HEADER
        ).pack(side="left", padx=25, pady=15)

        tk.Label(
            header,
            text=right_text,
            font=("Arial", 14, "bold"),
            fg="#ffca28",
            bg=HEADER
        ).pack(side="right", padx=25)

    def make_button(
        self,
        parent,
        text,
        command,
        color=BLUE,
        width=28
    ):

        return tk.Button(
            parent,
            text=text,
            command=command,
            font=("Arial", 13, "bold"),
            bg=color,
            fg="white",
            activebackground=color,
            activeforeground="white",
            width=width,
            height=2,
            relief="flat",
            cursor="hand2"
        )

    # --------------------------------------------------
    # SCREEN 1: MENU
    # --------------------------------------------------

    def show_menu(self):

        self.clear_screen()
        self.make_header()

        tk.Label(
            self.root,
            text="Welcome! Select your food",
            font=("Arial", 22, "bold"),
            bg=BG
        ).pack(pady=20)

        self.quantity_labels = {}

        menu_frame = tk.Frame(
            self.root,
            bg=BG
        )

        menu_frame.pack(pady=5)

        for index, (food, price) in enumerate(MENU.items()):

            card = tk.Frame(
                menu_frame,
                bg="white",
                bd=1,
                relief="solid",
                width=280,
                height=125
            )

            card.grid(
                row=index // 2,
                column=index % 2,
                padx=12,
                pady=10
            )

            card.pack_propagate(False)

            tk.Label(
                card,
                text=food,
                font=("Arial", 17, "bold"),
                bg="white"
            ).pack(pady=(10, 2))

            tk.Label(
                card,
                text=f"Rs. {price}",
                font=("Arial", 14),
                bg="white"
            ).pack()

            controls = tk.Frame(
                card,
                bg="white"
            )

            controls.pack(pady=8)

            tk.Button(
                controls,
                text="-",
                width=4,
                command=lambda f=food: self.change_qty(f, -1)
            ).pack(side="left", padx=5)

            quantity = tk.Label(
                controls,
                text=str(self.cart.get(food, 0)),
                font=("Arial", 14, "bold"),
                bg="white",
                width=3
            )

            quantity.pack(side="left")

            self.quantity_labels[food] = quantity

            tk.Button(
                controls,
                text="+",
                width=4,
                command=lambda f=food: self.change_qty(f, 1)
            ).pack(side="left", padx=5)

        self.total_label = tk.Label(
            self.root,
            text="Cart Total: Rs. 0",
            font=("Arial", 20, "bold"),
            bg=BG
        )

        self.total_label.pack(pady=18)

        self.update_cart_total()

        self.make_button(
            self.root,
            "SELECT TABLE",
            self.show_tables,
            GREEN
        ).pack(pady=5)

        self.make_button(
            self.root,
            "CANCEL AN EXISTING ORDER",
            self.cancel_by_order_id,
            RED
        ).pack(pady=5)

        self.make_button(
            self.root,
            "VIEW MY ORDERS",
            self.show_all_orders,
            BLUE
        ).pack(pady=5)

    def change_qty(self, food, amount):

        quantity = max(
            0,
            self.cart.get(food, 0) + amount
        )

        if quantity:
            self.cart[food] = quantity
        else:
            self.cart.pop(food, None)

        self.quantity_labels[food].config(
            text=str(quantity)
        )

        self.update_cart_total()

    def update_cart_total(self):

        total = sum(
            MENU[food] * quantity
            for food, quantity in self.cart.items()
        )

        if hasattr(self, "total_label"):
            self.total_label.config(
                text=f"Cart Total: Rs. {total}"
            )

    # --------------------------------------------------
    # SCREEN 2: TABLE SELECTION
    # --------------------------------------------------

    def show_tables(self):

        if not self.cart:

            messagebox.showwarning(
                "Empty cart",
                "Please select at least one food item."
            )

            return

        self.clear_screen()
        self.make_header()

        tk.Label(
            self.root,
            text="Select Your Table",
            font=("Arial", 22, "bold"),
            bg=BG
        ).pack(pady=20)

        occupied = set(
            order_manager.get_occupied_tables()
        )

        legend = tk.Frame(
            self.root,
            bg=BG
        )

        legend.pack(pady=8)

        tk.Label(
            legend,
            text="GREEN = Available",
            fg=GREEN,
            font=("Arial", 13, "bold"),
            bg=BG
        ).pack(side="left", padx=15)

        tk.Label(
            legend,
            text="RED = Occupied",
            fg=RED,
            font=("Arial", 13, "bold"),
            bg=BG
        ).pack(side="left", padx=15)

        frame = tk.Frame(
            self.root,
            bg=BG
        )

        frame.pack(pady=30)

        for table in TABLES:

            is_occupied = table in occupied

            color = RED if is_occupied else GREEN

            status = (
                "OCCUPIED"
                if is_occupied
                else "AVAILABLE"
            )

            button = tk.Button(
                frame,
                text=f"TABLE {table}\n\n{status}",
                font=("Arial", 16, "bold"),
                bg=color,
                fg="white",
                activebackground=color,
                width=13,
                height=4,
                relief="flat",
                state="disabled" if is_occupied else "normal",
                command=lambda t=table: self.select_table(t)
            )

            button.pack(side="left", padx=10)

        self.make_button(
            self.root,
            "BACK TO MENU",
            self.show_menu,
            GREY
        ).pack(pady=20)

    def select_table(self, table):

        if table in set(order_manager.get_occupied_tables()):

            messagebox.showwarning(
                "Table occupied",
                f"Table {table} is already occupied."
            )

            self.show_tables()
            return

        self.selected_table = table
        self.show_confirmation()

    # --------------------------------------------------
    # SCREEN 3: CONFIRMATION
    # --------------------------------------------------

    def show_confirmation(self):

        self.clear_screen()
        self.make_header()

        tk.Label(
            self.root,
            text="Confirm Your Order",
            font=("Arial", 22, "bold"),
            bg=BG
        ).pack(pady=20)

        tk.Label(
            self.root,
            text=f"Selected Table: {self.selected_table}",
            font=("Arial", 17, "bold"),
            bg=BG
        ).pack(pady=10)

        total = 0

        for food, quantity in self.cart.items():

            amount = MENU[food] * quantity
            total += amount

            tk.Label(
                self.root,
                text=f"{food} x {quantity} = Rs. {amount}",
                font=("Arial", 14),
                bg=BG
            ).pack(pady=5)

        tk.Label(
            self.root,
            text=f"TOTAL: Rs. {total}",
            font=("Arial", 21, "bold"),
            bg=BG
        ).pack(pady=20)

        self.make_button(
            self.root,
            "CONFIRM ORDER",
            self.place_order,
            GREEN
        ).pack(pady=8)

        self.make_button(
            self.root,
            "BACK TO TABLES",
            self.show_tables,
            GREY
        ).pack(pady=8)

    # --------------------------------------------------
    # SCREEN 4: PLACE ORDER
    # --------------------------------------------------

    def place_order(self):

        try:

            order = order_manager.create_order(
                self.selected_table,
                self.cart
            )

        except (ValueError, RuntimeError, OSError) as exc:

            messagebox.showerror(
                "Could not place order",
                str(exc)
            )

            self.show_tables()
            return

        self.current_order_id = order["order_id"]

        if order["order_id"] not in self.tracked_order_ids:
            self.tracked_order_ids.append(order["order_id"])

        self.cart = {}

        self.show_order_placed(order)

    # --------------------------------------------------
    # SHOW ALL ORDERS
    # --------------------------------------------------

    def show_order_placed(self, order):

        self.show_all_orders()

    def show_all_orders(self):

        self.clear_screen()
        self.make_header()

        tk.Label(
            self.root,
            text="YOUR ORDERS",
            font=("Arial", 23, "bold"),
            bg=BG
        ).pack(pady=15)

        tk.Label(
            self.root,
            text="Track and accept each delivery separately.",
            font=("Arial", 12),
            bg=BG
        ).pack(pady=5)

        container = tk.Frame(
            self.root,
            bg=BG
        )

        container.pack(
            fill="both",
            expand=True,
            padx=20,
            pady=10
        )

        canvas = tk.Canvas(
            container,
            bg=BG,
            highlightthickness=0
        )

        scrollbar = tk.Scrollbar(
            container,
            orient="vertical",
            command=canvas.yview
        )

        cards_frame = tk.Frame(
            canvas,
            bg=BG
        )

        cards_frame.bind(
            "<Configure>",
            lambda event: canvas.configure(
                scrollregion=canvas.bbox("all")
            )
        )

        canvas.create_window(
            (0, 0),
            window=cards_frame,
            anchor="nw"
        )

        canvas.configure(
            yscrollcommand=scrollbar.set
        )

        canvas.pack(
            side="left",
            fill="both",
            expand=True
        )

        scrollbar.pack(
            side="right",
            fill="y"
        )

        # Show all tracked orders, including earlier orders.
        for order_id in self.tracked_order_ids:

            saved_order = order_manager.get_order(order_id)

            if saved_order is None:
                continue

            card = tk.Frame(
                cards_frame,
                bg="white",
                bd=1,
                relief="solid"
            )

            card.pack(
                fill="x",
                padx=5,
                pady=6
            )

            tk.Label(
                card,
                text=(
                    f"ORDER {order_id}  |  "
                    f"TABLE {saved_order['table']}"
                ),
                font=("Arial", 15, "bold"),
                bg="white",
                fg=HEADER
            ).pack(
                anchor="w",
                padx=15,
                pady=(10, 3)
            )

            tk.Label(
                card,
                text=f"TOTAL: Rs. {saved_order['total']}",
                font=("Arial", 12),
                bg="white"
            ).pack(
                anchor="w",
                padx=15
            )

            items_text = "\n".join(
                f"{food} x {quantity}"
                for food, quantity in saved_order["items"].items()
            )

            tk.Label(
                card,
                text=items_text,
                font=("Arial", 11),
                bg="white",
                justify="left"
            ).pack(
                anchor="w",
                padx=15,
                pady=5
            )

            status_label = tk.Label(
                card,
                text="Checking status...",
                font=("Arial", 12, "bold"),
                bg="white",
                fg=GREY
            )

            status_label.pack(
                anchor="w",
                padx=15,
                pady=5
            )

            accept_button = self.make_button(
                card,
                (
                    f"ACCEPT DELIVERY — ORDER {order_id} "
                    f"— TABLE {saved_order['table']}"
                ),
                lambda oid=order_id: self.accept_delivery(oid),
                GREEN,
                width=48
            )

            # Keep hidden until this order is DELIVERING.
            accept_button.pack_forget()

            self.order_widgets[order_id] = {
                "status": status_label,
                "button": accept_button
            }

        self.make_button(
            self.root,
            "CANCEL AN ORDER",
            self.cancel_by_order_id,
            RED
        ).pack(pady=5)

        self.make_button(
            self.root,
            "NEW CUSTOMER",
            self.new_customer,
            BLUE
        ).pack(pady=5)

        self.make_button(
            self.root,
            "BACK TO MENU",
            self.show_menu,
            GREY
        ).pack(pady=5)

        self.poll_order_status()

    # --------------------------------------------------
    # LIVE ORDER STATUS
    # --------------------------------------------------

    def poll_order_status(self):

        if not self.order_widgets:
            return

        for order_id in list(self.order_widgets.keys()):

            try:

                order = order_manager.get_order(order_id)

            except Exception as exc:

                print(
                    f"Could not read order {order_id}: {exc}"
                )

                continue

            if order is None:
                continue

            widgets = self.order_widgets[order_id]

            status = order["status"]

            button = widgets["button"]

            if status == "DELIVERING":

                widgets["status"].config(
                    text="ORDER STATUS: DELIVERY ARRIVED",
                    fg=GREEN
                )

                if not button.winfo_manager():
                    button.pack(
                        anchor="w",
                        padx=15,
                        pady=(5, 12)
                    )

                button.config(state="normal")

            elif status == "DELIVERED":

                button.pack_forget()

                widgets["status"].config(
                    text="ORDER STATUS: DELIVERED - THANK YOU!",
                    fg=GREEN
                )

            elif status == "CANCELLED":

                button.pack_forget()

                widgets["status"].config(
                    text="ORDER STATUS: CANCELLED",
                    fg=RED
                )

            elif order.get("customer_confirmation_timed_out", False):

                button.pack_forget()

                widgets["status"].config(
                    text="CUSTOMER NO RESPONSE",
                    fg=RED
                )

            else:

                button.pack_forget()

                readable = status.replace(
                    "_",
                    " "
                ).title()

                widgets["status"].config(
                    text=f"ORDER STATUS: {readable}",
                    fg=GREY
                )

        self.poll_job = self.root.after(
            1000,
            self.poll_order_status
        )

    # --------------------------------------------------
    # CUSTOMER ACCEPTANCE
    # --------------------------------------------------

    def accept_delivery(self, order_id):

        try:

            order = order_manager.get_order(order_id)

            if not order:

                messagebox.showerror(
                    "Order Not Found",
                    f"Order {order_id} was not found."
                )

                return

            if order["status"] != "DELIVERING":

                messagebox.showwarning(
                    "Delivery Not Ready",
                    f"Order {order_id} is not awaiting acceptance."
                )

                return

            order_manager.update_order_status(
                order_id,
                "DELIVERED"
            )

            widgets = self.order_widgets.get(order_id)

            if widgets:

                widgets["button"].pack_forget()

                widgets["status"].config(
                    text="ORDER STATUS: DELIVERED - THANK YOU!",
                    fg=GREEN
                )

            messagebox.showinfo(
                "Delivery Accepted",
                (
                    f"Order {order_id} for "
                    f"Table {order['table']} accepted."
                )
            )

        except (ValueError, RuntimeError, OSError) as exc:

            messagebox.showerror(
                "Could Not Accept Delivery",
                str(exc)
            )

    # --------------------------------------------------
    # CANCELLATION
    # --------------------------------------------------

    def cancel_by_order_id(self):

        order_id = simpledialog.askstring(
            "Cancel Order",
            "Enter your 3-digit Order ID:"
        )

        if order_id is None or not order_id.strip():
            return

        order_id = order_id.strip()

        order = order_manager.get_order(order_id)

        if order is None:

            messagebox.showerror(
                "Order Not Found",
                f"Order {order_id} does not exist."
            )

            return

        if order["status"] in {
            "CANCELLED",
            "COMPLETED",
            "DELIVERED"
        }:

            messagebox.showinfo(
                "Order Status",
                f"Order {order_id} is already {order['status']}."
            )

            return

        if not messagebox.askyesno(
            "Confirm Cancellation",
            (
                f"Cancel Order {order_id} "
                f"for Table {order['table']}?"
            )
        ):
            return

        try:

            order_manager.update_order_status(
                order_id,
                "CANCELLED"
            )

        except (ValueError, RuntimeError, OSError) as exc:

            messagebox.showerror(
                "Cancellation Failed",
                str(exc)
            )

            return

        messagebox.showinfo(
            "Order Cancelled",
            f"Order {order_id} has been cancelled."
        )

        # Refresh order cards if currently viewing them.
        if self.order_widgets:
            self.show_all_orders()
        else:
            self.show_menu()

    # --------------------------------------------------
    # NEW CUSTOMER
    # --------------------------------------------------

    def new_customer(self):

        self.cart = {}
        self.selected_table = None
        self.current_order_id = None

        # Do not clear tracked_order_ids.
        # Previous orders must remain available for acceptance.
        self.show_menu()

    # --------------------------------------------------
    # CLOSE GUI
    # --------------------------------------------------

    def close_gui(self):

        if messagebox.askyesno(
            "Exit Cafe Butler",
            (
                "Close the customer ordering window?\n\n"
                "Orders and robot delivery continue in "
                "the separate ROS 2 processes."
            )
        ):

            if self.poll_job is not None:

                try:
                    self.root.after_cancel(self.poll_job)
                except tk.TclError:
                    pass

            self.root.destroy()


# --------------------------------------------------
# RUN
# --------------------------------------------------

if __name__ == "__main__":

    root = tk.Tk()

    app = CafeTouchscreen(root)

    root.mainloop()
