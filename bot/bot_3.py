from datamodel import OrderDepth, TradingState, Order
from typing import List, Tuple, Dict
import traceback


class Trader:

    def __init__(self):
        # Store mid prices for micro trend
        self.mid_prices = []

    def run(self, state: TradingState) -> Tuple[Dict[str, List[Order]], int, str]:

        result = {}
        conversions = 0

        try:
            # =====================================================================
            # EMERALDS (UNCHANGED - WORKING PERFECTLY)
            # =====================================================================
            if "EMERALDS" in state.order_depths:
                orders: List[Order] = []
                od: OrderDepth = state.order_depths["EMERALDS"]

                LIMIT = 80
                FAIR = 10000
                pos = state.position.get("EMERALDS", 0)

                # Take mispriced orders
                if od.sell_orders:
                    for ask in sorted(od.sell_orders.keys()):
                        if ask <= FAIR:
                            vol = abs(od.sell_orders[ask])
                            qty = min(vol, LIMIT - pos)
                            if qty > 0:
                                orders.append(Order("EMERALDS", ask, qty))
                                pos += qty

                if od.buy_orders:
                    for bid in sorted(od.buy_orders.keys(), reverse=True):
                        if bid >= FAIR:
                            vol = od.buy_orders[bid]
                            qty = min(vol, LIMIT + pos)
                            if qty > 0:
                                orders.append(Order("EMERALDS", bid, -qty))
                                pos -= qty

                buy_cap = LIMIT - pos
                sell_cap = LIMIT + pos

                place_bid = True
                place_ask = True
                best_bid = 9993
                best_ask = 10007

                if pos > 70:
                    place_bid = False
                    best_ask = 10002
                elif pos > 40:
                    best_bid = 9995
                    best_ask = 10004
                elif pos < -70:
                    place_ask = False
                    best_bid = 9998
                elif pos < -40:
                    best_bid = 9996
                    best_ask = 10005

                if place_bid and buy_cap > 0:
                    orders.append(Order("EMERALDS", best_bid, buy_cap))
                if place_ask and sell_cap > 0:
                    orders.append(Order("EMERALDS", best_ask, -sell_cap))

                result["EMERALDS"] = orders

            # =====================================================================
            # TOMATOES (UPGRADED - SIZE SKEW, NO PRICE CHANGE)
            # =====================================================================
            if "TOMATOES" in state.order_depths:

                orders: List[Order] = []
                od: OrderDepth = state.order_depths["TOMATOES"]

                pos = int(state.position.get("TOMATOES", 0))
                LIMIT = 80

                if od.buy_orders and od.sell_orders:

                    best_bid = int(max(od.buy_orders.keys()))
                    best_ask = int(min(od.sell_orders.keys()))

                    mid = (best_bid + best_ask) / 2

                    # -------------------------------------------------
                    # PRICE HISTORY (for micro-trend)
                    # -------------------------------------------------
                    self.mid_prices.append(mid)
                    if len(self.mid_prices) > 20:
                        self.mid_prices.pop(0)

                    # -------------------------------------------------
                    # MICRO TREND (VERY SIMPLE)
                    # -------------------------------------------------
                    trend = 0
                    if len(self.mid_prices) >= 6:
                        trend = self.mid_prices[-1] - self.mid_prices[-6]

                    # -------------------------------------------------
                    # KEEP ORIGINAL PRICE EDGE (CRITICAL)
                    # -------------------------------------------------
                    my_bid = best_bid + 1
                    my_ask = best_ask - 1

                    # -------------------------------------------------
                    # SIZE SKEW (THIS IS THE REAL UPGRADE)
                    # -------------------------------------------------
                    base_size = 40

                    buy_size = base_size
                    sell_size = base_size

                    if trend > 1:
                        buy_size = 70
                        sell_size = 20

                    elif trend < -1:
                        buy_size = 20
                        sell_size = 70

                    # -------------------------------------------------
                    # INVENTORY MANAGEMENT (UNCHANGED CORE LOGIC)
                    # -------------------------------------------------
                    buy_cap = LIMIT - pos
                    sell_cap = LIMIT + pos

                    if pos > 40:
                        my_bid = best_bid
                        my_ask = best_ask - 2

                    if pos > 75:
                        my_bid = 1
                        my_ask = best_ask - 3

                    if pos < -40:
                        my_ask = best_ask
                        my_bid = best_bid + 2

                    if pos < -75:
                        my_ask = 100000
                        my_bid = best_bid + 3

                    # -------------------------------------------------
                    # SAFETY (DO NOT CROSS)
                    # -------------------------------------------------
                    my_bid = min(my_bid, best_ask - 1)
                    my_ask = max(my_ask, best_bid + 1)

                    if my_bid >= my_ask:
                        my_bid = my_ask - 1

                    # -------------------------------------------------
                    # FINAL ORDERS (SIZE-ADJUSTED)
                    # -------------------------------------------------
                    if buy_cap > 0 and my_bid > 0:
                        orders.append(Order("TOMATOES", my_bid, min(buy_size, buy_cap)))

                    if sell_cap > 0 and my_ask < 100000:
                        orders.append(Order("TOMATOES", my_ask, -min(sell_size, sell_cap)))

                result["TOMATOES"] = orders

        except Exception as e:
            print(f"CRITICAL ERROR: {e}")
            print(traceback.format_exc())
            return {}, 0, ""

        return result, conversions, ""