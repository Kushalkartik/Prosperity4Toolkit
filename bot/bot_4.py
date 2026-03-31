from datamodel import OrderDepth, TradingState, Order
from typing import List, Tuple, Dict
import traceback


class Trader:

    def __init__(self):
        # Track our pending orders to fix limit breach
        self.pending_buys = {"TOMATOES": 0, "EMERALDS": 0}
        self.pending_sells = {"TOMATOES": 0, "EMERALDS": 0}

    def run(self, state: TradingState) -> Tuple[Dict[str, List[Order]], int, str]:

        result = {}
        conversions = 0

        try:

            # ============================================================
            # EMERALDS (STABLE BASE STRATEGY)
            # ============================================================
            if "EMERALDS" in state.order_depths:

                orders: List[Order] = []
                od: OrderDepth = state.order_depths["EMERALDS"]

                LIMIT = 80
                BUFFER = 5
                FAIR = 10000

                pos = int(state.position.get("EMERALDS", 0))

                # Effective position (fix limit breach)
                eff_pos = pos + self.pending_buys["EMERALDS"] - self.pending_sells["EMERALDS"]

                # --- Sweep obvious arbitrage ---
                if od.sell_orders:
                    for ask in sorted(od.sell_orders.keys()):
                        if ask < FAIR:
                            cap = max(0, LIMIT - eff_pos)
                            qty = min(abs(od.sell_orders[ask]), cap)
                            if qty > 0:
                                orders.append(Order("EMERALDS", ask, qty))
                                eff_pos += qty

                if od.buy_orders:
                    for bid in sorted(od.buy_orders.keys(), reverse=True):
                        if bid > FAIR:
                            cap = max(0, LIMIT + eff_pos)
                            qty = min(od.buy_orders[bid], cap)
                            if qty > 0:
                                orders.append(Order("EMERALDS", bid, -qty))
                                eff_pos -= qty

                # --- Inventory skew ---
                skew = pos * 0.1

                bid_price = int(9998 - skew)
                ask_price = int(10002 - skew)

                buy_cap = max(0, LIMIT - eff_pos - BUFFER)
                sell_cap = max(0, LIMIT + eff_pos - BUFFER)

                if buy_cap > 0:
                    orders.append(Order("EMERALDS", bid_price, buy_cap))

                if sell_cap > 0:
                    orders.append(Order("EMERALDS", ask_price, -sell_cap))

                result["EMERALDS"] = orders

            # ============================================================
            # TOMATOES (ASYMMETRIC + INVENTORY CONTROLLED)
            # ============================================================
            if "TOMATOES" in state.order_depths:

                orders: List[Order] = []
                od: OrderDepth = state.order_depths["TOMATOES"]

                LIMIT = 80
                BUFFER = 5

                pos = int(state.position.get("TOMATOES", 0))

                # ✅ FIX: effective position (prevents overshoot)
                eff_pos = pos + self.pending_buys["TOMATOES"] - self.pending_sells["TOMATOES"]

                if od.buy_orders and od.sell_orders:

                    best_bid = max(od.buy_orders.keys())
                    best_ask = min(od.sell_orders.keys())

                    spread = best_ask - best_bid

                    # ====================================================
                    # 🔥 INVENTORY SKEW (CORE ALPHA)
                    # ====================================================
                    skew = pos * 0.15

                    base_bid = best_bid + 1
                    base_ask = best_ask - 1

                    my_bid = int(base_bid - skew)
                    my_ask = int(base_ask - skew)

                    # ====================================================
                    # 🔥 ASYMMETRIC BEHAVIOR
                    # ====================================================
                    if pos > 20:
                        # Too long → STOP buying, force selling
                        my_bid = best_bid - 2
                        my_ask = best_ask - 1

                    if pos > 50:
                        my_bid = best_bid - 3
                        my_ask = best_ask - 2

                    if pos > 70:
                        my_bid = best_bid - 5  # disable buying

                    if pos < -20:
                        # Too short → STOP selling, force buying
                        my_bid = best_bid + 1
                        my_ask = best_ask + 2

                    if pos < -50:
                        my_bid = best_bid + 2
                        my_ask = best_ask + 3

                    if pos < -70:
                        my_ask = best_ask + 5  # disable selling

                    # ====================================================
                    # 🔥 CAP CONTROL (NO LIMIT BREAK)
                    # ====================================================
                    buy_cap = max(0, LIMIT - eff_pos - BUFFER)
                    sell_cap = max(0, LIMIT + eff_pos - BUFFER)

                    buy_size = min(40, buy_cap)
                    sell_size = min(40, sell_cap)

                    # ====================================================
                    # 🔥 SAFETY CHECKS
                    # ====================================================
                    my_bid = min(my_bid, best_ask - 1)
                    my_ask = max(my_ask, best_bid + 1)

                    if my_bid >= my_ask:
                        my_bid = my_ask - 1

                    # ====================================================
                    # 🔥 PLACE ORDERS
                    # ====================================================
                    if buy_size > 0:
                        orders.append(Order("TOMATOES", my_bid, buy_size))
                        self.pending_buys["TOMATOES"] = buy_size
                    else:
                        self.pending_buys["TOMATOES"] = 0

                    if sell_size > 0:
                        orders.append(Order("TOMATOES", my_ask, -sell_size))
                        self.pending_sells["TOMATOES"] = sell_size
                    else:
                        self.pending_sells["TOMATOES"] = 0

                result["TOMATOES"] = orders

        except Exception as e:
            print(f"CRITICAL ERROR: {e}")
            print(traceback.format_exc())
            return {}, 0, ""

        return result, conversions, ""