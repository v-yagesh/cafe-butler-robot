#!/usr/bin/env python3

import json
import os
import tempfile
import fcntl
import time

from contextlib import contextmanager
from pathlib import Path
from threading import RLock


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

ORDER_FILE = (
    Path.home() / ".ros" / "cafe_butler" / "cafe_orders.json"
)

TABLES = [1, 2, 3]

MENU = {
    "Pizza": 160,
    "Burger": 120,
    "French Fries": 80,
    "Cold Coffee": 100
}

FOOD_PREPARATION_TIME = 25.0
KITCHEN_CONFIRMATION_TIMEOUT = 25.0
CUSTOMER_CONFIRMATION_TIMEOUT = 25.0

LOCK_FILE = ORDER_FILE.with_suffix(".lock")

_lock = RLock()


# --------------------------------------------------
# ORDER STATUS DEFINITIONS
# --------------------------------------------------

ACTIVE_STATUSES = {
    "WAITING_FOR_KITCHEN",
    "PREPARING",
    "READY",
    "DELIVERING"
}

FINAL_STATUSES = {
    "DELIVERED",
    "CANCELLED",
    "COMPLETED"
}

ALLOWED_TRANSITIONS = {

    "WAITING_FOR_KITCHEN": {
        "PREPARING",
        "CANCELLED"
    },

    "PREPARING": {
        "READY",
        "CANCELLED"
    },

    "READY": {
        "DELIVERING",
        "CANCELLED"
    },

    "DELIVERING": {
        "DELIVERED",
        "CANCELLED"
    },

    "DELIVERED": {
        "COMPLETED"
    },

    "CANCELLED": set(),

    "COMPLETED": set()
}


# --------------------------------------------------
# FILE LOCKING
# --------------------------------------------------

@contextmanager
def _file_lock():

    LOCK_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with _lock:

        with LOCK_FILE.open("a") as lock_file:

            fcntl.flock(
                lock_file.fileno(),
                fcntl.LOCK_EX
            )

            try:
                yield

            finally:

                fcntl.flock(
                    lock_file.fileno(),
                    fcntl.LOCK_UN
                )


# --------------------------------------------------
# EMPTY DATABASE
# --------------------------------------------------

def _empty_data():

    return {
        "next_order_id": 1,
        "orders": {},
        "occupied_tables": []
    }


# --------------------------------------------------
# READ ORDER DATABASE
# --------------------------------------------------

def _read_data():

    if (
        not ORDER_FILE.exists()
        or ORDER_FILE.stat().st_size == 0
    ):

        return _empty_data()

    try:

        with ORDER_FILE.open("r") as file:
            data = json.load(file)

        if not isinstance(data, dict):
            return _empty_data()

        data.setdefault("next_order_id", 1)
        data.setdefault("orders", {})
        data.setdefault("occupied_tables", [])

        return data

    except (json.JSONDecodeError, OSError):

        raise RuntimeError(
            f"Could not read order data safely: {ORDER_FILE}"
        )


# --------------------------------------------------
# WRITE ORDER DATABASE
# --------------------------------------------------

def _write_data(data):

    ORDER_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temp_path = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="w",
            dir=ORDER_FILE.parent,
            delete=False
        ) as file:

            json.dump(
                data,
                file,
                indent=4
            )

            file.flush()
            os.fsync(file.fileno())

            temp_path = file.name

        os.replace(
            temp_path,
            ORDER_FILE
        )

    finally:

        if (
            temp_path
            and os.path.exists(temp_path)
        ):

            os.remove(temp_path)


# --------------------------------------------------
# SYNCHRONIZE OCCUPIED TABLES
# --------------------------------------------------

def _get_occupied_from_orders(data):

    occupied = []

    for order in data["orders"].values():

        if order.get("status") in ACTIVE_STATUSES:

            table = int(order["table"])

            if table not in occupied:
                occupied.append(table)

    return occupied


# --------------------------------------------------
# GET ALL ORDERS
# --------------------------------------------------

def get_orders():

    with _file_lock():

        return _read_data()["orders"]


# --------------------------------------------------
# GET ONE ORDER
# --------------------------------------------------

def get_order(order_id):

    with _file_lock():

        data = _read_data()

        return data["orders"].get(str(order_id))


# --------------------------------------------------
# GET ACTIVE ORDERS
# --------------------------------------------------

def get_active_orders():

    with _file_lock():

        data = _read_data()

        return {
            order_id: order
            for order_id, order in data["orders"].items()
            if order["status"] in ACTIVE_STATUSES
        }


# --------------------------------------------------
# GET ORDERS BY STATUS
# --------------------------------------------------

def get_orders_by_status(status):

    with _file_lock():

        data = _read_data()

        return {
            order_id: order
            for order_id, order in data["orders"].items()
            if order["status"] == status
        }


# --------------------------------------------------
# GET OCCUPIED TABLES
# --------------------------------------------------

def get_occupied_tables():

    with _file_lock():

        data = _read_data()

        occupied = _get_occupied_from_orders(data)

        # Repair the stored occupied-table list.
        data["occupied_tables"] = occupied

        _write_data(data)

        return occupied.copy()


# --------------------------------------------------
# CREATE NEW ORDER
# --------------------------------------------------

