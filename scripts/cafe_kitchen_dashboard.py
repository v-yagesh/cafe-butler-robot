#!/usr/bin/env python3

import tkinter as tk
from tkinter import messagebox
import json
import time
from pathlib import Path

import cafe_order_manager as manager


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

ROBOT_STATUS_FILE = (
    Path.home() / ".ros" / "cafe_butler" / "robot_status.json"
)

REFRESH_INTERVAL = 1000

KITCHEN_TIMEOUT = 25
CUSTOMER_TIMEOUT = 25


# --------------------------------------------------
# ROBOT STATUS
# --------------------------------------------------

def get_robot_status():

    default = {
        "status": "UNKNOWN",
        "location": "UNKNOWN"
    }

    if not ROBOT_STATUS_FILE.exists():
        return default

    try:

        with ROBOT_STATUS_FILE.open("r") as file:
            data = json.load(file)

        return {
            "status": data.get("status", "UNKNOWN"),
            "location": data.get("location", "UNKNOWN")
        }

    except (OSError, json.JSONDecodeError):

        return default


# --------------------------------------------------
# KITCHEN DASHBOARD
# --------------------------------------------------

class KitchenDashboard:

    def __init__(self, root):

        self.root = root

        self.root.title("Cafe Butler - Kitchen Dashboard")

        self.root.geometry("1150x750")

        self.root.configure(bg="#edf0f4")

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self.close_dashboard
        )

        self.robot_status = get_robot_status()

        self.order_cards = {}

        self.refresh_job = None

        self.create_header()

        self.create_robot_panel()

        self.create_order_area()

        self.refresh_dashboard()

    # --------------------------------------------------
    # HEADER
    # --------------------------------------------------

    def create_header(self):

        header = tk.Frame(
            self.root,
            bg="#263238",
            height=75
        )

        header.pack(fill="x")

        tk.Label(
            header,
            text="CAFE BUTLER",
            font=("Arial", 23, "bold"),
            bg="#263238",
            fg="white"
        ).pack(
            side="left",
            padx=25,
            pady=18
        )

        tk.Label(
            header,
            text="KITCHEN DASHBOARD",
            font=("Arial", 15, "bold"),
            bg="#263238",
            fg="#ffc107"
        ).pack(
            side="right",
            padx=25
        )

    # --------------------------------------------------
    # ROBOT STATUS PANEL
    # --------------------------------------------------

    def create_robot_panel(self):

        self.robot_frame = tk.Frame(
            self.root,
            bg="white",
            bd=1,
            relief="solid"
        )

        self.robot_frame.pack(
            fill="x",
            padx=20,
            pady=15
        )

        self.robot_label = tk.Label(
            self.robot_frame,
            text="ROBOT STATUS: UNKNOWN",
            font=("Arial", 14, "bold"),
            bg="white",
            fg="#263238"
        )

        self.robot_label.pack(
            side="left",
            padx=20,
            pady=18
        )

        self.location_label = tk.Label(
            self.robot_frame,
            text="LOCATION: UNKNOWN",
            font=("Arial", 14, "bold"),
            bg="white",
            fg="#263238"
        )

        self.location_label.pack(
            side="right",
            padx=20
        )

    # --------------------------------------------------
    # ORDER AREA
    # --------------------------------------------------

    def create_order_area(self):

        heading = tk.Label(
            self.root,
            text="CUSTOMER ORDERS",
            font=("Arial", 18, "bold"),
            bg="#edf0f4",
            fg="#263238"
        )

        heading.pack(
            anchor="w",
            padx=25,
            pady=5
        )

        container = tk.Frame(
            self.root,
            bg="#edf0f4"
        )

        container.pack(
            fill="both",
            expand=True,
            padx=20,
            pady=10
        )

        self.canvas = tk.Canvas(
            container,
            bg="#edf0f4",
            highlightthickness=0
        )

        scrollbar = tk.Scrollbar(
            container,
            orient="vertical",
            command=self.canvas.yview
        )

        self.cards_frame = tk.Frame(
            self.canvas,
            bg="#edf0f4"
        )

        self.cards_frame.bind(
            "<Configure>",
            lambda event: self.canvas.configure(
                scrollregion=self.canvas.bbox("all")
            )
        )

        self.canvas_window = self.canvas.create_window(
            (0, 0),
            window=self.cards_frame,
            anchor="nw"
        )

        self.canvas.configure(
            yscrollcommand=scrollbar.set
        )

        self.canvas.pack(
            side="left",
            fill="both",
            expand=True
        )

        scrollbar.pack(
            side="right",
            fill="y"
        )

        self.canvas.bind(
            "<Configure>",
            self.resize_cards
        )

    # --------------------------------------------------
    # RESIZE ORDER AREA
    # --------------------------------------------------

    def resize_cards(self, event):

        self.canvas.itemconfigure(
            self.canvas_window,
            width=event.width
        )

    # --------------------------------------------------
    # KITCHEN CONFIRMATION
    # --------------------------------------------------

    def confirm_food_received(self, order_id):

        order = manager.get_order(order_id)

        if order is None:

            messagebox.showerror(
                "Order Error",
                "Order not found."
            )

            return

        if order["status"] == "CANCELLED":

            messagebox.showwarning(
                "Cancelled Order",
                "This order has already been cancelled."
            )

            return

        if order["status"] != "READY":

            messagebox.showwarning(
                "Not Ready",
                "Food is not ready yet."
            )

            return

        if order.get("kitchen_confirmed", False):
            return

        robot = get_robot_status()

        if robot["location"].upper() != "KITCHEN":

            messagebox.showwarning(
                "Robot Not At Kitchen",
                "Wait until the robot reaches the kitchen."
            )

            return

        now = time.time()

        deadline = order.get(
            "kitchen_confirmation_deadline"
        )

        if deadline is None:

            messagebox.showwarning(
                "Confirmation Timeout",
                "Kitchen confirmation deadline is unavailable."
            )

            return

        if now > deadline:

            manager.update_order_fields(
                order_id,
                {
                    "kitchen_confirmation_timed_out": True,
                    "kitchen_confirmation_timeout_at": now
                }
            )

            messagebox.showwarning(
                "Timeout",
                "The 25-second kitchen confirmation period has expired."
            )

            self.refresh_dashboard()

            return

        manager.update_order_fields(
            order_id,
            {
                "kitchen_confirmed": True,
                "kitchen_confirmed_at": now,
                "kitchen_confirmation_deadline": None,
                "kitchen_confirmation_timed_out": False
            }
        )

        messagebox.showinfo(
            "Confirmed",
            (
                f"Food received by robot.\n\n"
                f"Order: {order_id}\n"
                f"Table: {order['table']}"
            )
        )

        self.refresh_dashboard()

    # --------------------------------------------------
    # CREATE ORDER CARD
    # --------------------------------------------------

    def create_order_card(self, order):

        order_id = order["order_id"]

        card = tk.Frame(
            self.cards_frame,
            bg="white",
            bd=1,
            relief="solid"
        )

        card.pack(
            fill="x",
            padx=5,
            pady=8
        )

        title = tk.Label(
            card,
            text=f"ORDER {order_id}  |  TABLE {order['table']}",
            font=("Arial", 17, "bold"),
            bg="white",
            fg="#263238"
        )

        title.pack(
            anchor="w",
            padx=15,
            pady=(12, 5)
        )

        tk.Label(
            card,
            text=f"TOTAL: Rs. {order['total']}",
            font=("Arial", 12, "bold"),
            bg="white",
            fg="#37474f"
        ).pack(
            anchor="w",
            padx=15
        )

        items_text = "\n".join(
            f"{food}  x  {quantity}"
            for food, quantity in order["items"].items()
        )

        tk.Label(
            card,
            text=items_text,
            font=("Arial", 12),
            bg="white",
            fg="#455a64",
            justify="left"
        ).pack(
            anchor="w",
            padx=15,
            pady=8
        )

        status_label = tk.Label(
            card,
            text="",
            font=("Arial", 12, "bold"),
            bg="white"
        )

        status_label.pack(
            anchor="w",
            padx=15,
            pady=5
        )

        timer_label = tk.Label(
            card,
            text="",
            font=("Arial", 11, "bold"),
            bg="white"
        )

        timer_label.pack(
            anchor="w",
            padx=15,
            pady=3
        )

        button = tk.Button(
            card,
            text="FOOD RECEIVED",
            font=("Arial", 11, "bold"),
            bg="#087f3e",
            fg="white",
            activebackground="#05632f",
            activeforeground="white",
            relief="flat",
            padx=20,
            pady=10,
            command=lambda oid=order_id:
                self.confirm_food_received(oid)
        )

        button.pack(
            anchor="w",
            padx=15,
            pady=(5, 15)
        )

        self.order_cards[order_id] = {
            "card": card,
            "status": status_label,
            "timer": timer_label,
            "button": button
        }

    # --------------------------------------------------
    # UPDATE ORDER CARD
    # --------------------------------------------------

    def update_order_card(self, order):

        order_id = order["order_id"]

        widgets = self.order_cards[order_id]

        status = order["status"]

        # ----------------------------------------------
        # CANCELLED ORDER
        # ----------------------------------------------

        if status == "CANCELLED":

            widgets["status"].config(
                text="ORDER STATUS: CANCELLED",
                fg="#c62828"
            )

            widgets["timer"].config(
                text="ORDER CANCELLED",
                fg="#c62828"
            )

            widgets["button"].config(
                text="CANCELLED",
                state="disabled",
                bg="#c62828"
            )

            return

        # ----------------------------------------------
        # NORMAL ORDER STATUS
        # ----------------------------------------------

        widgets["status"].config(
            text=f"ORDER STATUS: {status}"
        )

        status_colors = {
            "WAITING_FOR_KITCHEN": "#ef6c00",
            "PREPARING": "#1565c0",
            "READY": "#087f3e",
            "DELIVERING": "#1565c0",
            "DELIVERED": "#087f3e"
        }

        widgets["status"].config(
            fg=status_colors.get(status, "#263238")
        )

        now = time.time()

        # ----------------------------------------------
        # FOOD PREPARATION COUNTDOWN
        # ----------------------------------------------

        food_ready_at = order.get("food_ready_at")

        if (
            food_ready_at is not None
            and status in {
                "WAITING_FOR_KITCHEN",
                "PREPARING"
            }
        ):

            remaining = max(
                0,
                int(food_ready_at - now + 0.999)
            )

            widgets["timer"].config(
                text=f"FOOD PREPARATION: {remaining} seconds",
                fg="#1565c0"
            )

        # ----------------------------------------------
        # KITCHEN CONFIRMATION
        # ----------------------------------------------

        deadline = order.get(
            "kitchen_confirmation_deadline"
        )

        confirmed = order.get(
            "kitchen_confirmed",
            False
        )

        timed_out = order.get(
            "kitchen_confirmation_timed_out",
            False
        )

        if confirmed:

            widgets["timer"].config(
                text="FOOD RECEIVED - CONFIRMED",
                fg="#087f3e"
            )

            widgets["button"].config(
                text="CONFIRMED",
                state="disabled",
                bg="#78909c"
            )

        elif timed_out:

            widgets["timer"].config(
                text="KITCHEN CONFIRMATION TIMED OUT",
                fg="#c62828"
            )

            widgets["button"].config(
                text="TIMEOUT",
                state="disabled",
                bg="#c62828"
            )

        elif deadline is not None:

            remaining = max(
                0,
                int(deadline - now + 0.999)
            )

            widgets["timer"].config(
                text=f"KITCHEN CONFIRMATION: {remaining} seconds",
                fg="#c62828" if remaining <= 5 else "#1565c0"
            )

        else:

            widgets["timer"].config(text="")

        # ----------------------------------------------
        # BUTTON ENABLE / DISABLE
        # ----------------------------------------------

        robot = get_robot_status()

        can_confirm = (
            status == "READY"
            and not confirmed
            and not timed_out
            and robot["location"].upper() == "KITCHEN"
            and deadline is not None
            and now <= deadline
        )

        if can_confirm:

            widgets["button"].config(
                state="normal",
                text="FOOD RECEIVED",
                bg="#087f3e"
            )

        elif not confirmed and not timed_out:

            widgets["button"].config(
                state="disabled",
                text="WAITING FOR ROBOT / CONFIRMATION",
                bg="#78909c"
            )

        # ----------------------------------------------
        # CUSTOMER CONFIRMATION RESULT
        # ----------------------------------------------

        customer_timed_out = order.get(
            "customer_confirmation_timed_out",
            False
        )

        if customer_timed_out:

            robot = get_robot_status()

            if robot["location"].upper() == "KITCHEN":

                message = (
                    "CUSTOMER NO RESPONSE - "
                    "ROBOT RETURNED TO KITCHEN"
                )

            else:

                message = (
                    "CUSTOMER NO RESPONSE - "
                    "ROBOT RETURNING TO KITCHEN"
                )

            widgets["status"].config(
                text=message,
                fg="#c62828"
            )

            widgets["timer"].config(
                text=(
                    "CUSTOMER DID NOT ACCEPT DELIVERY "
                    "WITHIN 25 SECONDS"
                ),
                fg="#c62828"
            )

            widgets["button"].config(
                text="CUSTOMER NO RESPONSE",
                state="disabled",
                bg="#c62828"
            )

    # --------------------------------------------------
    # REFRESH DASHBOARD
    # --------------------------------------------------

    def refresh_dashboard(self):

        self.robot_status = get_robot_status()

        self.robot_label.config(
            text=f"ROBOT STATUS: {self.robot_status['status']}"
        )

        self.location_label.config(
            text=f"LOCATION: {self.robot_status['location']}"
        )

        try:

            all_orders = manager.get_orders()

            visible_statuses = {
                "WAITING_FOR_KITCHEN",
                "PREPARING",
                "READY",
                "DELIVERING",
                "DELIVERED",
                "CANCELLED"
            }

            for order_id, order in all_orders.items():

                if order["status"] not in visible_statuses:
                    continue

                if order_id not in self.order_cards:
                    self.create_order_card(order)

                self.update_order_card(order)

        except Exception as error:

            print(
                f"Dashboard refresh error: {error}"
            )

        self.refresh_job = self.root.after(
            REFRESH_INTERVAL,
            self.refresh_dashboard
        )

    # --------------------------------------------------
    # CLOSE DASHBOARD
    # --------------------------------------------------

    def close_dashboard(self):

        if messagebox.askyesno(
            "Close Dashboard",
            (
                "Close the kitchen dashboard?\n\n"
                "Robot delivery will continue independently."
            )
        ):

            if self.refresh_job is not None:

                try:
                    self.root.after_cancel(self.refresh_job)
                except tk.TclError:
                    pass

            self.root.destroy()


# --------------------------------------------------
# MAIN
# --------------------------------------------------

def main():

    root = tk.Tk()

    app = KitchenDashboard(root)

    root.mainloop()


if __name__ == "__main__":

    main()
