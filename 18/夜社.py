# -*- coding: utf-8 -*-
"""
夜社短剧 TVBox Python 源（2026-12-27 按新站结构重写）
站点: https://yeshedjb.com （旧 yeshe.tv 已失效）
结构: 分类 /{拼音缩写}.html，列表 /video/{slug}/play.html，
      选集 /video/{slug}/episode-{N}.html，搜索 /videos.html?keyword=
播放: 播放页为 JS 播放器，无直链，playerContent 返回 parse=1 嗅探；
      若页面源码里能找到 m3u8 则直出。
"""
import sys, re
from urllib.parse import quote

sys.path.append('..')
try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider:
        pass


class Spider(_BaseSpider):
    host = 'https://yeshedjb.com'
    header = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.9',
        'Referer': 'https://yeshedjb.com/',
    }
    classes = [
        {'type_id': 'yssf', 'type_name': '夜社首发'},
        {'type_id': 'crdj', 'type_name': '成人短剧'},
        {'type_id': 'mgdj', 'type_name': '美女短剧'},
        {'type_id': 'aidj', 'type_name': 'AI短剧'},
        {'type_id': 'gzdj', 'type_name': '古装短剧'},
        {'type_id': 'rank', 'type_name': '排行榜'},
    ]

    def getName(self):
        return '夜社短剧'

    def init(self, extend=''):
        self.extend = extend if isinstance(extend, str) else ''
        if self.extend.startswith('http'):
            m = re.match(r'(https?://[^/]+)', self.extend)
            if m:
                self.host = m.group(1)

    def isVideoFormat(self, url):
        return bool(re.search(r'\.(m3u8|mp4|flv|avi|mkv|ts)(\?|$)', url or '', re.I))

    def manualVideoCheck(self):
        return False

    def getDependence(self):
        return []

    def _fetch(self, path):
        url = path if path.startswith('http') else self.host + path
        try:
            r = self.fetch(url, headers=self.header, timeout=8)
            return r.text if hasattr(r, 'text') else r.content.decode('utf-8', 'ignore')
        except Exception:
            pass
        try:
            import urllib.request
            req = urllib.request.Request(url, headers=self.header)
            with urllib.request.urlopen(req, timeout=8) as resp:
                return resp.read().decode('utf-8', 'ignore')
        except Exception:
            return ''

    def _parse_list(self, html):
        vods, seen = [], set()
        for slug, block in re.findall(r'href="/video/([^/"]+)/play\.html"[^>]*>(.*?)</a>', html or '', re.S):
            if slug in seen:
                continue
            title_m = re.search(r'alt="([^"]+?)(?:海报)?"', block)
            title = title_m.group(1).strip() if title_m else re.sub(r'<[^>]+>', '', block).strip()
            if not title:
                continue
            seen.add(slug)
            pic_m = re.search(r'data-xd-cover="([^"]+)"', block) or re.search(r'(?:src|data-src)="([^"]+\.(?:jpg|png|webp|avif))"', block)
            pic = pic_m.group(1) if pic_m else ''
            if pic.startswith('/'):
                pic = self.host + pic
            remarks_m = re.search(r'(共\s*\d+\s*集|更新至\s*\d+\s*集|全\s*\d+\s*集)', block)
            vods.append({
                'vod_id': slug,
                'vod_name': title,
                'vod_pic': pic,
                'vod_remarks': remarks_m.group(1).replace(' ', '') if remarks_m else '',
            })
        return vods

    def homeContent(self, filter=False):
        return {'class': self.classes, 'filters': {}, 'list': []}

    def homeVideoContent(self):
        return {'list': self._parse_list(self._fetch('/yssf.html'))}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        try:
            pg = max(1, int(pg))
        except Exception:
            pg = 1
        html = self._fetch('/%s.html' % tid if pg == 1 else '/%s-%d.html' % (tid, pg))
        vods = self._parse_list(html)
        return {'list': vods, 'page': pg, 'pagecount': pg + 1 if vods else pg,
                'limit': 24, 'total': (pg + 1) * 24 if vods else 0}

    def detailContent(self, ids):
        vods = []
        for slug in (ids if isinstance(ids, list) else [ids]):
            if not slug:
                continue
            html = self._fetch('/video/%s/play.html' % slug)
            title_m = re.search(r'<title>([^<]+)</title>', html or '')
            name = title_m.group(1).split('_')[0].split('-')[0].strip() if title_m else slug
            pic_m = re.search(r'property="og:image" content="([^"]+)"', html or '') or re.search(r'data-xd-cover="([^"]+)"', html or '')
            pic = pic_m.group(1) if pic_m else ''
            if pic.startswith('/'):
                pic = self.host + pic
            eps = sorted(set(int(n) for n in re.findall(r'/episode-(\d+)\.html', html or '')))
            if not eps:
                total_m = re.search(r'共\s*(\d+)\s*集', html or '')
                eps = list(range(1, int(total_m.group(1)) + 1)) if total_m else [1]
            play_url = '#'.join('第%d集$%s|%d' % (n, slug, n) for n in eps)
            vods.append({
                'vod_id': slug, 'vod_name': name, 'vod_pic': pic,
                'vod_play_from': '夜社', 'vod_play_url': play_url,
            })
        return {'list': vods}

    def playerContent(self, flag, id, vipFlags=None):
        slug, _, ep = str(id).partition('|')
        ep = ep or '1'
        page = '%s/video/%s/episode-%s.html' % (self.host, slug, ep)
        html = self._fetch(page)
        hdr = {'User-Agent': self.header['User-Agent'], 'Referer': page}
        opts = re.findall(r'value="(/api/m3u8/playlist\?[^"]+)"', html or '')
        opts = [o.replace('&amp;', '&') for o in opts]
        pick = next((o for o in opts if 'line=line3' in o), None) or next((o for o in opts if 'line=line4' in o), None) or (opts[0] if opts else '')
        if pick:
            return {'parse': 0, 'url': self.host + pick, 'header': hdr}
        m3u8 = re.search(r'(https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*)', html or '')
        if m3u8:
            return {'parse': 0, 'url': m3u8.group(1), 'header': hdr}
        return {'parse': 1, 'url': page, 'header': hdr}

    def searchContent(self, key, quick=False, pg='1'):
        if isinstance(quick, (int, str)) and str(quick).isdigit() and pg in ('1', 1, None):
            pg = quick
        try:
            pg = max(1, int(pg))
        except Exception:
            pg = 1
        html = self._fetch('/videos.html?keyword=%s' % quote(str(key)))
        vods = self._parse_list(html)
        return {'list': vods, 'page': pg, 'pagecount': 1, 'limit': 24, 'total': len(vods)}

    def localProxy(self, param):
        return [404, 'text/plain', '']
