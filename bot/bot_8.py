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
        self.inventory_pressure = {
            "EMERALDS": 0,
            "TOMATOES": 0
        }

    # -------------------------------
    # FAIR PRICE
    # -------------------------------
    def fair_price(self, product):
        hist = self.price_history[product]
        if len(hist) < 5:
            return hist[-1] if hist else 0
        return np.median(hist[-5:])

    # -------------------------------
    # VOLATILITY
    # -------------------------------
    def volatility(self, product):
        hist = self.price_history[product]
        if len(hist) < 10:
            return 1
        return np.std(hist[-10:]) + 0.1

    # -------------------------------
    # SPIKE DETECTION
    # -------------------------------
    def detect_spike(self, product, price):
        fair = self.fair_price(product)
        vol = self.volatility(product)

        if price > fair + 1.5 * vol:
            return -1
        elif price < fair - 1.5 * vol:
            return +1
        return 0

    # -------------------------------
    # 🔥 NEW: FIND THIN LEVELS (TOMATOES ONLY)
    # -------------------------------
    def find_thin_levels(self, order_depth):
        bids = sorted(order_depth.buy_orders.items(), reverse=True)
        asks = sorted(order_depth.sell_orders.items())

        thin_bid = bids[0][0]
        thin_ask = asks[0][0]

        for price, vol in bids[:3]:
            if abs(vol) <= 8:
                thin_bid = price
                break

        for price, vol in asks[:3]:
            if abs(vol) <= 8:
                thin_ask = price
                break

        return thin_bid, thin_ask

    # -------------------------------
    # MAIN LOGIC PER PRODUCT
    # -------------------------------
    def trade_product(self, product, order_depth, position):

        orders = []

        if not order_depth.buy_orders or not order_depth.sell_orders:
            return orders

        best_bid = max(order_depth.buy_orders.keys())
        best_ask = min(order_depth.sell_orders.keys())
        mid = (best_bid + best_ask) / 2

        self.price_history[product].append(mid)

        limit = self.POSITION_LIMIT[product]
        max_buy = limit - position
        max_sell = limit + position

        # ============================
        # 🟢 EMERALDS (UNCHANGED)
        # ============================
        if product == "EMERALDS":

            if abs(position) > 40:
                self.inventory_pressure[product] += (position / 10)
            else:
                self.inventory_pressure[product] = 0

            pressure = self.inventory_pressure[product]

            bid_volume = sum(order_depth.buy_orders.values())
            ask_volume = -sum(order_depth.sell_orders.values())
            liquidity = bid_volume + ask_volume

            if liquidity > 30:
                base_size = 55
            elif liquidity > 15:
                base_size = 45
            else:
                base_size = 35

            skew = position / limit

            buy_size = base_size * (1 - skew)
            sell_size = base_size * (1 + skew)

            if position > 40:
                sell_size *= (1 + min(abs(pressure), 19.0))
            elif position < -40:
                buy_size *= (1 + min(abs(pressure), 19.0))

            buy_size = int(max(0, min(round(buy_size), max_buy)))
            sell_size = int(max(0, min(round(sell_size), max_sell)))

            if buy_size > 0:
                orders.append(Order(product, best_bid + 1, int(buy_size * 0.6)))
                orders.append(Order(product, best_bid, int(buy_size * 0.4)))

            if sell_size > 0:
                orders.append(Order(product, best_ask - 1, -int(sell_size * 0.6)))
                orders.append(Order(product, best_ask, -int(sell_size * 0.4)))

            return orders

        # ============================
        # 🔴 TOMATOES (UPGRADED)
        # ============================
        if product == "TOMATOES":

            spike = self.detect_spike(product, mid)

            # -------- SPIKE MODE (UNCHANGED) --------
            if spike != 0:

                size = 60

                if spike == 1 and max_buy > 0:
                    orders.append(Order(product, best_bid + 2, min(size, max_buy)))

                elif spike == -1 and max_sell > 0:
                    orders.append(Order(product, best_ask - 2, -min(size, max_sell)))

                return orders

            # -------- NORMAL MM (MODIFIED ONLY HERE) --------
            thin_bid, thin_ask = self.find_thin_levels(order_depth)

            mm_size = 10

            if max_buy > 0:
                orders.append(Order(product, thin_bid + 1, min(mm_size, max_buy)))

            if max_sell > 0:
                orders.append(Order(product, thin_ask - 1, -min(mm_size, max_sell)))

            return orders

        return orders

    # -------------------------------
    # RUN (TEMPLATE PRESERVED)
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

        # SHADOW BOOK TELEMETRY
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