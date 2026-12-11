#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""北交所日报一条龙：取数 → 详解上下文 → 出日报（版式已定稿，不再改）
用法: python3 bse_pipeline.py --date 2026-12-10
      python3 bse_pipeline.py --date 2026-12-09 --data /path/bse_2026-12-09.json  # 复用已有数据，不重抓
产出: 北交所日报_<date>.html（与 A 股每日盘后总结分开，两份独立文件）
"""
import argparse, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CACHE = os.path.join(HERE, 'cache')
PY = sys.executable


def run(args):
    r = subprocess.run([PY] + args, capture_output=True, text=True)
    if r.returncode != 0:
        print('失败:', ' '.join(args[-3:]), r.stderr[-500:])
        raise SystemExit(1)
    return (r.stdout or '').strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', required=True)
    ap.add_argument('--data', help='已有数据文件，传了就不重抓行情')
    a = ap.parse_args()
    os.makedirs(CACHE, exist_ok=True)
    d = a.date
    data = a.data or os.path.join(CACHE, 'data_%s.json' % d)
    if not a.data:
        print(run([os.path.join(HERE, 'bse_daily.py'), '--date', d, '--out', data]))
    d0 = json.load(open(data, encoding='utf-8'))
    zt, sg = d0.get('zt') or [], d0.get('surge') or []
    ctx = os.path.join(CACHE, 'ctx_%s.json' % d)
    if zt or sg:
        print(run([os.path.join(HERE, 'bse_ctx.py'), '--date', d, '--bse', data, '--out', ctx]))
        # 有强势股的这一天，顺手刷新「最近一波」缓存与上下文
        json.dump(d0, open(os.path.join(CACHE, 'bse_lastwave.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    else:
        json.dump(dict(date=d, main={}, pos={}, sector={}, rich={}, empty=True),
                  open(ctx, 'w', encoding='utf-8'), ensure_ascii=False)
    lw = os.path.join(CACHE, 'bse_lastwave.json')
    lwd = json.load(open(lw, encoding='utf-8')).get('date') if os.path.exists(lw) else None
    wctx = os.path.join(CACHE, 'ctx_%s.json' % lwd) if lwd else None
    args = [os.path.join(HERE, 'bse_report.py'), '--in', data,
            '--out', os.path.join(ROOT, '北交所日报_%s.html' % d),
            '--history', os.path.join(HERE, 'bse_history.json'),
            '--append-history', '--ctx', ctx]
    if os.path.exists(lw):
        args += ['--lastwave', lw]
    if wctx and os.path.exists(wctx):
        args += ['--ctx-wave', wctx]
    print(run(args))
    print('产出:', os.path.join(ROOT, '北交所日报_%s.html' % d))
    # 固化断言：行业归类、七层、非催化公告、评级说明位置、三宽（无 playwright 的机器跳过）
    ap_ = os.path.join(HERE, 'bse_assert.py')
    if not os.path.exists(ap_):
        print('自检断言脚本缺失，跳过'); return
    chk = subprocess.run([PY, os.path.join(HERE, 'bse_assert.py'),
                          '--report', os.path.join(ROOT, '北交所日报_%s.html' % d),
                          '--data', data], capture_output=True, text=True)
    print(chk.stdout.strip())
    if chk.returncode != 0:
        print('自检未通过，报告不得交付'); raise SystemExit(1)
    # 固化（2026-12-11）：自检通过后自动同步进「北交所研究台」+ 推线上镜像，只留最近 5 个交易日
    sync = os.path.join(HERE, 'sync_bse_daily.py')
    if os.path.exists(sync):
        r3 = subprocess.run([PY, sync, '--date', d], capture_output=True, text=True)
        print((r3.stdout or '').strip())
        if r3.returncode != 0:
            print('研究台同步未完成 rc=%d，手工补跑：python3 复盘模板/sync_bse_daily.py --date %s'
                  % (r3.returncode, d))


if __name__ == '__main__':
    main()
