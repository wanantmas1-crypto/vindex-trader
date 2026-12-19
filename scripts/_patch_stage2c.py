from pathlib import Path
p=Path('vindex/visual_backtest/server.py')
s=p.read_text(encoding='utf-8')
if 'def _handle_api_analysis_ev_stats' not in s:
    handler=r'''
    def _handle_api_analysis_ev_stats(self, params):
        """GET /api/analysis/ev_stats - read-only EV stats from closed trades (advisory)."""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        try:
            trades = []
            try:
                svc = get_runtime_snapshot_service()
                for meth in ('get_trade_history','get_closed_trades','get_trades'):
                    fn = getattr(svc, meth, None)
                    if callable(fn):
                        r = fn()
                        if isinstance(r, dict): r = r.get('trades') or r.get('data') or []
                        if isinstance(r, list) and r:
                            trades = r; break
            except Exception:
                pass
            if not trades:
                try:
                    import sqlite3, os
                    dbp = os.path.expanduser('~/.vindex/vindex.sqlite')
                    if os.path.exists(dbp):
                        con=sqlite3.connect(dbp); con.row_factory=sqlite3.Row
                        rows=con.execute("SELECT * FROM trade_outcomes ORDER BY id DESC LIMIT 500").fetchall()
                        trades=[dict(r) for r in rows]
                        con.close()
                except Exception:
                    pass
            rs=[]
            for t in trades:
                r = t.get('pnl_r')
                if r is None: r = t.get('r_multiple')
                if r is None: r = t.get('result_r')
                try:
                    if r is not None: rs.append(float(r))
                except Exception:
                    pass
            n=len(rs)
            if n==0:
                self.wfile.write(json.dumps({'n':0,'win_rate':0,'avg_win_r':0,'avg_loss_r':0,'expectancy_r':0,'ci_lo':0,'ci_hi':0,'source':'none'}).encode()); return
            wins=[x for x in rs if x>0]; losses=[x for x in rs if x<=0]
            avg_win=sum(wins)/len(wins) if wins else 0.0
            avg_loss=sum(losses)/len(losses) if losses else 0.0
            exp=sum(rs)/n
            import random
            rng=random.Random(42); block=min(30,n); means=[]
            for _ in range(1000):
                sample=[]
                while len(sample)<n:
                    i=rng.randrange(0,n-block+1); sample.extend(rs[i:i+block])
                sample=sample[:n]; means.append(sum(sample)/len(sample))
            means.sort(); ci_lo=means[int(0.025*len(means))]; ci_hi=means[int(0.975*len(means))]
            self.wfile.write(json.dumps({'n':n,'win_rate':len(wins)/n*100,'avg_win_r':avg_win,'avg_loss_r':avg_loss,'expectancy_r':exp,'ci_lo':ci_lo,'ci_hi':ci_hi,'source':'trades'}).encode())
        except Exception as e:
            self.wfile.write(json.dumps({'n':0,'win_rate':0,'avg_win_r':0,'avg_loss_r':0,'expectancy_r':0,'ci_lo':0,'ci_hi':0,'source':'error','error':str(e)}).encode())
'''
    anchor='    def _handle_api_analysis_planned_overlay(self, params):'
    idx=s.find(anchor)
    if idx!=-1:
        s=s[:idx]+handler+s[idx:]
        p.write_text(s,encoding='utf-8')
        print('ok')
    else:
        print('no anchor')
else:
    print('already')