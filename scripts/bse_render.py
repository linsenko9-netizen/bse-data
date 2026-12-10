#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 bse_*.json 渲染成「附录A · 北交所专场 + 附录A-2 · 涨停归因」HTML 片段
用法: python3 bse_render.py --in bse_2026-12-09.json --out bse_section.html
"""
import argparse, json, html

CSS = """
<style id="bse-css">
#bse-sec{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;color:#e8eef8;margin-top:26px;padding-top:18px;border-top:1px solid #2a3140}
#bse-sec h2{font-size:17px;margin:0 0 4px;font-weight:600;letter-spacing:.5px}
#bse-sec h2 span{font-size:11px;font-weight:400;color:#d8b25a;border:1px solid #574426;border-radius:5px;padding:1px 6px;margin-left:8px;vertical-align:2px}
#bse-sec .sub{font-size:12px;color:#7f8da1;margin-bottom:12px}
#bse-sec .card{background:#101520;border:1px solid #222a36;border-radius:11px;padding:11px 12px;margin:9px 0}
#bse-sec .kpi{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:baseline}
#bse-sec .kpi .big{font-size:21px;font-weight:600}
#bse-sec .kpi em{font-style:normal;color:#8ea0b8;font-size:12px}
#bse-sec .up{color:#f06a4e}#bse-sec .dn{color:#2fd574}#bse-sec .fl{color:#9aa7b8}
#bse-sec .bar{display:flex;height:9px;border-radius:5px;overflow:hidden;margin:10px 0 6px;background:#1a2029}
#bse-sec .bar i{display:block;height:100%}
#bse-sec .b1{background:#b51118}#bse-sec .b2{background:#f06a4e}#bse-sec .b3{background:#3a4455}#bse-sec .b4{background:#2fd574}
#bse-sec .wl{font-size:12px;color:#a9b6c8}
#bse-sec .wl b{color:#f06a4e;font-weight:600}
#bse-sec .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(215px,1fr));gap:9px;margin-top:9px}
#bse-sec .lst{background:#111721;border:1px solid #222a36;border-radius:10px;padding:8px 10px}
#bse-sec .lst h4{margin:0 0 5px;font-size:12px;color:#8ea0b8;font-weight:500}
#bse-sec .li{display:flex;justify-content:space-between;gap:8px;font-size:12px;line-height:1.85;color:#cfd9e8}
#bse-sec .li span:last-child{white-space:nowrap}
#bse-sec .note{font-size:11px;color:#7f8da1;line-height:1.75;margin-top:8px}
#bse-sec .z1{background:#101520;border:1px solid #222a36;border-left:3px solid #574426;border-radius:0 10px 10px 0;padding:9px 11px;margin:8px 0}
#bse-sec .hd{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px}
#bse-sec .th{font-size:11px;color:#d8b25a;border:1px solid #574426;border-radius:5px;padding:0 5px}
#bse-sec .hd b{font-size:14px}
#bse-sec .cd{font-size:11px;color:#7f8da1}
#bse-sec .gr{font-size:11px;color:#d8b25a;border:1px solid #574426;border-radius:5px;padding:0 4px}
#bse-sec .pr{font-size:13px;font-weight:600}
#bse-sec .bd{font-size:11px;color:#8ea0b8}
#bse-sec .why{font-size:12px;color:#cfd9e8;line-height:1.8;margin-top:5px}
#bse-sec .ev{font-size:11px;color:#7f8da1;margin-top:3px}
#bse-sec .warn{font-size:11px;color:#ff8f6b;margin-top:3px}
#bse-sec .empty{background:#111721;border:1px dashed #3a4455;border-radius:10px;padding:9px 11px;font-size:12px;color:#8ea0b8;line-height:1.8}
</style>
"""


def esc(s):
    return html.escape(str(s or ''))


def money(v):
    if v >= 1e8:
        return '%.2f 亿' % (v / 1e8)
    return '%.0f 万' % (v / 1e4)


def pct(v, plus=True):
    if v is None:
        return '—'
    s = ('%.2f%%' % v).replace('-', '−')
    return ('+' + s) if (plus and v > 0) else s


def cls(v):
    return 'up' if (v or 0) > 0 else ('dn' if (v or 0) < 0 else 'fl')


def temp(data):
    ratio = (data['up'] / data['count'] * 100) if data['count'] else 0
        # 温度只看上涨占比与中位数
    if ratio >= 60 and (data['median'] or 0) > 0:
        return '热', '涨幅中位数为正、上涨家数过半'
    if ratio >= 35:
        return '温', '涨跌互现，赚钱效应一般'
    return '冷', '多数个股下跌，赚钱效应偏弱'


def render_a(data):
    if data.get('historical'):
        return ('<h2>附录A · 北交所专场<span>历史回放</span></h2>'
                '<div class="empty">本次是历史日期回放，只回放涨停名单与归因，宽度、榜单、区间统计不回溯。</div>')
    idx = data.get('index') or {}
    hi = data.get('idx20') or {}
        # 指数卡
    kpi = ('<div class="card"><div class="kpi">'
           '<div><em>北证50</em> <b class="big">%s</b> <i class="%s">%s</i></div>'
           '<div><em>昨收</em> %s</div><div><em>高/低</em> %s / %s</div>'
           '<div><em>成交额</em> %s 亿</div><div><em>上涨占比</em> %.1f%%</div>'
           '<div><em>涨停/跌停</em> %d / %d</div></div>'
           % ('%.2f' % idx.get('close', 0), cls(idx.get('pct')), pct(idx.get('pct')),
              '%.2f' % idx.get('prev', 0), '%.2f' % idx.get('high', 0), '%.2f' % idx.get('low', 0),
              data['amount'], (data['up'] / data['count'] * 100) if data['count'] else 0,
              len(data['zt']), len(data['dt'])))
    n = data['count'] or 1
    w1 = data['up'] / n * 100; w2 = data['flat'] / n * 100; w3 = data['down'] / n * 100
    bar = ('<div class="card"><div class="wl">%d 涨 ／ %d 平 ／ %d 跌（共 %d 只，涨跌幅中位数 %s）</div>'
           '<div class="bar"><i class="b2" style="width:%.1f%%"></i><i class="b3" style="width:%.1f%%"></i>'
           '<i class="b4" style="width:%.1f%%"></i></div></div>'
           % (data['up'], data['flat'], data['down'], data['count'], pct(data['median']),
              w1, w2, w3))
    d = data.get('dist') or {}
    dist = ('<div class="card"><div class="wl">涨 ≥5%%：%d 家 ｜ 3~5%%：%d 家 ｜ 0~3%%：%d 家 ｜ '
            '0~−3%%：%d 家 ｜ −3~−5%%：%d 家 ｜ ≤−5%%：%d 家 ｜ 换手中位 %s%%</div></div>'
            % (d.get('ge5', 0), d.get('b3_5', 0), d.get('b0_3', 0), d.get('d0_3', 0), d.get('d3_5', 0),
               d.get('le5', 0), data.get('turn_med', 0) or 0))
    cols = []
    for title, rows in (('涨幅前 5', data['top_up']), ('跌幅前 5', data['top_dn']), ('成交额前 5', data['top_amt'])):
        li = ''
        for r in rows:
            v = money(r['amount']) if title == '成交额前 5' else pct(r['chg'])
            li += '<div class="li"><span>%s <i class="cd" style="font-style:normal">%s</i></span><span class="%s">%s</span></div>' % (
                esc(r['name']), esc(r['code']), cls(r['chg']) if title != '成交额前 5' else 'wl', v)
        cols.append('<div class="lst"><h4>%s</h4>%s</div>' % (title, li))
    lists = '<div class="grid">%s</div>' % ''.join(cols)
    w = data.get('watch')
    wtxt = ''
    if w:
        wtxt = ('<div class="card"><div class="wl">自选关联：<b>%s</b> %s 收盘 %.2f（%s）｜ 开 %.2f 高 %.2f 低 %.2f ｜ 换手 %.2f%%'
                '</div></div>' % (esc(w['name']), esc(w['code']), w['close'], pct(w['chg']),
                                  w['open'], w['high'], w['low'], w['turn'] or 0))
    rng = ''
    if hi:
        rng = ('<div class="card"><div class="wl">近 20 个交易日：最高 %.2f（%s）距高 %s ｜ 最低 %.2f（%s）距低 %s ｜ '
               '20 日区间 %s</div></div>' % (hi['hi'], hi['hi_day'], pct(hi['from_hi']), hi['lo'], hi['lo_day'],
                                            pct(hi['from_lo']), pct(hi['rng'])))
    notes = data.get('notes') or []
    nt = ('<div class="note">口径：%d 只为北证A股全量（新浪行情自算），不含沪深；成交额为全市场合计，与东财板块口径可能有小数差；'
          '涨跌幅中位数为算术中位数；涨停名单取东财涨停池并按行情复核收盘价与涨幅；20 日区间按日线自算。%s</div>'
          % (data['count'], ('　抓取备注：' + '；'.join(notes)) if notes else ''))
    t, why = temp(data)
    return ('<h2>附录A · 北交所专场<span>温度 %s</span></h2><div class="sub">%s ｜ %s，%s</div>%s%s%s%s%s%s%s'
            % (t, data['date'], t, why, kpi, bar, dist, lists, rng, wtxt, nt))


def empty_note(data):
    top = (data.get('top_up') or [{}])[0] if data.get('top_up') else {}
    return ('<div class="empty">今日北证A股无 30% 涨停（最高 {} {}），归因小节未生成。</div>'
            .format(esc(top.get('name', '—')), pct(top.get('chg'))))


def render_a2(data):
    zt = data.get('zt') or []
    groups = {}
    for z in zt:
        groups.setdefault(z.get('hybk') or '未分类', []).append(z['name'])
    top2 = sorted(groups.items(), key=lambda kv: -len(kv[1]))[:3]
    if max(len(v) for v in groups.values()) == 1:
        head = '单点 %d 只：%s' % (len(zt), '、'.join(k for k, _ in top2))
    else:
        head = '主线＋单点：' + '、'.join('%s %d' % (k, len(v)) for k, v in top2)
    cards = ''
    for z in zt[:5]:
        ev = ''
        for e in (z.get('evidence') or []):
            ev += ('%s %s ｜ ' % (esc(e['media']), esc(e['time']))) if ev == '' else ('%s %s ｜ ' % (esc(e['media']), esc(e['time'])))
        ev = ev.rstrip(' ｜')
        why = z.get('reason') or '媒体未点到具体催化，原因未找到可靠归因，仅见下方公告／异动提示'
        warn = ('<div class="warn">风险：%s 级归因须自行复核，涨停不代表基本面改善。</div>' % z['grade']
                if z.get('grade') in ('B', 'C') else '')
        cards += ('<div class="z1"><div class="hd"><span class="th">%s</span><b>%s</b>'
                  '<span class="cd">%s</span><span class="gr">%s</span>'
                  '<span class="pr %s">%.2f　%s</span><span class="bd">%s</span></div>'
                  '<div class="why">%s</div>%s%s</div>'
                  % (esc(z.get('hybk') or '题材'), esc(z['name']), esc(z['code']), esc(z['grade']),
                     cls(z.get('chg')), z['close'], pct(z.get('chg')),
                     ('%d 连板' % z['lbc']) if z['lbc'] > 1 else '首板',
                     esc(why), ('<div class="ev">证据：%s</div>' % ev) if ev else
                     '<div class="ev">证据：无（当日媒体与公告均未点到该股）</div>', warn))
    return ('<h2>附录A-2 · 北交所涨停归因<span>%d 只 30%% 涨停</span></h2>'
            '<div class="sub">%s ｜ %s ｜ 名单与封单取东财涨停池，原因取当日媒体点名与公司公告，属「媒体公告整理」口径</div>'
            '%s<div class="note">置信度：A− 公告＋两条媒体；B+ 两条媒体；B 一条媒体；C 无可靠证据。'
            '同一只票封单小、炸板多时，题材再硬也只给 B。</div>' % (len(zt), data['date'], head, cards))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='inp', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    d = json.load(open(a.inp, encoding='utf-8'))
    body = render_a(d) + (render_a2(d) if d.get('zt') else empty_note(d))
    open(a.out, 'w', encoding='utf-8').write(CSS + '<section id="bse-sec">' + body + '</section>')
    print('bytes', len(open(a.out, encoding='utf-8').read()))


if __name__ == '__main__':
    main()
