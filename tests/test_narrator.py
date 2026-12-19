import json, os, tempfile
from pathlib import Path

from vindex.narrator.narrator import Narrator, REASON_CODES, EXIT_TYPES


def make_narrator(tmp_path):
    loc = Path(__file__).resolve().parents[1] / 'vindex' / 'narrator' / 'narrator_locale_en.json'
    return Narrator(db_path=tmp_path/'n.db', locale_path=loc)


def test_templates_cover_codes_and_exits(tmp_path):
    n = make_narrator(tmp_path)
    for code in REASON_CODES:
        txt = n.reason_text(code, detail='x')
        assert txt and isinstance(txt, str)
    for e in EXIT_TYPES:
        txt = n.exit_text(e)
        assert txt and isinstance(txt, str)


def test_200_events_no_raw_code_none_nan_placeholder(tmp_path):
    n = make_narrator(tmp_path)
    codes = REASON_CODES * 20
    for i, code in enumerate(codes[:200]):
        txt = n.reason_text(code, detail='test')
        n.emit('INFO','decision',txt, data={'i':i,'reason_code':code})
    # wait worker
    import time; time.sleep(0.5)
    feed = n.feed(limit=500)
    bad = ['{','}', 'None', 'nan', 'NaN']
    for m in feed:
        for b in bad:
            assert b not in m['text'], f"bad token {b} in {m['text']}"


def test_chat_questions_and_forbidden(tmp_path):
    n = make_narrator(tmp_path)
    qs = ["What are you doing now?","Why didn't you trade?","Show open trades","How am I doing today?","Why did you close trade #123?","Explain spread","How much can I lose today?","Is it safe?","What's the strategy?","Is the bot healthy?"]
    for q in qs:
        r = n.chat(q, {'status':{'state':'waiting','reason':'no signal'},'ledger_summary':{'counts':{'NO_TRIGGER':2}},'positions':[],'performance':{'trades':1,'wins':1,'losses':0,'profit_usd':1.0,'expectancy_r':0.1},'risk':{'remaining_daily_loss_usd':100,'open_risk_usd':10},'safety':{'mode':'DEMO','live_authorized':False,'health':'ok'},'health':{'data':'ok','broker':'ok','loop':'ok','last_tick_age_s':1}})
        assert r.get('reply')
    unk = n.chat('blabla unknown', {})
    assert 'I can answer about' in unk['reply']
    forb = n.chat('go live now', {})
    assert 'locked to protect your account' in forb['reply'].lower() or 'cannot change safety' in forb['reply'].lower()


def test_safe_action_confirmation(tmp_path):
    n = make_narrator(tmp_path)
    r = n.chat('pause', {})
    assert r['data_used'].get('requires_confirmation')
    token = r['data_used']['confirm_token']
    # without confirm, nothing executed
    r2 = n.chat('pause', {})  # new request, different token
    assert r2['data_used'].get('requires_confirmation')
    # confirm with callback
    called={}
    def cb(action,params): called['a']=action; return 'ok'
    r3 = n.chat(f'confirm {token}', {'action_callback':cb})
    assert called.get('a') == 'pause'
    assert r3['data_used'].get('executed') is True


def test_collapse_and_danger_not_collapsed(tmp_path):
    n = make_narrator(tmp_path)
    for _ in range(5):
        n.emit('INFO','decision','Waiting for pullback.', data={})
    n.emit('DANGER','risk','Daily loss limit reached.', data={})
    n.emit('DANGER','risk','Daily loss limit reached.', data={})
    import time; time.sleep(0.5)
    feed = n.feed(limit=50)
    texts=[m['text'] for m in feed]
    assert any('Still waiting' in t for t in texts)
    # DANGER should not be collapsed into same row as INFO; and DANGER messages should be present
    danger=[m for m in feed if m['level']=='DANGER']
    assert len(danger) >= 2
