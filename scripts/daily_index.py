# -*- coding: utf-8 -*-
r"""扫 D:\北交所\日报 生成 index.js（供「盘后日报」页读取），并做 5 天滚动轮换。
规则：只保留最近 5 个交易日的日报；第 6 个及更早的移到 日报\历史\ 留底。
"""
import io, os, json, glob, re, datetime, shutil, urllib.request

ROOT = os.environ.get('BSE_ROOT') or r'D:\北交所'
DAILY = os.environ.get('BSE_DAILY_DIR') or os.path.join(ROOT, '日报')
ARCH = os.path.join(DAILY, '历史')
CACHE = os.environ.get('BSE_CACHE') or os.path.join(ROOT, '日报系统', '复盘模板', 'cache')
WD = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
KEEP = 5


def num(v, nd=2):
    if isinstance(v, bool) or v is None:
        return ''
    if isinstance(v, (int, float)):
        return ('%.' + str(nd) + 'f') % v
    return ''


VOL_CACHE = {}
def volshr(d):
    """按北证50日成交量算：较前一日、较前5日均量的放/缩量百分比（%）。"""
    if d in VOL_CACHE:
        return VOL_CACHE[d]
    res = ('', '')
    try:
        url = 'https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData?symbol=bj899050&scale=240&len=20'
        raw = urllib.request.urlopen(url, timeout=15).read().decode('utf-8', 'ignore')
        rows = json.loads(raw)
        for i, r in enumerate(rows):
            if r.get('day') == d and i >= 1:
                v = float(r.get('volume') or 0)
                p = float(rows[i-1].get('volume') or 0)
                d1 = round((v / p - 1) * 100, 2) if p else ''
                d5 = ''
                if i >= 6:
                    a5 = sum(float(rows[k].get('volume') or 0) for k in range(i-5, i)) / 5
                    d5 = round((v / a5 - 1) * 100, 2) if a5 else ''
                res = (d1, d5)
                break
    except Exception:
        res = ('', '')
    VOL_CACHE[d] = res
    return res

MEDIA = re.compile(r'^.{2,14}?\s*\d{1,2}:\d{2}\s*[｜|]\s*(.+)$')


def ctx_rich(d):
    """读归因上下文，取「媒体点名」那一条做卡片理由（比资讯标题可信）"""
    p = os.path.join(CACHE, 'ctx_%s.json' % d)
    try:
        return (json.load(io.open(p, encoding='utf-8')) or {}).get('rich') or {}
    except Exception:
        return {}


def media_line(rich, code):
    for b in ((rich.get(code) or {}).get('bullets') or []):
        m = MEDIA.match(str(b).strip())
        if m:
            return m.group(1).strip()
    return ''


def pick(text, n):
    """去标签后截断到 n 个字"""
    if not text:
        return ''
    text = re.sub('<[^>]+>', '', str(text)).strip()
    return text if len(text) <= n else text[:n] + '…'


def lead_line(path):
    """从日报 HTML 取导语，再取最后一两句作为「一句话」"""
    try:
        h = io.open(path, encoding='utf-8').read()
    except Exception:
        return ''
    m = re.search(r'<div class="lead">(.*?)</div>', h, re.S)
    if not m:
        return ''
    raw = re.sub('<[^>]+>', '', m.group(1)).strip()
    parts = [x.strip() for x in re.split('。', raw) if x.strip()]
    if not parts:
        return ''
    last = parts[-1]
    if len(last) < 10 and len(parts) >= 2:
        last = parts[-2] + '。' + last
    return last if last.endswith('。') else last + '。'


