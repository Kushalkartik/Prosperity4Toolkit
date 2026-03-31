from datamodel import Order, TradingState
import numpy as np

class Trader:

    POSITION_LIMIT = {
        "EMERALDS": 80,
        "TOMATOES": 80
    }

    def __init__(self):
        self.price_history = {
            "EMERALDS": [],
            "TOMATOES": []
        }
        self.inventory_pressure = {
            "EMERALDS": 0,
            "TOMATOES":0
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
    # SPIKE DETECTION (TOMATOES)
    # -------------------------------
    def detect_spike(self, product, price):
        fair = self.fair_price(product)
        vol = self.volatility(product)

        if price > fair + 1.5 * vol:
            return -1   # sell
        elif price < fair - 1.5 * vol:
            return +1   # buy
        return 0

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
        # 🟢 EMERALDS → PURE MARKET MAKING
        # ============================
        from datamodel import Order, TradingState
import numpy as np

class Trader:

    POSITION_LIMIT = {
        "EMERALDS": 80,
        "TOMATOES": 80
    }

    def __init__(self):
        self.price_history = {
            "EMERALDS": [],
            "TOMATOES": []
        }
        self.inventory_pressure = {
            "EMERALDS": 0,
            "TOMATOES":0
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
    # SPIKE DETECTION (TOMATOES)
    # -------------------------------
    def detect_spike(self, product, price):
        fair = self.fair_price(product)
        vol = self.volatility(product)

        if price > fair + 1.5 * vol:
            return -1   # sell
        elif price < fair - 1.5 * vol:
            return +1   # buy
        return 0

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
        # 🟢 EMERALDS → PURE MARKET MAKING
        # ============================
        if product == "EMERALDS":

            # ----------------------------
            # INVENTORY PRESSURE (unchanged)
            # ----------------------------
            if abs(position) > 40:
                self.inventory_pressure[product] += (position / 10)
            else:
                self.inventory_pressure[product] = 0

            pressure = self.inventory_pressure[product]

            bid_volume = sum(order_depth.buy_orders.values())
            ask_volume = -sum(order_depth.sell_orders.values())

            liquidity = bid_volume + ask_volume

            # scale factor
            if liquidity > 30:
                base_size = 55
            elif liquidity > 15:
                base_size = 45
            else:
                base_size = 35

            # ----------------------------
            # SKEW (unchanged)
            # ----------------------------
            skew = position / limit

            buy_size = base_size * (1 - skew)
            sell_size = base_size * (1 + skew)

            # ----------------------------
            # PRESSURE BOOST (unchanged)
            # ----------------------------
            if position > 40:
                sell_size *= (1 + min(abs(pressure), 19.0))
            elif position < -40:
                buy_size *= (1 + min(abs(pressure), 19.0))

            # ----------------------------
            # CLAMP + INT SAFETY
            # ----------------------------
            buy_size = int(max(0, min(round(buy_size), max_buy)))
            sell_size = int(max(0, min(round(sell_size), max_sell)))

            # ----------------------------
            # 🔥 2-LEVEL LAYERING (ONLY CHANGE)
            # ----------------------------

            # BUY SIDE
            if buy_size > 0:
                size1 = int(buy_size * 0.6)   # main fill layer
                size2 = buy_size - size1      # secondary layer

                if size1 > 0:
                    orders.append(Order(product, best_bid +1 , size1))

                if size2 > 0:
                    orders.append(Order(product, best_bid, size2))


            # SELL SIDE
            if sell_size > 0:
                size1 = int(sell_size * 0.6)
                size2 = sell_size - size1

                if size1 > 0:
                    orders.append(Order(product, best_ask-1, -size1))

                if size2 > 0:
                    orders.append(Order(product, best_ask, -size2))

            return orders

        # ============================
        # 🔴 TOMATOES → SPIKE + LIGHT MM
        # ============================
        if product == "TOMATOES":

            spike = self.detect_spike(product, mid)

            # -------- SPIKE MODE --------
            if spike != 0:

                size = 60  # controlled aggression

                if spike == 1 and max_buy > 0:
                    size = min(size, max_buy)
                    orders.append(Order(product, best_bid + 2, size))

                elif spike == -1 and max_sell > 0:
                    size = min(size, max_sell)
                    orders.append(Order(product, best_ask - 2, -size))

                return orders

            # -------- NORMAL MM --------
            mm_size = 10

            if max_buy > 0:
                orders.append(Order(product, best_bid + 1, min(mm_size, max_buy)))

            if max_sell > 0:
                orders.append(Order(product, best_ask - 1, -min(mm_size, max_sell)))

            return orders

        return orders

    # -------------------------------
    # MAIN RUN
    # -------------------------------
    def run(self, state: TradingState):

        result = {}

        for product in state.order_depths:

            position = state.position.get(product, 0)
            order_depth = state.order_depths[product]

            orders = self.trade_product(product, order_depth, position)

            result[product] = orders

        return result, 0, ""
        # ============================
        # 🔴 TOMATOES → SPIKE + LIGHT MM
        # ============================
        if product == "TOMATOES":

            spike = self.detect_spike(product, mid)

            # -------- SPIKE MODE --------
            if spike != 0:

                size = 60  # controlled aggression

                if spike == 1 and max_buy > 0:
                    size = min(size, max_buy)
                    orders.append(Order(product, best_bid + 2, size))

                elif spike == -1 and max_sell > 0:
                    size = min(size, max_sell)
                    orders.append(Order(product, best_ask - 2, -size))

                return orders

            # -------- NORMAL MM --------
            mm_size = 10

            if max_buy > 0:
                orders.append(Order(product, best_bid + 1, min(mm_size, max_buy)))

            if max_sell > 0:
                orders.append(Order(product, best_ask - 1, -min(mm_size, max_sell)))

            return orders

        return orders

    # -------------------------------
    # MAIN RUN
    # -------------------------------
    def run(self, state: TradingState):

        result = {}

        for product in state.order_depths:

            position = state.position.get(product, 0)
            order_depth = state.order_depths[product]

            orders = self.trade_product(product, order_depth, position)

            result[product] = orders

        return result, 0, ""