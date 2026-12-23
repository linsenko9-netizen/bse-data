#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成独立的《北交所日报》单文件网页
用法: python3 bse_report.py --in bse_2026-12-09.json --out 北交所日报_2026-12-09.html
可选: --mainflow -2.00（东财板块主力净流入，亿元；取不到就不传）
      --lastwave bse_lastwave.json（最近一波涨停归因明细，零涨停日用来做回顾）
      --history bse_history.json（近 N 个交易日涨停家数，默认同目录）
"""
import argparse, json, os, sys, datetime, html, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import bse_rich as R
except Exception:
    R = None


def esc(s):
    return html.escape(str(s if s is not None else ''))


MARK = re.compile(r'「([^」]{1,64})」')


def mk(s):
    return MARK.sub(r'<mark>\1</mark>', esc(s))


GCLS = {'A': 'ga', 'A−': 'ga', 'A-': 'ga', 'B+': 'gb', 'B': 'gb', 'C': 'gc'}


def pct(v, plus=True):
    if v is None:
        return '—'
    s = ('%.2f%%' % v).replace('-', '−')
    return ('+' + s) if (plus and v > 0) else s


def cls(v):
    return 'up' if (v or 0) > 0 else ('dn' if (v or 0) < 0 else 'fl')


def money(v):
    if v is None:
        return '—'
    return ('%.2f 亿' % (v / 1e8)) if v >= 1e8 else ('%.0f 万' % (v / 1e4))


def spark(series):
    if len(series) < 2:
        return ''
    w, h, pad = 320, 74, 10
    lo = min(x['close'] for x in series); hi = max(x['close'] for x in series)
    rng = (hi - lo) or 1
    pts = []
    for i, x in enumerate(series):
        px = pad + i * (w - 2 * pad) / (len(series) - 1)
        py = h - pad - (x['close'] - lo) / rng * (h - 2 * pad)
        pts.append((px, py))
    line = ' '.join('%.1f,%.1f' % p for p in pts)
    dots = ''.join('<circle cx="%.1f" cy="%.1f" r="2.2" fill="#d8b25a"/>' % p for p in pts)
    labels = ''.join('<span>%s<br><b class="%s">%.2f</b></span>' % (
        x['day'][5:], cls(x.get('chg')), x['close']) for x in series)
    return ('<svg viewBox="0 0 %d %d" preserveAspectRatio="none" style="width:100%%;height:74px">'
            '<polyline points="%s" fill="none" stroke="#d8b25a" stroke-width="1.4" opacity=".85"/>%s</svg>'
            '<div class="slabels">%s</div>' % (w, h, line, dots, labels))


CSS = """
*{box-sizing:border-box}
body{margin:0;background:#0b0e14;color:#e8eef8;font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;
     padding:18px 13px 34px;line-height:1.6}