def build_one(d, path):
    it = dict(d=d, wd=WD[datetime.date.fromisoformat(d).weekday()])
    data = os.path.join(CACHE, 'data_%s.json' % d)
    j = {}
    if os.path.exists(data):
        try:
            j = json.load(io.open(data, encoding='utf-8'))
        except Exception as e:
            print('读数据失败', d, e)
    idx = j.get('index') or {}
    zt = j.get('zt') or []
    sg = j.get('surge') or []
    dt = j.get('dt') or []
    cnt = j.get('count') or 0
    up = j.get('up') or 0
    close = idx.get('close')
    prev = idx.get('prev')
    it['close'] = num(close)
    it['pct'] = num(idx.get('pct'))
    it['p'] = num(prev)
    it['o'] = num(idx.get('open'))
    it['hi'] = num(idx.get('high'))
    it['lo'] = num(idx.get('low'))
    it['amp'] = num((idx.get('high') - idx.get('low')) / prev * 100) if (idx.get('high') and idx.get('low') and prev) else ''
    it['amt'] = num(j.get('amount'), 2)
    shr, shr5 = volshr(d)
    it['shr'] = shr
    it['shr5'] = shr5
    it['up'] = up
    it['fl'] = j.get('flat') or 0
    it['dn'] = j.get('down') or 0
    it['cnt'] = cnt
    it['med'] = num(j.get('median'))
    it['upr'] = num(up / cnt * 100, 1) if cnt else ''
    it['zt'] = len(zt)
    it['s10'] = len(zt) + len(sg)
    it['z30'] = len(zt)
    it['s1030'] = len(sg)
    it['lb'] = len([x for x in zt if (x.get('lbc') or 0) >= 2])
    it['lbm'] = max([(x.get('lbc') or 1) for x in zt], default=0)
    it['dtn'] = len(dt)
    ma5 = j.get('ma5')
    it['ma5'] = num(ma5)
    it['ma5d'] = num((close / ma5 - 1) * 100) if (close and ma5) else ''
    i20 = j.get('idx20') or {}
    it['h20'] = num(i20.get('hi'))
    it['h20d'] = num(i20.get('from_hi'))
    it['l20'] = num(i20.get('lo'))
    it['l20d'] = num(i20.get('from_lo'))
    it['tm'] = num(j.get('turn_med'))
    it['a1e8'] = j.get('amt_over1e8') or 0
    it['ats'] = num(j.get('amt_top_share'))
    it['note'] = '涨停 %d · ≥10%% %d 只' % (len(zt), len(zt) + len(sg))
    it['sum'] = lead_line(path)
    # 强势股（涨停 + 大涨，按涨幅降序，最多 6 只）
    rich = ctx_rich(d)
    st = []
    for x in list(zt) + list(sg):
        code = x.get('code') or ''
        rs = media_line(rich, code) or (x.get('reason') or '') or (x.get('key') or '')
        st.append(dict(n=pick(x.get('name'), 8), c=code,
                       g=pick(x.get('grade'), 4), ch=num(x.get('chg')),
                       r=pick(rs, 34)))
    def keyf(y):
        try:
            return float(y['ch'])
        except Exception:
            return -1e9
    st.sort(key=keyf, reverse=True)
    it['strong'] = st[:6]
    it['strongMore'] = max(0, len(st) - 6)
    return it


# ---------- 1 收集（按日期倒序） ----------
files = []
for f in glob.glob(os.path.join(DAILY, '*.html')):
    d = os.path.basename(f)[:-5]
    try:
        datetime.date.fromisoformat(d)
    except Exception:
        continue
    files.append((d, f))
files.sort(key=lambda x: x[0], reverse=True)

# ---------- 2 5 天滚动：超出的挪进 历史 留底 ----------
cut = files[KEEP:]
if cut:
    os.makedirs(ARCH, exist_ok=True)
    for d, f in cut:
        dst = os.path.join(ARCH, os.path.basename(f))
        try:
            if os.path.exists(dst):
                os.remove(dst)
            shutil.move(f, dst)
            print('轮换归档', d, '→ 日报\\历史')
        except Exception as e:
            print('归档失败', d, e)
files = files[:KEEP]

# ---------- 3 出索引 ----------
items = []
for d, f in files:
    try:
        items.append(build_one(d, f))
    except Exception as e:
        print('生成条目失败', d, e)

s = 'window.BSE_DAILY=' + json.dumps(items, ensure_ascii=False, separators=(',', ':')) + ';'
io.open(os.path.join(DAILY, 'index.js'), 'w', encoding='utf-8').write(s)
print('index.js 条目 %d 个，保留 %d 天' % (len(items), KEEP))