def create_order(table, items):

    with _file_lock():

        data = _read_data()

        table = int(table)

        if table not in TABLES:
            raise ValueError("Invalid table number.")

        # Recalculate from active orders.
        data["occupied_tables"] = _get_occupied_from_orders(data)

        if table in data["occupied_tables"]:

            raise ValueError(
                f"Table {table} is already occupied."
            )

        if not items:

            raise ValueError(
                "Order cannot be empty."
            )

        clean_items = {}

        for food, quantity in items.items():

            if food not in MENU:

                raise ValueError(
                    f"Unknown menu item: {food}"
                )

            quantity = int(quantity)

            if quantity <= 0:

                raise ValueError(
                    "Quantity must be positive."
                )

            clean_items[food] = quantity

        total = sum(
            MENU[food] * quantity
            for food, quantity in clean_items.items()
        )

        order_id = (
            f"{int(data['next_order_id']):03d}"
        )

        now = time.time()

        order = {

            "order_id": order_id,

            "table": table,

            "items": clean_items,

            "total": total,

            "status": "WAITING_FOR_KITCHEN",

            "created_at": now,

            "prep_started_at": now,

            "food_ready_at": (
                now + FOOD_PREPARATION_TIME
            ),

            "status_updated_at": now,

            "status_history": [
                {
                    "status": "WAITING_FOR_KITCHEN",
                    "timestamp": now
                }
            ],

            "kitchen_confirmed": False,

            "customer_confirmed": False,

            "kitchen_confirmation_deadline": None,

            "customer_confirmation_deadline": None,

            "kitchen_confirmation_timed_out": False,

            "customer_confirmation_timed_out": False,

            "batch_id": None,

            "delivery_started_at": None,

            "delivered_at": None,

            "cancelled_at": None
        }

        data["orders"][order_id] = order

        if table not in data["occupied_tables"]:
            data["occupied_tables"].append(table)

        data["next_order_id"] = (
            int(data["next_order_id"]) + 1
        )

        _write_data(data)

        return order.copy()


# --------------------------------------------------
# UPDATE ORDER STATUS
# --------------------------------------------------

def update_order_status(order_id, new_status):

    order_id = str(order_id)
    new_status = str(new_status).upper()

    if new_status not in ALLOWED_TRANSITIONS:

        raise ValueError(
            f"Unknown order status: {new_status}"
        )

    with _file_lock():

        data = _read_data()

        order = data["orders"].get(order_id)

        if order is None:
            raise ValueError("Order not found.")

        current_status = order["status"]

        allowed = ALLOWED_TRANSITIONS.get(
            current_status,
            set()
        )

        if new_status not in allowed:

            raise ValueError(
                f"Invalid status transition: "
                f"{current_status} -> {new_status}"
            )

        now = time.time()

        order["status"] = new_status
        order["status_updated_at"] = now

        order.setdefault("status_history", [])

        order["status_history"].append({
            "status": new_status,
            "timestamp": now
        })

        if new_status == "DELIVERING":

            order["delivery_started_at"] = now

            order["customer_confirmation_deadline"] = (
                now + CUSTOMER_CONFIRMATION_TIMEOUT
            )

            order["customer_confirmation_timed_out"] = False

        elif new_status == "DELIVERED":

            order["customer_confirmed"] = True
            order["delivered_at"] = now

            order["customer_confirmation_deadline"] = None
            order["customer_confirmation_timed_out"] = False

        elif new_status == "CANCELLED":

            order["cancelled_at"] = now

            order["customer_confirmation_deadline"] = None
            order["kitchen_confirmation_deadline"] = None

        elif new_status == "READY":

            order["food_prepared_at"] = now

        # Release table immediately after successful delivery
        # or cancellation.
        if new_status in {
            "DELIVERED",
            "CANCELLED",
            "COMPLETED"
        }:

            data["occupied_tables"] = _get_occupied_from_orders(data)

        _write_data(data)

        return order.copy()


# --------------------------------------------------
# UPDATE ORDER INFORMATION
# --------------------------------------------------

def update_order_fields(order_id, fields):

    protected_fields = {
        "order_id",
        "table",
        "items",
        "total",
        "status",
        "status_history"
    }

    if not isinstance(fields, dict):

        raise ValueError(
            "Fields must be provided as a dictionary."
        )

    if protected_fields.intersection(fields):

        raise ValueError(
            "Cannot modify protected order fields."
        )

    with _file_lock():

        data = _read_data()

        order = data["orders"].get(str(order_id))

        if order is None:
            raise ValueError("Order not found.")

        order.update(fields)

        order["status_updated_at"] = time.time()

        _write_data(data)

        return order.copy()


# --------------------------------------------------
# RESET SESSION
# --------------------------------------------------

def reset_session():

    with _file_lock():

        _write_data(_empty_data())


# --------------------------------------------------
# TEST / INFORMATION
# --------------------------------------------------

if __name__ == "__main__":

    print("\n========== CAFE BUTLER ORDER MANAGER ==========")

    print("\nOrder file:")
    print(ORDER_FILE)

    print("\nAll orders:")
    print(json.dumps(
        get_orders(),
        indent=4
    ))

    print("\nActive orders:")
    print(json.dumps(
        get_active_orders(),
        indent=4
    ))

    print("\nOccupied tables:")
    print(get_occupied_tables())

    print("\n===============================================")