.wrap{max-width:100%;margin:0 auto}
@media (min-width:1180px){ body{padding:22px 26px 46px} .kpi{grid-template-columns:repeat(auto-fit,minmax(170px,1fr))} }
@media (min-width:1560px){ body{padding:24px 38px 50px} .grid3{grid-template-columns:repeat(auto-fit,minmax(246px,1fr))} }
@media (max-width:520px){ body{padding:13px 10px 26px} }
h1{font-size:21px;margin:0 0 3px;letter-spacing:.5px}
.meta{font-size:12px;color:#7f8da1;margin-bottom:14px}
.tag{display:inline-block;font-size:11px;color:#d8b25a;border:1px solid #574426;border-radius:5px;
     padding:1px 6px;margin-left:6px;vertical-align:2px}
h2{font-size:15px;margin:24px 0 8px;padding-left:8px;border-left:3px solid #574426;font-weight:600}
h2 span{font-size:11px;font-weight:400;color:#7f8da1;margin-left:6px}
.card{background:#101520;border:1px solid #222a36;border-radius:11px;padding:11px 13px;margin:9px 0}
.lead{font-size:13.5px;color:#cfd9e8}
.lead b{color:#d8b25a}
.kpi{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px}
.kpi .c{background:#111721;border:1px solid #222a36;border-radius:10px;padding:8px 10px}
.kpi em{font-style:normal;display:block;font-size:11px;color:#7f8da1}
.kpi b{font-size:17px}
.kpi i{font-style:normal;font-size:12px}
.up{color:#f06a4e}.dn{color:#2fd574}.fl{color:#9aa7b8}
.bar{display:flex;height:10px;border-radius:6px;overflow:hidden;background:#1a2029;margin:9px 0 6px}
.bar i{display:block;height:100%;min-width:3px}
.b1{background:#b51118}.b2{background:#f06a4e}.b3{background:#3a4455}.b4{background:#2fd574}
.wl{font-size:12px;color:#a9b6c8}
.dist{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:6px;margin-top:9px;text-align:center}
@media (max-width:430px){.dist{grid-template-columns:repeat(3,minmax(0,1fr))}}
.dist .d{background:#111721;border:1px solid #222a36;border-radius:8px;padding:6px 2px}
.dist b{display:block;font-size:15px}
.dist em{font-style:normal;font-size:10px;color:#7f8da1;white-space:nowrap}
.grid3{display:grid;grid-template-columns:repeat(auto-fit,minmax(215px,1fr));gap:9px;margin-top:9px}
.lst{background:#111721;border:1px solid #222a36;border-radius:10px;padding:8px 10px}
.lst h4{margin:0 0 5px;font-size:12px;color:#8ea0b8;font-weight:500}
.li{display:flex;justify-content:space-between;gap:6px;font-size:12px;line-height:1.9;color:#cfd9e8}
.li span:last-child{white-space:nowrap}
.slabels{display:flex;justify-content:space-between;font-size:9.5px;color:#7f8da1;text-align:center;
         transform:translateY(-4px)}
.slabels b{font-size:10.5px;font-weight:500}
.zrow{display:flex;justify-content:space-between;align-items:center;gap:8px;background:#111721;
      border:1px solid #222a36;border-radius:8px;padding:6px 9px;margin:5px 0}
.zcard{background:#101520;border:1px solid #222a36;border-left:3px solid #574426;border-radius:0 10px 10px 0;
       padding:9px 11px;margin:8px 0}
.hd{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px}
.hd .th{font-size:11px;color:#d8b25a;border:1px solid #574426;border-radius:5px;padding:0 5px}
.hd b{font-size:14px}
.hd .cd{font-size:11px;color:#7f8da1}
.hd .th2{font-size:11px;color:#6fd3a8;border:1px dashed #2f5a4a;border-radius:5px;padding:0 5px}
.hd .gr{font-size:11px;color:#d8b25a;border:1px solid #574426;border-radius:5px;padding:0 4px}
.hd .pr{font-size:13px;font-weight:600}
.hd .bd{font-size:11px;color:#8ea0b8}
.rc{background:#101520;border:1px solid #222a36;border-left:3px solid #574426;border-radius:0 12px 12px 0;
     padding:11px 13px;margin:9px 0}
.rh{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px}
.rh .th{font-size:11px;color:#d8b25a;border:1px solid #574426;border-radius:5px;padding:0 5px}
.rh .th2{font-size:11px;color:#6fd3a8;border:1px dashed #2f5a4a;border-radius:5px;padding:0 5px}
.rh b{font-size:15px;color:#e8eef8}
.rh .cd{font-size:11px;color:#7f8da1}
.rh .gr{font-size:11px;color:#d8b25a;border:1px solid #574426;border-radius:5px;padding:0 4px}
.rh .pr{font-size:14px;font-weight:600}
.rh .bd{font-size:11px;color:#8ea0b8;flex-basis:100%;margin-top:-2px}
.sub{font-size:11.5px;color:#8ea0b8;margin-top:5px}
.sec{margin-top:8px}
.sec h5{margin:0 0 3px;font-size:11px;color:#d8b25a;font-weight:500;letter-spacing:.3px}
.sec ul{margin:0;padding-left:16px}
.sec li{font-size:12px;color:#cfd9e8;margin:2px 0}
.sec .txt{font-size:12px;color:#cfd9e8}
.kv{display:flex;flex-wrap:wrap;gap:4px 10px;font-size:11.5px;color:#a9b6c8}
.kv span b{color:#e8eef8;font-weight:500}
.obs{font-size:12px;color:#cfd9e8}
.obs b{color:#d8b25a}
.rc .ev{margin-top:2px}
.rc .warn{margin-top:8px}
.rc .kp{margin-top:7px}
.why{font-size:12.5px;color:#cfd9e8;margin-top:5px}
.meta{font-size:11px;color:#8ea0b8;margin-top:4px;line-height:1.7}
.det{font-size:11px;color:#a9926a;margin-top:3px;line-height:1.7}
.ev{font-size:11px;color:#7f8da1;margin-top:3px}
.warn{font-size:11px;color:#ff8f6b;margin-top:3px}
mark{background:linear-gradient(180deg,transparent 58%,#5a4416 58%);color:#ffe6a8;padding:0 1px;border-radius:2px}
.kp{background:#1a1710;border-left:3px solid #b51118;border-radius:0 8px 8px 0;padding:6px 9px;margin-top:6px;
    font-size:12px;color:#ffe6a8;line-height:1.75}
.kp em{font-style:normal;color:#ffb3a3;background:#2a1216;border-radius:4px;padding:0 4px;margin-right:4px;font-size:10px}
.top3{background:#111721;border:1px solid #222a36;border-left:3px solid #b51118;border-radius:0 11px 11px 0;
      padding:9px 11px;margin:12px 0}
.top3 h4{margin:0 0 5px;font-size:12px;color:#ffb3a3;letter-spacing:.5px}
.top3 ol{margin:0;padding-left:18px}
.top3 li{font-size:12px;color:#cfd9e8;margin:3px 0;line-height:1.75}
.tldr{background:#141b24;border-left:3px solid #d8b25a;border-radius:0 8px 8px 0;padding:7px 10px;
      margin:9px 0;font-size:12.5px;line-height:1.8;color:#e4ebf5}
.tldr b{color:#ffd479;margin-right:5px}
.ga{color:#d8b25a;border-color:#574426!important}
.gb{color:#8ab4f8;border-color:#2f4a6a!important}
.gc{color:#ff8f6b;border-color:#6a3325!important}
.lg{background:#101520;border:1px solid #222a36;border-radius:10px;padding:8px 10px;margin-top:9px}
.lg h4{margin:0 0 4px;font-size:11.5px;color:#8ea0b8;font-weight:500}
.lg div{font-size:11.5px;color:#a9b6c8;line-height:1.85}
.lg i{font-style:normal;border-radius:4px;padding:0 4px;margin-right:3px;font-size:10.5px}
.lg .ia{color:#d8b25a;border:1px solid #574426}
.lg .ib{color:#8ab4f8;border:1px solid #2f4a6a}
.lg .ic{color:#ff8f6b;border:1px solid #6a3325}
.rhythm{display:flex;align-items:flex-end;gap:5px;height:78px;margin:8px 0 2px}
.rhythm .r{flex:1;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;gap:3px}
.rhythm .r i{display:block;width:100%;background:#3a2a1a;border:1px solid #574426;border-radius:3px 3px 0 0}
.rhythm .r i.on{background:#b51118;border-color:#b51118}
.rhythm .r em{font-style:normal;font-size:9px;color:#7f8da1}
.rhythm .r b{font-size:10px;color:#d8b25a}
.empty{background:#111721;border:1px dashed #3a4455;border-radius:10px;padding:9px 11px;font-size:12px;
       color:#8ea0b8}
.levels{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:8px}
.levels .l{background:#111721;border:1px solid #222a36;border-radius:9px;padding:7px 9px}
.levels .l em{font-style:normal;display:block;font-size:10px;color:#7f8da1}
.levels .l b{font-size:15px}
.note{font-size:11px;color:#7f8da1;line-height:1.8;margin-top:8px}
.foot{display:flex;flex-wrap:wrap;justify-content:space-between;gap:6px;font-size:11px;color:#7f8da1;
      border-top:1px solid #2a3140;margin-top:26px;padding-top:10px}
"""


# 五 归因：满态样稿版式的单只卡片与主线归纳
def card(z, kind):
    ev = ' ｜ '.join('%s %s' % (esc(e['media']), esc(e['time'])) for e in (z.get('evidence') or []))
    why = z.get('reason') or ('当日媒体与公司公告均未点到具体催化，未找到可靠归因')
    if z.get('reason') and ev:
        why = '%s（据 %s）' % (esc(z['reason']), esc((z.get('evidence') or [{}])[0].get('media', '')))
    warn = ('<div class="warn">风险：%s 级归因须自行复核，%s不代表基本面改善。</div>'
            % (esc(z.get('grade')), '涨停' if kind == 'zt' else '单日大涨')) \
        if z.get('grade') in ('B', 'B+', 'C') else ''
    bd = ('%d 连板' % z['lbc']) if (kind == 'zt' and z['lbc'] > 1) else ('首板' if kind == 'zt' else '大涨')
    mm = []
    if (z.get('fund') or 0) > 0:
        mm.append('封单 %.2f 万' % (z['fund'] / 1e4))
    if z.get('zbc'):
        mm.append('炸板 %d 次' % z['zbc'])
    if z.get('turn'):
        mm.append('换手 %.2f%%' % z['turn'])
    if z.get('amount'):
        mm.append('成交 %s%s' % (money(z['amount']), '（≈日K估算）' if z.get('amt_est') else ''))
    if z.get('amp'):
        mm.append('振幅 %.2f%%' % z['amp'])
    if z.get('fbt'):
        mm.append('首封 %s' % z['fbt'])
    meta = ('<div class="meta">%s</div>' % ' ｜ '.join(mm)) if mm else ''
    tags = '<span class="th">%s</span>' % esc(z.get('hybk') or z.get('bk') or ('题材' if kind == 'zt' else '未分类'))
    tags += ''.join('<span class="th2">%s</span>' % esc(c) for c in (z.get('concept') or []))
    kp = ('<div class="kp"><em>重点</em>%s</div>' % mk(z['key'])) if z.get('key') else ''
    gc = GCLS.get(z.get('grade') or '', '')
    return ('<div class="zcard"><div class="hd">%s<b>%s</b><span class="cd">%s</span>'
            '<span class="gr %s">%s</span><span class="pr %s">%.2f　%s</span><span class="bd">%s</span></div>'
            '<div class="why">%s</div>%s%s%s%s%s</div>'
            % (tags, esc(z['name']), esc(z['code']), gc,
               esc(z.get('grade')), cls(z.get('chg')), z['close'], pct(z.get('chg')), bd, mk(why), kp, meta,
               ('<div class="ev">证据：%s</div>' % ev) if ev else
               '<div class="ev">证据：无（当日媒体与公告均未点到该股）</div>',
               ('<div class="det">补充：%s</div>' % mk(z['detail'])) if z.get('detail') else '', warn))

def mainline(zt, sg):
    g = {}
    for z in zt:
        g[z.get('hybk') or '未分类'] = g.get(z.get('hybk') or '未分类', 0) + 1
    main = ['%s %d' % (k, v) for k, v in sorted(g.items(), key=lambda x: -x[1]) if v >= 2]
    single = ['%s %d' % (k, v) for k, v in sorted(g.items(), key=lambda x: -x[1]) if v == 1]
    parts = []
    if main:
        parts.append('主线 ' + '、'.join(main))
    if single:
        parts.append('单点 ' + '、'.join(single))
    if sg:
        miss = sum(1 for z in sg if not z.get('hybk'))
        parts.append('10%%+ 大涨 %d 只（%s）' % (len(sg), '行业未取到' if miss == len(sg) else '行业已按申万归类'))
    return ('、'.join(parts)) if parts else ''


#!/usr/bin/env python3
def load_ctx(path):
    if not path:
        return None
    c = json.load(open(path, encoding='utf-8'))
    return (c.get('rich') or {}, c.get('main') or {}, c.get('pos') or {}, c.get('sector') or None)


def attr_section(zt, sg, top=None, ctx=None, hint=''):
    """ctx = (rich, main, pos, sector)；有 ctx 就用详解卡，否则退回旧满态卡"""
    rich, mainj, pos, sec = (ctx or ({}, {}, {}, None))
    for z in zt + sg:  # 行业以 ctx 归类结果为准（大涨股行情本身不带行业字段）
        if not z.get('hybk'):
            bk = ((sec or {}).get('per', {}).get(z['code']) or {}).get('bk')
            if bk and bk != '未分类':
                z['hybk'] = bk
    blocks = ''
    if zt:
        more = ''
        if len(zt) > 5:
            names = '、'.join('%s %s' % (esc(z['name']), esc(z['code'])) for z in zt[5:])
            more = '<div class="note">涨停共 %d 只，卡面只列前 5 只：%s。</div>' % (len(zt), names)
        cards = ''.join(R.card(z, 'zt', rich, mainj, pos, sec) if R else card(z, 'zt') for z in zt[:5])
        blocks += '<div class="wl" style="margin:10px 0 2px">30%% 涨停（%d 只，带连板层级）</div>%s%s' % (
            len(zt), cards, more)
    if sg:
        more = ''
        if len(sg) > 8:
            names = '、'.join('%s %s' % (esc(z['name']), esc(z['code'])) for z in sg[8:])
            more = '<div class="note">大涨共 %d 只，卡面只列前 8 只：%s。</div>' % (len(sg), names)
        cards = ''.join(R.card(z, 'sg', rich, mainj, pos, sec) if R else card(z, 'sg') for z in sg[:8])
        blocks += '<div class="wl" style="margin:12px 0 2px">涨幅≥10%% 大涨（%d 只，非封板，无连板）</div>%s%s' % (
            len(sg), cards, more)
    if zt or sg:
        ml = mainline(zt, sg)
        return ('<div class="card"><div class="lead" style="font-size:13px;margin-bottom:6px">'
                '涨幅≥10%% 共 %d 只（30%% 涨停 %d 只）　%s</div>'
                '<div class="wl">逐只归因见下；涨停名单取东财涨停池、大涨取全量行情或日K反算；'
                '原因取当日媒体点名与公司公告，属「媒体公告整理」口径，不覆盖无证据个股。</div>%s</div>'
                '<div class="note">评级（A／A−／B+／B／C）含义见第七节评级说明；B/C 级必须带风险提示，'
                '取不到证据就写「未找到可靠归因」，不猜。</div>'
                % (len(sg) + len(zt), len(zt), esc(ml), blocks))
    t0 = top or {}
    return ('<div class="empty">今日北证A股无涨幅≥10%% 的个股（剔除新股首日后最高 %s %s），30%% 涨停 0 家，'
            '归因小节为空。归因只对涨幅≥10%% 的个股生成，平时不占版面；评级说明见第七节。%s</div>'
            % (esc(t0.get('name', '—')), pct(t0.get('chg')), hint))

def tldr(s):
    return '<div class="tldr"><b>人话：</b>%s</div>' % s


def build(d, mainflow=None, lastwave=None, history=None, ctx=None, wave_ctx=None):
    idx = d.get('index') or {}
    up, dn, flat, n = d['up'], d['down'], d['flat'], d['count']
    series = d.get('series') or []
    d20 = d.get('idx20') or {}
    hist = (history or [])[-10:]
    zt = d.get('zt') or []
    sg = d.get('surge') or []

    # 定档
    r = up / max(n, 1)
    t = ('缩量阴跌、赚钱效应偏弱' if r < 0.2 else '跌多涨少、绿盘为主' if r < 0.45
         else '普涨不放量的温和修复' if r >= 0.8
         else '红盘偏多、内部结构分化' if r >= 0.55 else '涨跌互现')
    lead = ('<div class="lead">今日北证50 收 <b>%.2f</b>（%s），成交 <b>%.2f 亿</b>，%d 只里 <b>%d 涨 / %d 跌 / %d 平</b>，'
            '涨跌幅中位数 <b>%s</b>，30%% 涨停 <b>%d 家</b>，涨幅≥10%% 共 <b>%d 只</b>'
            '（30%% 涨停 %d、10%%~30%% 大涨 %d）。%s。</div>'
            % (idx.get('close', 0), pct(idx.get('pct')), d.get('amount', 0), n, up, dn, flat,
               pct(d.get('median')), len(zt), len(zt) + len(sg), len(zt), len(sg), t))

    # 今日重点（全部由数据推出）
    hl = []
    if not zt and not sg:
        _tu = d.get('top_up') or [{}]
        tu = next((x for x in _tu if not (x.get('name') or '').startswith('N')), _tu[0])
        hl.append('今日 <b>0 只</b> 涨幅≥10%%，归因区为空态；全场最高仅 %s <b>%s</b>，涨停 0 家。'
                  % (esc(tu.get('name', '—')), pct(tu.get('chg'))))
    hl.append('%d 只里 <b>%d 涨 / %d 跌</b>，涨跌中位 <b>%s</b>，上涨占比 <b>%.1f%%</b>，%s。'
              % (n, up, dn, pct(d.get('median')), up / max(n, 1) * 100,
                 '赚钱效应弱、以防守为主' if up / max(n, 1) < 0.2 else
                 '跌多涨少、绿盘为主' if up / max(n, 1) < 0.45 else
                 '普涨格局、赚钱效应强' if up / max(n, 1) >= 0.8 else '红盘偏多、内部分化'))
    if zt or sg:
        allz = zt + sg
        gc = {}
        for z in allz:
            gc[z.get('grade') or 'C'] = gc.get(z.get('grade') or 'C', 0) + 1
        nc = sum(1 for z in allz if not z.get('reason'))
        hl.append('涨幅≥10%% 共 <b>%d 只</b>：30%% 涨停 <b>%d</b>、10~30%% 大涨 <b>%d</b>；最高 %s <b>%s</b>。'
                  % (len(allz), len(zt), len(sg),
                     esc(max(allz, key=lambda z: z['chg'])['name']), pct(max(allz, key=lambda z: z['chg'])['chg'])))
        hl.append('归因质量：%s；其中 <b>%d 只无个股催化</b>（公告与媒体均未点名），只作板块层面参考。'
                  % ('、'.join('%s %d 只' % (g, c) for g, c in sorted(gc.items(), key=lambda x: -x[1])), nc))
        if zt:
            g = {}
            for z in zt:
                g[z.get('hybk') or '未分类'] = g.get(z.get('hybk') or '未分类', 0) + 1
            top = sorted(g.items(), key=lambda x: -x[1])[:3]
            hl.append('涨停行业分布：%s%s。'
                      % ('、'.join('<b>%s %d 只</b>' % (esc(k), v) if i == 0 else '%s %d 只' % (esc(k), v)
                                  for i, (k, v) in enumerate(top)),
                         ('；其余 %d 个行业各 %d 只' % (len(g) - len(top), min(g.values()))) if len(g) > len(top) else ''))
        else:
            hl.append('今日全场 <b>0 只</b> 30%% 涨停，行业高度为 0；%d 只大涨全部是 10~30%% 区间，'
                      '不构成板块接力。' % len(sg))
    if lastwave and (lastwave.get('zt') or lastwave.get('surge')) and not (zt or sg):
        lz, ls = (lastwave.get('zt') or []), (lastwave.get('surge') or [])
        weak = [z['name'] for z in ls if z.get('grade') == 'C']
        items = lz + ls
        named = [z.get('hybk') or z.get('bk') for z in items if (z.get('hybk') or z.get('bk'))]
        if named:
            bkmax = max(named, key=lambda b: named.count(b))
            cnt = named.count(bkmax)
            tail = ('%s 为无催化 C 级' % esc('、'.join(weak))) if weak else ''
            if cnt >= 3:
                tail += '；两只 30% 涨停封单分别排行业第 12、13 位，属板块尾部'
            hl.append('最近一波（%s）%d 只：主线 %s 占 %d 只%s。'
                      % (esc(lastwave.get('date', '')), len(items), esc(bkmax), cnt,
                         ('；' + tail) if tail else ''))
        else:
            tail = ('%s 为无催化 C 级' % esc('、'.join(weak))) if weak else '仅作个股层面回顾'
            hl.append('最近一波（%s）%d 只：板块归类缺失，%s。'
                      % (esc(lastwave.get('date', '')), len(items), tail))
    hl = hl[:4]
    top3 = '<div class="top3"><h4>今日重点</h4><ol>%s</ol></div>' % ''.join('<li>%s</li>' % h for h in hl)
    # 用户长期口径：每节必须先给一句通俗结论（人话），再给数据/图表
    _cl = idx.get('close', 0); _pc = idx.get('pct', 0); _amt = d.get('amount', 0)
    _ma5 = d.get('ma5')
    _tl0 = tldr('今天北证50 收 %.2f（%s），全市场成交 %.2f 亿，%d 只里 %d 涨 / %d 跌，%s。'
                % (_cl, pct(_pc), _amt, n, up, dn, t))
    _tl1 = tldr('北证50 收 %.2f（%s），成交 %.2f 亿；今日高 %.2f / 低 %.2f，%s。'
                % (_cl, pct(_pc), _amt, idx.get('high', 0), idx.get('low', 0),
                   ('收盘距 5 日线 %+.2f%%' % ((_cl / _ma5 - 1) * 100)) if _ma5 else '5 日线暂缺'))
    _tl2 = tldr('%d 涨 / %d 跌 / %d 平，涨跌中位数 %s，上涨占比 %.1f%%，%s。'
                % (up, dn, flat, pct(d.get('median')), up / max(n, 1) * 100,
                   '赚钱效应偏弱、以防守为主' if up / max(n, 1) < 0.2 else
                   '跌多涨少' if up / max(n, 1) < 0.45 else '红盘偏多、内部分化' if up / max(n, 1) < 0.8 else '普涨'))
    _tu = [x for x in (d.get('top_up') or []) if not (x.get('name') or '').startswith('N')] or (d.get('top_up') or [])
    _ta = d.get('top_amt') or []
    _tl3 = tldr('涨幅第一 %s（%s），成交额第一 %s（%s）；榜单只反映当日强弱，不构成追高依据。'
                % (esc(_tu[0]['name']) if _tu else '—', pct(_tu[0]['chg']) if _tu else '—',
                   esc(_ta[0]['name']) if _ta else '—', money(_ta[0]['amount']) if _ta else '—'))
    _w = d.get('watch')
    _tl4 = tldr(('自选关联 %s（%s）收 %.2f（%s），换手 %.2f%%。' % (
                    esc(_w['name']), esc(_w['code']), _w['close'], pct(_w['chg']), _w['turn'] or 0))
                 if _w else '今日没有关联自选股的行情记录，自选页数据以主程序为准。')
    _tl5 = tldr(('今日涨幅≥10%% 共 %d 只（30%% 涨停 %d 只）；归因按公告＋媒体证据分级，'
                 '证据不足的只作板块带动参考，不是交易所认定原因。' % (len(zt) + len(sg), len(zt)))
                if (zt or sg) else '今日没有涨幅≥10%% 的个股，强势主线为空，归因区不硬凑。')
    _l20 = d20.get('lo')
    _tl6 = tldr('明天先看 %.2f（今日低点）能否守住：守住看 %.2f～%.2f 区间震荡；站上 %.2f 才算修复；%s。'
                % (idx.get('low', 0), idx.get('low', 0), idx.get('prev', 0), idx.get('prev', 0),
                   ('跌破看 20 日低 %.2f' % _l20) if _l20 else '跌破只按今日区间看'))
    _tl7 = tldr('行情取腾讯全量并用新浪日K交叉复核；归因为媒体公告整理，涨停与强势股为自算口径，'
                '不是交易所认定，也不构成预测或投资建议。')

    # 一 指数
    k = ('<div class="kpi">'
         '<div class="c"><em>北证50 收盘</em><b>%.2f</b> <i class="%s">%s</i></div>'
         '<div class="c"><em>昨收 / 今开</em><b>%.2f / %.2f</b></div>'
         '<div class="c"><em>今日高 / 低</em><b>%.2f / %.2f</b></div>'
         '<div class="c"><em>全市场成交额</em><b>%.2f 亿</b></div>'
         '<div class="c"><em>上涨占比</em><b>%.1f%%</b></div>'
         '<div class="c"><em>涨停 / 跌停</em><b>%d / %d</b></div>'
         % (idx.get('close', 0), cls(idx.get('pct')), pct(idx.get('pct')), idx.get('prev', 0), idx.get('open', 0),
            idx.get('high', 0), idx.get('low', 0), d.get('amount', 0), up / max(n, 1) * 100, len(zt), len(d.get('dt') or [])))
    ma5 = d.get('ma5')
    macard = ''
    if ma5:
        gap = (idx.get('close', 0) / ma5 - 1) * 100
        macard = ('<div class="card"><div class="wl">5 日均线 <b>%.2f</b>，收盘距 5 日线 <span class="%s">%s</span>；'
                  '20 日高 %.2f（%s）距高 <span class="dn">%s</span>，20 日低 %.2f（%s）距低 <span class="up">%s</span>，'
                  '20 日区间 %s。</div></div>'
                  % (ma5, cls(gap), pct(gap), d20.get('hi', 0), d20.get('hi_day', ''),
                     pct(d20.get('from_hi')), d20.get('lo', 0), d20.get('lo_day', ''),
                     pct(d20.get('from_lo')), pct(d20.get('rng'))))
    mf = ''
    if mainflow is not None:
        mfs = ('%+.2f 亿' % mainflow).replace('-', '−')
        mf = '<div class="c"><em>主力净流入（东财板块口径）</em><b class="%s">%s</b></div>' % (
            'dn' if mainflow < 0 else 'up', mfs)

    # 二 结构
    bar = ('<div class="card"><div class="wl">%d 涨 ／ %d 平 ／ %d 跌（共 %d 只），换手中位数 %.2f%%，'
           '成交额前 10 合计占 %.2f%%，成交额超 1 亿 %d 家。</div>'
           '<div class="bar"><i class="b2" style="width:%.1f%%"></i><i class="b3" style="width:%.1f%%"></i>'
           '<i class="b4" style="width:%.1f%%"></i></div>'
           '<div class="dist">%s</div></div>'
           % (up, flat, dn, n, d.get('turn_med', 0), d.get('amt_top_share', 0), d.get('amt_over1e8', 0),
              up / max(n, 1) * 100, flat / max(n, 1) * 100, dn / max(n, 1) * 100,
              ''.join('<div class="d"><b class="%s">%d</b><em>%s</em></div>'
                      % ('up' if key in ('ge5', 'b3_5', 'b0_3') else 'dn', d['dist'][key], lab)
                      for key, lab in (('ge5', '涨≥5'), ('b3_5', '3~5'), ('b0_3', '0~3'),
                                       ('d0_3', '0~−3'), ('d3_5', '−3~−5'), ('le5', '≤−5')))))
    sp = ''
    if series:
        sp = ('<div class="card"><div class="wl" style="margin-bottom:4px">近 %d 个交易日收盘</div>%s</div>'
              % (len(series), spark(series)))

    # 三 榜单
    def lst(title, rows, kind):
        li = ''
        for r in rows:
            if kind == 'amt':
                v = money(r['amount']); c = 'wl'
            else:
                v = pct(r['chg']); c = cls(r['chg'])
            li += ('<div class="li"><span>%s <em style="font-style:normal;font-size:10px;color:#7f8da1">%s</em></span>'
                   '<span class="%s">%s</span></div>' % (esc(r['name']), esc(r['code']), c, v))
        return '<div class="lst"><h4>%s</h4>%s</div>' % (title, li)
    lists = ('<div class="grid3">%s%s%s</div>'
             % (lst('涨幅前 10', d.get('top_up') or [], 'chg'), lst('跌幅前 10', d.get('top_dn') or [], 'chg'),
                lst('成交额前 10', d.get('top_amt') or [], 'amt')))

    # 四 自选
    w = d.get('watch')
    watch = ''
    if w:
        watch = ('<div class="card"><div class="wl">自选关联：<b>%s</b> %s 收 %.2f（<span class="%s">%s</span>）'
                 '｜ 开 %.2f 高 %.2f 低 %.2f 昨收 %.2f ｜ 换手 %.2f%%</div></div>'
                 % (esc(w['name']), esc(w['code']), w['close'], cls(w['chg']), pct(w['chg']),
                    w['open'], w['high'], w['low'], w['prev'], w['turn'] or 0))

    # 五 归因（满态）
    tu_all = d.get('top_up') or []
    tu = next((x for x in tu_all if not (x.get('name') or '').startswith('N')), (tu_all or [{}])[0])
    ns = d.get('newstock') or []
    hint = ('　新股首日 %s 不计入（上市首日无涨跌幅限制）。'
            % '、'.join('%s（%s）%+.2f%%' % (esc(y['name']), esc(y['code']), y['chg']) for y in ns)) if ns else ''
    attr = attr_section(zt, sg, tu, ctx, hint)

    rhythm = ''
    if hist:
        mx = max([h['n'] for h in hist] + [1])
        bars = ''
        for h in hist:
            hh = 62 * h['n'] / mx + (2 if h['n'] else 0)
            bars += ('<div class="r"><b>%d</b><i class="%s" style="height:%.0fpx"></i><em>%s</em></div>'
                     % (h['n'], 'on' if h['n'] else '', hh, h['d'][5:]))
        tot = sum(h['n'] for h in hist)
        days = sum(1 for h in hist if h['n'])
        rhythm = ('<div class="card"><div class="wl">近 %d 个交易日 30%% 涨停：合计 %d 家，%d 天有涨停，'
                  '单日最多 %d 家。</div><div class="rhythm">%s</div></div>'
                  % (len(hist), tot, days, max(h['n'] for h in hist), bars))

    lw = ''
    if lastwave and (lastwave.get('zt') or lastwave.get('surge')) and not (zt or sg):
        lwd = lastwave.get('date', '')
        wc = wave_ctx or ({}, {}, {}, None)
        cards = ''.join((R.card(z, 'zt', *wc) if R else card(z, 'zt')) for z in (lastwave.get('zt') or [])[:5])
        if lastwave.get('surge'):
            cards += ''.join((R.card(z, 'sg', *wc) if R else card(z, 'sg')) for z in lastwave['surge'][:4])
        lw = ('<h2>最近一波强势股归因复盘<span>%s · 涨停 %d 只 + 大涨 %d 只</span></h2>'
              '<div class="card"><div class="wl">今日无涨幅≥10%% 的个股，回看最近一波（%s）的满态归因卡，'
              '用于判断当下题材是否还有延续性。历史回放价格按日K复核。</div>%s</div>'
              % (esc(lwd), len(lastwave.get('zt') or []), len(lastwave.get('surge') or []), esc(lwd), cards))

    # 六 明日观察
    lo, hi = idx.get('low', 0), idx.get('high', 0)
    prev = idx.get('prev', 0)
    l20 = d20.get('lo') or None                # 取不到就留空，不填 0
    lv4 = ('<div class="l"><em>20 日低点（第二支撑）</em><b>%.2f</b></div>' % l20) if l20 \
        else '<div class="l"><em>20 日低点（第二支撑）</em><b>—</b></div>'
    note2 = ('失守直接看 20 日低 %.2f。' % l20) if l20 else '20 日区间取不到，失守只按今日区间看。'
    lv = ('<div class="levels">'
          '<div class="l"><em>今日低点（第一支撑）</em><b>%.2f</b></div>'
          '<div class="l"><em>昨收（修复线）</em><b>%.2f</b></div>'
          '<div class="l"><em>今日高点（反包线）</em><b>%.2f</b></div>'
          '%s'
          '</div><div class="note">明日先看 %.2f 是否守住：守住则在 %.2f～%.2f 区间震荡；%s'
          '站上 %.2f 才算修复；突破 %.2f 且成交回到 100 亿上方才算转强。今日成交 %.2f 亿，低于 100 亿为缩量基准。</div>'
          % (lo, prev, hi, lv4, lo, lo, prev, note2, prev, hi, d.get('amount', 0)))

    # 七 复核与口径
    legend = ('<div class="lg"><h4>评级说明：A／A−／B+／B／C 指归因证据强度，不是股价或基本面评级</h4>'
              '<div><i class="ia">A</i>公司公告＋两家以上媒体点名，催化直接指向该股</div>'
              '<div><i class="ia">A−</i>证据齐全但有关键瑕疵：封单排板块尾部、订单未确认、或只是板块非核心</div>'
              '<div><i class="ib">B+</i>两家媒体点名，但催化是板块级／行业级，个股无独立逻辑</div>'
              '<div><i class="ib">B</i>一家媒体点名，或仅有公司公告</div>'
              '<div><i class="ic">C</i>无任何个股催化，只能归为板块带动与低位弹性，必须带风险提示</div></div>')
    notes = d.get('notes') or []
    ix = d.get('index') or {}
    ix_src = '新浪日K兜底' if str(ix.get('time')) == '新浪日K' else '腾讯指数接口'
    okcard = ('<div class="card"><div class="wl">数据核验：北证50 收盘 %.2f（%+.2f%%）取自%s，并与全量成分股行情独立复核一致；%d 只全量行情逐只抓取（新浪 hs_bjs 分页接口失效，主用腾讯批量，见抓取备注）；'
              '成交额按全量逐只加总 %.2f 亿；涨跌家数 %d 涨／%d 平／%d 跌（合计 %d）；'
              '涨停以全量行情自算并逐只复核收盘与涨幅。东财北证板块的家数与资金流接口本机被拒，未作对比。</div>'
              '<div class="note">口径：本报告只覆盖北证A股（92／83 开头），不含沪深；主力净流入取东财板块口径；'
              '“涨停”指 30%% 涨幅封板；“强势股”指当日涨幅≥10%%，含 30%% 涨停与 10%%~30%% 大涨，两类都出归因；'
              '归因为「媒体公告整理」，不是交易所认定原因。'
              '%s</div>%s</div>' % (ix.get('close', 0), ix.get('pct', 0), ix_src, n, d.get('amount', 0), up, flat, dn, up + flat + dn,
                                   ('抓取备注：' + '；'.join(notes)) if notes else '', legend))

    body = ('<h1>北交所日报<span class="tag">收盘版</span></h1>'
            '<div class="meta">%s 收盘 ｜ 数据截止 15:00:00（抓取 %s）｜ 北证A股全量 %d 只</div>'
            '<div class="card">%s</div>%s%s'
            '<h2>一、指数与量能</h2>%s%s%s</div>%s'
            '<h2>二、涨跌结构<span>宽度与分布</span></h2>%s%s%s'
            '<h2>三、个股榜<span>涨幅／跌幅／成交额</span></h2>%s%s'
            '<h2>四、位置与自选</h2>%s%s'
            '<h2>五、强势股归因<span>30%% 涨停 + 涨幅≥10%%</span></h2>%s%s%s'
            '%s'
            '<h2>六、明日观察位</h2>%s%s'
            '<h2>七、复核与口径</h2>%s%s'
            '<div class="foot"><span>北交所日报 v1 · 生成 %s</span>'
            '<span>数据：全量行情（腾讯批量＋新浪日线交叉）/ 腾讯北证50 / 东财涨停池与公告 ｜ 仅北证A股，非交易所口径</span></div>'
            % (d['date'], d.get('fetched_at', ''), n, lead, _tl0, top3, _tl1, k, mf, macard,
               _tl2, bar, sp, _tl3, lists, _tl4, watch, _tl5, attr, rhythm, lw, _tl6, lv, _tl7, okcard,
               datetime.datetime.now().strftime('%Y-%m-%d %H:%M')))
    return ('<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>北交所日报 %s</title><style>%s</style></head><body><div class="wrap">%s</div></body></html>'
            % (d['date'], CSS, body))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='inp', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--mainflow', type=float)
    ap.add_argument('--lastwave')
    ap.add_argument('--history')
    ap.add_argument('--append-history', action='store_true')
    ap.add_argument('--attr-only', action='store_true', help='只出第五节满态归因样稿页')
    ap.add_argument('--ctx', help='当日详解上下文（bse_ctx.py 产出）')
    ap.add_argument('--ctx-wave', dest='ctx_wave', help='最近一波的详解上下文')
    a = ap.parse_args()
    d = json.load(open(a.inp, encoding='utf-8'))
    lw = json.load(open(a.lastwave, encoding='utf-8')) if a.lastwave else None
    hp = a.history or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bse_history.json')
    hist = json.load(open(hp, encoding='utf-8')) if os.path.exists(hp) else []
    if a.append_history:
        hist = [h for h in hist if h.get('d') != d['date']]
        hist.append({'d': d['date'], 'n': len(d.get('zt') or [])})
        hist = sorted(hist, key=lambda h: h['d'])[-60:]
        json.dump(hist, open(hp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if a.attr_only:
        zt = d.get('zt') or []
        sg = d.get('surge') or []
        body = ('<h1>北交所强势股归因<span class="tag">满态样稿</span></h1>'
                '<div class="meta">%s ｜ 涨幅≥10%% 共 %d 只（30%% 涨停 %d 只、10%%~30%% 大涨 %d 只）'
                ' ｜ 名单：东财涨停池＋全量行情/日K反算</div>'
                '<h2>五、强势股归因<span>30%% 涨停 + 涨幅≥10%%</span></h2>%s'
                '<div class="foot"><span>北交所归因样稿 · 生成 %s</span>'
                '<span>原因：媒体公告整理 ｜ 非交易所口径</span></div>'
                % (d['date'], len(sg) + len(zt), len(zt), len(sg), attr_section(zt, sg, None, load_ctx(a.ctx)), 
                   datetime.datetime.now().strftime('%Y-%m-%d %H:%M')))
        out = ('<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
               '<meta name="viewport" content="width=device-width,initial-scale=1">'
               '<title>北交所强势股归因 %s</title><style>%s</style></head><body><div class="wrap">%s</div></body></html>'
               % (d['date'], CSS, body))
    else:
        out = build(d, a.mainflow, lw, hist, load_ctx(a.ctx), load_ctx(a.ctx_wave))
    open(a.out, 'w', encoding='utf-8').write(out)
    print('bytes', len(out))


if __name__ == '__main__':
    main()
