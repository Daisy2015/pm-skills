#!/usr/bin/env python3
"""生成 fonts/fonts.css 与 fonts/manifest.json。

原则：先 local() 后 url()。开发机装了正确字重就优先用系统字体，
没装时退回随包字体，保证「双击能开、离线可用、装了更准」。
"""
import hashlib, json, os, datetime

HERE = os.path.dirname(os.path.abspath(__file__))

# (文件, family, 权重, 展示名)  —— 覆盖 token 里出现的 4 个字体族
FACES = [
    # Chinese/Product = 阿里巴巴普惠体 3.0（正式版，55/65/75 = 400/500/600）
    ('puHuiTi3/AlibabaPuHuiTi-3-45-Light.woff2',    'Alibaba PuHuiTi 3.0', 300, 'Light'),
    ('puHuiTi3/AlibabaPuHuiTi-3-55-Regular.woff2',  'Alibaba PuHuiTi 3.0', 400, 'Regular'),
    ('puHuiTi3/AlibabaPuHuiTi-3-65-Medium.woff2',   'Alibaba PuHuiTi 3.0', 500, 'Medium'),
    ('puHuiTi3/AlibabaPuHuiTi-3-75-SemiBold.woff2', 'Alibaba PuHuiTi 3.0', 600, 'SemiBold'),
    ('puHuiTi3/AlibabaPuHuiTi-3-85-Bold.woff2',     'Alibaba PuHuiTi 3.0', 700, 'Bold'),
    # Latin = Inter（可变字体，单文件覆盖 100–900）
    ('inter/inter-var.woff2', 'Inter', '100 900', 'Variable'),
    # Mono = IBM Plex Mono
    ('plexMono/plexMono-400.woff2', 'IBM Plex Mono', 400, 'Regular'),
    ('plexMono/plexMono-500.woff2', 'IBM Plex Mono', 500, 'Medium'),
]

# 3.0 已是真身，不再用 2.0 冒充；保留 2.0 → "Alibaba PuHuiTi" 的别名映射给老代码
ALIASES = []

SEP = ',\n       '


def face_block(family, weight, style, urls):
    src = SEP.join(urls)
    return ('@font-face {\n'
            '  font-family: "%s";\n'
            '  font-style: normal;\n'
            '  font-weight: %s;\n'
            '  font-display: swap;\n'
            '  src: %s;\n'
            '}') % (family, weight, src)


def main():
    css = ['/* fonts.css — 由 assets/fonts/build_fonts_css.py 生成，勿手改 */',
           '/* local() 优先：装了正版字体就用系统的，没装退回随包文件 */', '']
    manifest = {'generatedAt': datetime.datetime.now().isoformat(timespec='seconds'),
                'faces': [], 'substitutions': [
                    {'token': 'Chinese/Product = Alibaba PuHuiTi 3.0',
                     'provided': 'Alibaba PuHuiTi 3.0（45/55/65/75/85 = 300/400/500/600/700，woff2）',
                     'impact': '已对齐：token 的 55/65/75 可直接命中 400/500/600，不再有合成加粗',
                     'fix': '已完成（2026-11-27 用户提供 AlibabaPuHuiTi-3.zip）'},
                    {'token': 'Color/AI/Primary Gradient 等三条渐变',
                     'provided': '无',
                     'impact': 'AI 渐变（标题、光晕）只能从设计稿实测回填'},
                ],
                'license': {'Alibaba PuHuiTi': '阿里巴巴免费商用', 'OPPO Sans': '免费商用',
                            'Inter': 'OFL 1.1', 'IBM Plex Mono': 'OFL 1.1'}}

    for path, family, weight, style in FACES:
        full = os.path.join(HERE, path)
        if not os.path.exists(full):
            print('MISSING', path)
            continue
        data = open(full, 'rb').read()
        fmt = 'woff2' if path.endswith('.woff2') else 'truetype'
        urls = ['local("%s %s")' % (family, style), 'local("%s")' % family,
                'url("%s") format("%s")' % (path, fmt)]
        css.append(face_block(family, weight, style, urls))
        css.append('')
        manifest['faces'].append({'family': family, 'weight': weight, 'file': path,
                                  'bytes': len(data),
                                  'sha256': hashlib.sha256(data).hexdigest()})

    for src_family, alias in ALIASES:
        for path, family, weight, style in [x for x in FACES if x[1] == src_family]:
            if not os.path.exists(os.path.join(HERE, path)):
                continue
            fmt = 'woff2' if path.endswith('.woff2') else 'truetype'
            urls = ['local("%s %s")' % (alias, style), 'local("%s")' % alias,
                    'url("%s") format("%s")' % (path, fmt)]
            css.append(face_block(alias, weight, style, urls))
            css.append('')
            manifest['faces'].append({'family': alias, 'weight': weight, 'file': path,
                                      'alias_of': src_family})

    open(os.path.join(HERE, 'fonts.css'), 'w').write('\n'.join(css) + '\n')
    json.dump(manifest, open(os.path.join(HERE, 'manifest.json'), 'w'),
              ensure_ascii=False, indent=1)
    print('faces', len(manifest['faces']),
          'bytes', sum(f.get('bytes', 0) for f in manifest['faces']))


if __name__ == '__main__':
    main()
