#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
北证三层资金 + 板块共振 + 位置量能 客观取数
用法: python3 复盘模板/bse_flow3.py [--codes 920978,920491]
输出: 控制台 + 复盘模板/cache/flow3_<date>_<hhmm>.json

三层口径（写死，不许改）：
  L1 个股主动买卖差 = (外盘-内盘)*现价 ；数据源 腾讯 qt / 新浪 hs_bjs
  L2 大单层 = 东财/腾讯逐笔；接口 503 时置 None 并在输出标 UNAVAILABLE，绝不拿别的数凑
  L3 板块 = 北证内部二级行业聚合 + 沪深同板块（同花顺行业资金流）
共振 = L3北证>0 且 L3沪深>0 且 L1>0
自检：样本覆盖>=95% / 板块净额之和==全市场净额（容差1万）/ 无 None 泄漏成 nan
"""
import sys, json, re, time, urllib.request, datetime, os
from collections import defaultdict

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(WS, 'bse-app', 'dist', 'data.js')
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache')
UA = {'User-Agent': 'Mozilla/5.0', 'Referer': 'https://finance.sina.com.cn/'}
QH = {'User-Agent': 'Mozilla/5.0', 'Referer': 'https://gu.qq.com/'}

# 北证二级行业 -> 同花顺行业（只映射能对上的，对不上标 NO_MAP，不做假共振）
IND_MAP = {
    '电机': ['电机'],
    '汽车': ['汽车零部件', '汽车整车'],
    '电子器件': ['元件', '消费电子', '半导体'],
    '光电子器件': ['光学光电子', '元件'],
    '通用设备': ['通用设备', '专用设备'],
    '计算机软件': ['软件开发', 'IT服务'],
    '金属非金属新材料': ['非金属材料', '小金属', '金属新材料'],
    '输变电设备': ['电网设备', '电力'],
    '生物医药': ['生物制品', '化学制药'],
    '化学制品': ['化学制品'],
    '食品': ['食品加工制造'],
    '燃气': ['燃气'],
    '饮料': ['饮料制造'],
    '金属制品': ['金属制品'],
    '专用设备': ['专用设备'],
    '电源设备': ['电源设备'],
}


def sina_page(pg):
    u = ('http://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/'
         f'Market_Center.getHQNodeData?page={pg}&num=100&sort=symbol&asc=1&node=hs_bjs&symbol=&_s_r_a=page')
    for _ in range(3):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=12).read().decode('utf-8', 'ignore')
            return json.loads(re.sub(r'([{,])(\w+):', r'\1"\2":', r))
        except Exception:
            time.sleep(1.0)
    return []


def quotes(codes):
    """腾讯批量：现价/开盘/最高/最低/外盘/内盘/成交额万/换手/量比"""
    out = {}
    for i in range(0, len(codes), 20):
        batch = ['bj' + c for c in codes[i:i + 20]]
        raw = ''
        for _ in range(3):
            try:
                raw = urllib.request.urlopen(urllib.request.Request(
                    'https://qt.gtimg.cn/q=' + ','.join(batch), headers=QH), timeout=10).read().decode('gbk', 'ignore')
                if raw.strip():
                    break
            except Exception:
                time.sleep(1.0)
        for line in raw.split(';'):
            if '"' not in line:
                continue
            f = line.split('"')[1].split('~')
            if len(f) < 50:
                continue
            try:
                out[f[2].replace('bj', '')] = {
                    'p': float(f[3]), 'prev': float(f[4]), 'open': float(f[5]),
                    'high': float(f[33]), 'low': float(f[34]),
                    'outer': float(f[7]), 'inner': float(f[8]),
                    'amt': float(f[37]) / 10000.0,        # 亿
                    'turn': float(f[38]), 'vr': float(f[49]), 't': f[30],
                }
            except Exception:
                pass
        time.sleep(0.1)
    return out


def ths_industry():
    """同花顺行业资金流（流入/流出/净额，亿元）"""
    u = ('https://data.10jqka.com.cn/funds/hyzjl/field/tradezdf/order/desc/page/1/ajax/1/free/1/')
    try:
        import akshare as ak
        df = ak.stock_fund_flow_industry_ths(symbol='即时')
        return {r['行业']: {'chg': float(r['行业-涨跌幅']), 'net': float(r['净额']),
                           'in': float(r['流入资金']), 'out': float(r['流出资金'])}
                for _, r in df.iterrows()}
    except Exception as e:
        print(f'  [warn] 同花顺行业资金流取数失败: {type(e).__name__}')
        return {}


def em_flow(code, tries=3):
    """东财分时主力资金流（唯一存活的大单层口径，2026-12-16 实测通）
    返回 {'main','small','mid','big','xbig'} 单位万元，取当日最新一分钟"""
    u = (f'https://push2.eastmoney.com/api/qt/stock/fflow/kline/get?lmt=0&klt=1&secid=0.{code}'
         '&fields1=f1,f2,f3,f7&fields2=f51,f52,f53,f54,f55,f56')
    hd = {'User-Agent': 'Mozilla/5.0', 'Referer': 'https://quote.eastmoney.com/'}
    for i in range(tries):
        try:
            d = json.loads(urllib.request.urlopen(
                urllib.request.Request(u, headers=hd), timeout=12).read().decode())['data']
            x = d['klines'][-1].split(',')
            return {'t': x[0][-5:], 'main': float(x[1]) / 1e4, 'small': float(x[2]) / 1e4,
                    'mid': float(x[3]) / 1e4, 'big': float(x[4]) / 1e4, 'xbig': float(x[5]) / 1e4}
        except Exception:
            time.sleep(1)
    return None


def main():
    today = datetime.date.today().strftime('%Y-%m-%d')
    hhmm = datetime.datetime.now().strftime('%H%M')
    watch = [c.strip() for c in (sys.argv[sys.argv.index('--codes') + 1].split(',')
                                if '--codes' in sys.argv else '')] or \
            ['920978', '920491', '920438', '920593', '920493']

    rows = {}
    for pg in (1, 2, 3, 4):
        for x in sina_page(pg):
            rows[x['code']] = x
    cov_sina = len(rows)

    q = quotes(list(rows))
    cov_q = len(q)
    print(f'== 北证三层资金 {today} {hhmm[:2]}:{hhmm[2:]} ==')
    print(f'样本：新浪 {cov_sina} 只 / 腾讯 {cov_q} 只')

    # 行业映射
    s = open(DATA, encoding='utf-8').read()
    s = s[s.index('{'):].rstrip().rstrip(';')
    D = json.loads(s)
    M = {x['code']: (x.get('ind1', ''), x.get('ind2', '')) for x in D['stocks']}
    TECH = {x['code']: x['tech'] for x in D['stocks']}

    # L1 主动净额（元）
    L1 = {}
    for c, v in q.items():
        L1[c] = (v['outer'] - v['inner']) * v['p']

    # L2 大单层：东财分时主力资金流（2026-12-16 起可用；失败才置 UNAVAILABLE，绝不拿别的数凑）
    L2 = {}
    L2_note = '东财分时主力资金流'

    # L3 板块
    ind_bse = defaultdict(lambda: {'net': 0.0, 'amt': 0.0, 'n': 0, 'up': 0})
    tot_amt = 0.0
    for c, v in q.items():
        k = M.get(c, ('', '未分类'))[1]
        d = ind_bse[k]
        d['net'] += L1[c] / 1e4          # 万元
        d['amt'] += v['amt']
        d['n'] += 1
        if v['p'] > v['prev']:
            d['up'] += 1
        tot_amt += v['amt']
    hs = ths_industry()

    tot_net = sum(L1.values()) / 1e4
    print(f'L1 全市场主动净额 {tot_net:+.0f}万 | 累计成交 {tot_amt:.2f}亿 | '
          f'净流入 {sum(1 for x in L1.values() if x > 0)} 只 / 净流出 {sum(1 for x in L1.values() if x < 0)} 只')
    print(f'L2 大单层 {L2_note}')
    print('\n-- L3 北证二级行业（净额/家数/上涨家数） --')
    for k, v in sorted(ind_bse.items(), key=lambda t: -t[1]['net'])[:6]:
        hsmap = IND_MAP.get(k)
        hsv = None
        if hsmap:
            hsv = sum((hs.get(h, {}).get('net', 0) for h in hsmap), 0.0)
            hschg = sum((hs.get(h, {}).get('chg', 0) for h in hsmap), 0.0) / max(1, len(hsmap))
        print(f"  {k:12s} {v['net']:+7.0f}万 {v['n']:3d}只 涨{v['up']:2d} | "
              + (f"沪深 {hsv:+.2f}亿" if hsv is not None else '沪深 NO_MAP'))
    print('  -- 流出前6 --')
    for k, v in sorted(ind_bse.items(), key=lambda t: t[1]['net'])[:6]:
        hsmap = IND_MAP.get(k)
        hsv = sum((hs.get(h, {}).get('net', 0) for h in hsmap), 0.0) if hsmap else None
        print(f"  {k:12s} {v['net']:+7.0f}万 {v['n']:3d}只 涨{v['up']:2d} | "
              + (f"沪深 {hsv:+.2f}亿" if hsv is not None else '沪深 NO_MAP'))

    print('\n-- 重点票三层逐只 --')
    recs = []
    for c in watch:
        v = q.get(c)
        if not v:
            print(f'  {c} 取数失败')
            continue
        t = TECH.get(c, {})
        ind2 = M.get(c, ('', ''))[1]
        bv = ind_bse[ind2]
        hsmap = IND_MAP.get(ind2)
        hsv = sum((hs.get(h, {}).get('net', 0) for h in hsmap), 0.0) if hsmap else None
        l1 = L1[c] / 1e4
        lf = em_flow(c)
        L2[c] = lf
        chg = (v['p'] / v['prev'] - 1) * 100
        above = [n for n, key in (('MA5', 'ma5'), ('MA10', 'ma10'), ('MA20', 'ma20'), ('MA60', 'ma60'))
                 if t.get(key) and v['p'] > t[key]]
        # 共振阈值（2026-12-16 收紧）：板块净额>0 不够，至少达板块成交额1%且>=20万，沪深>=0.5亿
        thr = max(20.0, bv['amt'] * 0.01 * 1e4)
        if l1 > 0 and bv['net'] >= thr and (hsv or 0) >= 0.5:
            res = '共振成立'
        elif l1 > 0 and bv['net'] > 0 and (hsv or 0) > 0:
            res = '弱共振'
        else:
            res = '共振不成立'
        # 结论分类：禁止一票否决，任何"不做"都必须同时给解禁条件（教训固化 2026-12-16）
        pos = t.get('pos') or 50
        chg_pct = (v['p'] / v['prev'] - 1) * 100
        h60 = t.get('hi60') or v['p']
        draw = (v['p'] / h60 - 1) * 100
        if res == '共振成立' and pos < 40:
            verdict, unlock = '可做·六条全满足', '冲高+2~3%兑现，不留第3日'
        elif draw <= -20 and chg_pct >= 3 and v['vr'] >= 1.3:
            verdict, unlock = '超跌反抽·只做一日', f'站上MA5 {t.get("ma5")} 才可参与；次日冲高卖，不留收盘'
        elif pos > 80 and chg_pct > 0 and v['vr'] >= 1.5:
            verdict, unlock = '高位放量·不追', f'回落至MA10 {t.get("ma10")} 缩量止跌或放量站上{t.get("hi60")}再议'
        else:
            verdict, unlock = '观察', f'放量站上MA5 {t.get("ma5")} 且板块转正才升级'
        recs.append({'code': c, 'price': v['p'], 'chg': round(chg, 2), 'amt': round(v['amt'], 2),
                     'turn': v['turn'], 'vr': v['vr'], 'l1_wan': round(l1), 'ind2': ind2,
                     'ind_bse_wan': round(bv['net']), 'ind_hs_yi': (round(hsv, 2) if hsv is not None else None),
                     'pos60': t.get('pos'), 'c20': t.get('c20'), 'above': above, 'res': res,
                     'verdict': verdict, 'unlock': unlock, 'draw60': round(draw, 1),
                     'em': ({'main': round(lf['main']), 'big': round(lf['big']), 'xbig': round(lf['xbig']),
                             'mid': round(lf['mid']), 'small': round(lf['small']), 't': lf['t']} if lf else None)})
        print(f"  {c} {v['p']:.2f} {chg:+.2f}% 额{v['amt']:.2f}亿 换手{v['turn']:.2f}% 量比{v['vr']:.2f} | "
              f"L1 {l1:+.0f}万 | 板块 {ind2}(北证{bv['net']:+.0f}万/沪深" +
              (f"{hsv:+.2f}亿)" if hsv is not None else "NO_MAP)") +
              f" | 60日位置{t.get('pos')} 距60高{draw:+.1f}% 20日{t.get('c20'):+.1f}% 站上{','.join(above) or '无'} | {res} | {verdict}｜解禁:{unlock} | "
              + (f"主力{lf['main']:+.0f}万(大单{lf['big']:+.0f}/超大{lf['xbig']:+.0f} 小单{lf['small']:+.0f})" if lf else '主力 UNAVAILABLE'))

    # 自检
    checks = []
    checks.append(('样本覆盖>=95%', cov_q / max(1, cov_sina) >= 0.95, f'{cov_q}/{cov_sina}'))
    checks.append(('板块净额合计==全市场', abs(sum(v['net'] for v in ind_bse.values()) - tot_net) < 1, ''))
    num_ok = all(isinstance(r['l1_wan'], (int, float)) and r['l1_wan'] == r['l1_wan'] for r in recs)
    checks.append(('数值无 nan/None', num_ok, ''))
    checks.append(('每只票都有 verdict 与解禁条件', all(r.get('verdict') and r.get('unlock') for r in recs), f'{len(recs)} 只'))
    l2_cov = sum(1 for r in recs if r.get('em')) / max(1, len(recs))
    checks.append(('L2主力资金覆盖率>=95%', l2_cov >= 0.95, f'{sum(1 for r in recs if r.get("em"))}/{len(recs)}'))
    print('\n-- 自检 --')
    for n, ok, info in checks:
        print(f"  {'PASS' if ok else 'FAIL'} {n} {info}")
    allok = all(c[1] for c in checks)

    os.makedirs(CACHE, exist_ok=True)
    out = {'date': today, 'time': hhmm, 'tot_net_wan': round(tot_net), 'tot_amt_yi': round(tot_amt, 2),
           'l1_up': sum(1 for x in L1.values() if x > 0), 'l1_down': sum(1 for x in L1.values() if x < 0),
           'l2': L2_note, 'l2_cov': round(l2_cov, 2), 'ind': {k: {'net': round(v['net']), 'n': v['n'], 'up': v['up']} for k, v in ind_bse.items()},
           'hs': hs, 'stocks': recs, 'selfcheck': allok}
    fn = os.path.join(CACHE, f'flow3_{today}_{hhmm}.json')
    json.dump(out, open(fn, 'w'), ensure_ascii=False, indent=1)
    print(f'\n落盘 {fn}')
    return 0 if allok else 1


if __name__ == '__main__':
    sys.exit(main())
