# -*- coding: utf-8 -*-
# FongMi/TVBox Python Spider - 91SexTube 18jtv.tv
# 探站(2026-12-28): 分类 /index.php/vod/type/id/{tid}.html 分页 /page/{pg}.html
# 播放页 /index.php/vod/play/id/{id}/sid/1/nid/1.html 搜索 /index.php/vod/search.html?wd=
import re, json, base64
from urllib.parse import urljoin, quote, unquote
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        def log(self, msg): print(msg)

MOBILE_UA = 'Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36'
DESKTOP_UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36'

class Spider(BaseSpider):
    def getName(self): return '91SexTube'
    def getDependence(self): return []

    def init(self, extend=''):
        # 域名族轮换: 哪个能通(免翻)用哪个
        self.hosts = [
            'https://91sextube.com',
            'https://www.91sextube.cc',
            'https://www.91sextube.co',
            'https://www.18j.co',
            'https://18jtv.tv',
            'https://www.18jtv.tv',
        ]
        self.host = self.hosts[0]
        self.headers = {
            'User-Agent': MOBILE_UA,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Referer': self.host + '/'
        }
        self.classes = [
            {'type_id': '1', 'type_name': '国产'},
            {'type_id': '2', 'type_name': '日韩'},
            {'type_id': '4', 'type_name': '欧美'},
            {'type_id': '10', 'type_name': '中文'},
            {'type_id': '9', 'type_name': '动漫'}
        ]
        self.filters = {}

    def homeContent(self, filter):
        return {'class': self.classes, 'filters': self.filters if filter else {}}

    def homeVideoContent(self):
        return {'list': self.parseList(self.host + '/index.php/vod/type/id/1.html')}

    def categoryContent(self, tid, pg, filter, extend):
        pg = str(pg or '1')
        url = self.host + ('/index.php/vod/type/id/%s.html' % tid if pg == '1'
                           else '/index.php/vod/type/id/%s/page/%s.html' % (tid, pg))
        vods = self.parseList(url)
        return {'list': vods, 'page': int(pg),
                'pagecount': 999999 if vods else int(pg),
                'limit': 20, 'total': 999999 if vods else 0}

    def detailContent(self, ids):
        vid = ids[0]
        title, pic, detail = '', '', ''
        if '|$|' in vid:
            parts = vid.split('|$|')
            vid = parts[0]
            title = unquote(parts[1]) if len(parts) > 1 else ''
            pic = parts[2] if len(parts) > 2 else ''
        if not (title and pic):
            try:
                txt = self.html(vid)
                if not title:
                    title = self.clean(self.find1(txt, r'<h1[^>]*>([\s\S]*?)</h1>')
                                       or self.find1(txt, r'<title[^>]*>([\s\S]*?)(?: - |\|)'))
                if not pic:
                    pic = (self.find1(txt, r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)')
                           or self.find1(txt, r'<img[^>]+src=["\']([^"\']+/upload/vod/[^"\']+)'))
                detail = self.clean(self.find1(txt, r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)'))
            except Exception as e:
                self.log('详情解析失败 %s' % e)
        if not title:
            title = '视频'
        vod = {
            'vod_id': vid, 'vod_name': title, 'vod_pic': self.fix(pic), 'type_name': '',
            'vod_year': '', 'vod_area': '', 'vod_remarks': '直连', 'vod_actor': '', 'vod_director': '',
            'vod_content': detail or title, 'vod_play_from': 'DPlayer', 'vod_play_url': '播放$%s' % vid
        }
        return {'list': [vod]}

    def searchContent(self, key, quick, pg='1'):
        pg = str(pg or '1')
        path = ('/index.php/vod/search.html?wd=' + quote(key or '') if pg == '1'
                else '/index.php/vod/search/page/%s/wd/%s.html' % (pg, quote(key or '')))
        vods = self.parseList(self.host + path)
        return {'list': vods, 'page': int(pg), 'pagecount': 999999 if vods else int(pg),
                'limit': 20, 'total': len(vods)}

    def playerContent(self, flag, id, vipFlags):
        url = id
        try:
            if not self.isMedia(url):
                txt = self.html(id)
                url = self.extractMedia(txt) or url
        except Exception as e:
            self.log('播放解析失败 %s' % e)
        if self.isMedia(url):
            return {'parse': 0, 'url': url, 'header': self.playHeader(url)}
        return {'parse': 1, 'url': id, 'header': self.headers}

    def extractMedia(self, txt):
        if not txt:
            return ''
        # player_aaaa (AppleCMS): encrypt 0=明文 1=urlencode 2=base64+urlencode
        for m in re.finditer(r'var\s+player_\w+\s*=\s*(\{[\s\S]*?\})\s*(?:</script>|;)', txt, re.I):
            try:
                data = json.loads(m.group(1))
            except Exception:
                continue
            url = data.get('url') or ''
            enc = str(data.get('encrypt') or '0')
            try:
                if enc == '1':
                    url = unquote(url)
                elif enc == '2':
                    url = unquote(base64.b64decode(url).decode('utf-8', 'ignore'))
            except Exception:
                pass
            url = url.replace('\\/', '/').strip()
            if self.isMedia(url):
                return url
        # 裸 m3u8/mp4 (含转义斜杠、协议相对)
        plain = txt.replace('\\/', '/')
        m = re.search(r'(https?://[^"\'<>\s]+?\.(?:m3u8|mp4)[^"\'<>\s]*)', plain, re.I)
        if m:
            return m.group(1)
        m = re.search(r'(//[^"\'<>\s]+?\.(?:m3u8|mp4)[^"\'<>\s]*)', plain, re.I)
        if m:
            return 'https:' + m.group(1)
        m = re.search(r'"url"\s*:\s*"([^"]+?\.(?:m3u8|mp4)[^"]*)"', plain, re.I)
        if m:
            return m.group(1)
        # iframe 播放器二跳
        for src in re.findall(r'<iframe[^>]+src=["\']([^"\']+)', txt, re.I):
            if 'javascript' in src:
                continue
            if getattr(self, '_in_iframe', False):
                break
            try:
                self._in_iframe = True
                inner = self.html(self.fix(src))
                got = self.extractMedia(inner) if inner and inner != txt else ''
                self._in_iframe = False
                if got:
                    return got
            except Exception:
                pass
            break
        # base64 藏的 m3u8
        for blob in re.findall(r'[A-Za-z0-9+/=]{40,}', txt):
            try:
                dec = base64.b64decode(blob + '=' * (-len(blob) % 4)).decode('utf-8', 'ignore')
            except Exception:
                continue
            m = re.search(r'(https?://[^\s"\'<>]+?\.m3u8[^\s"\'<>]*)', dec, re.I)
            if m:
                return m.group(1)
        return ''

    def parseList(self, url):
        try:
            txt = self.html(url)
            if self.isNoResult(txt):
                return []
            vods, seen = [], set()
            # 标题链接为准, 封面可选
            for m in re.finditer(r'<a[^>]+href=["\']([^"\']*?/index\.php/vod/play/id/\d+[^"\']*)["\'][^>]*>([\s\S]*?)</a>', txt, re.I):
                href = self.fix(m.group(1))
                if not href or href in seen:
                    continue
                name = self.clean(m.group(2))
                window = txt[max(0, m.start() - 1500):m.end() + 800]
                if not name:
                    name = self.clean(self.find1(window, r'alt=["\']([^"\']+?)(?: - 高清| - 在线观看|["\'])')
                                      or self.find1(window, r'title=["\']([^"\']+)'))
                if not name or name in ('详情', '播放'):
                    continue
                pic = ''
                for cand in re.findall(r'<img[^>]+(?:data-src|data-original|src)=["\']([^"\']+)', window, re.I):
                    if '/upload/vod/' in cand:
                        pic = self.fix(cand)
                        break
                seen.add(href)
                vods.append({'vod_id': href + '|$|' + quote(name) + '|$|' + pic,
                             'vod_name': name, 'vod_pic': pic, 'vod_remarks': '直连'})
            return vods
        except Exception as e:
            self.log('列表解析失败 %s %s' % (url, e))
            return []

    def html(self, url):
        # 站内地址: 逐个域名试, 拿到带视频链接的页面就锁定该域名
        path = None
        for base in self.hosts:
            if url.startswith(base):
                path = url[len(base):]
                break
        if path is None:
            return self._fetch(url, MOBILE_UA)
        best = ''
        order = [self.host] + [b for b in self.hosts if b != self.host]
        for base in order:
            txt = self._fetch(base + path, MOBILE_UA)
            if '/index.php/vod/play/id/' in txt or 'player_' in txt:
                self.host = base
                self.headers['Referer'] = base + '/'
                return txt
            if len(txt) > len(best):
                best = txt
        alt = self._fetch(self.hosts[0] + path, DESKTOP_UA)
        return alt if len(alt) > len(best) else best

    def _fetch(self, url, ua):
        headers = dict(self.headers)
        headers['User-Agent'] = ua
        # 壳内 fetch
        try:
            r = self.fetch(url, headers=headers, timeout=5)
            if hasattr(r, 'content') and r.content:
                return r.content.decode('utf-8', 'ignore')
            if getattr(r, 'text', ''):
                return r.text
        except Exception:
            pass
        # requests
        try:
            import requests, urllib3
            urllib3.disable_warnings()
            r = requests.get(url, headers=headers, timeout=5, verify=False)
            if r.content:
                return r.content.decode('utf-8', 'ignore')
        except ImportError:
            pass
        except Exception:
            return ''
        # urllib
        try:
            import ssl, urllib.request
            ctx = ssl._create_unverified_context()
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=5, context=ctx) as resp:
                return resp.read().decode('utf-8', 'ignore')
        except Exception:
            return ''

    def fix(self, url):
        return urljoin(self.host + '/', (url or '').replace('&amp;', '&').strip()) if url else ''

    def find1(self, txt, pat):
        m = re.search(pat, txt or '', re.I)
        return m.group(1) if m else ''

    def clean(self, s):
        s = re.sub(r'<[^>]+>', ' ', s or '')
        s = re.sub(r'\s+', ' ', s).strip()
        return s[:120]

    def isMedia(self, url):
        return bool(re.search(r'\.(m3u8|mp4)(\?|$)', url or '', re.I))

    def isNoResult(self, txt):
        return bool(re.search(r'没有找到|暂无数据|搜索无结果|未找到', txt or '', re.I))

    def playHeader(self, url):
        return {'User-Agent': self.headers['User-Agent'], 'Referer': self.host + '/'}

    def localProxy(self, param):
        return [404, 'text/plain', b'']

    def manualVideoCheck(self):
        return True

    def isVideoFormat(self, url):
        return self.isMedia(url)

    def liveContent(self, url):
        return ''

    def action(self, action):
        return ''

    def destroy(self):
        return None

spider = Spider()
