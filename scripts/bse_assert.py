#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""北交所日报自检断言（固化防复发）
用法: python3 bse_assert.py --report 北交所日报_2026-12-10.html --data cache/data_2026-12-10.json
断言：
 1) 无「未分类」卡（行业确实取不到时才允许）；
 2) 不得出现「最高 1 连板」这类行业 0 只时的错误措辞；
 3) 证据层不得出现股东大会／决议公告／异常波动／投资者关系／法律意见（非催化公告）；
 4) 七节齐全，「评级说明」在页面最后；
 5) 每张详解卡七层齐全（主营/重点/催化拆解/板块联动/盘口与资金/位置/证据/明日观察/风险）；
 6) 有 playwright 时测 390／800／1280 三宽无横向溢出，没有就跳过。
"""
import argparse, os, pathlib, sys
CHROME = '/usr/local/bin/chromium' if os.path.exists('/usr/local/bin/chromium') else None

SECT = ['一、指数与量能', '二、涨跌结构', '三、个股榜', '四、位置与自选', '五、强势股归因', '六、明日观察位', '七、复核与口径']
NONCAT = ('股东大会', '决议公告', '异常波动', '投资者关系', '法律意见')


def widths(rep):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print('无 playwright，跳过三宽实测')
        return True
    ok = True
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
        for w, name in ((390, '手机'), (800, '平板'), (1280, '电脑')):
            pg = b.new_page(viewport={'width': w, 'height': 900})
            pg.goto(pathlib.Path(rep).resolve().as_uri())
            pg.wait_for_timeout(300)
            r = pg.evaluate('''() => ({sw:document.documentElement.scrollWidth,cw:document.documentElement.clientWidth})''')
            good = r['sw'] == r['cw']
            ok = ok and good
            print('%-3s 宽度 %s %s' % (name, '通过' if good else '失败', r))
            pg.close()
        b.close()
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--report', required=True)
    ap.add_argument('--data')
    a = ap.parse_args()
    html = pathlib.Path(a.report).read_text(encoding='utf-8')
    ok = widths(a.report)

    for s in SECT:
        if s not in html:
            print('失败：缺小节', s); ok = False
    if '评级说明' not in html or html.rfind('评级说明') < html.rfind('七、复核与口径'):
        print('失败：评级说明不在末尾'); ok = False
    if '最高 1 连板' in html:
        print('失败：行业 0 只却写「最高 1 连板」'); ok = False
    # 2026-12-11 固化：口径自相矛盾／新股首日误判涨停／复核卡硬编码旧数字
    import re as _re
    m1 = _re.search(r'涨幅≥10%\s*共\s*<b>0\s*只</b>', html)
    m2 = _re.search(r'30%\s*涨停\s*<b>([1-9]\d*)\s*家</b>', html)
    if m1 and m2:
        print('失败：写着「涨幅≥10% 共 0 只」却又「30%% 涨停 %s 家」，口径自相矛盾' % m2.group(1)); ok = False
    if '95.23 亿' in html or '31／323／4' in html or '358 只全量' in html:
        print('失败：复核卡残留旧日期硬编码（95.23 亿／31／323／4／358 只）'); ok = False
    if a.data:
        import json
        d = json.load(open(a.data, encoding='utf-8'))
        ns = [x for x in (d.get('zt') or []) + (d.get('surge') or []) if (x.get('name') or '').startswith('N')]
        if ns:
            print('失败：新股首日被计入涨停／大涨 %s（上市首日无涨跌幅限制）'
                  % '、'.join(x['name'] for x in ns)); ok = False

    cards = html.split('<article class="rc">')[1:]
    nbad = 0
    for c in cards:
        c = c.split('</article>')[0]
        tag = c.split('<span class="th">')[1].split('</span>')[0]
        name = c.split('<b>')[1].split('</b>')[0]
        miss = [x for x in ('主营：', '<em>重点</em>', '催化拆解', '板块联动', '盘口与资金', '位置', '距 20 日高', '证据', '明日观察', '风险：') if x not in c]
        if miss:
            print('失败：%s 缺层 %s' % (name, miss)); ok = False; nbad += 1
        if tag.strip() in ('未分类', ''):
            print('失败：%s 行业未分类（申万行业可取，说明归类链断了）' % name); ok = False; nbad += 1
        bad = [k for k in NONCAT if k in c]
        if bad:
            print('失败：%s 证据层含非催化公告 %s' % (name, bad)); ok = False; nbad += 1
    print('卡片 %d 张，异常 %d 张' % (len(cards), nbad))

    print('总判定:', '通过' if ok else '未通过')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
