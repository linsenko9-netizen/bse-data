#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把北交所片段插入复盘报告（附录A 后、页脚前），可重复执行不产生重复块
用法: python3 bse_inject.py --in 复盘报告_2026-12-09.html --sec bse_section.html
"""
import argparse, re, sys

START = '<style id="bse-css">'


def strip_old(s):
    s = re.sub(r'\n?<style id="bse-css">.*?</style>', '', s, flags=re.S)
    s = re.sub(r'\n?<section id="bse-sec">.*?</section>\s*(?=<div class="foot">|</body>)', '\n', s, flags=re.S)
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='inp', required=True)
    ap.add_argument('--sec', required=True)
    ap.add_argument('--out')
    a = ap.parse_args()
    s = open(a.inp, encoding='utf-8').read()
    sec = open(a.sec, encoding='utf-8').read().strip()
    if START not in sec or 'id="bse-sec"' not in sec:
        sys.exit('片段缺少 bse-css / bse-sec 标记，拒绝插入')
    s = strip_old(s)
    if '<div class="foot">' in s:
        i = s.rfind('<div class="foot">')
        s = s[:i] + sec + '\n' + s[i:]
    elif '</body>' in s:
        s = s.replace('</body>', sec + '\n</body>', 1)
    else:
        sys.exit('找不到页脚或 </body>，拒绝插入')
    out = a.out or a.inp
    open(out, 'w', encoding='utf-8').write(s)
    print('ok', out, len(s), 'bytes')


if __name__ == '__main__':
    main()
