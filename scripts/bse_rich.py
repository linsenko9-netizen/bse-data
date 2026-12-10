#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""北交所单日归因详解样稿：每只卡写满（题材/主营/催化拆解/盘口资金/位置/证据/明日观察）
用法: python3 bse_rich.py --bse /tmp/bse_1202x.json --rich 复盘模板/bse_rich_2026-12-02.json \
        --main 复盘模板/bse_main_2026-12-02.json --pos 复盘模板/bse_pos_2026-12-02.json --out 样稿.html
"""
import argparse, json, html, datetime, re

MARK = re.compile(r'「([^」]{1,64})」')


def esc(s):
    return html.escape(str(s if s is not None else ''))


def mk(s):
    """转义后把「…」换成高亮块"""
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


CSS = """
*{box-sizing:border-box}
body{margin:0;background:#0b0e14;color:#e8eef8;font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;
     padding:18px 13px 34px;line-height:1.65}
.wrap{max-width:760px;margin:0 auto}
h1{font-size:20px;margin:0 0 4px}
.meta{font-size:12px;color:#7f8da1;margin-bottom:14px}
.sum{background:#101520;border:1px solid #222a36;border-radius:11px;padding:11px 13px;font-size:12.5px;color:#cfd9e8}
.sum b{color:#d8b25a}
.rc{background:#101520;border:1px solid #222a36;border-left:3px solid #574426;border-radius:0 12px 12px 0;
    padding:11px 12px;margin:13px 0}
.rh{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px}
.rh .th{font-size:11px;color:#d8b25a;border:1px solid #574426;border-radius:5px;padding:0 5px}
.rh .th2{font-size:11px;color:#6fd3a8;border:1px dashed #2f5a4a;border-radius:5px;padding:0 5px}
.rh b{font-size:15px}
.rh .cd{font-size:11px;color:#7f8da1}
.rh .gr{font-size:11px;color:#d8b25a;border:1px solid #574426;border-radius:5px;padding:0 4px}
.rh .pr{font-size:14px;font-weight:600}
.rh .bd{font-size:11px;color:#8ea0b8}
.sub{font-size:11.5px;color:#8ea0b8;margin-top:5px}
.sec{margin-top:8px}
.sec h5{margin:0 0 3px;font-size:11px;color:#d8b25a;font-weight:500;letter-spacing:.3px}
.sec ul{margin:0;padding-left:16px}
.sec li{font-size:12px;color:#cfd9e8;margin:2px 0}
.sec .txt{font-size:12px;color:#cfd9e8}
.kv{display:flex;flex-wrap:wrap;gap:4px 10px;font-size:11.5px;color:#a9b6c8}
.kv span b{color:#e8eef8;font-weight:500}
.ev{font-size:11px;color:#7f8da1;margin-top:2px}
.warn{font-size:11px;color:#ff8f6b;margin-top:8px}
.obs{font-size:12px;color:#cfd9e8}
.obs b{color:#d8b25a}
.up{color:#f06a4e}.dn{color:#2fd574}.fl{color:#9aa7b8}
mark{background:linear-gradient(180deg,transparent 58%,#5a4416 58%);color:#ffe6a8;padding:0 1px;border-radius:2px}
.kp{background:#1a1710;border-left:3px solid #b51118;border-radius:0 8px 8px 0;padding:7px 9px;margin-top:7px;
    font-size:12.5px;color:#ffe6a8;line-height:1.75}
.kp em{font-style:normal;color:#ffb3a3;background:#2a1216;border-radius:4px;padding:0 4px;margin-right:4px;font-size:10.5px}
.top3{background:#111721;border:1px solid #222a36;border-left:3px solid #b51118;border-radius:0 11px 11px 0;
      padding:9px 11px;margin:12px 0}
.top3 h4{margin:0 0 5px;font-size:12px;color:#ffb3a3;letter-spacing:.5px}
.top3 ol{margin:0;padding-left:18px}
.top3 li{font-size:12px;color:#cfd9e8;margin:3px 0;line-height:1.75}
.ga{color:#d8b25a;border-color:#574426!important}
.gb{color:#8ab4f8;border-color:#2f4a6a!important}
.gc{color:#ff8f6b;border-color:#6a3325!important}
.lg{background:#101520;border:1px solid #222a36;border-radius:11px;padding:9px 11px;margin:10px 0 4px}
.lg h4{margin:0 0 4px;font-size:11.5px;color:#8ea0b8;font-weight:500}
.lg div{font-size:11.5px;color:#a9b6c8;line-height:1.85}
.lg i{font-style:normal;border-radius:4px;padding:0 4px;margin-right:3px;font-size:10.5px}
.lg .ia{color:#d8b25a;border:1px solid #574426}
.lg .ib{color:#8ab4f8;border:1px solid #2f4a6a}
.lg .ic{color:#ff8f6b;border:1px solid #6a3325}
.foot{display:flex;flex-wrap:wrap;justify-content:space-between;gap:6px;font-size:11px;color:#7f8da1;
      border-top:1px solid #2a3140;margin-top:26px;padding-top:10px}
"""


def sector_block(z, kind, sec):
    s = (sec or {}).get('per', {}).get(z['code'])
    if not s:
        return ''
    n, hi = s['n'], s.get('max_lbc') or 1
    names = [('%s%s' % (x[0], ' %d 板' % x[1] if x[1] > 1 else '')) for x in (s.get('names') or [])][:5]
    if n >= 5 and hi >= 3:
        judge = '强共振（板块涨停潮、有高度）'
    elif n >= 3:
        judge = '中等共振（板块有涨停、无高度）'
    elif n >= 1:
        judge = '弱共振（板块零星涨停）'
    else:
        judge = '无共振（板块内无涨停）'
    head = ('所属行业 <b>%s</b>；当日全市场涨停 %d 只，该行业 <b>%d 只</b>%s。'
            % (esc(s['bk']), (sec or {}).get('total_zt') or 0, n,
               ('，最高 %d 连板' % hi) if n and hi > 1 else '，无连板高度'))
    listtxt = ('同板块涨停：%s。' % '、'.join(names)) if names else '同板块当日无涨停。'
    if kind == 'zt' and s.get('fund_rank'):
        tail = ('本股封单 %.2f 万在板块内排第 <b>%d 位</b>（共 %d 只）、首封 %s 排第 %d 位，%s。'
                % (z['fund'] / 1e4, s['fund_rank'], n, esc(z.get('fbt') or '—'), s.get('fbt_rank') or 0,
                   '属板块核心' if s['fund_rank'] <= max(2, n // 3) else '属板块尾部，靠 30% 弹性跟涨'))
    else:
        tail = ('本股涨幅 %s 未封板，属板块内跟涨、未接力。' % pct(z.get('chg')))
    ic = ((sec or {}).get('index') or {}).get('chg')
    kv = '<div class="kv"><span>北证50 <b>%s</b></span><span>共振判定 <b>%s</b></span></div>' % (pct(ic), esc(judge.split('（')[0]))
    return ('<div class="sec"><h5>板块联动</h5><div class="txt">%s%s%s</div>%s</div>' % (head, listtxt, tail, kv))


def card(z, kind, rich, main, pos, sec=None):
    r = rich.get(z['code']) or {}
    m = main.get(z['code']) or {}
    p = pos.get(z['code']) or {}
    bd = ('%d 连板' % z['lbc']) if (kind == 'zt' and z['lbc'] > 1) else ('首板' if kind == 'zt' else '大涨')
    bk = z.get('hybk') or ((sec or {}).get('per', {}).get(z['code']) or {}).get('bk') or '未分类'
    tags = '<span class="th">%s</span>' % esc(bk)
    ctags = ''.join('<span class="th2">%s</span>' % esc(c)
                    for c in ((rich.get(z['code']) or {}).get('concept') or []))
    close = p.get('close') or z['close']
    li = ''.join('<li>%s</li>' % mk(b) for b in (r.get('bullets') or []))
    key = ('<div class="kp"><em>重点</em>%s</div>' % mk(r.get('key')) if r.get('key') else '')
    sub = ''
    if m.get('main'):
        sub = '主营：%s%s' % (esc(m['main']), ('（%s 上市）' % esc(m['ipo']) if m.get('ipo') else ''))
    kv = []
    if p:
        kv.append('5 日 <b>%s</b>' % pct(p.get('d5')))
        kv.append('20 日 <b>%s</b>' % pct(p.get('d20')))
        kv.append('距 20 日高 <b>%s</b>' % pct(p.get('from_hi')))
        kv.append('距 20 日低 <b>%s</b>' % pct(p.get('from_lo')))
        kv.append('20 日区间 <b>%.2f–%.2f</b>' % (p.get('lo', 0), p.get('hi', 0)))
    kvs = ('<div class="kv">%s</div>' % ''.join('<span>%s</span>' % x for x in kv)) if kv else ''
    evs = ''.join('<div class="ev">%s %s ｜ %s</div>' % (esc(e.get('media')), esc(e.get('time')), esc(e.get('title')))
                  for e in (z.get('evidence') or []))
    obs = ''
    if p:
        obs = ('<div class="obs">收盘 <b>%.2f</b> ｜ 今日高 <b>%.2f</b> ｜ 今日低 <b>%.2f</b>。'
               '次日站上 %.2f 才算延续，跌破 %.2f 归因失效、只看反抽。</div>'
               % (close, p.get('day_hi', 0), p.get('day_lo', 0), close, p.get('day_lo', 0)))
    warn = ('<div class="warn">风险：%s 级归因需自行复核，%s不代表基本面改善。%s</div>'
            % (esc(z.get('grade')), '涨停' if kind == 'zt' else '单日大涨', mk(r.get('risk') or ''))) \
        if z.get('grade') in ('B', 'B+', 'C') else ('<div class="warn">风险：%s</div>' % mk(r.get('risk') or '') if r.get('risk') else '')
    gc = GCLS.get(z.get('grade') or '', '')
    return ('<article class="rc"><div class="rh">%s<b>%s</b><span class="cd">%s</span>'
            '<span class="gr %s">%s</span><span class="pr %s">%.2f　%s</span><span class="bd">%s</span></div>'
            '%s%s<div class="sec"><h5>催化拆解</h5><ul>%s</ul></div>'
            '%s'
            '<div class="sec"><h5>盘口与资金</h5><div class="txt">%s</div></div>'
            '<div class="sec"><h5>位置</h5>%s</div>'
            '<div class="sec"><h5>证据</h5>%s</div>'
            '<div class="sec"><h5>明日观察</h5>%s</div>%s</article>'
            % (tags, esc(z['name']), esc(z['code']), gc, esc(z.get('grade')), cls(z.get('chg')), z['close'],
               pct(z.get('chg')), ctags + bd, ('<div class="sub">%s</div>' % sub) if sub else '', key,
               li or '<li>未取到催化细节</li>',
               sector_block(z, kind, sec), mk(r.get('flow') or '未取到'), kvs, evs or '<div class="ev">当日无新增公告、无媒体点名（东财公告／新闻检索 %s 收盘后）</div>' % esc((sec or {}).get('date') or ''),
               obs, warn))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bse', required=True)
    ap.add_argument('--rich')
    ap.add_argument('--main')
    ap.add_argument('--pos')
    ap.add_argument('--ctx', help='bse_ctx.py 产出的上下文（含 main/pos/sector/rich）')
    ap.add_argument('--sector', default=None)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    d = json.load(open(a.bse, encoding='utf-8'))
    if a.ctx:
        c = json.load(open(a.ctx, encoding='utf-8'))
        rich, mainj, pos, sec = c.get('rich') or {}, c.get('main') or {}, c.get('pos') or {}, c.get('sector') or None
    else:
        rich = json.load(open(a.rich, encoding='utf-8')) if a.rich else {}
        mainj = json.load(open(a.main, encoding='utf-8')) if a.main else {}
        pos = json.load(open(a.pos, encoding='utf-8')) if a.pos else {}
        sec = json.load(open(a.sector, encoding='utf-8')) if a.sector else None
    zt, sg = d.get('zt') or [], d.get('surge') or []
    html_zt = ''.join(card(z, 'zt', rich, mainj, pos, sec) for z in zt)
    html_sg = ''.join(card(z, 'sg', rich, mainj, pos, sec) for z in sg)
    grp = {}
    for z in zt + sg:
        bk = z.get('hybk') or ((sec or {}).get('per', {}).get(z['code']) or {}).get('bk') or '未分类'
        grp.setdefault(bk, []).append(z['name'])
    lines = ['%s %d（%s）' % (k, len(v), '、'.join(v)) for k, v in sorted(grp.items(), key=lambda x: -len(x[1]))]
    # 今日重点：全部由已取到的数据推出，不写主观判断
    hl = []
    if sec:
        per = sec.get('per') or {}
        best = max(per.values(), key=lambda s: (s['n'], s.get('max_lbc') or 1)) if per else None
        if best:
            hl.append('主线：<b>%s</b> 当日全市场涨停 <b>%d 只</b>（全市场共 %d 只）、最高 <b>%d 连板</b>，北证相关 %d 只，共振最强。'
                      % (esc(best['bk']), best['n'], sec.get('total_zt') or 0, best.get('max_lbc') or 1,
                         len([z for z in zt + sg if ((sec['per'].get(z['code']) or {}).get('bk') == best['bk'])])))
        tail = [z for z in zt if (per.get(z['code']) or {}).get('fund_rank')]
        if tail:
            w = max(tail, key=lambda z: per[z['code']]['fund_rank'])
            s = per[w['code']]
            hl.append('%s 虽 <b>+%.2f%%</b> 封板，封单在 %s 的 %d 只里排 <b>第 %d</b>，是板块尾部跟风，不是板块核心。'
                      % (esc(w['name']), w['chg'], esc(s['bk']), s['n'], s['fund_rank']))
    weak = [z['name'] for z in sg if z.get('grade') == 'C']
    if weak:
        hl.append('%s 未取到任何个股催化（C 级），上涨只能归为板块带动与低位弹性。' % esc('、'.join(weak)))
    hard = [z for z in (zt + sg) if (rich.get(z['code']) or {}).get('key') and '唯一有硬催化' in (rich.get(z['code']) or {}).get('key', '')]
    if hard:
        hl.append('%s 是当日唯一有硬催化（公告级）的强势股，其余四只均靠板块与情绪。' % esc('、'.join(z['name'] for z in hard)))
    top3 = ('<div class="top3"><h4>今日重点</h4><ol>%s</ol></div>'
            % ''.join('<li>%s</li>' % h for h in hl)) if hl else ''
    legend = ('<div class="lg"><h4>评级说明：A／A−／B+／B／C 指归因证据强度，不是股价或基本面评级</h4>'
              '<div><i class="ia">A</i>公司公告＋两家以上媒体点名，催化直接指向该股</div>'
              '<div><i class="ia">A−</i>证据齐全但有关键瑕疵：封单排板块尾部、订单未确认、或只是板块非核心</div>'
              '<div><i class="ib">B+</i>两家媒体点名，但催化是板块级／行业级，个股无独立逻辑</div>'
              '<div><i class="ib">B</i>一家媒体点名，或仅有公司公告</div>'
              '<div><i class="ic">C</i>无任何个股催化，只能归为板块带动与低位弹性，必须带风险提示</div></div>')
    body = ('<h1>北交所强势股归因<span style="font-size:11px;color:#d8b25a">详解样稿</span></h1>'
            '<div class="meta">%s ｜ 涨幅≥10%% 共 %d 只（30%% 涨停 %d 只、10%%~30%% 大涨 %d 只）</div>'
            '%s'
            '<div class="sum">结构：%s；另 10%%~30%% 大涨 %d 只。全部数字来自东财涨停池、全量行情／日K、新浪公司资料与妙想新闻，'
            '取不到的字段留空，不编。</div>'
            '%s%s%s<div class="foot"><span>归因详解样稿 · 生成 %s</span><span>原因：媒体公告整理 ｜ 非交易所口径</span></div>'
            % (d['date'], len(zt) + len(sg), len(zt), len(sg), top3,
               ('、'.join(lines) or '无涨停'), len(sg),
               ('<h2 style="font-size:14px;margin:20px 0 6px">一、30%% 涨停（%d 只）</h2>%s' % (len(zt), html_zt)) if zt else '',
               ('<h2 style="font-size:14px;margin:22px 0 6px">二、10%%~30%% 大涨（%d 只）</h2>%s' % (len(sg), html_sg)) if sg else '',
               legend, datetime.datetime.now().strftime('%Y-%m-%d %H:%M')))
    out = ('<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
           '<meta name="viewport" content="width=device-width,initial-scale=1">'
           '<title>北交所强势股归因详解 %s</title><style>%s</style></head><body><div class="wrap">%s</div></body></html>'
           % (d['date'], CSS, body))
    open(a.out, 'w', encoding='utf-8').write(out)
    print('bytes', len(out))


if __name__ == '__main__':
    main()
