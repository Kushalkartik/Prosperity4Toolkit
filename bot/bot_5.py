from datamodel import OrderDepth, TradingState, Order
from typing import List, Tuple, Dict
import numpy as np
import traceback


class Trader:

    def __init__(self):
        self.price_history = {"TOMATOES": []}
        self.position_age = {"TOMATOES": 0}

    # ============================================================
    # 🔥 TIGHT TRACKER (YOUR IMPROVED WHITE LINE)
    # ============================================================
    def calc_tight_tracker(self, prices, threshold=1.5, max_spike_duration=2):

        if len(prices) == 0:
            return None

        anchor = prices[0]
        spike_counter = 0

        for price in prices:
            if abs(price - anchor) > threshold:
                spike_counter += 1
                if spike_counter > max_spike_duration:
                    anchor = price
                    spike_counter = 0
            else:
                anchor = 0.5 * anchor + 0.5 * price
                spike_counter = 0

        return anchor

    # ============================================================
    def run(self, state: TradingState) -> Tuple[Dict[str, List[Order]], int, str]:

        result = {}
        conversions = 0

        try:

            # ====================================================
            # 🟢 EMERALDS (KEEP STABLE MM)
            # ====================================================
            if "EMERALDS" in state.order_depths:

                od = state.order_depths["EMERALDS"]
                pos = state.position.get("EMERALDS", 0)

                LIMIT = 80
                FAIR = 10000

                orders: List[Order] = []

                if od.buy_orders and od.sell_orders:
                    best_bid = max(od.buy_orders.keys())
                    best_ask = min(od.sell_orders.keys())

                    skew = pos * 0.1

                    bid = int(9998 - skew)
                    ask = int(10002 - skew)

                    buy_cap = max(0, LIMIT - pos)
                    sell_cap = max(0, LIMIT + pos)

                    if buy_cap > 0:
                        orders.append(Order("EMERALDS", bid, buy_cap))

                    if sell_cap > 0:
                        orders.append(Order("EMERALDS", ask, -sell_cap))

                result["EMERALDS"] = orders

            # ====================================================
            # 🍅 TOMATOES (HYBRID: MM + SPIKE ALPHA)
            # ====================================================
            if "TOMATOES" in state.order_depths:

                od = state.order_depths["TOMATOES"]
                pos = state.position.get("TOMATOES", 0)

                LIMIT = 80
                orders: List[Order] = []

                if od.buy_orders and od.sell_orders:

                    best_bid = max(od.buy_orders.keys())
                    best_ask = min(od.sell_orders.keys())
                    mid_price = (best_bid + best_ask) / 2

                    # ================================
                    # 📊 STORE PRICE HISTORY
                    # ================================
                    self.price_history["TOMATOES"].append(mid_price)
                    if len(self.price_history["TOMATOES"]) > 50:
                        self.price_history["TOMATOES"].pop(0)

                    prices = self.price_history["TOMATOES"]

                    anchor = self.calc_tight_tracker(prices)

                    if anchor is None:
                        return {}, 0, ""

                    deviation = mid_price - anchor

                    # ================================
                    # 🔥 VOLATILITY
                    # ================================
                    vol = np.std(prices[-10:]) if len(prices) > 10 else 1
                    threshold = max(1.5, vol * 1.2)

                    # ================================
                    # 🔥 MODE SWITCH
                    # ================================
                    spike_mode = abs(deviation) > threshold

                    # ================================
                    # 🧠 MODE 1: NORMAL MM
                    # ================================
                    if not spike_mode:

                        self.position_age["TOMATOES"] = 0

                        skew = pos * 0.1

                        bid = int(best_bid + 1 - skew)
                        ask = int(best_ask - 1 - skew)

                        buy_size = min(30, LIMIT - pos)
                        sell_size = min(30, LIMIT + pos)

                        if bid < ask:
                            if buy_size > 0:
                                orders.append(Order("TOMATOES", bid, buy_size))
                            if sell_size > 0:
                                orders.append(Order("TOMATOES", ask, -sell_size))

                    # ================================
                    # 🚀 MODE 2: SPIKE CAPTURE
                    # ================================
                    else:

                        self.position_age["TOMATOES"] += 1

                        # 🚨 If price is HIGH → SELL spike
                        if deviation > 0:

                            base_price = int(anchor + threshold)

                            for i in range(3):
                                price = base_price + i
                                size = 20

                                if pos > -LIMIT:
                                    orders.append(Order("TOMATOES", price, -size))

                        # 🚨 If price is LOW → BUY dip
                        else:

                            base_price = int(anchor - threshold)

                            for i in range(3):
                                price = base_price - i
                                size = 20

                                if pos < LIMIT:
                                    orders.append(Order("TOMATOES", price, size))

                        # ============================
                        # 🔥 EXIT LOGIC (CRITICAL)
                        # ============================
                        decay = min(self.position_age["TOMATOES"], 10)

                        if pos > 0:
                            exit_price = int(anchor + (10 - decay) * 0.5)
                            orders.append(Order("TOMATOES", exit_price, -pos))

                        elif pos < 0:
                            exit_price = int(anchor - (10 - decay) * 0.5)
                            orders.append(Order("TOMATOES", exit_price, -pos))

                result["TOMATOES"] = orders

        except Exception as e:
            print(f"ERROR: {e}")
            print(traceback.format_exc())
            return {}, 0, ""

        return result, conversions, ""