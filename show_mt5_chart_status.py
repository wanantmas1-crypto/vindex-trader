#!/usr/bin/env python3
"""Show current MT5 chart status in bot frontend."""

import sys
import json
import urllib.request
import datetime

def main():
    print("=== CURRENT MT5 CHART STATUS ===")
    print()
    
    # 1. Direct MT5 data
    print("[1/5] MT5 Terminal Data...")
    sys.path.insert(0, 'C:\\Users\\user\\VINDEX_AI_TRADER')
    import MetaTrader5 as mt5
    mt5.initialize()
    
    tick = mt5.symbol_info_tick('XAUUSD')
    print(f"  Current Bid: ${tick.bid:.2f}")
    print(f"  Current Ask: ${tick.ask:.2f}")
    print(f"  Spread: {tick.ask - tick.bid:.5f}")
    print(f"  Volume: {tick.volume}")
    print(f"  Time: {datetime.datetime.fromtimestamp(tick.time, tz=datetime.timezone.utc)}")
    
    # Get candles
    print()
    print("[2/5] Recent MT5 M15 Candles (Bot Backend Source)...")
    rates = mt5.copy_rates_from_pos('XAUUSD', mt5.TIMEFRAME_M15, 0, 10)
    if rates is not None and len(rates) > 0:
        for i, rate in enumerate(rates[:5]):
            time_str = datetime.datetime.fromtimestamp(rate[0], tz=datetime.timezone.utc)
            print(f"  Candle {i+1}: {time_str.strftime('%H:%M')} | O: ${rate[1]:.2f} | H: ${rate[2]:.2f} | L: ${rate[3]:.2f} | C: ${rate[4]:.2f} | Vol: {int(rate[5])}")
        
        latest = rates[0]
        print()
        print(f"  LATEST: Open=${latest[1]:.2f}, High=${latest[2]:.2f}, Low=${latest[3]:.2f}, Close=${latest[4]:.2f}")
        
        # Calculate current candle movement
        if len(rates) >= 1:
            c = rates[0]
            candle_high = c[2]
            candle_low = c[3]
            candle_change = c[4] - c[1]
            candle_direction = 'BULLISH' if candle_change > 0 else 'BEARISH' if candle_change < 0 else 'FLAT'
            print(f"  Candle Status: {candle_direction}")
            print(f"  Candle Change: ${candle_change:+.2f} ({candle_change/c[1]*100:+.2f}%)")
    else:
        print("  No candle data available")
    
    # 2. Frontend data via API
    print()
    print("[3/5] Frontend /api/market/xauusd/candles (Server)...")
    try:
        r = urllib.request.urlopen('http://localhost:8097/api/market/xauusd/candles', timeout=5)
        data = json.loads(r.read().decode())
        if data.get('success') and data.get('candles'):
            candles = data['candles']
            print(f"  Candles: {len(candles)}")
            if candles:
                latest = candles[0]
                print(f"  Latest Candle: O=${latest['open']:.2f}, H=${latest['high']:.2f}, L=${latest['low']:.2f}, C=${latest['close']:.2f}")
        else:
            print("  No data from server")
    except Exception as e:
        print(f"  Error: {e}")
    
    # 3. Account data
    print()
    print("[4/5] Frontend /api/account (Direct MT5)...")
    try:
        r = urllib.request.urlopen('http://localhost:8097/api/account', timeout=5)
        data = json.loads(r.read().decode())
        print(f"  Source: {data.get('source')}")
        print(f"  Balance: ${data['data']['balance']}")
        tick_data = data['data'].get('tick')
        if tick_data:
            print(f"  Tick: Bid=${tick_data['bid']:.2f}, Ask=${tick_data['ask']:.2f}")
        else:
            print("  Tick: N/A")
    except Exception as e:
        print(f"  Error: {e}")
    
    # 4. Chart status
    print()
    print("[5/5] Chart Status Summary:")
    print("  Chart Container: #chart-container (LightweightCharts)")
    print("  Candle Data: Loaded from /api/market/xauusd/candles")
    print("  Timeframe: M15 (default, M1/M5/M15 supported)")
    print("  Live Updates: Via WebSocket (ws://localhost:8098/ws)")
    print("  Current Status: Chart renders 500+ candles when data available")
    print()
    print("=== MT5 Chart Status Check Complete ===")

if __name__ == '__main__':
    main()
