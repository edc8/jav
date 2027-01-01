# -*- coding: utf-8 -*-
# xvideos分类（墙）熟女/足交 源（XVideos，墙，需梯子；不用登录）
import re
import requests
from base.spider import Spider

HOST = "https://www.xvideos.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
CATS = [
    ("mature", "熟女"),
    ("milf", "MILF"),
    ("footjob", "足交"),
    ("mature footjob", "熟女足交"),
    ("foot fetish", "恋足"),
    ("nylon footjob", "丝袜足交"),
]


class Spider(Spider):
    def getName(self):
        return "xvideos分类（墙）"

    def init(self, extend=""):
        pass

    def getDependence(self):
        return []

    def _get(self, url):
        if not hasattr(self, "_s"):
            self._s = requests.Session()
            self._s.headers.update({"User-Agent": UA,
                                    "Accept-Encoding": "gzip"})
        r = self._s.get(url, timeout=8)
        r.encoding = "utf-8"
        return r.text

    def _get_until(self, url, needle):
        # 流式读，读到目标就断开，不等整页下完
        if not hasattr(self, "_s"):
            self._s = requests.Session()
            self._s.headers.update({"User-Agent": UA,
                                    "Accept-Encoding": "gzip"})
        buf = ""
        with self._s.get(url, timeout=8, stream=True) as r:
            for chunk in r.iter_content(8192, decode_unicode=True):
                if chunk:
                    buf += chunk
                    if needle in buf:
                        break
        return buf

    def _parse_list(self, html):
        out, seen = [], set()
        # 卡片: <div class="thumb-block" ... data-src封面 ... href="/video.xxx/slug" title="标题"
        for m in re.finditer(
                r'href="(/video\.[^"]+)"[^>]*title="([^"]*)"', html):
            path, title = m.group(1), m.group(2).strip()
            if path in seen or not title:
                continue
            seen.add(path)
            seg = html[max(0, m.start() - 2000):m.start() + 500]
            pic = ""
            pm = re.findall(r'data-src="(https://thumb[^"]+)"', seg)
            if pm:
                pic = pm[-1]
            out.append({"vod_id": HOST + path, "vod_name": title,
                        "vod_pic": pic, "vod_remarks": ""})
        return out

    def _search(self, key, pg):
        from urllib.parse import quote_plus
        url = "%s/?k=%s&p=%d" % (HOST, quote_plus(key), int(pg) - 1)
        return self._parse_list(self._get(url))

    def homeContent(self, filter=False):
        return {"class": [{"type_id": k, "type_name": n} for k, n in CATS]}

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        try:
            videos = self._search(tid, pg)
        except Exception:
            videos = []
        return {"list": videos, "page": pg, "pagecount": 99,
                "limit": 40, "total": len(videos)}

    def detailContent(self, ids):
        url = ids[0] if ids else ""
        return {"list": [{
            "vod_id": url, "vod_name": "视频", "vod_pic": "",
            "vod_play_from": "XVideos", "vod_play_url": "播放$" + url,
        }]}

    def searchContent(self, key, quick=False, pg=1):
        try:
            videos = self._search(key, pg)
        except Exception:
            videos = []
        return {"list": videos}

    def playerContent(self, flag, id, vipFlags=None):
        try:
            vid = re.search(r"/video\.([^/]+)/", id)
            page = (HOST + "/embedframe/" + vid.group(1)) if vid else id
            html = self._get_until(page, "setVideoUrlHigh")
            m = re.search(r"setVideoUrlHigh\('([^']+)'", html) or \
                re.search(r"setVideoUrlLow\('([^']+)'", html)
            if m:
                return {"parse": 0, "url": m.group(1),
                        "header": {"User-Agent": UA, "Referer": HOST + "/"}}
        except Exception:
            pass
        return {"parse": 1, "url": id}
