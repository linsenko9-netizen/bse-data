#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""北交所归因上下文：主营、位置、板块分布、自动详解文案
用法: python3 bse_ctx.py --date 2026-12-02 --bse /tmp/bse_1202x.json --out 复盘模板/cache/ctx_2026-12-02.json
只取公开接口；取不到的字段留空，文案只用已有证据拼，不编数字。
"""
import argparse, json, re, time, urllib.request, datetime, os
from concurrent.futures import ThreadPoolExecutor

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120', 'Referer': 'https://finance.sina.com.cn/'}
CONC_KEYS = ['算力', '超算', '数据中心', '金融科技', '星闪', '机器人', '人形机器人', '工程机械',
             '工业母机', '存储', '光模块', 'PCB', '固态电池', '创新药', '低空经济', '卫星', '并购重组']
BK_ALIAS = {'汽车零部': '汽车零部件', '自动化设': '自动化设备', '电机': '电机Ⅱ',
            '房地产开': '房地产开发', '环境治理': '环境治理'}
BK_HINT = [('滑轨', '通用设备'), ('轧辊', '专用设备'), ('精密', '通用设备'), ('机床', '通用设备'),
           ('金融', '软件开发'), ('软件', '软件开发'), ('数据中心', 'IT服务'), ('算力', 'IT服务'),
           ('测绘', 'IT服务'), ('遥感', 'IT服务'), ('泵', '通用设备'), ('电', '电网设备'),
           ('缝线', '医疗器械'), ('医疗器械', '医疗器械'), ('手术', '医疗器械'), ('制药设备', '医疗器械'),
           ('多肽', '医疗器械')]


def get(u, ref='https://finance.sina.com.cn/', enc='utf-8'):
    return urllib.request.urlopen(urllib.request.Request(u, headers={**UA, 'Referer': ref}), timeout=15).read().decode(enc, 'ignore')


def norm_bk(bk):
    """东财池用缩写（汽车零部/自动化设），新浪用全名 → 统一键"""
    t = re.sub('[ⅡⅢⅠ]', '', bk or '').strip()
    return BK_ALIAS.get(t, t)


def sina_ind(code):
    """新浪「所属行业」页 → 行业名（申万口径，去掉 Ⅱ/Ⅲ 后缀）"""
    try:
        for _ in range(3):
            h = get('https://vip.stock.finance.sina.com.cn/corp/go.php/vCI_CorpOtherInfo/stockid/%s/menu_num/2.phtml'
                    % code, 'https://vip.stock.finance.sina.com.cn/', 'gbk')
            m = re.search(r'同行业个股.*?<td class="ct" align="center">([^<]*)</td>\s*<td', h, re.S)
            if m and m.group(1).strip():
                return re.sub('[ⅡⅢⅠ]', '', m.group(1)).strip()
        return ''
    except Exception:
        return ''


def fnum(x, d=None):
    try:
        return float(x)
    except Exception:
        return d


def sina_main(code):
    """新浪公司页：主营业务 + 上市日期（重试 3 次，偶发断连）"""
    h = ''
    for _ in range(3):
        try:
            h = get('https://vip.stock.finance.sina.com.cn/corp/go.php/vCI_CorpInfo/stockid/%s.phtml' % code,
                    'https://vip.stock.finance.sina.com.cn/', 'gbk')
            if '主营业务' in h:
                break
        except Exception:
            continue
    if not h:
        return {}
    out = {}
    m = re.search(r'主营业务：(.{0,200})</td>', h, re.S)
    if m:
        t = re.sub(r'<[^>]+>', '', m.group(1))
        t = re.sub(r'\s+', '', t).strip('：| ')
        if t:
            out['main'] = t
    m2 = re.search(r'上市日期：\s*(?:</?[^>]*>|\s)*(\d{4}-\d{2}-\d{2})', h)
    if m2:
        out['ipo'] = m2.group(1)
    return out


def kline(code, n=45):
    u = ('https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData'
         '?symbol=bj%s&scale=240&ma=no&datalen=%d' % (code, n))
    # 新浪日K偶发 503/断连：取到非空才算成功，最多重试 3 次（否则卡片位置层会空，断言会报）
    js = None
    for _ in range(3):
        try:
            js = json.loads(get(u, 'https://finance.sina.com.cn/'))
            if js:
                break
        except Exception:
            js = None
        time.sleep(1.2)
    if not js:
        return []
    return [dict(day=x['day'], close=fnum(x['close']), high=fnum(x.get('high')), low=fnum(x.get('low'))) for x in js]


def pos_of(code, date):
    k = kline(code)
    idx = next((i for i, r in enumerate(k) if r['day'] == date), None)
    if idx is None or idx < 1:
        return {}
    win = k[max(0, idx - 19):idx + 1]
    c = k[idx]['close']
    hi = max(r['high'] for r in win)
    lo = min(r['low'] for r in win)
    d5 = (c / k[idx - 5]['close'] - 1) * 100 if idx >= 5 else None
    d20 = (c / k[idx - min(19, idx)]['close'] - 1) * 100 if idx >= 1 else None
    return dict(close=c, day_hi=k[idx]['high'], day_lo=k[idx]['low'], hi=hi, lo=lo,
                d5=round(d5, 2) if d5 is not None else None, d20=round(d20, 2) if d20 is not None else None,
                from_hi=round((c / hi - 1) * 100, 2), from_lo=round((c / lo - 1) * 100, 2))


def all_pool(date):
    """全市场涨停池：四排序取并集，按行业统计家数与本股排位"""
    d8 = date.replace('-', '')
    rows = {}
    for suf in ('fbt%3Aasc', 'zdp%3Adesc', 'amount%3Adesc', 'fund%3Adesc'):
        u = ('https://push2ex.eastmoney.com/getTopicZTPool?ut=7eea3edcaed734bea9cbfc24409ed989&dpt=wz.ztzt'
             '&Pageindex=0&pagesize=400&sort=%s&date=%s&_=1' % (suf, d8))
        try:
            js = json.loads(get(u, 'https://quote.eastmoney.com/'))
        except Exception:
            continue
        for r in ((js.get('data') or {}).get('pool') or []):
            rows[str(r.get('c'))] = r
    return rows


def idx_chg(date):
    try:
        k = json.loads(get('https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData'
                           '?symbol=bj899050&scale=240&ma=no&datalen=12', 'https://finance.sina.com.cn/'))
        i = next((j for j, r in enumerate(k) if r['day'] == date), None)
        if i and i >= 1:
            c, p = float(k[i]['close']), float(k[i - 1]['close'])
            return dict(close=c, chg=round((c / p - 1) * 100, 2))
    except Exception:
        pass
    return {}


def build(date, bse):
    zt, sg = bse.get('zt') or [], bse.get('surge') or []
    codes = [z['code'] for z in zt + sg]
    main = {}
    pos = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        for code, m in zip(codes, ex.map(sina_main, codes)):
            main[code] = m
        for code, p in zip(codes, ex.map(lambda c: pos_of(c, date), codes)):
            pos[code] = p
    for z in zt + sg:  # 大涨股行情里无行业字段：先取新浪申万行业，再退回主营关键词
        if not z.get('hybk'):
            bk = sina_ind(z['code'])
            if not bk:
                txt = (main.get(z['code']) or {}).get('main') or ''
                bk = next((b for kw, b in BK_HINT if kw in txt), '')
            if bk:
                z['hybk'] = bk
                z['ind_derived'] = True
    pool = all_pool(date)
    groups = {}
    for r in pool.values():
        bk = norm_bk(r.get('hybk'))
        groups.setdefault(bk, []).append(r)
    per = {}
    for z in zt + sg:
        code = z['code']
        bk = z.get('hybk') or ''
        if not bk:  # 大涨股无行业字段，按主营关键词归类，并在文案里标注
            txt = (main.get(code) or {}).get('main') or ''
            for kw, b in BK_HINT:
                if kw in txt:
                    bk = b
                    break
        g = groups.get(norm_bk(bk), [])
        item = dict(bk=bk or '未分类', n=len(g), by_main=not bool(z.get('hybk')),
                    names=[[x.get('n'), int(x.get('lbc') or 1), x.get('fbt')] for x in
                           sorted(g, key=lambda r: (-(int(r.get('lbc') or 1)), r.get('fbt') or '99'))][:5],
                    max_lbc=max([int(x.get('lbc') or 1) for x in g], default=0))
        if z.get('fund'):
            gf = sorted(g, key=lambda r: -(fnum(r.get('fund'), 0) or 0))
            gb = sorted(g, key=lambda r: r.get('fbt') or '99')
            ranks = {str(r.get('c')): i for i, r in enumerate(gf, 1)}
            rb = {str(r.get('c')): i for i, r in enumerate(gb, 1)}
            item['fund_rank'] = ranks.get(code)
            item['fbt_rank'] = rb.get(code)
        per[code] = item
    sec = dict(date=date, total_zt=len(pool), index=idx_chg(date), per=per)
    rich = {code: auto_rich(z, sec['per'].get(code) or {}, pos.get(code) or {}, main.get(code) or {})
            for code, z in [(z['code'], z) for z in zt + sg]}
    return dict(date=date, main=main, pos=pos, sector=sec, rich=rich,
                built_at=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))


def auto_rich(z, s, p, m):
    """只用已有字段拼文案：证据标题、封单换手成交振幅、板块家数、位置"""
    code, kind = z['code'], ('涨停' if z.get('fund') or z.get('lbc') else '大涨')
    ev = z.get('evidence') or []
    bullets = []
    for e in ev[:3]:
        if e.get('kind') == 'sector':
            bullets.append('板块面：%s %s ｜ %s' % (e.get('media', '').replace('板块·', ''), e.get('time', ''), e.get('title', '')))
        else:
            bullets.append('%s %s ｜ %s' % (e.get('media', ''), e.get('time', ''), e.get('title', '')))
    if z.get('reason') and z.get('reason') not in ' '.join(bullets):
        bullets.insert(0, '原因：' + z['reason'])
    q = []
    if z.get('fbt'):
        q.append('首封 %s' % z['fbt'])
    if z.get('fund'):
        q.append('封单 %.2f 万' % (z['fund'] / 1e4))
    if z.get('zbc'):
        q.append('炸板 %d 次' % z['zbc'])
    if z.get('turn'):
        q.append('换手 %.2f%%' % z['turn'])
    if z.get('amp'):
        q.append('振幅 %.2f%%' % z['amp'])
    if z.get('lbc') and z['lbc'] > 1:
        q.append('%d 连板' % z['lbc'])
    if q:
        bullets.append('盘口：' + '、'.join(q) + ('；一封到底' if (z.get('zbc') == 0 and z.get('fbt')) else ''))
    if s:
        bullets.append('板块：%s 当日全市场涨停 %d 只%s' % (s['bk'], s['n'],
                                  ('，最高 %d 连板' % s['max_lbc']) if s.get('max_lbc', 0) > 1 else '，无连板高度'))
    if not ev:
        bullets.insert(0, '当日无公司公告，也无媒体点名该股，个股层没有可引用的催化')
    concepts = [k for k in CONC_KEYS if any(k in (e.get('title') or '') for e in ev)]
    flow = '；'.join(x for x in [
        ('成交 %s' % (('%.2f 亿' % (z['amount'] / 1e8)) if (z.get('amount') or 0) >= 1e8 else
                      ('%.0f 万' % ((z.get('amount') or 0) / 1e4)) if z.get('amount') else '')),
        ('换手 %.2f%%' % z['turn']) if z.get('turn') else '',
        ('封单 %.2f 万' % (z['fund'] / 1e4)) if z.get('fund') else '',
        ('振幅 %.2f%%' % z['amp']) if z.get('amp') else '',
        ('首封 %s' % z['fbt']) if z.get('fbt') else ''] if x) or '未取到'
    key = ''
    if z.get('grade') in ('A', 'A−') and z.get('reason'):
        key = '有公告级催化：%s' % z['reason']
        if s.get('fund_rank'):
            key += '；封单在%s板块排第 %d 位（共 %d 只）' % (s['bk'], s['fund_rank'], s['n'])
    elif z.get('grade') in ('B', 'B+'):
        key = '媒体点名但属%s级催化，个股无独立公告' % ('板块' if any(e.get('kind') == 'sector' for e in ev) else '主题')
        if s.get('fund_rank'):
            key += '；封单在%s板块排第 %d 位（共 %d 只）' % (s['bk'], s['fund_rank'], s['n'])
    elif z.get('reason'):
        key = '仅一条来源：%s' % z['reason']
    else:
        key = '无个股催化，归因只到板块层面（%s 当日涨停 %d 只）' % (s.get('bk', '未分类'), s.get('n', 0)) if s else '无个股催化，未找到可靠归因'
    risk = {'A': '催化为公告级，需跟踪后续落地与确认节奏',
            'A−': '关键瑕疵：封单／订单尚未确认，次日不站稳观察位即降级',
            'B+': '板块逻辑，板块退潮时回撤大于板块',
            'B': '单一来源，证据单薄，按板块情绪对待',
            'C': '无个股催化，纯板块带动或低位弹性，不宜按基本面看待'}.get(z.get('grade') or 'C', '证据不足')
    def hl(t, pat):
        m = re.search(pat, t)
        return t[:m.start()] + '「' + m.group(0) + '」' + t[m.end():] if (m and '「' not in t) else t
    key = hl(hl(key, r'第 ?\d+ 位'), r'[+−-]?\d+\.?\d*%|\d+\.\d{2} 万')
    bullets = [hl(b, r'\d+\.\d{2} 万|\d+\.\d{2}%') if b.startswith('盘口') else b for b in bullets]
    return dict(bullets=bullets[:5], flow=flow, key=key, risk=risk, concept=concepts[:2])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', required=True)
    ap.add_argument('--bse', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    bse = json.load(open(a.bse, encoding='utf-8'))
    if not (bse.get('zt') or bse.get('surge')):
        json.dump(dict(date=a.date, main={}, pos={}, sector={}, rich={}, empty=True), open(a.out, 'w', encoding='utf-8'),
                  ensure_ascii=False)
        print('empty ctx', a.out)
        return
    ctx = build(a.date, bse)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(ctx, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False)
    print('ctx', a.out, 'stocks', len(ctx['rich']), 'total_zt', ctx['sector'].get('total_zt'))


if __name__ == '__main__':
    main()
