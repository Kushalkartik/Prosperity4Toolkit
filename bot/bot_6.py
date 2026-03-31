import json
from datamodel import Order, TradingState
import numpy as np


class Trader:

    POSITION_LIMIT = {
        "EMERALDS": 80,
        "TOMATOES": 80,
    }

    def __init__(self):
        self.price_history = {
            "EMERALDS": [],
            "TOMATOES": []
        }
        self.last_dev = {}

    # -------------------------------
    # HELPERS
    # -------------------------------

    def update_price_history(self, product, price):
        self.price_history[product].append(price)
        if len(self.price_history[product]) > 50:
            self.price_history[product].pop(0)

    def fair_price(self, product):
        hist = self.price_history[product]
        if len(hist) < 5:
            return hist[-1] if hist else 0
        return np.median(hist[-5:])

    def volatility(self, product):
        hist = self.price_history[product]
        if len(hist) < 10:
            return 1
        return np.std(hist[-10:]) + 0.1

    # -------------------------------
    # MAIN STRATEGY
    # -------------------------------

    def trade_product(self, product, order_depth, position):

        orders = []

        if not order_depth.buy_orders or not order_depth.sell_orders:
            return orders

        best_bid = max(order_depth.buy_orders.keys())
        best_ask = min(order_depth.sell_orders.keys())
        mid = (best_bid + best_ask) / 2

        self.update_price_history(product, mid)

        limit = self.POSITION_LIMIT.get(product, 0)

        max_buy = limit - position
        max_sell = limit + position

        # =========================================================
        # 🟢 EMERALDS (KEEP YOUR EDGE — SLIGHTLY REFINED)
        # =========================================================
        if product == "EMERALDS":

            if abs(position) < 20:
                base = 25
            elif abs(position) < 40:
                base = 20
            else:
                base = 15

            skew = position / limit

            buy_size = int(max(0, min(base * (1 - 0.3 * skew), max_buy)))
            sell_size = int(max(0, min(base * (1 + 0.3 * skew), max_sell)))

            def split(price, qty, side):
                chunk = 7
                out = []
                while qty > 0:
                    q = min(chunk, qty)
                    out.append(Order(product, price, q if side == "buy" else -q))
                    qty -= q
                return out

            if buy_size > 0:
                orders += split(best_bid + 1, buy_size, "buy")

            if sell_size > 0:
                orders += split(best_ask - 1, sell_size, "sell")

            # small passive layer (safe)
            passive = 3
            if max_buy > 0:
                orders.append(Order(product, best_bid, min(passive, max_buy)))

            if max_sell > 0:
                orders.append(Order(product, best_ask, -min(passive, max_sell)))

            return orders

        # =========================================================
        # 🔴 TOMATOES (REAL IMPROVEMENT LAYER)
        # =========================================================
        if product == "TOMATOES":

            fair = self.fair_price(product)
            vol = self.volatility(product)

            deviation = (mid - fair) / vol if vol != 0 else 0

            prev_dev = self.last_dev.get(product, 0)
            self.last_dev[product] = deviation

            # -------------------------
            # 🔥 REVERSAL EDGE
            # -------------------------
            if prev_dev > 2.5 and deviation < prev_dev:
                size = min(40, max_sell)
                if size > 0:
                    orders.append(Order(product, best_ask - 1, -size))
                    return orders

            elif prev_dev < -2.5 and deviation > prev_dev:
                size = min(40, max_buy)
                if size > 0:
                    orders.append(Order(product, best_bid + 1, size))
                    return orders

            # -------------------------
            # 🟡 CONTINUOUS FLOW
            # -------------------------
            mm_size = 8

            if max_buy > 0:
                orders.append(Order(product, best_bid + 1, min(mm_size, max_buy)))

            if max_sell > 0:
                orders.append(Order(product, best_ask - 1, -min(mm_size, max_sell)))

            # -------------------------
            # 🔴 DEEP SPIKE TRAP (LOW RISK)
            # -------------------------
            if vol > 1.2:

                trap = 2

                if max_buy > 0:
                    orders.append(Order(product, best_bid - 3, min(trap, max_buy)))

                if max_sell > 0:
                    orders.append(Order(product, best_ask + 3, -min(trap, max_sell)))

            return orders

        return orders

    # -------------------------------
    # MAIN RUN (WITH TELEMETRY)
    # -------------------------------
    def run(self, state: TradingState):

        result = {}
        conversions = 0
        traderData = ""

        for product in state.order_depths:
            position = state.position.get(product, 0)
            order_depth = state.order_depths[product]

            orders = self.trade_product(product, order_depth, position)
            result[product] = orders

        # -------------------------------
        # SHADOW BOOK (DO NOT REMOVE)
        # -------------------------------
        shadow_book = []
        for symbol, orders in result.items():
            for order in orders:
                shadow_book.append({
                    "symbol": symbol,
                    "price": order.price,
                    "quantity": order.quantity,
                    "type": "BUY" if order.quantity > 0 else "SELL"
                })

        if shadow_book:
            print(f"SHADOW_BOOK:{state.timestamp}:{json.dumps(shadow_book)}")

        return result, conversions, traderData