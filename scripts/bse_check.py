#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""北交所附录接入自检
用法: python3 bse_check.py --report 复盘报告_2026-12-09.html [--data /tmp/bse.json]
检查：附录A 存在；零涨停时不得出现附录A-2 标题；卡片数＝涨停数且≤5；页脚在最后；三宽 390/800/1280 无横向溢出。
"""
import argparse, asyncio, json, sys, pathlib

CHROME = '/usr/local/bin/chromium'


async def run(args):
    from playwright.async_api import async_playwright
    ok = True
    rep = args.report
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME)
        pg = await b.new_page()
        for w, name in ((390, '手机'), (800, '平板'), (1280, '电脑')):
            await pg.set_viewport_size({'width': w, 'height': 900})
            await pg.goto(pathlib.Path(rep).resolve().as_uri())
            await pg.wait_for_timeout(300)
            r = await pg.evaluate('''() => ({sw:document.documentElement.scrollWidth,cw:document.documentElement.clientWidth,
                over:[...document.querySelectorAll('*')].filter(e=>e.getBoundingClientRect().right>document.documentElement.clientWidth+0.5).length})''')
            good = r['sw'] == r['cw'] and r['over'] == 0
            ok = ok and good
            print('%-3s %s %s' % (name, '通过' if good else '失败', r))
        info = await pg.evaluate('''() => ({
            hasA: !!document.querySelector('#bse-sec'),
            h2: [...document.querySelectorAll('#bse-sec h2')].map(x=>x.textContent.replace(/温度[冷温热]|历史回放|\\d+ 只 30% 涨停/g,'').trim()),
            cards: document.querySelectorAll('#bse-sec .z1').length,
            empty: !!document.querySelector('#bse-sec .empty'),
            footLast: (function(){const f=document.querySelector('.foot');const s=document.querySelector('#bse-sec');
                if(!f||!s) return false; const after=s.compareDocumentPosition(f); return !!(after & Node.DOCUMENT_POSITION_FOLLOWING);})(),
            text: document.querySelector('#bse-sec').innerText})''')
        print('附录A:', info['hasA'], '| 标题:', info['h2'], '| 卡片:', info['cards'], '| 页脚在后:', info['footLast'])
        ok = ok and info['hasA'] and info['footLast']
        zt = None
        if args.data:
            d = json.load(open(args.data, encoding='utf-8'))
            zt = len(d.get('zt') or [])
            print('数据文件涨停数:', zt)
            ok = ok and info['cards'] == min(zt, 5)
        if (zt == 0) or (zt is None and info['cards'] == 0):
            if '附录A-2' in info['text']:
                print('失败：零涨停却出现附录A-2 标题'); ok = False
            else:
                print('零涨停：无附录A-2 标题，通过')
        if zt and zt > 0:
            if '附录A-2' not in info['text']:
                print('失败：有涨停却缺附录A-2 标题'); ok = False
        await b.close()
    print('总判定:', '通过' if ok else '未通过')
    sys.exit(0 if ok else 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--report', required=True)
    ap.add_argument('--data')
    a = ap.parse_args()
    asyncio.run(run(a))


if __name__ == '__main__':
    main()
