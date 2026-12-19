#!/usr/bin/env python3
"""Show live MT5 data - account, ticks, positions, candles."""

import sys
import datetime

def main():
    print("=== LIVE MT5 DATA CHECK ===")
    print()
    
    sys.path.insert(0, 'C:\\Users\\user\\VINDEX_AI_TRADER')
    import MetaTrader5 as mt5
    
    # Initialize
    result = mt5.initialize()
    print(f"MT5 initialize: {result}")
    
    # Connection
    term_info = mt5.terminal_info()
    if term_info:
        print(f"Terminal: {term_info.name}")
        print(f"Server: {getattr(term_info, 'server', 'N/A')}")
    else:
        print("Terminal: NOT CONNECTED")
    
    # Account
    print()
    print("=== ACCOUNT INFO ===")
    account = mt5.account_info()
    if account:
        print(f"  Login: {account.login}")
        print(f"  Balance: ${account.balance:.2f}")
        print(f"  Equity: ${account.equity:.2f}")
        print(f"  Floating P/L: ${account.equity - account.balance:+.2f}")
        print(f"  Free Margin: ${account.margin_free:.2f}")
        print(f"  Used Margin: ${account.margin:.2f}")
        print(f"  Margin Level: {account.margin_level:.1f}%")
        print(f"  Currency: {account.currency}")
        print(f"  Type: {'DEMO' if account.trade_mode == 0 else 'REAL'}")
        print(f"  Trading Allowed: {account.trade_allowed}")
        print(f"  Leverage: {account.leverage}:1")
    else:
        print("  No account info")
    
    # Symbol
    print()
    print("=== XAUUSD SYMBOL ===")
    symbol_info = mt5.symbol_info('XAUUSD')
    if symbol_info:
        print(f"  Symbol: {symbol_info.name}")
        print(f"  Bid: ${symbol_info.bid:.2f}")
        print(f"  Ask: ${symbol_info.ask:.2f}")
        print(f"  Digits: {symbol_info.digits}")
    else:
        print("  Symbol not found")
    
    # Live tick
    print()
    print("=== LIVE TICK ===")
    tick = mt5.symbol_info_tick('XAUUSD')
    if tick:
        print(f"  Bid: ${tick.bid:.2f}")
        print(f"  Ask: ${tick.ask:.2f}")
        print(f"  Spread: {tick.ask - tick.bid:.5f}")
        print(f"  Volume: {tick.volume}")
        print(f"  Time (Unix): {tick.time}")
        print(f"  Time (UTC): {datetime.datetime.fromtimestamp(tick.time, tz=datetime.timezone.utc)}")
    else:
        print("  No tick data")
    
    # Positions
    print()
    print("=== OPEN POSITIONS ===")
    positions = mt5.positions_get()
    if positions:
        for pos in positions:
            if pos.symbol == 'XAUUSD':
                print(f"  Ticket: {pos.ticket}")
                print(f"  Type: {pos.type} ({'BUY' if pos.type == 0 else 'SELL'})")
                print(f"  Volume: {pos.volume}")
                print(f"  Price Open: ${pos.price_open:.2f}")
                print(f"  Price Current: ${pos.price_current:.2f}")
                print(f"  SL: {pos.sl}")
                print(f"  TP: {pos.tp}")
                print(f"  Profit: ${pos.profit:+.2f}")
    else:
        print("  No open positions")
    
    # Recent candles
    print()
    print("=== RECENT XAUUSD M15 CANDLES (Last 5) ===")
    rates = mt5.copy_rates_from_pos('XAUUSD', mt5.TIMEFRAME_M15, 0, 5)
    if rates is not None and len(rates) > 0:
        for rate in rates:
            print(f"  Time: {datetime.datetime.fromtimestamp(rate[0], tz=datetime.timezone.utc)}")
            print(f"    O: ${rate[1]:.2f}  H: ${rate[2]:.2f}  L: ${rate[3]:.2f}  C: ${rate[4]:.2f}")
            print(f"    Volume: {rate[5]}")
    else:
        print("  No candles available")
    
    print()
    print("=== MT5 CHECK COMPLETE ===")

if __name__ == '__main__':
    main()
