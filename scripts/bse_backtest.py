#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""北证「低位放量首日」信号历史验证（新浪日K，可复现）
信号：60日区间位置<40% + 当日量>=20日均量1.5倍 + 当日收涨
对照：同池全样本次日收益（基准）
输出 复盘模板/cache/bt_<date>.json
"""
import json, os, re, time, urllib.request, datetime, statistics as st

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache')
H = {'User-Agent': 'Mozilla/5.0', 'Referer': 'https://finance.sina.com.cn/'}
KFN = os.path.join(CACHE, 'bse_kline_400.json')


def load_k():
    if os.path.exists(KFN):
        return json.load(open(KFN))
    s = open(os.path.join(WS, 'bse-app', 'dist', 'data.js'), encoding='utf-8').read()
    s = s[s.index('{'):].rstrip().rstrip(';')
    D = json.loads(s)
    codes = [x['code'] for x in D['stocks']]
    out = {}
    bad = []
    for i, c in enumerate(codes):
        u = ('http://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData'
             f'?symbol=bj{c}&scale=240&ma=no&datalen=400')
        for _ in range(3):
            try:
                r = urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=12).read().decode('utf-8', 'ignore')
                d = json.loads(r) if r.strip().startswith('[') else None
                if d:
                    out[c] = [[x['day'], float(x['close']), float(x['volume']), float(x['high']), float(x['low'])] for x in d]
                    break
            except Exception:
                time.sleep(0.6)
        else:
            bad.append(c)
        time.sleep(0.08)
    json.dump({'k': out, 'bad': bad, 'at': datetime.datetime.now().strftime('%F %T')}, open(KFN, 'w'))
    return json.load(open(KFN))


def stats(xs):
    if not xs:
        return None
    return {'n': len(xs), 'mean': round(st.mean(xs) * 100, 2), 'median': round(st.median(xs) * 100, 2),
            'win': round(sum(1 for x in xs if x > 0) / len(xs) * 100, 1)}


def main():
    K = load_k()['k']
    sig1, sig3, base1, base3, big3 = [], [], [], [], []
    hit3 = 0; n3 = 0
    for c, rows in K.items():
        cl = [r[1] for r in rows]; vol = [r[2] for r in rows]; hi = [r[3] for r in rows]
        for i in range(60, len(rows) - 3):
            hi60 = max(cl[i - 59:i + 1]); lo60 = min(cl[i - 59:i + 1])
            pos = (cl[i] - lo60) / (hi60 - lo60) * 100 if hi60 > lo60 else 50
            vma = st.mean(vol[i - 20:i])
            f1 = cl[i + 1] / cl[i] - 1
            f3 = cl[i + 3] / cl[i] - 1
            base1.append(f1); base3.append(f3)
            cond = pos < 40 and vma > 0 and vol[i] >= 1.5 * vma and cl[i] > cl[i - 1]
            if cond:
                sig1.append(f1); sig3.append(f3)
                n3 += 1
                mx = max(hi[i + 1:i + 4]) / cl[i] - 1
                if mx >= 0.03:
                    hit3 += 1
                big3.append(mx)
    print(f'样本股票 {len(K)} 只')
    print(f'基准 次日 {stats(base1)}')
    print(f'基准 3日 {stats(base3)}')
    print(f'信号 次日 {stats(sig1)}')
    print(f'信号 3日 {stats(sig3)}')
    print(f'信号 3日内最高触+3%比例 {hit3}/{n3} = {hit3 / max(1, n3) * 100:.1f}%')
    print(f'信号 3日内最大涨幅中位 {st.median(big3) * 100:.2f}%')
    out = {'base1': stats(base1), 'base3': stats(base3), 'sig1': stats(sig1), 'sig3': stats(sig3),
           'hit3': hit3, 'n3': n3, 'at': datetime.datetime.now().strftime('%F %T')}
    json.dump(out, open(os.path.join(CACHE, f'bt_{datetime.date.today()}.json'), 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
