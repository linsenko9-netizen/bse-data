#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""北交所每日数据层（附录A / 附录A-2 共用）
用法: python3 bse_daily.py --date 2026-12-09 --out bse_2026-12-09.json
当日跑：行情=当日收盘；历史日期跑：只回放涨停名单与归因，宽度/榜单不回溯，避免拿今日行情冒充历史。
只抓公开接口，取不到就留空并在 notes 写明，不编造。
"""
import argparse, json, re, statistics, urllib.parse, urllib.request, datetime, time

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36'}
NOTE = []
NEG = ('北交所收评', '北交所午评', '成交额', '换手率', '龙虎榜', '融资', '活跃股', '资金流向',
       '午评', '收评', '主力资金', '上市首日', '融资余额', '新股', '发行', '打新', '早盘',
       'ETF', '跟踪指数', '估值', '公告速览', '涨停复盘', '盘中涨停', '异动')
HYBK_FIX = {'汽车零部': '汽车零部件', '自动化设': '自动化设备', '专用设': '专用设备', '通用设': '通用设备',
            'IT服务': 'IT服务', '软件服务': '软件开发', '电子元器': '电子元器件', '化学制品': '化学制品'}
SECTOR_TRIG = ('涨停', '大涨', '爆发', '活跃', '抢眼', '走高', '拉升', '走强', '领涨')
POS = ('涨停', '中标', '订单', '合同', '签约', '公告', '立案', '规划', '概念', '催化', '合作', '增持',
       '业绩', '收入', '同比', '获批', '投产', '收购', '重组', '爆发', '大涨', '活跃', '抢眼',
       '专利', '涨价', '政策', '补贴')


def get(url, ref):
    req = urllib.request.Request(url, headers={**UA, 'Referer': ref})
    return urllib.request.urlopen(req, timeout=20).read()


def fnum(x, d=None):
    try:
        return float(x)
    except Exception:
        return d


# ---------- 行情 ----------
def sina_quotes():
    rows = []
    for page in range(1, 6):
        u = ("https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/"
             "Market_Center.getHQNodeData?page=%d&num=100&sort=changepercent&asc=0&node=hs_bjs" % page)
        try:
            raw = get(u, 'https://vip.stock.finance.sina.com.cn/').decode('utf-8', 'ignore').strip()
        except Exception as e:
            NOTE.append('新浪行情第%d页失败:%s' % (page, e))
            break
        if raw in ('null', ''):
            break
        try:
            js = json.loads(raw)
        except Exception:
            js = json.loads(re.sub(r'([{,])(\w+):', r'\1"\2":', raw))
        if not js:
            break
        rows += js
        if len(js) < 100:
            break
    out = []
    for r in rows:
        if not r.get('code'):
            continue
        out.append(dict(code=str(r['code']), name=r.get('name', '').replace('*', '＊'),
                        close=fnum(r.get('trade')), prev=fnum(r.get('settlement')),
                        open=fnum(r.get('open')), high=fnum(r.get('high')), low=fnum(r.get('low')),
                        chg=fnum(r.get('changepercent')), amount=fnum(r.get('amount'), 0.0),
                        turn=fnum(r.get('turnoverratio'))))
    return out


def tencent_quotes():
    """新浪 hs_bjs 分页接口失效时的主用兜底：腾讯批量（每批 40 只），代码清单读 cache/bj_list.json"""
    import os, time
    lst = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache', 'bj_list.json')
    try:
        codes = [x['c'] for x in json.load(open(lst, encoding='utf-8'))]
    except Exception as e:
        NOTE.append('腾讯兜底读代码清单失败:%s' % e)
        return []
    out = []
    for i in range(0, len(codes), 40):
        batch = codes[i:i + 40]
        u = 'https://qt.gtimg.cn/q=' + ','.join('bj' + c for c in batch)
        try:
            raw = get(u, 'https://gu.qq.com/').decode('gbk', 'ignore')
        except Exception as e:
            NOTE.append('腾讯批量第%d批失败:%s' % (i // 40 + 1, e))
            time.sleep(0.3)
            continue
        for line in raw.split(';'):
            if '"' not in line:
                continue
            f = line.split('"')[1].split('~')
            if len(f) < 39 or not f[3]:
                continue
            out.append(dict(code=f[2], name=f[1].replace('*', '＊'), close=fnum(f[3]), prev=fnum(f[4]),
                            open=fnum(f[5]), high=fnum(f[33]), low=fnum(f[34]), pct=fnum(f[32]),
                            chg=fnum(f[32]), amount=(fnum(f[37], 0.0) or 0.0) * 10000, turn=fnum(f[38])))
        time.sleep(0.25)
    NOTE.append('行情源:腾讯批量兜底（新浪 hs_bjs 已失效），%d 只' % len(out))
    return out


def tencent_index():
    err = None
    for _ in range(3):
        try:
            raw = get('https://qt.gtimg.cn/q=bj899050', 'https://gu.qq.com/').decode('gbk', 'ignore')
            f = raw.split('"')[1].split('~')
            if fnum(f[3]):
                return dict(close=fnum(f[3]), prev=fnum(f[4]), open=fnum(f[5]), high=fnum(f[33]),
                            low=fnum(f[34]), pct=fnum(f[32]), time=f[30])
        except Exception as e:
            err = e
            time.sleep(1)
    NOTE.append('腾讯北证50失败:%s，改用新浪日K兜底' % err)
    k = sina_index_kline(3)  # 兜底：新浪日K给出当日开高低收
    if len(k) >= 2:
        c, p = k[-1], k[-2]
        return dict(close=c['close'], prev=p['close'], open=c['open'], high=c['high'], low=c['low'],
                    pct=round((c['close'] / p['close'] - 1) * 100, 2), time='新浪日K')
    NOTE.append('新浪北证50日K兜底也失败，指数卡留空')
    return {}


def sina_index_kline(n=60):
    u = ("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"
         "?symbol=bj899050&scale=240&ma=no&datalen=%d" % n)
    try:
        js = json.loads(get(u, 'https://finance.sina.com.cn/'))
    except Exception as e:
        NOTE.append('新浪北证50日K失败:%s' % e)
        return []
    return [dict(day=x['day'], open=fnum(x['open']), high=fnum(x['high']), low=fnum(x['low']),
                 close=fnum(x['close'])) for x in js]


# ---------- 涨停池 ----------
def zt_pool(date):
    # 同一日期单排序会漏条目（实测 11-30 各排序只返回 4~5 只、且有重复），多排序取并集再按键去重
    base = ('https://push2ex.eastmoney.com/getTopicZTPool?ut=7eea3edcaed734bea9cbfc24409ed989&dpt=wz.ztzt'
            '&Pageindex=0&pagesize=300&date=%s&sort=%s&_=1')
    got = {}
    for suf in ('zdp%3Adesc', 'lbc%3Adesc', 'amount%3Adesc', 'fund%3Aasc'):
        try:
            js = json.loads(get(base % (date.replace('-', ''), suf), 'https://quote.eastmoney.com/'))
            for x in (((js.get('data') or {}).get('pool')) or []):
                c = str(x.get('c', ''))
                if c.startswith(('92', '83', '87', '88', '43')) and c not in got:
                    got[c] = x
        except Exception as e:
            NOTE.append('东财涨停池[%s]失败:%s' % (suf, e))
    return list(got.values())


def stock_kline(code, n=40):
    u = ("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"
         "?symbol=bj%s&scale=240&ma=no&datalen=%d" % (code, n))
    try:
        js = json.loads(get(u, 'https://finance.sina.com.cn/'))
        return [dict(day=x['day'], close=fnum(x['close']), high=fnum(x.get('high')), low=fnum(x.get('low')),
                     vol=fnum(x.get('volume'), 0.0)) for x in js]
    except Exception:
        return []


def scan_surge(q, date, minpct=10.0):
    """历史日期：逐只日K反算当日涨幅，取 10%~30% 的大涨名单（不含 30% 涨停）"""
    from concurrent.futures import ThreadPoolExecutor

    def one(x):
        k = stock_kline(x['code'], 45)
        for i in range(1, len(k)):
            if k[i]['day'] == date and k[i - 1]['close']:
                chg = round((k[i]['close'] / k[i - 1]['close'] - 1) * 100, 2)
                if minpct <= chg < 29.0:
                    return dict(code=x['code'], name=x['name'], close=k[i]['close'], chg=chg, lbc=0,
                                fbt='', lbt='', fund=0.0, zbc=0, hybk='', turn=None,
                                amount=(k[i]['close'] * (k[i].get('vol') or 0)) or None,
                                src='日K反算', kind='大涨', amt_est=True,
                                amp=round((k[i]['high'] - k[i]['low']) / k[i - 1]['close'] * 100, 2)
                                if (k[i].get('high') and k[i].get('low')) else None)
                return None
        return None

    with ThreadPoolExecutor(max_workers=16) as ex:
        res = list(ex.map(one, q))
    NOTE.append('历史大涨名单按 358 只日K逐只反算')
    return [r for r in res if r]


def fix_price_by_kline(zt, date):
    for z in zt:
        k = stock_kline(z['code'])
        for i in range(1, len(k)):
            if k[i]['day'] == date and k[i - 1]['close']:
                z['close'] = k[i]['close']
                z['chg'] = round((k[i]['close'] / k[i - 1]['close'] - 1) * 100, 2)
                z['src'] = '日K复核'
                break


def hhmmss(t):
    t = str(int(t)).zfill(6)
    return '%s:%s:%s' % (t[:2], t[2:4], t[4:])


# ---------- 公告 ----------
ANN_KEY = ('异常波动', '立案', '中标', '合同', '订单', '签约', '合作', '收购', '重大', '业绩', '投资', '获批',
           '专利', '股份', '增持', '回购', '诉讼', '风险提示', '澄清')
NON_REASON_ANN = ('法律意见书', '章程', '董事会决议', '股东大会', '营业执照', '工商变更', '募集资金', '担保',
                  '投资者关系', '调研', '说明会', '路演', '异常波动')


def announcements(code, date, back=2):
    u = ('https://np-anotice-stock.eastmoney.com/api/security/ann?sr=-1&page_size=50&page_index=1'
         '&ann_type=A&client_source=web&stock_list=%s&f_node=0&s_node=0' % code)
    try:
        js = json.loads(get(u, 'https://data.eastmoney.com/'))
    except Exception:
        return []
    lst = (((js.get('data') or {}).get('list')) or [])
    d0 = datetime.date.fromisoformat(date)
    out = []
    for x in lst:
        nd = (x.get('notice_date') or '')[:10]
        try:
            dd = datetime.date.fromisoformat(nd)
        except Exception:
            continue
        if not (d0 - datetime.timedelta(days=back) <= dd <= d0):
            continue
        title = re.sub(r'<[^>]+>', '', x.get('title') or '').strip()
        if any(k in title for k in ANN_KEY) and not any(k in title for k in NON_REASON_ANN):
            out.append(dict(date=nd, title=title, url='https://data.eastmoney.com/notices/detail/%s/%s.html'
                            % (code, x.get('art_code', ''))))
    return out[:2]


# ---------- 资讯 ----------
def raw_news(keyword, sort='default', pages=2):
    hits = []
    for pi in range(1, pages + 1):
        p = {"uid": "", "keyword": keyword, "type": ["cmsArticleWebOld"], "client": "web", "clientType": "web",
             "clientVersion": "curr",
             "param": {"cmsArticleWebOld": {"searchScope": "default", "sort": sort, "pageIndex": pi,
                                            "pageSize": 40, "preTag": "", "postTag": ""}}}
        u = ('https://search-api-web.eastmoney.com/search/jsonp?cb=cb&param=' +
             urllib.parse.quote(json.dumps(p, ensure_ascii=False)))
        try:
            raw = get(u, 'https://so.eastmoney.com/').decode('utf-8', 'ignore')
            js = json.loads(re.sub(r'^[a-zA-Z0-9_]+\(|\);?\s*$', '', raw))
            hits += ((js.get('result') or {}).get('cmsArticleWebOld') or [])
        except Exception as e:
            NOTE.append('资讯检索失败[%s p%d]:%s' % (keyword, pi, e))
            break
    return hits


def pick_news(keyword, date, need_in_title=False, limit=2):
    ok = []
    d0 = datetime.date.fromisoformat(date)
    for sort in ('default', 'time'):
        for x in raw_news(keyword, sort):
            if (x.get('date') or '')[:10] != d0.isoformat():
                continue
            title = (x.get('title') or '').strip()
            content = re.sub(r'<[^>]+>', '', x.get('content') or '')
            if not title:
                continue
            if need_in_title and keyword not in title:
                continue
            if not need_in_title and keyword not in title and keyword not in content:
                continue
            if any(k in title for k in NEG):
                continue
            sc = sum(1 for k in POS if k in title) + (3 if keyword in title else 0)
            if not need_in_title and not any(k in title for k in SECTOR_TRIG):
                continue  # 板块证据必须带涨停/大涨/活跃一类字眼，避免把无关政策稿当题材
            if sc >= 2:
                ok.append(dict(score=sc, media=(x.get('mediaName') or '').replace('网', '').strip('·'),
                               time=(x.get('date') or '')[11:16], title=title, url=x.get('url') or ''))
    seen, dedup = set(), []
    for r in sorted(ok, key=lambda r: -r['score']):
        if r['title'] in seen:
            continue
        seen.add(r['title'])
        dedup.append(r)
    return dedup[:limit]


def clean_reason(title, name):
    t = title.replace(name, '').strip(' ，,：:！!？?、|·-—')
    t = re.sub(r'^(北交所|A股|午后|盘中|早盘|收盘|【[^】]*】)[，,：:]?', '', t)
    t = re.sub(r'^[0-9]{1,2}(CM|cm)', '', t)
    return t.strip(' ，,：:')[:46]


NONCAT = ('异常波动', '未发生重大变化', '法律意见', '股东大会', '股东会', '投资者关系',
          '决议公告', '停牌核查', '风险提示', '股票交易异常')


def enrich_attribution(zt, date):
    for z in zt:
        ev, news = [], [n for n in pick_news(z['name'], date, need_in_title=True, limit=3)
                        if not any(k in n['title'] for k in NONCAT)]
        for n in news:
            ev.append(dict(kind='news', media=n['media'], time=n['time'], title=n['title'], url=n['url']))
        sec = []
        if z.get('hybk'):
            sec = pick_news(z['hybk'], date, limit=1)
        for n in sec:
            ev.append(dict(kind='sector', media='板块·' + n['media'], time=n['time'], title=n['title'], url=n['url']))
        ann = [a for a in announcements(z['code'], date)
               if not any(k in a['title'] for k in NONCAT)]
        if ann:
            ev.append(dict(kind='ann', media='公司公告', time=ann[0]['date'][5:], title=ann[0]['title'], url=ann[0]['url']))
        z['evidence'] = ev[:4]
        nn, ns, na = len(news), len(sec), len(ann)
        if na and (nn + ns) >= 2:
            z['grade'] = 'A−'
        elif (nn + ns) >= 2:
            z['grade'] = 'B+'
        elif (nn + ns) == 1 or na:
            z['grade'] = 'B'
        else:
            z['grade'] = 'C'
        if sec:
            z['reason'] = clean_reason(sec[0]['title'], z['name'])
        elif news:
            z['reason'] = clean_reason(news[0]['title'], z['name'])
        elif ann:
            z['reason'] = '公司公告：' + re.sub(r'^.*?[：:]', '', ann[0]['title'])[:40]
        else:
            z['reason'] = ''
        if any(k in z['reason'] for k in NONCAT):
            z['reason'] = ''
            z['evidence'] = [e for e in z['evidence'] if e.get('kind') == 'sector']
        if not z['reason'] and z['grade'] in ('A−', 'B+'):
            z['grade'] = 'B'
        z['gap'] = (z['reason'] == '')


def merge_extra(zt, path):
    try:
        extra = json.load(open(path, encoding='utf-8'))
    except Exception as e:
        NOTE.append('补证文件读取失败:%s' % e)
        return
    for z in zt:
        e = extra.get(z['code'])
        if not e:
            continue
        if e.get('reason'):
            z['reason'] = e['reason'][:60]
        if e.get('detail'):
            z['detail'] = e['detail'][:150]
        ex = [dict(kind='extra', media=ev.get('media', '补证'), time=ev.get('time', ''),
                   title=ev['title'], url=ev.get('url', ''))
              for ev in (e.get('evidence') or []) if ev.get('title')]
        z['evidence'] = ex + z['evidence']
        z['evidence'] = z['evidence'][:4]
        nn = sum(1 for x in z['evidence'] if x['kind'] in ('news', 'extra'))
        na = sum(1 for x in z['evidence'] if x['kind'] == 'ann')
        ns = sum(1 for x in z['evidence'] if x['kind'] == 'sector')
        if e.get('grade'):
            z['grade'] = e['grade']
        elif z['reason'] and nn >= 2 and (na or ns):
            z['grade'] = 'A−'
        elif z['reason'] and (nn + ns) >= 2:
            z['grade'] = 'B+'
        elif z['reason']:
            z['grade'] = 'B'
        z['gap'] = not z['reason']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default=datetime.date.today().isoformat())
    ap.add_argument('--out', required=True)
    ap.add_argument('--no-news', action='store_true')
    ap.add_argument('--topn', type=int, default=10)
    ap.add_argument('--minpct', type=float, default=10.0, help='大涨归因门槛（%%），默认 10')
    ap.add_argument('--scan-history', action='store_true', help='历史日期用全量日K反算大涨名单（慢）')
    ap.add_argument('--extra', help='人工补证 json：{"code":{"reason":"…","evidence":[…]}}')
    a = ap.parse_args()
    date, today = a.date, datetime.date.today().isoformat()
    live = (date == today)
    q = sina_quotes()
    if len(q) < 300:            # 固化（2026-12-17）：新浪 hs_bjs 分页失效，不足 300 只即切腾讯批量兜底
        q2 = tencent_quotes()
        if len(q2) > len(q):
            q = q2
    idx = tencent_index() if live else {}
    k = sina_index_kline() if live else []
    pool = zt_pool(date)
    bymap = {x['code']: x for x in q}

    zt = []
    for p in pool:
        c = str(p['c'])
        row = bymap.get(c) or {}
        pc = int(p.get('p') or 0) / 1000.0 or None
        close = (row.get('close') or pc) if live else pc
        chg = (round(row['chg'], 2) if (live and row.get('chg') is not None)
               else round(fnum(p.get('zdp'), 0) or 0, 2))
        zt.append(dict(code=c, name=row.get('name') or p['n'], close=close, chg=chg,
                       lbc=int(p.get('lbc') or 1), fbt=hhmmss(p.get('fbt') or 0), lbt=hhmmss(p.get('lbt') or 0),
                       fund=fnum(p.get('fund'), 0.0), zbc=int(p.get('zbc') or 0),
                       hybk=HYBK_FIX.get((p.get('hybk') or '').replace('Ⅱ', '').replace('Ⅲ', '').replace('Ⅰ', ''),
                                     (p.get('hybk') or '').replace('Ⅱ', '').replace('Ⅲ', '').replace('Ⅰ', '')),
                       turn=row.get('turn'), amount=row.get('amount'), src='池'))
    zt.sort(key=lambda z: (-z['lbc'], z['fbt']))
    NEWST = []
    if not zt and live and q:
        zt = [dict(code=x['code'], name=x['name'], close=x['close'], chg=round(x['chg'], 2), lbc=1, fbt='', lbt='',
                   fund=0.0, zbc=0, hybk='', turn=x['turn'], amount=x['amount'], src='自算')
              for x in q if (x['chg'] or 0) >= 29.0 and not (x['name'] or '').startswith('N')]
        NEWST[:] = [dict(code=x['code'], name=x['name'], close=x['close'], chg=round(x['chg'], 2),
                         amount=x['amount'], turn=x['turn']) for x in q
                    if (x['name'] or '').startswith('N') and (x['chg'] or 0) >= 10]
        if NEWST:
            NOTE.append('新股上市首日无涨跌幅限制，N 字头 %d 只不计入涨停／大涨：%s'
                        % (len(NEWST), '、'.join('%s %s' % (y['name'], ('%+.2f%%' % y['chg'])) for y in NEWST)))
        if zt:
            NOTE.append('东财池无京市条目，涨停改由全量行情自算（涨幅≥29%%，已排除 N 字头新股首日）')
    if not live and not zt:
        NOTE.append('历史日期 %s 东财池无京市涨停记录' % date)
    if not live and zt:
        fix_price_by_kline(zt, date)
    if not a.no_news and zt:
        enrich_attribution(zt, date)
    if a.extra and zt:
        merge_extra(zt, a.extra)
    dt = [x for x in q if (x['chg'] or 0) <= -29.0] if live else []

    surge = []
    if live and q:
        surge = [dict(code=x['code'], name=x['name'], close=x['close'], chg=round(x['chg'], 2), lbc=0,
                      fbt='', lbt='', fund=0.0, zbc=0, hybk='', turn=x['turn'], amount=x['amount'],
                      src='行情', kind='大涨')
                 for x in q if a.minpct <= (x['chg'] or 0) < 29.0
                 and not (x['name'] or '').startswith('N')]
        surge.sort(key=lambda z: -z['chg'])
        NOTE.append('10%%~30%% 大涨名单由全量行情自算，共 %d 只（30%% 涨停另计 %d 只，来自东财涨停池）'
                    % (len(surge), len(zt)))
    elif a.scan_history and q:
        surge = scan_surge(q, date, a.minpct)
        surge.sort(key=lambda z: -z['chg'])
    if not a.no_news and surge:
        enrich_attribution(surge, date)
    if a.extra and surge:
        merge_extra(surge, a.extra)

    data = dict(date=date, newstock=NEWST, fetched_at=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                historical=not live, count=len(q) if q else 0, zt=zt, surge=surge, dt=dt, index=idx, notes=NOTE)
    if live and q:
        chgs = [x['chg'] for x in q if x['chg'] is not None]
        data.update(up=sum(1 for c in chgs if c > 0), down=sum(1 for c in chgs if c < 0),
                    flat=len(chgs) - sum(1 for c in chgs if c > 0) - sum(1 for c in chgs if c < 0),
                    median=round(statistics.median(chgs), 2) if chgs else None,
                    amount=round(sum(x['amount'] or 0 for x in q) / 1e8, 2),
                    turn_med=round(statistics.median([x['turn'] for x in q if x['turn'] is not None]), 2),
                    dist=dict(ge5=sum(1 for c in chgs if c >= 5), b3_5=sum(1 for c in chgs if 3 <= c < 5),
                              b0_3=sum(1 for c in chgs if 0 < c < 3), d0_3=sum(1 for c in chgs if -3 < c < 0),
                              d3_5=sum(1 for c in chgs if -5 < c <= -3), le5=sum(1 for c in chgs if c <= -5)))
        if k:
            last = k[-20:]
            hi = max(last, key=lambda r: r['high'])
            lo = min(last, key=lambda r: r['low'])
            close = (idx.get('close') or k[-1]['close'])
            data['idx20'] = dict(hi=hi['high'], hi_day=hi['day'], lo=lo['low'], lo_day=lo['day'],
                                 from_hi=round((close / hi['high'] - 1) * 100, 2),
                                 from_lo=round((close / lo['low'] - 1) * 100, 2),
                                 rng=round((k[-1]['close'] / k[-20]['close'] - 1) * 100, 2))
        series = [dict(day=r['day'], close=r['close']) for r in k[-7:]]
        for i in range(1, len(series)):
            series[i]['chg'] = round((series[i]['close'] / series[i - 1]['close'] - 1) * 100, 2)
        data['series'] = series

        def top(key, rev=True, n=a.topn):
            r = sorted([x for x in q if x[key] is not None], key=lambda x: x[key], reverse=rev)[:n]
            return [dict(code=x['code'], name=x['name'], close=x['close'], chg=round(x['chg'], 2),
                         amount=x['amount'], turn=x['turn']) for x in r]
        data['top_up'], data['top_dn'] = top('chg'), top('chg', False)
        data['top_amt'] = top('amount')
        ma5 = round(sum(x['close'] for x in k[-5:]) / 5, 2)
        data['ma5'] = ma5
        data['amt_top_share'] = round(sum(x['amount'] for x in data['top_amt']) / (sum(x['amount'] or 0 for x in q)) * 100, 2)
        data['amt_over1e8'] = sum(1 for x in q if (x['amount'] or 0) >= 1e8)
        w = next((x for x in q if x['code'] == '920438'), None)
        data['watch'] = (dict(code=w['code'], name=w['name'], close=w['close'], chg=round(w['chg'], 2),
                              open=w['open'], high=w['high'], low=w['low'], prev=w['prev'], turn=w['turn'])
                         if w else None)
        if idx:
            data['index'].update(close=round(idx['close'], 2), pct=round(idx['pct'], 2))
    json.dump(data, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({k: data[k] for k in ('date', 'historical', 'count', 'zt', 'notes')},
                     ensure_ascii=False)[:900])


if __name__ == '__main__':
    main()
